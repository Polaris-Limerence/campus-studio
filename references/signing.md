# 署名、验签和发布

Campus Studio · Polaris_Limerence

这里有两件独立的事。模型和影片能展示工具作者的署名。持有原始签名和可信公钥的人，还可以核对一份文件是否与发布时完全相同。

可编辑的 .blend、公开的代码和导出后的视频都可能被修改。可见水印可以被裁剪，元数据可以被改写。签名不能阻止编辑、重拍、截屏或重新编码，也不能独立证明法律上的权属。它用于判断手头的字节是否匹配某个可信密钥签过的版本。核对时请使用可信的校验程序与独立取得的公钥指纹。

## 署名放在哪里

| 文件 | 包含内容 |
|---|---|
| .blend | 分散的三维署名牌、场景与对象自定义属性、网格与材质标记、说明文本、默认渲染署名 |
| .mp4 | 每帧可见的 `Polaris_Limerence`、封面与片尾、容器元数据。作品作者使用 `author` |
| 导览、报表、字幕 | 网页署名、CSV 工具署名列、JSON 标识和字幕末行 |
| 发布副本 | `CAMPUS-MANIFEST.json` 记录相对路径、长度和 SHA-256 摘要。签名版另有 `CAMPUS-MANIFEST.json.sig` |

原项目中的地图、照片与录音保持原始内容，不会主动修改用户的原文件。工具署名不表示工具作者创作或授权了第三方项目。项目 JSON 的 `author` 应填实际作品作者。

## 核对官方发布

发布者的公钥文件为 [Polaris_Limerence.pub](../assets/Polaris_Limerence.pub)。指纹是公钥标准化为 PEM SubjectPublicKeyInfo 后的 SHA-256 十六进制结果。

```text
e556fdab02d43f4718622a824c0fbb88c5f0c36fe0943375e74dc621c2615aea
```

该字符串随仓库一同分发。第一次建立信任时，还应通过独立保存的公钥、可信作者主页或已确认的发布记录比对。若攻击者同时替换程序、公钥和说明，只看同一下载包中的三个文件无法识别这种替换。

```sh
python scripts/campus.py fingerprint
python scripts/campus.py verify . --fingerprint e556fdab02d43f4718622a824c0fbb88c5f0c36fe0943375e74dc621c2615aea
python scripts/campus.py verify ../已签名作品 --fingerprint e556fdab02d43f4718622a824c0fbb88c5f0c36fe0943375e74dc621c2615aea
```

完整核对要求目录中各文件与清单一致。加入、移除、替换或改名文件都会使该项核对失败。源码模式只忽略根目录下真实的 `.git` 目录。为保护原包，建议复制一份再编辑，避免 Blender 自动生成 `.blend1` 备份到已签名目录。

### 只核对一份单独分享的模型或影片

复制 `CAMPUS-MANIFEST.json` 与 `CAMPUS-MANIFEST.json.sig` 到一个收据目录。把已经改过文件名的 .blend 或 MP4 放在别处也可以。此操作会验证清单签名，按长度和摘要匹配原始记录。

```sh
python scripts/campus.py verify ../原版收据 --file ../收到的模型.blend --fingerprint e556fdab02d43f4718622a824c0fbb88c5f0c36fe0943375e74dc621c2615aea
```

如果只单独验了这一份文件，其他文件是否完整仍然未知。重新保存或转码后，内容摘要通常会改变。缺少签名和可信公钥时无法验证该文件来自哪个发布者。

### 只检查自己生成的无签名样例

```sh
python scripts/campus.py verify ../本地样例 --allow-unsigned
```

默认不接受未签名清单。`--allow-unsigned` 只放宽未签名目录的摘要核对，不能用于单文件身份核验。公开代码、知道署名文字或持有公钥都不足以签出原发布者的版本。

## 自己的密钥

复用代码的其他作者请创建自己的密钥，另行公布自己的公钥和指纹。不会自动寻找或复制原发布者的私钥。下面的路径是示例，换成受你控制、未参与同步且未纳入版本管理的位置。

### Windows 账户保护

