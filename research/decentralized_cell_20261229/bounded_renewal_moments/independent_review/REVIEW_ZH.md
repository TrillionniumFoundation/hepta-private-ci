# Renewal moment lift：独立审阅

本次审阅只读取原始实现和结果，不修改 root 的数学或实现文件。保留的原命令与输出来自执行器 tool receipt `ab2dfa`，exit code 0，wall time 3.350261718 秒；这里的 exit 0 表示独立核验脚本成功观察到了预期缺口，不表示数值接口通过了该边界案例。

## 1. 生成元与来源

对 ready 和 inactive 两种状态，令 z=q^N，把六个观测函数直接代入一步发放/恢复的生成元。独立 SymPy 多项式计算得到 12 个恒等式均为零。矩阵、非负非对角元、两个 PGF 恒等式、Erlang 等待时间参考和 uniformization 递推没有发现代数错误。

原始 source pins：

- lift.py：98530466e32a4eedc6761024e71c935c4d3a1febeb0b9cf362e5eb81c987f73b
- check_lift.py：edece7f6fe8709100ede9af26bc07d4ffdf5129a9e23915a3095ede97643ab4a
- upstream_moment_risk.py：a03626e97176fd46bdc49c9015b261cbb04daf948514992f5e7b7fac9b74dbec

它们与原始 RESULTS.json 的记录一致。本次没有重新运行 253 项全表，只作符号恒等式、一个新边界构造和两个已保存案例的只读交叉计算。

## 2. 实际数值缺口

正常的 moment_lift([Segment(1,.5)], eta=.2, ready_probability=.4) 结果，配合上游合法的 Driver(dt=1e308, rho=1e308, curvature=0, beta=.3)，会被旧 bounded_utility 接受并返回：

- value = 0
- implicit_residual = NaN
- inverse_lipschitz = 0

所有输入系数本身有限，且 beta 在允许范围内；但 dt*rho 溢出，之后隐式方程残差成为 NaN。一般实数定理没有错误，现有有限输入检查不足以界定这个浮点适配器的有效域。

建议在适配器中检查实际求解系数/括号的有限性与合法性，并检查返回的 value、residual、risk scale、penalty 等均有限；不把一个下溢成 0 的数当作严格实数 Lipschitz 证明。应给出明确研究数值范围，并增加原失败案例的拒绝回归。修订由 root 负责，本目录保留旧失败。

## 3. 特定 cap 的更紧误差界

原来的通用双矩界 C(1+2 beta) epsilon 是正确的。这里可利用更强的特定耦合：

令 c=1-q^K，则 Y_K=min(Y,c)。取独立同分布副本 Y'，由

    Var(X) = (1/2) E[(X-X')^2]

和 clip 函数的 1-Lipschitz 性，得 Var(Y_K)<=Var(Y)。风险惩罚对方差非减，所以

    F(Y)-F(Y_K) <= E[Y-Y_K] <= epsilon.

在固定 law、固定 reward、0<=beta<=1、Y,Y_K∈[0,1] 下，已有逐路径单调性还给出该差非负。因此

    0 <= U(Y)-U(Y_K) <= C epsilon.

两次数值求根的残差仍需另加 C 倍；浮点比较容差仍单独列出。这个更紧界依赖 Y_K 是同一路径上的上侧截断，不能直接推广到任意有误差的矩估计或改变 law 的两个模型。

## 4. 固定 reward 下的范围收缩

固定 law、reward r 和 beta<=1 时，单调性及常数 payoff 的零方差给出

    Delta*r <= F(Y) <= 1+Delta*r.

令 u_-=H^{-1}(Delta*r)、u_+=H^{-1}(1+Delta*r)。由于 H''>=0，其导数在此区间的最小值位于 u_-。于是可用更紧的

    C_box = 1 / [1+Delta*rho+Delta*kappa*tanh(u_-)].

当 rho=kappa>0 且 r 有限时，实数 tanh(u_-)>-1，所以 C_box<1。粗略的全实域 C=1 本身不能推出严格收缩，但不能由此宣称这个有界范围中严格收缩不可能。例：Delta=.5、rho=kappa=.4、r=0，u_-=0，C_box=5/6；上游数值函数的小构造也给出 0.8333333333333334。

上述是固定 law 与固定 reward 的读出性质；没有证明自适应 hazard、随机互联、联合 Cell 或任意 foundation model 的收缩。浮点下接近边界的严格性也不能仅靠四舍五入后的常数宣称。
