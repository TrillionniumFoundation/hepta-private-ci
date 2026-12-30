# R349：完整 root 指标族、新联合事件与 V4 概率端口

状态：SOURCE_ONLY 数学推导及后继契约。未计算本次新增 histogram、概率带、NDU 值、根或优化结果；未导入候选、采样、执行 H、修改旧源或普通 Git ref。独立的旧角点保存数据审计另封，不与新统计运行混淆。

## 1. 结论与确切缺口

共同 E0 的两种冻结 critic 矩不能自动识别 root 转移概率。原角点实际为四份 root.0 都给出完整共同 E0 下严格负政策差见证，并保留严格正概率延拓。它说明只在旧 E0 上换更紧松弛不能完成这四项正接纳；不是把替代 law 当原 simulator 真 law。

可补的信息在原 joint index 中。固定两个 root、三个继续动作、四个 calibration batch，对“后继 index 为 0”建立 24 个同时 Bernoulli 条件。index 1 是严格互补事件，不再独立计数。新增事件记为 E_I，联合事件为 E_+=E0∩E_I；E_I 从来不是 E0 单独的推论。

原 E0 有 144 个 backup 记录，每个控制均值与二阶矩，即 288 个双侧标量事件。使用原半径的指数门 2nr_n²≥10，新总失败上界为 624 exp(−10)。第5节给纯有理证明 624 exp(−10)<1/32，所以可以显式保持总预算1/32，不改旧矩带。这是新的联合覆盖证明，不能只引用旧“1/32”标签。

## 2. 来源及固定对象

原归档 R349_EVIDENCE.original.tar.gz：401397 B，SHA256 9d915f4099672a9bd8f7ab3c74d96ecbc902c8298c8749c99b22d5f47f37f501，500成员。父角点包 fb7a8bd5b5f2bcf6209800c15afe50a0043e0ee9 的52成员已逐字节接合；语义审阅范围另列 READ_SCOPE_ZH.md，不把 pin 检查称为程序全语义证明。

四批为 (39001,64)、(39001,4096)、(39002,64)、(39002,4096)。动作 cheap、balanced、quality，另有合法 STOP。状态 after.0.0、after.0.1、after.1.0、after.1.1、root.0、root.1。原 simulator.law(state,action) 没有 seed/n 参数，同一行在四批代表共同 law；不同行之间不假设概率相同。

root.c 的有序支持严格为 (after.c.0,after.c.1)，u8 的0/1是完整后继 index，不是独立模态样本。24个原文件的唯一模式为：
~~~text
output/samples/{seed}/calibration-{n}/root.{c}--{action}.u8
~~~
其完整名字/bytes/SHA在 metadata/ROOT_INDICATOR_INPUTS.json，总49920 B。训练 raw 不进入 E_I，after 的8-atom指标也不在新族内。

原 profile h=1、ρ=1、λ=β=1/4、继续值[-1,0]；stage费用、STOP值、政策与动作合法性不变。baseline 仍是 train 选中的同一固定 action，不再与 STOP 或其他 action 竞赛。

新指标不依据真概率、真差、负角点或“哪行容易转正”筛选。LAW只可导出有序支持、terminal标志和费用；真counts须像原Saved一样从新界的数据口丢弃。历史见证仅说明研究动机，不选择半径或指标族。

## 3. 概率模型与量词

令 T 为训练数据、全部冻结critic、状态/动作/有序支持、固定样本量和profile的信息。每个固定batch b及root行r=(s,a)，
\[
 I_{b,r,j}\in\{0,1\},\quad X_{b,r,j}=\mathbf1\{I_{b,r,j}=0\},\quad
 p_r=P(I_{b,r,j}=0\mid T),\quad 1\le j\le n_b.                 \tag{I1}
\]
要求每行给定T后为同一固定law的iid样本，且四批相同行有共同p_r。更弱的martingale条件均值版须另证。batch、action、critic之间可相关；并集界不要求这些统计量相互独立。

旧critic须在相应calibration前冻结且落在[-1,0]；其一阶、平方测试函数全支持范围长度均≤1。此处不是样本min/max。两个固定PRNG seed及文件读回不能证明iid；原PROTOCOL的“conditional-iid theorem／fixed replay realization”限定保持。这是条件化数学保证，没有从两seed估计覆盖率，也不是新盲测。

