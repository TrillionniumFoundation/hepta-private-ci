# H36 I/S 固定完整续行 P256：独立源码审阅 V1

审阅者：general_ndu_solver。作者：restart_ledger。
结论：**REQUIRES_DOCUMENTATION_CORRECTION**。生产及普通测试源码未发现已确认必修错误；容量说明 C01 必须纠正后再交最终源码门。
这是源码、数学和身份审阅，不是实际运行或测试通过。后续 V2 修订另立结论，不能回写本 V1。

## 一、被审原件与阅读范围

原完整包：7686fdf2c3e5b47635771558c0608e506341f467，1,188,803 B，SHA256 086390a4612139e57f7ccc8aeff1098dcc8f308330f5f80fe20cea38efb842c3。
原 map：c2bf1a26815552b1a0eb9a0bf29e4cfeaa2ab156。
原 freeze：5a81358fa5f095e5cdd7bfda52264df2a225b961，90 个 payload；包括 freeze 自身后的包共 91 件。
新 11 件的小包：8f9c1cd51974aefb8e6781504f291e710ed0024f。
生产 generation：dbcb42e46f6e1e75eec89462f569a5c889fa6190f5245c8ba259849ebb179567。

完整阅读了 10 份生产源 1,227 行、普通测试 163 行、METHOD 122 行、原 INTERFACE 146 行以及依赖/作者/调用表。
生产 1,227 行包括逐字 Work 87 行与显式版本 fork selection 284 行、observer 105 行；不把这些全部算作全新算法。
完整阅读了原 tree_contract/tree_solver/interval_fixed/elementary、four_contract、quality_contract/basis/graph/controller/audit、原 controller_state 与 qualified_tail_codec。
另外针对真实调用读了 JointForward.verify_local、原 controller._plan、JointOwner.restore_portfolio、继承的 inspect 与 storage_receipt。没有把其余旧模型/存储/大份历史结果的身份比较写成完整语义审阅。

依赖原 I/S 58 件与单独取回的 2f9a954ecb37c6bac21afc99cc363a38ae0ac35a 全文比较；原包 58 件均保留。
旧数值 6 个文件、两个 fork 的 before 源和原 Work 身份都保留。源码散布在包内真实保存路径；不假设仓库顶层有同名可导入模块。
本轮没有观察私有 ROG 状态，没有重放旧 UNKNOWN 请求，也没有创建 READY owner。

## 二、逐项源码与数学结论

### S01—S06：版本、输入与真正数值域

**S01 PASS — 真正类型与原核。** numerics 使用原 finite_census_interval_v2.Interval、原 causal_information_tree_v1.Problem/Node/Action/Branch/Solution 及 solve；没有构造假名义律或把旧 binary64 区间重新标成 P256。
**S02 PASS — 精确参数。** delta/rho/lambda/beta/M 的五个原 binary64 words 同时对照 old.profile_words 与原 P256 PROFILE_WORDS。BITS=256、M=4、delta=1 和原 horizon4 均实检；原核未扩域。
**S03 PASS — 输入先于旧 clipping。** terminal_ticks 的真整数范围、fee 的真整数范围和转换后的完整 Interval 都先检查。bool、负终值、大于 4S 终值、非法时钟/费用不能依旧 tree 的交域机制变合法。
**S04 PASS — M4 不变域。** 原参数精确满足 rho=4lambda、lambda>1/256、beta<1/8，因此 beta*M<1。由 logcosh(4)<4 得 h(-4)<-4-4(rho-lambda)<-4-1/32；真 v∈[-4,0] 与 fee∈[0,1/32] 的 v-fee 在合法逆像内。实际源码还要求 outward 整段通过原 inverse 门；不能把真实存在性变成必定运行成功。
**S05 PASS — 每个真实槽一次原 horizon1。** 每次构造两节点、一个动作、概率 1 的原树，只组合实际剩余 36-slot 次；没有把 horizon36 塞入旧 horizon4 API。逆时序组合封存的真实 slot/fee/terminal，最后原 solve 数量为 A*n。
**S06 PASS — p=1 不删除矩运算。** 真确定值风险函数可化为恒等，但实现仍经过原两端 risk/moment/sqrt/outward 路径。原 11 个累计计数保留，不能把 p=1 伪报为零数值工作。

### S07—S12：完整 H36 结构与固定续行

