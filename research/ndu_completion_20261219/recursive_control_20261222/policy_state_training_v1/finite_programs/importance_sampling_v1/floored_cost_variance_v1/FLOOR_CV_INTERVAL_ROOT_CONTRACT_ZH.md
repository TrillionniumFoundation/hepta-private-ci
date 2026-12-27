# 带探索下限 CV 最优分布的区间求根接口

## 1. 状态与数学前件

这是专用求根器的源码前合同与推导，尚未实现或执行新的迭代。沿用完整全局证明的有限输入前件：
\(A_i\ge0\) 且非全零，\(c_i>0\)，\(l_i>0\)，\(L=\sum l_i<1\)，
\(0\le M\le(\sum_i\sqrt{A_i})^2\)。

系数在一次求根期间固定。本文讨论精确有理系数下，平方根和求根产生的数值包围；不把它与统计估计得到的系数置信区间混为一谈。

记

\[
r_i(\alpha,\beta)=\max\{l_i,\sqrt{A_i/(\alpha+\beta c_i)}\},
\qquad F(\alpha,\beta)=\sum_i r_i(\alpha,\beta).
\]

对 \(0\le\beta\le\beta_{\max}\)，存在唯一 \(\alpha(\beta)\ge M\)
使 \(F=1\)，其中 \(F(M,\beta_{\max})=1\)。定义

\[
H(\beta)=S(r(\alpha(\beta),\beta))-M-\beta C(r(\alpha(\beta),\beta)).
\]

完整证明已给出唯一根 \(\beta_*\)，以及

\[
-c_{\max}\Delta\beta\le\Delta H\le-c_{\min}\Delta\beta,\qquad
-c_{\max}\Delta\beta\le\Delta\alpha\le-c_{\min}\Delta\beta.
\]

数学来源：FLOORED_COST_VARIANCE_GLOBAL_OPTIMUM_ZH.md，
blob 96826026bfd81c7d664fd7893b38643d04d3d945，
19966 B / SHA256 1d8bd1e9b70e8b253140d41d5d1d63bd343c4e63e35f15679a507e685544c765。
有限 238 断言 fixture 属于另外的实际记录，不是本求根器已经执行的证据。

## 2. 内层残差直接传到外层

固定合法 \(\beta\)。令 \(\alpha_\beta=\alpha(\beta)\) 为真实内层根，\(\widetilde\alpha\) 为实际评价点，已证二者在有限区间
\([a,b]\subseteq[M,\infty)\) 中。所有实际评价点的分母严格正。
定义未归一化评价函数

\[
h(\alpha,\beta)=\sum_i A_i/r_i(\alpha,\beta)-M
              -\beta\sum_i c_i r_i(\alpha,\beta).
\]

在自由集合 \(\mathcal I=\{i:r_i>l_i\}\) 上令
\(w_i=r_i/(\alpha+\beta c_i)\)。固定 \(\beta\)，几乎处处有

\[
F_\alpha=-\tfrac12\sum_{\mathcal I}w_i,\qquad
S_\alpha=\tfrac12\sum_{\mathcal I}r_i,\qquad
h_\alpha=\tfrac12\sum_{\mathcal I}(\alpha+2\beta c_i)w_i.
\]

于是

\[
(a+2\beta c_{\min})(-F_\alpha)
\le h_\alpha\le(b+2\beta c_{\max})(-F_\alpha).
\]

跨活动集变化积分仍成立；全处于 floor 的平段上两种导数同时为零。由 \(F(\alpha_\beta,\beta)=1\)，存在

\[
k\in[a+2\beta c_{\min},\,b+2\beta c_{\max}]
\]

满足精确关系

\[
\boxed{H(\beta)
=h(\widetilde\alpha,\beta)
+k\big(F(\widetilde\alpha,\beta)-1\big).} \tag{1}
\]

它不是泰勒截断。若残差非零，\(k\) 是沿实际积分区间的加权平均系数；残差为零时公式直接给出等值。因此

\[
|H-h(\widetilde\alpha,\beta)|
\le(b+2\beta c_{\max})|F(\widetilde\alpha,\beta)-1|. \tag{2}
\]

这里不需要先除以一个可能很小的 \(F_\alpha\) 下界来估计内层根距离，也不假设活动集固定。若 \(M=\beta=0\)，不数值评价 \(\alpha=0\) 的零分母；只在实际正评价点与真实正根之间积分，形式下界 \(a=0\) 仍可用于系数范围。

## 3. 真实符号与根区间

同一次向外计算若给出

