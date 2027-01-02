# 干细胞的充分状态、分化与跨模型迁移

日期：2027-01-02。本补充给出可以直接约束 Cell 接口的数学条件、反例和有限有理算术检查，接续仓库唯一开发规划。它不是新的生产状态 owner，也不把有限受控模型定理推广到全部 NDU 或自然任务。

现有[功能仿生规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19ad85d782f3e5dcbf0ba391ef1d6a324ff1caa0/docs/learning/NEURAL_BIOMIMICRY_SPEC.md)已经要求信息瓶颈分析、有限组合误差、充分状态、同预算对照和2×2改进器交换。本报告将其中的状态与迁移要求具体化为受控转移条件和可复核反例；这些标准有限MDP推导不是新的通用逼近或RSI理论。规范固定blob为 `fbda5bf36ac1aad3d38606a5fd4ae1474704545f`。

## 1. 选择干细胞应先选择它必须保留的信息

共同协议可以统一版本、端口、时间、预算、信用和谱系；共同标量状态通常不能统一不同计算核。判断一个状态是否足够，应问：同一状态代表的两个历史，在所有允许的后续行动下，是否具有相同的奖励、费用、终止条件和后继状态分布？只要求当前读出相同是不够的。

现有 `CellKernelV1::Checkpoint` 已经按核保留具体类型；`CellKernelSignalV1` 是供策略使用的有界读出，不是完整 checkpoint。`CellRepresentationV1` 的两个 Q24 通道也不保证是任意控制问题的充分状态。基础实现应继续保留这些层次。[kernel](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19ad85d782f3e5dcbf0ba391ef1d6a324ff1caa0/codex-rs/hepta-neuron/src/cell_kernel.rs)、[types](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19ad85d782f3e5dcbf0ba391ef1d6a324ff1caa0/codex-rs/hepta-neuron/src/cell_types.rs)

联合 belief、程序进度、剩余资源、真实截止和延迟信用可分别影响决策或学习。不能因为它们不出现在一个当前 readout 中而删除。分化可以共享底座和计算，但不能复制一份局部奖励后便把各细胞视为独立的 NDU 主体。

## 2. 精确受控状态抽象

考虑有限状态集 S、有限动作集、折扣 γ∈[0,1) 的 MDP，奖励有界。令 φ:S→Z 为候选抽象。以下条件对每个 φ(s)=φ(t)=z 和允许动作 a 成立：

1. s、t 的合法动作集相同；终止、重置和剩余时间若影响后续过程，应包含在状态中。
2. r(s,a)=r(t,a)=r̄(z,a)。需要独立核算的费用分量也分别保持，不能先隐去约束再比较标量奖励。
3. 对每个 z′，Σ_{s′:φ(s′)=z′}P(s′|s,a)=Σ_{s′:φ(s′)=z′}P(s′|t,a)=P̄(z′|z,a)。

**结论。** 每个抽象平稳策略 π̄ 可提升为 π(s)=π̄(φ(s))，其完整状态价值满足 V^π(s)=V̄^π̄(φ(s))；完整模型与抽象模型的最优价值也满足 V*(s)=V̄*(φ(s))。因此存在一个只用抽象状态的完整模型最优策略。

**证明。** 记提升算子 Lf(s)=f(φ(s))。由条件2、3，固定策略 Bellman 算子满足 T^π L=L T̄^π̄；条件1允许对相同动作集合取最大，故最优 Bellman 算子同样满足 T L=L T̄。两侧算子在上确界范数下均为 γ 压缩，提升后的抽象不动点是完整算子的不动点，由唯一性得结论。有限时域的同类结论由从终端向前的归纳得到，须把剩余步数或相应时刻保留在状态里。

这是充分条件，也给出可检验的接口义务；没有声称每个任务的最小状态都必须满足某种固定维数。非线性递归 NDU 还需要保持其实际条件分布、聚合函数和时间一致性，不能把这里的线性条件期望证明直接移过去。

## 3. 相同边缘分布会要求相反的行动

令隐藏变量为两个二值量 (Z1,Z2)。两个合法 posterior 为：

