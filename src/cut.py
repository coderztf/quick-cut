import math
import re
import tempfile
from pathlib import Path

import common as c


def resolve(plan, state):
    rows = {r["source"]: r for r in state["rows"]}
    volumes = {v["file"]: v["segments"] for v in state["mapping"]["previews"]}
    root = Path(state["root"])
    result = []
    if not isinstance(plan["clips"], list) or not plan["clips"]:
        raise ValueError("clips 不能为空")
    for clip in plan["clips"]:
        a, b = clip["start"], clip["end"]
        if not all(type(t) in (float, int) and math.isfinite(t) for t in (a, b)) or not 0 <= a < b:
            raise ValueError("起止时间应为递增的非负秒数")
        if ("source" in clip) == ("preview" in clip):
            raise ValueError("每段只能指定 source 或 preview 之一")
        if "preview" in clip:
            spans = volumes[clip["preview"]]
            if b > spans[-1]["end"] + 1e-6:
                raise ValueError("超出预览时长")
            items = [(p["source"], p["source_start"]+max(0, a-p["start"]),
                      min(p["source_end"], p["source_start"]+b-p["start"]))
                     for p in spans if p["start"] < b and p["end"] > a]
        else:
            items = [(clip["source"], a, b)]
        for name, start, end in items:
            row = rows[name]
            if end <= start and "preview" in clip:
                continue
            if end > row["duration"]+1e-6 or end-start < 0.08:
                raise ValueError(f"越界或片段少于 0.08 秒 {name} {start}–{end}")
            path = (root/name).resolve()
            if root not in path.parents or c.signature(path) != row["signature"]:
                raise ValueError(f"原片已变化，请重新生成预览 {name}")
            if row["hdr"]:
                raise ValueError(f"暂不支持 HDR 原片，请先在单独目录导出 SDR 版本 {name}")
            result.append((row, dict(source=name, start=start, end=end, reason=clip.get("reason", ""))))
    if not result:
        raise ValueError("未选中有效视频")
    return result


def cut(path, cfg):
    plan = c.load(path)
    key = plan["project_id"]
    if not re.fullmatch("[0-9a-f]{32}", key):
        raise ValueError("project_id 应从 mapping.json 原样复制")
    state = c.load(c.STATE / (key+".json"))
    if key != state["mapping"]["project_id"]:
        raise ValueError("项目编号不匹配")
    selections = resolve(plan, state)
    root = Path(state["root"])
    dest = root / "_QuickCut" / key[:10]
    dest.mkdir(parents=True, exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix="output_", dir=dest))
    clips = output / "clips"
    clips.mkdir()
    opts = ["-c:v", "libx264", "-preset", "veryfast", "-crf", str(cfg["crf"])]
    summary = dict(project_id=key, clips=[])
    ref = selections[0][0]
    same = all(all(row[k] == ref[k] for k in ("width", "height", "dar", "fps"))
               for row, _ in selections)
    parts = []
    with tempfile.TemporaryDirectory(dir=output) as temp:
        for i, (row, item) in enumerate(selections, 1):
            print(f"[{i}/{len(selections)}]", item["source"], flush=True)
            part = clips / f"{i:03}.mov"
            src = root / item["source"]
            duration = item["end"]-item["start"]
            c.segment(src, row, item["start"], duration, part, "pad=ceil(iw/2)*2:ceil(ih/2)*2",
                      opts + ["-fps_mode:v", "vfr"], 2)
            item.update(file="clips/"+part.name, actual_seconds=c.probe(part)["duration"])
            summary["clips"].append(item)
            if not same:
                part = Path(temp) / part.name
                canvas = (1080, 1920) if ref["dar"] < 1 else (1920, 1080)
                vf = c.fit(row, *canvas) + ",fps=30"
                c.segment(src, row, item["start"], duration, part, vf, opts, 2)
            parts.append(part)
        merged = output / "highlights.mp4"
        c.join(parts, merged, 256)
        summary["duration"] = c.probe(merged)["duration"]
        summary["mixed_formats"] = not same
        c.save(output / "highlights.json", summary)
    print(f"合并时长 {summary['duration']:.2f} 秒")
    return output


if __name__ == "__main__":
    c.main(cut, False)
