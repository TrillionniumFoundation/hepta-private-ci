# 四通道跨事件域的非单射，以及固定 κ 的三坐标逆

这是独立理论草案，不属于已冻结的十五 case 源包，不修改其模型、参数盒或协议。
没有执行数值反例搜索或新实验。下述反例位于没有上下界的正参数域，不能据此
声称已经在 HAR 的有限参数盒内发现同一歧义。

使用[完整再生有限和](../affine_renewal/THEORY_ZH.md)，固定零相对漂移、已知
T>0、已知重置距离 x_r>0、点质量初态。记 u=x/σ、d=x_r/σ，φ 为标准正态密度，

\[
H(a,t)=\operatorname{erfc}(a/\sqrt{2t}),\qquad
f(a,t)=\frac{a\phi(a/\sqrt t)}{t^{3/2}}\quad(t>0).
\]

在 t≤0 时两者延拓为零。正 a 时，该延拓在 t=0 全阶平坦。完整四通道是

\[
C=\kappa x^2,\quad P=g(u/\sqrt T),\quad
M=\sum_{k\ge0}H(u+kd,T-kr),\quad
J=\sum_{k\ge0}f(u+kd,T-kr).
\]

r>0 时只有有限项非零。[两事件域的四通道逆](../affine_identification/THEORY_ZH.md)
不能不加证明地推广到允许 r 跨过 T/2 的全部正参数域。
这里 g(w)=(1−w²)erfc(w/√2)+2wφ(w)，在 w>0 时
g'(w)=−2w erfc(w/√2)<0，且 g 从 1 降到 0。

## 1. 显式的两事件 / 三事件双分支

先以 T 为时间单位，取 T=1。对足够小的 ε∈(0,1/3)，定义

\[
r_1=(1-\varepsilon)/2,\quad s_1=(1+\varepsilon)/2,\quad
w=\sqrt{\log(4s_1/\varepsilon)},\quad u=\varepsilon,\quad
d_1=(\sqrt\varepsilon\,w-\varepsilon)/2.
\]

小 ε 时 d₁>0；第二事件剩余时间为 s₁，第三事件为 ε，第四事件剩余时间
(3ε−1)/2<0。令

\[
v_1=\frac{u+d_1}{\sqrt{s_1}}
=\frac{\varepsilon+\sqrt\varepsilon\,w}{2\sqrt{s_1}},
\]
\[
q=\operatorname{erfc}(v_1/\sqrt2)+\operatorname{erfc}(w/\sqrt2),\qquad
j=\frac{v_1\phi(v_1)}{s_1}+\frac{w\phi(w)}\varepsilon.
\]

q、j 是三事件模型减去第一事件后的 count 和 terminal rate。把同一 q、j
代入两事件逆结构，定义第二分支：

\[
v_2=\sqrt2\operatorname{erfc}^{-1}(q),\quad s_2=v_2\phi(v_2)/j,
\quad d_2=v_2\sqrt{s_2}-u,\quad r_2=1-s_2.
\]

### 1.1 正参数可行性

需要证明 0<q<1、0<s₂<1/2、d₂>0，不能只写反演公式。由 w 的定义，

\[
\phi(w)=\frac{\phi(0)\sqrt\varepsilon}{2\sqrt{s_1}}.
\]

当 ε→0，w→∞、v₁→0。正态尾渐近与零点 Taylor 展开给

\[
\frac{\operatorname{erfc}(w/\sqrt2)}{1-\operatorname{erfc}(v_1/\sqrt2)}
\sim\frac1{w^2}\to0.
\]

所以 q 从小于 1 的一侧趋于 1，且 q>0。erfc 在零点的导数非零，故

\[
v_2\sim v_1\sim\frac{\sqrt\varepsilon\,w}{2\sqrt{s_1}},\qquad
j\sim\frac{\phi(0)w}{2\sqrt{s_1}\sqrt\varepsilon},\qquad
s_2\sim\varepsilon,\qquad d_2\sim\frac{\varepsilon w}{2\sqrt{s_1}}.
\]

j 的第三事件项占主导；最后一式使用 u=ε 相对于 εw/(2√s₁) 可忽略。
因此足够小的 ε 同时保证 s₂∈(0,1/2)、d₂>0、r₂∈(1/2,1)。

