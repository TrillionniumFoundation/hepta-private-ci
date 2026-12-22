# d636 两项复现工件缺口：原件恢复与完整输入闭包核验

日期：2026-12-21。上游固定提交：`d636347fce6be76881ec890a65a1e9b12fea583e`。

**ALTER 的缺失压缩记录与固定 C 的新完整 ZIP 都已找到原件、核对完整身份并回收到 main。两个具体的文件缺口已经闭合，无需重建 ALTER、替换数据或混用固定 C 旧包。** 本次只核保存字节、输入来源、记录投影和逻辑恢复；没有重新运行模型、机器人、Actor、LP/DP、原 bootstrap 或原科学事件。

本补充包独立于此前的 277-member d636 审计包。旧包 SHA256 为 `e2f871138258c5c52248f15ea97897ed16e34ab06825ccf9d38c8e30dcc3b8d2`，本次没有修改旧包。当前状态是 main 完整交付，Git 发布由 root 单独处理；这里不把待发布写成已经发布。

## 1. 找到的是两份精确原件

| 工件 | 完整字节数 | SHA256 |
|---|---:|---|
| [COMPACT_RECORDS.jsonl.gz](input/COMPACT_RECORDS.jsonl.gz) | 1,047,897 | `86bd7396506e6d22b3da6c6551b506a5fdb5d2505a52926d1246a9fdc10f5487` |
| [Hepta_FixedC_305_Completed_Full_Reproduction_20261221_0b80.private.zip](input/Hepta_FixedC_305_Completed_Full_Reproduction_20261221_0b80.private.zip) | 12,318,004 | `17aa64b3f81b454387a77355cd9d6771c4fa4557273d7f2cab074a062a4a241b` |

原始路径分别是：

- ROG：`/tmp/wsp0b80-alter-table2-audit-v1/COMPACT_RECORDS.jsonl.gz`。
- ROG：`/home/qian-qi/wsp0b80-fixedc305-rog-audit-migration-v6-20261221/delivery_completed_snapshot_v1/Hepta_FixedC_305_Completed_Full_Reproduction_20261221_0b80.private.zip`。

工具 `file_info` 首次读取即得到预期完整 SHA。随后使用已有 SSH alias `rog-ts`，将文件复制到全新的 main 目录，复制完成再逐字节核 SHA，接收路径此前不存在。两次 scp 均退出 0；实测传输墙钟分别约 0.341 秒和 0.389 秒。[TRANSFER_RECEIPT.json](evidence/TRANSFER_RECEIPT.json) 保留源、目标和完整身份；发现原件的工具响应及执行权威状态在 [AUTHORITY_AND_READS.json](evidence/AUTHORITY_AND_READS.json)。

搜索只使用固定源码已经给出的目录。main 对 `/tmp` 别名的一次文件查询被 helper 拒绝，这不构成“该文件不存在”的证据；找到 ROG 原件后没有扩大扫描。固定 C 的旧 review/V3 资格 ZIP 均未替代这个 `17aa64…` 新包。

## 2. ALTER：验证完整 51 输入与 15,000 行投影

### 2.1 压缩与展开身份

恢复的 gzip 展开为 **8,243,223 B**，完整 SHA256 为：

```text
4db179df498f0755bdf2e3f14540dccf7d65bc7b05b1164857c95d368a54f944
```

解码要求单一、完整的 gzip member，没有多余尾部或未消费压缩字节。实测 gzip `mtime=0`、OS byte 为 `255`。本次直接使用原件，**没有重新压缩，也没有为了匹配哈希调整数据**。原生成器固定 `compresslevel=6, mtime=0`；将来在不同 Python/zlib 环境自行生成时，仍应分别报告压缩字节身份和展开字节身份，不能把两者混同。[RESULT.json](alter-verification/RESULT.json)

### 2.2 记录与原公开输入逐项对应

新核验程序 [verify_alter_saved_projection.py](source/verify_alter_saved_projection.py) 在原 ROG 保存目录中完成：

