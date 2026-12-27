# Q13 composed：ROG 原字物化与单次保存值提取请求

本包只完成本地源/元数据作者工作。没有 H 请求、远端安装、提取器运行、Core reference、HIA、模型、codec 或目标读取。根负责两次正常进程的提交与实际原件收取。

## 冻结来源与差分

`ndu_text_q13_hia_composed_v1/SOURCE_MANIFEST.json` 保持 3,699 B / SHA256 `2d8856f6d9a9563472b7c3d470df23921328fbae1a994d483bd8556030ea8a6f`。22 payload 加 MF 共 **23 件**按原字安装到 `source_package/`。原 `SOURCE_ONLY.zip` 是 24 成员，因为还含独立 HANDOFF；该 ZIP 及 Core 都没有修改。

安装器沿用有限时域的冻结 `metadata/PREPARE_SOURCE.py`：新 root、packet SHA、MF SHA、23 件/10 Python 计数、MF 的 `members[*].path` 替换旧 `name`。唯一额外接线是父任务明确要求的 **7 个根目录平级 sidecar**：6 份原控制文件及独立 ROOT_BINDING。它们在 packet 中分列，按固定名字与完整 bytes/SHA 拒绝替代值，走原 `xb`、file/dir fsync、全字节读回；不污染 source MF。完整差分见 `PREPARER_DIFF.patch`。

ROOT_BINDING 只做以下改变：`authorized_saved_metadata_extraction=true`、填原源 MF，以及 archive/receipt/4 normal/prior_readback/prior_process 的 8 个 path。完整变更见 PATH_RELOCATION；其他字段完全相同，尤其原 job/key/source_root/output_root 保持历史值，`new_hia_or_model_execution_authorized=false`。

## 1. 一次源码准备

根执行 `NORMAL_SOURCE_PREPARATION_REQUEST.json` 原对象：

- host `rog`，Python `/usr/bin/python3.14 -I -B -u -c`。
- 唯一 key：`ndu-text-q13-composed-source-29c21622-v1`。
- 新 owned root：`/home/qian-qi/work/ndu-text-q13-composed-29c21622-v1`。
- CPU 60/75 秒、AS 512 MiB、协作墙时 90 秒、normal 120 秒、1 CPU、nice 15。
- stdin 是已固定 gzip packet 的 base64，156,888 B；请求自含完整安装器，无须另行 binary_write。
- create-only 安装 23 source ＋7 sidecar；10 个 package Python AST/compile-only，0 import。
- 预期 SOURCE_PREPARATION.original.zip **35 成员**；`source_preparation_v1/PROCESS.json` 按继承安装器设计在该档封闭后另存，不应误计入这 35 件。

需原字保留正常 REQUEST/START/terminal/完整两流、`source_preparation_v1/{SOURCE_PACKET.original.json,SOURCE_AFTER.json,CONTROL_AFTER.json,STATIC_REPORT.json,FILE_MANIFEST.json,PROCESS.json}` 和全静态 ZIP。所有 23 源和 7 sidecar 必须与 packet 相符，六份原控制合计 6,659 B，应按实际 pins 核验，不用文字摘要替代。未知响应沿同 key/固定 output 恢复，不能自动换 key 或重新安装。

原 ZIP 和 receipt **不复制、不改写**，安装器也不打开它们。后续提取入口会实际读取：

| 原件 | ROG 原路径 | bytes / SHA256 |
|---|---|---|
| 旧 Q13 ZIP | `/home/qian-qi/work/ndu-text-q13-hia-29c21622-v1/first_qualification_v1.original.zip` | 4,244,045 / `580776193c4545467cf309dc246f74c6b45dd965056d5d70223fb995be1ede65` |
| 旧 receipt | `/home/qian-qi/work/ndu-text-q13-hia-29c21622-v1/first_qualification_v1.RECEIPT.json` | 354,874 / `fb513246115df717e3f4600b5ceccc8f50bc9abe36c1cef7fa89a82ccff7e586` |

六份小原件合计 6,659 B；ROOT_BINDING 3,031 B。它们在新 root 平级按如下名字安装，SHA 不随路径迁移而变：`NORMAL_REQUEST.original.json`、`NORMAL_START.original.json`、`NORMAL_STATUS.original.json`、`NORMAL_LOGS.original.json`、`PRIOR_READBACK.original.json`、`PRIOR_READBACK_PROCESS.original.json`。完整 pin 见 STATIC_REPORT 和 packet。

## 2. 一次 90 秒保存值提取

源码准备实际成功、全字节核验后，根执行 `NORMAL_EXTRACTION_REQUEST.json` 原对象：

- key `ndu-text-q13-composed-extract-first-29c21622-v1`。
- entry `source_package/source/run_once.py`；参数为 package 根、ROOT_BINDING、`first_extraction_v1`、固定 MF。
- 1 CPU、AS 512 MiB、CPU 55/60 秒、work 55 秒、总进程墙时 70 秒、normal 90 秒；不提高任何已冻提取预算。
- 原件输出 `first_extraction_v1/`，其同级 `.original.zip` 与 `.RECEIPT.json`。完整正常两流与源后验另收。
- 成功应是 777 个 metadata 请求/返回、752 类、24 batches；4,512 只是后续计划 HIA workload cases。本提取实际 HIA/native/model/codec/新量化/Core-reference 调用均为 0。

本包不启动后续 HIA proof/registration/native execution，不把提取成功视为 HIA 资格。容量、超时、输入身份失败必须按原 runner 保留实际失败，不重发或调大上限。
