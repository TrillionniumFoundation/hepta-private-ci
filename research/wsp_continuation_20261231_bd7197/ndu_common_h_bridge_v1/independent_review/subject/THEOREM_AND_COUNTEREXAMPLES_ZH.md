# moment-NDU 与共同隐式节点 H 的严格桥接

## 0. 来源、对象与范围

固定参考为 private-ci commit a6131f1d00a6821f4faf4bdaf6f4c6ea9832a3a4 下
research/ndu_portfolio_continuation_20261229/marked_event_cost_closure_20270101/THEORY_ZH.md
（blob 0741c6513723357d72c31c9e3b9fcc37a1a69acf，以下称 S1）。
S1 §1 已给 H 的唯一逆和下斜率 Lipschitz 界；§2 的实际数学对象是
H^{-1}[Phi(Y)-h c]，事件费用属于 Y 的联合 law，确定运行费在求逆前扣除。
S1 的 Phi 是下式 Delta=1 的未缩放族。本文不改变其原实现或已存结果。

本文新增共同 H 下的双侧 gap 转换、robust-inf 交换、单位共轭和优化费用位置接口，
并给出不能转移驻点与费用优化的解析反例。全部为实数数学，无数值/模型/Core/VM/native 运行；
没有假定真实金融 payoff、law、费用或机器舍入已经绑定。

固定 beta>=0、Delta>0、h>=0、rho>lambda>=0。对共同概率空间上的 g in L2 定义
\[
 J_{\beta,\Delta}(g)=E g-\beta\Delta
 \left(\sqrt{1+\operatorname{Var}(g)/\Delta}-1\right).
\]
记
\[
 H(u)=(1+h\rho)u+h\lambda\log\cosh u,\quad
 K=H^{-1},\quad d_\pm=1+h(\rho\pm\lambda).
\]
本文的 dH/du 表示导数；单位变换后的函数另写 \widetilde H，避免与导数混淆。
所有 paired 比较中的 H 必须相同。若 H 随 law、候选或优化参数变化，下列同一函数结论不能直接套用。

## 1. H、K 的完整全实数性质

直接微分：
\[
 H'(u)=1+h\rho+h\lambda\tanh u,\qquad
 H''(u)=h\lambda\operatorname{sech}^2u\ge0.
\]
因此 0<d_-<=H'(u)<=d_+，且 H(0)=0。
积分给 H(u)>=d_-u（u>=0），H(u)<=d_-u（u<=0），故两端极限分别为正负无穷。
H 是 R 到 R 的严格递增 C^\infty 双射。

反函数微分为
\[
 K'(x)=\frac1{H'(K(x))},\qquad
 K''(x)=-\frac{H''(K(x))}{H'(K(x))^3}\le0 .
\]
K 全局递增、凹；若 h lambda>0，严格凹。
若 h lambda=0，H 和 K 都线性。全局常数满足
\[
 \frac1{d_+}\le K'(x)\le\frac1{d_-}.
\]
h=0 的全部公式退化为恒等映射，不需要除以 h。

## 2. paired gap 的保序双侧界

令 F0,F1 是两个有限标量，Uj=K(Fj)，D=F1-F0。
由对两点间 H' 积分（或中值定理），有严格的分号结论：
\[
 \begin{array}{ll}
 D\ge0:&D/d_+\le U1-U0\le D/d_-,\\
 D<0:&D/d_-\le U1-U0\le D/d_+.
 \end{array}\tag{A}
\]
定义两个连续严格递增的分段线性函数
\[
 m(x)=\begin{cases}x/d_+,&x\ge0,\\x/d_-,&x<0,\end{cases}
 \quad
 M(x)=\begin{cases}x/d_-,&x\ge0,\\x/d_+,&x<0.\end{cases}
\]
若已证 L<=D<=R，则
\[
                 m(L)\le U1-U0\le M(R). \tag{B}
\]
证明是先用 (A)，再用 m、M 的单调性。区间跨零也无需另猜 D 的符号。
特别地，下界 L>=0 时必须用 L/d_+；L<0 时用 L/d_-。
负下界不能仍除以 d_+，否则可能把下界抬高而失效。
上界 R>=0 用 R/d_-；R<0 用 R/d_+。
D 的符号与 transformed gap 的符号完全相同。

