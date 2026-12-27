# NDU 有限步回归连接推导：独立数学审阅

日期：2026-12-27。审阅对象为 [NDU_FINITE_STEP_REGRESSION_BRIDGE_ZH.md](NDU_FINITE_STEP_REGRESSION_BRIDGE_ZH.md)，原始文件 9,859 字节，SHA-256 为 `825b09b9ff29e096ffb6dc665c5e97037f0ef3ff25b5c8f1a9101842a48b68c8`。同时只读核对 [NDU_NOISE_AND_PARAMETER_CONTROL_ZH.md](NDU_NOISE_AND_PARAMETER_CONTROL_ZH.md) 的 G、D、N 定义，以及 [STOCHASTIC_LQ_BOUNDARY_AND_WEIGHTS_ZH.md](STOCHASTIC_LQ_BOUNDARY_AND_WEIGHTS_ZH.md) 的状态、价值与伴随过程。

**结论：在正文已经声明的滤过、适应性、条件矩与可逆性条件下，未发现需要修正的实质数学错误。** 本记录不修改原稿，不包含模型调用、目标构造、矩阵数值样本、模拟或科学运行。下文是独立纸面推导的复核要点及适用范围，不新增经验结果。

## 1. 有限步恒等式与漂移符号

将 \(dY=-f\,ds+Z\,dW\) 积分后，与 \(\Delta W^\top\) 相乘并取条件期望。条件交叉 Itô 等距给出

\[
E_t\left[\left(\int_t^{t+h}Z_s\,dW_s\right)\Delta W^\top\right]
=\int_t^{t+h}E_t Z_s\,ds.
\]

适应性和 Brownian 增量对当前滤过的独立性给出

\[
E_t[f_s\Delta W^\top]
=E_t[f_s(W_s-W_t)^\top].
\]

\(f_t\) 为 \(\mathcal F_t\) 可测，故其与后续 Brownian 增量的条件交叉矩为零。除以 h 并减去 \(Z_t\)，正好得到原稿式 (3)，其中**漂移项前的负号正确**。这里 W 必须相对于所用滤过是 Brownian motion；若换成另一个实际 driver，不能保留 hI 而省略坐标与条件矩变换。

原稿关于响应校正的区分也正确：加入完整 \(\int f_sds\) 消掉漂移积分；加入 \(hf_t\) 只是加入当前条件下的已知量，不改变总体交叉协方差。后一操作不能普遍修正适应漂移偏差。

## 2. 条件误差界

对于向量 f 和 q 维 Brownian 增量，外积的 Frobenius 范数满足 \(\|fw^\top\|_F=\|f\|_2\|w\|_2\)。因此原稿假设下

\[
\left\|E_t[(f_s-f_t)(W_s-W_t)^\top]\right\|_F
\le\sqrt q\,L_f(s-t)^{\beta+1/2}.
\]

积分后除以 h 得到分母 \(\beta+3/2\) 与幂次 \(h^{\beta+1/2}\)，均与式 (4) 一致。时间平均项经条件 Jensen 后得到 \(L_Zh^\alpha/(\alpha+1)\)。有限且 \(\mathcal F_t\) 可测的上界可在该条件期望下提出。

若 Z 的漂移部分为 \(\int A_rdr\)，另加从 t 起的平方可积鞅增量，则条件鞅均值消失，\(\|E_t(Z_s-Z_t)\|_F\le M_A(s-t)\)。时间平均误差因此至多 \(M_Ah/2\)；取 \(\beta=1/2\) 后的漂移部分至多 \(\sqrt qL_fh/2\)，式 (5) 正确。该改进依赖条件均值的额外结构，不能仅由一般 \(L^2\) Hölder 连续性推得。

多项式例 \(Y=X^3\) 中，\(Z=3X^2\)、\(f=-3X\)。平均 Z 偏差为 \(3h/2\)，漂移偏差也为 \(3h/2\)，合计 \(3h\)，与原稿一致。

## 3. 随机 LQ 中两种 Z 及对数因子

前附录的伴随过程是

\[
dp_s=P_s\sigma\,dW_s.
\]

本附录选择的响应是价值过程 \(Y_s=v(s,a_s)\)。沿最优控制 \(u=-p/\rho\)，HJB 与 Itô 公式给出

\[
dY_s=-\frac{p_s^2}{2\rho}\,ds+p_s\sigma\,dW_s.
\]

所以价值过程的系数是 \(Z_s^{\mathrm{value}}=p_s\sigma\)，伴随过程的系数是 \(Z_s^{\mathrm{adjoint}}=P_s\sigma\)。**原稿在推导中使用了正确对象，没有把两者替换。** 即使某一当前状态满足 \(p_t=0\)，也不能据此认为 \(P_t\sigma=0\)。

条件于 \(\mathcal F_t\)，令 \(M_s=\int_t^sP_r\sigma\,dW_r\)。\(M_s\) 与 \(W_s-W_t\) 是零均值联合 Gaussian，三阶中心矩为零，故

\[
E_t\!\left[\frac{(p_t+M_s)^2}{2\rho}(W_s-W_t)\right]
=\frac{p_t\sigma}{\rho}\int_t^sP_rdr.
\]

