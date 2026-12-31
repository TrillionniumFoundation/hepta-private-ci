# 相邻生成器的物理条件核迁移与旧校准复用 I：概率与统计

状态：SOURCE_ONLY_DRAFT_REVIEW_REQUIRED。作者为 general_ndu_solver，独立审阅待 ROOT。本文只作符号推导；没有求根、参考数值、模型、媒体、训练或新 executor。所有既有负结果、失败和 UNKNOWN 保留。Part II 接 encoder/HCSN、费用与完整策略价值；两篇须共同使用。

## 1. 比较对象与固定合同

令 g=0,1 分别表示实际生成器 theta_old、theta_new。固定有限、前缀闭合的可观察历史框架；每一非终端行 j=(generation,h,a,outcome_schema) 的真实条件核记为 p^g_j。历史包含实际揭示顺序、动作、已付费事件、可见 HCSN 状态、预算、失败及终止标记。一个联合结果可以同时含多模态输出、后继、随机费用和停止事件；未经条件独立证明不分乘边际。

预测器 Q_phi 不是 p^g 的定义。以下所有 ratio、TV 界、状态等价或耦合，必须来自物理生成律及观察合同，或来自另有同时有效保证的估计。预测概率接近、NLL 变小、checkpoint 参数接近，单独都不提供这些前提。

旧数据产生于固定物理行律 p^0。完整分析过滤族 F_t 包含过去真实但可能未揭示的结果；控制只看 O_t⊆F_t。选择下一行在该结果产生前可预测。已确认访问总数包括真实失败和缺失结果；未知“是否执行”不能补成访问。存在持久未观测环境参数时，必须另证给定 F_t 的固定行律；仅 actor 的 Bayes 预测正确不够。

给定旧数据的一次共同有效事件
\[
 {\cal E}_0=\bigcap_{j\in{\cal J}_0}\{p^0_j\in{\cal P}^0_j\},
 \qquad \Pr({\cal E}_0)\ge1-\delta_0.                       \tag{1}
\]
所有需要的旧行、字母表和数据身份已在该事件覆盖范围内。没有有效旧事件时，本稿不生成一个。本文优先使用 (1) 的集合传输；只有第 5 节另写新的 weighted concentration。

若校准来自 n>0 次确认访问、已知计数 k_i、缺失 m，则
\[
 {\cal D}_{k,m,n}=\{(k+r)/n:r_i\in{\mathbb Z}_{\ge0},\sum_i r_i=m\},
 \quad
 {\cal C}_{k,m,n}=\{s\in\Delta:s_i\ge k_i/n\}
                =\operatorname{conv}({\cal D}_{k,m,n}).     \tag{2}
\]
证明：m>0 时 r/m 的整数分配均在 simplex 内，全部质量放在单一类别的顶点也属于整数分配；其凸包恰为 simplex。m=0 是单点。C 是保守凸补全，不能称其中每一点都由该有限 n 的整数样本实现。n=1 全缺失、q=(1/2,1/2) 时 d(q,C)=0，而 d(q,D)=1/2。真实完整经验分布在 D⊆C，故使用 C 的既有覆盖不受此区别影响。

## 2. 定理一：已知物理映射或 TV 误差的集合传输

对每个新行 r，指定一个已覆盖旧行 psi(r) 和一个列随机矩阵 T_r；T_r 将旧联合结果随机或确定地映射为新语义结果。它必须保留 Part II 的观察时点与费用语义，而非任意重新命名。假设存在共同事件 E_T，使实际核满足
\[
 \operatorname{TV}(p^1_r,T_rp^0_{\psi(r)})\le b_r,\qquad
 0\le b_r\le1,\qquad \Pr(E_T^c)\le\delta_T.                 \tag{3}
\]
b 可以是结构性确定上界；未知 b 不填零。定义
\[
 {\cal P}^1_r=\{q\in\Delta(\Omega^1_r):
       \exists p\in{\cal P}^0_{\psi(r)},\
       \operatorname{TV}(q,T_rp)\le b_r\}.                  \tag{4}
\]
则在 E_0∩E_T 上，所有新行真实核都在 (4)，其概率至少 1-delta_0-delta_T。不需要两事件独立。旧集合紧时，新集合紧；旧集合凸且 T,b 固定时，新集合凸。

证明：在共同事件上把 p=p^0 代入 (4)。紧性来自概率 simplex 中闭约束的紧集投影；凸性由线性映射及 TV 的凸性。可测、事后选择的 T,b 或候选也可使用此结论，但必须保证所选版本的 (3) 在同一个选择有效事件上成立。对一个预先固定 T 的点态置信结论，不能直接赋给任意后选 T。