当 h lambda>0，有限非零两点的斜率严格在两个极限之间；
使用闭界仍正确。这两个统一常数无法在全实数域上改善：
令两点共同移向正无穷或负无穷，H' 分别趋 d_+、d_-。
这里是解析极限，不是有限测试或机器舍入资格。

若求逆后另外支付费用差 C1-C0 in [Clo,Chi]，只在该费用未计入 F 时，
净 gap 下界为 m(L)-Chi，上界为 M(R)-Clo。
费用已在 payoff 或 F 中扣除时不得再减；随机费用与 payoff 的相关性也不能由该标量公式删除。

## 3. robust inf 交换及不可交换的对象

设 P 属于同一个非空 law 集合，FP 为实数，H 不依赖 P。
若 a=inf_P FP 有限，K 的单调性给 inf_P K(FP)>=K(a)；
按 inf 定义取 FP_n<a+1/n，连续性给反向不等式。因此
\[
                   \inf_P K(FP)=K(\inf_P FP). \tag{C}
\]
无需最坏 law 取得。把 K 连续扩展到正负无穷时，(C) 也成立；
涉及两个 robust 值之差时另要求差有定义，本文以两者有限为准。
在一个固定 w 上允许逐点应用 (C)。跨 w 的 argmax 保留只需同一个固定 K；
第6节的 robust 凹性还需 law 集合固定，不能从逐点交换推断它。

若相同 law P 下有统一 L<=F1,P-F0,P<=R，则 (B) 对每个 P 同时成立。
从 aP>=bP+m(L) 与 aP<=bP+M(R) 分别取 inf，得到
\[
 m(L)\le \inf_P U1,P-\inf_P U0,P\le M(R).
\]
更紧的方法是若已单独证明原 robust 值差的区间，先用 (C)，再对该区间应用 (B)。
仅有限样本/某一个选择后 law 的界，不能冒充全 law 集合的统一界。

(C) 没有声称
\[
 \inf_P[U1,P-U0,P]=K(\inf_P[F1,P-F0,P]),
\]
也没有声称 inf_P(F1,P-F0,P)=inf_P F1,P-inf_P F0,P。
逆函数的输入是绝对值 F，不是自动归零后的 paired gap。

在共同且固定 K 下，argmax_w K(F(w)) 与 argmax_w F(w) 相同；
结合 (C)，robust 单个目标也保留该 argmax。
该结论不保证极大点存在，不允许候选/law 更换 H，也不适用于求逆后另减可变费用。

## 4. paired-gap 极值与驻点不能直接转移

对可微 F0(t),F1(t)，写 G(t)=K(F1(t))-K(F0(t))。则
\[
 G'(t)=\frac{F1'(t)}{H'(U1(t))}
       -\frac{F0'(t)}{H'(U0(t))}. \tag{D}
\]
原 D'(t)=F1'(t)-F0'(t)=0 不会一般推出 G'(t)=0。
只在 K 线性，或两个共同斜率为零，或相应分母也相等等额外情形可简化。

下面的反例完全属于固定 law、affine payoff、convex 参数域，不用数值求根。
令 X 公平取正负 1，t in [-1,1]，
\[
 g0(t)=t,\quad g1(t)=t+1+tX,\quad
 \beta=\Delta=h=\lambda=1,\quad \rho=2 .
\]
于是
\[
 F0(t)=t,\quad F1(t)=t+2-\sqrt{1+t^2},\quad
 D(t)=2-\sqrt{1+t^2}.
\]
D 的唯一内部驻点是 t=0，且它是唯一最大点；D 在整个区间为正。
H'(u)=3+tanh u 严格递增，K(0)=0、K(1)>0，故
\[
 G'(0)=1/H'(K(1))-1/3<0 .
\]
在 t=-1，F1=1-sqrt(2)<0、F0=-1，因此
\[
 G'(-1)>
 \frac{1+1/\sqrt2}{3}-\frac12>0.
\]
这里用 H'(K(F1))<3、H'(K(F0))>2，且 1/sqrt2>1/2。
对 t in [0,1]，F1'<=1、D>0，所以由 (D) 得 G'<0。
连续性和紧性说明 G 的全局最大点在 (-1,0) 内；原 D 的候选集 {-1,0,1} 全部不足。

