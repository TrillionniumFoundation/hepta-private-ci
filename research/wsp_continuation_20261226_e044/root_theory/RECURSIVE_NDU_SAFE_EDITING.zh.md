# 从全局 CVaR 到递归 NDU：直接权重编辑需要的比较条件

**可迁移的核心是固定外部价值规则下的安全动作改善。** 对有限期限、保持序的递归价值算子，可以先计算基线的续行价值，再把具有非负基线优势的动作编译为权重约束。对一般含 \(Z\) 的 FBSDE 离散步骤，单独要求 generator 对 \(U\) 单调还不够；条件协方差、步长和 \(Z\) 敏感度共同决定比较性质。

本稿给出条件证明、与当前源码的对应关系和人工精确算术验证。它不把既有静态 CVaR 实验改称为完整 NDU，也没有新运行模型或修改效用定义。

## 1. 当前实现的绑定

核读的是 hepta-private-ci 提交 **d41e7663870ad0cdebbdacc98a1d11986b31911c** 中：

- [NDU_FBSDE_SPEC.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d41e7663870ad0cdebbdacc98a1d11986b31911c/docs/learning/NDU_FBSDE_SPEC.md)：固定目标、前后向模型、条件协方差及候选参数与选中快照的区分。
- [RECURSIVE_UTILITY.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d41e7663870ad0cdebbdacc98a1d11986b31911c/codex-rs/hepta-ndu/RECURSIVE_UTILITY.md)：有限期限标量、零噪声 Q32 递归实现范围。
- [recursive.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d41e7663870ad0cdebbdacc98a1d11986b31911c/codex-rs/hepta-ndu/src/recursive.rs)：实际递推、输入拒绝与投影。

源码中的确定性接口接收不可变路径，要求1至512个事件、折扣在 \([0,1]\)、固定界与有效终端值，并计算
\[
 U_k=\operatorname{clip}\left(r_k+
             \operatorname{RTE}_{Q32}(\gamma_k U_{k+1})\right).
\]
它不是动作图求解器或已运行的随机 FBSDE。下文动作图是可供 WSP 规划器使用的分析扩展，尚不属于现有生产能力。

## 2. 有限图上的安全编辑命题

令 \(s\) 包含评价所需完整信息，时间或拓扑序严格向前。每个合法动作有固定递归算子
\[
 T_{s,a}:v_{\operatorname{succ}(s,a)}\longmapsto\mathbb R.
\]
它包含此步资源成本、时间、终止和已声明的风险聚合。固定外部目标、条件 law、终端值和基线策略 \(\pi_0\)，逆序得到
\[
 V_0(s)=T_{s,\pi_0(s)}(V_0).
\]
若各 \(T_{s,a}\) 在相关值域按坐标保持序，且实际候选动作于完整允许支持的每个状态满足
\[
 T_{s,\pi(s)}(V_0)\ge V_0(s), \tag{1}
\]
则 \(V_\pi(s)\ge V_0(s)\)，包括根部全局值。

**证明。** 终端值相同。已知全部后继上 \(V_\pi\ge V_0\)，则
\[
 V_\pi(s)=T_{s,\pi(s)}(V_\pi)
 \ge T_{s,\pi(s)}(V_0)\ge V_0(s).
\]
有限拓扑归纳结束。结论不要求线性期望，也不需要对网络进行反向传播。

条件必须覆盖候选新到达的后继。对具有相同实际表示和动作 mask 的别名状态，参数编译取安全动作集合的交集。基线动作总在交集中；没有其他安全动作与交集为空是不同情况。

严格局部优势未必带来严格根部改善：节点可能不可达；算子可能仅弱单调；投影和有限精度也可能压平差值。实际采用前仍须计算根部值，不能只统计局部正优势数量。

## 3. 当前 Q32 路径为何保持序

正折扣乘法、最近且 ties-to-even 舍入、加固定即时值及区间投影都保持顺序。因此，输入通过现有边界检查后，当前路径递推保持终端和续行值的顺序。折扣1在有限期限中不妨碍此结论；它没有建立无限期限收缩。

