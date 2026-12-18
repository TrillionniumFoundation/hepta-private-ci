# Terminal-table durable attempt V1 独立静态审阅

## 结论与冻结范围

结论：PASS_STATIC_WITH_ENGINEERING_GATE_PENDING。本范围未发现剩余静态阻断；没有进行 AST、导入、编译、测试、fit、H 调用或 ref 写入。
最终包为 `3f3fef351772b215780d3fe9b90eb655a94e7ec3`，基线 `f2db14d04e31a842105cc7ae7454cdf804333b4f`。
13 个 Rust 源共 166104 B，+672/−5；其中生产新增 404 行、测试新增 268 行。代码与 50 行合同合计 727 条改动行。
核心 store 为 `57392214a57562e25d80c586ccd9942eba5b690c`，adapter 为 `da33795cbe2dd1eae681d613cb405a7ef94348c2`。
最终合同为 `943f7506920680a8837a9139cea5fb1c4a0a4dba`；身份表 `fbd6831d2e6b1c3cf0cd2faef9a3289c06032c64`；精确差分 `daaf491f266b2a8a58056acbcc6757af82b3974c`。

## 实际阅读与字节核对

全文读取 store 191 行、adapter 154 行、存储测试 111 行、native helper 113 行、runtime 507 行、protocol 344 行、observed 108 行、table runtime 265 行、runtime test support 266 行、training tests 536 行和最终合同。
shared_terminal_cell.rs、lib.rs 的本次增量及直接类型/导出上下文已读；native_terminal_owners_test_support.rs 已读开头与实际重开 helper 范围及全部差分。本审不把这些三个文件的增量阅读写成新全文覆盖。
另全文读取实际 FileAnchorWitnessStore `e9e4e7301a7a244c54afc681befd8796b23e496b` 的 269 行和当前 Agentd Cargo.toml `75b207828f8d29d9eab70aed62ece44ddbf05337`；原 WorkControl 接口及既有真实 owner 路径按相关调用阅读。
13 源实际文本分别独算 UTF-8 长度和 SHA256，全部与最终身份表相等；9 个前像已实际取回，23 块替换逐项正向重建及逆向恢复均精确相同。
最终两处测试 cfg 和合同四处范围修订又由 `82d91717e07422d6d68c89037c3e88ed124d8e60` 独立双向重放，均精确恢复上一候选；生产逻辑未变。
Cargo 未含 pretty_assertions dev dependency；本轮没有为测试风格新增依赖，也没有声称 formatter 已通过。

## 存储生命周期

两个已授权 File 必须是不同的 Unix regular inode、各 nlink=1；非 Unix 当前直接拒绝附件。journal 的 RAII 锁在初始化错误及正常 drop 时释放，witness 使用既有独占实现。
CreateEmpty 只接受两个空文件；RecoverReadOnly 要求原 header/独立 witness，并核 scope、链、序号及完整已见证前缀。历史缺失不自动变成新 store。
每 store 最多 8 attempts / 16 frames；frame 至多 1 MiB、journal 至多 16 MiB。begin 在写 start 前同时检查 final 的记录和最坏字节预留；大记录可能更早拒绝，未承诺所有 8 次均可容纳最大帧。
append 先使写口不可继续，再写原 JSON 帧及链摘要、sync journal，最后严格递增 witness CAS。任何不确定写入路径不继续训练或追加下一 attempt。
真实 fit 只在 start 的 journal 与 witness 均确认之后进入；active attempt 阻止新 ID，未知记录不触发自动重训、退款或零成本补录。
恢复模式永久只读，不截尾、不补 CAS、不续 fit、不返回 candidate。完整未见证 final、只有 start、缺失 ID 且历史不完整分别保留原状态。
可查询的部分尾帧必须可解析且有界；非法完整长度、完整坏 JSON/坏链直接拒绝 open。最终合同已修正，不再承诺任意损坏都能查询。
host 对两个原文件身份、权限和共同 scope 的保全仍是前提；双份历史被外部同时替换不由内容摘要解决，元数据也不授予 owner 权限。

