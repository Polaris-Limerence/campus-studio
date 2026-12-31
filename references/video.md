# 拍摄校园介绍片

[写实光影与天气设置](flight.md) 介绍默认 look、米制材质、内嵌双全景、日暮过渡和分镜摄影参数。

Campus Studio · Polaris_Limerence

既可以从 [校园工程](../assets/example.json) 生成模型与影片，也可以保留已经建好的 .blend，单独剪辑出片。命令在仓库根目录运行。拍摄使用 Blender 中的真实三维相机。快速的“场景索引”模式只做几何范围与机位预演。

## 路线一　只有一个现成模型

```sh
python scripts/campus.py inspect ../学校.blend --out ../场景清单
```

在 `锚点.csv` 查楼号与局部位置，在 `相机.csv` 查可用机位。在 `场景索引.json` 检查单位、场景、外部库、锚点与时间标记。没有楼号时加 `--all-objects` 导出普通对象，或在 Blender 副本中用空物体设置自定义属性 `编号`。文件必须可信，联动库须齐全。相机坐标按 1 单位 1 米使用，非米制场景请先在副本中转换。

新建 `视频工程/project.json`，把下面的相机名换成真实名称。

```json
{
  "schema": 1,
  "name": "示例大学",
  "author": "作品作者",
  "video": {
    "title": "从校门到书房",
    "subtitle": "沿中轴走进校园",
    "fps": 24,
    "width": 1280,
    "height": 720,
    "shots": [
      {"type":"camera","camera":"Camera","duration":4,"caption":"第一眼校园"},
      {"type":"path","duration":5,"caption":"沿路向前","poses":[
        {"eye":[0,-42,8],"look":[0,0,5],"lens":28},
        {"eye":[0,-21,5],"look":[0,0,5],"lens":28}
      ]}
    ]
  }
}
```

```sh
python scripts/campus.py story ../视频工程 --out ../分镜表
python scripts/campus.py film ../视频工程 --blend ../学校.blend --out ../样片 --proof
python scripts/campus.py film ../视频工程 --blend ../学校.blend --out ../横版 --engine eevee
python scripts/campus.py film ../视频工程 --blend ../学校.blend --out ../竖版 --size 720x1280 --fps 24
```

想立即试用，可以直接指定 `assets/film.json` 和双校区示例的独立版。命令中的文件名要和模型版本一致。

```sh
python scripts/campus.py film assets/film.json --blend "../校园示例/双校区 v1.0（双校区示例·独立版）.blend" --out ../机位样片 --proof
```

## 路线二　把工程和影片一起生成

```sh
python scripts/campus.py build ../学校工程 --out ../校园第一版 --film --proof
```

`build` 将模型文件和影片写入同一套签名范围。`video.shots` 留空时，按校区从校门及主要建筑生成基础镜头。大型学校建议先明确要讲的路线，检查时长和磁盘空间。模型已有后，可直接用 `film` 换镜头，无需反复建模。

走访房间时给 `film` 的项目需含同一版的 `campuses` 和室内参数。示例楼号为 A01。只有视频的项目请不要添加不存在的路线。

```json
{
  "type": "walk", "target": "A01", "room": "205",
  "eye_height": 1.58, "lens": 18, "duration": 21,
  "caption": "古籍阅览室", "text": "从入口沿楼梯到二层。"
}
```

起点在入口，终点在目标房间内。相机沿已检查的路径经过楼梯，视线作平滑过渡。作为初稿可以按路线长度除以每秒 1.6 至 2.1 米估算时长。在转角、门楣和平台逐段看样片。

## 路线三　导入旧执行表

仓库附两套完全虚构的模板，均可用表格软件编辑。导出 UTF-8 CSV，保留表头和文件前缀，注意表格软件自动改写时间码。工具还能读取 GB18030。

```sh
python scripts/campus.py import-plan assets/tables/montage --name 栖川学院 --title 两座校区 --out ../逐镜项目
python scripts/campus.py import-plan assets/tables/flight --name 栖川学院 --title 飞过栖川 --out ../航拍项目
python scripts/campus.py story ../航拍项目 --out ../航拍执行复核
```