舍入影响严格性和误差。以 raw word 为单位，取折扣 \(1/2\)，输入1和3分别舍入为0和2，输出差2超过实数折扣预测的1。因此不能将 Q32 算子不加余项地当作实数 \(\gamma\)-Lipschitz 映射。有效界为
\[
 |\operatorname{RTE}(\gamma u)-\operatorname{RTE}(\gamma v)|
 \le\gamma|u-v|+q,\qquad q=2^{-32}. \tag{2}
\]
若直接对保存词进行精确比较，就不必用这个近似界代替。

在当前 Q32 格点上还可使用更强的非扩张界：对整数 raw 词，\(0\le\gamma<1\) 时，相邻输入乘以折扣后的间距小于一格，不能跨越两个最近舍入阈值，故相邻输出相差至多一格；\(\gamma=1\) 时整数词保持原值。对任意整数词沿相邻格点累加，得到 \(|\operatorname{RTE}(\gamma u)-\operatorname{RTE}(\gamma v)|\le |u-v|\)。加固定值与投影仍非扩张。这个格点上的1-Lipschitz结论并不提供 \(\gamma\)-Lipschitz 界或严格收缩。

本轮独立整数参考得到文档黄金值
\[
 [5755256177,\;4509715661,\;4294967296],
\]
并核验有符号半格舍入与保持序。这是参考算术验证，本轮没有运行 Rust crate，不能替代完整 Rust 测试。

## 4. 含 \(Z\) 的有限 Euler 步骤

固定某状态和动作的正概率后继 \(j\)，概率 \(p_j\)，中心化增量 \(\widetilde m_j=m_j-\mu\)，以及正定协方差
\[
 \Sigma=\sum_jp_j\widetilde m_j\widetilde m_j^\top.
\]
采用标量效用和列向量 \(z\) 约定，
\[
 r_j=\Sigma^{-1}\widetilde m_j,\qquad
 z(v)=\sum_jp_jv_jr_j. \tag{3}
\]
这与 \(\Sigma z=B^\top\) 一致。实现应解线性方程；逆矩阵只是推导写法。必须正确中心化，不能将一般 \(\Sigma\) 替换为 \(hI\)。

考虑与当前规格对应的一类显式后向候选：
\[
 \Gamma(v)=\sum_jp_j\{v_j+h f_j(v_j,z(v))\},\qquad
 T(v)=\operatorname{clip}(\Gamma(v)). \tag{4}
\]
比较两组续行值时，概率、增量、外部状态和 generator 固定；若它们也改变，必须另计相关变化。

在凸值域内可微时，
\[
 \frac{\partial\Gamma}{\partial v_i}
 =p_i\left[
 1+h\,\partial_y f_i(v_i,z)
 +h\,r_i^\top\sum_jp_j\nabla_z f_j(v_j,z)
 \right]. \tag{5}
\]
括号在整个相关值域均非负，是保持序的充分条件。若
\[
 \partial_y f_j\ge-L_y,\qquad \|\nabla_z f_j\|_2\le L_z,
\]
可使用更保守、便于检查的条件
\[
 1-hL_y-hL_z\max_i\|\Sigma^{-1}\widetilde m_i\|_2\ge0. \tag{6}
\]
投影保持已有顺序，但不能保证修复原本不保持序的 \(\Gamma\)；例如把全部变化压成常数可以恢复单调，通常的有限界裁剪则未必如此。

