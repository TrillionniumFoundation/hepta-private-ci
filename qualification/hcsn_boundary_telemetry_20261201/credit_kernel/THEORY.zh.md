# 有限期原生债损核的漂移判据

## 有限期限下的全维条件

固定 \(0<t<\infty\)、\(\sigma>0\)、\(q>0\)，每张债券的票息率为 \(c_0\)、面值为 \(p\)、壁上回收为 \(R\)，并设 \(A=c_0/q\ge p>R\)。以 \(r=\log(V/B)\ge0\) 作为距离变量，\(F_\mu(r,s)\) 表示漂移 \(\mu\)、扩散 \(\sigma\) 的边际在 \(s\) 前首次到零的概率。有限期债损的原生支付结构给出
\[
 L(r,t)=(p-R)e^{-qt}F_\mu(r,t)
        +q(A-R)\int_0^t e^{-qs}F_\mu(r,s)\,ds .
\]
因此径向核 \(K_d(x,y)=L(\|x-y\|,t)\) 在每个欧氏维度 \(d\) 上正半定，当且仅当 \(\mu\ge0\)。正值 \(L(0,t)\) 归一化保持该判据。在非负漂移域内，不同数据点构成的 Gram 矩阵还严格正定。

全维条件来自 Schoenberg 的完全单调刻画。写 \(f(z)=L(\sqrt z,t)\)。全维径向正半定等价于 \(f\) 在正半轴完全单调并在零连续。[Schoenberg，1938](https://doi.org/10.2307/1968466)

## 非负漂移的正高斯尺度混合

用 \(\eta=\mu^2/(2\sigma^2)\) 避免与票息混淆。首达密度为
\[
 f_\mu(r,s)=e^{-\mu r/\sigma^2-\eta s}f_0(r,s).
\]
对时间积分分部得到
\[
 F_\mu(r,t)=e^{-\mu r/\sigma^2}
 \left[e^{-\eta t}F_0(r,t)+\eta\int_0^t e^{-\eta s}F_0(r,s)\,ds\right].
\]
其中
\[
 F_0(\sqrt z,s)=\operatorname{erfc}\sqrt{\frac{z}{2\sigma^2s}}
 =\int_{a_s}^{\infty}e^{-vz}
 \frac{\sqrt{a_s}}{\pi v\sqrt{v-a_s}}\,dv,\qquad
 a_s=\frac1{2\sigma^2s}.
\]
这个正测度的质量为 1。如果 \(\mu\ge0\)，\(e^{-\mu\sqrt z/\sigma^2}\) 也为完全单调函数。对 \(\lambda>0\)，其正测度表示为
\[
 e^{-\lambda\sqrt z}=\frac{\lambda}{2\sqrt\pi}
 \int_0^\infty v^{-3/2}e^{-\lambda^2/(4v)}e^{-vz}\,dv .
\]
\(\lambda=0\) 时为常数 1。完全单调函数的乘积与有限正混合仍完全单调，所以 \(F_\mu(\sqrt z,s)\) 与 \(L(\sqrt z,t)\) 完全单调。相关高斯混合的尺度严格为正，每一个尺度对应的高斯核在不同点上严格正定，故正混合亦严格正定。

## 负漂移的远尾及可微余项

定义
\[
 a=\frac1{2\sigma^2t},\quad
 W(s)=(p-R)e^{-qt}+(A-R)(e^{-qs}-e^{-qt}) .
\]
交换债损中的两次正时间积分，得到单次首达密度积分
\[
 L(\sqrt z,t)=\frac{\sqrt z}{\sigma\sqrt{2\pi}}
 e^{-\mu\sqrt z/\sigma^2}
 \int_0^t W(s)s^{-3/2}
 e^{-z/(2\sigma^2s)-\eta s}\,ds .
\]
时间端点有 \(W(t)=(p-R)e^{-qt}>0\)，所以真实信用损失的有限期限端点始终保留为主导项。令 \(v=(2\sigma^2s)^{-1}-a\)，则
\[
 L(\sqrt z,t)=\sqrt{\frac z\pi}\,
 e^{-az-\mu\sqrt z/\sigma^2}I(z),\qquad
 I(z)=\int_0^\infty e^{-zv}g(v)\,dv ,
\]
其中
\[
 s(v)=\frac1{2\sigma^2(a+v)},\qquad
 g(v)=(a+v)^{-1/2}e^{-\eta s(v)}W(s(v)).
\]
\(g\) 在 \(v=0\) 光滑、\(g(0)>0\)，在无穷远仅有幂次增长或衰减。对任意整数 \(j\ge0\)，
\[
 I^{(j)}(z)=(-1)^j\int_0^\infty v^j e^{-zv}g(v)\,dv .
\]
在固定邻域展开 \(g\)，Taylor 余项对这些带 \(v^j\) 的积分给出对应高阶负幂控制。邻域外的积分及其任意固定次导数指数衰减。这同时证明了 Watson 展开及其所需的逐阶导数余项，保证下面两次微分有效。

记
\[
 C=(p-R)e^{-(q+\eta)t}\sqrt{\frac{2\sigma^2t}{\pi}},\qquad
 b=\mu^2t^2-\sigma^2t+
       \frac{2q\sigma^2t^2(A-R)}{p-R}.
\]
则
\[
 \log L(\sqrt z,t)
 =-az-\frac{\mu\sqrt z}{\sigma^2}-\tfrac12\log z+\log C
    +\frac b z+O(z^{-2}),
\]
且该展开可按上述意义微分。特别地，
\[
 \frac{d^2}{dz^2}\log L(\sqrt z,t)
 =\frac{\mu}{4\sigma^2z^{3/2}}
       +\frac1{2z^2}+\frac{2b}{z^3}+O(z^{-4}).
\]
当 \(\mu<0\) 时主导项严格为负。任何严格为正的完全单调函数都有非负的对数二阶导数，因为它等于对应指数倾斜正测度的方差。因此负漂移下 \(f\) 不完全单调，必定存在有限维度及点集使 Gram 矩阵无法正半定。这个结论给出全维性质的必要条件；目录中的三点实例另外证实了一个合法强负漂移合约在一维就失败。

这里的常数项 \(\log C\) 必须保留。只写未加导数控制的 \(O(z^{-1/2})\) 无法直接用于二次求导。真实债损的时间积分会改变 \(b\)，但不会改变决定符号的 \(z^{-3/2}\) 项。

## 有限期限的重要性

若将期限直接取为无穷，固定 \(A,R,q\) 的相应极限为
\[
 L_\infty(r)=(A-R)\exp\left[-\frac{\mu+\sqrt{\mu^2+2q\sigma^2}}{\sigma^2}r\right].
\]
指数系数对任意实漂移均为正。这时 \(L_\infty(\sqrt z)\) 在所有漂移下完全单调。有限期限的负漂移结论与无穷期限极限之间，远距离与期限的两个极限不可交换。

## 独立计算

tail_verify.py 用 60 位 mpmath 构造三个真实内生壁合约，使用原表 I 的利率、波动率、票息、本金、期限、税率和清偿率，仅通过股息率设定漂移 \(-.04,0,.04\)。每个合约重新求 He–Xiong 最优壁与回收，并检查 \(A\ge p>R\)。数值比较原支付形式、正时间积分以及上式 Laplace 积分。

为避免超远尾下溢，计算直接使用 \(g(v)/g(0)\)。令
\[
 M_k=\int_0^\infty e^{-w}w^k\frac{g(w/z)}{g(0)}\,dw .
\]
对数曲率由精确公式
\[
 (\log L)''=
 \frac{\mu}{4\sigma^2 z^{3/2}}-\frac1{2z^2}
 +\frac{M_2/M_0-(M_1/M_0)^2}{z^2}
\]
计算。数值会显示符号和渐近收敛，解析证明负责全参数域结论。程序与 tails.json 独立于现有零漂移数据实验，不改变分类协议或成本记录。