\[
F(\widetilde\alpha,\beta)\in[\underline F,\overline F],
\qquad h(\widetilde\alpha,\beta)\in[\underline h,\overline h],
\]

则

\[
\boxed{
[H]=[\underline h,\overline h]
+[a+2\beta c_{\min},\,b+2\beta c_{\max}]
 ([\underline F,\overline F]-1)
} \tag{3}
\]

包含真实 \(H(\beta)\)。两个评价量相关不会破坏包含关系；丢掉相关性只能扩大本区间。乘法必须按完整区间规则处理残差正负。

仅当 \(\inf[H]>0\) 时，可确认探测点在根左侧；仅当
\(\sup[H]<0\) 时，可确认在根右侧。含零不能按中点决定方向，也不证明真实值为零。

即使含零，全局斜率界仍给出

\[
\boxed{\beta_*\in
\beta+[H]/[c_{\min},c_{\max}].} \tag{4}
\]

将 (4) 与已有根区间和非负域相交。正分母区间的除法应保留所有端点组合，不能一律同除 \(c_{\min}\) 或 \(c_{\max}\)。若真实根恰在探测点，只需降低区间宽度即可包围它，不必无限等待严格符号。

从同一个合法探测点、其内层包围 \([a,b]\) 及外层根包围
\([B_l,B_u]\)，还可得到最终最优参数

\[
\alpha_*:=\alpha(\beta_*)\in
[a,b]-[c_{\min},c_{\max}]([B_l,B_u]-\beta). \tag{5}
\]

再与已证 \([M,\alpha_{\rm hi}]\) 相交。式 (5) 来源于
\(\alpha\) 的全局割线界，不要求根区间跨越的活动集保持不变。

## 4. 合法域和内层括号不能省略

取向外上界

\[
S_+\ge\sum_i\sqrt{A_i},\quad
B_+\ge\sum_i\sqrt{A_i/c_i},\qquad S_+,B_+>0,
\]
\[
\alpha_{\rm hi}=(S_+/(1-L))^2,\qquad
\beta_{\rm hi}=(B_+/(1-L))^2.
\]

由严格正下限与至少一个正 \(A_i\)，有
\(F(\alpha_{\rm hi},\beta)<1\) 对所有 \(\beta\ge0\) 成立，且
\(F(M,\beta_{\rm hi})<1\)。故这些是有限的有效上括号。

求根器必须分别维护：
一是 \(\beta_{\max}\) 的包围，二是真正最优根 \(\beta_*\) 的包围。
两者不是同一个根。当试探 \(\beta\) 处已证 \(F(M,\beta)<1\)，
它在内层合法域之外，因此是 \(\beta_*\) 的有效上界；不得在此强行寻找 \(\alpha\ge M\) 的归一化根。

当已证 \(F(M,\beta)>1\)，内层根存在且大于 \(M\)，可以以
\([M,\alpha_{\rm hi}]\) 为初始括号。若 \(F(M,\beta)=1\) 被精确证明，内层根就是 \(M\)。
如果区间评价暂时跨过 1，必须提高有界精度或保留域判定未决；不能把区间中点当成合法性结论。

内层每次试探点 \(t\)：
若 \(\inf[F(t,\beta)]>1\)，把下端更新为 \(t\)；
若 \(\sup[F(t,\beta)]<1\)，把上端更新为 \(t\)；
否则保留括号，并提高有界平方根精度或使用 (3)–(4)。
一旦已有合法内层括号，不必让内层误差先达到固定的极小值才检查外层。

对 \(\beta_{\max}\) 邻近的域判定，可先保留其窄包围
\([D_l,D_u]\)。若外层最优根括号已完全位于这段窄尾部，直接以该宽度终止；否则在已证合法的 \(D_l\) 处评价 \(H\)，或进一步收紧域包围。仍未达到预设精度而工作帽耗尽时返回有效未决区间，不以“数学无解”结案。

当 \(M=\beta=0\) 时，只把 \(F(0,0)=+\infty\) 作为已证的形式端点；实际平方根计算始于正 \(t\)。零方差使
\(\beta_{\max}=0\) 的情况按全局证明的单点条件处理，不能要求不存在的严格正外层括号。

## 5. 平方根和函数评价的向外实现

对非负有理数 \(x=N/D\) 及预先限定的整数精度 \(p\)，计算

\[
m=\left\lfloor N2^{2p}/D\right\rfloor,\qquad k=\lfloor\sqrt m\rfloor.
\]

则

\[
k/2^p\le\sqrt x<(k+1)/2^p.
\]

