# HCSN 的解析控制、信息充分性与有限修复条件

本稿把有界单事件控制的严格推导和本轮实际消费者结果联系起来。它的作用是确定哪些地方应重构模型、哪些地方应改进求解和消费；各结论保持原信息、动作、费用、时间与验收条件。

## 1. 先固定原问题

设计合同至少应给出原始可观察历史、encoder、充分状态、动作时刻、物理作用时钟、幅度约束、reset/确定不应期、截止、实际收费、终值和 owner 接纳。换方程时需要保留这些对象；否则改善可能来自换了目标或获取了额外信息。

显式 CDF/有限矩阵公式、确定性 Riccati/PDE 表示、只有存在性的条件期望表示，是三种不同可计算性。后两种通常仍需求解与误差控制。给定系数的 FBSDE 良定性也不能推出有限输入/输出足以识别参数场。

## 2. 有界控制保留 backward 表示，但破坏一般的解析线性化

在本轮明确的单事件模型中，
\[
dX_t=(u_t-\beta)dt+\sqrt{2D}\,dW_t,\quad |u_t|\le U,\quad
\tau=\inf\{t:X_t\le0\},\quad 0<T\le h.
\]
原目标及预算为
\[
J(u)=c\Pr_u(\tau\le T)+E_u\int_0^{T\wedge\tau}\frac{\lambda u_t^2}{4D}dt,
\qquad q(u)\le\varepsilon.
\]
固定 dual \(\delta\ge0\)，令 \(k=c+\delta\)。剩余时间价值满足
\[
V_s=D V_{xx}-\beta V_x+
\min_{|u|\le U}\left(uV_x+\frac{\lambda u^2}{4D}\right),
\quad V(s,0)=k,\quad V(0,x)=0,
\]
\[
u^*=\Pi_{[-U,U]}(-2DV_x/\lambda).
\]

无幅度约束时，\(\psi=e^{-V/\lambda}\) 线性化为被动首达方程：
\[
V_{\mathrm{free}}(s,x)=-\lambda\log[1-F_\beta(s,x)+e^{-k/\lambda}F_\beta(s,x)].
\]
\(F_\beta\) 是漂移 \(-\beta\)、方差率 \(2D\) 的首达 CDF。

有约束时，令 \(a=-2DV_x/\lambda\)，完成平方给出
\[
\min_{|u|\le U}(uV_x+\lambda u^2/(4D))
=-DV_x^2/\lambda+\lambda|a-\Pi_{[-U,U]}a|^2/(4D).
\]
因而
\[
\psi_s=(D\partial_{xx}-\beta\partial_x)\psi
-\psi|a-\Pi_{[-U,U]}a|^2/(4D).
\]
额外项依赖未知梯度。仅在相关区域约束不激活等特殊情形下，它才消失。直接裁剪自由解析反馈是一个可执行策略，一般不是原受限问题的最优反馈。

本轮更强的严格差距证明表明：在明示正参数单事件域，自由解析反馈经过裁剪，即使惩罚趋于无穷，其可达风险下确界仍严格高于常数 +U 的物理风险下界。完整证明位于 [SINGLE_EVENT_THEORY_ZH.md](../../../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/bounded_actuator_20270101/SINGLE_EVENT_THEORY_ZH.md)。增加原解析族的惩罚不能覆盖所有可行预算。

在被动前向律 \(dX=-\beta dt+\sqrt{2D}\,dW^0\) 下，
\[
H_U(z)=\min_{|u|\le U}\left(\frac{uz}{\sqrt{2D}}+
\frac{\lambda u^2}{4D}\right)
\]
对 z 全局 Lipschitz，常数不超过 \(U/\sqrt{2D}\)。停止 BSDE 为
\[
d\bar Y_t=-H_U(Z_t)dt+Z_t dW^0_t,\qquad
\bar Y_{T\wedge\tau}=k\mathbf1_{\{\tau\le T\}}.
\]
反馈为 \(u^*=\Pi_{[-U,U]}(-\sqrt{2D}Z/\lambda)\)。有界 Girsanov 变换后，实际受控律满足
\[
dX_t=(u_t^*-\beta)dt+\sqrt{2D}dW_t^u,\quad
d\bar Y_t=-\lambda(u_t^*)^2/(4D)dt+Z_t dW_t^u.
\]
这是严格耦合表示，却不是自动获得了廉价显式解。支付首达费用时，还应区分预支付 \(\bar Y\) 与未支付价值 \(Y=\bar Y-cN\)；后者支付时跳变 \(-c\)。