所以既有 paired-mixture 根式分析中的临界位置不能机械移植。
本例证明位置/候选集合不保留，不证明某个特定新族必有超过三个驻点。
对于 H^{-1} 变换后的目标，“至多三个驻点”必须重新证明，或使用另行认证的全域包络；
不得把原 Z 多项式及根隔离的结论当成变换后的同一公式。

共同 profile 本身也是必要接口前提。若 F0=F1=1，
H0(u)=u，而 H1(u)=2u（分别可取 h=0，及 h=1,rho=1,lambda=0），
原 gap 为零而 U1-U0=-1/2。不同 H 时连符号保留都不能自动使用。

## 5. 正单位变换必须共轭完整 H

取 alpha>0、常数 c in R。令
\[
 g'=\alpha g+c,\quad
 \beta'=\beta/\alpha,\quad \Delta'=\alpha^2\Delta .
\]
均值与方差分别变成 alpha E g+c 与 alpha^2 Var(g)，逐项代入给出
\[
 J_{\beta',\Delta'}(g')=\alpha J_{\beta,\Delta}(g)+c. \tag{E}
\]
alpha=0 不可用；负 alpha 虽可写某些代数式，却使 beta' 非正且反转 payoff 序，不属于本接口的正单位转换。

若还要 U'=\alpha U+c，则完整节点必须改成
\[
 \boxed{\widetilde H(u')=\alpha H((u'-c)/\alpha)+c}
 \quad\Longleftrightarrow\quad
 \widetilde K(x')=\alpha K((x'-c)/\alpha)+c. \tag{F}
\]
必要性：令 u 任意、F=H(u)，要求每个 F 的等价 U'，即强制 (F)。
充分性：把 u'=\alpha u+c 代入。结合 (E)，得到逐节点的严格协变。
这也保持 paired gap 按 alpha 缩放及共同-law inf 的顺序。