### 1.2 观测精确相同

固定任意 x_r>0、κ₁>0，设

\[
\sigma_i=x_r/d_i,\quad x_i=u\sigma_i,\quad
\kappa_2=\kappa_1(x_1/x_2)^2.
\]

两组 θᵢ=(xᵢ,σᵢ,rᵢ,κᵢ) 不同，因为 r₁<1/2<r₂。它们有同一个 u，故 P
与第一事件贡献相同；κ₂ 使 C 相同。在第二分支，u+d₂=v₂√s₂，因此其第二
事件 count 精确等于 q、rate 精确等于 j。这恰好等于第一分支的第二加第三
事件贡献，所以 F_full(θ₁)=F_full(θ₂)，而 θ₁≠θ₂。

这是构造性非单射。渐近式只用于证明两组参数可行，观测相等本身由定义恒等
成立；没有从 Jacobian 变号或局部隐函数定理跳到全局结论。

任意 T>0 时，将上述 u、d 同时乘 √T，r 乘 T，再按已知 x_r 设置
σ=x_r/d、x=uσ，即得到相同 P、M、C 和同时缩放为 1/T 的相同 J。

### 1.3 有限参数盒的边界

该族有 σ₁∼2x_r/(√εw)、σ₂∼2x_r√s₁/(εw)，扩散率趋于无穷；
r₂→T、κ₂/κ₁∼ε/s₁→0。因此它没有证明 HAR 或本目录有限盒内有另一个
分支；盒内问题需要独立证明或预声明搜索。

这里排除的是“四个物理参数未知时，全部 r∈(0,T) 都有同一个全局四通道逆”。
额外观测、分支先验、限制参数域或减少未知量，仍可能提供不同的可行路线。

## 2. κ 已知时，三坐标可在全部 r∈(0,T) 上反演

固定已知 κ>0，只辨识 x、σ、r。C>0 给 x=√(C/κ)；P∈(0,1) 通过严格
单调的 g 唯一确定 w>0，给 σ=x/(w√T)。因此 u、d 已知，只剩 M 中的 r。

完整 M(r)=Σ_k H(u+kd,T−kr) 在 r∈(0,T) 光滑，而且

\[
M'(r)=-\sum_{k\ge1:\,kr<T}k f(u+kd,T-kr)<0.
\]

严格性来自 k=1 的正密度；穿过 r=T/k 时，新增项和全部导数在剩余时间
零点平坦，不产生遗漏的跳跃。局部只有有限项，逐项微分合法。两端满足

\[
M(T^-)=H(u,T),\qquad M(0^+)=\sum_{k\ge0}H(u+kd,T)<\infty.
\]

Gaussian 尾部使右端级数收敛；单调收敛定理给出 r↓0 的极限。两端值之间
每个 M 恰对应一个 r，可用一维单调求根恢复；J 可作为未参与求解的物理
一致性检查。若 r≥T，则 M、J 只含第一事件，不能辨识 r，故 r<T 仍必需。

三坐标映射的 Jacobian 为

\[
\det\frac{\partial(C,P,M)}{\partial(x,\sigma,r)}
=(2\kappa x)P_\sigma M_r<0,\qquad P_\sigma=-g'(w)w/\sigma>0.
\]

所以该映射是从正 x、σ 和 0<r<T 到其开像的光滑全局一一映射。它不提供
统一条件数；例如 r→T 时 M_r 可极小，再生总量残差仍可能被舍入消去。

## 3. 对标签编辑的限制和一个不同的设计选项

κ 固定后，四特征 (C,P,M,J) 的像只有三维，不是 R⁴ 的开集。任意四维
标签目标通常离开这个像，不能沿用原四维开像的小步证明。少一个未知量
更易辨识，不意味着四维 raw 目标仍任意可达。

一个尚未实现的选项是用 (C,P,M) 作为三维可逆特征，把 J 留作派生状态。
严格物理盒内可接相同的标签目标与保护线性求解。若 J 仍进入分类读出，
它随编辑改变，必须重推 logit 目标和下降条件。完整 renewal sum 的标量
求根也增加成本，不能称为免费扩展或更快。

本文件没有为该选项生成数据、执行求根、改变冻结源或提供训练结果。
