# 双贴合核的 Taylor 余项：全参数盒条件界

## 结论与范围

本文件证明 `polynomial_contact.py` 所用**精确解析系数**的截断误差界，覆盖原有物理盒内满足双贴合充分不等式的整个分支。它不把采样对照升级为全域证明，也不证明 FP64 系数、CDF、匹配边界或 Horner 的舍入误差。`taylor_remainder_certificate.py` 用 `Fraction` 复算全部有限系数界和无穷封尾；回执保存精确分数，浮点字段仅供阅读。原核与候选均未修改。

金融方程来源：He–Xiong, *Journal of Finance* 67(2), 391–430 (2012)，[作者最终论文](https://zhiguohe.net/wp-content/uploads/2023/12/The-Journal-of-Finance-2012-HE-Rollover-Risk-and-Credit-Risk.pdf)，式 (5)–(12)。总债双贴合是仓库既有扩展，见 [既有理论](../hcsn_free_boundary_20261213/THEORY_AND_DECISION_ZH.md) 中固定的 Dec12 来源；本次是递推检查与截断界，不是新金融模型。

## 1. 精确对象

采用原顺序 `(r,delta,tax,C,P,sigma,liquidity,m)`，令

\[
q=r+\ell,\quad a=(r-\delta)/\sigma^2-\tfrac12,\quad
z=\sqrt{a^2+2r/\sigma^2},\quad h=\sqrt{a^2+2q/\sigma^2},\quad S=\sigma\sqrt m.
\]

令 `s=alpha B,p=P/m,w=C/(mq),D=exp(-qm)(p-w),J=w-s/m`，以及

\[
L=(1-\mathrm{tax})C+(1-e^{-qm})(p-w),\quad
L_M=C+(1-e^{-qm})(p-w),\quad M_\infty=L_M/q.
\]

延续侧 `x>=0` 有 `d=w+D-DF-JG`，且

\[
F=\Phi(-x/S-aS)+e^{-2ax}\Phi(-x/S+aS),\quad
G=e^{(-a+h)x}\Phi(-x/S-hS)+e^{(-a-h)x}\Phi(-x/S+hS).
\]

\[
\tfrac12\sigma^2E''+a\sigma^2E'-rE+n=0,\quad n=\delta B e^x-L-DF-JG,
\]
\[
\tfrac12\sigma^2M''+a\sigma^2M'-qM+j=0,\quad j=L_M+DF+JG.
\]

初值 `E(0)=E'(0)=0,M(0)=M'(0)=s`。记 `A=E/B,Z=M/M_inf,R=1-Z`。这些**延续侧解析函数**为整函数；真实负侧另取 `A=0,Z=(s/M_inf)exp(x)`，一般仅 C1，跨零整体不是解析函数。

模型中的尾积分也核验为

\[
T(u,y)=\frac{\Phi(yS)-e^{(u^2-y^2)S^2/2}\Phi(-uS)}{u+y},\qquad
\mathrm{tail}(u,y)=T(u,y)+T(u,-y).
\]

`u=y` 时第二项极限为 `S phi(uS)-u S^2 Phi(-uS)`，与候选相同。恒等式消除该处求积，但没有认证浮点相消误差。

## 2. 共同密度与递推

对 `g=exp(kx)Phi(c+bx)`，令 `v=b exp(kx)phi(c+bx)`，则 `g'=kg+v,v'=(k-bc-b²x)v`。HX 四项的 `(k,c)` 为 `(0,-aS),(-2a,aS),(-a+h,-hS),(-a-h,hS)`，共同 `b=-1/S`，所以四项都有 **`k-bc=-a`**。

若下标表示普通幂级数系数（已除过阶乘），则

\[
(n+1)v_{n+1}=-av_n-b^2v_{n-1},\quad
(n+1)g_{n+1}=kg_n+v_n,\quad v_{-1}=0.
\]

初值 `g0=Phi(c),v0=b phi(c)` 必须保留密度的负号。价格 ODE 递推为

\[
E_{n+2}=\frac{(2r/\sigma^2)E_n-2a(n+1)E_{n+1}-(2/\sigma^2)n_n}{(n+1)(n+2)}.
\]

`M` 将 `r,n` 替换为 `q,j`。候选 `prepare` 的更新顺序、密度前一项和两个源项符号均相符。

## 3. 全盒粗界，不使用采样最大值

脚本读取原核 LOWER/UPPER，将实际 binary64 端点转为精确有理数。区间代数核验

`0<a<.7,z<2,h<2.3,.05<sigma²<.06,1/S²<20,0<r<.1,0<q<.12,delta<.03,p<63,w<57,C>6,p>w,1/m<2`。

内生量的界须从匹配式推出。令 `Tq=tail(h,h),Uq=tail(h,a)`，原首达表示给出

\[
0\le G(x,m)\le1,\quad T_q=\int_0^\infty e^{-(h-a)x}G(x,m)\,dx\le\frac1{h-a},\quad U_q\ge0.
\]

故精确匹配恢复额满足

\[
s=\frac{L_M/(h-a)+DU_q+wT_q}{\sigma^2(1+h+a)/2+T_q/m}
\ge\frac{L_M}{q+\sigma^2(h-a)/2+1/m}>
\frac6{2.21}>2.
\]

这里 `D,w>=0` 来自整个参数盒的 `p>w>0`；`h-a<3` 来自上述统一界。结合充分不等式 `B>s>0,p>s/m,w>s/m`，得到 `B>2,M_inf>50,0<s/M_inf<1` 和

`L/B<35,D/B<32,J/B<29,D/M_inf<2,J/M_inf<2`。

这是对精确匹配分支的条件定理。浮点 guard 通过本身不是精确充分不等式的区间证明，本文未放宽 API 域。

## 4. 正系数 majorant 与无穷尾

以 `pbar[-1]=0,pbar[0]=9/5,fbar[0]=gbar[0]=1` 开始，采用

\[
\bar p_{n+1}=\frac{.7\bar p_n+20\bar p_{n-1}}{n+1},\quad
\bar f_{n+1}=\frac{1.4\bar f_n+\bar p_n}{n+1},\quad
\bar g_{n+1}=\frac{3\bar g_n+\bar p_n}{n+1}.
\]

这是每一单项绝对系数的逐项上界：`|v0|<=sqrt(20)/sqrt(2pi)<1.8`，`|k_F|<1.4,|k_G|<3`。后一个正态密度界可用 `sqrt(20)<4.5` 和 `pi>25/8` 严格推出。令 `Fbar_n=2 fbar_n,Gbar_n=2 gbar_n`。

归一化源项界为

\[
N_n=.03/n!+35\mathbf1_{n=0}+32\bar F_n+29\bar G_n,\qquad
Q_n=.12\mathbf1_{n=0}+2\bar F_n+2\bar G_n.
\]

令 `Abar0=Abar1=0,Zbar0=Zbar1=1`，递推

\[
\bar A_{n+2}=\frac{4\bar A_n+1.4(n+1)\bar A_{n+1}+40N_n}{(n+1)(n+2)},\quad
\bar Z_{n+2}=\frac{5\bar Z_n+1.4(n+1)\bar Z_{n+1}+40Q_n}{(n+1)(n+2)}.
\]

对实 `0<=x<=rho`，N 阶余项先由 `sum_{n=N+1}^{100} barA_n rho^n` 等有限和界定。还必须控制无穷剩余，不能在 100 项后直接丢弃。

在复圆盘 `|x|<=1`，密度和积分表示给出单项界 `|g|<=exp(K)[1+1.8 exp(10.7)]`。脚本用正 Taylor 和加几何封尾严格核验 `e<3,e^1.4<5,e^10.7<50000,e^2.7<16,e^3<21`，故 `F_circle<=900010,G_circle<=3780042`。

令 `N_circle=.03*3+35+32 F_circle+29 G_circle`、`Q_circle=.12+2 F_circle+2 G_circle`。常系数 Green 表示给出

\[
|A|\le20\cdot16N_{\rm circle}=M_A,\qquad
|Z|\le21[2.7+20Q_{\rm circle}]=M_Z.
\]

例如零初值源项的界来自 `|sinh(z w)|<=z|w|exp(z|w|)`，积分后是 `rho² exp((a+z)rho)/sigma²` 倍源项上界；总债还加满足初值的齐次解界。这里只在单位圆使用该式。

Cauchy 系数界封住 101 阶以后：值余项不超过 `M rho^101/(1-rho)`，状态导数余项不超过 `M rho^100(101-100rho)/(1-rho)^2`。全部运算使用精确分数；`rho` 取候选正端点的实际 binary64 值，避免把 `.08` 的表示误差漏到域外。

## 5. 复算和剩余范围

运行 `python3 research/hcsn_free_boundary_20261214/taylor_remainder_certificate.py --output research/hcsn_free_boundary_20261214/taylor_remainder_v1.json`。回执的值及状态导数界是确定性结果，不依赖采样。负侧没有多项式截断，仍需另外界定 `exp` 与乘除的浮点误差。

本界可与未来**经过证明**的系数误差、Horner 误差相加；不能与某次采样最大差相加后宣称全核认证。物理参数导数需要对匹配公式和变分 ODE 另作界，这里的 `d/dx` 不能替代。它不证明浮点神经轨迹、事件时刻、CUDA 精度或训练性能。定常定价解释仍受 [移动边界条件](../hcsn_free_boundary_20261213/MOVING_BOUNDARY_THEORY_ZH.md) 约束。