特别地 b=0 且物理关系为 p^1=Tp^0 时，旧概率集合可精确推送。这里“精确”指真实核的映射关系；集合本身仍有统计和凸松弛的不确定性。物理关系只存在于某个旧 belief 或某条政策轨迹，不足以支持全部新历史行。

任取旧点模型 q^0 和新预测器 q^1，有
\[
 \operatorname{TV}(p^1_r,q^1_r)
 \le \min\{1,\ b_r+
       \operatorname{TV}(p^0_{\psi(r)},q^0_{\psi(r)})
       +\operatorname{TV}(T_rq^0_{\psi(r)},q^1_r)\}.          \tag{5}
\]
证明用三角不等式及随机映射的 TV 数据处理：
\[
 \tfrac12\|T(p-q)\|_1
 \le\tfrac12\sum_{z,i}T_{zi}|p_i-q_i|
 =\tfrac12\|p-q\|_1.
\]
最后一项是预测与传输模型的差，不是物理漂移 b。若旧集合是 Law V2 的凸补全加 TV 半径 epsilon，则其中旧点误差可用
\[
 \min\{1,\epsilon+m/n+\sum_i(k_i/n-q^0_i)_+\}.              \tag{6}
\]
沿用 (6) 时 n>0；无数据用完整 simplex。b 和新增预测差不能因此消失。

## 3. 定理二：精确物理似然比及归一化约束

同一个行语义和有限结果字母表上，假设
\[
 p^1_i=w_i p^0_i,\qquad 0\le w_i\le W<\infty,\qquad
 \sum_iw_i p^0_i=1.                                       \tag{7}
\]
w 必须是实际两生成律的 Radon–Nikodym ratio，且 p^1 对 p^0 绝对连续。用 Q_new/Q_old 替代没有本定理。p^0_i=0 时 ratio 数值可任意有限占位，但 (7) 必须同时保证 p^1_i=0。

定义
\[
 {\cal R}_w({\cal P}^0)=
 \{(w_i p_i)_i:p\in{\cal P}^0,\ \sum_iw_i p_i=1\}.          \tag{8}
\]
在 E_0 和 (7) 的共同事件上 p^1∈R_w。旧集合紧凸时，(8) 紧凸且共同事件上非空。证明是将真实 p^0 代入线性等式，再取线性映射。空集意味着证据或合同不一致，不能任取一个归一化向量掩盖。

这条路线允许在看到旧数据后选择 theta_new，前提是 (7) 对实际选中版本有结构性、同时有效的物理证明。其逻辑只使用同一个 E_0，不重新对数据依赖的 w 套 Hoeffding。若 w 的正确性本身由拟合估计，则须另给覆盖所选 w 的共同事件；“ratio 网络输出”不是证明。

对 p,q 均满足 (8) 的归一化约束，
\[
 \operatorname{TV}(w\odot p,w\odot q)
 \le W\operatorname{TV}(p,q).                              \tag{9}
\]
这来自逐坐标 l1 界。只有 q∈Delta 而 w·q≠1 时，w⊙q 不是概率向量。若另定义 q_w=(w⊙q)/(w·q)，须验证 w·q>0；例如当 TV(p^0,q)≤e 时，可用保守界
\[
 \operatorname{TV}(p^1,q_w)\le\min\{1,2We\}.               \tag{10}
\]
证明令 z=w⊙q，得 ||p^1-z||_1≤2We 及 |sum z-1|≤2We，再用 ||z-z/(sum z)||_1=|sum z-1|。这不是把自归一化估计量宣称为无偏。

精确反例：p^0=(1/2,1/2)、p^1=(3/4,1/4)、w=(3/2,1/2)，f=(1,0)。只有一个旧样本时，self-normalized 的 wf/w 恰为 f(Y)，其期望为 1/2，不是 E_1 f=3/4。故不能把这类估计量直接代入普通 Bernoulli 校准公式。

若使用已知未归一化物理倾斜 g_i≥0，正确关系须另写成 p^1_i=g_i p^0_i/(g·p^0)。可在 g·p≥zeta>0 的旧集合上直接推送该连续映射；没有分母下界时仍须保留零分母/不稳定边界。本文不以学习分数或未知常数冒充这种结构性倾斜。

## 4. 定理三：新增 support 与 overlap 残余质量

