# 有限到期展期债及自由边界的独立复算

在原论文风险中性测度下令 $dV/V=(r-\delta)dt+\sigma dW$。券面为 $p=P/m$，票息 $c=C/m$，债券有效贴现率 $q=r+\xi k$。取 $z=\log(V/B)>0$，其漂移 $\mu=r-\delta-\sigma^2/2$。令 $F_m(z)=\Pr_z(\tau\le m)$，$G_m(z)=\mathbb E_z[e^{-q\tau}\mathbf1_{\tau\le m}]$。原论文式 (8) 可写成

$$
d(V,m;B)=\frac cq+e^{-qm}(p-c/q)(1-F_m)+(\alpha B/m-c/q)G_m .
$$

先固定边界再解贴现的股权方程。把续行现金流写为 $f_B(z)=B A(z)-K(z)$，其中

$$
A(z)=\delta e^z+(\alpha/m)G_m(z),\quad
K(z)=(1-\pi)C+p-U(z),\quad
U(z)= c/q+e^{-qm}(p-c/q)(1-F_m(z))-(c/q)G_m(z).
$$

令 $\eta>0$ 与 $-\gamma<0$ 为 $\frac12\sigma^2s^2+\mu s-r=0$ 的两根。有红利 $\delta>0$ 时 $\eta>1$。停在零点的预解核是

$$
R(y,z)=\frac{2}{\sigma^2(\eta+\gamma)}
\left[\begin{cases}e^{-\gamma(y-z)},&z\le y,\\e^{\eta(y-z)},&z>y\end{cases}
-e^{-\gamma y-\eta z}\right].
$$

它在壁上为零，在 $y=z$ 处连续，正确的一阶导数跳跃对应单位点源。于是 $E(y)=\int_0^\infty R(y,z) f_B(z)dz$。从右侧在 $y=0$ 微分，再令股权的斜率为零，得到

$$
 B=\frac{\int_0^\infty e^{-\eta z} K(z)dz}
          {\int_0^\infty e^{-\eta z} A(z)dz}.
$$

分母至少 $\delta/(\eta-1)>0$。在分子为正、参数处于内点且相关矩可微的合同区间，这个表达式确定一个正壁，并容许对复合参数直接用商法则求导。它提供核对原论文命题 1 的另一种计算方式。上述两个首达量由反射原理与指数倾斜得到，所需正态矩也可解析计算。在数值实现中用独立空间求积核对股权，再用有限差分核对式 (11)。按论文给出的舍入参数，一年期、流动性冲击强度 0、1 和 2 时，违约界依次为 65.048403、67.441515、69.818055，$V=100$ 的股权分别为 43.113735、36.846089、31.048507。六个案例的股权与独立积分最大相差约 $5.7\times10^{-14}$。原刊图中六年期基础利差约 215 bp，舍入参数得到约 217.96 bp。这里保留原参数精度和图示读数之间的差异。

违约首达量本身不是具有 $K-V$ 行权收益的看跌。另取 $K=B(1+1/\gamma)$，永续美式看跌在 $V>B$ 为 $(B/\gamma)(B/V)^\gamma$，在 $V\le B$ 为 $K-V$。它在 $B$ 的两侧斜率都为 $-1$，股权的斜率为零。用它使向界方向的反馈增强，或用股权使漂移回到某个静息点，都是随后指定的神经动力学。源代码只针对报告中的正利率、正波动率、正资产和内部点复算；研究服务要覆盖极端参数需使用稳定尾概率计算。

[He 与 Xiong，Journal of Finance 67(2)，391–430](https://www.princeton.edu/~wxiong/papers/rollover.pdf) · [六个数值案例](recomputed.json) · [可执行的闭式矩与独立积分](finite_maturity.py)