- 核对原下载回执、51 个文件的完整长度、SHA256 和 Git blob ID，合计 **79,139,517 B**。固定公开数据来源为 `lzrbit/ALTER@34349f603323864809f3b44d037432250d21ef9c`。
- 核对固定 `arm_map.json`、heldout plan 和 600 个 episode ID，25 个 arm 都完整对应同一组 plan。
- 对每条已保存原记录，使用原生成器的字段投影、原 strict 行、原 state-model 标识和原行号，直接重构期望的规范 JSON 行，并与恢复的 compact 原行逐字节比较。
- 全部 **15,000 条 arm–episode 行**、整个行序、18 个字段的精确 schema 和展开 SHA 均一致。这里是 **25×600 个配对记录**，不能写成 15,000 个相互独立的环境样本。
- 每个 arm 的分组是 new 300、a 100、b1/b2/c/d 各 50。完整 25-arm 原文件映射及每组投影 SHA 均保存。

18 个字段为：

```text
adapter_sha256, arm, cluster, episode_id, episode_seed, noise,
obs0_sha256, render_offsamples, source_line, split,
state_model_sha256, steps, strict, success, suite,
task_id, task_key, tier
```

[VERIFIED_PUBLIC_INPUTS.json](alter-verification/VERIFIED_PUBLIC_INPUTS.json) 保存所有 51 个实际读取路径、固定公开 URL、长度、SHA256 和 Git blob ID。原下载回执及 arm map 原字也随包提供。公开源文件仍在原 ROG 保存目录；本补充包没有重复内嵌整套 79 MB 源记录。

这项检查证明保存来源与 compact 投影一致。它没有重新解码或执行机器人动作、状态模拟、strict 物理判定，未独立确认原模拟器测量是否正确，也没有产生新的成功率或统计显著性结论。

### 2.3 原 bootstrap 的缺失输入已补齐

`alter-bootstrap-inputs/` 按原脚本相对路径保留原始 `bootstrap_records_once.py`、冻结协议、精确 `upstream/wsp_eval/stats.py`、原审计 RESULT 和恢复的 COMPACT 文件，另附上游 LICENSE、pyproject 与固定源清单。构建补充包时会再次核对这些文件的固定身份。

原 stats 源 SHA 是 `ce58beb20ac623e7665ca40d1430e9d795a533b270991e9c3b7a46bfec26323f`；原 bootstrap 源 SHA 是 `fcbc6efd0c2a7de3b46f6333180473fac4f42db094ed44e78e70395c3b2a2f30`。**本次没有运行该 bootstrap，也没有验证新机器的 NumPy/SciPy 安装。** 此布局闭合的是原文件路径与哈希前提。后续科学复算需另记实际执行身份、环境、预算和输出；不得把新的执行写回原 once 事件或原回执。

## 3. 固定 C：861 逻辑文件、656 对象与完整恢复

原包内 [BUNDLE_MANIFEST.json](fixed-c-verification/BUNDLE_MANIFEST.json) 为 **302,254 B**，SHA256：

```text
19ab9364d21f23f05646c310ece8e290ef4e446087fd195903e9d2d4b16b6522
```

先执行上游已经发布的原字验证器 [verify_evidence_bundle.py](source/verify_evidence_bundle.py)，再使用本次有界逻辑恢复程序 [materialize_fixed_c_bundle.py](source/materialize_fixed_c_bundle.py) 独立验证并实际还原：

| 项目 | 本次实际核验结果 |
|---|---:|
| ZIP 精确 member namespace | 657 = 656 对象 + 1 manifest |
| 唯一逻辑路径 | 861 |
| 唯一内容对象 | 656 |
| 逻辑字节总量 | 29,464,452 B |
| 完整对象大小和 SHA | 656/656 通过 |
| 实际创建、读回核 SHA 的逻辑文件 | 861/861 通过 |

逻辑恢复写入全新 main 目录：

```text
/private/tmp/hepta-d636-reproducibility-closure-d01ae8c518bc-v1/fixed-c-logical
```

