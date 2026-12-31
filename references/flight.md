# v1.9 写实光影与面材

从 Campus Studio v1.1.0 起，新建项目默认启用。使用 Blender 5.3.1 可以获得本版测试过的完整合成效果。现有项目用同一个 `build` 命令输出到新目录。两张单图、联动和独立合并版均从同一份项目数据取值。

## 看一组日暮对照

1. 执行 `python scripts/campus.py demo --no-film -o ../写实例子`，打开双校区独立版，选取图书馆附近的构图。
2. 选择场景属性 → 自定义属性。设 `CS · 天气` 为 1。先将 `12 日暮过渡` 设为 0，按 F12 查看午后。保持机位不变，设为 1 再看暮色。循环播放时间轴可观察湖面风纹。
3. 把天气改成 6 并调节 `06 地面积水`。把 `11 写实面材` 关闭可对照基础材质，原着色网络接在新增节点组的第一个输入。工作台模式只供排镜。
4. 查看 `模型复检.json` 的 `files[].look`，里面有实际材质种类、两张内嵌天空、分层灯数、园林对象数和重开后的光照测试。`rig_tests` 每行依次为天气编号、过渡值、材质开关、太阳强度和图书馆额外照明功率之和。

## 设置默认值

在 `project.json` 顶层加入 `look`。省略时使用下列默认值。`profile` 改成 `classic` 可生成只使用基础材质和原程序天空的轻量模型。用完整版示例切换到轻量模式并拍片时，请同时移除镜头里的 `dusk` 和 `exposure`，这两项需要飞行版的场景属性。

```json
{
  "weather": "clear",
  "look": {
    "profile": "flight",
    "flight": true,
    "materials": true,
    "dusk": 0,
    "garden": 1,
    "exposure": 0,
    "wind": 3.6,
    "haze": 1,
    "wetness": -1,
    "cloud": 1,
    "azimuth": 0,
    "sun": 1,
    "library_lights": true
  }
}
```

| 场景属性 | JSON 字段与用法 |
| --- | --- |
| CS · 天气 | `weather` 沿用 1 晴、2 云、3 阴、4 薄雾、5 日落、6 雨后、7 夜间 |
| 02 云量、03 天空转向 | `cloud` 0–1.6，1 为标准全景，`azimuth` −360° 到 360°，日照、天空与倒影同步旋转 |
| 04 风速、05 空气透视 | `wind` 0–60 m/s，0 停止风纹。`haze` 0–3，0 关闭距离雾 |
| 06 地面积水、07 日光 | `wetness` 负值自动，0–1 手动干湿。`sun` 0–4 控制日照倍率 |
| 10 飞行光影、11 写实面材 | `flight` 切换晴天与暮色的全景光和合成。`materials` 切换材质。其他天气保留原天空 |
| 12 日暮过渡 | `dusk` 从 0 到 1，可插关键帧。天气 5 直接取暮色 |
| 13 园林细节 | `garden` 0 基础树形，1 增加渲染近景细节，2 视口也显示。细叶 118 米，地被 98 米 |
| 14 摄影补偿 | `exposure` −4 至 +4 EV，叠加在飞行方案上 |
| CS · 分层照明 | `library_lights` 对有室内的图书馆按实际层数布置灯面，走访镜头关闭额外补光 |

**材质**　按用途选择砖石分缝、涂层、混凝土、沥青磨损、运动场、草地、木质树皮和薄叶透光等网络。以米制坐标计算两层凹凸和粗糙度。玻璃用菲涅耳反射，外景空壳使用不透视的幕墙。湖面折射率 1.333，四维噪声只影响法线。使用新校区的道路和植树位置，未导入南华大学的原始路网遮罩、机位、室内或专用标牌。

**摄影**　双 8K HDR，太阳高度 31° 至 16°，日照 4.3 至 0.647，天光 0.885 至 0.58。AgX 中高对比度，日暮曝光 +0.48 至 +0.34 EV。相机深度与雾通道联合限制玻璃白边，按高度调节 32 米起点和 4,800 米参考深度。玻璃遮罩局部降噪，保留墙面纹理，最后叠加轻微泛光。Blender 4.x 降级为场景曝光。F12 默认 1920 × 1080、16 位 RGB PNG、24 次自适应采样、OIDN 和 30 fps。预览和视频的采样分别设置。

## 拍摄

`video.shots` 里的单个镜头可写成下方示例。日暮过渡自动选择晴天，值可为定值或起止两值。`exposure` 按镜头覆盖。离开镜头恢复原场景值。

```json
{"target":"A01","type":"orbit","duration":6,"dusk":[0,1],"exposure":0.1}
```

```sh
python scripts/campus.py build ../项目 --out ../成果 --film --engine cycles --proof --samples 4 --size 640x360
python scripts/campus.py film ../项目 --blend ../独立版.blend --out ../影片 --engine cycles --final --motion-blur
```

连续运镜可选 `--motion-blur`，根据前后五帧内九个参照点的投影速度调节 0.089–0.5 帧快门。分镜快检、静帧、实拍对照和指定原相机镜头不自动插值。`--final` 下飞行版 Cycles 按图书馆、校门、航拍和其他镜头分别使用 60、37、40、34 次采样，`--samples` 优先。`相机与标注.json` 记录实际快门、合成开关、采样与机位。

对已有成果 v1.9，`film` 识别原生 `01 天气预设`。原地图的暮色是 6、雨后是 4，与新建场景的编号不同。没有夜间档时显式传入 `night` 会报错。保留时序时省略天气选项。程序只在临时进程中调整拍摄参数。

## 贴图来源

`assets/flight` 里的环境与表面素材来自原工程使用的 [Poly Haven CC0 素材](https://polyhaven.com/license)，以原文件字节随项目提供。两张天空经过原视频工程的方向、太阳和光色处理。以下列出源作品和作者。

- [Kloofendal 48d Partly Cloudy](https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky) · Greg Zaal、Jarod Guest
- [Aerial Asphalt 01](https://polyhaven.com/a/aerial_asphalt_01) · Rob Tuytel
- [Leafy Grass](https://polyhaven.com/a/leafy_grass) · Charlotte Baglioni
- [Brushed Concrete](https://polyhaven.com/a/brushed_concrete) · Rob Tuytel
- [Concrete Wall 008](https://polyhaven.com/a/concrete_wall_008) · Rob Tuytel

节点、场景适配与分发工具由 Polaris_Limerence 制作。