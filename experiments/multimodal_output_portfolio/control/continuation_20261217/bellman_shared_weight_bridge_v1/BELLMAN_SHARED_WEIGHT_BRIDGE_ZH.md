# Bellman 松弛上界与共享神经实现下界：固定域的误差桥

状态：纯数学证明稿。全文读取并绑定 [S1] 的 139 行有限 signed32 承诺 Bellman 与 [S2] 的 96 行不变域/收缩推导。本文不运行模型、solver、exp/log、AST、H 或 CI，不改变冻结科学源、accepted 模型、质量阈值或历史结果。新误差数值与实际最优性声明均未计算。

## 1. 先确定同一个问题；共享参数可能包含生成器

本项目参数 θ 可以包含生成器、encoder、decoder、flow、policy 或路由。改变 θ 可能改变公开初始映射、输出内容、转移、payoff、后验和整条路径 law，不能一概当作固定 MDP 内只改 actor。因此先冻结一个问题 \(\mathcal M\)：共同公开历史状态、外生物理联合先验、encoder/初始信息映射、已声明的 decoder-action 条件 kernel catalog、codec/量化、chance、合法动作菜单、STOP/FAIL、费用发生时点、效用 profile、32 个质量阈值及初态 scope。

状态记为 \(s=(h,k)\)。\(h\) 是完整允许的公开历史，必要时携带 joint belief、预算、时钟和已付费用；\(k\) 是公开可递推的 signed 承诺。不能以改变后的 latent h/embedding 自动冒充原共同状态，也不能把隐藏 context、target、路径编号或 history digest 加为 actor 特征。

沿 [S1]，质量义务使用物理概率 \(\mu\)，效用步使用 \(\mu\Gamma\)，其中 \(\Gamma\ge0,\ \sum\mu\Gamma=1\)。正物理概率而零效用 tilt 的后继仍须满足质量和证据义务。相同公开后继必须共用行为与子承诺。总体、逐公开根、逐隐藏 context 的初始约束不可互换。

在一个这样的固定问题内，\(\mathcal P_{\rm rect}\) 是可以按公开历史拼接的完整策略表类；菜单中的一个动作可以是一张合法 D16 分配及子承诺。令 \(\mathcal P_{\rm NN}(\mathcal M)\) 为同域、由一组共享神经参数实现且满足原质量义务的根可行策略。实际实现须先证明其整数动作表和完整条件 kernel 属于原菜单。以下值顺序只针对同一已声明的根任务及根聚合；根可行 NN 不自动在全部增广承诺状态上逐点可行，后者见 §5。于是
\[
 \mathcal P_{\rm NN}(\mathcal M)\subseteq\mathcal P_{\rm rect}(\mathcal M),
 \qquad
 V^{\pi_w}\le V_{\rm NN}^{\sup}\le V_{\rm rect}^{*}.                 \tag{1}
\]
NN 最优值只写 supremum；本文不证明参数极值存在，不知道哪个网络能实现松弛最优，也不要求当前 NN 读取额外承诺。

“固定模型”是固定给定合法动作后的条件核。策略改变时，诱导的路径概率可以改变；(1) 不要求整树概率 law 不变。若改变生成器/encoder/路由而超出该 kernel catalog，便是另一个 \(\mathcal M_\theta\)，不能直接沿用旧 \(T\)。

### 两个公开状态、一个共享二值参数的严格差额

根以 \(1/2,1/2\) 到达两个可区分的公开状态 \(h_1,h_2\)。全局只有一个二值参数 \(\theta\in\{0,1\}\)，之后一步终止。完整两行 payoff 表为
\[
 (r_\theta(h_1),r_\theta(h_2))=
 \begin{cases}(1,0),&\theta=0,\\(0,1),&\theta=1.\end{cases}
\]
质量阈值设为恒可行。每个共享 θ 的根均值恰为 \(1/2\)，随机化全局 θ 也仍为 \(1/2\)。共同矩形松弛在 \(h_1\) 选 catalog 的 θ=0 行，在 \(h_2\) 选 θ=1 行，得到根值 1。类差额严格为 \(1/2\)。