**S07 PASS — 图覆盖可独立计数。** 所有状态轴为 0..32、0..2、0..2、0..8 且总进度≤36。无约束 2673；超过 36 的补亏计数为 36+2*28+3*21+2*15+10=195，所以 2478。终层 63，故 TAIL 行 2415；每层宽度≤3*3*9=81。
**S08 PASS — 完整 service 边。** sum≤35 的 2415 行分别扣除已完成 text/image/speech/video 行 18/782/782/234，得到 2397+1633+1633+2181=7844。代码还逐状态重新列真实 legal_actions、after、fee、terminal，不只信任三个总数。
**S09 PASS — 保存计划只贡献动作。** 原 plan 全量 decode 与 precision/gap/graph identity 门仍存在；新数值只使用 choose 的动作路径。旧 ACTION/TAIL 的浮点值不输入新 M4 根。原 _plan 只 decode/cache 已有 TSV，不触发原 native 求解或重新规划。
**S10 PASS — 首步完整，后缀冻结。** 当前合法首动作各有一个完整剩余路径，原 choose 冻结后缀，TAIL 进入后一直 WAIT。已处于 TAIL 时用真实 slot 而非 progress layer 计剩余长度，防止追加错误时间步。
**S11 PASS — 终值与费用语义。** 原 I/S quality JSON 被 read_evidence 重新做有界精确 F32 标量核验；terminal_debit_ticks 使用原 completion 与质量项且只向上取整一次。cleanup/close 在终值一次，过去 setup/资源费完整保存而不重复扣款。
**S12 PASS — 条件范围。** 低层 enclose_policy 只验证声明完整成功路径。高层 evaluate_family 才把其绑定到原 OFFLINE_REPLAY I/S owner/质量/目标。该数学不是自然未来质量校准，不包含 stochastic failure law 或未见新输出。

### S13—S18：真实 owner、Work 与身份

**S13 PASS — 原 nominal owner。** capture 严格要求 OfflineContentController、JointOwner 和 controller.work is work；不会另建或镜像资源 owner。当前 READY、slot<36、pending/failed、五个实际成员 binding/frontier、剩余四轴费用和 actual adapter quote 依原路径核查。
**S14 PASS — 行政 epoch 不充当重执行理由。** 原 restore_portfolio 只在原事务中更新 epoch 并保持 revision/state/payload；本入口不调用它。历史已经提交的记录按历史 pre-state 理解，新观察绑定当前 frontier，不清零余额。
**S15 PASS — 只读调用链。** inspect 与 storage_receipt 是现有 SQL 读事务；verify_local 核实际控制/成员状态摘要。前后 source/owner/质量/graph/plan/history 比较保留。原 storage receipt 明确物理 DB 大小不等于 retained payload。
**S16 PASS — 原 Work 累计。** Work 为原 87 行逐字副本，但新模块名义身份显式不同；调用者须从 capture/create/restore 开始持有同一新 Work。入口不构造 Work、不清空累计、不延长原期限，已花费仍占原 100M 上限。
**S17 PASS — 有界入口。** limit/units/attempted/calls/started/deadline、by_kind 256 项、library 16 项、128 字符键与 63-bit 初值、secondary 16 项均有准入。原 sum(by_kind)=units 实检；源码在成功路径使用固定新增键。
**S18 PASS WITH SCOPE — 源码身份不是认证。** 两次新 10 文件、原 numeric 6 文件和旧 quality 8 / basis 26 文件读回，三个 canonical generation 均能由包中文字独立重建。隔离单线程及非恶意同 UID/对象环境是前提；双读和 hash 不证明恶意并发下原子执行或实际校准。

### S19—S24：失败前缀与逐调用费用

**S19 PASS — 实际 attempt 位置。** 单槽 Problem 在调用前保留；200064 reservation 成功且原 counter 门/clock 通过后才增加 solve_attempts。预算前拒绝不伪报调用。原函数局部返回立即留 Solution，随后才 observe/外层检查。
**S20 PASS — 原主错与次错。** 原 solver 异常保留对象和 traceback；counter/observe/末检查的 secondary 另留。成功局部返回后外层失败仍有完整 Solution、before/after/delta 与 local_returned/outer_completed 分离。
**S21 PASS — 最终检查。** policy raw、完整 evidence 和 provisional 均在最后 step.check 前保存；晚取消使 returned=False 且保留完整 provisional。返回结果没有被末检查失败悄悄升级为成功。
**S22 PASS — 累计计数。** 固定 11 键、真整数、<2^63、每次不回退；f/e/tree 不 reset。调用原 Work._observe 保留其 7 库计数；不能用重复共享 Work 的名义代替累计费用。
**S23 PASS — 单路径费用。** 每槽 200000 原 inverse reserve +64 原 tree/risk 外层 +256 记录 +10 fee +32 路径 +4096 编码；终值/profile/header 43、policy32768、evidence524288。得到 557099+204458*n，保留原 200000 口径。
**S24 PASS — 完整 family 费用。** A≤5、n≤36、slot≤35 的逐调用松界为 70126082 新 reserve。来源98×2、原质量4885、全图277536、两个 owner capture、history/graph/plan、family/producer/selection/最终检查均单列。已有 caller 花费另算，余额不足仍失败。

### S25—S30：容量、选择结果与开放项

