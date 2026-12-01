# 隐态观测 Hessian：解析删失矩与阻尼 Newton

本文件在原 `study.py`、三种子 EM 结果及其协议冻结之后新增。它延续 `DERIVATION.zh.md` 的同一个六参数模型与观测似然，补充解析观测曲率。生产 Hessian 由一维后验积分计算；有限差分仅用于独立审计。

## 1. 删失终态的二阶矩

第二段长度 h、噪声 σ 已知，从 y>0 出发，Δ=V-y。令 K 为连续吸收核、S=∫Kdv。先后两次对漂移求导：

\[
\partial_\mu K=\frac{\Delta-\mu h}{\sigma^2}K,
\qquad
\partial_{\mu\mu}K=
\left[\frac{(\Delta-\mu h)^2}{\sigma^4}-\frac h{\sigma^2}\right]K.
\]

因此，给定 y 和右删失事件，

\[
E\left[\frac{\Delta-\mu h}{\sigma^2}\mid y,C\right]=\frac{S_\mu}{S},
\quad
E\left[\frac{(\Delta-\mu h)^2}{\sigma^4}\mid y,C\right]
=\frac h{\sigma^2}+\frac{S_{\mu\mu}}S.
\]

这正是完整数据 score 的前两阶条件矩。V 仍未提供给训练，不需要新增终态观测。

记 a=(y+μh)/(σ√h)、b=(-y+μh)/(σ√h)、R=exp(-2yμ/σ²)Φ(b)，则

\[
S_\mu=\frac{2y}{\sigma^2}R,
\qquad
S_{\mu\mu}=-\frac{4y^2}{\sigma^4}R+
\frac{2y\sqrt h}{\sigma^3}\phi(a).
\]

后式使用 exp(-2yμ/σ²)φ(b)=φ(a)。实现保留两个正项的对数，以带符号的 `expm1` 差计算 Sμμ。对于严重相消的 S，新的几何求值器调用已审计的高精度 fallback；原冻结 `study.py` 不做修改。

## 2. 将二维隐态矩化为一次一维积分

以下量均在当前参数处计算。令

\[
z=z_1(s),\quad g=g_s(y),\quad
a_1(y)=\frac{y-u-\mu_1h_1}{\sigma_1^2},\quad
c_1=\frac{h_1}{\sigma_1^2}.
\]

对第二段事件，令 w(y)=K1(y)f2(y)、a2(y)=(-y-μ2(y)t2)/σ2²、c2=t2/σ2²。完整 score 为 sc=(a1z,a2g)，完整负 Hessian 为 diag(c1zzᵀ,c2ggᵀ)。对 w 加权的 sc 与 Hc-scscᵀ 积分即可。

对右删失，令

\[
w=K_1S_2,\qquad D_1=K_1S_{2,\mu},\qquad D_2=K_1S_{2,\mu\mu}.
\]

完整 score 的未归一化条件均值，以及 Hc-scscᵀ 的未归一化条件矩分别为

\[
r(y)=\begin{pmatrix}wa_1z\\D_1g\end{pmatrix},
\]

\[
M(y)=
\begin{pmatrix}
w(c_1-a_1^2)zz^T&-a_1D_1zg^T\\
-a_1D_1gz^T&-D_2gg^T
\end{pmatrix}.
\]

右下块先在代数上消去了完整 Hessian 的 h2/σ2² 与条件 score 二阶矩里的同一项，避免数值上先形成两项再相减。这也说明无需对终态 V 做嵌套积分。

令观测概率或密度 p=∫wdy，m=∫rdy/p，则该记录的观测 NLL 梯度和 Hessian 为

\[
\nabla[-\log p]=-m,\qquad
\nabla^2[-\log p]=\frac{\int M(y)dy}{p}+mm^T.
\]

第一段事件直接使用单段解析梯度及 Hessian。对全部记录平均并加 λθ、λI，就得到同一带惩罚观测目标的解析梯度和 Hessian。

`louis_geometry.LouisEvaluator` 继承原 Evaluator，共享固定价格缓存和计数：

- `evaluate(theta)` 保持原一阶 E 步求值，可用于线搜索；
- `louis(theta)` 返回 `nll`、`objective`、`gradient`、`hessian`；
- 一次几何积分包含 1 个质量、6 个 score 分子与 21 个对称矩上三角元素，共 28 维；
- `diagnostics()` 同时记录总求积/积分函数/价格调用和解析 Hessian 调用数。

没有对 E 步求积网格做数值反向传播，也没有用有限差分构造生产 Hessian。观测曲率本身可以为负，这与原文件中的实际非凸反例一致。

