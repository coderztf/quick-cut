from pathlib import Path
import math
import subprocess
import sys
import tempfile
import uuid

import common as c


def scan(root, minimum):
    rows = []
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if any(p.startswith(".") or p == "_QuickCut" for p in rel.parts):
            continue
        if path.suffix.lower() not in {".mov", ".mp4", ".m4v", ".mkv", ".avi", ".mts", ".webm"}:
            continue
        if not path.is_file() or path.is_symlink() or root not in path.resolve().parents:
            continue
        try:
            meta = c.probe(path)
        except (ValueError, KeyError, subprocess.CalledProcessError):
            print("无法读取，跳过", rel)
            continue
        if meta["duration"] > minimum:
            rows.append(dict(source=rel.as_posix(), signature=c.signature(path), **meta))
    if not rows:
        raise ValueError(f"没有超过 {minimum} 秒的可用视频")
    return rows


def prepare(root, cfg):
    fps, limit = cfg["fps"], int(cfg["max_mb"]*1000000)
    vb, ab = cfg["video_kbps"], cfg["audio_kbps"]
    if fps not in (4, 5, 6, 8, 10, 12, 15, 20, 24, 25, 30) or min(vb, ab) <= 0 or limit < 1000000:
        raise ValueError("请检查配置中的帧率、码率和大小上限")
    rows = scan(root, cfg["min_seconds"])
    key = uuid.uuid4().hex
    dest = root / "_QuickCut" / key[:10] / "preview"
    dest.mkdir(parents=True)
    mapping = dict(project_id=key, units="seconds", previews=[])
    cap = int(limit*8*0.89/((vb+ab)*1000)*fps)
    if cap < 2:
        raise ValueError("单卷太小")
    hw = cfg["preview_encoder"] == "auto" and sys.platform == "darwin"
    size = (360, 640) if sum(r["duration"] * (1 if r["dar"] < 1 else -1) for r in rows) >= 0 else (640, 360)
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        work = Path(tmp)
        parts, spans = [], []
        ticks = 0

        def flush():
            nonlocal ticks
            if not parts:
                return
            name = f"preview_{len(mapping['previews'])+1:03}.mp4"
            out = dest / name
            c.join(parts, out, ab)
            if out.stat().st_size > limit:
                out.unlink()
                raise ValueError("封装超过上限，请降低码率或增大单卷上限")
            mapping["previews"].append(dict(file=name, segments=spans.copy()))
            for part in parts:
                part.unlink()
            parts.clear()
            spans.clear()
            ticks = 0

        def encode(row, start, frames):
            nonlocal ticks, hw
            part = work / f"{len(parts):05}.mov"
            vf = c.fit(row, *size) + f",fps={fps}:start_time=0,tpad=stop_mode=clone:stop_duration=1"
            def render():
                codec = ["-c:v", "h264_videotoolbox"] if hw else [
                    "-c:v", "libx264", "-preset", "veryfast", "-maxrate", f"{vb}k", "-bufsize", f"{vb*2}k"]
                c.segment(root / row["source"], row, start, frames/fps, part, vf,
                          codec + ["-b:v", f"{vb}k", "-g", str(2*fps), "-bf", "0"], 1)
            try:
                render()
            except subprocess.CalledProcessError:
                if not hw:
                    raise
                print("硬件编码失败，切换到 libx264")
                hw = False
                part.unlink(missing_ok=True)
                render()
            # PCM intermediates are larger than AAC. Budget actual video payload plus AAC overhead.
            cost = max(0, part.stat().st_size - 96000*frames/fps) + ab*125*frames/fps
            if cost > limit*0.93:
                part.unlink()
                if frames < 2:
                    raise ValueError("单帧超过限制")
                half = frames//2
                encode(row, start, half)
                encode(row, start+half/fps, frames-half)
                return
            if parts and sum(p["budget"] for p in spans)+cost > limit*0.93:
                flush()
                part = part.rename(work / "00000.mov")
            parts.append(part)
            spans.append(dict(source=row["source"], start=ticks/fps, end=(ticks+frames)/fps,
                              source_start=start, source_end=min(row["duration"], start+frames/fps),
                              budget=cost))
            ticks += frames
            if ticks >= cap:
                flush()

        for i, row in enumerate(rows, 1):
            print(f"[{i}/{len(rows)}]", row["source"], flush=True)
            done, total = 0, math.ceil(row["duration"]*fps)
            while done < total:
                count = min(total-done, cap-ticks)
                encode(row, done/fps, count)
                done += count
        flush()
    for volume in mapping["previews"]:
        for span in volume["segments"]:
            del span["budget"]
    mapping["clip_example"] = dict(project_id=key, clips=[dict(preview="preview_001.mp4", start=1.5, end=5.25, reason="示例，请按实际内容替换")])
    c.save(dest / "mapping.json", mapping)
    c.STATE.mkdir(parents=True, exist_ok=True)
    c.save(c.STATE / (key+".json"), dict(root=str(root), rows=rows, mapping=mapping))
    print("请上传 preview 目录中的所有 MP4 和 mapping.json。原片请保留在原位置。")
    return dest


if __name__ == "__main__":
    c.main(prepare, True)