令 S 是由物理机制确定的旧支持，不能用“样本中出现过的类别”代替。新核在 S 外的质量为 kappa。kappa<1 时，新核可写为
\[
 p^1=(1-\kappa)q_S+\kappa r,\quad
 q_S\in\Delta(S),\ r\in\Delta(S^c),\quad
 q_{S,i}=w_i p^0_i,\quad w\cdot p^0=1.                     \tag{11}
\]
假设 kappa∈闭区间 I⊆[0,1]、(11) 的 overlap ratio 和新支持范围有共同有效依据。对 I 中 k<1 的部分，由旧数据传输得到
\[
 \{(1-k)q+kr:\ k\in I,\ k<1,\ q\in{\cal R}_w({\cal P}^0),
                                      \ r\in\Delta(S^c)\}. \tag{12}
\]
若 1∈I，再并入 S^c 上完整 simplex；此分支不要求定义 q_S。它包含真实新核。若 ratio 随 k 改变，应保留实际联合约束，不能错误拆成固定 w；放宽可扩大集合，不能排除真实组合。S^c 为空时只能 kappa=0，并直接使用 overlap 集合，无需定义空支持上的 r。

对具体真实 q_S 与旧 p^0，
\[
 \operatorname{TV}(p^1,p^0)
 \le(1-\kappa)\operatorname{TV}(q_S,p^0)+\kappa.            \tag{13}
\]
证明从 (11) 凸性及 TV(r,p^0)=1 得到。不知道新增质量上界时，保守选择为 kappa≤1；不能删除新分支或把它们填零。未知 schema 中的新结果若连语义、费用或合法 fallback 都未定义，则是支持合同失败，而非可直接使用 (12) 的普通误差。

非识别反例：旧 p^0=(1,0) 时，任何数量的旧访问都只出现第一结果。新生成器可以保持 (1,0)，也可以变成 (0,1)，两者与全部旧记录兼容。没有物理关系或新增质量约束，旧记录不能区分这两个新核。零经验计数却不意味着 p^0_i=0；该区别必须由原置信集合保留。

## 5. 定理四：冻结精确 ratio 的 weighted convex completion

这是与 (8) 不同的统计路线。先冻结所用实际 ratio w_j、有限上界 W_j 和全部 N 个目标行，再使用满足第 1 节固定旧行律的样本；或者事先为有限 ratio 菜单建立统一事件。旧样本若在 w 冻结前已用于选 w，不能无条件使用本节。

对第 j 行第 n 次已确认访问，令
\[
 X_{t,i}=w_j(Y_t){\bf1}_{\{Y_t=i\}}\in[0,W_j],\qquad
 E[X_{t,i}\mid F_{\rm before}]=p^1_{j,i}.                  \tag{14}
\]
由于 (7) 正规化，存在非零核时 W_j≥1。若某标签没有读回，w(Y) 也不能凭空计算。已知加权和 S_i=sum_observed w(Y)1_{Y=i}，缺失 m。真正完整加权经验向量是整数分配集合
\[
 {\cal D}^w=\{(w_i(k_i+r_i)/n)_i:r_i\in{\mathbb Z}_{\ge0},
                                      \sum_i r_i=m\}
\]
中的一个，其凸松弛为
\[
 {\cal C}^w=\operatorname{conv}({\cal D}^w)
 =\{(w_i(k_i+r_i)/n)_i:r_i\ge0,\ \sum_i r_i=m\}.            \tag{15}
\]
每坐标必在 [S_i/n,(S_i+mW_j)/n]。通常 sum_i z_i≠1，故 C^w 不是一个概率 simplex，不能对它直接套归一化经验分布的 TV 子集公式。

令 0<delta_w<1，并取
\[
 t_{j,n}=W_j\sqrt{
 \frac{\log(2K_jNn(n+1)/\delta_w)}{2n}},\qquad n\ge1.       \tag{16}
\]
至少以 1-delta_w 的概率，所有行、坐标及确实达到的 n 同时满足
\[
 p^1_{j,i}\in
 [S_i/n-t_{j,n},\ (S_i+mW_j)/n+t_{j,n}]\cap[0,1].          \tag{17}
\]
可把这些区间与 simplex 相交；更紧的联合集合为
\[
 \{p\in\Delta:\exists z\in{\cal C}^w,\
                   |p_i-z_i|\le t_{j,n}\ \forall i\}.      \tag{18}
\]
两者都覆盖真实新核，(17) 是进一步的矩形放宽。共同事件上非空；实际矛盾保留失败，不任意重新正规化。