松弛的两项局部选择都合法，但没有任何单一 θ 同时实现它们。这同时说明 actor 或 generator 的共享耦合为何不能被局部 Bellman 最优抹去。该例是完整列出的有限解析模型，不是当前实际 NN、当前 nonlinear profile 或 F32 可表示性的断言。

### 跨生成器只有两条正当接法

第一条是逐固定 \(\mathcal M_\theta\) 使用本文的界，清楚地将其他 θ 排除在该上界之外。第二条是预先构造一个共同矩形松弛 \(\overline{\mathcal M}\)，并逐个证明每个被覆盖 θ 的真实完整行为都嵌入其中：共同公开原历史和合法信息、初始映射、隐藏后验、decoder/chance/费用/quality 联合核、STOP/FAIL 以及原目标均保持。catalog 可以放松“所有历史使用同一 θ”的耦合，但不得借隐藏 ID 或未来 target 选 kernel。若不同 θ 的初始映射也变化，必须在共同问题里显式容纳合法的根变换及其费用；不能只并列后续 payoff 表。

有限 catalog 与有限历史可沿 [S1] 使用有限拼接证明。覆盖连续参数族则还需相应的共同定义域、可测性/极值或 sup 条件，本文没有由几个样本建立它。没有这种嵌入时，跨 θ 的模型和可行性误差只能另列，见 §9；固定 T 的证明不是实际任意编辑的保证。

## 2. 真实可行域不能由 critic 决定

[S1] 的菜单为
\[
 \mathcal A(h,k)=\{(a,k_\cdot):
       \sum_i\mu_i^a k_{h_i}\ge k,\ 
       (h_i,k_{h_i})\text{ 对每个 }\mu_i^a>0\text{ 可行}\}.          \tag{2}
\]
终端按原结算要求 \(k\le f\) 或 \(k\le E_\mu[f\mid h]\)，不增加物理时间。完整 joint belief、hidden-context 行、费用和终端效用的 tilt 相关性均沿 [S1] 保留。

有限深度、有限公开历史和有限行为菜单下，所有 suffix 策略表在每个 h 的精确物理条件均值集合 \(E(h)\) 有限。[S1] 证明子承诺取这些有限见证值足够。加上本次要求的根承诺，只保留具有真实可行 suffix 的状态，得到有限域 D；(2) 的每个正概率后继仍留在 D。这是存在性构造，没有声称枚举在当前预算内可完成。任意 Q32 承诺网格、按近似 critic 正负决定的可行性，或删除零 tilt 的正概率后继，均不能替代它。

在已冻结的 D 上定义精确算子
\[
 (Tv)(s)=\max_{a\in\mathcal A(s)}T_a v(s),\qquad
 (T_\pi v)(s)=T_{\pi(s)}v(s).                                    \tag{3}
\]
a 已含合法子承诺。只能使用事前声明的随机动作聚合，不能临时混平均不同物理步的 profile。终端/STOP 是固定结算值，对 continuation 的 Lipschitz 系数为零。不可行状态不输入数值算子，更不能用 \(0\cdot(-\infty)\) 删除物理义务。可行性菜单不依赖待估 critic。

共享 NN 仍只在原 actor 输入上计算；见证承诺用于离线可行性解释，不授权添加新特征。根可行 NN 与全域可行 \(T_\pi\) 的区别见 §5。

## 3. 收缩定理的明确假设

以下定理只在同一 \(\mathcal M,D\) 和同一不变函数空间 \(\mathcal X\) 内成立：

1. \(\mathcal X\) 在 sup 范数下完备，例如有限 D 上取值 \([-M,M]\)、终端分量固定的函数。T 和所比较的 \(T_\pi\) 都将其映回自身。
2. 菜单非空、真实可行性已独立确定。效用步对 continuation 单调。π 在全部 D 上有合法选择，包含所有正物理概率后继。
3. 存在同一个 \(0\le q<1\)，使
\[
 \|Tv-Tw\|_\infty\le q\|v-w\|_\infty,\qquad
 \|T_\pi v-T_\pi w\|_\infty\le q\|v-w\|_\infty
 \quad(v,w\in\mathcal X).                                      \tag{4}
\]
4. 这些是真实精确条件算子，不是 Q32 取整映射、抽样估计或未知环境的浮点替代品。critic \(\widehat v\in\mathcal X\) 属于同一不变空间，并且是同一个定义于全部 D 的函数。

