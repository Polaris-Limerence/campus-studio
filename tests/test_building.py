"""Campus Studio public contract tests · Polaris_Limerence."""

import csv
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from architecture import build_geometry
from campus_core import Problem, USES, asset, calibration, compile_plan, enu, output_path, rectangle, table
from geometry import HEAD, MAX_STEP, check, passage
from landscape import site_mesh
from project import example
from reports import embed, names, register


def school(**overrides):
    b = {"id": "LA", "name": "示例楼", "size": [21, 15], "center": [0, 0], "levels": 2, **overrides}
    return {"schema": 1, "name": "示例学院", "campuses": [{"id": "S", "name": "东校区", "buildings": [b]}]}


def building(**overrides):
    return compile_plan(school(**overrides))["sites"][0]["buildings"][0]


class Survey(unittest.TestCase):
    def test_pixel_axes(self):
        world, info = calibration(
            {
                "origin": [140, 170],
                "reference": [140, 70],
                "meters": 30,
                "bearing": 90,
                "checks": [{"a": [100, 30], "b": [200, 30], "meters": 30}],
            }
        )
        x, y = world([140, 70])
        self.assertAlmostEqual(x, 30)
        self.assertAlmostEqual(y, 0)
        self.assertEqual(info["checks"][0]["error_percent"], 0)

    def test_third_corner_and_orientation(self):
        for pts in [[[1, 2], [13, 2], [9, 10]], [[13, 2], [1, 2], [7, 10]]]:
            b = rectangle(pts)
            self.assertAlmostEqual(b["size"][0], 12)
            self.assertAlmostEqual(b["size"][1], 8)
            self.assertAlmostEqual(b["angle"] % 360, 0)
            self.assertAlmostEqual(b["center"][0], 7)
            self.assertAlmostEqual(b["center"][1], 6)

    def test_annotation_pipeline(self):
        raw = school()
        site = raw["campuses"][0]
        site.pop("buildings")
        site.update(
            calibration={"origin": [0, 80], "reference": [100, 80], "meters": 10},
            annotations=[
                {"kind": "building", "id": "A01", "points": [[0, 80], [160, 80], [10, -56]], "levels": 2},
                {"kind": "tree", "points": [[25, 100]]},
                {"kind": "walk", "points": [[80, 80], [80, 110]]},
                {"kind": "water", "points": [[300, 3], [280, 3], [300, 60]]},
            ],
        )
        plan = compile_plan(raw)
        b = plan["sites"][0]["buildings"][0]
        self.assertAlmostEqual(b["size"][1], 13.6)
        self.assertTrue(plan["alerts"])
        self.assertTrue(len(site_mesh(plan["sites"][0])) > 20)

    def test_origin(self):
        self.assertEqual(enu([0, 0, 0], [0, 0, 0]), [0, 0, 0])
        east, north, h = enu([0.001, 0, 0], [0, 0, 0])
        self.assertAlmostEqual(east, 111.31949, places=4)
        self.assertAlmostEqual(north, 0, places=6)
        self.assertAlmostEqual(h, 0, delta=0.002)
        self.assertAlmostEqual(enu([0, 0.001], [0, 0])[1], 110.57428, places=4)
        self.assertAlmostEqual(enu([113, 27, 109], [113, 27, 100])[2], 9, places=6)

    def test_geographic_pair(self):
        raw = example()
        for i, c in enumerate(raw["campuses"]):
            del c["offset"]
            c.update(location=[112.1 + 0.004 * i, 26.6, 15])
        plan = compile_plan(raw)
        self.assertGreater(plan["sites"][1]["offset"][0], 350)
        self.assertLess(plan["sites"][1]["offset"][0], 450)
        singles, unions = names(plan)
        self.assertEqual(len(singles + unions), 4)
        self.assertTrue(all("v1.0（" in row["file"] for row in singles + unions))

    def test_block_bad_measurements(self):
        raw = example()
        del raw["campuses"][1]["offset"]
        with self.assertRaises(Problem):
            compile_plan(raw)
        for overrides in [
            {"levels": True},
            {"size": [20, 4]},
            {"center": [math.nan, 5]},
            {"facade_color": "blue"},
            {"levels": 0},
            {"style": "unknown"},
            {"id": "../file"},
            {"source": "C:/Users/person/private.png"},
        ]:
            with self.subTest(overrides=overrides), self.assertRaises(Problem):
                building(**overrides)
        raw = school()
        c = raw["campuses"][0]
        c["buildings"].append(
            {"id": "LB", "name": "另一栋", "center": [4, 3], "angle": 30, "size": [14, 14]}
        )
        with self.assertRaisesRegex(Problem, "轮廓相交"):
            compile_plan(raw)
        with self.assertRaises(Problem):
            calibration({"origin": [10, 10], "reference": [10, 10], "meters": 100})