证明：条件 Hoeffding 对 X/W 给双侧尾界 2 exp(-2n(t/W)^2)。使用完整 F 与可预测访问的非负指数超鞅，停在第 n 次访问并保留其有限指示项。对 K_j 个坐标、N 行和 n 求和，式 (16) 使总失败率≤delta_w。完整加权经验向量在 (15)，任意结果依赖缺失仍有逐点包含关系，因此 (17)–(18) 成立。式 (15) 的凸包关系是 (2) 经线性 diag(w) 映射的结果。

若 ratio 属于预冻结有限菜单 L 个版本，把 (16) 的 N 替为 NL 或用明确的不等额预算；菜单内部可事后选。无限后选 ratio 或后选 encoder 分区须另证统一事件。共享样本的多个 ratio 读数不是新增独立访问。W 很大时界可以退化；没有样本使用整个新 simplex，不假装获得有效精度。

对预冻结完整 continuation f∈[-M,0]，精确物理 ratio 同样给 E_1 f=E_0(wf)、E_1 f²=E_0(wf²)。两个变量范围分别为 [-WM,0] 和 [0,WM²]；可按矩校准原稿加上函数/行/时间并集及 missing completion。任意事后学习的 critic 不能仅据这两个旧固定函数的矩复用；若已有完整概率共同事件，则它对所有盒内后续值的控制另由集合路线提供。

## 6. 定理五：联合观察律接近不等于每一条件行接近

在同一语义的 (H,Y) 上令 J_0,J_1 为真实联合律，TV(J_0,J_1)≤d。对事件 H=h 令 u=J_1(H=h)>0、v=J_0(H=h)>0，则
\[
 \operatorname{TV}(J_1(Y|h),J_0(Y|h))
 \le\min\{1,d/\max(u,v)\}.                                \tag{19}
\]
证明记 D_h=sum_y|J_1(h,y)-J_0(h,y)|。补事件的 l1 差至少 |u-v|，所以 2d≥D_h+|u-v|。分别以 u 和 v 为分母在两条件律间加减未归一化行，得到 TV≤(D_h+|u-v|)/(2u) 和同式除 v；取较小者即得 (19)。

只有已证明的正质量下界 a≤max(u,v)、且两边均正，才能将其变成 d/a。经验频率不能未经覆盖作为 a。若旧行质量为零，旧条件律未被数据识别；零质量占位不能充当新可访问行的校准。这里 H 包括动作时，日志条件核还须等于该实际干预动作的物理核；未记录的选择信息或 outcome-dependent selection 不满足此条件。

精确反例：某共同历史概率为 epsilon>0，其他历史完全相同；在该历史旧 Y 恒为0、新 Y 恒为1。联合 TV=epsilon，而该行条件 TV=1。小的总体偏移或平均 loss 不能推出所有稀有历史的统一小误差。

若已有共同隐藏状态联合核的统一 TV 界及初始 belief 界，可使用已发布依据 B2 的路径加权、无小概率分母值界。它控制完整策略根值，不给每条稀有历史一个虚假的稳定 posterior。这里只引用其明示同任务、同 H、同合法动作范围；不通过免费补层改变终止时钟。

## 7. 本篇给出的接口及尚未闭合项

每份 TransferEvidence 必须标明 old/new physical generation、row map、实际 outcome/fee/clock 语义、旧共同事件、所用 transfer 类型、物理 ratio 或 b 的来源、overlap、新支持、选择有效范围和预算。它提供集合或误差，不提供执行权限。

已知物理关系时，(4)、(8)、(12) 可把旧集合传输到新版本；没有这种关系时结果为 FULL_UNCERTAINTY 或 UNKNOWN。现有 Completion-TV 专用极值核心只实现其原定 U 族，不能把一般 weighted/polytope 集合标成已被该核心求解。后继求解要另有向外误差、完整策略、实际成本及资源门。

本稿不计算任何样本、ratio、半径、根、策略或原生工作量。观察、重新评分、构造新 bank、验证映射和读取旧数据均有 host/物理成本；尚未获得的完整成本保持 NULL。Part II 说明这些界怎样进入同一任务的价值比较，而不是单凭“可复用数据”接受训练更新。

## 8. 依据与引用范围

B1 为已读 belief control V2，B2 为 approximate belief policy V1，B3 为 conditional calibration V2，B4 为 continuation moment calibration V1，B5/B6 为 Law V1/V2。完整 Git blob、UTF-8 字节和 SHA256 见 BASIS_REFERENCE_V1.json；本篇 (1) 的来源合同用 B3/B6，第 5 节的固定函数区别用 B4，第 6 节根值的分母消去路线用 B2。所有新命题的证明在本文给出；引用不改变任何已有实际运行状态。