```powershell
python scripts/campus.py keygen --windows --secret "$HOME/校园密钥/个人.csk" --public "$HOME/校园密钥/个人.pub"
```

本机方式使用 [Windows DPAPI](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata)，通常与创建时的用户及设备相关。这个账户下运行的其他程序也可能有权解锁密钥。妥善保护账户与设备。在重装、迁移、重大账户变更前先做跨平台备份。

```powershell
python scripts/campus.py backup-key --key "$HOME/校园密钥/个人.csk" --out "E:/离线备份/个人备份.pem"
python scripts/campus.py fingerprint --public "$HOME/校园密钥/个人.pub"
```

备份命令在交互终端要求两次输入独立口令，以加密的 PKCS#8 写入新文件。输入不回显。把口令和备份分开安全保存。恢复时可直接把加密的 .pem 作为 `--key` 参数使用。先在小型副本上试签，比较输出指纹，再处理原设备。切勿把口令写进命令、项目、聊天、截图、环境变量或仓库。

### 跨平台交互口令

```sh
python scripts/campus.py keygen --secret ../私人目录/publisher.pem --public ../私人目录/publisher.pub
```

默认创建口令加密的 Ed25519 私钥。代码通过 [cryptography 的 Ed25519 API](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/ed25519/) 签名和验证，密钥和签名格式交由该库处理。私钥不能放在本工具目录或待发布目录内。没有私钥或备份时无法从公钥恢复签名能力。需要换钥时公布新指纹并保留旧公钥供旧版核对。

## 给作品签名

```sh
python scripts/campus.py build ../工程 --out ../作品第一版 --key ../私人目录/publisher.pem
python scripts/campus.py verify ../作品第一版 --public ../私人目录/publisher.pub
python scripts/campus.py pack ../作品第一版 --public ../私人目录/publisher.pub --out ../作品第一版.zip
```

`demo`、`validate --out`、`build`、`inspect`、`story` 与 `film` 均可用 `--key`。已有本工具交付目录时，在**准备发布的副本**中确认所有改动，再运行以下命令。

```sh
python scripts/campus.py seal ../作品副本 --replace --key ../私人目录/publisher.pem
```

`--replace` 会替换旧清单。它会认可当前文件的内容，使用前必须查看变更。保留此前版本的原清单、签名、可信公钥及发布记录。不要以重新签名的方式掩盖未知来源的文件变化。

## GitHub 发布者清单

1. **只把 `campus-studio` 作为仓库根目录。** 检查仓库文件列表。剔除原校区底图、照片、音频、会议资料、用户导出物、临时渲染、模型缓存、私钥、备份及任何访问令牌。`.gitignore` 和密钥扫描只是补充防线。
2. 更新代码与文档后运行 [开发检查](development.md)。如果换了发布者，使用自己的公钥进行签名和验证，明确说明与上游的关系。保留原有 MIT 版权与许可声明。
3. 初次签名可去掉 `--replace`。已有上游清单时，先保留原件，在整理好的源码副本中执行下列步骤。

```sh
python scripts/campus.py seal . --source --replace --key ../私人目录/publisher.pem
python scripts/campus.py verify . --public ../私人目录/publisher.pub
python scripts/campus.py pack . --public ../私人目录/publisher.pub --out ../campus-studio.zip
```

4. `pack` 先核对来源目录，只打包列入清单的文件、清单和签名，再逐个读取 ZIP 成员核对摘要。只允许明确加 `--allow-unsigned` 时打包本地未签名交付。ZIP 本身不加密。签名针对解压后的内容。
5. 检查新解压的仓库。保留 `.gitattributes`，避免版本管理工具改变已签名文件的换行。按自己的流程提交源码、创建版本标签并发布。不要把密钥上传给仓库托管服务。另行公布可信公钥指纹。
6. MIT 允许他人在保留相应许可与版权声明的条件下使用和修改软件，具体条款以 [LICENSE](../LICENSE) 和 [OSI 的 MIT 文本](https://opensource.org/license/mit) 为准。本程序不会限制正常编辑。公开代码与原学校模型、地图或图片的分发授权分别处理。