因此，generator 对 \(y\) 单调或 Lipschitz，与整个离散 NDU 步骤具有比较性质是不同要求。一般有限状态 BSDE 比较理论参见 Cohen 与 Elliott 的 [Stochastic Processes and their Applications 120 (2010), 442–466](https://doi.org/10.1016/j.spa.2010.01.004)。本稿为(4)给出具体有限步骤条件，不替代其一般比较定理。

## 5. 局部安全推理失效的精确反例

取两后继概率各 \(1/2\)，增量 \(1,-1\)，\(h=1,\Sigma=1\)，并令
\[
 f(y,z)=-2z.
\]
它对 \(y\) 为常数。基线后继值 \((0,0)\)，候选提高到 \((1,0)\)，但
\[
 \Gamma(v)=-\tfrac12v_+ +\tfrac32v_-.
\]
根部由0降为 \(-1/2\)。若根部动作不变、正分支子节点由终端0改成1，三个局部基线优势是 \(0,1,0\)，全非负，根部仍恶化。缺少的前提准确体现为一个有效权重为负。

裁剪到 \([-1/10,1/10]\) 仍使根部0降为 \(-1/10\)；有界性不能代替保持序。另取 \(h=1/16\)、增量 \(\pm1/4\)，保持 \(\Sigma=h\)，相同 generator 的有效权重变成 \((1/4,3/4)\)，比较性质恢复。后一个独立有限步骤示例不构成同一总时域下网格细化的收敛证明。

## 6. 近似值与数值误差留量

若 \(|\widehat V(s)-V_0(s)|\le e_s\)，动作算子具有已证明的 sup 范数 Lipschitz 界 \(L_s\)，计算的 \(\widehat Q(s,a)\) 相对 \(T_{s,a}(\widehat V)\) 误差至多 \(\kappa_s\)，则
\[
 \widehat Q(s,a)-\widehat V(s)
 \ge \kappa_s+e_s+
 L_s\max_{j\in\operatorname{succ}(s,a)}e_j \tag{7}
\]
足以保证(1)。量化余项须并入 \(\kappa_s\) 或另列，不能省略。

若允许每个状态违反(1)至多 \(\epsilon_s\)，则保持序和 Lipschitz 性给出保守损失递推
\[
 d_s=\epsilon_s+
 L_s\max_{j\in\operatorname{succ}(s,\pi(s))}d_j,\qquad
 V_\pi(s)\ge V_0(s)-d_s. \tag{8}
\]
终端误差作为初始 \(d\)。若算子有已知正线性权重，可将最大值替换为加权和。估计器输出一个小误差数值，不能代替误差界本身的独立验证。

## 7. 编译到 WSP 与六个组件

规划器依次冻结外部目标及递归数值规则，核验保持序和合法支持，逆序计算基线值与动作优势，在别名交集上规划动作，求解真实参数变化。保存后用原 Actor 复核动作，并用冻结聚合器复核全局值；失败保留结果并恢复参数。

状态表示负责充分状态及别名边界。First-Passage/Reset 负责正确的生存、首达、重置后后继与耗时；传感器 REPAIR 或 GRU reset gate 不自动代表物理重置。Call/Put 的终端共同风险项按原目标计入。Belief 与条件 law 的来源固定。Continuation Q 用于规划动作。NDU 聚合器决定哪些局部变化可以传到根部。

带 reset 的过程可以经有限时间扩充成为本稿的有限图，但必须先验证此对应关系。含循环、无限期限或非充分状态的系统不能直接套用有限图归纳。

编辑器修改候选控制策略，或具有独立校准目标的估计器。它不能通过改写成功标准、效用系数、终端观察或测试 law 提高分数。静态 CVaR 实验、确定性 Q32 路径和随机 FBSDE 候选分别绑定自己的合同。

## 8. 本轮人工资格

[qualify_recursive_ndu_safe.py](qualify_recursive_ndu_safe.py) 在 [RECURSIVE_NDU_PROTOCOL.json](RECURSIVE_NDU_PROTOCOL.json) 冻结后一次运行，完整结果见 [RECURSIVE_NDU_QUALIFICATION.json](RECURSIVE_NDU_QUALIFICATION.json)。

- 三种保持序有限图共192对策略；81对满足全状态非负基线优势，全部逐状态不恶化，其中42对根部严格提高。
- Q32乘法2,268对，加值与投影6,804对保持序检查通过；另有8个有符号半格例及严格性、误差反例。
- 九组双驱动非标准尺度协方差的仿射 Euler 算子，各81对有序二元值向量，共729对比较通过；使用 \(\Sigma=\operatorname{diag}(1/2,2)\)，没有省略协方差。
- 非单调 Euler 反例与保留协方差尺度的短步例均以精确有理数验证。

实际 CPU 0.077941053秒、wall 0.079938386秒、峰值 RSS 11,264 KiB。没有模型前向、新世界、优化器、Rust/native 执行或生产写入。有限检查验证算术实现与明确反例，一般命题由上述条件证明支撑。

