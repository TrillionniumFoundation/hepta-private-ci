# 固定 R19 reset Poisson 缓存稿：独立理论审阅

## 结论与固定身份

已全文读取原 001：Git blob **afef95ab7f45547f058d0cc0148e3c077a23f5c6**，20,826 B，SHA256 **4d8f90bbda07ee4cef2be7c25a462495f514324f36930b5c4648e5299492f517**。

发现第 5 节一处必须修正的符号碰撞并立即报告；作者随后另存 002：Git blob **a6d71918391215d3a7203f9c420e36466aa68057**，21,631 B，SHA256 **0903616e7533a7235b11749604627d51f35fbf57d23705681f88515777b028b9**。已读取、核对该增量。

**002 已修正该实质问题；其余主要等式与误差常数，在所声明条件下成立。** 仍须保留完整中心求值的舍入边界，不能只涵盖最后一次除法/加法。该项是实现合同澄清，不否定精确代数定理。

本审阅为 0 新科学执行、0 factory、0 native、0 模型、0 owner 写入、0 ref 更新。没有修改原稿或四状态冻结源。四状态六组结果只归其原协议；本稿的缓存、近似解及区间程序没有因此取得新执行资格。

## 1. 原 001 的 c 碰撞与 002 修复

第 2 节已经定义 \(c=\pi_0u\)，但原第 5 节写

\[
F_f(a)=\frac{s}{\gamma}[P(a)+(1-e^{-ca})S(a)].
\]

这里沿用了原 R19 的 \(c=a_-+a_+=\gamma/D\)，与本稿已有定义不同。直接依正文实现会改变 Green 核系数，不能只当排版问题。实际保存的四状态原件也区分两者：其 γ/D=3，而原 RESULT 的 anchor.pi_u=2023/6564。这里只引用既有记录，没有新增计算。

002 把指数显式改为 \(-(a_-+a_+)a\)，并明确

\[
\gamma=\sqrt{\beta^2+4Dqs},\quad
a_-=(\gamma-\beta)/(2D),\quad
a_+=(\gamma+\beta)/(2D),
\]

\[
E(\rho,\Delta)=\frac{1-e^{-\rho\Delta}}{\rho},\quad
C(l,t)=E(a_-,t-l)
-e^{-a_-(t-l)-(a_-+a_+)l}E(a_+,t-l).
\]

这些定义与 R19 的正扫描一致。c 始终保留为 π₀u。原 001 和原失败审阅结论应保留，不把 002 的修正追记为 001 从未有问题。

## 2. 全位置标量读出与共同分母

固定共同有限基底、物理参数、节点及奖励，令

\[
Q_a=Q_0+uv_a^\top,\quad v_a^\top1=0,\quad u_i>0.
\]

对基线 Poisson 方程

\[
(I-Q_0)\phi=r-\eta_01,\qquad
(I-Q_0)\psi=u-c1,
\]

新平稳性直接给

\[
\pi_ar-\eta_0=(\pi_au)v_a^\top\phi,\qquad
\pi_au-c=(\pi_au)v_a^\top\psi.
\]

故

\[
d_a=1-v_a^\top\psi=\frac{c}{\pi_au}>0,\qquad
\eta_a=\eta_0+\frac{c\,v_a^\top\phi}{d_a}.
\]

由于 πₐ 是概率行，\(u_{\min}\le\pi_au\le u_{\max}\)，正文的 \(c/u_{\max}\le d_a\le c/u_{\min}\) 正确。

有限不可约基线的 Poisson 代数解在零均值规范下唯一，有周期也不破坏该代数事实；级数构造则另外需要收缩。正文将两者分开，处理正确。K 个固定奖励共用 ψ、c 和分母，但各自需要 φ_k；超出缓存奖励张成空间的新目标仍有新工作。

这些式子不要求各个 vₐ 共线，反而不能据共同 u 把全位置优化化成一个固定方向的二次问题。正文保留了该限制，也没有把固定有限链的每步平稳读出冒充固定 T 或物理每秒速率。

## 3. R19 的共同自由核和混合证书

完整活动自由项 qF+qLG、已有年龄自由项 qH 均保留，确有

\[
Q_a=W+uw_a^\top,\quad W\ge0,\quad W1=1-u,\quad w_a^\top1=1.
\]

其中 \(w_a^\top f=q\mathcal r_a(\Pi f)\)，故 \(v_a=w_a-w_0\)。质量来自原完整 resolvent，不是修补最后一项。