**S25 PASS WITH SCOPE — 费用和时钟含义。** reserve 是逻辑收费，不是物理 CPU cycle 或实际 wall time。原 solve 内部没有新 Work checkpoint；一次有界原调用是合作检查量子。没有保证所有合法最大输入在实际 deadline 内成功。
**S26 PASS — 原件总量与 trace。** 23 件原 bytes 上界 8126464 B，小于 8MiB 门 262144 B；原件门24件。主 step 上界 32+4956+185+11=5184<5200。policy 与 numeric 各自独立闭集容量，历史 slot 不做重复整串转义。
**S27 REQUIRED C01 — Work snapshot 的门描述不准确。** 原 INTERFACE C 节称两份 Work snapshot 都≤65536且最终 snapshot 的原编码门继续拒绝超限。common.entry 确实 encode(work_before,65536)，但 numerics.finish 的 work_after 没有这个单件 gate，只有整份 evidence≤524288。此项是源码事实/容量证明说明错误，未观察到实际科学失败，也未证明整体512KiB容量失效。最小修正应明确真实门，并从初始编码与固定键更新证明后界，不改生产代码或提高门。
**S28 PASS — family gap。** 每个动作对应自己的完整 frozen continuation，所选 L=max_a L_a、family U=max_a U_a，因此 frozen-family regret≤U-L。选中 whole_policy_digest、逐动作原文与 source target 一并保存。没有把最优后缀 ACTION interval 当固定策略 bound。
**S29 PASS — 不能提升全政策或新 dispatch。** global_policy_gap、自然覆盖/physical cost 等仍未知，execution_permission=DENY_ALL。此包补成只读完整 family 估值 producer；原 step 仍执行旧计划，未实现将新选择提交 owner 的生命周期。
**S30 PASS — 私有原件边界。** quality JSON 含原 target/output bytes；必须按原私有授权保留。当前私有 ROG存在/ack与旧 UNKNOWN 不由本审阅改写。公开历史 receipt 的身份不能代替当前实际读取，未重放请求。

### S31—S36：普通测试计划与完整交付

**S31 PASS — 固定 ordinary7。** 7 方法、12 enclose（3返回/9拒绝）、其中7次原horizon1，加1次原horizon2；原public solve8、backup/inverse9、risk/probability18。均是预定账，不是执行结果。
**S32 PASS — 判别力。** one-slot 保留已花17单位；two-slot 与原完整 horizon2 链比较；已TAIL用真实剩余slot；终值/费用/slot/bool/空路径拒绝在原solve之前；预算不足不冒报attempt。额外私有 _fee 断言不是新的 public enclose 调用。
**S33 PASS — 晚失败案例。** 两个预声明 Work 子类在局部返回后和完整provisional之后取消，检查原 Solution/counters/evidence 留存；不是依机器速度猜deadline触发。失败不重试。
**S34 PASS WITH SCOPE — 原路径等值测试。** two-slot 使用同一旧solver作组合一致性检查，不称独立数值oracle；普通7不导入/执行实际Torch/ownercapture。普通通过也不能关闭真实I/S实例、当前private输入或新目标派发义务。
**S35 PASS — 真正依赖闭包。** 四个 ordinary import roots 与额外 actual roots 分列；原58/6 numeric/2 fork/Work 保存实际路径与身份。独立重建11新增文件patch与2个fork，原父包不替换。
**S36 PASS — 审阅执行范围。** 仅 Git原文读取、JSON/UTF8/SHA/Git-object、文本差分与纸面代数。AST/import/fixture/求根/参考/ordinary/模型/native/provider/ref写入全0；未扩大原科学计划。

## 三、关键纸面核算

每路径上界：557099+204458*n；五条36槽≤39587935。
另外 source8388804、owner≤4194490、quality4885、graph277536、历史/graph/plan3379648、冻结路径5800、family4784128、producer8454144、selection1048584、snapshot/return128。
合计70126082。这里刻意允许 n36 与 slot35 同时取最大，是安全松界，不代表真实单状态同时达到。

原输出字段逐字长界：Interval171B、Problem534B、Solution641B、11 counter JSON520B、每槽完整record≤2861B<4096。
图 TSV≤1024+2478*64+7844*40=473376B；完整FrozenPolicy7138B加512B wrapper<32768。
这些是成功编码原件的符号界，不包含任意外部异常文本、对象RSS或SQLite管理历史。

若考虑一次terminal ceil的理想未量化目标误差，原ticks误差<1/10^10；固定路径的 C^n≤1 传播不放大。
这可给条件family比较额外2/10^10的保守项，但不是替代模型/概率/host/失败成本误差，也没有把未知值填0。

## 四、结论和下一门

V1 的唯一确认必修是 C01 容量说明；要求保留旧原文并以新文稿明确 after 无单件65536门，证明固定成功路径有限后界。
在文稿闭合前不写成完整源码接受。该项不要求改变11份生产/测试、调用预算、ordinary案例或实际 UNKNOWN。
源码接受后仍须由ROOT决定普通7和实际owner的具体执行门，Runtime为唯一执行者。
