# 两个正贴现通道的永久期限参数识别

本模块把已审查的双正贴现理论实现为一个独立 NumPy 构件。设

\[
X_t=x+at+\sigma W_t,\qquad
\tau=\inf\{t\ge0:X_t\le0\},\qquad
G_i=\mathbb E[e^{-q_i\tau};\tau<\infty].
\]

已知 `x>0`、`0<q1<q2`，假设常相对漂移 `a` 为任意有限实数、常扩散
`sigma>0`。两个通道在该模型族内识别 `(a,sigma)`，包括零和负漂移。
此前 F/G 模块在 `a<=0` 时受 `F=1` 饱和限制；这里改变了观测通道，未修改
此前源码、协议或 14 个冻结案例。

这仍是永久期限常系数的局部物理逆问题。两个数值不能识别一般随机动力学、
全部神经权重或隐藏表示；其他首达时间分布也可能产生相同的两个期望。
本实现不是有限期限风险层反演、equity/Put 定价或全网络 BP 替代方案。

## 1. 逆解与精确可行域

令 `s=sigma^2`，`w_i=-log(G_i)/x`。首达 Laplace 变换满足

\[
w_i=\frac{a+\sqrt{a^2+2q_i s}}{s},\qquad
q_i=\frac{s}{2}w_i^2-a w_i.
\]

两个等式除以 w_i 后相减，得到

\[
s=2\frac{q_2/w_2-q_1/w_1}{w_2-w_1},\qquad
a=\frac{s w_1}{2}-\frac{q_1}{w_1}.
\]

严格可行域为

\[
0<G_2<G_1<1,\qquad
1<\frac{w_2}{w_1}<\frac{q_2}{q_1}.
\]

等价地，`G1^(q2/q1) < G2 < G1`。设 `Q=q2/q1`、`r=w2/w1`，则

\[
s=\frac{2q_1(Q-r)}{r(r-1)w_1^2},\qquad
a=\frac{q_1(Q-r^2)}{r(r-1)w_1}.
\]

因此漂移符号为 `sign(Q-r^2)`，`a=0` 对应内部点 `r=sqrt(Q)`。
正根分支由 `s*w_i-a=s*w_i/2+q_i/w_i>0` 保证，没有平方产生的伪解。

可行域还有直接的统计解释：同一路径上 `Z2=Z1^Q`，其中
`Z_i=exp(-q_i*tau)`，未命中时设为 0。严格 Jensen 不等式给总体期望
`G2>G1^Q`。单条已观测轨迹上的两个值恰在零扩散边界上，不能当作总体
期望直接识别两个参数；本模块需要通道期望或跨轨迹估计的期望。

## 2. 稳定计算与明确的数值域

记 `A=-log(G1)`、`B=-log(G2)`、`D=B-A`、`t=D/A`、`c=q1/q2`、
`d=(q2-q1)/q2`，则

\[
u=d-ct>0,\qquad v=d-2ct-ct^2,
\]

\[
s=\frac{2x^2q_2 A u}{ABD},\qquad
a=\frac{xq_2 A^2v}{ABD}.
\]

代码对接近的概率使用 `log1p((G1-G2)/G2)` 计算 D，对远隔概率使用
`B-A`，避免比值溢出。漂移分子用 `math.fsum` 汇总三项，正参数与带符号
漂移的幅值在对数域组合。零漂移可以输出，未通过裁剪把小漂移设为零。

数学可行不等于浮点数足以分辨。本原型明示 `guard=64*eps(binary64)`，拒绝：

- `q1/q2` 下溢为零，或 `(q2-q1)/q2 <= guard`。
- `D/A <= guard`，无法可靠分开两个对数通道。
- `u <= 0`，不满足正扩散域；或 `0<u<=guard*(d+ct)`，接近无法分辨的方差边界。
- 输出参数或所请求的 Jacobian 不可表示为有限 binary64，以及正值下溢为零。

这是声明的数值子域，不是对所有实数输入的完整算法。没有裁剪观测、强行改正
方差或把无穷大/NaN 作为正常结果返回。协方差接口也会拒绝均值舍入为 0/1、
贴现率之和溢出或正协方差无法表示的情况。

```python
parameters = inverse_parameters(
    G1, G2, distance=x, discount1=q1, discount2=q2
)
# parameters[..., 0] is signed drift; parameters[..., 1] is positive sigma.
```

## 3. Jacobian 和零漂移下的敏感性

令 `Delta=w2-w1`、`d_i=s*w_i-a>0`，则

\[
J=\frac{\partial(a,\sigma)}{\partial(G_1,G_2)}=
\begin{pmatrix}
-\dfrac{d_1w_2}{xG_1w_1\Delta}
&\dfrac{d_2w_1}{xG_2w_2\Delta}\\[6pt]
-\dfrac{d_1}{x\sigma G_1w_1\Delta}
&\dfrac{d_2}{x\sigma G_2w_2\Delta}
\end{pmatrix}.
\]

