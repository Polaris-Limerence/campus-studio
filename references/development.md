# 开发和验证

Campus Studio · Polaris_Limerence

仓库根目录可以直接作为一个 Codex Skill。主程序用系统 Python 或独立 venv，三维工作进程由 Blender 自带的 Python 执行。除了可选的显式安装步骤，正常工具无需在线服务。原始校园材料和真实密钥均不随仓库提供。

## 文件分工

| 位置 | 责任 |
|---|---|
| `SKILL.md`、`agents/openai.yaml` | 触发描述、工作流、交付检查和选择器信息 |
| `scripts/campus.py`、`runtime.py`、`setup_env.py` | CLI、运行环境、子进程、临时目录、成功后交付 |
| `project.py`、`campus_core.py`、`reports.py` | 初始化、像素和米制校准、WGS84 局部坐标、冲突检测和报告 |
| `architecture.py`、`accents.py`、`geometry.py` | 建筑围护、门洞、楼板缺口、楼梯、家具、室内路网和通行采样 |
| `landscape.py`、`surfaces.py` | 街道、沿线设施、树、水岸、节点材质和七档场景天气 |
| `blender_job.py`、`blender_mesh.py` | 将几何批量写入 Blender，生成单校区与两种合并版，重开复核 |
| `story.py`、`importer.py`、`motion.py` | 输入表、镜头、累计帧边界和相机轨迹 |
| `blender_film.py`、`layout.py` | 三维渲染和基于索引的纯 Python 机位预演 |
| `film.py`、`titles.py` | 帧合成、标题、实拍对照、字幕与封面、音轨处理和逐帧解码核对 |
| `provenance.py`、`polirence_bridge.py`、`distribute.py` | 签名清单、Polirence 公共核验、调用经核对的原版工具、ZIP 复核 |
| `flight*.py` | v1.9 材质节点、双全景、树冠叶脉、合成器、日暮过渡和快门 |
| `assets/editor.html`、`assets/routes.html` | 零在线依赖的描图与室内路线界面，模板在运行时注入转义后的 JSON |
| `assets/example.json`、`minimal.json`、`film.json`、`layout.json`、`tables/` | 双校区、单楼、机位、索引和两类生产表的虚构夹具 |
| `tests/` | 普通 Python 单元测试和可手动执行的 Blender 集成检查 |

直接运行 `scripts/campus.py`，无需把工程装成 Python 包。需要 `bpy` 的模块留在 Blender 进程中。主程序在两个解释器之间只传输本地 JSON 作业文件，不解析项目文本为代码。

## 开发环境

本页脚本请在已安装 `requirements.txt` 的 Python 环境中运行。若使用 `scripts/setup_env.py` 创建的专用环境，可在 Windows PowerShell 执行

```powershell
& "$HOME/.campus-studio/runtime-1/Scripts/python.exe" -B -m unittest discover -s tests -v
& "$HOME/.campus-studio/runtime-1/Scripts/python.exe" -B tests/smoke.py --work-root ../campus-tests
```

Linux 和 macOS 对应可执行文件为 `$HOME/.campus-studio/runtime-1/bin/python`。自备 venv 的使用者可执行

```sh
python -B -m unittest discover -s tests -v
python -B tests/smoke.py --work-root ../campus-tests
```

`-B` 减少仓库内的 Python 缓存。测试在系统临时目录创建短期夹具。若系统临时目录不能执行同卷文件替换，可将 `TMP`、`TEMP` 或 `TMPDIR` 指向仓库外的可写目录。集成测试的 `--work-root` 同样选择仓库外目录。

### 测试的覆盖层次

1. 普通 Python 测试覆盖标尺比例、方向、经纬度、负值和错误输入、楼栋相交、不同用途、入口到房间的图连通、门宽与落脚面、主动添加的障碍和洞口。
2. 影片测试检查逐镜和航拍数据、时码转换、累计帧边界、跨模型切镜、轨迹、分辨率限制、禁止越界的照片和音轨、缺失房间与误用预演索引。
3. 单元测试使用原版工具包凭证和隔离的临时签名样本，覆盖错误指纹、改名、同长替换、改清单、未签名状态、密钥排除与 ZIP 内容。测试不读取本机所有者密钥。
4. `tests/smoke.py` 实际调用 Blender 和 FFmpeg，生成快检，复核四个 .blend、房间数、相对库与视频解码。压缩、换路径解压、重开场景并核对报告。最后导入两套虚构 CSV 并测试索引预演。
5. 人工检查至少覆盖一个正门、门牌、楼梯平台、室内转角、运行中的天气驱动、拍摄首尾和横竖封面。使用浏览器验证打点、拖拽、复核线、撤销、JSON 导出与载入，以及跨楼层导航。交付前只在自己的副本上做破坏性测试。

可选的代码质量检查使用 Ruff。它不是运行依赖。

```sh
ruff check --no-cache scripts tests
ruff format --check --no-cache scripts tests
```

## 新增一种楼栋

1. 在 `campus_core.USES` 添加稳定标识。同步更新工作台的 `useNames` 和中文字段表。
2. 用楼栋中心为原点，朝局部负 Y 的一侧为正面。`Draft.box` 的 Z 是底面，X、Y 是平面中心。管件和梁传入两个端点，尺寸均为米。
3. 按楼层和构造类型组织 `Draft.part`。新部件必须选择现有材质名或在 `surfaces.PALETTE` 中补充色值。把实际阻挡身体的几何加入碰撞检查，楼板和落脚面作为支撑面。
4. 特殊房型需要重写房间分隔、门洞和连通图时，同时提供房号、楼层、局部范围与目标节点。`nodes` 中每点最后一个值是楼层。`entrance` 为路线起点。
5. 按最窄、常规、旋转、最顶层及装入外部细节后的案例测试。不要通过将实体墙标成非碰撞物修复净宽不足。

## 新增一种镜头或动画

先在 `story.py` 处理合法参数、整帧时长和与模型的对应关系。可在 `motion.py` 写一个由时间比例返回相机位置、看点、焦距、正交尺度的函数。用 `layout.py` 验证相机方向，再将真实 Blender 渲染交给 `blender_film.py`。索引预演没有原始动画时，需要明确阻止不支持的组合。

影片总时长以 `total / fps` 为准。临时 PNG 只在工作目录停留。真实视频文件使用 FFmpeg H.264 和 yuv420p。可选音轨来自有使用权的本地文件。不要在代码或测试中引入商业音轨。

## 发布前

- 优先确认仓库没有缓存、私钥、未经授权的资产或本机安装路径。公开示例指向虚构场景，`assets/showcase.png` 为该示例的分镜图。
- 变更主要版本时同步 `provenance.VERSION`、格式兼容策略、文档和测试。变更示例数据后重新生成场景索引与分镜图，再复核测试中对房间总数与镜头数的约定。
- 签名后保持源码树字节稳定。任何代码、文档、资源或换行变化都需要在审核后签一个新版本。
- Git 工作目录内的 `.git` 不会入包。其他文件必须严格匹配清单。不要直接把上层工作区递归打包。详见 [签名和发布手册](signing.md)。
