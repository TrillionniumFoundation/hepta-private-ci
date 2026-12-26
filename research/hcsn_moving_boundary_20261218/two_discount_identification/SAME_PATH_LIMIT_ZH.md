# 近贴现率的同路径统计极限

本附录是正式运行后的理论解释，经过独立代数审查。没有修改冻结源码、协议、
README 或运行数据，没有新增 Monte Carlo、性能或泛化实验。

## 1. 三种问题需要分别判断

固定 x>0、q>0、有限漂移 a 和正扩散 s=sigma²>0，令

\[
X_t=x+at+\sigma W_t,\qquad
\tau=\inf\{t\ge0:X_t\le0\}.
\]

当 tau=∞ 时，以下贴现观测均定义为零。

两个贴现率接近时，原始坐标 (G(q),G(q+epsilon)) 对任意通道扰动的逆 Jacobian
可以按 1/epsilon 增大。但同路径采样的误差协方差也同步变化。因此必须区分
任意或独立通道扰动、浮点量化与相消、同路径联合采样误差。固定内部物理参数
下，完整的同路径参数渐近协方差可以具有有限极限。

## 2. 同路径差商有有限的二阶矩极限

定义

\[
Z=e^{-q\tau},\qquad
Q_\varepsilon=
\frac{e^{-q\tau}-e^{-(q+\varepsilon)\tau}}{\varepsilon}.
\]

对有限 tau，

\[
Q_\varepsilon=e^{-q\tau}\frac{1-e^{-\varepsilon\tau}}{\varepsilon}
\longrightarrow Y:=\tau e^{-q\tau}.
\]

而对 epsilon>0，

\[
0\le Q_\varepsilon\le\tau e^{-q\tau}\le\frac1{eq}.
\]

所以由支配收敛，差商在 L2 中收敛到 Y；均值及全部协方差也收敛。

\[
\begin{pmatrix}G(q)\\[2pt]
\dfrac{G(q)-G(q+\varepsilon)}{\varepsilon}\end{pmatrix}
\longrightarrow\begin{pmatrix}G\\H\end{pmatrix},
\qquad H=\mathbb E[\tau e^{-q\tau}].
\]

这里 q 严格为正且固定，不是 q 趋零时的统一界。

## 3. 极限观测 G/H 的可逆性

记

\[
\kappa=-\frac{\log G}{x},\qquad r=\sqrt{a^2+2qs}.
\]

由首达变换，G=exp(-x*kappa)、H=x*G/r。因此

\[
r=\frac{xG}{H},\qquad
\boxed{s=\frac{2(r\kappa-q)}{\kappa^2},\quad
a=r-\frac{2q}{\kappa}.}
\]

严格可行域是

\[
0<G<1,\qquad H>0,\qquad r\kappa>q,
\]

等价于 0<H<-G*log(G)/q。由于 Y=-Z*log(Z)/q，而 -z*log(z) 严格凹，
非退化观测的 Jensen 不等式也给出这个严格上界。等号对应退化情形，不能作为
正扩散内部点处理。逆解满足 a²+2qs=r²、r>0，故选中正确的正平方根分支。
零漂移对应 H=-G*log(G)/(2q)，仍在内部，并没有永久命中概率的饱和退化。

由直接微分，

\[
\det\frac{\partial(a,s)}{\partial(\kappa,r)}=\frac{2r}{\kappa^2},
\qquad
\det\frac{\partial(\kappa,r)}{\partial(G,H)}=\frac{r}{xGH}.
\]

因而

\[
\det\frac{\partial(a,\sigma)}{\partial(G,H)}
=\frac{r^2}{xGH\,\sigma\,\kappa^2}>0.
\]

固定内部参数处，逆映射及导数有限光滑；不意味着靠近 s=0、G=0/1 等边缘仍有
统一条件数界。

## 4. 极限观测协方差及其正定性

定义 r_u=sqrt(a²+2su)。由对变换自变量求导，

\[
H(u)=\mathbb E[\tau e^{-u\tau}]=\frac{xG(u)}{r_u},
\]

