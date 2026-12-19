# 固定 Gap Fisher 的构造性紧域包络

本补充把“紧参数域上存在有限 Fisher 上界”变成显式、可复算的保守常数。
推导对象仍是固定 \((N,U=b-V)\) 的瞬时 reset 端点 law。
它使用解析不等式与 Fraction 有理数算术，没有新样本、概率积分或模型执行。

## 1. 参数域与统一 Brownian 耦合

固定数值坐标及其单位。给定常数
\[
|v|\le V_*,\quad |\mu|\le M_*,\quad
0<s_*\le\sigma\le S_*,\quad 0<\ell\le t\le T,
\]
\[
0<b_*\le b\le b^*,\qquad b-v\ge d_*>0.
\]
这些不等式定义紧凸域 \(K\)，所以两端都在 \(K\) 时整个直线也在 \(K\)。
令 \(W_r\) 是 \(0\le r\le1\) 上的标准 Brownian motion，并记
\[
B=\sup_{0\le r\le1}|W_r|,\quad
A\ge S_*\sqrt T,\quad D=V_*+M_*T,\quad q_* = s_*^2\ell,\quad
Y=D+AB.
\]
通过 Brownian scaling，可把任一参数对应的路径表示为
\(X_{tr}=v+\mu tr+\sigma\sqrt t W_r\)。因此同时有
\[
|X_t|\le Y,\qquad M_t^+\le Y,\qquad Nb\le Y,\qquad
|z|:=|X_t-v-\mu t|\le AB. \tag{1}
\]
这些是在真实路径 law 下的几乎处处界，足以控制 score 的矩。
它们不是在所有无关 \((n,u)\) 数值点上人为指定的 cutoff。

沿用原密度分支：\(q=\sigma^2t,\ d_n=(n+1)b-v,\ z=d_n-u-\mu t\)。
在 \(n\ge1,u>b\) 的第二分支写
\[
w=u-b=nb-X_t>0,\quad d=nb-v>0,\quad
c=2dw/q,\quad k=2b(u+d)/q.
\]
第一分支中 \(c=0,\ k=2d_nu/q\)。令 \(f=k/(e^k-1)\in(0,1]\)。
由 (1)，第二分支满足
\[
0<w\le2Y,\qquad 0<d\le Y+V_*,\qquad
0<c\le \frac{4Y(Y+V_*)}{q_*}. \tag{2}
\]
特别地，这里的更紧 \(|z|\le AB\) 使用了 Gaussian innovation 的结构，
没有把 drift 与初值再加进 z 的包络。

## 2. 从实际 score 导出逐坐标二次包络

写 \(\log p=\log\phi_{\sqrt q}(z)-c+\log(1-e^{-k})\)，
则 \(S=\partial\log\phi-\partial c+f\,\partial\log k\)。
下列导数均固定 \((n,u)\)。

第二分支有
\[
\partial_vc=-2w/q,\quad
\partial_bc=2(nw-d)/q,\quad
\partial_\sigma c=-2c/\sigma,\quad \partial_tc=-c/t.
\]
第一分支这些 c 导数为零。两支的 log-image 项都有
\[
|\partial_v\log k|\le1/d_*,\quad
\partial_\sigma\log k=-2/\sigma,\quad
\partial_t\log k=-1/t.
\]
第一分支的 barrier 导数为 \((n+1)/(nb+b-v)\)，至多
\(1/\min(b_*,d_*)\)；第二分支为 \(1/b+n/(u+nb-v)\)，因 \(u>b>v\)，至多
\(2/b_*\)。故令
\[
K_b=\max\{1/\min(b_*,d_*),\,2/b_*\}. \tag{3}
\]

Gaussian 部分逐坐标是
\[
\left(\frac zq,\ \frac z{\sigma^2},\
\frac{z^2/q-1}{\sigma},\
-\frac{(n+1)z}{q},\
\frac{\mu z}{q}+\frac{z^2/q-1}{2t}\right).
\]
将 (1)--(3) 代入并取绝对值，得到
\[
|S_v|\le\frac{AB+4Y}{q_*}+\frac1{d_*},
\]
\[
|S_\sigma|\le\frac3{s_*}
+\frac{A^2B^2+8Y(Y+V_*)}{q_*s_*},
\]
\[
|S_b|\le\frac{(1+Y/b_*)AB}{q_*}
+\frac{4Y^2}{b_*q_*}+\frac{2(Y+V_*)}{q_*}+K_b,
\]
\[
|S_t|\le\frac{3}{2\ell}+\frac{M_*AB}{q_*}
+\frac{A^2B^2}{2q_*\ell}+\frac{4Y(Y+V_*)}{q_*\ell}. \tag{4}
\]
例如 barrier 的中间项来自
\(|\partial_bc|\le2nw/q+2d/q\le4Y^2/(b_*q_*)+2(Y+V_*)/q_*\)。
其余各式同样保留正的保守项，故第一分支 \(c=0\) 也被覆盖。
\(u=b\) 的零概率界面可赋予任一侧的有限值，不改变 Fisher 积分；
生产 API 对该点的拒绝语义不变。

