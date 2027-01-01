# 持久 sequential helper：独立静态失败语义审阅 V1

## 结论与证据边界

**结论：在本次固定源码与接口范围内，未发现必须修改后才能进入 Root 准入审查的缺陷。** 单条 ACK 只表示 `reply_observed`；整批接受依赖正常 helper final、真实 `wait4`、拥有的进程树已空、176 份终止后快照、源与运行时后验身份、完整日志和输出清单。缺少其中任一条件，正常可落盘的最终回执将接受条数置为 0。若进程在硬截止或文件系统故障下无法写出最终回执，调用层必须保持未接受状态。

本次完整读取最终准备树的 **10 件文本、97,270 B**，并核对冻结文件中的 **9 个条目**。范围包括三份新主源码、两个未改共用依赖、16 条 wire 字面控制源码、协议、运行时 profile、来源说明和 freeze。完整身份见同目录 `SOURCE_IDENTITIES_V1.json`。

固定公共仓库：`TrillionniumFoundation/hepta-private-ci`；发布 commit `475325d1faca261b76cacfa3755665aed899538c`；准备树 `3ed4baa90602e03ef5047a4744c5e6acaf1e46d1`；目录 `research/pft_stable_transport_20261230_9712/native_persistent_sequential_helper_prepared_v1/`。

本审阅的产品 import、compile、wire controls、helper、ELF、VM、模型和 H 调用均为 **0**。作者报告的另一次 Root 授权 staging、AST 和 16 条纯 wire 控制不计入本审阅的实际覆盖。原 339 件 Hepta 闭包及 ELF 在本轮仅核其绑定与调用位置，未逐件重新审阅或执行。

## 1. 接受条件形成完整闭环

### ACK 与最终接受分开

`sequential_helper.py:189–198` 生成的 reply 明确包含 `helper_terminal=False` 和 `reply_state="reply_observed"`。两个 readbuf 的 mmap 和文件描述符在 `mapped_call` 的 ExitStack 退出后关闭，随后才返回并发送 ACK（74–115 行）。这里复用一次 sealed ELF 映射，同时每条 query 使用新的两个文件和新的两个 readbuf 映射。

父进程先保存完整原始 stdout 字节，再解码 frame；已成功解码的 reply 又会在字段验收前单独保存。每条记录仍是 `provisional_until_session_final`，`accepted_before_session_final` 固定为 false（owner 99–109、142–158、403–429 行）。因此前 87 条甚至全部 88 条有效 ACK 都不能单独构成已接受结果。

helper 的正常 final 在 finish、输入 EOF、sealed context 关闭、源码及运行时后验核验之后才生成（helper 199–245 行）。父方还要等待真实子进程终态和两条输出管道 EOF，拒绝残留 stdout、非零退出和任何 stderr（owner 431–442 行）。

最终 `complete` 谓词另外要求：无异常、无 cleanup 错误、完整拥有成本可用、稳定输出清单完成、176 快照完成、源/输入/运行时后验完成、所有流 capture 完整、外层截止前完成门检查。只有此时 `accepted_queries=88`，否则为 0（owner 523–541 行）。

### 终态、UNKNOWN 与原始成本

`owned_children.py` 使用 Linux subreaper、直接子进程身份和 pidfd，在有界 cleanup 中 reap。没有返回 Popen 句柄、未获得 primary wait4 或仍存在被拥有的子进程，都不会被“后来暂时没看到子进程”替代为已知成功（87–133 行）。

已知非零退出与未知终态是不同记录：前者可有完整 wait4，但科学批次仍失败；后者不能声称完整拥有成本。owner 不调用 Popen 的 wait/poll/communicate 偷先消费终态，`PipeOwner.observe_terminal` 和 cleanup 都把 wait4 原记录保留到同一 child 结构。

## 2. 有限故障路径审查

下表是**源码级路径审查**，不是执行过的 fault injection。机器可读的同一 12 类固定情景见 `FINITE_FAULT_SCENARIOS_V1.json`，全部 `executed=false`。