候选政策可依赖calibration数据，但必须处于已覆盖的合法菜单。统一事件的点态推论可覆盖该政策；不能据此为一个新拟合critic免费增加矩条件。

## 4. 所需有界尾界的完整证明

对给定T后落在长度1区间的X，令 Λ(t)=log E[exp(t(X−EX))|T]。有界性允许微分，Λ(0)=Λ′(0)=0；Λ″(t)是指数倾斜law下的方差。倾斜不改变[a,b]。由 E[(X−a)(b−X)]≥0，
\[
 \operatorname{Var}(X)\le(EX-a)(b-EX)\le(b-a)^2/4\le1/4.
\]
两次积分对正负t都给 Λ(t)≤t²/8。行内条件独立、Markov不等式、取t=4r给
\[
 P(|\widehat m-EX|>r\mid T)\le2e^{-2nr^2}.                    \tag{I2}
\]
它适用于Bernoulli及原critic的均值/二阶矩。这是Hoeffding 1963 Theorem2、式(2.6)的单位范围特例；本稿不以网页摘要替代证明。[R1]

原程序令S=2^160，采用
\[
 t_n=\lceil10S^2/(2n)\rceil,\quad
 w_n=\lceil\sqrt{t_n}\rceil,\quad r_n=w_n/S.                    \tag{I3}
\]
后继优先读回原exact rational radius，并核2nw_n²≥10S²、正分母、固定n及全部同n记录一致；不重设计半径，不用binary64 sqrt宣称安全。当前未计算新概率带。一般r≥1时区间为[0,1]，这是确定性全域，不应把截断半径冒充仍满足更大的指数门。

## 5. 新事件和完整联合预算

旧标量事件数 N0=4×18×2×2=288。新增
\[
 E_I=\bigcap_{b,r}\{|\widehat p_{b,r}-p_r|\le r_{n_b}\},\quad
 \widehat p_{b,r}=n_b^{-1}\sum_jX_{b,r,j},\quad N_I=24.           \tag{I4}
\]
index1的误差严格等于index0误差，故不另占事件。零计数、未选action、root.1全部保留。
原值Y与经验值均在[-1,0]，两个矩事件还给
|Var(Y)−Var_hat|≤|EY²−m2_hat|+|(EY)²−m_hat²|≤3r_n，
并可按确定性范围收紧为min(1/4,3r_n)；均值误差同理为min(1,r_n)。
这正是原calibration模块的mean_error/variance_error接口，不新增第三个方差事件。
critic的训练拟合本身不计入这288项；它作为T中的已冻结有界测试函数，被后续条件iid事件同时覆盖。

并集界给
\[
 P(E_0^c\mid T)\le576e^{-10},\quad
 P(E_I^c\mid T)\le48e^{-10},\quad
 P(E_+^c\mid T)\le624e^{-10}.                                  \tag{I5}
\]
纯整数预算证明：
\[
 e>\sum_{j=0}^4 1/j!=65/24>27/10,\quad
 27^5=14348907>14300000.
\]
故e^10>143²=20449，而624×32=19968<20449。因此可显式登记
\[
 \delta_0^{proof}=576/20449,\quad
 \delta_I^{proof}=48/20449,\quad
 \delta_+^{proof}=624/20449<1/32.                              \tag{I6}
\]
这是同一原半径的加强解析上界，不是经验误差估计。旧E0历史δ记录不改；新结果必须保E0/E_I两个身份及新联合证明。若只知道旧粗标签P(E0^c)≤1/32，而不接合原范围/指数门，只能相加δ_I，不能仍称1/32。

本族不是先前432个全atom指标提案，不能扩称terminal逐原子law已校准。扩大族、改n、新增critic都必须重数事件、证明新预算。剩余余量不构成无记录扩容许可。

## 6. 六个共同概率集合

逐文件定义
\[
 I_{b,r}=[\max(0,\widehat p_{b,r}-r_{n_b}),\
              \min(1,\widehat p_{b,r}+r_{n_b})].               \tag{I7}
\]
原 E0 的 P_r^0 必须交四批全部16条标量矩带。对root的冻结critic (g0,g1)，均值为g1+p(g0−g1)，二阶矩为g1²+p(g0²−g1²)。斜率为0只检查常数是否在带内，不除以0；其余线性约束与[0,1]相交。[S4]