若精确检测到 \(k^2D=N2^{2p}\)，两端可合为 \(k/2^p\)。零输入直接返回零。以上全部是整数操作，不依赖浮点 sqrt 的舍入方向。

整数平方根可用有固定步数上界的二分实现；在位宽为 \(B\) 的整数上，初始整数区间可取
\([0,2^{\lceil B/2\rceil}]\)。若中途触及总工作帽，仍保留当前上下整数界，不用未完成的近似值伪造精确 floor。

平方根输入的移位暂存需至多原分子位宽加 \(2p\) 位。专用实现必须单独声明这条位宽预算；旧有限有理 fixture 的 257-bit 临时帽不能自动覆盖任意新增精度。

对实际试探 \((\widetilde\alpha,\beta)\)，将平方根包围取 floor 的最大值，得到每个未归一化 \(r_i\) 的区间。再计算 \(F\)。因
\(A_i/r-\beta c_ir\) 在 \(r>0\) 上单调不增，可用相同区间的上端给 \(h\) 的下端、下端给上端，最后减 \(M\)。即使不利用这种相关结构，普通向外运算也有效，但区间可能更宽。

所有 \(A_i=0\) 的坐标直接为 \(l_i\)，无零除。系数域
\(M\le(\sum\sqrt{A_i})^2\) 必须得到精确确认、有效区间确认或可核来源证明；边界尚未判定时保留输入域未决，不能带着未证的前件宣称全局最优。

## 6. 最优根分量包围与零下端分母

设最终根参数盒给出 \([\alpha_*]\)、\([\beta_*]\)。直接形成
\(d_i=\alpha_*+\beta_*c_i\) 的区间时，下端可能为零。
对于 \(A_i>0\)，由最终分布归一化与全部 floor，

\[
r_i\le u_i:=1-\sum_{j\ne i}l_j,\qquad
r_i\ge\sqrt{A_i/d_i},
\]

所以

\[
d_i\ge A_i/u_i^2>0. \tag{6}
\]

可用 (6) 抬高根参数分母的下界。随后对平方根向外包围，并与
\([l_i,u_i]\) 相交；取最大值时上下端都必须包含 floor。
\(A_i=0\) 直接设 \([\underline r_i,\overline r_i]=[l_i,l_i]\)。

这一收紧只用于已证的归一化根及其参数盒。不能把 \(u_i\) 当作任意未归一化试探点的上限，进而截断 \(F\) 或 \(h\) 的真实评价；那会换掉内层方程。若相交出现空区间，或已算出的
\(\sum\underline r_i>1\)、\(\sum\overline r_i<1\)，应报告包围不一致，不得用任意归一化修补错误的证明链。

## 7. 精确输出可行分布

假设有效根分量包围满足

\[
l_i\le\underline r_i\le r_i\le\overline r_i,\qquad
\sum_i\underline r_i\le1\le\sum_i\overline r_i.
\]

令

\[
\rho=1-\sum_i\underline r_i,\qquad
W=\sum_i(\overline r_i-\underline r_i).
\]

若 \(W>0\)，取

\[
\boxed{
q_i=\underline r_i+
\frac{\rho}{W}(\overline r_i-\underline r_i).
} \tag{7}
\]

因为 \(0\le\rho\le W\)，它逐坐标仍在包围内，同时
\(q_i\ge l_i\)、\(\sum_iq_i=1\)。若 \(W=0\)，有效包围迫使
\(\rho=0\)，直接取 \(q_i=\underline r_i\)。有理输入与有理平方根端点使 (7) 可完全精确地输出。

可一开始就以全局区间 \([l_i,u_i]\) 构造已知可行分布；它等于
\(l_i+(1-L)/n\)。因此后续求根耗尽时仍可保留一个真实可行候选，而不是把未决填成虚假的零目标。

最终输出后再次按实际有理 \(q\) 检查 floor 和概率和，并直接计算

\[
\Gamma(q)=\left(\sum_i c_iq_i\right)
          \left(\sum_i A_i/q_i-M\right).
\]

这是可行上界，不能把它与理想最优根的值混写。若部署再量化或采用另一随机采样表示，需重新核对实际概率；此处并不自动证明任何新的采样实现忠实执行了该有理分布。

## 8. 边界根的零残差也可包围

为了避免 \(\beta_{\max}\) 的试探点恰好命中根而无法获得严格符号，令
\(G(\beta)=F(M,\beta)\)。已知真实边界根与试探点都在
\([D_l,D_u]\) 中，且计算得到
\(|G(\widetilde\beta)-1|\le\varepsilon<1-L\)。设