展开 (F)：
\[
 \widetilde H(u')=
 u'+h\{\rho(u'-c)+\alpha\lambda\log\cosh((u'-c)/\alpha)\}. \tag{G}
\]
它通常不能写回未经移动/缩放的标准形式
u'+\widehat h[\widehat\rho u'+\widehat\lambda logcosh(u')]。

严格边界如下。

1. 若 h=0，H 恒等，任意 alpha>0、c 的共轭仍恒等。
2. 若 h>0，H 的唯一固定点是 0：H(u)-u 的导数 h(rho+lambda tanh u)>0，且零点为0。
   共轭的唯一固定点是 c。任何非恒等原标准族仍以0为唯一固定点，
   因此 c!=0 时不可能用仅改 rho/lambda/h 的原标准族精确表示。
3. 若 c=0、h lambda>0，假设共轭还能写回原标准族。
   两端导数极限迫使新线性系数与 logcosh 系数分别等于 1+h rho 与 h lambda。
   但共轭在0的二阶导数是 h lambda/alpha，标准族为 h lambda；所以必须 alpha=1。
4. 若 lambda=0、h>0，H 为线性缩放；c=0 时任意正 alpha 的共轭保持该线性函数。
   c!=0 时出现截距 -h rho c，仍不在原过原点标准族。

两个无需数值运算的反例：

- 取 h>0、c>0，原确定性 payoff g=0，原 F=U=0。仅将 payoff 平移为 c 而复用旧 H，
  则新值 K(c)<c，因为 H(c)>c；所需的平移值却为 c。即使 beta/Delta 的 (E) 完全正确，节点仍不协变。
- 取 h lambda>0，原确定性 payoff g=H(1)，故 U=1。alpha=2、c=0 后，
  即使 beta'=beta/2、Delta'=4 Delta，仍有 F'=2H(1)。
  严格凸性及 logcosh(0)=0 给 logcosh(2)>2logcosh(1)，故 H(2)>2H(1)；
  复用旧 H 得 K(F')<2，而所需单位换算值为2。

logcosh 的自变量必须无量纲；原标准式隐含一个固定效用单位。
若将函数族扩展为
\[
 H_{m,s}(u)=u+h\{\rho(u-m)+\lambda s\log\cosh((u-m)/s)\},\quad s>0,
\]
则 m'=\alpha m+c、s'=\alpha s 保持同 rho/lambda/h，能精确实现正仿射共轭。
这是可选的扩展表示，不是对现有 profile/代码的事后修改。

(E)-(G) 是逐节点数学接口。完整递归协变还要求终值、continuation、运行费、事件费、
折扣/步长所处的位置与每层 H 全部一致转换，不能只调 beta/Delta。
例如若另一个明确递归使用 g_t=r_t+gamma U_{t+1}，并要求阶段常数偏移 c_t，
则 r'_t=alpha r_t+c_t-gamma c_{t+1} 才给 g'_t=alpha g_t+c_t。
这只是该形式的代数说明，不断言仓内所有递归都采用该形式。

## 6. 固定 law、affine payoff 下的凹性

令 D 是 R^d 的凸集，固定同一概率 law，
g(w)=a^T w+b，其中随机向量 a 和随机标量 b 的各分量平方可积。
令 P0 g=g-Eg 是 L2 的中心化投影，X(w)=P0g(w)，它仍是 w 的 affine 映射。
\[
 F(w)=J_{\beta,\Delta}(g(w))
 =Eg(w)+\beta\Delta-\beta\sqrt\Delta
       \left\|(\sqrt\Delta,X(w))\right\|_{\mathbb R\oplus L2}.
\]
范数与 affine 映射的复合凸；beta>=0，故 F 凹。
不需要把 Var(g(w)) 自身的凸性错误地与外层凹 sqrt 直接复合。

由第1节，K 递增且凹。对 w_tau=tau w1+(1-tau)w0，
先用 F 凹、再用 K 递增、最后用 K 凹：
\[
 K(F(w_\tau))\ge K(\tau F(w1)+(1-\tau)F(w0))
 \ge\tau K(F(w1))+(1-\tau)K(F(w0)).
\]
所以 U(w)=K(F(w)) 凹。若 C(w) 凸，则 U(w)-C(w) 仍凹。
若确定费用 Cpre(w) 在求逆前扣且凸，K(F-Cpre) 也凹，但它是另一个费用位置。

若固定的非空 law 集合对每个 P 都满足同一 affine/可积条件，
且 inf_P F_P(w) 有限，则它也凹：hypograph 是各凹 hypograph 的交。
共同 K 的 robust-inf 交换保留该结论。
若 law 集合、概率权重、H 或实际 payoff 结构随 w 改变，不能自动使用这条推论。

尤其 max 的方向不同：最大化多个 concave 动作分支一般不保留关于 continuation 的凹性。
例如两动作 F_+(w)=w、F_-(w)=-w，w in [-1,1]，
max_a K(F_a(w))=K(|w|)，在0的值为0，在正负1的值均为K(1)>0，
违反凹性。故本文不把 S1 的有限 max Bellman 收缩定理升级成整体凹性定理。
随机动作混合或 paired-mixture law 参数也不自动是本节的固定-law affine payoff。

## 7. 求逆后费用的 KKT 与明确反例

在 F、C 可微且所述凸域上，令 v(w)=Var(g(w))，则
\[
 \nabla F=E a-
   \frac{\beta\,\operatorname{Cov}(a,g(w))}
        {\sqrt{1+v(w)/\Delta}},\quad
 \nabla U=\frac{\nabla F}{H'(U)} .
\]
后置费用目标 V=U-C 的梯度因此为
\[
 \nabla V=\frac{\nabla F}{H'(U)}-\nabla C. \tag{H}
\]
定义 outward normal cone
N_D(w*)={n:n dot(w-w*)<=0 for every w in D}。
对可微凹 V，w* 是全局最大点的充要一阶条件为
\[
 \boxed{\nabla F(w*)-H'(U(w*))\,\nabla C(w*)\in N_D(w*).} \tag{I}
\]
证明：凹函数一阶支撑不等式给充分性，沿任何可行线段的单侧导数给必要性；
正数 H'(U) 的乘法不改变 normal cone。无约束内部点的右侧为0。

若改写成通常不等式/等式 KKT，需相应约束资格才保证乘子存在；
乘子也随正系数 H'(U) 缩放。非光滑费用或 robust-inf 目标要用合格的次梯度/normal-cone规则，
不能把单一 law 的普通梯度当成全部 law 的梯度。

这不是 F-C 的 KKT。一个严格反例：
取确定性 payoff g(w)=w，w in [0,1]，任意 beta>=0、Delta>0，
h=1,rho=2,lambda=1，C(w)=w/2。F(w)=w。
错误替代 F-C=w/2 的唯一最大点为1。
正确后置目标的导数为
\[
 (K(w)-w/2)'=1/[3+\tanh K(w)]-1/2
 \le 1/3-1/2<0.
\]
所以它的唯一最大点为0。前置目标 K(F-C) 则仍在1最大。
这是费用位置的区别，不是近似误差。

argmax F=argmax K(F) 只在相同固定 K、相同可行域、无可变后置费用时成立。
固定相同常数费用不影响 argmax；可变后置费用通常影响。
原 S1 的 running fee 在 F 内部（求逆前）扣，event fee 已进入 Y 的联合 law，
不能把它们默默迁到求逆之后，或重复扣除。

## 8. 新增桥与已有定理的交界

S1 已有：H 唯一逆及下斜率 Lipschitz；联合标记事件费用；
有限 Euler/net-successor 单调域、费用盒、收缩、连续误差和敏感性条件。
本文复核并使用 H 的基础性质，不把这些已有内容算作新实验。

本文新增：正负 gap 的双侧函数 m/M；common-H robust-inf交换与其配对限制；
非线性逆后原驻点候选失效的固定-law affine 反例；
完整单位共轭与原标准族不闭合的分类；
固定-law affine payoff 凹性及后置费用的缩放 KKT。

Delta=1 时与 S1 的 Phi 相同。一般 Delta 的桥是数学扩展，不自动迁移 S1 的所有连续误差常数，
也不替换 variance-rate 或其它 NDU 族。保留 Euler 概率、净后继域、联合费用、预算状态和
完整 law 的独立资格。这里的凹性不等于坐标单调性，不免除既有 beta/box 单调门。

本稿使用理想实数 affine payoff 和凸域。F32 舍入网格不是凸集；
固定 B 的理想线性 head 也不自动使含动作门、终止、成本的完整金融 payoff affine。
机器接受仍须独立舍入/溢出/误差、原参数预算和事务恢复检查。
没有新真实数据、模型、求解器、参考函数、SDK、VM 或 native 执行，也没有实际金融采用结论。

## 9. 机器求逆只能按独立残差证书接入

本文的 K 是精确反函数。若实现只得到 \widehat U、\widehat F、\widehat H，
并有真正的统一/向外证书
\[
 |\widehat F-F|\le\epsilon_F,\quad
 |\widehat H(\widehat U)-H(\widehat U)|\le\epsilon_H,\quad
 |\widehat H(\widehat U)-\widehat F|\le r,
\]
则三角不等式和 H 的下斜率给出
\[
 |\widehat U-K(F)|\le(\epsilon_F+\epsilon_H+r)/d_-.
\]
两候选差的误差界再相加；后置费用误差另按其实际位置计入。
仅有一个 binary64 residual 或若干正确测试值不自动构成这些证书。
这提供残差接线的充分条件，不宣称当前 libm、Core、HIA 或金融输入已满足。

## 固定来源

- S1：[THEORY_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a6131f1d00a6821f4faf4bdaf6f4c6ea9832a3a4/research/ndu_portfolio_continuation_20261229/marked_event_cost_closure_20270101/THEORY_ZH.md)，blob 0741c6513723357d72c31c9e3b9fcc37a1a69acf。
- S2：[THEORY_IMPLEMENTATION_REVIEW_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a6131f1d00a6821f4faf4bdaf6f4c6ea9832a3a4/research/ndu_portfolio_continuation_20261229/marked_event_cost_closure_20270101/THEORY_IMPLEMENTATION_REVIEW_ZH.md)，blob ed9ca8d98c153e7033477570943a77046f777513。这里只读其费用位置/数值范围说明，没有重放其中测试。
- S3：[INDEPENDENT_REVIEW_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a6131f1d00a6821f4faf4bdaf6f4c6ea9832a3a4/research/ndu_portfolio_continuation_20261229/marked_event_cost_closure_20270101/INDEPENDENT_REVIEW_ZH.md)，blob 865f4cc288ea740e1f60f6f195df450792ae8dec。历史有限数值结果不计入本稿执行账。