\(E_tZ_s^{\mathrm{value}}=Z_t^{\mathrm{value}}\)，所以只有漂移协方差留下有限步偏差。交换两个确定积分后，令 \(v=t+h-r\)、\(B=\rho+\lambda(T-t-h)\)，有

\[
\int_t^{t+h}(t+h-r)P_rdr
=\int_0^h\frac{\rho\lambda v}{B+\lambda v}\,dv
=\rho\left[h-\frac B\lambda\log\left(1+\frac{\lambda h}{B}\right)\right].
\]

因此式 (6) 的 \(\log(1+\xi)/\xi\) 因子、定义 \(\xi=\lambda h/B\)、正区间以及小 ξ 展开均正确。该因子针对价值响应的有限步回归。若改为回归伴随增量 \(\Delta p\)，其总体系数是 \(h^{-1}\int_t^{t+h}P_s\sigma\,ds\)，应重新与瞬时 \(P_t\sigma\) 比较；不能套用价值过程的相对因子。

## 4. ridge、响应误差与随机样本

记 \(A=\Sigma+E_\Sigma+\lambda I\)。精确相减给出

\[
\widehat Z-Z^{(h)}
=(E_B-Z^{(h)}E_\Sigma-\lambda Z^{(h)})A^{-1}.
\]

在 \(s-e_\Sigma+\lambda>0\) 下，\(\|A^{-1}\|_{op}\le(s-e_\Sigma+\lambda)^{-1}\)，式 (7) 正确。若实际线性残差定义为 \(R_{\rm lin}=\widehat B-\widehat ZA\)，对应恒等式的分子另有 **−Rlin**；取范数后加入 \(\|R_{\rm lin}\|_F\) 正确。该结论是给定扰动实现及谱条件下的确定性误差界，并未提供样本矩自身的集中概率。

精确 Brownian 总体矩下的 ridge 缩放确为 \(h/(h+\lambda)\)。欲逼近一般非零瞬时 Z，需要相应的 \(\lambda/h\to0\) 及其余误差控制；若产品目标就是正则有限步回归，则不能把这个不同目标混同为无偏瞬时系数。

响应偏差由条件 Cauchy–Schwarz 得

\[
h^{-1}\|E_t[\varepsilon_h\Delta W^\top]\|_F
\le\sqrt{q/h}\,\|\varepsilon_h\|_{2,t},
\]

式 (8) 正确。条件正交可使总体偏差消失，但不自动去掉样本波动。即便响应误差有非零条件均值，Brownian 增量的零条件均值也使协方差表达仍成立；上述非中心二阶矩界只是可能较保守。

式 (9) 使用的是已知 h 的矩估计。单项 \(z\Delta W^2+\varepsilon\Delta W\) 的方差为 \(2z^2h^2+\sigma_\varepsilon^2h\)，故原稿的 \(n^{-1}(2z^2+\sigma_\varepsilon^2/h)\) 正确。该方差**不能转用于随机样本协方差逆**：例如无响应误差时，前者仍有 \(2z^2/n\) 的波动，而对应非退化样本上的同样本最小二乘比值可恰好等于 z。原稿已经明确区别两种估计器，也未把相关时点当作独立条件样本。

## 5. D=GN 的方向误差与充分统计归并

在同一当前状态、同一 driver 和固定已知 N 下，价值梯度 p 满足 \(Z_t=p^\top G\)、\(g=p^\top D=Z_tN\)。加减 \(Z_t^{(h)}N\) 后取范数即得到式 (10)。G、N 或保护受限方向若也是估计量，其扰动不包含在该式中；正文已明确保留这些缺项。若交叉矩扰动 \(E_B\) 已吸收响应误差，就不能再重复加入式 (8)。控制成本最小化下 \(u=-R_u^{-1}g^\top\) 的负号和对应算子范数放大也正确。

式 (11) 是统一总体样本的一次中心化代数恒等式。节点可汇总原始和与交叉和；只加局部中心化矩阵会漏组间均值项。这里的“准确归并”是同一数据、权重、归一化及坐标下的代数意义，不额外给出浮点不同归约顺序的逐位等价。

若每组 driver 条件均值均为零，总协方差公式给出

\[
\operatorname{Cov}(y,x)=E[B_S],\quad
\operatorname{Cov}(x)=E[\Sigma_S],\quad B_S=Z_S^{(h)}\Sigma_S,
\]

正好得到式 (12)。非零组间 driver 均值会带来额外交叉项；一般 pooled 系数既不是简单平均，也不是当前特定状态的系数。正文没有用统计量可归并来替代条件对象一致性。

## 6. 审阅边界

本文的矩阵扰动、有限步偏差与参数方向转换形成了自洽的条件误差分解。它不由端点文本识别未知过程，也未把既有功能运行当作 NDU 条件过程的实际采集。需要真实实现另行建立的对象仍包括：critic/响应含义、同一滤过的 driver、条件分组、时间正则性、样本依赖、秩与受限保护、任务效益和完整成本。没有发现应因本次审阅而修改自适应资格或扩大任何数值预算的理由。