## 真实 owner 接线和结果保存

新 TrainTerminalTableSettledV1 经原 bounded queue 进入同一 owner，调用原 train_terminal_table_update_v2 一次；原身份、learning Arc、Memory、Evaluator freeze、source、resident/current registry、generation、mask 和 WorkControl 路径保留。
bootstrap 附件是明确 opt-in 的真实 host 文件接口，没有放开私有 candidate 字段，也没有接受 caller 自报成本或预训练 artifact。旧训练版本没有自动迁移。
start 记录原请求的有界 Debug 诊断、实际 scope/代数/时间及缓存 base 身份；缓存摘要明确不是 current-use 批准。Debug 不被解释成跨版本规范 wire 或可恢复的 Instant。
最终顺序为原 final admission → settle → oneshot send。admission 改变先按旧语义拒绝 candidate，再将实际 attempt/错误作为持久事实保存。
普通成功 final 完成 journal+witness 后才返回 settled reply；存储失败返回 structured 原 attempt、readback 和存储错误。reject_for_settlement 只销毁原 Ok，原 Err 和已完成工作保持。
异常 reply 分支保留 start/未知，并包住原错误；没有伪造 final 或自动恢复。成功历史查询仍只读事实，不交出可发布/可执行 candidate。
同 ID 再交即读历史，即使请求体不同；这是历史键语义，不是请求等价或新训练成功。合同已明确调用者须保留原请求与 scope。
文件同步和序列化可能消耗实际时间；原 deadline 不延长。文件锁持有 owner 生命周期，但既有 LedgerWriter guard 不跨 await。

## 成本事实的精确边界

完成 sample/cell units、整数纳秒 elapsed、原错误、两次 OS process 观测与各自缺测由真实 attempt 提取；没有从成功结果反推失败成本。
旧 peak_working_bytes 仍 None。OS high-water 含基线/并发/历史，不是 fit-exclusive working set 或严格物理上界，未用差分改写旧预算。
fit_work=None 只表示没有进入 fit，不表示 Memory、ledger、排队、预检查或 I/O 为零；无 final 时连 fit entry 也可未知。
complete_cost_accounting=false、settlement_io_cost=null、cost_authorization=false 保留；本阶段不构造累计 credit、退款、全局 NDU 净收益或全部成本结算。
最终事实只对应最后 admission 切点；未来 publication/load/use 仍要求原当前权限检查。

## 必要测试计划与待执行项

六个 storage tests 覆盖 final 只读恢复、start-only unknown、有界 partial 尾、缺 witness/错 scope、完整未见证 final、容量及 final 预留。
存储 fixture 的人工 payload 仅验证文件状态机，不被称为训练成本观测。
新增 native 分支复用原真实签名、durable ledger、Memory/Fleet、fit、publish/load 链；成功、预取消、minimum-samples 失败及同文件重建 owner 后只读恢复都有明确断言。
Linux 计划成功结构计数 (2,2)、样本不足计数 (2,0)、预取消未入 fit；Unix 非 Linux 仍沿 memory-unobserved 拒绝，不冒称相同 Linux 路径。
原旧 native 完整链仍保留；新增 storage 文件 `1e602dd26b5cfe5decec41a010a6fd2445beca0e` 和唯一 settled native leaf 所在 `a00578469e2b732eab759575e99434c7cc479a86` 已分别加 Unix cfg，修复先前非 Unix 必拒附件却预期成功的测试冲突。
没有实际运行七个新叶、whole Agentd crate 或格式化；没有用概率竞态/fault injection 声称覆盖全部终态 I/O 故障。
后续正式工程门应固定真实合入 source、保留全部旧测试与七个 Linux 新叶、原日志/JUnit/真实 fix/fmt 差分，并区分测试前 source 与未重测的后处理内容。
自动配置文件路径、全部旧入口迁移、完整 CPU/I/O/allocator/净收益成本另属后续范围；本审只闭合上述冻结实现的静态审阅。
