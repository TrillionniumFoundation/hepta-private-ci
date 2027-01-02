# Held24 解释器诊断：已完成

[唯一运行53218368810](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53218368810)绑定提交cabbb5b274b56fcef73855179ddd7a91c5eeac2b，job164802940903、attempt1。仅执行有界只读诊断，控制、helper、HIA ELF、模型和诊断内网络调用全部为0。

## 实际文件属性

官方固定setup-python提供的CPython3.13.18解析至 /opt/hostedtoolcache/Python/3.13.18/x64/bin/python3.13。完整文件17752 B，SHA256为5d782b88e6d48cc376d3e4b890539876ccaf7235acb1a265b7880ba471432cba。

| 原检查 | 实际结果 |
|---|---|
| regular | 通过 |
| nlink=1 | 通过 |
| uid为root或当前用户 | 通过，uid=euid=1001 |
| group/other不可写 | 失败，权限0777 |
| 大小0..64MiB | 通过 |

路径前后lstat、打开fd的前后fstat完整一致，/proc/self/exe指向同一设备/inode；六个固定源码文件前后字节相同。父目录的宽权限亦完整记录。这是托管runner内一次有界观察，不是操作系统真实性证明。

原运行53217020192只记录复合REGULAR_FILE_IDENTITY拒绝，未保存逐项stat。新运行明确了可复现的不兼容条件，不能把新stat补写为旧运行已知根因。原失败及零控制事实见[08561ca9原件](https://github.com/TrillionniumFoundation/hepta-papers/commit/08561ca959891a1a43c1f1a1f018415bee156dac)。

## 完整保全

原artifact18432577927为22370 B，SHA256 17f9d9f62a0d386615b55c9fc8f325edfe509bbd5d57349b4cbdbddc12e390a6与GitHub摘要相同；七成员均读回CRC与完整字节。DIAGNOSTIC_RESULT.json和diagnostic.stdout逐字相同，9038 B，SHA256 806fa57fe499fe8425dfc363a4969245e4d1b1180454281002273c1a00d67f7d；stderr为空、shell exit0。WORKFLOW_INTENT、ENTERED、STAT及最终结果全部保留。

ORIGINAL_ARTIFACT.zip.base64解码为原ZIP，末尾换行不属于ZIP字节；准确清单在ORIGINAL_MANIFEST.json。[Library原ZIP](https://chatgpt.com/library?file_id=libfile_fde3_f-9910ae65d5ec8191bb1f71046270b1a0_8da960a3c0b48191a74898256d846263&account_id=personal)为同一文件。

## 后续边界

本诊断不授权控制。新的部署适配先核固定路径、版本、完整字节、uid和nlink，再仅移除解释器group/other write位，并继续使用原身份拒绝逻辑。科学snapshot合同不放宽，父目录及托管runner信任前提继续保留。

独立静态审阅另发现abort可能把已存文件库存完整冒称为所有pipe字节完整。V2将两者分开，对EOF、sink.complete、capture/cleanup错误作明确检查，保留旧24控制并另加10项。V2此时仅源码，34控制和真正152次模型接线均未执行。

CPU0.002162015秒、wall0.004171114秒只涵盖main到结果编码前，完整进程wait4为null。它们不是训练或推理加速指标。
