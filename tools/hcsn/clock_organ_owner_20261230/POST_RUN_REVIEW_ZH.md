# 持久 ClockOrgan Owner：首次正式运行独立事后审阅

## 1. 结论

**已保存证据支持本轮固定的持久恢复与事件一致性机械合同通过。** 首次正式运行使用预注册提交 `221562eb2de129fc513cae91e96b9c840f1ee4aa` 的 fresh checkout；没有模型重跑或按结果修改参数。原始结果为 exit 0、152 项 harness 检查为真、116 次真实 `Stem.step` 返回。独立审阅从原始日志和只读数据库重新核对出同一工作账，不能将它扩大为持久自我权重编辑或 RSI 已完成。

独立脚本为 [independent_result_review.py](independent_result_review.py)，机器结果为 [INDEPENDENT_RECORD_REVIEW.json](INDEPENDENT_RECORD_REVIEW.json)。它只使用 Python 标准库，没有导入 Owner/ClockOrgan/Stem，没有新增模型前向或随机样本。共完成 **931 项记录一致性检查**；这些是对既有记录的复算，不是新增 931 个模型实验。

## 2. 执行和源码身份

原始目录为 `/dev/shm/hepta-hcsn-127ab2eff1ed/hcsn-clock-owner-first-run`。wrapper 工作目录为 `/dev/shm/hepta-hcsn-127ab2eff1ed/hepta-publication`，实际 Git HEAD 与协议提交一致。命令明确指定该提交和全新结果目录；三个数值线程环境变量均为 `1`。

| 项目 | 原始证据 |
|---|---|
| wrapper 起止 UTC | 2026-12-31 03:52:28.577730 至 03:52:46.014360 |
| 用户所在美国东部时间 | 2026-12-30 22:52:28 至 22:52:46 |
| wrapper / driver PID | 5 / 7 |
| wrapper 用时 | 17.436807049998606 秒 |
| 内部 harness 用时 | 16.474849162001192 秒 |
| Python / NumPy / SQLite | 3.12.16 / 2.3.5 / 3.55.0 |
| 子进程 | 19 个，PID 8 至 26 |
| 正式结果 | exit 0；未超时；stderr 为空 |

七个预注册文件的实际读取字节与 `SOURCES_BEFORE.json`、结果内 before/after 和预审 SHA 全部相同。包括四个 Python 文件、协议、首次预审、状态预审；完整 SHA 列于机器结果。冻结 Clock 源码及 fast/slow NPZ 也按保存的 SHA 核对，并用标准库读取 NPZ 中的 JSON metadata，确认两个 model/core/runtime 身份吻合。NPZ 的 backend 字段实际为 `numpy`，不是额外原生 HIA 执行。

关键收据 SHA-256：

- 原始 `QUALIFICATION.json`：`bf70e86ae044723e1ee80fb3903d8c49cc6734bd9abb882b534eefe42ad189ea`。
- 独立脚本：`0cf5acebde10910f46d9d915283f606151b96d4fe91f7fc2bfe018f30416fe36`。
- 独立机器结果：`5d9e02b9af582f5f7e6d3ef3fe96f3a1bc9a596d7492988795624313980577d9`。

## 3. 116 次工作的独立核对

逐一读取 19 份原 stdout，核对每条 `actual_core_step_returned` 的 PID、连续 ordinal、fast/slow core 身份和成对 cursor；不是仅抄取最终总数。全部 stdout 为完整 JSON 行，全部子进程 stderr 为空；各字节哈希与父进程记录吻合。driver 的 32 条遥测另行读取、计数、验 SHA。

| 工作位置 | 实际核心返回数 |
|---|---:|
| driver：完整直接参考 | 26 |
| driver：竞争胜者两次观察的参考 | 4 |
| driver：输入别名控制 | 2 |
| 子进程：连续 Owner | 26 |
| 子进程：三个恢复段 | 8 + 10 + 8 = 26 |
| 子进程：完整故障恢复链 | 28 |
| 子进程：同输入与不同输入竞争 | 2 + 2 = 4 |
| **合计** | **116 = driver 32 + 子进程 84** |

五个正常持久会话最终累计 84 次已提交 core 更新；提交前回滚另外消耗 2 次，所以 Owner 实际计算为 86 次。另有 30 次直接参考计算，总计 116。数据库 checkpoint 的 `forward_calls` 不能代替这份总成本账。

三次实际 SIGKILL 的退出码均为 `-9`：

| 子进程 | 故障位置 | 原 stdout 中的真实返回 |
|---|---|---:|
| PID 13 | forecast 已 COMMIT；原完整 forecast 回执已记录 | 0 |
| PID 14 | observe 的两 core 返回、SQL 写入之后，COMMIT 之前 | 2，cursor 均为 4 |
| PID 17 | observe 已 COMMIT，父进程未收到完整回执 | 2，cursor 均为 5 |

PID 14 的两次返回出现在 `fault_before_commit` 之前；重试 PID 15 又产生两次 cursor 4 返回，且完整回执与连续参考相同。PID 17 记录的提交 state SHA 与随后取回的原回执一致；PID 18 的取回产生零次核心返回。关闭 query 的 PID 20 同样零计算，并返回完全相同的终端回执。

## 4. 完整回执、数据库与竞争

读取六个 SQLite 主文件，使用 `mode=ro&immutable=1`，并在打开前确认 WAL 缺失或为空。每个主文件读取前后字节完全一致，SQLite `quick_check` 均为 `ok`。其中 `corrupt.sqlite` 是预注册的 checksum 负例：合法 state 保留，仅保存的 state SHA 故意置零；其 SQLite 文件结构正常与应用层应拒绝并不矛盾。