| 情景 | 阻断路径 | 可主张的最终状态 |
| --- | --- | --- |
| ready 前退出，或第 88 条前退出 | receive 的 `OUTPUT_EOF_BEFORE_FRAME`；helper 侧中断输入为 `INPUT_EOF_MID_FRAME` | 未完成协议；先前 ACK 均未接受 |
| frame 头不足 4 B、payload 不完整、长度为 0 或超过对应 cap | 完整读取循环、长度门、EOF 或当前 phase deadline | 保留已读原始前缀；无补发 |
| 错 generation/session/ordinal、重复键、未知字段、非 canonical JSON | wire 的 envelope、exact fields、type 和 canonical-byte 门 | 整批失败；不能把错误 reply 当下一条有效 reply |
| ready/reply 后多余 stdout，或 final 后仍有任意 stdout | `UNSOLICITED_READY_OUTPUT`、`UNSOLICITED_REPLY_OUTPUT`、后续 frame 验证、`TRAILING_HELPER_OUTPUT` | 完整流不能匹配规定 transcript，整批未接受 |
| ABI 高 32 位非零、非法 Core code，或非法输入 sentinel 被当 saved miss | `check_u64` 先核高位；完整 u32 必须等于已封存 0..12 预言 | 拒绝；没有低位截断后误当 index 的路径 |
| readbuf 字节、inode/stat 或映射关闭声明不符 | reply 字段门、活跃时双文件核对、终止后全部 176 文件核对 | 原异常文件保留；整批未接受 |
| 全部 ACK 后缺少 final，或 final count/关闭/EOF/后验字段不符 | `validate_final` 和 finish deadline | 全部 ACK 仍 provisional |
| final 正常但 helper 非零退出、stderr 非空或没有双 EOF | `HELPER_EXIT_NONZERO`、`HELPER_STDERR_NONEMPTY`、await_exit deadline | 已知失败或未知终态；不是成功 |
| Popen attempted 但未返回句柄，或 pipe 构造中途失败 | 仅一次 start intent；subreaper cleanup；no-handle 固定 UNKNOWN | 不重启、不补跑；未接受 |
| 查询、finish 或后验核验超时；主 115 秒/第二 5 秒 alarm | phase deadline、`FINAL_VALIDATION_MAIN_DEADLINE`；第一次抛错，第二次 exit124 | 先前 ACK 不可提交；硬退出可无完整回执 |
| 日志 cap、文件写入、source/runtime drift、inventory 失败 | capture incomplete、异常清单、后验身份门、inventory.complete | 只主张实际留存前缀/部分清单；不冒称完整 |
| 最终 OWNER_RESULT 或 stdout 写入失败 | final_receipt_or_stdout 分支、非零返回；外部终态/完整字节门 | 即使文件里存在先编码的 accepted=true，也不能只凭该文件接受 |

对最后一行尤其要保留调用层义务：源码先把回执编码一次，再写文件与 stdout。若写出过程失败，可能留下已编码的部分文件；源码会改内存状态并尝试 stderr fallback，最终非零退出。**外部 owner exit0 和完整 file/stdout 字节一致性是接受合同的一部分。** 不能只读取文件内部的 `accepted` 字段。

## 3. 字节协议与资源继承

输入/output frame 使用 u32LE 长度及 canonical ASCII JSON。完整 `native_u64_hex` 有 16 个小写十六进制字符；先检查 ABI 高 32 位，再检查完整 Core u32。固定成功预言仅为 0..12。即使 `check_u64` 能识别输入非法 sentinel `0x80000000`，`validate_reply` 仍会因它不等于 saved 成功预言而拒绝。

一次只允许一个尚未验证的请求。完整 intended stdin frame 在第一次 pipe write 前写入并 fsync；普通部分 write 循环仅完成同一 frame，不是语义重试。partial write 后出错或 deadline 到达，不再次发送该请求。若其是否进入 native 已不明，回执保留相应 unknown/失败范围。

资源配置保持明确：owner AS 512 MiB、CPU soft 15/hard 25；helper AS 256 MiB、CPU 25；bootstrap 5 秒，每 query 1 秒，finish 5 秒，主窗口 115 秒、cleanup 5 秒、外层 120 秒。owner hard25 允许不具特权的子进程继承后设置 hard25，避免旧设计 hard20 后试图升到25的确定失败。

