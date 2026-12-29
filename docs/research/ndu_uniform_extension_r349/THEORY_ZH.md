# R349 有限校准向连续状态与函数逼近扩展：统一误差、选择边界及最小下一步

状态：SOURCE_ONLY。本文不改变 R349 V1/V2，不执行采样、拟合、求根、区间计算、模型、H 或普通 Git ref 操作。新增的两个 Python 文件仅是未导入的薄算术与任务定义。本文保留父文 C8/C9/C10 的原式，补足它们从有限 K 到全状态 supnorm 所缺的前件。

## 1. 结论先行

有限 K 的置信事件只覆盖事前冻结的组合。它不能自行推出连续状态、任意 critic 或将来新动作的统一保证。一个可证明且较小的下一步是：

1. 先固定完整公共任务、critic 函数、共同合法有限动作、独立校准批次与覆盖网格。
2. 证明冻结 critic 的真实每动作 backup 对状态具有已知连续模量；不能从相邻样本的经验差估出未经验证的全域常数。
3. 对全部网格点/动作/critic 同时应用原 C2–C4，再用连续模量扩到整个不变域。
4. 采用可实现、合法、可测的逐网格单元策略。将扩展后的 residual/greedy/policy residual 代入原 C8/C9/C10。
5. 校准数据若还要用于选择一个未冻结的函数，必须另有覆盖整个预声明函数类的统一事件，或改用下一批真正独立资料。训练误差、参数数量和“稳定”口述都不能替代这一条件。

本稿提供充分条件，不保证得到紧界。保守的覆盖半径会使最终拒绝采用；不允许为得到正结果事后缩小常数、删掉状态或更改 NDU 目标。

## 2. 同一个 recursive NDU 对象

