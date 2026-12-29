# 严格饱和风险区间与六组固定关系资格

## 0. 独立版本和当前状态

本片为 `ndu.saturated-clock-risk.once.v1`，接续已封 `independent-clock-radial-saturation.v1` 理论。这里写的是新源码与待根唯一执行的固定协议；作者未导入候选、未调用风险/exp/QP/资格函数。旧理论包、原QP、原KL源、C0/MM4/B2/N7与所有目标/费用保持原字。

数学目标仍为独立模态clock的局部问题：

\[
J^*=\max_{0\le r\le u,\ k^Tr\le B}
\{a^Tr-\tfrac12\sum_i d_ir_i^2+g(v^Tr)\},\quad
g(s)=-A\tanh^2\sqrt{s}.
\]

它不是现有标量C0的有限步替代，不是Merton线性振幅控制；此处没有模型梯度、真实输出或目标调用。固定矩阵均为公开有理数。完整旧原函数 `strict_exp` 与 `allocator.solve` 分别逐字继承；只调用这两个导出的数值入口。它们内部原有的Taylor整数递推、范围缩放、QP断点/KKT等不是另外新发起的独立求解调用。全部新入口实际发起的 exp/原QP调用逐次保全；新sqrt、整个risk、startup和case也逐次保全。

## 1. 实际继承的 strict_exp 为什么严格

已全文读取63,457 B `kl_portfolio_once.py`，SHA `89c0c229ce064242f06ff9100d3e4df8719c73ae4f058f51e3bbae6c5eed1344`。只需Python标准库。其 `strict_exp` 接收精确Fraction，输入词长最多4096 bit，拒绝 |x|>64；精度固定192 dyadic bit、Taylor64项。

对正x，先精确二分缩放到 y<=1/2，最多7次。记S=2^192。第k项用上下整数递推，分别向下/向上取整 `previous*y/k`。由归纳，各整数除S始终包围 y^k/k!，所以64项有限和被包围。第65项上界来自第64项上界乘 y/65 后向上取整。其后相邻比率不超过 y/66，于是解析尾上界为

\[
\frac{T_{65}^{hi}}{1-y/66}.
\]

再依次平方并向外取整保留包含关系。x=0返回精确1；负x使用正指数包围的逆序倒数并向外取整。本片只用非负端点，但没有改旧函数的完整定义或域。源文件中的旧KL优化器、log和多进程runner不被调用。

`outward` 的负数下端由整数floor给出，上端由 `-floor(-x*S)/S` 给出；不能用向零整数转换。新risk中采用同一个已证明的取整规则，没有浮点端点或精度自适应。

## 2. sqrt 的固定 dyadic 夹界

对精确 s=n/d∈[0,1024]，取S=2^192，

\[
N=\lfloor nS^2/d\rfloor,\qquad m=\operatorname{isqrt}(N).
\]

则 m²<=N<(m+1)²，故 m/S<=sqrt(s)<(m+1)/S。若 m²d=nS²，直接把上下端都设为 m/S；否则用相邻两个dyadic端点。所有计算只用Fraction、整数除法和isqrt，不调用数值sqrt。

返回完整 n/d、N、m、exact标志、两个端点及其平方，随后才做资格核对。s>0但下端为0时，risk明确拒绝，不增加bit数。固定拒绝输入 s=2^-386 的真实sqrt是2^-193，小于本固定网格分辨率；下端0、上端2^-192的原返回必须先durable，然后才抛ValueError。

域上界1024保证sqrt上端<=32，所以两个指数端点均在原[-64,64]门内。两端相同时也保留两次原exp调用，避免由运行结果改变计数约定。s和A首先须为精确Fraction；A限本新执行域[0,1]且256 bit，s最多4096 bit。

## 3. g 和 g' 的严格包围

### 解析特例

A=0时对所有域内s，g=g'=0，直接返回。s=0且A>0时，g=0、g'=-A、g''=4A/3。这些是解析恒等式，不通过含零分母的区间公式推测。

### 正能量

对0<x_lo<=sqrt(s)<=x_hi，分别取得两次严格原返回 E_lo与E_hi，取 E=[E_lo.lo,E_hi.hi]。函数 (E-1)/(E+1) 在E>0上严格递增，因此

\[
t=\tanh\sqrt{s}\in
\left[\frac{E.lo-1}{E.lo+1},\frac{E.hi-1}{E.hi+1}\right].
\]

向外取整并与[0,1]相交。随后 c=1-t²∈[1-t_hi²,1-t_lo²]。t、c都非负，故普通区间乘积给 t*c 的安全界；**没有假定 t*(1-t²) 对t全域单调**。正分母区间x再给

\[
\phi'(s)=\frac{t(1-t^2)}{x},\quad
g(s)=-At^2,\quad g'(s)=-A\phi'(s)
\]

的严格区间，所有负号交换端点。风险返回包含sqrt原返回、两exp原返回和durable定位、t/c/product/phi'、未相交g/g'及最终相交区间，没有只留一个midpoint。

全域解析交集来自上一稿的独立初等证明。令x=sqrt(s)、t=tanh x、c=1-t²，N=t-x+3xt²，则

\[
-\phi''(s)=\frac{cN}{2x^3},\quad N'=2t^2+6xtc\in[0,8x^2].
\]

