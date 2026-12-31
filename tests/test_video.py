"""Synthetic productions with no campus source media · Polaris_Limerence."""

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from campus_core import Problem, compile_plan
from film import resolve_models
from importer import decode_anchors, flight, montage, seconds
from layout import Project
from motion import flight_motion, path_motion, walk_motion
from project import example
from reports import register
from story import choose_frames, compile_story, timecode, write_story


def options(**attrs):
    return SimpleNamespace(
        **{
            "fps": None,
            "size": None,
            "proof": False,
            "final": False,
            "engine": "studio",
            "model": [],
            "blend": None,
            **attrs,
        }
    )


def simple_video(**values):
    return {
        "schema": 1,
        "name": "西湖学校",
        "video": {
            "fps": 24,
            "shots": [
                {"type": "path", "duration": 2.1, "caption": "看山", "eye": [100, 40, 5], "look": [0, 0, 3]}
            ],
            **values,
        },
    }


class ShotList(unittest.TestCase):
    def test_flight_profile(self):
        from campus_core import look_settings

        settings = look_settings({})
        self.assertEqual((settings["profile"], settings["garden"], settings["wind"]), ("flight", 1, 3.6))
        for bad in (
            {"dusk": 1.1},
            {"garden": 1.5},
            {"wind": -1},
            {"flight": 1},
            {"profile": "?"},
            {"exposure": 5},
            {"sky": 1},
        ):
            with self.subTest(settings=bad), self.assertRaises(Problem):
                look_settings({"look": bad})
        self.assertEqual(look_settings({"look": {"profile": "classic"}})["profile"], "classic")

    def test_day_to_dusk(self):
        raw = simple_video()
        shot = raw["video"]["shots"][0]
        shot.update(dusk=[0, 0.8], exposure=0.15)
        first = compile_story(raw, Path("."), options())["cuts"][0]
        self.assertEqual((first["dusk"], first["weather"], first["exposure"]), ([0, 0.8], "clear", 0.15))
        for bad in (
            {"dusk": [0, 1, 2]},
            {"dusk": -0.01},
            {"dusk": [False, 1]},
            {"weather": "rain", "dusk": 0.5},
        ):
            with self.subTest(shot=bad), self.assertRaises(Problem):
                shot.update(bad)
                compile_story(raw, Path("."), options())

    def test_foreign_plan_as_data(self):
        camera = {
            "机位代号": "H05",
            "名称": "前院",
            "原焦距mm": "34",
            "机位X(m)": "0",
            "机位Y(m)": "2",
            "机位Z(m)": "3",
            "目标X(m)": "0",
            "目标Y(m)": "0",
            "目标Z(m)": "1",
        }
        cut = {
            "入点秒": "0",
            "出点秒（不含）": "2",
            "镜头": "穿过前院",
            "源机位（示例）": "H05 → Y07",
            "源文件帧（顺序对应）": "5 / 7",
            "屏幕文字": "留白",
            "建议焦距（mm）": "27",
            "运镜与剪辑": "纯文本",
        }
        video = montage([cut], [camera, {**camera, "机位代号": "Y07"}])
        story = compile_story(simple_video(**video), Path("."), options())
        self.assertEqual(story["total"], 60)
        self.assertEqual(len(story["cuts"]), 2)
        self.assertEqual(story["shots"][0]["caption"], "")
        self.assertEqual(story["cuts"][1]["model"], "Y")
        mapping, batches = choose_frames(story)
        self.assertEqual(set(mapping), set(range(60)))
        self.assertEqual(batches["H"][0]["frames"][-1], 29)
        self.assertRaises(Problem, montage, [cut], [camera])
        with self.assertRaises(Problem):
            montage([{**cut, "入点秒": "1"}], [camera])

    def test_timed_labels(self):
        for text, value in [("01:54", 114), ("00:35:12", 35.4), ("12.6", 12.6)]:
            self.assertAlmostEqual(seconds(text), value)
        with self.assertRaises(Problem):
            seconds("01:01:30")
        self.assertEqual(decode_anchors("A07 -1.25,42 C11"), ["A07", [-1.25, 42.0], "C11"])
        segments = [
            {
                "段落": "A01",
                "入点": "00:00",
                "出点（不含）": "00:04",
                "镜头": "平台",
                "楼名依次出现": "一号楼",
                "运镜": "向前",
                "地面视线锚点（非相机）": "A01 0,5 A03",
                "相对地面建议高度 m": "40→70→50",
            }
        ]
        labels = [
            {
                "段落": "A01",
                "主标出现": "00:00:18",
                "主标退出（不含）": "00:02:15",
                "楼名或地点": "一号楼",
                "对应锚点或区域": "A01",
                "短说明（有余位时使用）": "沿河",
            }
        ]
        movie = flight(segments, labels, [], 30)
        s = compile_story(simple_video(**movie), Path("."), options(fps=24))
        self.assertEqual(s["total"], 96)
        self.assertEqual(s["labels"][0]["start"], 14)
        self.assertEqual(s["labels"][0]["end"], 60)
        self.assertEqual(s["cuts"][0]["heights"], [40.0, 70.0, 50.0])

    def test_rounding(self):
        videos = simple_video(
            shots=[{"type": "still", "target": "A", "duration": 0.11} for _ in range(100)]
        )
        s = compile_story(videos, Path("."), options())
        self.assertEqual(s["total"], 264)
        for a, b in zip(s["shots"], s["shots"][1:]):
            self.assertEqual(a["limit"], b["first"])
        self.assertEqual(timecode(90003, 25), "01:00:00,120")

    def test_resolution_and_sources(self):
        resource = Path(".")
        for q in [
            options(size="1025x768"),
            options(size="3840x2160"),
            options(size="1920x0"),
            options(size="4000x2250", proof=True),
        ]:
            with self.assertRaises(Problem):
                compile_story(simple_video(), resource, q)
        self.assertEqual(
            compile_story(simple_video(), resource, options(final=True, size="3840x2160"))["width"], 3840
        )
        with self.assertRaises(Problem):
            compile_story(simple_video(audio="../secret.mp3"), resource, options())
        with self.assertRaises(Problem):
            compile_story(
                simple_video(matches=[{"start": 0, "end": 2, "photo": "https://example.org/a.png"}]),
                resource,
                options(),
            )
        bad = simple_video(shots=[{"type": "walk", "room": "999", "target": "X"}])
        self.assertRaises(Problem, compile_story, bad, resource, options())
        self.assertRaises(
            Problem, compile_story, simple_video(shots=[{"type": "transition"}]), resource, options()
        )

    def test_actual_sources_required_for_final(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp) / "index.json"
            p.write_text("{}")
            registry = {"A": [{"type": "flight"}]}
            self.assertRaises(Problem, resolve_models, options(model=["A=" + str(p)]), registry)
            sources = resolve_models(options(proof=True, model=["A=" + str(p)]), registry)
            self.assertEqual(list(sources), [p.resolve()])
            self.assertRaises(Problem, resolve_models, options(), registry)

    def test_full_story(self):
        raw = example()
        plan = compile_plan(raw)
        data = register(plan)
        story = compile_story(raw, Path("."), options(), plan, data)
        self.assertEqual(story["total"], 28 * 24)
        self.assertEqual(len(story["cuts"]), 6)
        self.assertEqual(story["alerts"], [])
        shot = story["cuts"][2]
        eye, _, _, _ = walk_motion(shot)(0.0)
        self.assertAlmostEqual(eye[2], 1.58)
        self.assertEqual(walk_motion(shot)(1.0)[0], tuple(shot["points"][-1]))
        proof = compile_story(raw, Path("."), options(proof=True), plan, data)
        frames, groups = choose_frames(proof)
        self.assertEqual(len(frames), 72)
        self.assertEqual(len(set(frames.values())), 18)
        self.assertEqual(set(groups), {"main"})
        with TemporaryDirectory() as tmp:
            write_story(story, Path(tmp))
            subtitles = (Path(tmp) / "字幕.srt").read_text("utf8")
            self.assertIn("Polaris_Limerence", subtitles)
            self.assertIn("00:00:28,000", subtitles)

    def test_camera_basis(self):
        pose = ([0.0, -8.0, 5.0], [0.0, 0.0, 0.0], 26, None)
        transform = Project(pose, 1280, 720)
        x, y, z = transform.project((0.0, 0.0, 0.0))
        self.assertAlmostEqual(x, 640)
        self.assertAlmostEqual(y, 360)
        self.assertGreater(z, 0)
        view = path_motion(
            {
                "poses": [{"eye": pose[0], "look": pose[1], "lens": 26, "ortho_scale": 20, "ortho": False}],
                "drift": 0,
            }
        )
        self.assertEqual(view(0.3)[0], tuple(pose[0]))
        index = SimpleNamespace(anchor=lambda a, model: a)
        action = flight_motion(
            {
                "anchors": [[0, 0, 0], [80, 0, 0], [80, 30, 0]],
                "model": "A",
                "heights": [70.0, 90.0, 80.0],
                "lens": 26,
                "distance": 0,
            },
            index,
        )
        self.assertAlmostEqual(action(0.5)[0][2], 90.0)
        self.assertLess(action(0.0)[0][0], 0)


if __name__ == "__main__":
    unittest.main()
