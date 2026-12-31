# 零线性趋势下累计概率与期望计数的连续b切向闭式

2026-12-30。本文是纯数学推导，无科学执行。它接续 [NONAUTONOMOUS_ZERO_SLOPE_TANGENT.zh.md](NONAUTONOMOUS_ZERO_SLOPE_TANGENT.zh.md) 的固定稿（8,811 B，SHA-256 `421d2f4217c4d0dda2ecea0568b1a5a3e86d85ab73872f0c4493da275e2010a3`），不修改该稿、779项资格或独立积分oracle的方案。以下是解析真值，不是已经实现的稳定F64核。

## 1. 对象与记号

沿用初始时刻0释放、首次前无不应期、每次reset到同一距离x>0、固定sigma>0、确定r>0，以及绝对漂移a+bt/T。T固定。第n项令

\[
y=nx,\qquad c=(n-1)r,\qquad u=t-c.
\]

u<=0的整项定义为0；以下公式用于u>0。写

\[
f_y(u)=\frac{y}{\sigma\sqrt{2\pi u^3}}
\exp\!\left[-\frac{(y+au)^2}{2\sigma^2u}\right],
\quad A=\frac{y+au}{\sigma\sqrt u},
\quad B=\frac{au-y}{\sigma\sqrt u}.
\]

常漂移首达CDF及一个辅助项为

\[
F(y,a,u)=\Phi(-A)+e^{-2ay/\sigma^2}\Phi(B),
\]

\[
C(y,a,u)=e^{-ay/\sigma^2-a^2u/(2\sigma^2)}
\operatorname{erfc}\!\left(\frac{y}{\sigma\sqrt{2u}}\right).
\]

令F_a、F_aa表示固定y、sigma、u的a偏导。Gaussian两项的导数抵消给出

\[
F_a=-\frac{2y}{\sigma^2}e^{-2ay/\sigma^2}\Phi(B),
\qquad
F_{aa}=-\frac{2y}{\sigma^2}F_a
-\frac{2y\sqrt u}{\sigma^3}\varphi(A).
\tag{1}
\]

第n事件累计概率的b切向由上一稿的密度式积分：

\[
D_n(t)=\frac1{2T}\int_0^u(v+c)\,\partial_a f_y(v)\,dv
-\frac{y}{4T\sigma^2}\int_0^u C(y,a,v)\,dv.
\tag{2}
\]

其中日历是v+c；不能将终点t固定到积分全程。

## 2. 非零a的闭式

令 \(m_1(u)=\int_0^u v f_y(v)dv\)。由 \(\partial_a f_y(v)=-(y+av)f_y(v)/\sigma^2\)，有

\[
yF+a m_1=-\sigma^2F_a.
\tag{3}
\]

另由直接时间微分

\[
\partial_u C=f_y(u)-\frac{a^2}{2\sigma^2}C,
\qquad C(y,a,0)=0,
\]

在a!=0时得到

\[
\int_0^u C(y,a,v)dv=\frac{2\sigma^2}{a^2}(F-C).
\tag{4}
\]

对式(3)求a导数，并代入式(2)/(4)，即得

\[
\boxed{
D_n(t)=\frac{-\sigma^2aF_{aa}
+(ca^2-ya+\sigma^2)F_a+yC}{2T a^2},\quad a\ne0.
}\tag{5}
\]

将式(1)代回，也可写成只含F_a、Gaussian密度与erfc的形式：

\[
\boxed{
D_n(t)=\frac1{2T}\left[
\left(c+\frac ya+\frac{\sigma^2}{a^2}\right)F_a
+\frac{2y\sqrt u}{a\sigma}\varphi(A)
+\frac{yC}{a^2}\right].
}\tag{6}
\]

以上a导数交换仅在固定有限u内使用。正距离y与sigma的正下界给出多项式负幂乘exp(−constant/v)的端点支配，不需要把无限时域非自治Laplace变换与参数微分交换。

## 3. a=0的专用式

令

\[
F_0=\operatorname{erfc}\!\left(\frac{y}{\sigma\sqrt{2u}}\right),
\qquad
H_0=\frac y\sigma\sqrt{\frac{2u}{\pi}}
\exp\!\left[-\frac{y^2}{2\sigma^2u}\right].
\]

此时C=F_0、\(F_a|_0=-yF_0/\sigma^2\)，直接积分给出

\[
m_1(u)=H_0-\frac{y^2}{\sigma^2}F_0,
\qquad
\int_0^u F_0(v)dv
=\left(u+\frac{y^2}{\sigma^2}\right)F_0-H_0.
\tag{7}
\]

由式(2)得到不含1/a的结果

\[
\boxed{
D_n(t)=-\frac{y}{4T\sigma^2}
\left[H_0+
\left(u+2c-\frac{y^2}{\sigma^2}\right)F_0\right],
\quad a=0.
}\tag{8}
\]

式(8)也等于 \(-y[m_1(u)+(u+2c)F_0]/(4T\sigma^2)\)。因此其符号与从非负积分得到的a=0结果相容；这里未将有限精度下的两项相减说成自动保正。

## 4. 有限计数、平坦延拓与数值限制

沿用前稿的有限事件分解：

\[
\left.\partial_bF_{1,b}(t)\right|_0=D_1(t),
\qquad
\left.\partial_bM_b(t)\right|_0
=\sum_{n=1}^{\lceil t/r\rceil}D_n(t).
\tag{9}
\]

t=T=2、r=1/4时为8个active项，第9项u=0按零延拓。所有式子在u→0、y保持正下界时都Gaussian平坦趋零，不产生打开新事件项的边界质量。

式(2)及支配收敛表明a=0的奇点可去，式(5)/(6)的连续极限为式(8)；这不意味着直接用F64把a设得很小就能稳定求极限。非零a式包含a^(−2)的消去，a=0必须另用专用表达，近零仍需专门数值设计或保留积分路线。式(8)在短时间、大y时也可能发生尾项相减和下溢；本文没有给出向外舍入包络或稳定实现保证。

因此当前独立oracle继续使用已约定的有限连续积分，本文不要求改动其源码或协议。两条路线将来可以在新的固定资格中交叉核验，但本次没有运行这样的比较。无新BP、模型前向、训练、参数编辑或性能/泛化结论。
