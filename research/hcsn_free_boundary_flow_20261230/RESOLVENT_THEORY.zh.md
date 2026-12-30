# He–Xiong 股权的 semigroup–resolvent 等价表达式

日期：2026-12-30。代码基线：`8de88fd39f823b7707b6906dbe7892b8855b20dd`。本稿的增量是**较短的非局部股权求值表达式及独立交叉核查**。它使用同一个金融模型和同一个自由边界，不重新命名已有成果。

原模型来源：[He and Xiong (2012), Rollover Risk and Credit Risk, Journal of Finance 67(2), 391–430](https://doi.org/10.1111/j.1540-6261.2012.01721.x)；[作者正式版](https://zhiguohe.net/wp-content/uploads/2023/12/The-Journal-of-Finance-2012-HE-Rollover-Risk-and-Credit-Risk.pdf)。下面的 semigroup 证明独立给出，不复制原文附录 A7 的展开式。

## 1. 与现有实现的关系

以下内容已经存在，不计为本轮新增：killed Green 核和边界 `b=N/D`、零流动性可去极限、股权的二次贴合、风险通道边界的一阶不光滑，以及独立的神经 renewal 模型。参见：

- [2026-12-28 数学稿](../hcsn_rollover_review_20261228/MATHEMATICS_ZH.md)。
- [2026-12-29 全局停止充分域与 renewal 增益证明](../hcsn_rollover_theta_20261229/MATHEMATICS_ZH.md)。
- [固定的 R11 完整金融核](../../tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py)，Git blob `509a4811d9f6ac9b96ef8933e82bd8ad6045f040`。
- [独立边界求积参考](../../tools/hcsn/rollover_oracle_20261228/oracle.py)。

[本轮实现](../../tools/hcsn/resolvent_flow_20261230/resolvent.py)复用固定 R11 的 Dual 算术、边界与局部 ODE Taylor 展开。它替换的是 `raw_equity` 的非局部表达式。因而不能把整个实现宣称为与 R11 完全独立；独立性仅指非局部股权表示。验证另用现金流 Green 积分及 80 位数计算，避免只比较两段共享代码。Green 参考在有限截断点以后只精确积分指数与常数现金流；遗漏的首次到达项另记解析余项上界的对数估计，不宣称整个尾部已精确积分。

## 2. 固定边界的 killed semigroup

取正参数 \(r,\delta,\sigma,m,C,P\)，流动性成本 \(\ell\ge0\)，\(q=r+\ell\)，\(c=C/m\)，\(p=P/m\)。固定正边界 \(b\)，令

\[
X_t=x+\nu t+\sigma W_t,\qquad
x=\log(V/b),\quad \nu=r-\delta-\sigma^2/2,\quad
\tau_0=\inf\{t:X_t\le0\}.
\]

记 \(P_t f(x)=\mathbb E_x[f(X_t);t<\tau_0]\)，以及

\[
R_r f=\int_0^\infty e^{-rt}P_t f\,dt,\qquad
S_m=P_m1,\qquad
G_s=\mathbb E_x[e^{-s\tau_0};\tau_0\le m],\qquad
H_s=\mathbb E_x[e^{-s\tau_0};\tau_0<\infty].
\]

这里 \(G_s\) 是贴现首次到达量；它并不是 vanilla put。设

\[
a=\nu/\sigma^2,\quad z_s=\sqrt{a^2+2s/\sigma^2},
\quad H_s(x)=e^{-(a+z_s)x}.
\]

由强 Markov 性：

\[
H_s=G_s+e^{-sm}P_mH_s. \tag{1}
\]

\(R_r\) 与 \(P_m\) 交换，因为它们来自同一 killed semigroup。对有界输入可由 Fubini 得到；本稿的 \(e^x\) 项由 \(\delta>0\) 保证贴现可积。

## 3. 四个基本 resolvent 恒等式

**命题 1。** 对 \(x\ge0\)，有

\[
R_r1=\frac{1-H_r}{r},\qquad
R_r e^x=\frac{e^x-H_r}{\delta}, \tag{2}
\]

\[
R_r S_m=\frac{S_m-e^{rm}(H_r-G_r)}r, \tag{3}
\]

以及当 \(q\ne r\) 时

\[
R_rG_q=
\frac{G_q-e^{(r-q)m}G_r+(e^{(r-q)m}-1)H_r}{r-q}. \tag{4}
\]

**证明。** 恒等式 (2) 分别来自带零 Dirichlet 边界的方程
\((r-\mathcal L)u=1\)、\((r-\mathcal L)u=e^x\)，其中
\(\mathcal L=\frac12\sigma^2\partial_{xx}+\nu\partial_x\)。
第二个方程使用 \(\mathcal L e^x=(r-\delta)e^x\)。同时
\(R_rH_q=(H_q-H_r)/(r-q)\)。
用交换性和 (1)：

\[
R_rS_m=P_mR_r1=(S_m-P_mH_r)/r,
\]

即 (3)；再对 (1) 施加 \(R_r\) 并代入 \(R_rH_q\)，得到 (4)。∎

定义常数

\[
A=c/q-(1-\pi)C-p,\quad K=p-c/q,\quad L=\alpha b/m-c/q.
\]

原运行现金流可写成

\[
f_b(x)=\delta b e^x+A+K e^{-qm}S_m(x)+L G_q(x).
\]

因此原股权的另一等价式是

\[
\boxed{E(x)=b(e^x-H_r)+A\,R_r1
+K e^{-qm}R_rS_m+L\,R_rG_q.} \tag{5}
\]

式 (5) 只依赖首次到达量、永久到达变换和指数函数，不需要附录 A7 的辅助 \(A(\cdot)\)、\(K(\cdot)\) 展开。它和 A7 解的是同一线性边值问题；简洁表达式本身不意味着训练速度或统计能力更强。

## 4. 零流动性的连续极限与梯度

令 \(h=q-r=\ell\)。式 (4) 等价于

\[
R_rG_{r+h}=
m\left[\int_0^1e^{-hmu}\,du\right](H_r-G_r)
-\int_0^1\partial_sG_s\big|_{s=r+uh}\,du. \tag{6}
\]

这一形式在 \(h=0\) 仍有定义，而且保留对 \(h\) 的导数；直接在零点返回一个不依赖 \(h\) 的常量极限会漏掉梯度。

为计算 \(\partial_sG_s\)，令 \(d_s=\sigma^2z_s\)，
\(w=\sigma\sqrt m\)，并写

\[
g_1=e^{(-a+z_s)x}\Phi(-x/w-z_sw),\qquad
g_2=e^{(-a-z_s)x}\Phi(-x/w+z_sw),\qquad G_s=g_1+g_2.
\]

由于

\[
e^{(-a+z_s)x}\phi(-x/w-z_sw)
=e^{(-a-z_s)x}\phi(-x/w+z_sw),
\]

正态密度导数项恰好抵消，所以

\[
\partial_sG_s=\frac{x}{d_s}(g_1-g_2). \tag{7}
\]

特别地，

\[
\boxed{R_rG_r=m(H_r-G_r)+\frac{x}{d_r}(g_2-g_1).} \tag{8}
\]

本轮 F64 实现在 \(hm\) 小时以 12 点 Gauss–Legendre 计算 (6)，较大时计算 (4)。在 \(hm\in[0.025,0.05]\) 使用 quintic 权重拼接，避免数值分支产生显式的一、二阶导数接缝。这里的 12 点求积是数值逼近。在理想实数算术下，式 (6) 的积分核是正指数的混合，其关于积分坐标的 24 阶导数至多为 \(2m(hm)^{24}\)。标准 Gauss 余项因而不超过

\[
\frac{(12!)^4}{25(24!)^3}\,2m(hm)^{24}.
\]

这解释了近零分支的截断精度，但不覆盖浮点节点、权重和 Dual 运算误差，不能当作实现级严格区间包围。

## 5. 极小安全距离的处理

(5) 在 \(x\to0\) 时仍有多项消减；改写公式没有消除这一事实。沿用已有完整 ODE 展开。令 \(D=\sigma^2/2\)，\(e_n=E^{(n)}(0)\)，则

\[
e_0=e_1=0,\qquad
e_{n+2}=\frac{r e_n-\nu e_{n+1}-f_b^{(n)}(0)}D. \tag{9}
\]

因此

\[
E(x)=-\frac{f_b(0)}{\sigma^2}x^2+O(x^3).
\]

完整十分阶展开保留参数导数，并沿用 R11 的 quintic 空间拼接。验证对 \(x=10^{-12},10^{-8},10^{-5}\) 检查股权相对误差；仅报告 \(|E-\widehat E|/(1+|E|)\) 会掩盖极小股权的相对失真。

这也是旧实现已有的策略，本轮的价值在于让非局部式 (5) 接入同一个稳定局部求值接口并交叉核对。

## 6. 直接对应神经元时必须固定的语义

原金融算子提供股权、债权和首次到达的解析特征。把它们命名为神经“力”，还必须给出状态方程与极性：正的股权数值不会自动成为恢复力，风险读出也不会自动产生恐慌相变。原 JF 模型的流动性成本是外生参数；债权人协调挤兑属于另一类建模机制。

原 default 是吸收终止。反复发放需要单独给出 reset、恢复时间或 renewal 过程。若 reset 到 \(x_r>0\)，周期独立且无额外恢复时长，首到密度 \(f_x(t)\) 的 renewal 事件密度满足

\[
j_x=f_x+f_{x_r}*j_x,\qquad
\widehat j_x(s)=\frac{H_s(x)}{1-H_s(x_r)}.
\]

确定恢复时长 \(\Delta\) 会把分母中的 \(H_s(x_r)\) 改成
\(e^{-s\Delta}H_s(x_r)\)。这与当前仓库把有限期限 \(F\) 用作独立神经时间率的两状态模型不同，不能互换事件语义。上述关系只是数学接口说明，本轮没有实现新的 reset 网络。

在固定参数下 \(b\) 为常数，仅传 \(b\) 不携带样本信息；可传
\(x=\log(V/b)\)、\(E/(E+b)\)、\(F\)、\(G\) 等状态相关量。若边界随时间改变，原固定边界首次到达公式需要重新推导。确定可微 \(b(t)\) 已使 log-distance 漂移增加 \(-\dot b/b\)；随机边界还引入额外二次变差和协变差。

在继续区 \(x>0\)，本稿公式具有通常的参数导数。将 \(E\) 在违约区延拓为零，由 smooth-pasting 可得 \(C^1\)；将 \(F,G\) 延拓为一，一般仅连续，其右边界导数不为零。故连续双通道训练仍须明确状态域、事件导数或期望流的选择，不能仅凭去掉 0/1 输出就声称全域可微。

## 7. 复现与证据口径

从仓库根目录运行：

~~~sh
OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
python tools/hcsn/resolvent_flow_20261230/verify.py \
  --output research/hcsn_free_boundary_flow_20261230/RESOLVENT_RESULTS.json
~~~

验证覆盖：原 A7 输出及 Jacobian、独立现金流 Green 积分、80 位数参考、零及极小流动性、小 \(x\) 相对误差、求值耗时。结果见 [RESOLVENT_RESULTS.json](RESOLVENT_RESULTS.json)。源码哈希写入结果文件；耗时只比较同一机器上的标量 value+Jacobian，不外推为网络训练速度。

本实现与既有方案的功能重叠是有意的：它是用于交叉验证和理解的另一表达式。是否替换生产核应依据实测误差、成本和后端实现难度；本轮不自动替换已冻结的训练核。

## 8. 本次实际核查结果

计算在 HeptaRuntime 的 rog 主机执行；运行环境为 Python 3.14.4、NumPy 2.3.5、SciPy 1.16.3、mpmath 1.3.0。完整验证耗时 27.762 秒，不含检索、推导和审查。

以下 scaled error 定义为 `abs(actual-reference)/(1+abs(reference))`。

| 对照 | 数量 | 最大误差 |
|---|---:|---:|
| 原 A7 value | 1,309 | 7.03e-13 |
| 原 A7 Jacobian | 1,309 | 1.09e-10 |
| 独立现金流 Green 积分 | 20 | 7.35e-14 |
| 流动性拼接点及其两侧 | 36 | 1.78e-11 |
| 80 位参考 value | 32 | 1.01e-14 |
| 80 位参考 Jacobian 方向 | 60 | 3.19e-13 |
| 极小 x 股权相对误差 | 12 | 1.67e-15 |

Green 参考遗漏的首次到达尾项，上界估计的最大自然对数为 −15192.48。它远低于这里的 F64 比较尺度；该值来自对解析上界的浮点计算，不是有向舍入的机器证明。

同一机器每次标量 value+Jacobian 的耗时中位数如下。每个中位数由五组计时取得，每组包含 18 次求值；计时不是大网络训练实验。

| 流动性 ell | 原 A7（毫秒） | 新表达式（毫秒） | 新 / 旧 |
|---|---:|---:|---:|
| 0.0 | 1.573 | 1.128 | 0.717 |
| 0.01 | 0.513 | 0.863 | 1.682 |
| 0.1 | 0.512 | 0.362 | 0.707 |

新表达式在本次 ell=0 和 0.1 的局部标量测试更快，在 ell=0.01 更慢。因此它目前适合作为较短的解析表达式和交叉核查路径，不能据此宣称普遍加速或替代 BP。继续保留已冻结的生产金融核。