class Geometry(unittest.TestCase):
    def test_fixture_all_rooms(self):
        plan = compile_plan(example())
        data = register(plan)
        self.assertEqual(data["summary"]["rooms"], 168)
        self.assertEqual(data["summary"]["buildings"], 20)
        for tag, net in data["models"].items():
            for room in net["rooms"]:
                route = passage(net, room)
                self.assertEqual(route[0], net["nodes"]["entrance"][:3])
                self.assertEqual(route[-1], net["nodes"][net["rooms"][room]["node"]][:3])
                self.assertTrue(all(abs(p[2] - q[2]) <= MAX_STEP for p, q in zip(route, route[1:])))
            if net["rooms"]:
                self.assertGreaterEqual(net["checks"]["min_headroom"], HEAD)
        self.assertEqual(data["models"]["A01"]["rooms"]["205"]["label"], "古籍阅览室")

    def test_all_uses_and_closed_street(self):
        for use in USES:
            with self.subTest(use=use):
                b = building(use=use, levels=1)
                draft, net = build_geometry(b)
                self.assertTrue(len(draft) > 0)
                self.assertEqual(bool(net["rooms"]), use not in {"park", "street", "gate"})
                if use != "park":
                    self.assertTrue(
                        any(item[1] == "Polaris_Limerence" and item[-1] for item in draft.labels)
                    )
        _, net = build_geometry(building(inside=False))
        self.assertFalse(net["rooms"])

    def test_small_hut_and_pocket_door(self):
        _, net = build_geometry(building(size=[2.5, 3.5], levels=1))
        self.assertEqual(list(net["rooms"]), ["101"])
        self.assertGreater(net["checks"]["min_door"], 1.2)
        with self.assertRaises(Problem):
            build_geometry(building(room_names={"999": "不存在"}))

    def test_routes_fail_on_solid_wall(self):
        draft, _ = build_geometry(building())
        draft.box("brick", 0, -4.0, 0, 1.0, 0.25, 2.7)
        with self.assertRaisesRegex(Problem, "通行净空不足"):
            check(draft)

    def test_routes_fail_on_hole(self):
        draft, _ = build_geometry(building())
        draft.solid = [(*row[:-1], False) if row[-1] and row[2] < 0 else row for row in draft.solid]
        with self.assertRaisesRegex(Problem, "缺少落脚面"):
            check(draft)


class PlainData(unittest.TestCase):
    def test_project_paths(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "photo.jpg").write_bytes(b"fixture")
            self.assertEqual(asset(p, "photo.jpg", {".jpg"}), p.resolve() / "photo.jpg")
            for name in ["../photo.jpg", str((p / "photo.jpg").absolute()), "https://example.org/test.jpg"]:
                with self.assertRaises(Problem):
                    asset(p, name)
            with self.assertRaises(Problem):
                output_path(p)

    def test_formula_and_html_are_data(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp)
            table(p / "test.csv", ["名称"], [["=B3"]])
            with (p / "test.csv").open(encoding="utf-8-sig") as f:
                row = list(csv.reader(f))[1]
                self.assertEqual(row, ["'=B3", "Polaris_Limerence"])
            embed(
                "routes.html", "__CAMPUS_ROUTES__", {"project": "</script><script>bad()"}, p / "index.html"
            )
            html = (p / "index.html").read_text("utf8")
            self.assertNotIn("</script><script>bad()", html)
            self.assertIn("\\u003c/script", html)


if __name__ == "__main__":
    unittest.main()
