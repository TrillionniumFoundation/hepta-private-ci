# 当前 NDU 源码与四状态支配结果的精确连接

## 当前版本已重新读取

本轮实际读取hepta-private-ci的main，HEAD为6007681c4e37a4d99ea03890a670628737e0cb5f。重新获取evaluator.rs、model.rs、scoring.rs、fixed.rs、recursive.rs和RECURSIVE_UTILITY.md全部内容，核对Git blob与本地完整字节，并与前次审阅的7e6060e2290d126527565933ba74a50836990ed0逐内容比较：六份完全相同。此次只读源码、比较字节与纸面推导，新增模型/DP/训练/NDU候选评价均为0。

完整字节和版本见REMOTE_SOURCE_PINS.json及SOURCE_COMPARISON.json，不能把主分支移动本身当作NDU行为已变化，也不能将旧记忆直接当最新源码。

## 1. 当前消费者实际执行的目标结构

候选先通过完整贡献、objective/generation、必要器官、硬可行性、风险和资源上限，再计算Pareto前沿；多元素前沿在提供标量化时才进入score_frontier。结果是advisory recommendation，没有模型写入或生产采用效果。

效用最多8轴、候选最多128、风险与资源各32轴。177世界或全部状态的逐点保护适合由上游完整输入验证生成硬可行性结果，不能每个状态占一个效用轴。Sum、Maximum、Minimum、RequireEqual按声明规则聚合；全部贡献结构和次序必须绑定。

当前严格支配不允许其他轴退化，至少一轴改善超过其容差。scalarization的完整轴、非负[0,1]权重和sum1检查位于score_frontier；唯一前沿分支不会执行该检查。uncertainty被收集和返回，但scoring读取utility，不自动扣除uncertainty。定义风险调整目标时，上游必须明确计算公式和数据，不能猜消费者会代为处理。

来源：[当前evaluator](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6007681c4e37a4d99ea03890a670628737e0cb5f/codex-rs/hepta-ndu/src/evaluator.rs)、[当前scoring](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6007681c4e37a4d99ea03890a670628737e0cb5f/codex-rs/hepta-ndu/src/scoring.rs)、[model](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6007681c4e37a4d99ea03890a670628737e0cb5f/codex-rs/hepta-ndu/src/model.rs)。

## 2. 逐状态价值支配可以直接传递到哪些轴

在当前保存世界的共同DAG、合法动作、支付与law下，已完成的a/b比较给出抽象策略πB的VπB≥V_R3及VπB≥V_e6。若一个事前固定的最大化效用轴为

\[
U_j(V)=\sum_{\ell,s}\mu_{j,\ell,s}V_\ell(s),\qquad\mu_{j,\ell,s}\ge0,
\]

则该轴不降低。对该值使用同一正尺度仿射归一化、同一单调裁剪和同一Q32最近偶舍入，也保留弱不等式；Q32舍入是单调函数，因此这里不需要把每个正增量都大于一个ULP作为弱非退化的前提。只有当证明来自近似区间而非精确比较时，才需保留各侧误差包络。

对完全相同贡献结构的Sum、Maximum、Minimum，这一逐贡献弱序会传递到聚合值。RequireEqual不同：原贡献(0,0)可通过，新贡献(1,0)虽然分别不降，却触发AggregationConflict。因而这类轴还须独立证明新贡献仍完全相等。

若所有最大化轴不降、最小化轴不升，且硬可行性仍通过，候选在这些轴上弱支配参照。至少一轴的Q32原整数改善严格大于其实际容差时，当前Pareto逻辑才认定严格支配。小的真实增益可能量化同分；这不是负收益，也不保证唯一推荐。

若进入合法标量化分支，非负固定权重的Q32乘法最近偶舍入同样单调。只要当前checked乘法、加减全部成功，逐轴方向正确便保证标量分数不降。该命题使用实际冻结Q32权重，不声称使用任意理想实数权重的评分相同；未知溢出不能由最终代数形式有限来豁免。[固定乘法源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6007681c4e37a4d99ea03890a670628737e0cb5f/codex-rs/hepta-ndu/src/fixed.rs)保持原字不变。

## 3. 目前仍不能从a/b继承的量

候选参数的位移、增加的单元、序列化大小、真实推理或研发费用，未被VπB≥V_e6覆盖。收益分布的方差、尾部损失、校准、candidate-own law、不同输入状态或成本奖励变更，也不是这个价值比较的自动推论。它们若出现在效用、risk、resource或硬约束里，应按对应定义重新验证。

特别是新增残差ReLU容量即使保持原Belief输出和保护点Q字，仍产生可测的额外存储与推理工作。不能一方面使用新容量恢复动作，另一方面把资源轴写成父模型原值。固定48单元的合并路线则需要保留旧功能误差及可能的Belief变化，两条路线成本与可行性各自核验。

同样，当前a/b只涵盖一个已曝光世界的两条固定law。它们是配对条件，不是两份独立泛化样本；全177保护、Fresh6和Pocket4真实forward仍按原冻结规则判断。

## 4. 递归效用不是同一个策略价值算子

当前recursive.rs消费1..512事件的确定有限路径，倒序做clip(instant+RNE_Q32(discount·continuation))；discount∈[0,1]，加法在i128后裁剪。它没有读取Hepta世界P、原状态策略表或原a/b残差，也没有构造随机最优控制器。要把本轮策略价值喂入该接口，仍需完整路径、偏好、独立终点与单位来源，不能用结果文件的非零digest代替这些事实。

同一已量化瞬时值、折扣与边界下，其原路径舍入界仍为e_k≤discount_k e_{k+1}+2^-33，最终不超过(n−k)2^-33。这是数值误差界，不是当前新权重的收益或全局最优证明。来源：[当前recursive](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6007681c4e37a4d99ea03890a670628737e0cb5f/codex-rs/hepta-ndu/src/recursive.rs)。

## 5. 后继可实现的接口

权重规划器应输出不可变父模型、新参数/程序、固定objective/profile/policy、完整状态和law身份及实际执行数值profile。模型消费者先独立验机器动作与原保护目标，再将按明确公式得到的效用、风险、资源和可行性送入NDU。只有所有与编辑无关的贡献确实保持原值，才可复用；修改的容量和成本按真实新值入账。

当前evaluate_candidates是在已提交有限候选集合上比较，不会自行搜索权重。单个凸内层或解析尺度可以在其限定族内最优，但不能称完成任意网络的全局权重优化。由NDU推荐到实际参数写入、验证和失败回滚，仍由独立事务消费链负责。现有HIA研究链的实际回滚证据保持，未执行新的生产指针切换。