## 3. 阻尼和接受规则的有效范围

若使用 B=H+τI，选择 δ>0、τ=max(δ-λmin(H),0)，则 B≽δI。对非零梯度 g，方向 d=-B⁻¹g 满足

\[
g^Td=-g^TB^{-1}g<0.
\]

将方向乘以正数以限制长度仍保持下降方向。对光滑观测目标，足够小的步长满足 Armijo 条件；实际有限回溯次数、数值求积和时间预算不能自动继承“必然找到步长”的无限精度结论。触及预算或回溯上限必须保留失败状态。

新实验在运行前固定 δ、方向长度、Armijo 常数、回溯次数和种子；这些规则与结果由单独的新协议和运行器保存。原 EM 的未通过质量门、迭代上限和较慢耗时均保持原记录。这个方法仍是迭代优化，解析观测曲率能否抵消额外后验积分成本只能通过同目标、同质量门计时检验。

## 4. 独立数值审计

`louis_geometry_checks.json` 保存五个固定场景：三种单记录观测、零参数的混合记录、原负曲率反例。新 Hessian 与对原 `study.Evaluator` 的解析 score 作中心差分相比，最大逐项差为 **3.17e-11**。两实现的观测目标与一阶 score 也逐项核对。

另外三个删失场景直接对终态 v∈(0,∞) 积分，独立核验上述一阶与二阶完整 score 矩，最大差为 **4.45e-15**。这些仅是审计用的额外积分，不进入训练计算。所有来源文件 SHA-256 保存在审计结果中；误差估计不是外向舍入证书。

```sh
OPENBLAS_NUM_THREADS=1 python louis_geometry.py
```

Louis 观测信息恒等式的原始出处见 `DERIVATION.zh.md`。本文件对当前吸收核和删失观测给出自含推导，并未将该经典恒等式称为新发现。

## 5. 原 EM 较慢的局部结构诊断

这里 G(θ) 表示已经按样本数归一并加入 λI 的完整数据 Gram。由原 EM 的 score 恒等式，EM 映射本身可以精确写成

\[
M(\theta)=\theta-G(\theta)^{-1}\nabla J(\theta).
\]

在驻点 θ* 处对映射求导，梯度为零使 G 的导数项消失：

\[
DM(\theta_*)=I-G^{-1}H
=G^{-1}C_{\mathrm{miss}},\qquad
C_{\mathrm{miss}}=\frac1n\sum_i\operatorname{Cov}(s_{c,i}\mid O_i).
\]

该矩阵相似于对称矩阵 I-G⁻¹ᐟ²HG⁻¹ᐟ²。在严格局部极小点，其特征值属于 [0,1)；接近 1 的方向说明完整数据预条件矩阵较观测曲率偏大，该方向每次 EM 更新进展较小。Newton 用观测 H 代替 G 有明确的结构依据，但需要额外求积与接受检查，仍不保证整体更快。

`local_em_rate.py` 在原三个种子已经归档的 L-BFGS-B 最终参数处计算该谱，不重新拟合、不生成新数据、不改原结果。三点是数值近似驻点，残差分别为 1.86e-7、4.54e-7、8.75e-7；精确非驻点 Jacobian 另有 G 导数乘梯度项，故这里报告的是驻点线性化诊断。

| 种子 | 驻点近似谱半径 | 原 EM 最后十个 G 范数误差比的几何均值 | 原 EM 最终 score |
|---|---:|---:|---:|
| 63001 | 0.90073 | 0.89999 | 2.58e-6 |
| 63017 | 0.88599 | 0.86039 | 9.94e-7 |
| 63029 | 0.92503 | 0.92154 | 1.04e-5 |

误差比相对归档的 L-BFGS-B 参数计算，并非相对未知精确最优点。两个未达到严格停止 score 的种子，末端误差比与局部谱尤其接近；这解释了本次原 EM 的线性尾部收敛，而不是给出从初始化开始的全局迭代次数保证。第三种子的原质量失败保持不变，没有放宽 1e-5 门槛。

完整曲率、缺失信息矩阵最小特征值、后验求积诊断、原记录 SHA 与参考残差保存在 `local_em_rate_results.json`。该独立诊断实测耗时约 2.96 秒，安排在五组新方法计时结束之后。

```sh
OPENBLAS_NUM_THREADS=1 python local_em_rate.py
```

新几何代码已验证的是声明的固定研究模型、审计点和实际训练路径。对任意巨大漂移、任意接近零的噪声或时间，删失导数和矩仍可能出现不同的条件性问题；本文没有证明或宣称整个实参数域的 FP64 鲁棒性。
