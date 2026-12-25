# Quick Cut · 亲子 Vlog 初剪

适用于 Mac，Python 3.9+，FFmpeg 6+（含 ffprobe、libx264 和 AAC）。不依赖 pip 包，无需 API Key。工具本身不上传视频。选镜头需要把带原声的预览交给 ChatGPT，原片始终留在本机。

## 首次使用

启动脚本位于 [release/](../release/)，依赖与它同级的 `src/`。在项目根目录打开终端并检查依赖。

```bash
python3 --version
ffmpeg -version
ffprobe -version
```

如已安装 Homebrew，可用 `brew install python ffmpeg` 补齐缺少的依赖。双击脚本若缺少执行权限，运行 `chmod +x release/*.command`。也可直接使用下方 Python 命令。

## 每次拍摄后

1. 打开 `release/`，双击 **1_生成预览视频.command**，选择本次素材目录。成功后 Finder 打开预览目录。只选原片目录，避免把原片和拆分副本放在一起。
2. 把目录中的 preview_001.mp4 等所有分卷和 mapping.json 一起上传。复制工程中「给ChatGPT的提示词.txt」的内容发给 ChatGPT。预览含现场原声，映射含相对文件名，上传前请检查隐私。内容很多时可按场景分批提交，同一项目在最后统一生成一份清单。
3. 下载 highlights.json。回到 `release/`，双击 **2_自动剪辑高光.command** 选择下载文件。完成后 Finder 打开成片目录。初剪保留所有符合标准的高光，不设目标时长或时长上限。脚本按 JSON 数组顺序导出全部选段。
4. 直接使用 highlights.mp4 或将 clips 下的独立 MOV 拖入剪映。输出的 highlights.json 记录原片相对路径、秒数、理由和实际时长，调整后可再次提交本地裁剪。

## 命令行

```bash
python3 src/prepare.py "/Users/devin/Movies/原始素材/20261222/"
python3 src/cut.py "$HOME/Downloads/highlights.json"
python3 -m unittest discover -s src -v
```

省略 prepare.py 的参数时使用 config.json 中的 source_dir。图形入口每次弹窗选目录。所有输出在素材目录的 _QuickCut/项目编号前十位/ 下，preview 放预览，output_ 随机后缀目录放每次剪辑。重复扫描自动跳过 _QuickCut 和隐藏项。请勿移动原始文件或清理 ~/Library/Application Support/QuickCut 下的本地项目索引，若已移动请重新生成预览。旧项目可手动删除对应索引和输出。

## 配置与时间

- min_seconds 默认 30，严格大于才纳入，按单文件视频轨判断。坏文件会提示并跳过。
- max_mb 按十进制 MB，默认 450。按预算分卷，必要时拆长视频，并校验最终文件体积。若封装仍超限会中止并提示。长片需预留临时空间，建议每两小时素材至少留 3 GB，另留高清剪辑空间。
- 预览取总时长占优的朝向，360×640 或 640×360。按显示比例缩放并补黑边，默认 fps 为 8，video_kbps 为 350，audio_kbps 为 48，单声道。preview_encoder 设为 auto 时在 Mac 尝试 VideoToolbox，失败回退 libx264。填 cpu 可固定软编。预览会有压缩损失，短促表情可能被漏掉。
- 每卷时间从零开始。映射使用半开区间，按预览帧对齐，片尾不足一帧可重复最后一帧。JSON 采用 mapping.json 内 clip_example 的结构。也可把 preview 换为 source 并填写相对原片路径，此时 start/end 都是原片秒数。两种字段不可同时使用。跨原片会自动拆成多段，极短的边界片段请手动微调。
- 成片使用原片重新编码 H.264，crf 默认 16，数值越低体积越大。独立 MOV 保留源画面朝向、比例和帧时间，奇数尺寸补齐偶数，原声取第一音轨转 48 kHz 双声道 PCM。无音轨补静音。统一规格时合并复用视频流，音频 AAC。横竖、尺寸、显示比例或平均帧率不同时，合并版按第一段方向采用 1080×1920 或 1920×1080、30 fps，等比补边。独立片段不受混剪画布影响。无字幕、转场、音乐、调色或变速。
- 适用常规 SDR 视频。检测到 PQ/HLG 时会在裁剪前提示先另存 SDR。非标准旋转、专业多轨素材和特殊相机格式建议先导出常规 MP4。时间切点受源帧率影响，可能有一帧左右差异。

## 验证

测试生成临时图案与静音轨，覆盖严格时长过滤、中文路径、长片分卷、跨原片映射、同规格及混合规格合并、无音轨、原片变化和越界拒绝、输出解码。测试不会扫描个人素材目录。Mac 的 Finder 入口及硬件编码需在实际设备上验证。