[S2] 给出具体充分条件：M=1，左右费用上界1/64，\(\Delta\ge1/4,\ \beta\ge1/2,\ \gamma\ge1/2,\ |r|\le1/4\)，并保留原上界、已知费用/单位与非负归一 tilt。其不变域证明包含 Q32 外包屏障；相应精确 continuation 算子的系数
\[
 q\le(1+\beta_{\min}\Delta_{\min})^{-1}=8/9.                       \tag{5}
\]
可行菜单有限 max 不增加该系数。已经声明的非负随机动作聚合与固定 STOP 也不增加它。

(5) 不覆盖任意既有 NDU、CE 或 Rust 请求。零时长信息事件、初始混合和 promise 分配不能凭空套正时间折现；可折入一次完整合法条件步，或按 §7 分层处理。若保留 Lipschitz 系数为1的独立事件，不能对整个逐事件算子直接称 q=8/9。实际 Q32 取整后的映射不是 [S2] 的精确收缩。

有限树将深度/时间层显式纳入 D，(3) 的不动点就是有限倒推值，质量可行性来自 [S1]。对于无限时域，(4) 能给唯一效用不动点，但本文不因此新证明无终端问题的 signed32 约束仍等价；那需要另行验证终端/极限可行性。

## 4. 全域 critic 残差与真实策略缺口

令 \(V^*,V^\pi\) 为 (3) 的精确不动点，定义
\[
 r=\|T\widehat v-\widehat v\|_\infty,\qquad
 \epsilon=\|T\widehat v-T_\pi\widehat v\|_\infty.                  \tag{6}
\]
因为 T 在相同合法菜单上取 max，有 \(T\widehat v\ge T_\pi\widehat v\)。ε 是相对完整松弛菜单的实际策略 greedy defect，不是相对试过的少数 NN 候选的缺口。

**定理1。** §3 全部条件成立时，逐状态有
\[
 0\le V^*(s)-V^\pi(s)\le\frac{2r+\epsilon}{1-q}.                  \tag{7}
\]

**证明。** 完备空间上的收缩给 T、\(T_\pi\) 各自唯一不动点。由
\[
 \|\widehat v-V^*\|_\infty
 \le \|\widehat v-T\widehat v\|_\infty+
      \|T\widehat v-TV^*\|_\infty
 \le r+q\|\widehat v-V^*\|_\infty
\]
得
\[
 \|\widehat v-V^*\|_\infty\le r/(1-q).                            \tag{8}
\]
又
\[
 \|T_\pi\widehat v-\widehat v\|_\infty
 \le\|T_\pi\widehat v-T\widehat v\|_\infty+
     \|T\widehat v-\widehat v\|_\infty
 \le\epsilon+r.
\]
对 \(T_\pi\) 用同一证明，
\[
 \|\widehat v-V^\pi\|_\infty\le(r+\epsilon)/(1-q).                 \tag{9}
\]
为证左边非负，从 \(V^\pi=T_\pi V^\pi\le TV^\pi\) 出发，单调性给
\(V^\pi\le T^nV^\pi\)。收缩极限为 \(V^*\)，故 \(V^\pi\le V^*\)。
最后用 (8)+(9) 得 (7)。证毕。

当 (5) 全部前提满足时，
\[
 V^*-V^\pi\le18r+9\epsilon.                                     \tag{10}
\]
这里只代入系数。没有实际全域 r、ε，就没有当前网络的数值最优性界。很小的 critic 残差不能弥补未界定的策略 greedy defect。有限树上 \(V^*\) 与可拼接最优值的身份来自 [S1] 的必要/充分性，不是仅凭“不动点”三个字获得的可实现性。

## 5. 根可行 NN 不等于每个承诺状态都可行

某个 NN 通过原初始任务的32行，只说明该根任务可行。它未必能兑现同一公开历史下任意更高的 k；不能不加说明就把它当作 §3 的全域 \(T_\pi\)。