展开 \(Y=D+AB\)，令 \(|S_i|\le P_i(B)=\alpha_i+\beta_iB+\gamma_iB^2\)。
所有系数非负：

| i | \(\alpha_i\) | \(\beta_i\) | \(\gamma_i\) |
|---|---|---|---|
| v | \(4D/q_*+1/d_*\) | \(5A/q_*\) | 0 |
| sigma | \(3/s_*+8D(D+V_*)/(q_*s_*)\) | \(8A(2D+V_*)/(q_*s_*)\) | \(9A^2/(q_*s_*)\) |
| b | \(4D^2/(b_*q_*)+2(D+V_*)/q_*+K_b\) | \(3A/q_*+9DA/(b_*q_*)\) | \(5A^2/(b_*q_*)\) |
| t | \(3/(2\ell)+4D(D+V_*)/(q_*\ell)\) | \(M_*A/q_*+4A(2D+V_*)/(q_*\ell)\) | \(9A^2/(2q_*\ell)\) |

drift 坐标采用已证精确恒等式，直接给出
\[
E_\theta S_\mu^2=t/\sigma^2\le T/s_*^2, \tag{5}
\]
无需再为它使用宽松多项式包络。以上与父线独立提出的四行系数逐项一致；
特别核对了 barrier 的 \(3,9,5\) 系数以及 sigma/time 的 \(9,9/2\) 系数。

## 3. Brownian 最大值的有理矩上界

令 \(Z\sim N(0,1)\)。反射原理和 union bound 给出，对 \(x>0\)，
\[
P(B>x)\le
P(\sup W>x)+P(\inf W<-x)=4P(Z>x)=2P(|Z|>x).
\]
反射原理可由在第一次达到 x 之后翻转 Brownian 增量得到；翻转保持路径概率，
把最终 endpoint 低于 x 的穿越路径与高于 x 的路径配对。
对尾积分使用上述界，得到
\[
E B^j\le2E|Z|^j,\quad j>0.
\]
Gaussian 矩因此给出
\[
m_0=1,\quad m_1=8/5,\quad m_2=2,\quad m_3=16/5,\quad m_4=6
\]
作为 \(E B^j\) 的上界。奇数阶用
\(E|Z|=\sqrt{2/\pi}\)、\(E|Z|^3=2\sqrt{2/\pi}\)，以及
\(\pi>25/8\Rightarrow\sqrt{2/\pi}<4/5\)。

为避免把这个最后的比较交给浮点近似，checker 同时计算
\[
L=4\sum_{k=0}^{63}\frac{(-1)^k}{2k+1} >25/8.
\]
因为有限 geometric series 对 \(0<x<1\) 满足
\(\sum_{k=0}^{63}(-x^2)^k=(1-x^{128})/(1+x^2)<1/(1+x^2)\)，
积分即证明 \(L<\pi\)。文件中的 \(L>25/8\) 比较使用精确 Fraction。
不需要采样 Brownian 最大值或对密度做新积分。

记
\[
F_i=\alpha_i^2+2\alpha_i\beta_i m_1+
(\beta_i^2+2\alpha_i\gamma_i)m_2+
2\beta_i\gamma_i m_3+\gamma_i^2m_4,\qquad
B_K=\frac{T}{s_*^2}+\sum_{i\in\{v,\sigma,b,t\}}F_i. \tag{6}
\]
系数均非负，所以 \(E P_i(B)^2\le F_i\)。对任意向量 \(h\)，
\[
h^\top I(\theta)h=E_\theta(h^\top S)^2
\le\|h\|_2^2 E_\theta\|S\|_2^2
\le B_K\|h\|_2^2,\qquad \theta\in K. \tag{7}
\]
故 \(I(\theta)\preceq B_K I_5\) 在整个 \(K\) 一致成立。
这里没有假设 count 与 voltage 独立，也没有假设 \(B\) 与 score 独立。
采用的正是 pathwise envelope，随后再取期望。

## 4. 一个完整的精确有理数实例

