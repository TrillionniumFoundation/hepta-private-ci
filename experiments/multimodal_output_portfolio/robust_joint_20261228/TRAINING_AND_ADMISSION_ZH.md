# 固定 kernel 中的 actor 学习与部署效用准入

本附录使用 THEORY_ZH.md 的 C2 完整联合 law 事件；严格二原子 profile 可使用 C2b 事件。
这里只证明同一外部固定目标下的策略更新保证，不把 law-changing 基础模型训练归入现有保证。
源码基线 dcf21de7635ae7f295f87748bee040bc49f62bd5，两个冻结 runner 不变。

## 1. actor 与生成世界

固定有限时域、充分状态 s、合法动作表 A_t(s)、已知终端 g，以及每个 row 的完整有限联合支持。
当前 epoch 的条件 kernel 为 P_{t,s,a}(r,s')，满足 C2 的固定条件 law 假设。
剩余预算、必需输出、物理时间等要进入状态或合法性规则；效用优势不能替代合法性。

actor 参数 psi 只决定 pi_psi(a|t,s)，可由同批数据选择或训练。
改变 actor 会改变整个轨迹的混合分布，但不改变给定 (t,s,a) 后的条件 kernel。
这是全 law 事件能够涵盖 actor 学习的关键。

world-generator 参数 theta 决定初值、状态更新、事件/reset 或输出解码。
encoder 更新若改写充分状态的语义，或 encoder/dynamics/decoder 更新改变同一 row 的条件结果分布，就改变 P。
仅在已完整覆盖、语义不变的固定有限状态中重新选择可执行初态 e(i)，不必改变条件 kernel。
当输入 law mu 已知、目标和条件 kernel 不变时，可以重算 root 初始聚合，复用这些 row 的置信集合。
当前连续可训练初始化不自动满足有限状态完整覆盖；新增未覆盖状态或改写状态语义需要另建覆盖条件。
共享权重同时影响 actor 与这些部分时，按 law-changing 处理。
仅在固定充分状态上计算路由的纯 actor 特征层可更新；模块名称不能替代这一条件判断。

## 2. 已知输入 law 与固定 root 目标

设输入集合 I 有限、真实输入 law mu 已知、encoder 给出初始状态 e(i)。
e 可以冻结，也可在第 1 节已经完整覆盖的固定有限状态内重新选择；它必须是只依赖合法已见输入的可执行初始化。
有限 benchmark 的均匀 law 可由实验设计定义；业务输入的一批经验样本不能自动视为已知总体 law。
未知 mu 需要另立覆盖事件并分配失败预算，或纳入合格的初始联合 row。

固定 eta>0，与现有 entropic backup 一致的 root 目标为

\[
J_P(\pi)=C_\eta(V^\pi_{0,P}(e(i));\mu(i)),\qquad
C_\eta(x;q)=-\eta^{-1}\log\sum_iq_i e^{-\eta x_i}.
\]

这在输入揭示前聚合效用。若外部目标明确选择 E_mu[V]，可用这个单调期望替换 root 聚合；
比较中必须保持口径，不能将 mean conditional regret 当成 root CE。
一般 NDU/非线性 BSDE driver 还需自己的单调性和评估证明。

## 3. 同一个事件覆盖数据依赖策略

令 E 为 C2 的全 row、全访问时刻覆盖事件，Pr(E)>=1-alpha。
在 E 上每个真实 P 位于其置信集合 B。
对任何合法确定性 Markov 策略 pi，终端上下值均为 g，递归定义

\[
V_t^{\pi,-}(s)=\inf_{q\in B_{t,s,\pi_t(s)}}
 C_\eta(r+V_{t+1}^{\pi,-}(s');q),
\quad
V_t^{\pi,+}(s)=\sup_{q\in B_{t,s,\pi_t(s)}}
 C_\eta(r+V_{t+1}^{\pi,+}(s');q).
\]

用同一个已知 mu 对上下值作 root 聚合，记 L(pi)、U(pi)。
CE 的单调性及反向归纳给出

\[
L(\pi)\le J_P(\pi)\le U(\pi)
\quad\text{对全部合法 pi 同时成立。}
\]

E 约束完整 law，故所有 continuation 同时有效，包括同批数据训练出的 continuation。
同一事件也覆盖上述有限已覆盖状态中的全部合法初态选择 e；比较时分别按候选与基线的 e 重算 root 聚合。
上述逐路径全策略结论允许代入同数据选择的候选 pi_hat 和基线 pi_0，
不需要将其误当作独立目标，也不按候选数另乘 union bound。
这不保证优化器收敛、能找到改进候选或达到全局最优。

随机 actor 需将 action 与 outcome 的概率相乘，不能把各 action 的 CE 算术平均。
同 eta 时，先求 Q_a=C_eta(r+v(s');P_{t,s,a})，再求 C_eta(Q_a;pi(a|s))，
与直接联合聚合等价；代入 Q_a 的上下界即可得到随机策略的同类界。

未采样 row 不可虚构经验中心；需明确拒绝、完整声明 simplex 或合格 fallback。
Python 原语当前拒绝空 row，没有自动实现这些 planner 选择。
候选触及未覆盖支持或未声明 action 时不满足本准入条件。

## 4. 净效用准入命题

设候选相对基线额外产生确定效用扣减 d，已知 d<=c。
c 必须与冻结 reward/utility 同单位。随机费用、action-dependent 成本或延迟风险应进入联合 reward/state，
不能用平均货币费用随意在 root CE 外相减。
确定扣减之所以可外置，是 entropic CE 满足 C_eta(X-d)=C_eta(X)-d。

固定严格改进余量 epsilon>=0。允许在同一 epoch 自适应选择候选和检查时点；准入要求

\[
L(\widehat\pi)>U(\pi_0)+c+\epsilon.
\]

**命题。** 在 E 上，每次满足准入条件都有

\[
J_P(\widehat\pi)-d-J_P(\pi_0)>\epsilon.
\]

因此本 epoch 内“至少一次获准却未达到声明效用增益”的概率至多 alpha。

**证明。** E 上同时有 J_P(pi_hat)>=L(pi_hat)、J_P(pi_0)<=U(pi_0)，且 d<=c。
净增益至少为 L(pi_hat)-U(pi_0)-c，依准入条件严格大于 epsilon。
E 已覆盖全策略、全访问次数，同 epoch 任意自适应检查不再额外花费失败预算。证毕。

此保证针对未来部署 law 的条件效用，不保证每个随机输出都优于基线。
阈值未达成表示证据不足，不证明候选无效；矩形 row 集与 baseline 上界可能很保守。
该结果是实数算术命题：若近似计算仅返回 L_hat、U_hat，还需确定误差界
L_hat-e_L<=L、U<=U_hat+e_U，并检查
L_hat-e_L>U_hat+e_U+c+epsilon。
平均测试误差不能自动替代确定误差界；当前 F64 原语没有有向舍入保证。

## 5. law-changing 的界限

theta 更新改变条件 kernel、支持、评分或状态抽象语义时，旧事件没有覆盖新模型。
初始状态映射改变本身不蕴含条件 kernel 改变：仅在已完整覆盖的固定有限状态中重选 e(i)，且 mu、条件 kernel 和目标不变，可复用原事件并重算初始聚合。
若映射引入未覆盖状态、改变条件信息或状态语义，原事件就不能自动覆盖；本轮连续可训练初始化属于需要另行论证的情形。
新版本号不能自行恢复覆盖；静默 drift 或不足状态也不由身份字符串排除。
有效路径需要以下任一实际前提：

- 冻结新 theta，开始新 epoch，并为跨 epoch 总体声明安排失败预算；
- 对已声明参数族另证同时覆盖的 parametric uniform law，解释复用数据与各目标 kernel 的关系；
- 有限模型版本预先纳入 action/row 家族，每个版本用其合格数据，M 与预算从开始包含全部版本。

这些是统计要求，并非当前已实现的完整训练机制。
只有某些 row 被证明 law 完全相同，才能复用相应旧数据；标识相同不是证明。
训练评分模型、修改 eta 或成功定义会改写外部目标，不能宣称在原目标下获得增益。

现有证据可支持冻结生成世界、固定目标和输入 law 下训练路由 actor，再以 root 效用区间准入。
HCSN encoder/neurons/cells/decoder 的端到端训练仍需要新 epoch 或统一覆盖理论及真实数据证据。
