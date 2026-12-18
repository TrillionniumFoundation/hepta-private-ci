# 训练 attempt 的有界续写与逻辑分段 V3：实现设计

状态：源码设计，未新增或执行 Rust；不改已冻结容量/五入口候选与 aeea 工程门。
本设计处理完整已结算历史之后的明确新 attempt，不补训练全成本或授予学习/发布权限。

## 1. 真实接线点

精确实现基线：3c00c8d63d0bfe1f110ba32570d3d20d2eac9628，tree dd2d59ba4b542fcb2d536c7ef23d179725ddcbc5；容量 V2 已随 73078e959cacb4b0fe6c97b9e9cd854ce64a59fa 发布。
容量交付 e8bc35075773406c0652e3a6d971b0e1fa5efd8b：store 7c76555312dbb385faa2c30f741b1be30088b5ed。
五入口交付 45ecbcad5e7d0e69eed5d44d04cca1262b9ba6e4：adapter efe27c871d0302a8126f454f0fb8fdd1e08dbae6、runtime 8c1093de17d5250b44a506263ad37daf548d21a8、protocol de0e769bd23663930b5dabdeca680498230a99d4、bootstrap dbad1f98b54efdd9eaf5537665c4b78b83cc07d1。
本次已从该 commit 实取上述六文件并核 blob；它们保留真实 fit、final admission、原 Err/work 与查询，尚未编译或测试。固定 aeea 的旧工程门不覆盖本新基线。
当前恢复永久只读；即使全部 final 已见证也不能接新 ID。十六次不能称长期闭环。
现有 JournalFile 和 FileAnchorWitnessStore 的独占文件锁、串行 owner、sync→CAS 可继续使用，无需新服务。

## 2. 推荐方案及不可消除的上限

在原 journal/witness 两文件内引入 V3 逻辑段；段界是版本化记录，不删旧历史、不换空文件、不清 witness。
新 HPTATJ03 与独立 objective hepta.terminal-attempt-facts.v3；旧 V1/V2 字节、8/16容量和 RecoverReadOnly 语义不变。
建议显式每段16次、最多16段，即256个唯一ID，512个 start/final +15个段界=527条，低于既有 witness 最大4096；段编号为0..15。
单帧1,048,576 B、journal16,777,216 B不增；真实字节可早于256次用尽，不能承诺必容纳该次数。
所有段共用同一递增 witness sequence，绝不重置到0；原ID查询覆盖全部段。
这仍是有界生命周期。无限新ID/任意原ID精确查询/有限总存储不能同时成立，不能靠删除旧历史宣称无限续训。
超过总字节或段数时明确拒绝；更长物理归档或旧V1/V2迁移另立合同。

## 3. 私有记录状态机

V3 记录只允许 Start{id,observation}、Final{id,observation}、Boundary{from,to,prior_head,prior_completed_count}。
仍为 u32大端长度 + 原JSON字节 + SHA256 anchor；anchor包含header、全局sequence、前一anchor与当前原字。
解析维护全局已见ID、段号/完成数、pending、最后anchor及witness序号。
Start：无pending、本段未满、ID从未出现；Final：严格匹配唯一pending。
Boundary：无pending、本段恰16次完成、to=from+1≤15、prior_head等于紧邻已解析头；它不是训练ID。
重复/跳段/逆段/错前驱/错final/坏完整frame拒绝；有界partial尾只可观察，不能恢复写。
read(id) 查所有段并返回原start/final及见证状态，永不重造可用candidate。

## 4. 显式恢复与新 attempt

保留原 RecoverReadOnly 的永久只读含义，不把该枚举原地改成“可以恢复训练”。
另增 RecoverVersionedV3：读取实际 header；V1/V2 仍永久只读，只有 V3 可以进入 held、等待一次显式新请求。
默认 config 对全新、原本合法可创建的 owner 使用 CreateEmptyV3；对已有文件用 RecoverVersionedV3。
已经由 host 显式附上的 RecoverReadOnly 仍优先，不被默认 config 覆盖；非 Unix 路径保持原拒绝 durable attachment/旧初始化的边界。
无 journal、丢 witness、scope 不同、已确认前缀缺失仍拒绝，不能创建空历史替代；旧 V1/V2 升级或跨文件迁移不在本增量伪装完成。

在原 bounded queue 加 ReadTerminalAttemptStoreV3、ResumeTerminalAttemptsV3{expected} 和 RollTerminalAttemptSegmentV3{from,expected}。
expected 是由实际 store 产生的只读 checkpoint：owner/header digest、版本、全局 sequence/head、segment、完成次数；没有授权含义，不接受用户声称的费用或完成事实。
Resume 要求 actual V3、eligible held/fresh、全帧完整且全部已见证、无 pending、无不确定写状态，并精确匹配 expected。
核实际 journal 的有界完整原字身份/长度与内存 anchor，保留原独占锁与 witness.current；不把缓存 current 误称一次独立外部存储认证。
成功只打开本 owner 会话的新 ID 通道，不执行 fit、重发旧 ID、重放 final、改变 cost 或创建 candidate。
每次 restart 仍回 held；旧 ID 继续仅原 readback。即使其原错误是 Cancelled/Timeout，也不推断“没有花费”。
Resume 经原 automation admission 与 cancellation 的前后检查；最终拒绝时撤销本会话写许可并保留原错误与只读 summary。
丢失 reply 不触发任何训练；同 expected 的重复 resume 可只确认当前状态，之后若头已变，旧 expected 必拒绝。

## 5. 有界段界与 ACK 不确定性