多次 reset、年龄、联合预算和部分观测应进入对应状态与生成元。此停止 BSDE 的论证不替代任意全耦合 FBSDE 的全局强良定性。

## 3. 精确求解不能恢复 encoder 已丢失的信息

令 H 为可用历史，\(\eta(H)=\Pr(Y=+1\mid H)\)，\(S=E(H)\) 为 encoder 输出。任何只读取 S 的解析网络或 FBSDE readout 都是 \(\sigma(S)\) 可测。基于 S 与 H 的最小零一风险分别是
\[
R_S^*=E\min(\eta_S,1-\eta_S),\quad \eta_S=E[\eta(H)\mid S],
\]
\[
R_H^*=E\min(\eta(H),1-\eta(H)).
\]
由于 \(\min(p,1-p)\) 凹，条件 Jensen 给出 \(R_H^*\le R_S^*\)。若同一 S 中存在两种具有非零余量的相反最优判别，差距可严格为正。保持同一 S 的解析重参数化无法突破这个下界。该定理不直接给出当前 HCSN 的具体信息损失；数量仍需从实际消费者和任务律确定。

对 margin m，\(|m'-m|\le R\) 只保证 \(|m|>R\) 的符号保持。缺少 margin 分布或真实条件概率假设时，没有任意新样本零退化结论。本轮 P3 精度通过但全事件扰动失败，以及终端投影扰动通过但新分类失败，是不同缺口的实际证据。

## 4. Bayes 改进、硬例外与整体风险代价

若真实 \(\eta(H)\) 已知，父分类 a 与建议 b 异号时，改成 Bayes 符号逐历史降低条件零一风险。对 \(-1\to+1\)，收益为 \(2\eta-1\)；反向为 \(1-2\eta\)。若仅知严格区间 \([\eta_-,\eta_+]\)，可要求 \(2\eta_->1\) 或 \(2\eta_+<1\)，否则保持父决策。

这不保证有限随机新面板的每条真实标签都不回退。一个已知真实标签也可能与该历史的 Bayes 最优符号相反；若硬约束要求强制修复它，就不能同时声称该历史上的条件风险非增。

若有限语义修复只在历史域 A 内生效，而在 A 外执行相对父策略条件风险非增的规则，则零一风险满足
\[
R_{\mathrm{new}}-R_{\mathrm{parent}}\le\Pr(H\in A).
\]
证明只需把条件风险差按 A 分解：A 外不大于 0，A 内不大于 1。若把 A 限制为基于实际因果观测的有限紧支撑邻域，可以显式核算这个风险预算；不能用样本编号、seed 或哈希代替因果状态。

例如理想实值生成律下，d 维观测的条件发射噪声独立 Gaussian，方差至少 \(\sigma^2>0\)，无论混合潜态数量如何，其联合密度至多 \((2\pi\sigma^2)^{-d/2}\)。M 个半径 \(\rho\) 球的联合概率至多
\[
\min\left(1,\frac{M}{\Gamma(d/2+1)}
\left(\frac{\rho}{\sqrt2\,\sigma}\right)^d\right).
\]
这来自球体积乘密度上界与 union bound；不假定球互斥。它不是有限 PRNG/浮点生成器的精确概率声明，也不省略状态保存、计算、编辑和观察成本。

这种有限局部记忆必须透明列出中心、半径、内存、因果更新与预算；不能被包装为 foundation 的广泛泛化。是否能保持原硬门、实际事件预算并在新输入上获益，仍由预冻结后继实验决定。

若决策同时改变未来状态、信息获取或非线性 NDU，则上述即时零一风险不是完整 continuation law；必须评价原终值与共享费用。新规则的开销也应计入原收益单位。

## 5. 对 HCSN 重构的可执行判断

保留解析首达/reset 基元、真实物理时钟和既有 Cell/owner。由约束、信息状态和费用合同确定控制问题；可解块采用显式公式，其余采用有独立误差控制的求解器。方法选择应由剩余误差和真实消费决定。

本轮中央离散方案降低了常数 +U 参照误差，并把同风险根求解由 21/22 次减至 6 次。固定风险 .35 的离散原费用优势约 .032%；完整连续可行性、求解成本、NDU 接入和未暴露任务表现仍需分别验证。当前证据支持有选择地升级控制与 belief，不能推出“全面改成显式可解耦合 FBSDE即可全方位提升”。