\[
D_{\max}=M+D_uc_{\max}>0,\qquad
\kappa=\frac{c_{\min}(1-L-\varepsilon)}{2D_{\max}}>0.
\]

在试探点与根之间，\(G\) 单调，故 \(G\ge1-\varepsilon\)。
自由坐标总质量至少为 \(G-L\)，并且

\[
-G'(\beta)
=\tfrac12\sum_{\rm free}
\frac{c_i r_i}{M+\beta c_i}
\ge\kappa
\]

几乎处处成立。因此

\[
|\widetilde\beta-\beta_{\max}|\le\varepsilon/\kappa. \tag{8}
\]

将此区间与原边界括号相交即可，不要求严格符号。若
\(\varepsilon\ge1-L\)，不能使用该正下界；继续有界精度或普通符号括号更新。
公式只在实际分母为正的点评价；\(M=0,\beta=0\) 的形式无穷端点仍不做除法。

## 9. 最优值下界与实际候选上界

从有效根分量包围可计算

\[
\underline C=\max(c_{\min},\sum_i c_i\underline r_i),\qquad
\overline C=\min(c_{\max},\sum_i c_i\overline r_i),
\]
\[
\underline S=\sum_i A_i/\overline r_i,\qquad
\overline S=\sum_i A_i/\underline r_i.
\]

由于真实根满足 \(\Gamma_*=\beta_*C_*^2\) 且 \(S_*-M\ge0\)，有效下界为

\[
\boxed{
\mathrm{LB}=
\max\{0,\ B_l\underline C^2,\
\underline C\max(0,\underline S-M)\}.
} \tag{9}
\]

对第 7 节实际输出的可行 \(q\)，令
\(\mathrm{UB}=\Gamma(q)\)。则

\[
\mathrm{LB}\le\Gamma_*\le\Gamma(q),\qquad
0\le\Gamma(q)-\Gamma_*\le\mathrm{UB}-\mathrm{LB}. \tag{10}
\]

可保留历次最大的有效 LB 和最小的已完成候选值 UB；每个 UB 都要连着真实候选 q。不得把某个理想根盒的较小上界伪装为另一个导出候选的值。若使用更紧的纯数学最优值上界，应另列字段，候选差距仍用 \(\Gamma(q)-\mathrm{LB}\)。

## 10. 有限计费与返回合同

实现前必须冻结最大坐标数、输入/约分后位宽、平方根移位位宽、每个数值点精度上限、全局有理操作/GCD/整数平方根步数帽、边界根和最优根的外层步数帽、每个外层点的内层评价帽。本文没有选择或运行任何未知迭代预算。

若坐标上限为 N，每点最多 P 次精度评价，边界根最多 D 次评价，最优外层最多 O 次，每个内层最多 I 次，则包括两组初始化平方根、每次外层域检查和最终分量包围的一个保守平方根调用上界为

\[
N P\,[3+D+O(I+1)].
\]

这个公式只有在实现确实按这些位置计费并禁止额外隐藏重试时才成立；应由统一计数器记录实际调用。整数平方根内部步数、移位位宽、GCD 与序列化不应混称已被单一“迭代次数”覆盖。

停止条件应预先指定：根区间宽度、实际候选的
\(\mathrm{UB}-\mathrm{LB}\)，或二者同时满足。区间中点不是精确最优值。
对合法外层中点，若 H 包围宽度已小于
\(c_{\min}\) 乘当前根区间宽度的一半，则严格符号给普通二分收缩；
含零时 (4) 也可给相应的半宽收缩。边界域使用第 4、8 节另行维护。
这说明误差需求可以随外层区间缩小，不必每轮过度求解内层。

返回至少包括：

- 精确输入身份、已确认的输入域前件及全部固定帽；
- 边界根、最优根、最优 alpha 和分量包围；
- 每次实际 F/h 包围、归一化残差传输系数及 H 包围；
- 根区间更新所用的严格符号或有效残差包含式；
- 实际有理 q、floor/mass 检查、真实 Gamma(q)、LB 和候选差距上界；
- 实际计数、已完成前缀、终止原因。

输入域尚未证实、内层符号未决、算术位宽耗尽、工作帽耗尽和确定的输入无效必须分开。耗尽时保留已经算出的有效区间、下界和带值的可行候选；不能清掉前缀或改写为数学不可行。若连最初候选值都未计算完成，保留其未知字段，不填 0。

本合同只针对固定系数的有限采样分布问题。概率执行、完整程序相容性、真实风险预算、系数统计误差和随机停时成本均不由本求根过程自动解决。下一实现应先冻结可读源码与具体预算，再做独立审阅及一次有界实际执行。
