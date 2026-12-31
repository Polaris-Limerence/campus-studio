# Campus Studio · 校园建模与介绍片

从校园地图做一组可编辑的 Blender 模型，用同一份数据拍摄校园介绍片。可作为 Codex Skill 使用，也可以在终端独立运行。

**Polaris_Limerence** · [MIT 许可证](LICENSE) · 中文工作台 · 支持单校区和多校区 · 默认离线处理

[第一次使用](#第一次使用)　[用自己的地图](#用自己的地图)　[已有模型直接拍片](#已有模型直接拍片)　[验签](#署名与验签)　[English](#english-quick-start)

[下载 v1.1.0](https://github.com/Polaris-Limerence/campus-studio/releases/tag/v1.1.0)　[双校区示例](https://github.com/Polaris-Limerence/campus-studio/releases/download/v1.1.0/campus-studio-demo-public-v1.1.0.zip)　[28 秒样片](https://github.com/Polaris-Limerence/campus-studio/releases/download/v1.1.0/campus-studio-preview-v1.1.0.mp4)

[![晚霞映在镜湖上，雨母校区图书馆的灯光沿湖岸亮起](assets/jinghu/jinghu-sunset.jpg)](assets/jinghu/jinghu-sunset.jpg)

**南华大学 · 雨母校区镜湖图书馆**　[Polaris_Limerence · 画面与素材署名](assets/jinghu/CREDITS.md)

| 日间 | 雨中 |
| :---: | :---: |
| [![镜湖图书馆日间，蓝天下的浅色立面与湖面倒影](assets/jinghu/jinghu-day.png)](assets/jinghu/jinghu-day.png) | [![雨中的镜湖图书馆，雨丝掠过水面](assets/jinghu/jinghu-rain.png)](assets/jinghu/jinghu-rain.png) |
| **黄昏** | **夜间** |
| [![黄昏时图书馆在暖色云层下的轮廓](assets/jinghu/jinghu-dusk.png)](assets/jinghu/jinghu-dusk.png) | [![夜间图书馆，窗灯与湖面的反光](assets/jinghu/jinghu-night.png)](assets/jinghu/jinghu-night.png) |

主图由 Blender Cycles 渲染，四幅对照图取自同一校园项目的 Unreal Engine 实时场景。点击图片可看原图。可运行的示例使用虚构的栖川学院。

## v1.1.0 · 写实光影和 Polirence

新建模型默认使用南华项目 v1.9 的光影与材质方案。用同一机位观察午后到暮色的天空、玻璃反射、湖面风纹与图书馆分层照明。纹理随模型打包，可在场景属性切回原面材。

1. 先按下方说明准备环境，运行 `python scripts/campus.py demo --no-film -o ../写实例子`。
2. 打开独立版，设 `CS · 天气` 为 1。将 `12 日暮过渡` 从 0 调到 1，按 F12 比较效果。
3. 拍片时选 `--engine cycles`。在单个镜头中写 `"dusk": [0, 1]` 即可渐变，连续航拍可选 `--motion-blur`。

[光影参数和拍片示例](references/flight.md)　[新签名与加密说明](references/signing.md)　[原版 v1.0.0](https://github.com/Polaris-Limerence/campus-studio/releases/tag/v1.0.0)

## 可以做什么

| 任务 | 可直接拿到的结果 |
|---|---|
| 描图和定标 | 浏览器离线工作台、标尺复核、楼栋矩形、车道、步道、树木、水体和可继续编辑的 JSON |
| 校园模型 | 米制 .blend、按楼层分组的墙窗、屋顶和设备、特色外观、房号与家具、七种天气、街边建筑 |
| 多校区 | 每个校区各一份，另有相对引用的联动版和可单独搬走的合并版。每次从同一项目一起生成 |
| 室内检查 | 入口至各房间的路线、支撑和净空采样、重开模型射线复检、离线房间导览、CSV 台账 |
| 校园介绍片 | 推进、环绕、航拍、沿通道走访、指定机位、实拍对照、楼名、MP4、字幕、横竖封面、分镜索引 |
| 发布 | 模型铭牌、场景与网格标记、视频逐帧可见署名、文件摘要、Polirence 凭证、单文件验签和可选 age 加密 |

**精度边界**　图上点位需要已知距离和方向。未测量的立面与室内按用途推定，复杂楼型需要分段或另做细节。测试覆盖生成模型内的预定路线，真实疏散、工程验收及游戏碰撞还需要独立核查。

[查看栖川学院示例的分镜索引](assets/showcase.png)。想从更小的场景起步，先用 [单楼示例](assets/minimal.json)。只需拍片可用 [现成机位示例](assets/film.json) 或下载 [两套 CSV 模板](assets/tables)。

## 第一次使用

### 1. 准备环境

准备 Python 3.10+、Blender 4.3+ 和一款支持中文的本地字体。完整的飞行合成推荐 Blender 5.3.1。新版实测环境为 Windows、Python 3.14 和 Blender 5.3.1。其他系统预留了路径和字体选项。仅检查项目、生成平面导览或整理分镜时，可以暂时不装 Blender。

将下载的仓库目录命名为 `campus-studio`，在该目录打开终端。下面命令中的 `python` 在部分系统上写成 `python3` 或 `py -3`。

```sh
python scripts/setup_env.py
python scripts/campus.py doctor
python scripts/campus.py demo --out ../校园示例 --proof
```

- 安装脚本仅在显式执行时联网下载依赖。它使用用户主目录的 `.campus-studio/runtime-1`。不会往 Blender 的 Python 或仓库里安装包。已有独立环境时重复运行会复用，更新时加 `--update`。离线安装可加 `--wheels 本地wheel目录`。
- 习惯管理自己环境时，可在仓库外建立并激活 venv，然后运行 `python -m pip install -r requirements.txt`。已激活的 venv 优先。环境变量 `CAMPUS_SYSTEM_PYTHON=1` 可停用自动选择专用环境。
- 输出请用一个**尚不存在**的目录。若已运行过示例，改用 `../校园示例2`。项目与结果保存在仓库外，签名源码不会混入本地材料。
- `doctor` 检查完整工作流。找不到 Blender 可加 `--blender "可执行文件完整路径"` 或设置 `BLENDER_EXE`。字体可用 `--font` 或 `CAMPUS_FONT`。FFmpeg 默认由 imageio-ffmpeg 提供，也可设置 `CAMPUS_FFMPEG`。

### 2. 打开示例

示例学校“栖川学院”完全虚构，数据都在 [assets/example.json](assets/example.json)。快检会生成 2 个校区、20 个建筑或场地、168 个房间、4 个 .blend 文件及一条 6 秒的分镜预览。

1. 打开名称含“独立版”的模型，可以单文件搬运。联动版要和两份单校区文件放在一起。
2. 浏览器打开 `房间导览.html`，选择望川图书馆，搜索 `205` 查看古籍阅览室和上下楼路线。
3. 打开 `分镜快检.mp4`。它按镜头抽帧检查构图。需要 28 秒连续运镜示例时，另选新目录运行下面的命令。

```sh
python scripts/campus.py demo --out ../连续运镜示例
```

手头还没装 Blender 时，可以先用随包的虚构场景索引体验预演。这个模式只显示机位和模型范围。

```sh
python scripts/campus.py film assets/film.json --blend assets/layout.json --out ../定位预演 --proof
```

只需要模型就用 `demo --no-film`。只想复制示例数据修改，可运行 `init ../我的学校 --example`。每个命令都可加 `--help`。

### 3. 在 Codex 中使用

把整个目录放到 `~/.agents/skills/campus-studio/`，或放进某个仓库的 `.agents/skills/campus-studio/`。确保该目录直接包含 `SKILL.md`。同名 Skill 保留一份即可。重新打开会话后输入 `$campus-studio`。发现路径见 [OpenAI 的 Skills 文档](https://learn.chatgpt.com/docs/build-skills)。

可复制的请求

> 使用 $campus-studio。底图在“地图”文件夹，比例和北向见图。先核对标尺，再生成单校区和合并版。教学楼要能走进房间，街边只做外观。缺依据的位置请列清单。先不拍片。

> 使用 $campus-studio。用现有校区模型制作一条 45 秒的学校介绍片，从校门出发，进入图书馆，再飞到运动场。先给我分镜和低分辨率快检。只用我交给你的照片，默认静音。

## 用自己的地图

```sh
python scripts/campus.py init ../学校工程 --name 示例大学 --author 作品作者 --site 东校区 --map ../东区.jpg --site 西校区 --map ../西区.png
```

1. 打开新目录的 `描图.html`。选“标尺”并点两个已知点，填图上两点的实地距离和方向。方位角正北 0°，正东 90°。选“复核线”再测一段。
2. 选“楼栋”，填写编号、楼名、用途、层数和层高。依次点正面左角、正面右角、后墙任一点。黄线表示入口侧。选步道或车道后，连续点击，按 Enter 完成。
3. 切换校区。把各校区标尺起点换算到共同的米制坐标，或输入同一坐标系的 WGS84 经度、纬度和高程。连接道路填在总坐标的 `links` 内。
4. 导出 `project.json`，放回项目目录。若浏览器自动改成 `project (1).json`，可以直接传这个文件的完整路径。再次编辑先用“载入 JSON”。工作台不会自动覆盖旧文件。
5. 检查、建模、打开报告。修订后改 JSON 的 `version`、`edition`，再输出到下一个新目录。

```sh
python scripts/campus.py validate ../学校工程 --out ../通行核对
python scripts/campus.py build ../学校工程 --out "../双校区 v1.0（校园初版）"
```

`validate` 不启动 Blender。去掉 `--out` 可只在终端看检查结果。`build` 会在另一个 Blender 进程重新打开各份模型。加上 `--film --proof` 可以一起做快检。高质量预览不属于默认建模步骤。

整组搬运后可以另存一份复检报告，原模型和原签名目录均不改动。

```sh
python scripts/campus.py audit ../学校工程 --models "../双校区 v1.0（校园初版）" --out ../搬运复检
```

字段和坐标示例见 [输入规范](references/inputs.md)。如何用照片补立面、为复杂建筑加自制网格、按房号排查通道见 [建模与验收](references/modeling.md)。

## 已有模型直接拍片

```sh
python scripts/campus.py inspect ../学校.blend --out ../场景
python scripts/campus.py story ../视频工程 --out ../执行表
python scripts/campus.py film ../视频工程 --blend ../学校.blend --proof --out ../试拍
python scripts/campus.py film ../视频工程 --blend ../学校.blend --engine eevee --size 1280x720 --fps 24 --out ../介绍片
```

`视频工程` 可以是同一校园项目，也可以是只写机位和时长的项目。[拍摄手册](references/video.md) 附最小 JSON、旧版逐镜与航拍 CSV 导入、分校区机位、实拍对照、楼名定位、音轨与竖屏拍摄示例。

- 已有 `场景索引.json` 的电脑可用 `--blend ../场景/场景索引.json --proof`，仅用 Python 做机位预演。画面显示定位柱或包围盒。遮挡、室内和正式画面需要真实 .blend。
- `studio` 用于快速查看。`eevee` 和 `cycles` 呈现着色器、天空和天气。默认预览长边至多 1920。需要更高分辨率时明确添加 `--final --size 3840x2160`。
- 默认无声。`video.audio` 可指定项目内获准使用的录音或音轨。导入方案时默认只记录对照时间，实际图片由使用者明确提供。
- 安全起见只打开可信来源的 .blend。临时拍摄不会保存回源模型。检索参考、抽取资料和许可核对由操作者或助手按需完成。

## 署名与验签

**签名身份已更新**　v1.1.0 使用 Polirence 的新身份。旧凭证请用 v1.0.0 核对。公开源码可直接使用，所有者的加密备份另存为 .age，原件保留。

所有正常输出记录工具署名 **Polaris_Limerence**。`author` 独立填写作品作者。可编辑模型、公开源码和视频的水印都可能被修改。**原始发布版是否被改动，依据可信公钥和签名清单核对。** 不要把私钥、密钥备份、个人地图或原校素材提交到仓库。

```sh
python scripts/campus.py fingerprint
python scripts/campus.py verify . --fingerprint 935944259d7c00663e975b2f1c47f217e95170c9beaccdf29c9c494c0fbcaafe
python scripts/campus.py verify ../校园示例 --allow-unsigned
python scripts/campus.py pack ../校园示例 --out ../校园示例.zip --allow-unsigned
```

第一条验签示例用于发布者签过名的原始包。使用前还要从独立可信渠道核对指纹。未提供私钥的本地示例默认只有摘要，`--allow-unsigned` 只核对一致性。建模、拍片和验签无需单独的 PolirenceKit。签发凭证或加解密需另备原版 PolirenceKit-AI.zip，固定收件人为 Polaris_Limerence。命令与密钥边界见 [署名与发布](references/signing.md)。

## 贡献与许可

- 源码采用 [MIT](LICENSE)。分发时请保留许可与版权声明。外部地图、字体、照片、音轨、现有模型及其权利由各自来源决定。仓库首页的镜湖图书馆为作品展示，运行示例采用虚构数据。
- 在已安装依赖的 venv 下运行 `python -B -m unittest discover -s tests`。完整 Blender 测试方法见 [开发和验证](references/development.md)。
- 提交问题请附系统、`doctor` 输出、可公开的最小项目、命令和错误末尾。移除私钥、私人路径、受限底图和不便公开的室内信息。

## English quick start

Campus Studio is a local Codex Skill and Python CLI for metric Blender campuses, room route checks, linked multi-site models, and campus films. Use Python 3.11+, Blender 5.3.1 and a CJK font for the full workflow. The flight profile includes two packed 8K skies, physically scaled materials and a daylight-to-dusk transition. A separate PolirenceKit is only needed to sign, encrypt or decrypt assets. The fixed encryption recipient is Polaris_Limerence. From this folder run `python scripts/setup_env.py`, `python scripts/campus.py doctor`, then `python scripts/campus.py demo --out ../campus-demo --proof`. Drop `--proof` for continuous motion. Keep outputs outside the repository. The library gallery shows a separate campus project. The runnable sample school is fictional. Survey and validate geometry before relying on it. The credit **Polaris_Limerence** identifies the toolkit. Verify a signed release with an independently trusted public key. Never upload a signing secret.