所有目录映射来自固定 manifest，没有依赖 ZIP 内记录的原机器绝对路径。每个逻辑文件均实际写入后完整读回核 SHA；没有用成功创建目录代替文件恢复验证。[固定 C RESULT.json](fixed-c-verification/RESULT.json) 与 [MATERIALIZATION_RECEIPT.json](evidence/MATERIALIZATION_RECEIPT.json) 保留实际结果。补充包直接内嵌原 ZIP，避免再嵌入一遍 861 个展开文件；提供的恢复程序可以从包内 ZIP 重建同一逻辑树。

## 4. 固定 C 的复算输入闭包与入口

单纯核外层 ZIP 不能证明所有科学输入引用已经齐备。因此另作一次**保存输入/输出字节闭包**检查，未导入科学模块，也未解析输入 graph JSON：

| 检查 | 实际结果 |
|---|---:|
| 构造批次 | 20，完整覆盖 305 个 case |
| 审计批次 | 20，完整覆盖相同 305 个 case |
| 声明的输入文件角色 | 160 |
| PAYLOAD 引用 | 5,185 条全部匹配 |
| 每批内部去重后的 PAYLOAD 对象检查数之和 | 4,885 |
| 保存 case gzip 成员 | 610 = 305 构造 + 305 审计 |
| 固定 case 分组 | 177 / 64 / 64 |
| 原构造输出与审计 CANDIDATES 的逐字节对应 | 20/20 批通过 |

4,885 是各批去重数的和，既不是整个包的唯一对象数，也不是独立样本数。case gzip 检查包含完整压缩 SHA、展开长度和展开 SHA，未解析其中的科学结果 JSON、重算 η 证据或执行 LP/DP。闭包检查的完整结果为 [RESULT.json](fixed-c-input-closure/RESULT.json)，475,389 B，SHA256 `b5585e66d2d53355af5a2886214e511f86a49b9b205c86964690e354261ebb0d`。

精确入口映射：

| 角色 | 恢复后的逻辑路径 |
|---|---|
| 固定科学 Entry | `v6/original_source/stage_entry.py` |
| 六个科学模块与源清单 | `v6/original_source/CODE.zip`、`SOURCE_MANIFEST_FROZEN.json` |
| 构造输入 | `construct/NN/inputs/{BATCH.json,CODE.zip,PAYLOAD.zip}` |
| 构造原输出 | `formal_receipts/construct/NN/result` |
| a00 审计输入/输出 | `audit_a00/00/inputs/`、`formal_receipts/audit/00/result` |
| a01–a19 审计输入 | `v6/jobs/audit_NN/inputs/` |
| a01–a19 审计原输出 | `v6/jobs/audit_NN/work/FIXED_C_RESULT.zip` |
| 最终原聚合 | `v6/aggregate_reconciled_once/RESULT.json` |

所有 40 批的实际输入文件 SHA、PAYLOAD 角色、case 轴和输出引用均在闭包 RESULT 中逐批列明。固定科学 Entry 是 18,713 B / `ba16e0312973729b9922a543e7c0d06a62a296dd08004181c721398a52b09714`；CODE.zip 是 67,275 B / `730c288b5d987aedac336ad52348e78652f134c9ddc3816cd68ba6153c2288cd`。

原 Entry 要求有真实输入/工作目录、来源与资源回执；原 ROG 本地 wrapper 已明确其 local execution 身份并非 Colab 认证。恢复出来的旧 bootstrap、旧 once 启动器、旧 request ID 和旧回执只能作为原执行证据。它们不能证明新进程已获得旧 provider 身份，不能原样重放已退休请求。需要数值复算时，应另建实际受限执行与回执，保持科学字节和输入不变。此次已经落实的可直接运行入口，是下面的**证据核验与恢复**：

