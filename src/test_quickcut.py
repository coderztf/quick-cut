import tempfile
import unittest
from pathlib import Path

import common as c
import prepare
import cut


class TestQuickCut(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "亲子 vlog"
        self.root.mkdir()
        c.STATE = Path(tmp.name) / "state"
        self.cfg = dict(c.load(c.BASE / "config.json"), min_seconds=1, max_mb=1,
                        video_kbps=1500, preview_encoder="cpu")

    def make(self, name, size, seconds, rate, audio=False):
        extra = ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"] if audio else []
        c.ff("-f", "lavfi", "-i", f"testsrc2=size={size}:rate={rate}", *extra,
             "-t", seconds, "-c:v", "libx264", "-c:a", "aac", self.root / name)

    def test_roundtrip(self):
        self.make("a.mp4", "180x320", 6.25, 24, True)
        self.make("b.mp4", "320x180", 2, 30)
        self.make("short.mp4", "160x90", 1, 24)
        folder = prepare.prepare(self.root, self.cfg)
        mapping = c.load(folder / "mapping.json")
        self.assertGreater(len(mapping["previews"]), 1)
        for vol in mapping["previews"]:
            p = folder / vol["file"]
            self.assertLessEqual(p.stat().st_size, 1000000)
            self.assertAlmostEqual(c.probe(p)["duration"], vol["segments"][-1]["end"], delta=.03)
        key = mapping["project_id"]
        state = c.load(c.STATE / (key+".json"))
        self.assertEqual(len(state["rows"]), 2)
        v = mapping["previews"][1]
        self.assertEqual(v["segments"][0]["source_start"], 4.5)
        plan = dict(project_id=key, clips=[dict(preview=v["file"], start=.25, end=2.5)])
        resolved = cut.resolve(plan, state)
        self.assertEqual(len(resolved), 2)
        self.assertEqual(resolved[0][1]["start"], 4.75)
        self.assertEqual(resolved[1][1]["end"], .75)
        path = self.root / "highlights.json"
        c.save(path, plan)
        out = cut.cut(path, self.cfg)
        self.assertEqual(c.probe(out/"clips/001.mov")["width"], 180)
        self.assertEqual(c.probe(out/"clips/002.mov")["width"], 320)
        self.assertAlmostEqual(c.probe(out/"highlights.mp4")["duration"], 2.25, delta=.1)
        c.ff("-i", out/"highlights.mp4", "-f", "null", "-")
        self.assertEqual(len(prepare.scan(self.root, 1)), 2)
        for bad in ["../unsafe.mp4", "short.mp4"]:
            with self.assertRaises(KeyError):
                cut.resolve(dict(clips=[dict(source=bad, start=0, end=1)]), state)
        with self.assertRaises(ValueError):
            cut.resolve(dict(clips=[dict(source="a.mp4", start=0, end=10)]), state)
        (self.root/"b.mp4").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            cut.resolve(plan, state)

    def test_same(self):
        self.make("a.mp4", "180x320", 3.04, 24, True)
        folder = prepare.prepare(self.root, self.cfg)
        key = c.load(folder/"mapping.json")["project_id"]
        path = self.root / "plan.json"
        c.save(path, dict(project_id=key, clips=[dict(source="a.mp4", start=t, end=t+.75)
                                                for t in (1.2, .2)]))
        video = cut.cut(path, self.cfg)/"highlights.mp4"
        self.assertAlmostEqual(c.probe(video)["duration"], 1.5, delta=.09)
        self.assertEqual(c.probe(video)["fps"], "24/1")
        self.assertTrue(c.probe(video)["audio"])
        c.ff("-i", video, "-f", "null", "-")