有限完整公开历史给一种条件性的分析扩展。对已验证根可行的 \(\pi_w\)，在其正物理概率可达路径上，从下一事件起携带真实条件均值 \(k_h=E_{\pi_w}[f\mid h]\)，根使用原承诺。tower 保证实际选择满足 (2)。同一公开历史共用条件均值，不按隐藏原子拆分。其余未访问的可行增广状态，可以由完整可行的 Bellman selector 补齐。有限深度、完整历史允许倒推一致选择，并在已指定的可达状态上保留 NN 动作和子承诺。

所得 \(\bar\pi\) 是全域可拼接分析策略，在本根的完整 physical law 和效用上与真实 NN 相同。它通常不是共享 NN。若用 (7) 控制根的 NN 差额，仍须证明整个扩展策略的全域 ε；不能只测 NN 访问节点，也不能把“可补齐”写成“已算缺口”。只有根可行值时，§6 给出更直接的连接。

随机公开根的总体任务沿 [S1] 选择公开可测 \(k_0(h_0)\)，其物理均值达到原义务；逐根任务则分别核验。不可区分的隐藏 context 不能拆成不同根动作；总体承诺不能暗中加强为每根同一阈值。

## 6. 不需 greedy 假设的上界减实际下界

设 \(\bar r\ge r\) 是已证的全域残差界。对固定根 \(s_0\)，(8) 给
\[
 U_{\rm rect}(s_0)=\widehat v(s_0)+\bar r/(1-q).
\]
另有同一 \(\mathcal M\) 中、已确认可行的实际 NN 完整法则区间
\(L_w\le V^{\pi_w}(s_0)\le U_w\)。由 (1)，
\[
 0\le V_{\rm NN}^{\sup}-V^{\pi_w}(s_0)
 \le V_{\rm rect}^{*}(s_0)-V^{\pi_w}(s_0)
 \le U_{\rm rect}(s_0)-L_w.                                    \tag{11}
\]
(11) 不要求 NN 在所有假设承诺状态都可行，也不需要 ε；松弛的类差额会包含在右端，因此界可能宽。若 \(U_{\rm rect}<L_w\)，说明身份、可行性、包络或前提不一致，不能把负数 clamp 为零报成功。

随机公开根若采用固定单调聚合 A，应先逐根取得上界，再用同一个 A 聚合，并对原允许的公开初始承诺分配取同一可行集合上的上界。将 sup 状态误差转成根聚合误差还需 A 的 Lipschitz 常数 \(L_A\)；物理均值是 \(L_A=1\) 的例子。未知根聚合不能默认均值，也不能无条件塞进 8/9 的单步收缩。

同一效用是必要条件。不能将 [S2] nonlinear driver 的 Bellman 上界与当前另一份固定 η CE 的实际下界直接相减。使用当前 CE interval 作 \(L_w\)，须先证明对应 Bellman/根聚合确实表示同一个 CE 目标，并独立验证该算子的域和误差。本文没有新增这种等价。

## 7. 没有统一 q<1 的有限时域版本

对有限层 \(t=0,\ldots,H\)，真实终端值为 G，最优与策略使用同一终端。各层精确算子及可行策略算子的 Lipschitz 系数为 \(q_t\le1\)。令
\[
 r_t=\|T_t\widehat v_{t+1}-\widehat v_t\|_\infty,\quad
 \epsilon_t=\|T_t\widehat v_{t+1}-T_{\pi,t}\widehat v_{t+1}\|_\infty,
 \quad e_H=\|\widehat v_H-G\|_\infty.
\]
两类 critic 误差分别满足
\(a_t\le r_t+q_ta_{t+1}\)、
\(b_t\le r_t+\epsilon_t+q_tb_{t+1}\)，且 \(a_H=b_H=e_H\)。
展开相加得
\[
 0\le V_0^*-V_0^\pi
 \le\sum_{t=0}^{H-1}\left(\prod_{j<t}q_j\right)(2r_t+\epsilon_t)
    +2e_H\prod_{j<H}q_j.                                      \tag{12}
\]
逐状态成立；空乘积为1。终端完全已知则 \(e_H=0\)。允许零时长事件的 \(q_t=1\)，不需要虚构折现。仍须覆盖完整有限域、真实可行菜单；一次 rollout 的误差不能代替 sup。