实现用 `d_i=s*w_i/2+q_i/w_i` 的正值和及对数域计算幅值。
`inverse_jacobian` 返回上式；`log_probability_jacobian` 返回
`J*diag(G1,G2)`，其每行绝对值之和给相对概率扰动到对应参数**绝对误差**的
局部敏感尺度。两个输出行有不同物理单位，分别报告，不将它们误称为统一的
相对条件数。尤其零漂移附近不能除以 a；验证对漂移使用绝对误差。

从 `(a,s)` 到 `(w1,w2)` 的 Jacobian 行列式为

\[
-\frac{w_1w_2(w_2-w_1)}{2d_1d_2}\ne0.
\]

这包括 `a=0`。若改为 `(a,s)->(G1,G2)`，还需乘 `x^2*G1*G2`。
贴现率接近使两个通道近乎冗余，真实逆敏感性升高；稳定算术不会消除观测噪声。

## 4. 同路径协方差与稳定式

`observation_moments` 返回单条轨迹两个观测的均值与完整协方差：

\[
\Sigma_{ij}=G(q_i+q_j)-G(q_i)G(q_j).
\]

这是同一个首达时间上的两个函数，不能视作两个独立样本。N 条独立轨迹的
样本均值协方差是 `Sigma/N`；在内部可识别点，逆参数的大样本 delta-method
协方差为 `J*Sigma*J.T/N`。这不是单轨迹逆参数分布的公式，也不证明有限样本
正态近似有效。方差、删失或模型误设的影响不能由该渐近式自动消除。

为避免两个接近 1 的量相减，记

\[
\kappa_i=\frac{a+\sqrt{a^2+2s q_i}}s,\quad
r_i=\sqrt{a^2+2s q_i},\quad
r_{ij}=\sqrt{a^2+2s(q_i+q_j)}.
\]

二次关系 `q=s*kappa^2/2-a*kappa` 给正值恒等式

\[
D_{ij}=\kappa_i+\kappa_j-\kappa_{ij}
=\frac{2s\kappa_i\kappa_j}{a+r_i+r_j+r_{ij}}>0,
\]

\[
\Sigma_{ij}=G(q_i+q_j)\big[-\operatorname{expm1}(-xD_{ij})\big].
\]

分母以 `s*kappa_i+r_j+r_ij` 的正值和计算；负漂移根使用
`kappa=2q/(sqrt(a^2+2sq)-a)`。各部分在对数域组合，矩阵上三角算完后对称
复制，没有将近奇异矩阵裁剪为正定。两个 q 接近时协方差近奇异是真实现象。
冻结协议另外用独立时间密度积分的五个矩核对该协方差，并记录忽略非对角项
会怎样改变渐近协方差系数；未声称完成统计样本复杂度实验。

## 5. 未知量与有限观察

- 若 x 未知，`(x,a,sigma)->(c*x,c*a,c*sigma)` 保留通道不变。
- 若 `a=mu-v`，这里只能识别差值，不能分别识别状态漂移与边界速度。
- 永久期限结果不直接适用于随时间变化的漂移、随机反馈边界或有限期限层。
- 对每个正贴现率，有限观察 T 的截断偏差满足
  `0<=G_infinity(q)-G_T(q)<=exp(-q*T)`。参数误差还受逆敏感性控制，不能沿用
  同一数值上界。有限 T 数据仍可能落入可行域；可行性本身不检测删失偏差。
- 通道期望或估计值必须有独立依据；本模块没有提供神经隐藏状态的监督目标。

## 6. 冻结验证流程

先运行小型单元检查、再格式化并核对 AST，之后发布源码与协议。正式入口要求
完整发布提交和全新输出目录：

```sh
python -B research/hcsn_moving_boundary_20261218/two_discount_identification/verify.py \
  --source-commit PUBLISHED_FULL_COMMIT \
  --output research/hcsn_moving_boundary_20261218/two_discount_identification/run_v1
```

固定协议有 6 个独立密度/协方差案例、3 个五点差分案例、3 个近贴现率诊断和
11 个预期拒绝，另检查近贴现率敏感性增长。包含两个零漂移案例，漂移均以绝对
误差验收。独立参考用 100/130 位工作精度积分首达密度；这些是数值一致性证据，
不是严格区间误差界。

近贴现率诊断还用 100 位代数在**准确的输入 binary64 值**上重算逆映射，以
分离输入量化与实现算术误差。该辅助参考不能代替独立密度积分。
所有案例、异常、源码前后哈希与环境保留，拒绝覆盖旧输出；不按结果更改容差。
任何运行耗时都只作执行记录，没有优化器基线或速度结论。
