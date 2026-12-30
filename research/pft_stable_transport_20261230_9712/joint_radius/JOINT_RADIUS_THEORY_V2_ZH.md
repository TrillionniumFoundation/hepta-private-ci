# 同时编辑 head 与 body 的必要半径

## 1. 完整存储系数的实数对象

固定捕获特征，考虑
\[
f(h)=(w_0+\delta w)^\top\phi((W_0+\Delta W)h+b')+c'.
\]
\(W_0,w_0\) 包括原基座与 LoRA 的精确实数合并。允许完整 body 与 head 任意联合变化；共享 bias \(b',c'\) 甚至可以任意改动。前置 encoder/LayerNorm 特征保持固定。GELU 的全局 Lipschitz 常数采用此前验证的 \(L=113/100\)。本稿只复用已有精确范数 witness，不重跑模型、生成候选或重复1536次 GELU 求值。[原必要方向界](../fullbody_necessary_bounds/FULLBODY_MARGIN_NECESSARY_BOUNDS_ZH.md)

## 2. 联合代价关系

对 target/competitor 特征差 \(d=h_t-h_j\)，写
\[
w=\|w_0\|_2,\quad B=\|W_0\|_F,\quad
q=\|W_0d\|_2,\quad d_0=\|d\|_2.
\]
若 \(r_h=\|\delta w\|_2\)、\(r_b=\|\Delta W\|_F\)，任何正 margin \(m\) 都必须满足
\[
\boxed{m\le L(w+r_h)(q+d_0r_b).}
\]
证明：两个 preactivation 之差为 \((W_0+\Delta W)d\)，共享 bias 抵消；依次应用 Cauchy–Schwarz、GELU 全局 Lipschitz 性及 \(\|\Delta Wd\|\le r_bd_0\)。样本相关 offset 或上游特征改变不属于此对象。

下述相对半径要求 \(w>0,B>0\)；条件 body 代价曲线还要求 \(d_0>0\)。若特征相同，即 \(d_0=0\)，固定确定性共享 scorer 无法产生正 margin。

相对块半径为 \(x=r_h/w\)、\(y=r_b/B\)。令 \(A=Lwq\)、\(C=LwBd_0\)，则
\[
m\le(1+x)(A+Cy)=A+Ax+Cy+Cxy.
\]

## 3. 三种预算分别给界

**每个块均不超过 r。** 若 \(x,y\le r\)，则
\[
m-A\le Cr^2+(A+C)r.
\]
当 \(m>A\) 时右侧正根是共同盒半径的必要下界。它不是未经归一化的全模型 Frobenius 半径。

**相对块的欧氏预算。** 若 \(\rho^2=x^2+y^2\)，由 Cauchy–Schwarz 和 \(xy\le\rho^2/2\)，
\[
m-A\le\sqrt{A^2+C^2}\rho+\tfrac12C\rho^2.
\]
这是按两个原块范数预先归一化的度量。

**物理块的欧氏预算。** 若 \(R^2=r_h^2+r_b^2\)，同理
\[
m-A\le L\sqrt{q^2+w^2d_0^2}\,R+\tfrac12Ld_0R^2.
\]
三个式子对应不同预算，不把最有利的一个事后改名为另一个预算。

**head 与 body 的必要代价曲线。** 固定 head 相对上限 \(x\ge0\) 时，
\[
y\ge\frac{[m/(Lw(1+x))-q]_+}{Bd_0}.
\]
这量化放开 head 后 body 必要成本如何下降；不是存在性、充分条件或真实最优曲线。

## 4. 严格数值方向

\(w,B,q,d_0\) 使用旧 witness 的有理上界，\(m\) 使用有理下界，故上式系数保持保守。设增益下界 \(g=[m-A]_+\)，用
\[
r_{\rm low}=\frac{2g}{b+\overline{\sqrt{b^2+4ag}}}
\]
保持向下舍入；\(a=0\) 时用 \(g/b\)。程序用整数平方根给根号包围，并核对 \(ar_{\rm low}^2+br_{\rm low}\le g\)。完整有理结果保留；普通浮点显示值不作包围依据。

旧 witness SHA256 为 `ff2aeaea248a7fdd30576efd758d1d82f6da72749cab97eb7a54d3e9d3dd1f80`，来自原固定36对中最小特征距离 pair。本次只复核已有范数平方及其包围，不选择新 pair 或读取新模型样本。

概率至少0.9 对每个 competitor 必须有 \(m\ge\log9\)；精确0.9、其余六项各1/60才要求 \(m=\log54\)。用正项 arctanh 级数及几何尾界核对两个对数包围。极小正排序 margin 另列，允许得到零下界；不会把高置信目标的必要成本套用到任意 argmax。

## 5. 实际范围

界约束完整存储系数的指定实数图，与旧 anchored 四行代理的预算研究是不同对象。原生 F32 margin 需额外的运算误差包围才能转换为相同实数 margin，目前不作这一转换。上游特征、动态路由、样本相关 bias 和更多层联合改动可越出固定对象。

成功的联合构造可以与这些必要界比较，但仅凭成功不能证明接近最优、具有未见质量或优于同质量训练。