| posterior | P(00) | P(01) | P(10) | P(11) |
| --- | ---: | ---: | ---: | ---: |
| b+ | 1/2 | 0 | 0 | 1/2 |
| b− | 0 | 1/2 | 1/2 | 0 |

它们都有 P(Z1=1)=P(Z2=1)=1/2。行动是预测两者“相等”或“不相等”，预测正确得到1，否则0。b+ 的唯一最优动作是相等，b− 的唯一最优动作是不相等。知道完整 joint 时效用为1；如果两种情境先验为 p、1−p，而运行器只接收两个边缘概率，则任何依赖该输入的策略都不能区分它们，最佳期望效用为 max(p,1−p)，损失为 min(p,1−p)。p=1/2 时损失为1/2。

因此 Pair 的 joint checkpoint、Gaussian 的协方差等信息是否可以压缩，要由具体任务的充分性或误差界决定。两个概率读出、两个置信度或相同激活值，不提供一般的联合控制等价性。这里的反例不声称现有完整 checkpoint 已经丢失 joint；现有实现保留 joint 正是应复用的设计。

## 4. 近似压缩如何传递到控制误差

假设动作集合仍精确保持，|r|、|r̄|≤R，且对所有 s、a：

\[
|r(s,a)-\bar r(\phi(s),a)|\le\epsilon_r,
\qquad
\operatorname{TV}(\phi_\#P(\cdot|s,a),\bar P(\cdot|\phi(s),a))\le\epsilon_p.
\]

这里 TV 是 L1 距离的一半。使用有界函数的期望差不等式 |E_P f−E_Q f|≤2 TV(P,Q)∥f∥∞ 和 Bellman 压缩性，得到

\[
\|V^*-L\bar V^*\|_\infty\le B,
\quad
B=\frac{\epsilon_r}{1-\gamma}
+\frac{2\gamma R\epsilon_p}{(1-\gamma)^2}.
\]

**证明。** 对抽象最优价值，∥V̄*∥∞≤R/(1−γ)，所以一次 Bellman 运算误差不超过 εr+2γεpR/(1−γ)。设 E=∥V*−LV̄*∥∞，插入 TLV̄* 后得 E≤γE+εr+2γεpR/(1−γ)，整理即得 B。

对抽象最优策略 π̄*，同样的固定策略推导给 ∥V^{lift(π̄*)}−LV̄*∥∞≤B，因此策略损失满足

\[
0\le V^*(s)-V^{\operatorname{lift}(\bar\pi^*)}(s)\le2B.
\]

有限 H 步、无折扣、终端价值为0时，相同归纳给 B_H=Hεr+RεpH(H−1)，策略损失至多2B_H。这个界可以保守，但明确指出：长视野会放大转移近似误差。不能只报告平均重构误差，就断言行动和长期效用保持。

动作合法性、外部效果资格、预算和终止不能用小均方误差替代。若压缩把合法与不合法状态合并，前述定理的条件已经失效。

## 5. 改变参数后，旧状态何时能直接迁移

令 Sθ(h) 表示模型 θ 在历史 h 上形成的数值状态。给定旧 θ0、新 θ1，希望从旧状态确定正确新状态，而不重新读取历史。存在映射 Ψ 满足

\[
\Psi(S_{\theta_0}(h))=S_{\theta_1}(h)\quad\text{对所有允许历史 }h
\]

的充要条件是：任意 h1、h2，只要 Sθ0(h1)=Sθ0(h2)，就有 Sθ1(h1)=Sθ1(h2)。必要性由同一输入必须得到同一输出直接成立；充分性是在旧状态对应的历史等价类上定义 Ψ，新状态因条件而与代表元无关。

**反例。** 隐变量 Z 的先验为1/2，观测有 A、B、C 三个符号。旧模型的 P(A,B,C|Z=1)=(2/5,2/5,1/5)，P(A,B,C|Z=0)=(1/5,1/5,3/5)。单符号历史 A、B 都给 posterior 2/3，长度也都为1。新模型改为 (1/2,3/10,1/5) 与 (1/5,2/5,2/5)，则同两段历史的正确 posterior 分别为5/7和3/7。

因此，即使旧 posterior 加 sequence 都相同，参数编辑后也不能仅靠它们恢复新模型的正确 posterior。应保留足以计算新状态的冻结历史/充分统计，或提供对特定编辑有效的迁移式；近似迁移则需明确误差及后续控制影响。此例只说明数值状态压缩的限制，不声称原 journal 中保存的完整历史相同，也不涉及改变任何身份验证机制。

Gaussian/Phase 的实际迁移应核对现有模型和历史保存边界。新模型加载成功、旧 checkpoint 字节能反序列化、generation 已递增，均不足以证明“新模型下的同历史状态正确”。

## 6. 对 HIA 与宿主层的具体接线要求

| 现有接线 | 已有能力 | 本研究给出的下一项验收 |
| --- | --- | --- |
| CellKernelV1 / typed Checkpoint | 核特定状态、frontier和回放 | 每种核写明状态变量、合法动作、观测更新和迁移充分性，读出不替代 checkpoint |
| CellRoleKernelV1 / bind_role | 七族角色与既有内核绑定 | Gaussian 当前明确拒绝传统 role wrapper；应沿异步原 owner 增加真实 metric/decision 适配，不能用同步包装掩盖 worker 路径 |
| CellUpdateRequestV1 | 基础版本、数据、信用、mask和预算的绑定 | 修改真实参数后验证新状态确实对应新参数及原历史，再进入独立评价和采用 |
| AgentdInvocationBudgetV1 | 原开始时间、只收紧截止、worker持有permit到真正结束 | 器官并发继续使用原租约与截止，超时不能释放仍工作的资源或重新获得完整预算 |
| infer-core journal Budget | 多个保留量的溢出检查和统一容量检查，已有HIA ABI | 继续由原 journal 持久化，不为分化创建第二套“总预算” |
| OrganHostV1 | 一跳、进程内只读路由与owner迁移回调 | 动态反馈、并行join、外部动作和持久迁移需独立接入已有owner；图配置或回调存在不等于这些能力已完成 |

新增补读源码固定在19ad85d7：[invocation budget](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19ad85d782f3e5dcbf0ba391ef1d6a324ff1caa0/codex-rs/hepta-agentd/src/intelligence_invocation_budget.rs) blob `9f612c3c7da77e3a89503506c4df90431dcc1228`；[journal budget](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19ad85d782f3e5dcbf0ba391ef1d6a324ff1caa0/codex-rs/hepta-infer-core/src/journal_budget.rs) blob `561c85cb7b59b69db96d90853139ccd0e9403a40`；[organ runtime](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19ad85d782f3e5dcbf0ba391ef1d6a324ff1caa0/codex-rs/hepta-control-plane/src/organ_runtime.rs) blob `b237ab3595f89070cbf81693ba728430a8ea0a9d`。这些是主审计读集之后的补充，不改变原63项清单。

具体实施应先选择一个已有资格的核，完成“固定原历史→产生非平凡参数候选→按新模型恢复状态→HIA数值核/typed caller→原owner冷读→下一任务”的纵向验收，然后才扩展到其他核。统一的是协议和责任，数值内核、异步路径与状态表示保持其正确类型。

## 7. 可复核有限实验

`python3 state_sufficiency_exact.py` 使用标准库 Fraction，检查上述 joint 与迁移反例，并枚举一个预先写死的200模型族：3个完整状态、2个抽象状态、2个动作，φ=(0,0,1)，γ∈{1/2,3/4}，两个基础转移概率各取{1/4,3/4}，奖励和转移扰动各取{−1/4,−1/8,0,1/8,1/4}。

每个模型用有理高斯消元求解全部8个完整、4个抽象确定性平稳策略，再独立求提升策略价值，检查价值误差B与策略损失2B。8个精确抽象模型额外验证全部4个抽象策略的32次价值等式。结果保存为[STATE_SUFFICIENCY_RESULT.json](STATE_SUFFICIENCY_RESULT.json)，包含全部200项数值，而非只保留成功摘要。

这些计算检查有限实例与实现；一般定理来自上文证明。它们不含Agent episode、训练、真实参数更新、生产采用，也不替代现有Gaussian的实际数值资格和业务接线。