令 S 为紧度量空间，至少为标准 Borel 空间；A 为事前固定且在每个状态均合法的有限动作集，另有公开 STOP。真实受控转移核 P_a(s,ds') 为 Borel kernel。终端/STOP G、完整阶段总费用 c_a、真实 clock h_a、偏好参数及后继状态语义固定。状态必须含任务真正需要的预算、时钟、生成状态或充分 belief；编码向量本身不是 Markov 性证明。

对冻结 g:S→[-M,0]，令 Y=g(S')。使用原式
\[
 F_{h,\beta}(Y)=E Y-h\beta\{\sqrt{1+\operatorname{Var}(Y)/h}-1\},
\quad
 H_{h,\rho,\lambda}(v)=(1+h\rho)v+h\lambda\log\cosh v,
\]
\[
 Q_a^g(s)=H_{s,a}^{-1}\{F_{h(s,a),\beta(s,a)}(g(S'))-c(s,a)\},
\qquad
 (Tg)(s)=\max\{G(s),\max_{a\in A}Q_a^g(s)\}.
\tag{U1}
\]
c 是阶段完整总效用费用，费率必须先乘真实 h。若完成费用、时长与结果随机相关，应另用正确联合事件模型，不能把随机 h 或 cost 填成均值后调用本式。

假设所有动作 backup 和 STOP 留在共同盒 [-M,0]，且
\[
 \beta(s,a)M\le1,\quad
 d(s,a)=1+h(s,a)(\rho(s,a)-\lambda(s,a))\ge d_{\min}>1,
\quad q=d_{\min}^{-1}<1.
\tag{U2}
\]
这些是实际任务前件，既不是由网格覆盖推出，也不是由数值 inverse 的搜索域推出。

对同一概率空间上的有界 Y，风险方向导数为
\[
 DF(Y)[D]=E\left[
 \left(1-\frac{\beta(Y-EY)}{\sqrt{1+\operatorname{Var}(Y)/h}}\right)D
 \right].
\tag{U3}
\]
权重非负且期望为 1；因而在该盒中 F 单调，对同一 kernel 的 g 差具有 supnorm 1-Lipschitz 性。H'≥d，故 T 与任何固定合法 Borel 策略的 Tπ 都在有界 Borel 函数完备盒上为 q-收缩。STOP 分支不依赖 g，不破坏该结论。Banach 给唯一固定点，有限动作的按名称断平局选择可测；这说明父文的固定点论证可放到此域，不依赖状态枚举有限。它仍不是 PDE 收敛、任意非 Markov 观测或共享神经 actor 可实现性的证明。

完整 joint outcome 先形成原 S' 和 g(S')。式 U3 没有把模态独立化，方差始终保留该标量在原联合律下的完整协方差。

## 3. 一个可核对的状态连续模量

### 3.1 固定 profile 的 Wasserstein 条件

令 g 的 Lipschitz 常数不超过 Lg。假设对每个相同动作 a，
\[
 W_1(P_a(s,\cdot),P_a(t,\cdot))\le L_P\,d_S(s,t),
\qquad |c_a(s)-c_a(t)|\le L_c\,d_S(s,t).
\tag{U4}
\]
W1 基于真实公共状态距离；其一阶矩和 g 的界均需成立。这里先固定该动作的 h、ρ、λ、β。

取任意耦合 X∼P_a(s), X'∼P_a(t)，沿 Yτ=(1−τ)g(X)+τg(X') 使用 U3。由于权重绝对值≤1+βM，
\[
 |F(g(X))-F(g(X'))|
 \le(1+\beta M)E|g(X)-g(X')|
 \le(1+\beta M)L_g E\,d_S(X,X').
\]
对耦合取下确界，再用 inverse 的 Lipschitz 界：
\[
 |Q_a^g(s)-Q_a^g(t)|
 \le L_Q\,d_S(s,t),\qquad
 L_Q=\frac{(1+\beta M)L_gL_P+L_c}{d_{\min}}.
\tag{U5}
\]
这不要求某个最优耦合已经实现；取逼近下确界的耦合即可。若有更强的逐样本共同噪声耦合
d(S'_s,S'_t)≤LP d(s,t) 几乎处处，可直接由单调及 supnorm 界去掉因子 1+βM；不能只有 W1 前件却使用这个更小常数。

若 STOP 的 Lipschitz 常数为 LG，可取所有动作/STOP 共用 L=max(LG,max_a LQ,a)。这是 Tg 在状态方向的常数，不是其对 value 函数的收缩常数 q；两者不可混用。

### 3.2 clock/profile 随状态或动作变化

不能在可变 h/偏好下继续只用 U5。一个保守充分版本如下。统一给出
h∈[hmin,hmax]、ρ≤ρmax、λ≤λmax、β≤βmax 及各参数的 Lipschitz 常数 Lh,Lρ,Lλ,Lβ，hmin>0，并保持 U2。令
\[
 s_{\max}=\sqrt{1+M^2/(4h_{\min})},\quad
 C_h=\rho_{\max}M+\lambda_{\max}\log\cosh M
       +\beta_{\max}\frac{(s_{\max}-1)^2}{2s_{\max}}.
\]
由 R(h,β,v)=hβ(\sqrt{1+v/h}−1) 得
\[
 |\partial_\beta R|\le M^2/8,\qquad
 \partial_hR=\beta(\sqrt{1+v/h}-1)^2/(2\sqrt{1+v/h}).
\]
对 inverse 恒等式做参数差分，可采用
\[
 L_Q\le\frac{(1+\beta_{\max}M)L_gL_P+L_c
 +C_hL_h+h_{\max}M L_\rho
 +h_{\max}\log\cosh(M)L_\lambda+(M^2/8)L_\beta}{d_{\min}}.
\tag{U6}
\]
所比较 profile 的连接区域必须保持这些共同界。总费用本身随 h 变化的项已经由 Lc 覆盖，不能遗漏或重复。自由改变 clock 标签来降低风险/等待惩罚不属于合法近似。

## 4. 有限网格到全状态：保持 C8/C9/C10

取已验证的 r-cover {s1,…,sm}：每个 s∈S 都存在 i 使 d(s,si)≤r。最近点按固定编号断平局，形成 Borel cells Ci。每个动作在整个 Ci 合法；状态依赖合法性暂不在这个最小定理范围内。

先冻结 J 个 critic，全部候选/批次也计入 K。对全部组合同时使用父文 C2–C4，包含数值外向误差和完整费用，取得
\[
 L_{i,a}\le Q_a^g(s_i)\le U_{i,a}.
\tag{U7}
\]
STOP 行为 G(si) 的有效区间，若可精确计算则 L=U=G(si)。每个重复批次内是条件 IID；组合之间可以共享同一组原 joint samples。网格与函数必须在本次数据开启前固定，或者采用第 7 节另证的自适应规则。

设 i(s) 为最近点。对整个 cell 定义
\[
 \underline Q_a(s)=L_{i(s),a}-L\,d(s,s_{i(s)}),\quad
 \overline Q_a(s)=U_{i(s),a}+L\,d(s,s_{i(s)}).
\tag{U8}
\]
它们同时包围真实 Qa^g(s)。共同 L 使 max-lower 选择等于在锚点选择最大 Li,a，再在整个 cell 使用该动作；这是一个明确可实现的策略。无需假称共享神经 actor 能任意拼接全部单元。

在网格上定义与 C7/C9 相同的量：
\[
 \epsilon_{\rm grid}=\max_i\max\{|g(s_i)-\max_aL_{i,a}|,
                              |g(s_i)-\max_aU_{i,a}|\},
\]
\[
 \delta_{\rm grid}=\max_i\{\max_a U_{i,a}-L_{i,\pi_i}\}_+,\quad
 r_{\pi,\rm grid}=\max_i\max\{|g(s_i)-L_{i,\pi_i}|,|g(s_i)-U_{i,\pi_i}|\}.
\]
则
\[
 \bar\epsilon=\epsilon_{\rm grid}+(L_g+L)r,\quad
 \bar\delta=\delta_{\rm grid}+2Lr,\quad
 \bar r_\pi=r_{\pi,\rm grid}+(L_g+L)r
\tag{U9}
\]
分别上界真实全域 Bellman residual、greedy error 和策略 residual。

证明：将任意 s 与其 si 相比，g 差≤Lg r，每个 backup 差≤Lr。max 操作保留同一 Lr；Tg 的上界和被选策略 backup 的下界分别需要一个 Lr，故 greedy 是 2Lr。π 在 cell 内固定，所以 C9 使用同一个动作，不必假设 π 连续。所有不等式都是共同事件上的确定性推论。

于是原式原样保留，只换其输入：
\[
 \|g-V^*\|_\infty\le\frac{\bar\epsilon}{1-q},
\qquad
 \boxed{\|V^*-V^\pi\|_\infty
 \le \frac{2q\bar\epsilon}{(1-q)^2}+\frac{\bar\delta}{1-q}.}
\quad\text{(原 C8)}
\tag{U10}
\]
\[
 \|g-V^\pi\|_\infty\le\bar r_\pi/(1-q).
\quad\text{(原 C9)}
\tag{U11}
\]
对同一实际任务、根信息、费用单位的候选/基线：
\[
 V^{\pi_1}(s_0)-V^{\pi_0}(s_0)
 \ge g_1(s_0)-\frac{\bar r_1}{1-q_1}
       -g_0(s_0)-\frac{\bar r_0}{1-q_0}.
\quad\text{(原 C10)}
\tag{U12}
\]
该根可不在网格中，但 critic 的根读数必须准确或有外向误差；不能把某个近邻的 critic 值直接充根值。额外实际采用成本仍按原 C10 的完整根级定义处理，不随本扩展消失。

U10 的证明只使用
||g−V*||≤ε/(1−q) 以及
||TV*−TπV*||≤2q||g−V*||+δ，
再除以 1−q。U11 来自固定策略收缩。还可报告原 R349 的直接 residual 诊断
(ε+rπ)/(1−q)，与 C8 取 min；不修改策略或数据。

## 5. 连续动作与函数逼近：能增加什么，不能增加什么

### 5.1 连续动作

若 A 是状态无关的紧集，且 Qa^g 对动作的常数 La 已证，固定一个可行 ra-net。有限动作近似的缺口至多 eA=La ra。于是
\[
 \bar\epsilon\leftarrow\bar\epsilon+e_A,\qquad
 \bar\delta\leftarrow\bar\delta+e_A,
\]
而已选有限动作策略的 C9 不需要 eA，因为它的真实 Tπ 已被校准。所有动作点都要进入 K。

若 A(s) 随状态变化，需要可行 selector 和覆盖完整可行图的证据。例如对每个 cell 提供 a_i,k(s)∈A(s)，且任意合法动作均距某 selector≤ra，并为 Qa_i,k(s)^g 建连续模量。普通 (s,a) 几何网格不自动提供可行 selector。硬预算、失败后动作集合和 STOP 合法性不能靠事后最近邻修补。

### 5.2 已冻结函数的近似误差

本定理不要求提前知道 critic 与 V* 的逼近误差。它直接校准该冻结函数的真实 Bellman residual。一个均方训练误差很小的函数仍可能在少见状态极差；真正需要的空间控制是 g 与 Qg 的统一连续模量或另一项可验证的全域抽象误差。

如果已经有 ||g−g0||∞≤e_f，则由收缩
\[
 ||(g-Tg)-(g_0-Tg_0)||_\infty\le(1+q)e_f.
\tag{U13}
\]
只对训练样本的误差、平均测试 loss 或参数空间的 Euclidean 距离不能代替 ef。

计算执行的 g_machine 与意图中的实数函数 g 若有已证统一误差 η，则其真实 backup 差≤qη；可先把 finite-grid backup 区间向外加 qη，再处理锚点 critic 的实际读数误差。若 g_machine 自身被定义成被保证目标，则无需这项“数学函数差”，但仍要证明它的可覆盖连续模量。浮点分支/RNE 的非连续性不能凭实数网络光滑性自动忽略。

### 5.3 校准后选择 critic 的有限函数网路线

如果一个预声明类 G 在 supnorm 下有有限 rf-net {g1,…,gJ}，则可在网格上同时校准所有代表，K 必须包含 J。共同事件对每个 g∈G 同时有效。若 g 的最近代表为 gj，
\[
 |Q_a^g-Q_a^{g_j}|\le q r_f.
\]
沿代表的 cell 策略，可在 U9 上再增加
\[
 \bar\epsilon\leftarrow\bar\epsilon+(1+q)r_f,\quad
 \bar\delta\leftarrow\bar\delta+2q r_f,\quad
 \bar r_\pi\leftarrow\bar r_\pi+(1+q)r_f.
\tag{U14}
\]
这里 U9 的网格 critic 值、Lg 与 L 取相应代表 gj 的已证界；然后才用 supnorm rf 转移到所选 g，不能混用两者的网格记录。

于是可以在同一批数据后选该类内函数，而不是只选原有限代表；其合法性来自全类事件，不是数据已经“冻结”这一措辞。不同代表可消费同一 raw S' 样本，因为联合并集不要求跨代表独立。

这是可行但可能非常昂贵的路线。需要真实有限 supnorm cover、覆盖半径、代表列表/等价压缩证明和有界计算成本；神经参数有界并不自动给出一个可部署的小 cover。若 θ 同时改变物理生成核、费用、clock 或真实评价器，仅覆盖 critic 函数不够；必须覆盖完整 θ→Qa,θ^g 的算子差或另采独立数据。

### 5.4 实际 actor 的可实现误差

如果部署 actor 不能表示上述 cell 策略，应重新给出实际策略的统一 rπ，或者证明每状态
Qπ^g(s)−Qπ_actor^g(s)≤e_actor。
后一情况下 greedy 界另增 e_actor，但单侧条件不能推出绝对策略 residual 仅增 e_actor。令 epsilon 是同一真实最优算子的统一 residual 界，即 |Tg−g|≤epsilon；由 Q_actor≥Qπ−e_actor 和 Q_actor≤Tg，正确结论是 r_actor≤max(rπ+e_actor,epsilon)。若另有双向 |Q_actor−Qπ|≤e_actor，才可直接用 r_actor≤rπ+e_actor。反例：g=−1、Qπ=−1、Q_actor=0、e_actor=0 满足原单侧条件，但 rπ=0、r_actor=1。使用实际适用的界后再代入同一 C8/C9。分类准确率、平均 imitation loss 或网络参数距离不自动给出这些前件。同一全动作统一事件允许之后选任何合法策略，但仍要真正算出覆盖全部状态的策略 residual；不能只复用原 cell 策略的数值。

## 6. 表示状态/encoder 误差必须落在真实算子上

若两个公开历史被 encoder 映成同一个 z，但在同一动作下有不同后继 law、终端评价或费用，那么 z 不构成受控充分状态。再多的 z 网格点也无法修复这个遗漏。

可实施替代是对冻结 g、每个实际历史/动作，明确验证
|Q_true^g−Q_abstract^g|≤e_abs。
这使 finite-grid 区间各向外扩 e_abs；residual 增 e_abs，greedy 增 2e_abs，策略 residual 增 e_abs。此时仍使用真实算子的 q 和不变盒。只对当前冻结 g 建立的误差不能授权在同一抽象模型中任意重复 value iteration。

自然模态接线必须保留原外部 assessor、完整 joint outcomes、失败、实际 clock 与预算。学习 z 或初始价值头的内部数值改善不验证这些前件，也不等于真实质量上升。

## 7. 自适应选择与样本关系

以下情形分开处理。

- **冻结 critic/网格后选择动作或有限候选**：所有选择已经处于共同 C3 事件内，允许。每个真实合法动作必须已在菜单，基线仍用其已冻策略。
- **仅由训练资料选网格、样本量、critic**：对训练历史条件化后固定这些对象，后续新批次条件 IID 即可。
- **根据已经打开的 calibration 值修改 critic 或新增动作**：原有限 K 事件不覆盖。使用新独立批次并分配下一轮 δ，或使用 U14 的预声明全类事件。
- **逐批自适应选新的状态**：若每批状态/函数/动作/n/δ 在该批开启前可预测，且使用新条件 IID 样本，则可对每批条件化得到 P(E_j^c|history)≤δ_j。若路径上 Σδ_j≤δ_total，塔式法则与并集得到共同坏事件概率≤δ_total。最后还必须给出整个 S 的覆盖证明；只覆盖实际访问状态不是全局 C8。
- **随机停止当前批次**：固定 n 的 Hoeffding 不自动成立。可事前声明有限多个检查时刻并逐项分配失败概率，或另证 anytime 界；本最小方案不使用此扩展。
- **同一轨迹反复访问、重叠视频窗或成功样本筛选**：不是条件 IID 的自动实例。必须证明相应独立单位/混合或鞅条件并换用其正确统计界；不能把重复调用计成有效样本量。

若存在跨样本共享但未纳入状态的潜变量，同一公开状态上的记录可能只交换而不条件独立。频率学的固定 P 与充分状态/独立创新，或完整 belief 的真实条件核，必须明确二者采用哪一个；校准过程中公开信息改变了将来的条件 law 时，不能继续冒用旧 law 身份。

如果只在“覆盖验证成功”时输出报告，上述保证是“发出错误报告的总概率≤δ”，不能未经额外论证改写为条件于报告被选择后仍恰有 1−δ 覆盖率。对依赖数据的最终 critic，旧批次只校准了旧函数时仍必须处理函数变化；新状态的条件采样论证不会替它补上这个缺口。

## 8. 明确反例

### 8.1 任意多有限点不提供连续域统一误差

以 S=[0,1] 为非终端公共状态，另接三个终端分数 0、−1/2、−1；给定任何有限校准集合。选一个未覆盖小邻域中的 x*。动作 a 在所有校准点给确定后继效用 0，在 x* 给 −1；动作 b 始终给 −1/2。成本和 profile 相同，仍用原递增 H、原风险项（确定律方差为 0），STOP 固定为 −1。

校准点无论多少样本都认为 a 最优；在 x*，b 的值 H^-1(−1/2) 严格优于 a 的 H^-1(−1)。可用一个极窄光滑混合概率 bump 代替跳变，令核定性连续；没有已知统一连续模量时仍可避开所有采样点。因此“函数连续”本身不提供可用的有限网格误差。

### 8.2 在同一批样本上造 critic

Ui IID uniform[0,1]。观察 n 个 Ui 后定义 g_D(x)=0 若 x 是某个样本，否则 −1。经验均值为 0，而对新的独立 U，条件真实均值为 −1 几乎处处。范围始终 [-1,0]，但 C1 所需的 critic 独立冻结前件不成立。允许极大 Lipschitz 常数的窄平滑凸起也可得到任意接近的反例。不能先使用数据造函数，再把这个函数名称加入原 K。

### 8.3 L2 小不是 supnorm 小

在质量 p 的少见可达状态集上误差为 1，其余为 0，则 L2 误差为 sqrt(p)，supnorm 误差仍为 1。若根值只关心某占用分布，应另推带真实到达概率与 NDU 敏感度的目标特定误差传播；不能把 L2 换名为 C8 的 supnorm。

### 8.4 最近邻动作可能非法

若左半域仅允许动作 a、右半域仅允许 b，跨边界复用锚点策略会执行非法动作。相似度、网格密度和小费用都不能替代真实合法性。必须加入动作图/selector 约束，或退回共同合法菜单。

### 8.5 latent 点相同但任务不同

两个历史具有同一 encoder 向量，其中一个已经耗尽预算、另一个仍有预算；或者某动作在一个历史返回确定 0，在另一个返回确定 −1。忽略预算/历史的 z-space calibration 不能同时代表这两个真实 backup，哪怕预测误差在记录的数据上为零。

## 9. 可扩展性与必须付出的成本

若要把 backup 相对经验 backup 的绝对误差半径控制到 η，统计误差半径必须在扣除 Lr、函数/表示/数值误差半径之后仍有正预算。固定 profile、已知费用下，父 C12 中 η 应换成剩余统计误差半径 η_stat>0。以下式子保证的是误差半径，不是整个外包围区间的宽度；若指定总宽 W，应给每侧至多 W/2 的总半径预算，并分别计入数值与空间 padding：
\[
 n\ge \frac{(M+\frac32\beta M^2)^2}{2d^2\eta_{\rm stat}^2}
 \log\frac{4K}{\delta}.
\tag{U15}
\]
这并不保证最终 C8 紧，因为 q 接近 1 会再次放大。

d 维区域的普通几何网格点数随 r^{-d} 增长；log K 仅进入每点样本量，但全部样本/存储/调用仍乘 K。实用改进应来自真实低维充分状态、可证明的局部覆盖、冻结函数类压缩、动作结构或更紧且有真实前件的统计界，而非省略不利状态。

对很大的有限状态集，可先证明一个包含根且在所有合法动作下前向不变的可达子域，只在它上面保证根问题。仅当前策略曾访问的状态不够。对未覆盖状态使用已证盒的平凡区间 [-M,0] 可保持保守性，但通常使值/策略界很宽；不能把缺项填零。本次最小实现选择缺覆盖就拒绝统一声明，尚不实现这种平凡外推。

本原型假设能够在命名状态 reset/查询真实条件 kernel。只有自然轨迹、无法访问稀有状态时，这个接口未必存在。不能把模拟器的 generative access 自动写成现实任务能力。

## 10. 最小未执行实验规格

单独构造一个连续公共状态的合成任务，以验证覆盖接合，避免和 R350 的神经区间训练工作重叠：

- S=[0,1]；stationary，无有限 deadline/预算。本任务中的每动作真实 h=1；若移植到有 deadline 的任务，必须扩状态。三个共同合法动作 a0,a1,a2 和 STOP。
- 原 R349 profile h=ρ=1、λ=β=1/4，费用 c_a=(2+a)/32，STOP G(s)=−(1−s)^2。
- 同一 joint index j∈{0,1,2,3}，权重 (1,3,3,1)/8；后继 s'=s/2+a/8+j/12。所有后继仍在 [0,1]。同 index 耦合给 LP=1/2，费用状态常数为 0。该标量任务不假装自然四模态。
- 两个事前固定函数：g0(s)=G(s)，Lg0=2；g1(s)=−(1−s)/2−1/4，Lg1=1/2。它们是声明的函数逼近器，不以训练好的 critic 身份伪装；本次不新增训练。
- 九锚点 j/8，覆盖半径 r=1/16，按较小编号断平局。U5 得动作常数分别≤5/7、5/28；STOP 常数 2，统一取 L=2。盒与 q=4/7 沿原 R349 独立证明。
- 一个事前 seed 39003，n=64 与4096 两个独立命名固定流 Random(39003+10000000+n)。同 raw indices 供两个函数使用。K=2 batches×2 critics×9 anchors×3 actions=108，δ=1/32；原 Calibrator 的 log-upper=10 精确门照常计算，失败停止。
- baseline 固定 a0；candidate 用 g1 的锚点 max-lower cell 策略。所有 raw/interval/policy 写完后才开解析 true-law audit。
- 原 joint indices 共 27(64+4096)=112320 bytes；两 critic 的 moment terms 224640。calibrated backup 108；真律网格参考 54 个只计算一次、跨 n 复用；额外 8 个固定 off-grid 点 (2j+1)/16 的 48 个参考。参考最多 102，interval inverse 最多 210，point_root 最多 210×56 steps。没有 control solve、训练或 BP。
- 根 s0=1/3，逐 n 报原 C8/C9/C10 与直接 residual 诊断。参考只审核真实 Tg 的网格/非网格外包围；不计算连续域 V*，不把网格 DP 值冒作它。C8/C9 的全域结论依 U1–U10 的证明前件，不靠少量 off-grid 点“证明”覆盖。
- 共同置信事件可能失败，所有 false/refuted/unresolved、负下界和宽界保留。固定 PRNG realization 不是概率覆盖率估计。没有 adoption；实际采样/计算成本未标定到该合成效用。

机器可读 EXPERIMENT_SPEC.json 给出相同菜单、输入输出和失败门。source/continuous_task.py 与 source/uniform_extension.py 是未导入的薄模块。后者只做给定有效区间与假设的有理算术，不自行认证真实 kernel、数据关系或 Lipschitz 常数。它们没有读取旧实验数据。

这是可实施的下一实验规格，不是已组装/已资格的 dispatcher。正式 owner 必须另冻完整依赖、真实运行时、回执/首错保留以及精确请求；可复用 R349 V2 维护路径，但不能把其 10 项故障回归当成本新数值菜单已通过。

## 11. 明确不做的推断

- 不从有限 K 推出任意连续状态/任意神经函数统一误差。
- 不从记录的 policy 或 actor 名称推出真实合法动作、充分 state 或同目标。
- 不从独立输入样本推出连续轨迹 visits 条件独立。
- 不把动作先采样再平均、模态独立重配、capture 均值的方差或随机 clock 均值替换原风险。
- 不把理论可接纳下界当成自然媒体效用校准、净收益或部署采用。
- 不更改 R349 原源、其样本量、菜单、预算或父 C8/C9/C10。
- 不声称本次源码/证明写作运行了任何统计、区间、模型、H 或旧实验入口。

## 来源及原件身份

1. R349 父最终理论 THEORY_REVISED_ZH.md，随 fd6dcbd9b584c1f7e4a907886d7ca67a60dcab8e 六成员包：37531 B / SHA256 78f1f1293ee58ddd10d3a962e99970fc19426f97065c201a202d5fae99d3d03a。C1–C12 为本文明确继承的前提与接口。
2. R349 V2 source-only/维护回归包 5e8400d54d640d9a08969c45064bbf884b6d90e8，707698 B / be07635a0f03f6bf1e44cd92f17ebfbe7f4c5a44e58110ec69f727f47ff3a0a3。本稿不改变该包。
3. Wassily Hoeffding, 1963, “Probability Inequalities for Sums of Bounded Random Variables”, JASA 58(301), 13–30，DOI 10.1080/01621459.1963.10500830。原文 https://www.cs.rpi.edu/academics/courses/spring06/random/hoefding.pdf ，已读原页 13–15，尤其定理 1 式 (2.3) 与缩放说明。其作用仅是有界独立均值浓度；本文的 NDU 连续模量、网格 padding、策略误差与泄漏反例由本稿另证，未冒归该论文。