\[
K(u)=\mathbb E[\tau^2e^{-u\tau}]
=G(u)\left(\frac{x^2}{r_u^2}+\frac{xs}{r_u^3}\right).
\]

于是 (Z,Y) 的完整协方差为

\[
\Sigma_0=\begin{pmatrix}
G(2q)-G(q)^2&H(2q)-G(q)H(q)\\
H(2q)-G(q)H(q)&K(2q)-H(q)^2
\end{pmatrix}.
\]

特别地，

\[
\mathbb E[ZY]=\frac{xG(2q)}{r_{2q}},\qquad
\mathbb E[Y^2]=G(2q)\left(\frac{x^2}{r_{2q}^2}+\frac{xs}{r_{2q}^3}\right).
\]

K(2q) 是先对变换自变量求二阶导数，再代入 2q；不能与直接对复合函数 G(2q)
关于 q 求二阶导数混淆，后者有额外链式因子。

固定 x,sigma,q>0 时，首达时间的有限部分在 (0,∞) 具有严格正密度，因此 Z 的
有限命中部分覆盖 (0,1)。曲线 (Z,Y)=(z,-z*log(z)/q) 不位于任何仿射直线上。
若某个非零线性组合方差为零，就要求该曲线几乎处处位于一条仿射直线，与正密度
及严格非线性矛盾。因此 **Sigma_0 正定**，并非仅半正定。

## 5. 完整参数协方差的有限极限

记原始观测 U_epsilon=(Z(q),Z(q+epsilon))^T，令

\[
V_\varepsilon=T_\varepsilon U_\varepsilon,\qquad
T_\varepsilon=\begin{pmatrix}1&0\\1/\varepsilon&-1/\varepsilon\end{pmatrix}.
\]

若原始坐标的逆 Jacobian 为 J_epsilon，变换后为
J_tilde_epsilon=J_epsilon*T_epsilon^{-1}，则对 epsilon>0 恒有

\[
J_\varepsilon\Sigma_{U,\varepsilon}J_\varepsilon^\top
=\widetilde J_\varepsilon\Sigma_{V,\varepsilon}
\widetilde J_\varepsilon^\top.
\]

右侧的观测协方差收敛至 Sigma_0。极限观测的 Jacobian 非零，邻域中的隐函数
关系给出 J_tilde_epsilon 收敛到有限可逆的极限 Jacobian J_0。因此完整参数
协方差系数收敛到 J_0*Sigma_0*J_0^T，后者**有限且正定**。

对 N 条独立轨迹，固定 epsilon 下的大样本 delta-method 协方差为该系数除以 N。
这不是任意有限 N 下估计器的精确方差，也不自动证明任意联合极限
epsilon=epsilon_N，或参数边缘处的统一保证。

删除原始协方差的非对角项会破坏上述抵消结构。反过来，理论极限有限也不保证
在 binary64 中直接计算大的 J*Sigma*J^T 就无相消误差；应选择适当观测坐标和
稳定算术，再另行验证该实现。

## 6. 对本轮证据的准确解释

1. q1=q2 且只保留重复的两个 G，不会凭空产生 H 或 G 的导数。极限论证需要
   可获得的差商，或直接从同一路径计算的 tau*exp(-q*tau)。
2. 若保留首达时间，可用 exp(-q*tau)*[-expm1(-epsilon*tau)]/epsilon 表达差商，
   避免逐轨迹相减近数。当前冻结模块未新增这个观测接口。
3. 仅有分别舍入后的两个均值时，量化误差不保证具有理想的同路径抵消；现有
   数值分辨率拒绝条件仍有必要。
4. 本轮正式近贴现率 panel 验证了逆敏感性、量化和算术误差，没有验证有限样本
   方差曲线、最优贴现率或样本复杂度。
5. 未知 x 的缩放、仅识别 mu-v、永久期限与删失、模型误设以及全网络监督限制
   均保留。本附录不追加实验通过数量，也不作训练速度结论。
