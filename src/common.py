import math
import json
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

BASE = Path(__file__).resolve().parent
STATE = Path.home() / "Library/Application Support/QuickCut"


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def run(*args):
    return subprocess.check_output(list(map(str, args)), text=True)


def ff(*args):
    run("ffmpeg", "-nostdin", "-v", "error", "-xerror", "-n", *args)


def probe(path):
    data = json.loads(run("ffprobe", "-v", "error", "-show_streams",
                          "-show_format", "-of", "json", path))
    streams = data["streams"]
    v = next((s for s in streams if s["codec_type"] == "video"
              and not s.get("disposition", {}).get("attached_pic")), None)
    if not v:
        raise ValueError(f"无可用画面 {path}")
    w, h = v["width"], v["height"]
    sar = v.get("sample_aspect_ratio", "1:1")
    ratio = Fraction(sar.replace(":", "/")) if sar not in ("N/A", "0:1") else 1
    rot = next((d["rotation"] for d in v.get("side_data_list", []) if "rotation" in d),
               v.get("tags", {}).get("rotate", 0))
    if abs(int(rot)) % 180 == 90:
        w, h, ratio = h, w, 1 / ratio
    dur = float(v.get("duration") or data["format"]["duration"])
    if not math.isfinite(dur) or dur <= 0:
        raise ValueError(f"时长异常 {path}")
    return dict(duration=dur, width=w, height=h, dar=float(w*ratio/h),
                fps=v["avg_frame_rate"], audio=any(s["codec_type"] == "audio" for s in streams),
                hdr=v.get("color_transfer") in ("smpte2084", "arib-std-b67"))


def fit(meta, width, height):
    dar = meta["dar"]
    w = max(2, 2*round(min(width, height*dar)/2))
    h = max(2, 2*round(min(height, width/dar)/2))
    return f"scale={w}:{h}:flags=lanczos,setsar=1,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2"


def segment(src, meta, start, length, output, video_filter, options, channels):
    # Match each audio track to the exact segment length before concatenation.
    audio = ["-map", "0:a:0"] if meta["audio"] else [
        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-map", "1:a:0"]
    ff("-ss", f"{start:.9f}", "-i", src, *audio, "-map", "0:V:0",
       "-t", f"{length:.9f}", "-map_metadata", "-1", "-map_chapters", "-1",
       "-af", "aresample=48000:async=1:first_pts=0,apad", "-ac", channels,
       "-c:a", "pcm_s16le", "-vf", video_filter, "-pix_fmt", "yuv420p",
       "-video_track_timescale", 90000, *options, output)


def join(parts, output, bitrate):
    # Only internally numbered paths are used in the concat list.
    listing = parts[0].parent / "concat.txt"
    listing.write_text("".join(f"file {p.name}\n" for p in parts))
    ff("-f", "concat", "-safe", 1, "-i", listing, "-map", "0:v", "-map", "0:a",
       "-c:v", "copy", "-c:a", "aac", "-b:a", f"{bitrate}k", "-movflags", "+faststart", output)
    listing.unlink()


def signature(path):
    s = path.stat()
    return [s.st_size, s.st_mtime_ns]


def choose(folder):
    question = 'choose folder with prompt "选择原始素材目录"' if folder else 'choose file with prompt "选择下载的 highlights.json"'
    path = run("osascript", "-e", "POSIX path of (" + question + ")").rstrip("\n")
    return Path(path).resolve()


def main(task, folder):
    try:
        for cmd in ("ffmpeg", "ffprobe"):
            if not shutil.which(cmd):
                raise ValueError("请先安装 FFmpeg，可运行 brew install ffmpeg")
        cfg = load(BASE / "config.json")
        args = sys.argv[1:]
        gui = args == ["--gui"]
        if gui:
            path = choose(folder)
        elif len(args) == 1:
            path = Path(args[0]).expanduser().resolve()
        elif not args and folder:
            path = Path(cfg["source_dir"]).expanduser().resolve()
        else:
            raise ValueError("请传入素材目录或剪辑 JSON 路径")
        result = task(path, cfg)
        print("完成", result)
        if gui:
            subprocess.run(["open", result])
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        sys.exit(f"未完成，请检查输入或上面的 FFmpeg 提示。{exc}")