| 方案 | 输入 | 导入结果 |
|---|---|---|
| [逐镜模板](../assets/tables/montage) | `01_逐镜执行表.csv` 与 `02_原始机位参数.csv` | 秒数、源机位、视点、目标、建议焦距、正交标记、字幕和制作备注 |
| [航拍模板](../assets/tables/flight) | `01_航拍执行表.csv` | 地面锚点序列、推荐飞行高度、参考机位和校区转场 |
| 楼名时间 | `02_楼名时间表_30fps.csv`，可选 | 精确到源表帧率的楼名与说明。`--rate` 可覆盖文件名中的帧率 |
| 图像对照 | `03_实拍与模型配对.csv`，可选 | 对照时段、版式、对位依据和授权待确认清单 |
| 取景参考 | `04_取景范围核对.csv`，可选 | 输出距离表，保留原有备注，不把距离写成真实可见性 |

### 选择对应的空间

- 一份合并版可用 `--blend`。当原始机位来自不同局部文件时，分别给 `--model H=路径`、`--model Y=路径`。逐镜表用机位代号的前导字母，航拍表用段落名的前导字母。上面的虚构模板对应 A、B。
- 同一镜头中的源机位用箭头分隔。同一模型的机位按给定位置与目标插值，跨模型部分自动切镜，均分该镜头时长。文字运镜说明保留给人审阅，不会自动识别“擦镜”“卡点”或复杂调度。手动安排不等长的跨校区剪辑时，请拆成两个镜头。
- 当两份局部坐标只存在平移，且现在拍合并文件时，可填写 `video.model_offsets`，例如 `{"H":[0,0,0],"Y":[2400,130,0]}`。它作用于数字机位和数字锚点。按编号查得的模型锚点已经是世界坐标，不会重复平移。若还发生旋转或缩放，先换算机位和目标数组。
- 输入 `video.anchor_positions` 可显式提供命名点，示例为 `{"广场":[210,60,2],"A07":[34,72,4]}`。单位为项目总坐标的米。未能解析的航线锚点会报错。普通楼名标签若无锚点，仍可显示文字。
- 照片有明确使用授权时才给导入命令加 `--photos 原照片根目录`。它会根据表中相对路径复制图片到**另建的视频工作区**。省略时保留匹配时段，先只播模型。不会替用户访问链接、下载照片或复制旧模型。

```sh
python scripts/campus.py film ../逐镜项目 --model "A=../东校区.blend" --model "B=../西校区.blend" --out ../逐镜快检 --proof
python scripts/campus.py film ../航拍项目 --blend ../双校区.blend --out ../航拍快检 --proof
```

### 大场景的快速预演

先对每个 .blend 分别运行一次 `inspect`。下次只读 `场景索引.json` 时，普通 Python 即可画出机位朝向和锚点的相对位置，不再加载 Blender 或原网格。只支持 `--proof` 配合默认 `studio`。没有范围框的锚点显示为定位柱。此模式没有真实材质、遮挡、室内或动画。

```sh
python scripts/campus.py film ../航拍项目 --model "A=../东区索引/场景索引.json" --model "B=../西区索引/场景索引.json" --out ../航线预演 --proof
```

## 镜头与时间

每个镜头的 `duration` 为秒。`caption` 是主标题，`text` 是副行，`title` 和 `motion` 可存放制作备注。`lens` 为焦距毫米。`model` 默认 `main`，可与 `--model` 对应。`weather` 可逐镜覆盖校园场景的天气。`target` 接受楼号或对象名，也可用 `center` 与 `dimensions` 指明位置和长宽高。