令 δ=min u_i>0。δ<1 时，\(Q_a=\delta1w_a^\top+(1-\delta)\widetilde Q_a\)，其中后者行随机；L1 零和行及 span 列的收缩系数因而至多 1−δ。δ=1 为全部行相同的情形。一般 minorization 保证唯一平稳概率和收缩，未必单独保证所有状态不可约；若需要不可约性，可另用 R19 非退化读出格的严格正性。正文实际需要的收缩结论不受此区别影响。

W 的非负几何级数给

\[
N=(I-W)^{-1}\ge0,\qquad
1/u_{\max}\le(N1)_i\le1/u_{\min}.
\]

由平稳方程与归一化，

\[
\pi_a=\frac{w_a^\top N}{w_a^\top N1},\qquad
\eta_a=\frac{w_a^\top Nr}{w_a^\top N1}.
\]

ratio 变体正确，但它是另一个需独立冻结实现与误差合同的算法，不能在一次失败后无记录换用。固定节点族的共同 δ 不能跨网格、q/h 或源模型变化借用。

## 4. 近似平稳解和基线误差没有遗漏交叉项

要求 hatπ 是真正归一非负的概率行，Q₀ 与编码 Qhat 都是所声明的精确 Markov 矩阵。若行 L1 模型误差上界为 e_Q，编码残差及其实际计算误差上界为 rho，则真残差至多 rho+e_Q。对 e=hatπ−π₀，

\[
e=eQ_0-(\widehat\pi Q_0-\widehat\pi),\qquad e1=0.
\]

利用收缩移项，得到正文

\[
\|\widehat\pi-\pi_0\|_1
\le\epsilon_\pi=\min\{2,(\widehat\rho+e_Q)/\delta_L\}.
\]

对目标可直接分解

\[
\pi_0r-\widehat\pi\widehat r
=\pi_0(r-\widehat r)+(\pi_0-\widehat\pi)\widehat r.
\]

第一项由概率行给 εr，第二项由零和误差给
span(hat r) επ/2，所以

\[
|\eta_0-\widehat\eta_0|
\le\epsilon_r+\tfrac12\operatorname{span}(\widehat r)\epsilon_\pi
+\epsilon_{\rm dot,\eta}.
\]

u、c 同理。**不必再加 επεr 或 επεu**：输入误差放在真概率行上，平稳误差作用于编码向量。实现字段应把该右端记录为有效上界或直接写绝对误差不等式，不能把“上界 ≤ 右端”误读为可任取更小值。

## 5. Poisson span 残差的常数与规范

令 eφ=φ−hatφ。真残差减去编码残差后，差是

\[
(r-\widehat r)
-(\eta_0-\widehat\eta_0)1
+(Q_0-\widehat Q_0)\widehat\phi.
\]

η 的误差是常数向量，故在 span 中消失。ψ 的 c 误差同理；这不免除最终绝对读出的 εη、εc，正文最后确实重新计入。

两矩阵行和为 1，逐行减去 hatφ 最大最小值的中点给

\[
|[(Q_0-\widehat Q_0)\widehat\phi]_i|
\le\frac{e_Q}{2}\operatorname{span}(\widehat\phi).
\]

两个极值相减才得到

\[
\operatorname{span}[(Q_0-\widehat Q_0)\widehat\phi]
\le e_Q\operatorname{span}(\widehat\phi).
\]

因此正文没有少一个 2。输入误差、实际残差保存误差各自从 sup 范数转 span 需要 2，正文均保留。

由 eφ=Q₀eφ+g，

\[
\delta_L\operatorname{span}(e_\phi)\le\operatorname{span}(g).
\]

故 Sφ、Sψ 的所有项和系数正确，且不需要保存向量恰好零均值。若编码算子不是精确行随机，减中点的改进不能套用；正文已经声明需要别的有效界或拒绝，而非以浮点全 1 测试冒充线性质量证明。

## 6. A/B 泛函区间与显式 v 误差

J 必须包围同一真实源的两处完整泛函作用于保存向量之差，并包括物理系数、缓存、分母及实际运算误差。因为 v=wₐ−w₀ 零和且 L1≤2，

\[
|v^\top(\phi-\widehat\phi)|
\le\tfrac12\|v\|_1\operatorname{span}(\phi-\widehat\phi)
\le S_\phi.
\]

J±Sφ 和 Jψ±Sψ 因此正确。两个源查询不需要统计独立；区间只需覆盖同一真实对象，不能改变参数身份。