```bash
python3 source/verify_evidence_bundle.py \
  input/Hepta_FixedC_305_Completed_Full_Reproduction_20261221_0b80.private.zip

python3 source/materialize_fixed_c_bundle.py \
  input/Hepta_FixedC_305_Completed_Full_Reproduction_20261221_0b80.private.zip \
  --materialize /absolute/new-fixed-c-logical \
  --manifest-out /absolute/new-fixed-c-manifest.json

python3 source/verify_fixed_c_reproduction_inputs.py \
  --logical-root /absolute/new-fixed-c-logical \
  --manifest /absolute/new-fixed-c-manifest.json \
  --output /absolute/new-fixed-c-input-check
```

上述两类新路径必须不存在；程序失败时保留失败输出，不覆盖原件。实际已经完成上述逻辑恢复和输入闭包检查，并非只交付未经执行的命令。

## 5. 新验证事件、成本与原结果边界

| 本次事件 | 权威 job | 实际结果 |
|---|---|---|
| main 两原件回收 | `1a29c9906be-d253-8903` | exit 0 |
| ROG ALTER 原输入与逐行投影核验 | `1a29c9dc3ee-d253-895d` | exit 0 |
| main 原 ZIP verifier 与全逻辑恢复 | `1a29c9d6d14-d253-8959` | exit 0 |
| main 回收 ALTER 核验输出 | `1a29c9fdb00-d253-897f` | exit 0 |
| main 固定 C 输入/输出闭包 | `1a29ca36314-d253-89c7` | exit 0 |


ALTER 核验：RESULT 采样 CPU 0.639030 秒 / wall 0.663485 秒；输出 fsync 后 CPU 0.639561 秒 / wall 0.672022 秒。Linux 最大 RSS 65,120 KiB，单核、nice 15、CPU 45/50 秒、AS 512 MiB、alarm 60 秒。

固定 C 原 verifier + 全逻辑恢复：总墙钟 0.398109 秒，等待子进程 CPU 合计约 0.265550 秒。两个步骤分别约 0.069365 秒和 0.328636 秒。main macOS 没有设置 AS 限制；输入受完整 ZIP SHA 和原 128 MiB 逻辑上限约束，不能把 Linux 的 512 MiB 设置冒称为 main 已施加的限制。

固定 C 输入闭包：RESULT 采样 CPU 0.110676 秒 / wall 0.182679 秒；fsync 后 CPU 0.112855 秒 / wall 0.194134 秒。这些都是**元数据/保存字节核验成本**，不能当作训练、算法推理或科学复算性能。

最后一项 job 的初次状态/日志读取和两次 main file_info 曾返回 MCP request timeout。之后同一主机有界健康检查正常，同一原 job 回读确认 succeeded / exit 0；没有重启、重试科学执行或生成第二份成功结果。四条原超时响应均保留。[AUTHORITY_AND_READS.json](evidence/AUTHORITY_AND_READS.json)

本次补齐工件，不改变原科学结果：固定 C 仍是已暴露的同一 305 世界、1,044 份原完成 η、232 根双律通过、66 根固定族 own 上界失败，原全门槛仍为 false；这里没有重新核算这些数值结论。ALTER 仍是条件于已公布模型与保存记录的描述性来源审计，没有新增训练或机器人因果比较。

## 6. 交付结构

- `input/`：两份精确原件。
- `alter-bootstrap-inputs/`：原 bootstrap 的静态输入布局与上游许可证。
- `alter-verification/`：本次真实原输入/投影核验、51 输入固定 URL 与身份、原回执和 arm map。
- `fixed-c-verification/`：原 ZIP verifier 日志、实际全逻辑恢复记录及不变的原 manifest。
- `fixed-c-input-closure/`：40 批/610 保存 case 的完整输入与输出引用闭包。
- `source/`：本次可搬移核验/恢复源码与原审计生成器；不包含自动训练或云重放入口。
- `evidence/`：实际执行 authority、回收回执、物化回执与范围说明。
- `MANIFEST.json`：本补充包逐文件身份。外层归档和收据的 SHA 在 `PACKAGE_RECEIPT.json` 中提供。

两个原文件缺口及其完整输入身份现在可由本补充包复核。部署并发、独立新环境中的数值复算、正 useful-work 收益、全 foundation-model 路线是否成立，均不是这次文件恢复所证明的结论。
