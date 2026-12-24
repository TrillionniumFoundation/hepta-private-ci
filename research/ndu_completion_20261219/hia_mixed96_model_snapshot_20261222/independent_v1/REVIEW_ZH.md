# HIA Mixed96 独立静态审阅

## 结论与范围

在固定字节与下列继承接口范围内，未发现新的确定阻断项。本结论是源码审阅，不是 HIA 实际执行通过。
候选根：/home/qian-qi/.cache/ndu-hia-mixed96-model-snapshot-source-282018167c22-v1。
SOURCE_MANIFEST.json：4436 B / 2ae987635779b921ebcc19084d2e854ec22ed03ab1de5081e06a08cd8d098347。
20 件候选共 168432 B；另全文读取 9 件直接继承源、6 件 R3 差分原件、4 件小型保存元数据。
合计 39 个唯一文件 / 322336 B，首末完整正文、SHA 和长度均相同，逐件依据见 READBACK.json。逐文件读取不是全目录原子快照。
本审未导入候选、运行 AST/资格/NPZ/模型/梯度/LP/Native/HIA/SMT，也未改候选、旧状态或 Git。

## 两个真实区间与完整模型

mixed_snapshot.py::check_model 从排序的 21 角色形状重建实际偏移，要求下表精确成立：

| 选择顺序 | 角色 | 半开字节区间 | 字数 |
| --- | --- | --- | --- |
| 0 | parameter::theta.image_refiner__2__bias | [75672,76184) | 64 |
| 1 | parameter::theta.image_refiner__0__bias | [52376,52632) | 32 |

选择顺序不同于模型偏移顺序。selected 按表连接 768 B；scatter 按同一顺序写回两个不相交区间，不把 768 B 连续写入某一偏移。
完整检查仍覆盖 119864 B / 21 角色 SHA、dtype、形状、有限字值。新 owner 另要求 scatter(parent,selected(candidate)) 等于完整 candidate。
load_pair 要求其余 19 角色完整记录相等，并核原表、候选表、未改表的 SHA。最终恢复还要求全对象逐字等于 parent。
baseline 对 STEP600 的 18 参数逐项比回 generator/actor，另核 3 buffers 与 metadata；没有仅凭两个 bias 摘要替代完整模型。
hex_bytes 只接受规范有限 binary64 十六进制，再 pack 为 little-endian 原字，保留 ±0 区别；不重新形成候选或执行浮点前向。
本审实际读了 VERIFICATION_0 / ORIGINAL_WORDS / 原 R3 MODEL_MAPPING / RUN_RESULT 四件小元数据，没有解压 NPZ 或重算 24 槽。
实际运行仍须按 MODEL_INPUTS 的全部 13 输入原 SHA 读取并通过 load_pair；静审不代替该实际门。

## 96 词批次与继承

mixed_model_owner.py::checked_edits 要求恰 96 条、索引严格 0..95、三个精确 int、old/new 有限且 old 等于原字。
正向 edits 由同一 parent/candidate 产生；逆向交换 old/new，在同一 lease 下再次经过 Native 提案。
_apply 每次先登记 intent，收到真实 receipt 后结清，再核返回字等于 new；整批要求等于 768 B 预期结果。
未变化的字仍占 96 次批次与费用；新 bias 的 4 个变化字不被误算为只有 4 次调用。
新类直接初始化 SnapshotOwner 与 MixedWordLedger，旧 64 字 owner、checked_edits 与 Native 三 u64 输入/一 u64 输出 ABI 保持原字节。
继承 _model 仍检查全 21 角色并要求全对象等于固定 parent/candidate；其旧布局检查没有替代新类的双区间检查。
initialize_model/_binding/_staged/commit_model_copy/_publish/_poison/close 的继承调用关系已核，未发现绕过旧 64 构造器造成的确定成员缺失。

## 持久状态与失败