因此0<=-phi''<=4/3。零点phi'(0)=1，积分给

\[
\max(0,s-2s^2/3)\le\phi(s)\le\min(s,1),
\]

\[
g\in[-A\min(s,1),-A\max(0,s-2s^2/3)],\quad
g'\in[-A,\min(0,-A+(4A/3)s)].
\]

交集为空是错误，不调宽。这个新primitive连同原exp的解析尾证明，闭合了上稿依赖的风险区间前提；源SHA只是绑定原件，证明本身是上述包含关系。当前仍未实际计算这些区间。

## 4. 全局界如何用原QP返回闭合

先由输入给全部可行能量上界

\[
\bar S=\min(v^Tu,B\max_{u_i>0}v_i/k_i).
\]

固定完整33或65节点网格，禁止自适应。g凸且0<=g''<=M=4A/3，设 c(q)=g(q)-qg'(q)，则

\[
J^*=\max_{q\in[0,\bar S]}\{c(q)+W(a+g'(q)v)\},
\]

W就是原对角预算QP。区间节点使用 marginal_hi=a+gprime.hi*v；原256 bit输入门仍在 `allocator.solve` 内执行，未扩域或舍入绕门。内层K=0，保留完整返回的continuous_rates、原KKT、price和value。

因为v>=0，可用 `c.hi=g.hi-q*gprime.lo` 加该上界marginal的QP最优值作节点上界。原QP已保留的price再给独立可核对偶值

\[
\mu B+\sum_i\max_{0\le x\le u_i}
[(b_i-\mu k_i)x-d_ix^2/2].
\]

各坐标最大点为clip((b_i-mu*k_i)/d_i,0,u_i)。这只核一个对偶表达，没有第二个QP搜索。每个候选r还要在真实能量v·r处再调用risk，才能取得真实H下界。

完整上界取以下三者的最小值：节点上界最大值加 M*delta²/2；每cell的 `c_left.hi+W_right_hi` 再取全域maximum；忽略risk、box、budget的有效上界 sum(max(a_i,0)²/(2d_i))。第三者利用g<=0，无新求解。下界取零、所有真实候选下界和预声明反例见证的最大值。

全case返回先保存，再验证L<=U、原KKT/对偶等值、完整网格和计数。误差使用实际 U-L，包括primitive区间宽度；不把单一网格Taylor项当总误差。

## 5. 六组矩阵与启动逻辑的范围

R01/R02由A=0或v=0的全域解析恒等式直接退化到原QP，各调用一次，不重复相同网格求解。R03/R04/R05分别固定33/65/33节点。R04另固定r=1/16的一个真实risk调用。所有参数、节点、见证和费用在 `experiment.fixed_matrix` 原文固定。

R04的已有手推下界3/65536与无风险二次上界1/8给事前粗界。R06只对这**给定粗界**和K=(1/65536,1/16,1/8)检查positive/unresolved/idle三判定。这里的unresolved不是预测实际全局solver仍无法判断，也不是断言真实J与中间K谁大；它只检验有界信息下的正确分支逻辑。R06另外保留固定sqrt下界0拒绝的全前缀。不能在结果后改变K来制造三种现象。

为使这个粗界可独立复核，给出所用局部下界。在0<=x<=1/4上，由tanh x<=x得到tanh x>=x-x³/3>=(47/48)x，且sech²x>=15/16。代入第3节的N'表达并积分，得

\[
-\phi''(s)\ge\frac{15}{16}\left[\frac13\left(\frac{47}{48}\right)^2+\frac{47}{48}\frac{15}{16}\right]
=\frac{21385}{18432}>\frac98,\qquad 0\le s\le\frac1{16}.
\]

于是H1(r)=r-r²/2-phi(r)满足H1(0)=H1'(0)=0、H1''>=1/8，从而H1(1/16)>=1/4096。R04的H(r)=(H1(r)-r/1024)/4，所以H(1/16)>=3/65536。另一方面g<=0、a<1/4、d=1/4给H<=a²/(2d)<1/8。这两个解析界先于任何待执行的risk/QP返回；新runner仍须独立保存真实区间，不能用这个证明代填执行结果。

固定语义计数为6案、133原QP、266风险请求（完整成功路径265返回、1预期拒绝）；sqrt最多261、exp最多520、startup8次，matrix1与case6另列，named请求最多1195。实际sqrt/exp数由明确的零分支决定，全部逐条统计，不把上限填成实际调用数。运行若提前失败，保留实际前缀，不报完整计数成功，也不自动重试。

## 6. 数学保证与实际资格分开

本证明是输入类上的实数包含关系；未来一次资格只核固定六组实现关系。它不改变旧NDU效用，不证明a/v由真实critic准确产生，不给全模型训练最优性，不认证硬codec、GPU或整个IEEE生成图。严格凹性chi门为正/负的各组保留原状态；chi负时仍可以取得全局上下界，不把它改成凸问题。

同一可避免、同现金位置的K最后应用 `max(0,J-K)`。sunk费用不抹去，原递归C0的后置费用也不移入inverse。当前没有actual host/normal/result；根审查完整源后决定唯一host并启动。CPU/内存/输出上限不是已测耗用。
