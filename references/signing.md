# Polirence 签名、验签与加密

校园作品的署名和工具作者分开保存。自 Campus Studio v1.1.0 起，发行签名采用 `Polirence-Proof/v1`，加密由原版 PolirenceKit 调用 age。旧版密钥和凭证只配合 v1.0.0 使用。没有迁移或删除历史密钥的步骤。

## 下载后验证

首次运行前请从受信来源取得程序与公钥指纹。完全离线验签需要 `cryptography`，可用 `python scripts/setup_env.py` 配置。以下命令在 Skill 目录运行。

```sh
python scripts/campus.py fingerprint
python scripts/campus.py verify . --fingerprint 935944259d7c00663e975b2f1c47f217e95170c9beaccdf29c9c494c0fbcaafe
python scripts/campus.py verify-proof ../campus-studio-v1.1.0.zip --proof ../campus-studio-v1.1.0.zip.proof.json
```

- `verify .` 先核验 `CAMPUS-MANIFEST.json.proof.json` 对清单的签名，再逐文件比对实际目录。对 Skill 只跳过最外层 `.git` 和清单自身的两个文件。签名后不要再改换行或放入缓存。
- `verify-proof` 核对单个原始发布文件。GitHub 自动压缩的源码包可能使用不同的外层目录和压缩方式，展开后用 `verify` 核查文件树。
- `verify ../交付 --file ../另存的楼.blend` 可匹配清单里内容相同的文件。它只确认这一件。
- 本地默认不签名。`verify ../交付 --allow-unsigned` 只核对摘要。缺失或错误的签名仍会报错。署名或水印可以被编辑，原始签名用来判断发布副本是否完整。

## 准备本机工具

建模、剪片和上述验签都不依赖外部工具包。要签发凭证或加解密，使用 Python 3.11+ 并提供原版 `PolirenceKit-AI.zip`。可选以下任意一种方式。

1. 在命令后加 `--kit "路径/PolirenceKit-AI.zip"`。
2. 设置环境变量 `POLIRENCE_KIT` 为该 ZIP 文件路径。
3. 将该包放在 Skill 同级、用户主目录的 `.campus-studio` 或当前工作目录。不要放进已签名的源码树。

原包 SHA-256 为 `fb21e12b141c311c7faf1d681519b8528c7307fc48121e283e28e9816689f596`。工具核对包摘要、签名和绑定的收件人后，才在临时目录运行原版入口。公开代码只附身份卡、收件人、公钥和工具包凭证。密钥库用命令行参数明确指定，不从项目、CSV 或压缩包中读取。

## 签名发布

仅密钥所有者在可信的本机 Windows 账户执行。示例中的 `../Polirence-Owner` 指向所有者本地的密钥目录。只传目录路径，不在脚本、对话或日志中填写私钥。

```sh
python scripts/campus.py build ../项目 --out ../交付 --vault ../Polirence-Owner
python scripts/campus.py verify ../交付
python scripts/campus.py pack ../交付 --out ../校园.zip
python scripts/campus.py sign ../校园.zip --vault ../Polirence-Owner --out ../校园.zip.proof.json
python scripts/campus.py verify-proof ../校园.zip --proof ../校园.zip.proof.json
```

如需重新签署已检查过的发布副本，运行 `seal ../交付 --replace --vault ../Polirence-Owner`。签 Skill 本身加 `--source`。第三方可以在自己的分支独立修改源码，并通过 `pack ../交付 --out ../普通.zip --allow-unsigned` 打包自己的未签名输出。不要让旧凭证继续代表修改后的版本。

## 只交给 Polaris_Limerence 的加密副本

**收件人固定为 Polaris_Limerence**，加密公钥 SHA-256 为 `cbbe1f8975c877205453f1ad9397ba25e21eb6aeafc14b3681de739520217cd5`。只有对应的密钥库能解密。加密全程在本机完成，不会自动发送文件。给自己备份前务必确认收件人和恢复能力，保留原件。

```sh
python scripts/campus.py encrypt ../校园.zip --out ../校园.zip.age
python scripts/campus.py decrypt ../校园.zip.age --vault ../Polirence-Owner --out ../回读.zip
python scripts/campus.py verify-proof ../回读.zip --proof ../校园.zip.proof.json
```

目录输入会打成 ZIP 数据流，加密输出名须以 `.zip.age` 结尾。项目仓库请先使用 `pack` 生成干净的 ZIP。解密只输出新文件，不运行或自动解压。密文完整性和作者身份分别检查。公开发布时只选择可公开的原包与凭证，保密交付时只传密文。密钥库、密钥恢复材料、原始校园工程和个人路径一律留在本机。模型另存前还应核查 Blender 的外链、缓存路径和字体。