stdout 2 MiB、stderr 64 KiB、单文件 8 MiB、总输出 16 MiB、最多512文件、最终 owner receipt 1 MiB。流超限时保留前缀及已观察溢出信息，完整性标志为 false；硬退出或存储失败不保证所有原始记录都能落盘。

这些是固定配置和静态路径结论，不是本轮测得的时间、内存或吞吐。实际 Root 派发仍应保存整个 owner 的权威终态和最终输出。

## 4. 成本与接口范围

- query 的 `ctypes_ns` 是 native 函数调用时间；父方另记录 send-to-reply 和含留存/验证的 query wall。三者有重叠，不能相加成独立成本。
- 每 query 的独立 CPU、RSS 明确为 null。一次 helper 的 wait4 是完整 helper 生命周期原记录；不能把它替换成 ctypes 时间总和。
- owner 的 CPU/wall 记录从 main 参数解析后的起点到 receipt 快照；不覆盖更早导入/启动，也不覆盖最终 receipt 自身的写入、fsync、stdout 和进程退出。它是 owner 自身前缀成本，不是端到端总成本。
- owned RSS 是各已记录进程树高水位的最大值，不是同一时刻的总 RSS；原依赖已在 cost_scope 写明。
- 新 helper 没有实现旧 Runtime 的 generation lease、真实权重 adoption 或逐请求终态 schema。standalone session 的 delayed commit 不能把旧每 probe 的 `termination_confirmed` 改填为 true。
- 88 个输入是已保存的路由查询；其中12个 recursive_saved 输入是已给定字节，并不证明新自回归输入可以提前批量生成。
- profile 精确锁定指定 CPython executable、版本、GIL 和 Hepta 文件；没有声称锁定整个 OS/所有标准库镜像。

## 5. 审阅建议与停止点

本次没有必须修改源码的项。准备包现有接受合同足以把上述有限异常留在“整批未接受”状态，前提是调用层落实已有的外部终态和完整原件门。后续真实 native 派发是否允许，仍由 Root 独立准入。

本报告不建议重复现有16条字面控制。它们验证 schema/u64/readbuf/final 字面接口，未覆盖真实 OS pipe 分片、进程 trap、Popen 无句柄、超时杀收或磁盘满等集成行为。本次故障矩阵用于说明这些路径的静态处理，不把尚未执行的路径列为实际通过。

所有冻结源保持原字节；本轮仅新增审阅文档与身份表，没有更改源、输入、门槛或 ref。

## 固定原件入口

- [sequential_owner.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/475325d1faca261b76cacfa3755665aed899538c/research/pft_stable_transport_20261230_9712/native_persistent_sequential_helper_prepared_v1/source/sequential_owner.py)
- [sequential_helper.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/475325d1faca261b76cacfa3755665aed899538c/research/pft_stable_transport_20261230_9712/native_persistent_sequential_helper_prepared_v1/source/sequential_helper.py)
- [sequential_wire.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/475325d1faca261b76cacfa3755665aed899538c/research/pft_stable_transport_20261230_9712/native_persistent_sequential_helper_prepared_v1/source/sequential_wire.py)
- [owned_children.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/475325d1faca261b76cacfa3755665aed899538c/research/pft_stable_transport_20261230_9712/native_persistent_sequential_helper_prepared_v1/source/owned_children.py)
- [bench_contract.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/475325d1faca261b76cacfa3755665aed899538c/research/pft_stable_transport_20261230_9712/native_persistent_sequential_helper_prepared_v1/source/bench_contract.py)
- [PROTOCOL_V1.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/475325d1faca261b76cacfa3755665aed899538c/research/pft_stable_transport_20261230_9712/native_persistent_sequential_helper_prepared_v1/PROTOCOL_V1.json)
- [SOURCE_FREEZE_V1.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/475325d1faca261b76cacfa3755665aed899538c/research/pft_stable_transport_20261230_9712/native_persistent_sequential_helper_prepared_v1/SOURCE_FREEZE_V1.json)