共核对 **82 条持久事件**：连续、三段恢复、崩溃恢复各 25 条，竞争 4 条，输入别名会话 3 条。逐事件核对连续序号、kind、原始 256 字节观察输入、请求摘要、完整 receipt 摘要、Owner 身份和最终 state 摘要。规范输入的重建只为匹配既有字节，没有调用模型或生成新的测试面板。

连续运行的 25 个 forecast/observe/query payload 全部等于直接参考；三段进程拼接的 25 个完整回执与连续运行相等。三个完整会话的最终 checkpoint 完全相等。分段中间状态、故障链中可见的中间状态也与已保存 direct checkpoint 逐字段相等，覆盖非零 b/ready/theta、组合器/HMM log 状态、计数、累计损失和 pending，而非仅比较最后标签。

同输入竞争中，PID 23 执行一对更新，PID 22 返回保存回执，两份回执完全相同。不同输入竞争中，PID 26 的 variant 1 获胜并执行两次更新，PID 25 的 variant 0 被拒绝且零计算。数据库中 seq 3 的观察字节确为预注册反符号候选；两个竞争进程记录的最终完整快照一致。源程序内另用实际胜者输入做四次直接参考比较，该完整比较记录为 harness 检查通过。

输入别名控制结束后的会话保留合法 PENDING（revision 3、一次已提交观察）。其 seq 1 回执、观察字节及完整状态与复制前输入的参考一致。后来复数请求的失败没有添加事件或推进 cursor。

## 5. 负对照及证据强度

结果保存了 22 项预期拒绝的具体消息，全部与冻结测试合同一致，包括异输入/异 kind 重放、闭合后观察、越序、复数、core/runtime 身份、形状、非有限值、域、时钟、HMM 候选/计数、margin、冗余损失、pending、重复 JSON key 和 checksum。源码预审已确认越序和复数分别放在合法 READY/PENDING，checksum 仅变摘要；事后核对确认这些具体拒绝消息确实被记录。

本次独立审阅没有重新调用 restore 触发这些错误。它核对的是源绑定的真实 harness 回执、最终事件数、完整保存状态和实际工作遥测。刚回滚后、下一次重试前的临时 snapshot，以及竞争胜者的单独直接参考 checkpoint，程序当场比较过但未另存独立文件；不能把它们写成审阅者重新读取了不存在的原件。保存的中间回执、最终 checkpoint、源代码和父进程检查共同支持本轮受控流程。

## 6. 档案边界与限制

正式原始目录的 50 个文件共 1,630,500 字节；另有三个 wrapper 文件。本审阅完整读取这 53 个原件，以及七个源码/文档、冻结 Clock 源码、两个 NPZ，共 63 个文件。正式结果之后，另一位审阅者首次使用普通 `mode=ro` 探查 SQLite，可能创建了空 `continuous.sqlite-wal` 和 32,768 字节 `continuous.sqlite-shm`。主 DB 摘要仍与首次清点一致。归档应只把原 50 + 3 个文件认作首跑产物，并单独披露这些审阅期 sidecar；本报告的独立脚本没有创建它们。

独立脚本首次只读尝试因误写预期 backend 名称而在 metadata 检查处停止；核对已存 NPZ 后改为真实字段 `numpy`，再次执行的是记录审阅脚本，正式模型实验与原始结果均未改动。此细节也写入机器结果。

这次成功缩小了“组合器只有进程内状态、无法可靠继续”的工程缺口。证明范围是固定输入、同版本和同 runtime、单机本地 SQLite、三个明确进程故障窗口与两轮竞争。tmpfs 不提供断电持久性；测试没有穷举调度、资源耗尽、恶意共同改写或整个数据库回滚。保存在线 gate/HMM 状态也不等于编辑模型参数；本轮未新增语义能力、准确率证据、全模态输出、设备授权或持久 RSI 采用机制。

## 7. 归档复核与环境重连

上述 931 项审阅及原件清单保存完成后，执行环境发生重连，RAM 内原始目录随后不可读取。再次尝试读取第一个原件时明确得到 `FileNotFoundError`，没有重跑模型填补原件。归档作者在重连前已把原始 50 项和三个 wrapper 文件保存到工作区，并记录过解压后的逐字节比较。

本审阅随后独立打开实际归档，核对全部 53 个成员的名称、长度和 SHA，与重连前本审阅实际读取原件所保存的独立清单匹配；另确认两个便读副本与归档内字节完全相同、两个事后 sidecar 未被打包。该后续审阅共 118 项检查通过，读取归档而未打开数据库，模型调用仍为零。准确的结论是“归档与此前实读原件的独立摘要和长度全部匹配”，不是“重连后又逐字节读取了已消失的 RAM 原件”。

- 53 项原件总计 1,631,546 字节；归档为 225,548 字节。
- `RAW_EVIDENCE.tar.gz` SHA：`4ab01ee8ff6df51205bfd40d1cf501c8e7efd091b9e4e9e1fe36fb7cdc179594`。
- `results/INDEX.json` SHA：`f523b2d66220036caecbe3bcccd76f55401ba658c1fea277142731df30c03078`。
- [INDEPENDENT_ARCHIVE_REVIEW.json](INDEPENDENT_ARCHIVE_REVIEW.json) SHA：`4cef9588eea5724ec284d94752e4129efc2073683be5e182a80659eced2e2c5b`。

这些文件保存了重连前完成的首跑证据。将来重现运行应使用新的结果目录，并把新增计算单独计账；不能把重新执行产生的文件称为本次原件。
