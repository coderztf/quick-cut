# Quick Cut · 亲子 Vlog 初剪

在 Mac 上把一批原片剪成高光合集。先在本地生成小体积预览，再用 ChatGPT 或手动挑选镜头，最后由 Quick Cut 按清单从原片剪出成片和独立片段。工具不会自动上传视频，无需 API Key。

[release/](release/) 统一存放可直接使用的成品。两个启动脚本依赖同级的 `src/` 文件夹，移动项目时请一起保留这两个目录。

## 首次准备

需要 Python 3.9+ 和 FFmpeg 6+（含 ffprobe、libx264 和 AAC），无需安装额外的 Python 包。打开“终端”检查版本。

```bash
python3 --version
ffmpeg -version
ffprobe -version
```

如果缺少依赖且已安装 Homebrew，可运行 `brew install python ffmpeg`。

## 用 Finder 完成初剪

### 1. 生成预览

打开项目的 [release](release/) 文件夹，双击 **1_生成预览视频.command**，选择本次拍摄的原片文件夹。程序会递归扫描子文件夹，默认只选取**单个文件时长超过 30 秒**的视频。若想包含短视频，先把 [src/config.json](src/config.json) 中的 `min_seconds` 改为 `0`。

完成后，Finder 会打开 `preview` 文件夹。里面有一个或多个预览视频（如 `preview_001.mp4`）和一份 `mapping.json`，用于将预览时间对应到原片。剪辑完成前请保留原片的位置、文件名和内容。

### 2. 选镜头，保存剪辑清单

把同一份预览目录中的**全部 MP4 和 mapping.json** 上传到 ChatGPT，复制 [给 ChatGPT 的提示词](src/给ChatGPT的提示词.txt) 发送，然后下载返回的 `highlights.json`。初剪会保留所有符合标准的亲子互动高光，不设目标时长或时长上限。同一场景里不同的笑点和反应都可以入选。

**上传前请检查隐私。** 预览包含画面和现场原声，映射文件包含原片的相对路径。若希望全程离线，可以直接在本地播放预览，按下方说明手写清单。

### 3. 从原片导出

回到 `release`，双击 **2_自动剪辑高光.command**，选择刚保存的 **highlights.json**。程序会按清单顺序导出全部选段。完成后，Finder 会打开本次输出文件夹。

| 输出 | 用途 |
| --- | --- |
| `highlights.mp4` | 播放合并后的成片 |
| `clips/001.mov` 等 | 将独立片段拖入剪映继续编辑 |
| `highlights.json` | 查看原片路径、起止时间、选段理由和实际时长 |

结果保存在原片文件夹下的 `_QuickCut/<项目编号前十位>/`。每次剪辑都会新建一个 `output_...` 文件夹。想调整顺序或切点时，修改输出的 `highlights.json`，再执行第 3 步即可。**输出清单中的时间以原片为准。**

## 手动编写清单

从 `mapping.json` 复制 `clip_example` 的值（包含 `project_id` 和 `clips` 的整个对象），另存为 `highlights.json`。保留完整的 `project_id`，将 `clips` 中的示例替换为实际选段，按播放顺序排列。

- `preview` 填实际预览文件名。每卷从 0 秒开始计时，跨卷的镜头分开填写。
- `start` 和 `end` 填数字秒数。例如保留第 12.5 秒到第 18 秒，填写 `"start": 12.5, "end": 18`。每段至少 0.08 秒，结束时间不能超过该卷时长。
- `reason` 可填写选段理由。若直接按原片时间剪辑，用 `source` 替换 `preview`，填入映射中的原片相对路径。每段只能用其中一个字段。

## 命令行用法

在项目根目录运行以下命令，将示例路径换成自己的路径。

```bash
# 第一步，生成预览
python3 src/prepare.py "$HOME/Movies/原始素材"

# 取得剪辑清单后，再运行这一步
python3 src/cut.py "$HOME/Downloads/highlights.json"
```

省略素材路径时，`prepare.py` 会读取 [src/config.json](src/config.json) 的 `source_dir`。双击脚本则每次都会弹窗选择目录。

## 常见问题

- **双击脚本提示没有执行权限**。在项目根目录运行 `chmod +x release/*.command`，或使用上面的 Python 命令。
- **找不到项目或提示原片已变化**。请在生成预览的 Mac 和用户账户下剪辑，保留 `~/Library/Application Support/QuickCut/` 中的项目索引。若索引丢失或原片已移动、修改，请重新生成预览并用新映射制作清单。
- **提示不支持 HDR**。先把 HDR 素材导出为 SDR 视频，放入单独文件夹，再从第 1 步开始。
- **预览文件太大**。可调低 `config.json` 中的 `max_mb`（默认每卷 450 MB），重新生成预览。