若显式形成 hatv，分解

\[
v^\top\phi-\widehat v^\top\widehat\phi
=v^\top(\phi-\widehat\phi)+(v-\widehat v)^\top\widehat\phi
\]

解释正文的全部项。第一项利用真 v 的零和与
\(\|v\|_1\le\|\widehat v\|_1+\epsilon_v\)；第二项只有在 hatv 也零和时才能用 εv span(hatφ)/2。正文保留该条件，否则改用 εv||hatφ||∞，正确。εv 与 Sφ 的交叉量已包含在第一项，没有遗漏。

## 7. 分母和最终分式误差

E₀+C A/D 的区间运算允许 A 跨零，不能默认奖励非负。结构性 C/u 分母界只有在其来源和端点均已验证时才可用于求交；空交集拒绝。正文没有允许任意把含零区间截为正数。

中心式的精确代数分解是

\[
\frac{cA}{d}-\frac{\widehat c\widehat A}{\widehat d}
=\frac{cA-\widehat c\widehat A}{d}
+\widehat c\widehat A\left(\frac1d-\frac1{\widehat d}\right).
\]

分子界
\(|\widehat c|\epsilon_A+|\widehat A|\epsilon_c+\epsilon_c\epsilon_A\)
和倒数界
\(\epsilon_B/(d_L\widehat d)\)
均正确，前提是 \(d_L=\widehat d-\epsilon_B>0\)。不需要误差相互独立。

**实现合同澄清：** 这是假定中心 \(\widehat d=1-\widehat B\) 和中心乘积等按精确代数解释的界。实际求值可能包括分母减法、分子乘法、除法和最终加法。除非某步已证明精确或其误差已吸收到输入界，所有步骤都要计入最终求值误差。第 6 节总体条件可覆盖这些要求，但第 8.1 节“最终除法/加法”措辞不应成为忽略乘法或分母减法误差的理由。

相对同一个真基线的保持/改善可以直接对 C A/D 作界，免去同一 η₀ 的重复误差。若基线、任务、编码身份或外部成本不同，就不能借用这个消去。

## 8. 成本、缓存身份与审阅结论

成本表正确区分了基线平稳/K+1 系统、转置行作用、残差证书、特殊函数、严格包围、位复杂度、候选选择与安装权限。已有合格共同源、P/S/G 缓存和固定目标基底时，单位置 O(log N+K) 的算术口径成立；这不是全部预处理或全部训练的线性成本。

物理参数、网格、readout、generation 或实际算术合同改变时，需要失效和重新取得对应证书。整个缓存接口尚未实现，不能把理论中的可计算登记成已上线。固定 T、连续状态误差、真实任务效用、owner 权限和全模型训练仍是独立问题。

已用原字符串分段核对 001→002：第 1–4 节原字节相同；第 5.1 节至文末原字节相同。变化限标题/开头修正记录与第 5 节物理衰减公式，新增定义已逐式核对。

最终结论：

- 原 001 第 5 节的 c 混用是必须修正的真实问题；原稿和本审阅记录保留。
- 002 对该问题的最小修复正确，其他 Poisson、renewal、Dobrushin、span 和分式误差公式没有发现漏项或错误常数。
- 近似 η/c 在 span 中消失合法，绝对最终目标的基线误差已计入；不应再机械加入不必要的 επεr 交叉项。
- 若后续实现，必须明确最终表达式所有实际算术步骤的舍入；该提醒不构成新运行资格。
- 本结论仍是纯理论独立审阅。没有新增数据、控制、时间测量、native 或采用，不能借原四状态结果扩大范围。

## 9. 固定来源与保存方式

本次使用的原理论公式来自 R19 blob 25a0e409b27d01750916501f776e905643a69628、reset 桥接 blob 29e4794efe45c4107e3f7e1716758242b8642fbd，固定源提交 8774b736d7b4a78eee98dd594f6e3f24c14e17d9。Poisson 稿 001/002 身份列于开头。

所引用的四状态已有数值出自原 RESULT blob 5ffb8c87f7e5f0a566ded160856c96d8e5eae3ff；本审阅没有求值或重新生成该结果。其独立 postrun 验收另存 e4b8642d92e89f37dda5ed8cdd3c04beda41228c。

执行器 offline 时，本审阅保存于 functions store 和不可变私仓 Git blob，待根代理恢复后统一落盘/Library；没有声称新本地副本已写入，也没有绕过离线状态或重启未知任务。
