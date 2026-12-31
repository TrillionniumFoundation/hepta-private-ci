# v1 实现证明与独立性

## 1. 算子与中心表

每个请求的图是有限 history 展开。Stop 扣真实计算费用；Reset 严格下降 fuel、保留 raw、回同 theta origin，只扣一次费且不贴现；Flow 消耗真实预算和时长，分支费用在 G+ 内，前费用和时间费在外。有限 rank 严降使后向递归定义完整。外部请求测度不训练。

概率约束核逐字复用已审 parent gplus_kernel：有理端点、完整 tie-prefix、严格有理支持比较、零概率映射、Q96 有向根。它不是 signed G0 surrogate。child 递归含根时，以 G+ 全域单调性分别计算 lower 和 upper 向量，再与共同状态域相交；空交拒绝。reader 用独立 pairwise／centered 方差、支持关系、端点平方和最终值公式核查，不求根。

每中心计算完整 optimal 区间，然后将 first-max-lower 展示标签作为完整固定策略重评。标签不宣称精确 argmax；own 的每个动作依赖自己的 child 表。故 own.lower 为可行下界，而 optimal.upper-own.lower 是该中心的策略 gap 上界。

## 2. 连续全盒上界

本版使用随包完整父证明的

\[
L=(8334409/163840000,3214409/81920000,12974409/163840000).
\]

父证明覆盖完整 optimal continuation 和所有动作的有限 max，允许动作切换；净 child 振幅不超过 803/800，beta=1/2 时概率密度下界 797/1600>0。本实现没有构造局部 q-box，也不声称任意宽外向区间自动落在该域。中心数值仍使用全域合法的 G+。

中心 c、半径 r、最优值 upper u 给出对所有 theta∈cell 的 `V*(theta)≤u+ΣL_j r_j`。终点质量非正、费用非负，且 G+ 单调和常数保持，故 0 是全局 upper。parent upper 对其任何 child 仍有效，三者取 min 合法。reader 独立核每个组成项而非只看最后 upper。

theta=0 的 all-Stop 两请求值为 -3/4-P、-5/8-P，均值恰为 -86/125，提供初始化可行 lower。每个完整中心 own lower 也是参数优化问题的可行 lower；严格增加才替换 incumbent。若 upper<lower 则拒绝，不把负 gap 截为 0。

初始 cover 是整个 [-1,1]^3。最大 upper 叶以最大 radius*L 轴中点二分，所有 tie 规则固定。两个闭 child 的并集等于 parent，交集仅为分割面；左右 child 全套原件未完成前不移除 parent。reader 分别实现 midpoint、轴选择、完整几何、bound 和事件重放，因此检查整个参数域而不是抽样覆盖。

最多四次 split 后，完整 cover 和可行 lower 仍给真实上下界。未达 epsilon 的 BUDGET_HOLD 是有效但不够紧的完整搜索结果，不是全局最优宣称。异常 prefix 不进入这个证明的实际准入：只有完整 reader 和外部真实退出／日志门全部通过，根才可称本轮已验证。

## 3. 路径独立性与完整错误输入

producer 依赖 physical_model、dc_control、exact prefix kernel。reader 依赖 q4_read_graph、dcr_control、verify_gplus；后者不导入前者，从完整保存 primitive 核状态、law、clock、预算、全部动作和 own children。中性 cell_contract 共享固定登记及 wire 限额，reader 另写 L 常量再对照。

producer 的 geometry/split/bound 与 reader 的 box/union/bound 重建互不导入。producer 的 COMMIT_SPLIT 仅为提议，reader 重新验证每次 parent 留存、两 child 完整及切换后 cover。

16 个 negative 保留完整基底 pin 和完整变异 JSON。producer 沿 raw JSON 路径复制；reader 从已经独立验证的 Fraction 结构自底向上重建，再核全字 canonical 相等、非 no-op 和准确登记 code/path。它不把任意 parser 异常当成功。登记覆盖 Reset 预算、law 总方向、gamma、遗漏动作、own child 替换、非法策略、时间费、L／upper／own lower、cover／journal 完整性及虚假 epsilon／gap；不冒称覆盖未实现的局部 LP。

这组有限数学实例不证明真实模型、硬 codec、连续时间 PDE、神经 actor 全局最优或训练提升。父全盒定理提供中心到连续盒的逻辑；保存 reader 验证有限见证和 cover，不通过数值实验替代父定理。