采用固定 compact
\[
v\in[-.3,.3],\quad\mu\in[-1,1],\quad
\sigma\in[.6,.8],\quad b\in[.8,1],\quad t\in[.7,.9],\quad b-v\ge.5,
\]
以及 \(A=.8\)。代码通过 \(A^2\ge S_*^2T\) 的有理数比较检查 amplitude 条件。
这些界覆盖先前三个保存样本的参数，但证明对整个 compact 有效；
它没有使用样本最大特征值、置信区间或选取性统计验收。

用式 (6) 得到
\[
\boxed{B_K=\frac{136216256131}{777924}
\approx175102.267227904.} \tag{8}
\]
逐坐标二阶矩上界为：

| 坐标 | 精确上界 | 仅作显示的小数 |
|---|---:|---:|
| v | 1143068/567 | 2015.992945326279 |
| mu | 5/2 | 2.5 |
| sigma | 54981425/441 | 124674.43310657596 |
| b | 127535675/5292 | 24099.711829176114 |
| t | 4727761025/194481 | 24309.629346825655 |

这是保守的 spectral upper bound，预计远大于局部实际最大特征值。
保守性不影响正确性，亦不意味着该常数是最佳值。

### 条件式 Q24 物理参数误差例子

假设比较的两组五维**物理参数**以及连线均在上述 \(K\) 内，且每个坐标误差
至多 \(2^{-25}\)，即一个 Q24 quantum 的一半。于是
\[
\|\Delta\theta\|_2^2\le5\,2^{-50}.
\]
代入 Fisher/Hellinger/TV 定理，
\[
\mathrm{TV}(P_0,P_1)^2
\le\frac{681081280655}{3503458236522565730304},
\]
并由精确有理数的平方比较得到
\[
\boxed{\mathrm{TV}(P_0,P_1)\le
\frac{13942833}{10^{12}}=0.000013942833.} \tag{9}
\]
这个 sqrt 上包络由整数 isqrt 与向上增加一个最后十进制单位构造；
checker 以 Fraction 验证上包络的平方不小于目标有理数。
没有把 float sqrt 当作严格上界。

式 (9) 的前提是物理参数误差，而不是 feature 向量误差。
真实 encoder/Stem 的压缩、权重量化、clipping、非线性参数 map 和实现误差仍要先
转换成这里的五坐标误差合同；V4 的 feature half-ULP 不能自行完成这个转换。

对于有界 reward，仍须加入
\(\varepsilon=\|R_1-R_0\|_\infty\)，得到
\[
|\Delta C_\eta|\le\varepsilon+
\eta^{-1}\log\!\left(1+
\frac{13942833}{10^{12}}(e^{\eta D_R}-1)\right),\quad\eta>0,
\]
其中 \(D_R\) 是 reward 幅宽，不是上面 Brownian 包络中的 \(D\)。
\(\eta=0\) 时为 \(\varepsilon+D_R\,13942833/10^{12}\)。
即使只有 barrier 的 Q24 数值改变，也须通过 \(V=b-U\) 处理 payoff 变化；
若同一 reward 对 voltage 全域 \(L_V\)-Lipschitz，才可进一步使用
\(\varepsilon\le L_V\,2^{-25}\)。未验证的语义 reward 不自动拥有这些常数。

## 5. 冻结与执行记录

源 derive_compact_fisher_bound.py 在执行前冻结为
bcf3219acb55fe38ed77e0c6867d1db7d940c66a，
SHA256 feaad19d22a4995475c61af97e745dfa4d099038f53090a70129e246699ffe87。
代码只用 Python 标准库和 Fraction；初稿 906c9caf2ad3d7eed9501232aa2b13c42d4ff265
尚未执行即由增加 pi 有理数证书的当前版本替代。

实际代数计算约 0.00114 秒，输出 compact_fisher_bound.json：
blob 6085c7d7131605ff59223301c9ce510dad49e2da，
SHA256 8e31fbabfecd64cad3b81d8e5ee74e6c9738c5fddd221050d74c26da55b47063。
所有输入、系数、多项式平方、矩上界、最终有理数及 sqrt 比较都已保存。
新抽样、复用样本、density/score calls、quadrature、模型 forward 与训练更新均为零。

原密度/score 依据 reset_gap_law.py
1025ab7e0a86d3debfec16744fbcaca5a9070d0f；Fisher 路径和效用定理见
GAP_FISHER_ENCODER_BOUND_ZH.md（首版 2bf9fc50ee468211eb2691a90c08e4afc02d8f84）。

本补充闭合的是**指定 compact 上真实数值概率律的构造性 Fisher 上界**。
它不是 F64 kernel 执行误差包络，也不证明实际 encoder 已进入该 compact、
reward 合同已满足、Core 替换质量已改善或多模态 OOD 支持缺口已修复。