本段恰16个 start/final 且全已见证时，Roll 还要求 to≤15、固定 from/expected 匹配。
写段界前同时预留其实际 frame、下一 start/final 的两个最大 frame 与三个 witness slots；总16MiB/1MiB不增。
按原顺序 journal write→sync_data→witness CAS→reply；CAS sequence 永远严格 +1，没有清零或复用。
段界不产生训练收益/费用，也不是参数发布、退款或重新授予学习权限；新 attempt 仍逐次走原五入口的签名/source/fit/final admission。
完整且已见证的段界在 ACK 丢失时，可由同(from,old expected)查询返回原事实；不能第二次推进，也不能在恢复会话中顺便 resume。
如果最终 admission 变化，已提交段界的历史事实保留、当前写通道 held，错误与 summary 同返；不可谎称段界没发生。
任何半帧、未见证完整帧、witness poison、原 pending 或已确认历史缺失都不自动 ACK/修剪/补写/续训。
边界后重启还需明确 Resume；同一进程合法完成 Roll 后的新 ID 也仍须一个独立训练请求，禁止内部循环训练。

## 6. 可检查的不变量

I1：所有已对外 ACK 的 prefix 仍在同一 header/anchor/witness 链；旧ID跨段不变，不回收、不复用。
I2：每个 ID 最多一个 start 和一个 matching final；段界两侧均无 pending，故新增段不会绕过未知训练结算。
I3：任何 fit 之前都有已见证的该 ID start；所有成功 candidate 仍只经原 final admission→durable final→send 返回。
I4：V3 resume/roll 不重新解释 final 中的 null 成本；“final 已结算”只表示原结果事实已保存，不表示完整成本已测。
I5：状态不明时只有查询或显式拒绝，不能由存储容量、超时或新 owner generation 推出安全重训。
I6：从相同初始历史归纳，唯一增加的日志事件是合法 Start/Final/Boundary；严格检查 predecessor 与序号阻止分叉和重复段界。
I7：全局527条/256 ID/16MiB共同约束，不能用“轮换”绕开任一上限；这闭合有界多段生命周期，不是无限在线训练。

## 7. 最小实际接线与回归

| 原真实位置 | 拟修改及保留 |
|---|---|
| shared_terminal_attempt_store.rs | 以版本区分 record cap、段计数、Boundary 解析；原V1/V2解析与字节不改 |
| 新 shared_terminal_attempt_lifecycle.rs | 私有 resume/roll/summary 与有界原字重验；不导入任何训练实现 |
| shared_terminal_attempt_settlement.rs | 导出只读 checkpoint/reply，接 store；保原活结果/错误结算 |
| shared_terminal_runtime_protocol.rs | 三个 typed request 与只读事实 reply；原五训练 envelope 不改 |
| shared_terminal_runtime.rs / observed helper | 原单 owner 串行 dispatch，加最终 admission 后的 held 处理；不能只在 execute 返回前检查 |
| shared_terminal_attempt_bootstrap.rs | 真正 config 默认 fresh V3、恢复 V3 held；旧永久只读/非Unix行为保留 |
| 原真实 native fixture 与新 store tests | 实际文件锁/重启/完整 owner 路径，不用 caller 假造训练结果 |

至少保留以下必要测试；这是待审源码计划，尚未编写或执行任何新测试：
1. V1/V2 全部原测试与上限/永久只读原样通过；显式 RecoverReadOnly 打开的 V3 也不能 resume。
2. V3 16次真实 store start/final→第17次容量拒绝→显式段界→新ID成功，跨段旧ID读回逐字段不变。
3. drop/open V3 后直接新ID拒绝；拿实际 summary 显式 resume 后只允许新ID；错误 scope/head/seq/segment 各拒绝。
4. 已见证 start 无 final、完整未见证 final、有界 partial suffix 分别拒绝 resume/roll；原未知结果不补0。
5. 已见证段界丢 ACK 后精确查询不加日志；错误旧 expected 不返回成功，下一段未满不允许继续 roll。
6. 16段/256 ID或16MiB提前满明确拒绝；预留下一 start/final 同时保护 witness 与 byte 余量。
7. 原真实签名 native owner 先完整训练/settle、再明确 management 请求及新 attempt；仍能查全部旧 ID；同 ID 不再 fit。
8. 最终 admission/cancel 拒绝后，原结果与已发生历史边界仍可查询、写许可 held；successful candidate 不由历史查询复造。

新非测试源预计约300–450行、测试约150–250行，分独立可审增量；实际行数与全部原字差分将在代码冻结后核对，不以预计数作预算通过。
不复用固定 aeea 工程门的通过或排队状态；真实工程门须绑定新 source 并覆盖本新增必要叶。
实施应先冻结 store/生命周期增量，再接实际 owner/config/fixture；若单增量超过800行，按依赖分两次源提交，不能遗漏运行入口。

## 8. 仍未闭合的项

- 已有 V1/V2 历史转入 V3 没有静默迁移；保持原文件和只读查询。需要另一个保留原 witness/ID 的显式桥接合同后才能升级历史部署。
- 连续无上限运行需新的受控归档和历史查询协议；本方案没有删除已确认事实的合法通道。
- 上述拟议 summary 不是新 Memory/Evaluator 签名，也不授权 sparse weights、NDU credit、参数发布或模型使用。
- 即使每次 final 都保存，进程级 HWM、有限结构 units 与未知成本仍按原版本口径；不声称完整全局资源扣账。
- 文件锁是原可信 host 的互斥机制；不把它扩大成对拥有宿主文件写权限者的密码学防篡改保证。
- 无业务训练、模型、RNG、AST、编译、H 或 ref 操作；此件只落实下一源码增量的状态机和真实接线边界。