## 8. 什么才是可计算的全域残差与缺口

若 D、承诺见证、菜单确实有限且已全部覆盖，保存每个精确 \(T_a\widehat v(s)\) 的有效区间 \([\ell_{sa},u_{sa}]\)。则
\[
 T\widehat v(s)\in[\max_a\ell_{sa},\max_a u_{sa}].
\]
用这一区间相对 \(\widehat v(s)\) 的最大端点距离取全域最大，得到 \(\bar r\)。实际策略对应区间的下端与 \(\max_a u_{sa}\) 给 \(\bar\epsilon\ge\epsilon\)。未知、超资源或越域状态必须保留为未覆盖，不能从 max 删除。随机 actor 需要核完整合法 count 菜单与 joint chance law，不只抽中的分支。

另一个充分条件：同一状态全部近似动作值 \(\widetilde Q_a\) 有
\(\sup_a|\widetilde Q_a-Q_a|\le\delta\)，实际动作 \(a_\pi\) 满足
\(\max_a\widetilde Q_a-\widetilde Q_{a_\pi}\le\tau\)。取真实最大动作 \(a^*\)，
\[
 Q_{a^*}-Q_{a_\pi}
 =(Q_{a^*}-\widetilde Q_{a^*})
 +(\widetilde Q_{a^*}-\widetilde Q_{a_\pi})
 +(\widetilde Q_{a_\pi}-Q_{a_\pi})
 \le2\delta+\tau.                                              \tag{13}
\]
若 δ、τ 都是全域界，可代入 ε。只搜有限个 NN 参数候选不等于覆盖每状态完整可行 Bellman 菜单，不能据“候选池最佳”令 \(\tau=0\)。

抽样集合 \(S\subset D\) 只给 \(r_S\le r\)，不是所需反方向。sampled residual、平均损失、finite dev 误差不能当全域上界。若用网格代表连续域，还需证明正确度量、覆盖半径、相关算子的模连续界和可行菜单稳定性，然后加入覆盖误差。本文没有这些实测输入。实际 F32 权重到整数 counts 的跳变也不能仅凭参数距离得到统一策略误差。

## 9. 数值、模型和可行性误差分开记

### 9.1 残差计算与 critic 表示

若 \(\widehat v,\widetilde v\in\mathcal X\)，
\(\|\widehat v-\widetilde v\|_\infty\le\delta_v\)，使用近似算子 \(\widetilde T\)，且
\(\sup_{v\in\mathcal X}\|Tv-\widetilde T v\|_\infty\le\delta_{\rm op}\)，则
\[
 r\le\|\widetilde T\widetilde v-\widetilde v\|_\infty
      +\delta_{\rm op}+(1+q)\delta_v.                           \tag{14}
\]
证明：依次加减 \(T\widetilde v,\widetilde T\widetilde v,\widetilde v\)，用 (4) 和三角不等式。若 critic 是完整有限域上保存的 F32 词表，可把这些精确词定义为被分析函数；这不意味着另一个连续 critic 或未保存状态的表示误差为零。

### 9.2 从另一模型传界

真实与近似问题必须在同一 D、\(\mathcal X\)、可行菜单与策略实现身份上比较。再要求
\(T,\widetilde T,T_\pi,\widetilde T_\pi\) 都有共同系数上界 \(q<1\)，且
\[
 \sup_{v\in\mathcal X}\|Tv-\widetilde T v\|_\infty\le\delta_*,
 \qquad
 \sup_{v\in\mathcal X}\|T_\pi v-\widetilde T_\pi v\|_\infty
      \le\delta_\pi.                                          \tag{15}
\]
加减一次算子值并移项，得
\(\|V^*-\widetilde V^*\|_\infty\le\delta_* /(1-q)\)、
\(\|V^\pi-\widetilde V^\pi\|_\infty\le\delta_\pi /(1-q)\)。
故近似模型已证的 regret 上界须再加
\((\delta_*+\delta_\pi)/(1-q)\) 才覆盖真实效用差。近似模型 residual/defect 本身若仍有数值误差，应先按 (14) 和相应区间处理；不能反复用同一未经界定的点误差。

