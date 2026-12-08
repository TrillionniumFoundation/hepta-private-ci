# 全局 catalog 根与正流 actor 辅助路径的组合

本文只增加已证明的有限 catalog 条件 oracle 与 fixed-half 内容控制器之间的全局数据根。它给出正确梯度、包含所有失败查询的成本和有限总预算偏差。没有执行新的 native、Torch、provider 或 optimizer；旧 fixed-half engine 也没有因此自动获得新的接口。

## 1. 冻结目标与信息条件

令公开输入类 x 的原质量为 p_x，Σp_x=1，且 p_x 与 actor 参数 φ 无关。每个类从由公开 x 决定的不可变初态 s₀(x) 开始；如初始化有随机性，应将其与 x 一起作为声明的、φ 无关的初态核抽样。完整公开输入和真实 native state 保留在条件状态中。

内容层最多 H 步，非固定 STOP 节点的 utility 是

\[
U_t=\tfrac12+\frac{1/2}{E_{\pi_\phi K}C_{t+1}},\qquad C_t=1/U_t\in[1/2,1].
\]

生成器、encoder、emission、动作支持、STOP 边界与 flow 均冻结。叶节点按正确的 observed-information 条件 law 独立抽真实媒体和 posterior target，再返回 reciprocal Bernoulli coin。有限 catalog 的完整 typed-public 分组和不泄漏条件见 `FINITE_CATALOG_CONDITIONAL_ORACLE_AND_NATIVE_CONTRACT.zh-CN.md`。私有根 target 不能被复用为各条独立条件世界。

记 C_x=C₀(s₀(x))。此处全数据目标明确定义为

\[
q_* = \sum_xp_x C_x,\qquad U_* = 1/q_*.
\tag{1}
\]

不是按 p_x 平均各类 U_x，也不是在 data root 再加一次 i=β=1/2 的正流变换。single-output G=1+k 仍是偏好效用；本文不赋予它 distribution propriety。

## 2. 只在内容控制器外增加一个 class-rejection 根

一次完整采样执行：

1. fresh 抽 x∼p_x，取得其原始不可变 s₀(x)。此 class-draw/initialization primitive 没有 actor score token。
2. 从该初态，用独立完整递归 oracle 查询 B，其条件成功率恰为 C_x。所有子树、失败叶、媒体、target 和随机数工作计费。
3. B=0 时重新抽一个 class；不能保留该私有 target 或把旧内部未来当下一次查询。
4. B=1 时只保留这次最初提出的 x、s₀(x)，丢弃其内部已被成功条件化的未来。在 s₀(x) 上使用 **fresh outer future** 启动已有 fixed-half 内容 tilted-path 算法，返回其完整梯度 G_x。

这实现一个 i=0、β=1 的虚拟数据根。它只用于训练辅助采样；部署面对给定用户输入时，不能拒绝或重选该输入来冒称同一部署 law。

每次根尝试 iid，B 的边缘率为 q_*。接受的类 law 是

\[
\widetilde p_x=\frac{p_x C_x}{q_*}.
\tag{2}
\]

条件内容算法已有 E[G_x|x]=∇φlogU_x=−∇φC_x/C_x，所以

\[
E G=\sum_x\widetilde p_x\frac{-\nabla_\phi C_x}{C_x}
=-\frac{\sum_xp_x\nabla_\phi C_x}{q_*}
=\boxed{\nabla_\phi\log U_*}.
\tag{3}
\]

这一步没有对辅助采样器另作自动微分。data-root 的 actor token 为零；根检验 oracle 的内部 policy scores 只用于审计，不叠加到最后的 outer-score 和。式 (3) 已正确处理 C_x 的参数依赖。若 p_x 本身可学习，或初始化/生成器依赖同一可训练参数块，则需增加其导数，不能沿用零 token 结论。

## 3. 成本与成功可以相关，仍可用 renewal

令 T_x、W_x 分别是一次完整 C_x 查询的原内容核调用数、primitive 数；primitive 计每次内部尝试和每次完整 terminal query。取 n=H+1，既有 oracle 的更强条件界为

\[
E T_x\le2H C_x,\qquad E W_x\le2n C_x,\qquad
E W_x^2\le a_n C_x,
\quad a_n=\tfrac43n^3+3n^2-\tfrac13n.
\tag{4}
\]

一次新的 class draw/initialization 额外计一个 primitive。令 A 是直到第一个 class-query 成功的所有根成本，单次成本 L=1+W_x；令 q=q_*。每轮 L 与 B 可以相关，但下一轮与此前独立，因此

\[
E A = E L+(1-q)E A=E L/q
\le 1/q+2n\le2n+2.
\tag{5}
\]

相同论证给根阶段 E[总内容核调用]≤2H。接受类后的 fresh 内容 outer 成本 O 条件于任意 x 都满足 E[O|x]≤6n、E[原核调用|x]≤6H。于是

\[
\boxed{E K_{\rm total}\le8H,\qquad
E W_{\rm total}\le8H+10.}
\tag{6}
\]

如果只使用单次查询的松 uniform 界 2H、2(H+1)，也能得到原先提出的 10H、10H+12；它们有效但没利用式 (4) 的 C 加权结构。这里的新常数没有删掉任何失败工作。

这些是声明操作次数，不是墙钟、FLOPs、内存或归档大小界。类初始化、state clone、actor 运算、target 采样、全部 emission/codec/评分与证据写入须按实际费用登记。一次 primitive 内的工作不能因计数为一就被说成廉价或满足 provider 的 600 秒上限。