| `type` | 主要字段及用途 |
|---|---|
| `orbit` | 绕主体看两侧立面，`sweep` 为扫过的角度 |
| `push` | 从正面向校门等主体推进 |
| `fly` | 斜向飞越，保留校园周边参照 |
| `reveal` | 从较低角度升高，逐渐看到屋面与背景 |
| `still` | 固定构图。适合片头交代方位 |
| `walk` | `target`、`room`、可选 `eye_height`，沿指定房间路线拍摄 |
| `camera` | `camera` 是现有相机对象名，可加 `start_frame` 和 `end_frame` 按原动画取样 |
| `path` | `poses` 中按顺序提供多组 `eye`、`look` 和 `lens`。仅一个机位时 `drift` 默认 0.043，设为 0 可固定。正交镜头可用 `ortho` 与 `ortho_scale` |
| `flight` | `anchors` 由楼号与坐标混排，`heights` 是相对于锚点 Z 的高度变化。地面锚点决定视线走向，机位会后退 |
| `transition` | 在两个三维镜头之间淡入章节标题，明确给出持续时间 |
| `compare` | `target` 或 `eye` 和 `look`，再加项目内 `photo` 和 `mode` |

自动取景镜头可指定 `angle`、`distance`、`height`。当没有手工填写距离和高度时，脚本会在多处试射检测线，尝试选一条更少遮挡的轨迹。自动避让不会替代手工核查。`path` 和指定相机按输入执行。

执行表里的时间区间采用“含入点、不含出点”。楼名表的 `01:02:15` 在 30 fps 下表示 62.5 秒。重采样按累计边界取整，避免每段单独取整造成尾帧漂移。输出 CSV 的首帧从 1 开始，末帧含在内。`相机与标注.json` 中帧号从 0 开始。`--proof` 缩为每条镜头 1 秒，通常采 3 个机位帧，压缩时间表且忽略音轨。

## 楼名、照片和录音

下列字段放到 `video` 对象中，按实际时长改写。无需照片时省略 `matches`。没有授权音轨时省略 `audio`。

```json
{
  "labels": [
    {"start": 1.2, "end": 4.6, "anchor":"A01", "label":"图书馆", "detail":"门廊在立柱之间"}
  ],
  "matches": [
    {"start": 2, "end": 4, "photo":"photos/library.jpg", "mode":"wipe", "caption":"图书馆"}
  ],
  "audio": "audio/旁白.wav",
  "audio_gain": 0.9
}
```

1. 先在相近的相机视角和焦距下对齐屋顶、入口、水平线和地标。`wipe` 对应划像，`side` 为并排，`top` 为上下。画面按居中裁切适配，复杂透视需要手工选取相机。用没有授权或尚未提供的图片时，请删除 `photo` 字段而保留时段。
2. 楼名标签尽量一次一个。实际渲染检查是否在视锥内、是否被其他网格挡住。清晰可定位时显示指向线，否则用文字条。`成片核对.json` 中的 `projection_frames` 汇总被抽查帧的状态。预演索引只记 `index-only`。
3. `audio` 是项目相对文件路径，可为 WAV、M4A、AAC、MP3、OGG、FLAC 或 Opus。默认静音。输入音轨短于成片时末尾补静音，过长时截到成片时长，默认不循环。声音的授权、响度与旁白节奏请人工核对。
4. MP4 已有画面文字。SRT 供后期修改，末尾带工具署名。若有楼名轨，SRT 以该轨为主。没有楼名轨时按镜头主副行生成。播放器自动加载同名字幕时请避免将画面文字重复叠加。

## 画质和输出

| 选项 | 适用范围 |
|---|---|
| `--engine studio` | 默认材质底色和工作台光照，适合检查几何与节奏。快速天空只作底色 |
| `--engine eevee` | 实时着色、云层和场景天气，要求可用的图形环境 |
| `--engine cycles --samples 32` | 路径追踪，默认 CPU。可尝试 `--device optix`、`cuda`、`hip`、`metal` 或 `oneapi`，取决于本机设备与 Blender 支持 |
| `--threads 4` | 控制 CPU 线程数。大场景先用索引预演或按章节输出 |
| `--final --size 3840x2160` | 明确要求时使用。默认预览限制长边 1920，成片显式上限 4096。宽高应为偶数 |

完整输出包括 MP4、逐镜表、楼名表、可选字幕和对照表、横版与竖版封面、分镜索引、机位记录和解码报告。图片长边控制在 1920 内。临时渲染帧在新目录中处理，正常完成或抛出常规异常后清理。长片临时帧可能需要较多磁盘。每次发布前看首帧、转角、跨校区切点、楼名投影、片尾和音轨是否正确。
