# 混合凸权重规划的一般 dual-gap 证书

本稿只作数学推导，0 solver、Actor、训练、候选编辑。原 QCQP 的 Hessian/dual-gap 文件不能原样用于新的非二次凸约束。

## 问题、域和一般下界

目标为 \(J(\theta)=\|\theta-R\|^2/2\)。保留明确闭凸符号域 \(D\)，所有 \(g_i(\theta)\ge0\) 在 D 内凹，\(K=\{\theta\in D:g_i(\theta)\ge0\}\)。不能在 D 内证明 tanh 凹性后把 D 从 Lagrangian 下确界中删除。

任选非负乘子 \(\lambda_i\)，定义
\[
L(\theta,\lambda)=J(\theta)-\sum_i\lambda_i g_i(\theta).
\]
它在 D 上至少1-强凸。对 \(x,y\in D\)，
\[
L(y)\ge L(x)+\nabla L(x)^T(y-x)+\|y-x\|^2/2
\ge L(x)-\|\nabla L(x)\|^2/2.
\]
结合弱对偶，
\[
J^*\ge L(x)-\|\nabla L(x)\|^2/2.
\]
若 x 也 primal 可行，则
\[
0\le J(x)-J^*
\le\sum_i\lambda_i g_i(x)+
\|\nabla J(x)-\sum_i\lambda_i\nabla g_i(x)\|^2/2.
\]
不需要逆 Hessian，也不要求 solver 的乘子满足精确 KKT。域边界的法向残差可能使界偏松；可给相同符号半空间增加乘子，但下确界仍保留 D。

## 有理区间验证算法

将冻结的有限精度 x、R、lambda 按原字解释为二进有理数，先验证 finite 和 lambda>=0。负乘子不能静默取绝对值。

对每行给出可靠区间
\[
g_i(x)\in[\underline g_i,\overline g_i],\quad
\partial_jg_i(x)\in[\underline a_{ij},\overline a_{ij}].
\]
用
\[
\underline L=J(x)-\sum_i\lambda_i\overline g_i,
\quad
\underline r_j=(x-R)_j-\sum_i\lambda_i\overline a_{ij},
\quad
\overline r_j=(x-R)_j-\sum_i\lambda_i\underline a_{ij},
\]
\[
U_r=\sum_j\max(\underline r_j^2,\overline r_j^2),\quad
\underline d=\underline L-U_r/2,
\quad
\mathrm{GapUpper}=J(x)-\underline d.
\]
只有 x 属于 D、且全部 lower_g>=0 得到独立验证时，才能授予 primal 上界。区间跨零、函数超域、非法乘子或无法包络均须报告证书未通过，不以 gap 小或 solver success 代替。

忽略坐标间相关性会加大残差界，但保留可靠性。

## Hepta 所需 oracle

仿射行、原二次行、半径和 trust 的值/梯度均可从固定有理 H、中心和系数精确求值。解析 logit 阈值用 atanh 正级数加几何余项包络；梯度仍为 ±h。

真实混合行是 \(g=L_Q+\beta t(B)-m\)、\(B=h^T\theta_B\)。先精确计算 B，再包络 t(B)，利用 \(t'=(1-t^2)/2\) 包络梯度。若 t 区间跨零，平方下界必须取0；乘正/负 h 时正确排列端点。

已有 rigorous_tanh.py 的指数 oracle 只接受 |B|<=64；中心<=64 加 trust1 不自动证明实际端点<=64。新 certifier 必须验证每次查询范围，或单独证明更宽 oracle。不能静默绕过范围检查。新切线行使用旧 t_mid/g_mid/eps 的有理仿射表达式，同时另证正确曲率符号和域内锚点。

## 严格含义

认证的是固定数学问题的最小 head 修改目标，不是未知环境质量或根 NDU 的全局最优。仍须独立执行既定 F32 存储冻结、原 FP64 Actor 比较及完整已知 law 价值门。

旧乘子可以在索引明确时作为“任意非负候选乘子”，但必须重新绑定新行语义并重算完整区间与下界；旧证书本身不能复用。此方法尚未执行，没有新的范数、质量或耗时结果。