## 4. 根成本二阶矩与全局 cap 偏差

定义

\[
\mathcal L_d=a_d+8d^2+16d+6.
\]

由式 (4)，

\[
E L^2\le1+(4n+a_n)q,\qquad
\ell_0:=E[L1\{B=0\}]\le1-q+2nq.
\]

保持 cost-success 相关性的 renewal 方程是

\[
E A^2=\{E L^2+2\ell_0 E A\}/q
\le\boxed{\mathcal L_n}.
\tag{7}
\]

最后一步用 q≥1/2：1/q≤2、(1−q)/q≤1。既有内容算法条件二阶界 E[O²|x]≤30𝓛_H。因为 outer future 在整个已发生根历史之后新鲜生成，E[O|根历史,x]≤6n，尽管 A 和接受的 x 一般相关，仍有 E[AO]≤6n E A。故

\[
E W_{\rm total}^2\le D_H:={\mathcal L}_{H+1}
+30{\mathcal L}_H+24(H+1)(H+2).
\tag{8}
\]

如果每个合法 action score 范数≤B，条件 outer 梯度的二阶矩≤10B²；换成式 (2) 的 class mixture 后仍然

\[
E\|G\|^2\le10B^2.
\tag{9}
\]

这只需原来明确的末层 actor scope，例如 tanh hidden 的 B²=2(d_h+1)。全 MLP 不自动有同一个统一 B；需要另外的 state/parameter moment 条件。二阶绝对上界也不保证相对信噪比或优化效率。

预登记一个共享的总 primitive cap R，覆盖 class draws、所有 root oracle 内部查询，以及接受后的完整 outer 查询。任何内部层用尽预算都返回 **整份零梯度**，不能返回已有的部分 outer-score。耦合无限算法得到 G_R=G·1{W_total≤R}，从而

\[
\boxed{\|E G_R-\nabla_\phi\log U_*\|
\le B\sqrt{10D_H}/R,\qquad E\|G_R\|^2\le10B^2.}
\tag{10}
\]

还可用路径最多 H 条 actor edges 得到 BHD_H/R² 的另一有效界。H=0 且 boundary 对 actor 参数独立时，梯度本来为零，可直接返回，不需要为零梯度启动 class rejection。错误 posterior、非预登记 numerical failure、外部超时和失联不等于计数 cap，不能事后统一归为上式的零梯度 outcome。

**总 primitive cap 不一般保持梯度方向。** 它不同于只限制 iid complete-root 尝试数 N 的几何截断；不同 class 和内部路径的工作量不同，因此不能套用另一个 whole-root 后端的共同缩放、同 optimum 或 Φ_N 梯度结论。式 (10) 是偏差上界。

## 5. 新 engine 的最小接口边界

- `draw_public_initial(call_id)` 只按原 class 质量抽公开 typed bytes 并产生不可变初态。评分器持有 posterior 表，policy 不读取私有 member/target、其 digest 或 target-dependent elapsed clock。记录实际初始化成本。
- `continuation_coin(initial_state, H, shared_budget, fresh_query_id)` 运行完整正确条件 oracle；新 target/emission/core/actor 创新不复用已经接受的内部 future。此入口不能依靠复制同一 RNG 状态制造“独立”样本。
- `conditional_outer(initial_state, H, shared_budget, fresh_query_id)` 返回既有 fixed-half 内容辅助路径，仅其返回的 outer edges 带梯度 token。
- `SharedBudget` 是这三个阶段唯一计数器；新的 invariant 是 `primitives = class_draws + proposals + leaf_queries`。一次 cap outcome 清空整份梯度，同时保留已发生的根及内容前缀、每类实际费用与 RNG/state receipt。

旧 `TiltedActorSampler` 只有自己的 cap、私有 `_query` 和 `primitives=proposals+leaves` invariant。分别新建两个旧实例、私自调用内部方法或重置剩余 cap，不构成这份新协议的资格。应另建明确 adapter/API，保留旧源和旧 trace tests；根类抽样没有动作，不能用虚构 actor action 填进旧 Proposal 规则。

此内容核仍是声明的有限步生成 profile。上述 actor 梯度不闭合 encoder/generator 联合梯度、不修复连续时钟、不证明全局神经最优，也不等于已最优管理真实墙钟成本。

## 6. 最小独立精确参考

`global_catalog_virtual_root_reference.py` 仅用两公开类、每类一个内容步和两个动作。内部 retries 和 global class rejection 用有理 PGF 解析求和；accepted class 的 marked PGF 再乘其 **fresh** outer PGF。没有采样或 native 调用。

原 class 质量为 (1/3,2/3)，C=(10/11,4/5)。因此 q_*=46/55、接受质量为 (25/69,44/69)。两个独立 actor 方向的正确梯度为 (6/253,−33/1610)，原质量直接平均 conditional 梯度却是 (6/275,−3/140)，两者不同。

实际精确通过 K/primitive 两个记账 profile：期望完整 K calls=64/23；完整 primitive=311/46，二阶矩=27344/529。primitive cap R=12 的梯度为 (4331/186624,−1795/93312)，与无限梯度不共线；参考逐项检查式 (6)–(10) 和方向变化。K-only cap 仅作为计数诊断，不作为 native 完整预算定义。

参考依赖已发布的 Jet/Dual 数学实现，未扩展旧 finite grids。原生完整 catalog 分组、条件 target law、媒体 law、共享预算和 whole-tree 失败留存仍需新的实际 qualification。
