"""Film generated campuses and native v1.9 maps without writing to the supplied .blend."""

from __future__ import annotations

import math
from campus_core import WEATHERS, Problem
from surfaces import WEATHER

# Native v1.9 keeps its own preset order. Never substitute night with a rainstorm.
NATIVE = {"clear": 1, "cloud": 1, "overcast": 3, "mist": 5, "sunset": 6, "rain": 4}
PRESET = "01 天气预设"
DUSK = "12 日暮过渡"
EV = "14 摄影补偿"
INDOOR = "CS · 室内镜头"


class FilmLook:
    def __init__(self, sc):
        self.sc = sc
        self.weather = WEATHER if WEATHER in sc else PRESET if PRESET in sc else None
        self.managed = "CS · 光影版本" in sc
        self.defaults = {
            key: sc[key] for key in (self.weather, DUSK, EV, INDOOR, "02 云量") if key and key in sc
        }

    def reset(self, cut):
        sc = self.sc
        for key, value in self.defaults.items():
            sc[key] = value
        name = cut.get("weather")
        if name and self.weather is None:
            raise Problem("此场景没有可识别的天气控制")
        if self.weather == WEATHER and name:
            sc[WEATHER] = WEATHERS.index(name) + 1
        if self.weather == PRESET and name:
            if name not in NATIVE:
                raise Problem("原地图没有独立夜景档，请用 sunset 或保留原机位时序。")
            sc[PRESET] = NATIVE[name]
            if name == "cloud" and "02 云量" in sc:
                sc["02 云量"] = 1.32
        if ("dusk" in cut or "exposure" in cut) and (DUSK not in sc or EV not in sc):
            raise Problem("日暮过渡与摄影补偿需飞行光影版场景")
        if INDOOR in sc:
            sc[INDOOR] = cut["type"] == "walk"
        sc.update_tag()
        sc.frame_set(sc.frame_current)

    def frame(self, cut, t):
        sc = self.sc
        if "dusk" in cut:
            a, b = cut["dusk"]
            sc[DUSK] = a + (b - a) * t
        if "exposure" in cut:
            sc[EV] = cut["exposure"]
        sc.update_tag()

    def current_weather(self):
        if self.weather == PRESET:
            return int(self.sc[PRESET] or self.sc.get("天气时序", 1))
        return int(self.sc.get(WEATHER, 1))


def measured_shutters(poses, aspect, ground):
    """Nine 3D reference points, 62nd-percentile flow over ±5 frames, restricted to one cut."""
    import numpy as np

    speed = {}
    for i, (p, R, fl) in poses.items():
        rays = (
            np.array(
                [
                    [x * 36.0 / fl, y * 36.0 / (fl * aspect), -1.0]
                    for x in (-0.32, 0.0, 0.32)
                    for y in (-0.31, 0.0, 0.31)
                ]
            )
            @ R.T
        )
        height = p[2] - ground
        dist = np.minimum(height / np.maximum(0.011, -rays[:, 2]), max(92.0, height * 3.5))
        points = p + rays * np.maximum(dist[:, None], 72.0)
        projected = []
        for other in (i - 1, i + 1):
            a, r, lens = poses.get(other, poses[i])
            u = (points - a) @ r
            projected.append(-u[:, :2] / np.minimum(-0.001, u[:, 2, None]) * (3840.0 * lens / 36.0))
        speed[i] = float(np.percentile(np.linalg.norm(0.5 * (projected[1] - projected[0]), axis=1), 62))
    result = {}
    for f in poses:
        flow = (
            sum(w * speed.get(f + k, 0.0) for k, w in zip(range(-4, 5), (1, 2, 3, 4, 5, 4, 3, 2, 1))) / 25.0
        )
        result[f] = max(0.089, min(0.5, 1.0 / math.sqrt(4.0 + (max(0.0, flow - 12.0) / 11.5) ** 2)))
    return result


def animate_shutter(sc, cam, cut, draw):
    """Bake the temporary camera only. Never interpolate across a marker or a source-camera cut."""
    if cut["type"] in {"camera", "still", "compare"} or len(cut["frames"]) < 2:
        return {}
    import numpy as np

    poses = {}
    span = cut["limit"] - cut["first"] - 1
    previous = None
    for frame in cut["frames"]:
        draw((frame - cut["first"]) / span)
        if cam.data.type != "PERSP":
            cam.animation_data_clear()
            cam.data.animation_data_clear()
            return {}
        rotation = cam.rotation_quaternion.copy()
        if previous and previous.dot(rotation) < 0:
            rotation.negate()
            cam.rotation_quaternion = rotation
        previous = rotation
        poses[frame] = (
            np.array(cam.location),
            np.array(rotation.to_matrix()),
            cam.data.lens * 36.0 / cam.data.sensor_width,
        )
        for obj, key in [(cam, "location"), (cam, "rotation_quaternion"), (cam.data, "lens")]:
            obj.keyframe_insert(key, frame=frame + 1)
    ground = cut.get("building", {}).get("center", (0.0, 0.0, 0.0))[2]
    return measured_shutters(poses, sc.render.resolution_x / sc.render.resolution_y, ground)