初始 head 为 generation 0 / epoch 0；stage 后 active artifact 仍为 parent，generation 0 / epoch 1。
显式 commit 只在完整 stage、同 lease 与完整候选核对后发布候选，generation 1 / epoch 2。
显式 restore 完成 96 次逆向并逐字恢复 119864 B / 21 角色后才发布 ready parent，generation 2 / epoch 3。
这是隔离副本的 host 元数据，不是硬件批量 CAS 或生产模型更新。
_begin 在执行前通过 SQLite whole-head 预留与 typed wire 身份比较保存 intent；flock 序列化 owner 方法。
完成请求同 key/同 request 回放只返回原回复；冲突 key、过期 parent 拒绝，已有 intent/unknown 不重新执行。
_publish 在发布前后均核事务截止；晚期失败由 _poison 保留 unknown/reservation，不能用先前 reply 抹掉失败。
worker 的 except/finally 保存 OWNER_FINAL、Native 观察、SERVICE_FINAL/成本并关闭资源，没有自动 inverse/release。
正常路径仅在 192 次结清与全模型恢复都通过后显式 release；若后续保存/关闭/最终检查失败，整体仍失败，已发生的 release 如实保留。

## 账本、成本、期限和清理

MixedWordLedger 固定 lifetime 192、每向 96、单次 10000 ms、事务 1970 s、清理余量 5 s。
reserve 检查 192 次调用上限及清理能进入剩余期限；未用预留不冒充实际工作。
before_call 要求同 lease/方向及无未结前项，再持久保存 intent；after_call 先保存返回观察/完成，再查 deadline。
完整成功要求 reserved=dispatches=completed=192、96 forward 后接 96 inverse、各索引 0..95、全部观察 returned。
fresh admission 另计划 2 builds、5 SMT queries、2 reference cases、2 Native cases；完整正常总 Native 为 194。
192 次提案与 2 次 fresh Native 测量分别保存再求和。模型前向/Linear MAC 明确为 0，不能换算成训练加速。
事务 1970 s、worker 2300 s、owned child 2310 s、outer 2350 s、H 2400 s 各有作用域；stage 前另要求至少 1975 s。
预留不保证实际全部成功；fresh admission、复制、I/O、关闭和最终门都可能耗时，失败/unknown 不等于方法不可行。
fresh_admission 使用新 prefix/slot/2300000 ms context，原 180000 ms context 与 R3 状态仅为历史输入，不续时、不重放。
复制状态要求初始 contexts=5、slots=versions=leases=0；fresh 普通 build/prove/evaluate 齐全后才正式 hia_adopt。
旧纯 u64 Core/ELF 身份保留。allow_unchanged、require_net_benefit=false 只服务该控制 ABI 的首次槽准入，不是模型质量接受。
isolated_lease_backend 保存并核 lease/安装/Core/ELF、实际 Native process observation 与流，没有用模拟提案替代 Native。
继承 owned_command 使用独占进程组、有限流与磁盘采样；清理保存实际 wait/ECHILD/组消失/双 EOF，父端要求这些终态为真。
外层完整 inventory 在写 RESULT/OUTPUT_MANIFEST 前核身份，最终再包含这两个元数据核 count≤2048、bytes≤64 MiB。
stdout flush 后仍检查 outer deadline；最后门失败或 H 非零，不能因之前 RESULT.passed 已写 true 就称整体成功。
运行中磁盘门明确是 sampled，最终库存另核；没有宣称每个系统调用都严格阻止瞬时磁盘增长。

## 差分与未覆盖事项

对 SOURCE_REUSE 的六个 R3 原件逐项重建：五件仅声明的字面替换后全文相等；fresh_evidence.py 全文不变。
R3_TO_MIXED96.patch 已全文读；本审不执行 patch，也不重跑 R3/当前 HIA。
本次没有重新全读 SOURCE_BINDINGS 的完整 HIA/runtime/状态目录；实际前后身份由固定 enter/finish_inputs 与 Root 实际终态负责。
本审没有证明硬件批量原子性、端点五门、F64 forward、一般递归 NDU 或全模态改善；候选保留这些范围为 false。
Root 仍须取得冻结请求的真实 H 终态、双 EOF、实际成本与完整输出。当前报告不授权执行，不重置任何历史 UNKNOWN。