改变 θ 后若合法菜单、支持、初始映射、费用时点、codec 或 quality 可行集合已变且无对应关系，不能直接用 (15)。这类变化应先构造 §1 的共同嵌入，或单独证明新的状态/算子传递界。

小效用误差不保证32行可行性。若每行质量均值另有统一误差 \(\eta_i\)，须在被验证模型中满足
\(\widetilde m_i\ge\kappa_i+\eta_i\)，才推出真实 \(m_i\ge\kappa_i\)。阈值饱和且没有有效余量时，需真实法则验证或保留 unknown。质量误差不能藏入单个效用 residual。

### 9.3 原来未知的项仍然未知

连续模型/时间离散误差、条件 law/codec/浮点实现误差、critic 全域误差与费用/owner 证据分别需要其自身依据。原接口未具备的四项 None 仍为 None；owner/真实费用授权也不是可以数值填零的误差。原 CE 的单次 Q32 reward 舍入界不能直接当作任意深度 nonlinear Bellman 的统一 \(\delta_{\rm op}\)。Q32 区间是精确算子的外包，不把端点取整映射称为同一个严格收缩。

## 10. 最小连接接口及本稿限制

| 对象 | 必须明确的内容 |
|---|---|
| 问题身份 | 共同原公开历史、encoder/初始映射、完整 decoder-action catalog、生成器/codec/路由/运行实现、效用与费用、物理与 tilt 核、32阈值、初态 scope |
| 松弛域 | 全部正物理支持、公开承诺状态、真实可行菜单、终端/STOP、同域不变性 |
| 上界依据 | 同一 critic、全域 residual 的有效上界；用 (7) 时再给实际策略的全域 greedy defect |
| NN 下界 | 实际共享参数、完整合法 count law、原 quality 可行性、同一效用的有效区间 |
| 实现差额 | 量化/codec/model/数值/critic 误差分别有界或明确 unknown；散列不能代替误差证明 |
| 根比较 | 用 (11) 直接上界减下界，或在更强前提齐备时用 (7)；初始聚合另绑定 |

对固定 \(\mathcal M\) 的合格 \(U_{\rm rect}\) 能覆盖其中的全部可行共享 NN 子类，不要求已经构造实现每个节点最优的网络。反向不成立：精确有限表最优值只给网络类上界。实际可行网络的区间给下界，差距可能包含共享参数类差额，不能全归因于训练不够。

本项目 θ 包含生成器/可能 encoder 时，应明确每次是固定模型 actor 改进、共同 catalog 中的一项控制，还是跨模型更新。只对一个 \(\mathcal M_\theta\) 证明的收缩不能直接套联合 θ 编辑。对全部生成器的联合上界需要共同松弛或统一模型差额；本文未声称已具备。

最后，本文条件下的 Bellman 8/9、共享音频64维连续投影另证的1/500、实际 CE 接受余量 \(2^{-32}\) 分属不同对象。本稿未生成候选、重算科学、用 dev 选择任何阈值、改变历史 HOLD/COMMIT 或证明 BP 已替代有限接受门。

## 来源与全文阅读范围

[S1] signed32/monotone 有限公开历史 Bellman：Git blob d625ae81e3aab75f5832357b98b4b749754456ab；14,076 B，139 行；SHA256 ab253a7e46b92d31b040e14d8bf910749f5d14349ed4ea91aa2421141835f13b。本文完整阅读，复用物理承诺、公共拼接、有限见证、root scope 和 NN 非矩形边界。

[S2] 非线性隐式步与明确不变子域：Git blob 2d00cb72ac04e1b72135a5fca15a866840278287；11,285 B，96 行；SHA256 98e7f1a28570e227e79c672aaf40497aee51fb6ca3c26d90a3f58a9fc70c236d。本文完整阅读，复用精确比较、Lipschitz、不变域及 Q32 非收缩边界。

新增 (1)–(15)、二值参数反例、两种上下界接口与误差账本均为本文纸面推导。没有新增当前全域 residual 数值、共享 NN 最优性差额实测、误差零值或运行结果。