\[
 P_r^+=P_r^0\cap\bigcap_b I_{b,r}
 =[\,\max(L_r^0,\max_bL_{b,r}),\
       \min(U_r^0,\min_bU_{b,r})\,].                            \tag{I8}
\]
E_+上真p_r同时属于六个集合。四批不需要独立，但共同law是必要条件；不同state/action的六个p不能混为一个。空交集保留所有原带，报告不一致并停止依赖分支，不扩半径或丢批次。
每份结果中的(seed,n)仍标识历史冻结政策；P+使用全部四批，包括n4096证据。任何n64政策的新界都不能标成“仅64样本接纳”或新的样本效率实证。

角点SharedModel中“root.0必须等于[0,1]”是旧审计的范围门，不能静默改写。保留旧P0和负见证后另建P+。本任务没有检查原负见证是否违反新增指标带，不能声称它们已被排除。

## 7. V4 coupled propagation 接合

对同action两子向量Y^b、Y^c，令D_i=Y_i^c−Y_i^b及Y(t)=Y^b+tD。共同p沿t固定；完整路径位于J0、J1中，R=max_i sup Ji−min_i inf Ji≤1，βR≤1。两后继风险的第一值导数权重为
\[
 W(p,d)=p-\frac{\beta p(1-p)d}{\sqrt{1+p(1-p)d^2/h}},
 \quad d=Y_0-Y_1,\quad t_p=p(1-p).                             \tag{I9}
\]
另一权重为1−W。直接微分：
\[
 W_d=-\frac{\beta t_p}{(1+t_pd^2/h)^{3/2}}\le0,\quad
 W_p=1-\beta d(1-2p)
 \frac{1+t_pd^2/(2h)}{(1+t_pd^2/h)^{3/2}}\ge1-\beta R\ge0.       \tag{I10}
\]
用到x≥0时(1+x/2)/(1+x)^(3/2)≤1。设dL=inf J0−sup J1，dU=sup J0−inf J1，P+=[pL,pU]，矩形松弛的精确实数投影为
\[
 W(p_L,d_U)\le w_0\le W(p_U,d_L),\qquad w_1=1-w_0.              \tag{I11}
\]
积分平均权重也在其中。“精确”仅指独立矩形松弛，不指真实比较线段可达集合。P160 sqrt产生向外包络；保持原raw端点和旧有效权重的显式交集，空集失败。

若D_i∈[ell_i,u_i]，由非负归一化：
\[
 L_F=\min_{w\in\{w_L,w_U\}}(w\ell_0+(1-w)\ell_1),\quad
 U_F=\max_{w\in\{w_L,w_U\}}(wu_0+(1-w)u_1).                    \tag{I12}
\]
原H(v)=2v+(1/4)logcosh v在[-1,0]上有7/4≤H′≤2。signed inverse：
\[
 L_H=L_F/(2\ {\rm if}\ L_F\ge0,\ {\rm else}\ 7/4),\quad
 U_H=U_F/(7/4\ {\rm if}\ U_F\ge0,\ {\rm else}\ 2).               \tag{I13}
\]
相同action只取消同层law/费用/driver，后续政策不同仍要传播D。不同action分别用自己的P+、费用和完整child range，再依原V4 correction组合。

P+⊆P0使理想实数界不宽，但有限向外舍入可能略有差别；最终以old/new显式meet保证数值支配，保存raw与intersected两层。旧C9、局部值、独立差、paired、C10以及负值全部保留。

## 8. 后观察选择与同一事件

对任意数据D和law p，旧矩及新概率带同时成立时，V4是点态确定性推导：
\[
 E_+(D,p)\Longrightarrow
 L_{\rm new}(D)\le V^{\pi_C(D)}(p)-V^{\pi_B(D)}(p).              \tag{I14}
\]
因此同一目标/law/费用/clock/政策图下取旧、新有效下界的max不再增加概率事件。方法可在看数据后选择，前提是每种所用方法都在这个固定E_+上逐点成立；各方法各自高概率不等于统一覆盖。

这不追认历史预注册，不许可看真值只输出正行。全部24概率行、6共同坐标、8原根比较都必须保留。39002/n64/root.0负真值控制不删除，adopt=false。root.1的原共同law／政策图等价与pooled lower继续作为独立历史列；它不是声称8320个独立合并样本。

## 9. 传播概率变窄不保证接纳

不同action的原即时anchor backup仍可能宽。新指标不保证八根转正，也不能因此调β、R、费用或筛半径。

若后续另冻有限backup菜单，对固定critic d=g0−g1，
\[
 B_g(p)=H^{-1}\{g_1+pd-h\beta[\sqrt{1+p(1-p)d^2/h}-1]-c\},
\]
\[
 \partial_pF_p(g)=d[1-\beta(1-2p)d/(2\sqrt{1+p(1-p)d^2/h})].
                                                                    \tag{I15}
\]
方括号≥1−β|d|/2>0，故B_g单调方向由d决定；两个p端点的原P160 inverse包围可与旧action bound相交。这是law导数，不能混为(I9)的值导数。

同样，完整child值盒内逐坐标单调，直接下界用两child下端、上界用两child上端，再按(I15)选p端点。它可与V4 paired界相交。任何新inverse均为新数值工作，必须独立冻结次数、输入、共享Work与输出。本包未选择或执行该菜单；第一接口仅把P+送入既有传播，不重跑旧88角点。

## 10. 反例和范围

- E0不蕴含E_I：两个critic对两个child都恒−1/2，则矩与p无关、E0恒成立。p=1/2而一批全index0的事件概率2^(−n)>0；r_n<1/2时指标带排除真p。新增事件不是免费逻辑推论。
- 共同law不等于跨批独立：两批逐项复制同一iid样本向量，各自仍满足iid，合并均值方差却没有减半。不能把2n代入更窄半径。逐批区间交集无此问题。
- 交换child顺序而仍用k0/n会把p变成1−p。精确支持身份是必要门。
- 按观测只挑最偏、最易通过或已选action的indicator，不能沿用一次事件预算。本文固定族覆盖全部root/action/batch。
- seed/隐藏来源/clock若改变law，四批交集不再合法。原无seed的simulator定义不替代真实系统受控充分性。
- 相同action后续不同不能归零；不同action不能共用未证相同的p。
- 空集合、身份错误、数值冲突保留first error及later errors，不重新采样、不改半径。
- 正界仅涉及同一合成目标政策值。真实采样、规划、证明和采用成本未标定，不能声称净收益或自动采用。

## 11. 实现和状态

IMPLEMENTATION_CONTRACT.json给三段端口：(A)从原Saved受审histogram取24个k0/n；(B)核原半径并形成I/P0/P+；(C)显式传P+到独立V4后继，保8根所有旧列和新列。旧IO首因保留不变。

原Saved会扫描108raw共158976个index；若复用它必须完整计这一继承验证成本，不能把root子集49920称总工作。新的24指标可读取其已核histogram，不再重复raw循环。真LAW counts不可流入新界。

旧core中的组合字段“new_event_or_true_law_counts_used=false”不能直接成为新结果事实。新协议分别写new_confidence_event=true、true_law_counts_used=false、old_E0_only=false；旧结果原文另存。不能只改置信标签而未接合24条完整来源和约束。

当前execution_request=null，数值菜单未选。未计算新p区间、未排除旧角点、未得到新正界。Root先审本证明与契约，再决定仅概率/V4传播或另冻(I15)端点backup。

## 来源

[S1] readonly/corner_actual__ROOT_*和POOLED_ROOT1_TRANSFER，来自Root原88项H0。
[S2] 原source/simulator.py、fit.py、protocol.py；原正文及字节pin随包。
[S3] 原PROTOCOL、driver.py、decision.py、calibration.py与freeze格式；无本轮重新拟合。
[S4] 父fb7a8bd…的shared_model.py、saved_inputs.py；V4 paired_bounds.py 22870 B／1759a4cb8792ffe7d0957c85f872500d6298cf7e920ba406dae82f6bb5f7b531。
[R1] Wassily Hoeffding, “Probability Inequalities for Sums of Bounded Random Variables”, JASA58(301),1963,pp.13–30, DOI10.1080/01621459.1963.10500830。已核印刷页16 Theorem2式(2.6)：https://userpages.cs.umbc.edu/lomonaco/f08/643/hwk643/Hoeffding.pdf 。新事件、预算、选择量词与NDU接合为本稿推导。
