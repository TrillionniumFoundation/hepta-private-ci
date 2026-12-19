# 生成器与共享策略交替接受：最小增益定理与接线合同

状态：纯数学、现有源码静读及已保存原件的数据核；没有执行模型、候选、AST、H 或修改 ref。
本文记 θ 为生成器块、φ 为共享策略块，g 专指递归 driver。旧接口 [I] 使用相反参数符号，角色不变。
现有 [J] 已证明生成核变化的联合残差，[L] 已证明固定核的策略替换；本页不重证它们。
新增内容只闭合两个接受谓词、最新完整基线、质量测度与增益链，不把一次 inner 扫描称为已运行交替训练。

## 1. 比较对象必须是同一个任务

冻结任务合同 D：原 train cohort 与初始混合权重、bank、外部 scorer、收益和费用单位/时点、风险准则、
H、STOP/forced FAIL、合法性、完成定义、创新联合 law、数值 profile 与参数布局。
本次有限实现采用八 train context 的等权根混合、η=1、H=2、合法 count/16、每 context 的73条规范路径、
失败净值−1及原 tree 的费用/评分规则；不是八个 CE 的算术平均。[T,I]
令 x=(θ,φ)，J_D(x) 为该完整根任务的 NDU；当前实际可计算的是冻结生成过程上的有限 entropic CE。
θ 固定保持条件生成/chance 核与规范路径内容，不保持 φ 改变后的整条轨迹概率 law。
φ 固定只固定115个参数词；θ 变后 h、原字节反馈、菜单及实际 F32 probabilities/counts 都可能变。

同一个外部输入可分别生成两套 latent；直接完整重建并评价同一根任务不要求数组坐标相同。
若想复用旧 critic、旧 Q 或旧状态缓存，须额外满足 [J §1,3,4] 的共同状态解释与联合核误差条件。
同摘要、同维度或权重近不能替代它。若换 scorer、η、初始权重或费用规则，须另标任务，不能相减冒称原 J 的增益。

固定与 φ 无关的规范路径测度 μ。定义
\[
 M_m(\theta)=\sum_{i\in\mathcal I}\mu_i q_{im}(\theta),\qquad
 C_m(\theta,\phi)=\sum_i w_i(\theta,\phi)q_{im}(\theta),\quad m=1,\ldots,4. \tag{1}
\]
当前 μ_i=1/584，实际 count 质量 w_i=n_i/8192；zero-count 路径仍计入 μ。
M 是固定 μ 品质，C 是策略加权品质；二者不同，也不彼此蕴含单调性。
完整规范索引、评分函数及 μ 必须跨候选相同；新 θ 的对应路径内容要实际重新生成/评分。
现有 content_summary 与 policy-only quantities 给出这些有限有理数，没有自然总体误差界。[T,I]

## 2. 两种接受谓词，旧 B 不改

维护最新已接受模型状态 x及其完整 checkpoint、当前 law、J 区间、M/C 和 D 身份。
候选 y 必须有有效有限区间 [L(y),U(y)] 包含同一个目标 J_D(y)，并定义
\[
 \gamma(y,x)=L(y)-U(x)>0. \tag{2}
\]
未知费用、不同目标/版本、不完整新树、域外候选、未闭合误差或区间重叠均不给式(2)通过。

**P：策略步。** y=(θ,φ⁺)，生成器全部原字不变；验证实际 actor/合法整数 counts 与完整新 law。
接受需式(2)及 M_m 非劣；在本次固定 θ/μ/规范内容的合同下，后者是四项精确等号。
非劣也可由共同有效区间 L_M(new)−U_M(old)≥0证明；两个重叠区间不能自动证明等号。

**G：生成器步。** 从刚接受 P 后的 x'=(θ,φ⁺)出发，y=(θ⁺,φ⁺)。
φ⁺全部460 B原样冻结；θ的改变必须真实重建 initial/head/flow、反馈、菜单、评分和整树法则。
接受仍需原 CE 严格门与原 B：全部规范路径结构完成，四项 M_m(θ⁺)−M_m(θ)>0；比较对象是 x'。
不能使用 P 前的旧 φ、旧 tree 或旧 CE 作为 G 基线，也不能只重算质量而沿用旧 actor counts。

原 B 对四项采用严格正增量，因此 P 的 fixed-μ tie **确实不通过旧 B**。
新 P 是独立、显式类型的接受规则；G 继续原 CE∧B。历史四臂/九源/原 round 结果不改。
某 M_m 已达1时，原 G 可能永久 HOLD；本文不证明存在能过原 B 的 θ⁺。

HOLD 保已接受的模型/评价状态；已发生的候选 CPU、wall、失败/pending 等真实账仍追加，不填零或回滚。
当前 J_D 的原 depth fee 不包含离线920搜索费用；本页不声称包含训练/搜索支出的部署总 NDU 已提高。
若这些支出影响同一任务的剩余 budget/clock，必须增强实际状态、重算费用和根值，不能沿用免费的旧基线。

## 3. 最小交替增益定理

**命题1。** D 与 μ固定，每个实际接受块满足上一节同域条件，所用数值界同时有效，
J_D有限，M_m∈[0,1]。令 x_0,…,x_N 为按执行顺序接受的完整状态，γ_k=γ(x_{k+1},x_k)>0，则
\[
 J_D(x_N)-J_D(x_0)\ge\sum_{k=0}^{N-1}\gamma_k>0\quad(N>0),\qquad
 M_m(x_N)\ge M_m(x_0). \tag{3}
\]
每次 G 接受使四个 M_m 严格增加；P可以全部相等。
一轮 P、G均接受时增益至少 γ_P+γ_G；只有一块接受时只有该块增益，不虚构另一块零成本成功。

**证明。** 有效区间给 J_D(x_{k+1})−J_D(x_k)≥L(x_{k+1})−U(x_k)=γ_k。
相邻完整状态差相加即式(3)；M的非劣/严格正条件沿同一接受链相加。
证明不使用凸性、梯度、逐节点最优或参数可粘贴性；候选产生方法不改变这条充分条件。证毕。

若 J_D≤J_max，则 Σγ_k≤J_max−J_D(x_0)，接受值有界单调时其标量值收敛。
只有另有统一 γ_k≥ε>0，才能给接受步数≤(J_max−J_0)/ε的界。
严格正但趋零不证明有限终止、参数收敛、块驻点或联合全局最优；有限扫描失败不证明无改善候选。

**当前CE数值门。** 旧core包住 Q32叶净值的CE，原有理叶值到最近Q32的误差≤2^-33。
若 |R−R_32|≤e，则 e^{-ηe}E e^{-ηR_32}≤E e^{-ηR}≤e^{ηe}E e^{-ηR_32}，
故 |CE(R)−CE(R_32)|≤e。实际可用的未量化增益下界为
\[
 \gamma=L_{32}(y)-U_{32}(x)-2^{-32};\quad
 L_{32}(y)-U_{32}(x)>2^{-32}\Longrightarrow\gamma>0. \tag{4}
\]
这是源码 improvement 的原门，不降阈值；“>2^-32”不表示扣余量后的γ有同一个正下界。
一般g_y/g_z递归NDU不能直接套此cash/1-Lipschitz结论，须另有该算子的真实误差区间。
已提交 affine-yz shadow及[A]只支持明确有限算子的条件比较，没有把当前CE训练改为一般BSDE。

## 4. 两个能直接检验接线错误的反例

**反例一：旧outer基线可错误放行一次退步。** 一层两合法动作A/B，每项count≥1且sum16、η=1、费用0、全部结构完成。
四模态质量各分量相同为q，因此原 joint quality Σq_m/8+min(q_m)/2恰为q。
旧θ在A/B的q为0、1/2；新θ⁺为1/2、1/4。每个固定μ=(1/2,1/2)品质从1/4严格升到3/8。
φ_0=(7/8,1/8)，φ_1=(1/8,7/8)，即count为(14,2)与(2,14)。令t=e^{-1/4}∈(1/6,1)，三个partition为
\[
 Z(\theta,\phi_0)=(7+t^2)/8,\quad
 Z(\theta,\phi_1)=(1+7t^2)/8,\quad
 Z(\theta^+,\phi_1)=(t^2+7t)/8. \tag{5}
\]
Z_P<Z_G<Z_0，因为8(Z_G−Z_P)=(1−t)(6t−1)>0，8(Z_0−Z_G)=7(1−t)>0。
故G候选比最早基线的CE更高、B四项也更高，却比刚接受P后的CE更低。
只比较旧outer baseline会破坏式(3)。这是解析构造，不是对实际样本失败路径的猜测。

**反例二：fixed-μ tie不保证策略加权floor。** 同一固定两动作生成器：
A四品质(1,0,0,0)、fee=1/4、净值−1/8；B品质全0、fee=0、净值0，均完成。
策略把A的count从14改为2，μ四品质完全不变；partition从(7e^{1/8}+1)/8降到(e^{1/8}+7)/8，CE严格提高。
但text的C从7/8降到1/8，违反事前κ_text=1/2。式(2)+fixed-μ不劣不能替代floor门。
此例保持自己声明的费用合同；不冒称它是当前H2某条实测路径。

## 5. 若加入策略加权质量下限

在候选选择、读取选后eval之前，冻结κ、品质定义/失败处理、measure、初态scope、适用cohort/目标总体及阈值来源。
使用式(1)的C时，P、G每次提交前都须按各自新完整law验证
\[
 C_m(y)\ge\kappa_m,\quad m=1,\ldots,4. \tag{6}
\]
精确有理数据直接比较；只有有效区间时取L_C(y)≥κ。未知不能填0或以中点放行。
population混合floor与每个固定初态各自floor不同；后者逐初态核，不能用总体四行替代。
外部绝对阈值、阶段开始冻结的baseline floor、预声明逐次C_new≥C_current规则，也必须分别标明。

**命题2。** 初始状态满足所声明floor，且每个被接受P、G均核式(6)，则整条接受链可行，式(3)仍成立。
证明是初始可行与每次新状态准入的归纳；原strict B不承担式(6)的证明。
初态不满足绝对κ时另标恢复可行性任务，不能把未可行基线写成已可行的改进链。

对已选winner再按事前冻结floor验收、失败HOLD，只保证这一候选可行，不等于找到floor约束下最佳920项。
若扫描内先排除不合格项再选择，须另冻选择器源码/规则/预算，不能改写此次已完成选择。
当前1aa2只报告C、没有κ或floor谓词，所以本次没有“新floor已通过/失败”的历史结论。
若部署中逐历史重规划，须接[F]的可观察条件质量承诺，不能每一步重置root κ。
本页离线完整根law验证不凭空生成该动态owner接口。

## 6. 共享参数与有限样本的结论范围

[J §2,4]、[L §2–4]的局部替换条件覆盖真实可达状态，不证明115词共享网络能实现逐节点最优表。
固定θ时，72个actor输入的增广矩阵Z为72×23：h16、remaining/2、(2−remaining)/2、mask4和bias1。
精确rank18、h列rank16、末七列rank2见[R]；五个关系为mask_m−bias=0与两个remaining列之和−bias=0。
每个动作的实仿射预激活落在18维列空间，五行映射rank90、核维25；这不是softmax/count映射或全状态类的维数定理。
本页独立核72行常量关系及40种完整输入；18阶子式/RREF的完整rank复算沿[R]，没有重跑rank算法。
同一实际输入必给同分布；不同history摘要不能让NN看到差异，也不单凭摘要碰撞证明损失。

即使忽略NN，两个预先限定的两点更新块也能停在其联合类的非最优点。这里只取Θ={θ_0,θ_1}、Φ={φ_0,φ_1}，不称它们穷尽整个D16两动作类：
θ_0的q_A=1/2,q_B=0；θ_1的q_A=0,q_B=1；四品质均为q，费用0。
φ_0=(7/8,1/8)，φ_1=(1/8,7/8)，令x=e^{-1/2}。
从(θ_0,φ_0)只换φ，partition增6(1−x)/8；只换θ，partition增(1−x)(6−x)/8，均使CE下降。
同时换为(θ_1,φ_1)却使partition减7x(1−x)/8，四个μ从1/4升1/2。
严格交替拒绝两单步不排除联合好候选；命题1只证明已接受链改善，不是联合求最优定理。

全部有限原件精确，只意味着冻结样本/生成器/策略计数law的数值闭合。
若另有同时覆盖所选候选的|J_pop(x)−J_D(x)|≤e(x)，总体增益下界才是γ−e(new)−e(old)。
品质也须相应覆盖；小训练损失、同η、deterministic开关或本次选后eval正差不能提供该统一界。
共享θ变化后的自然encoder充分性、真实decoder/scorer误差和连续控制离散化，仍用既有误差链单列。

## 7. policy920原件对新合同提供什么

已完整Git读取并逐字核五份实际原文：[R0]result、[R1]selection、[R2]evaluation、[R3]word_diff及manifest。
result报告920/920、66,600 actor、6 reference；不是本页重新运行。manifest身份/所用字段与另四件一致。
selection的best-all=855/coordinate106，best-bias=919/coordinate114，train完整584counts及CE区间相同；
固定μ四有理数相同，strict_positive_B_passed=false，deployment_accepted=false。
本页没有独立收齐60件、重评分媒体或复演920候选，完整归档验收另记。

106=4×22+18是STOP行text-mask系数，114是STOP bias；两个原词均c3998c3b，新词均9a8c803f。
从真实word_diff精确解码，两编辑的实数参数差同为2147483709/2147483648=1+61/2^31，不是恰好实数1。
在mask_text=1域，两者给同一实仿射STOP偏移，但F32累加顺序及随后量化不保证逐字同。
它们都保留原非零输入权重，仍是状态相关actor；新增编辑不是新增反馈特征。
本次inner改善不能当作joint策略超过同生成器静态策略、或共享类最优的证据。

evaluation原文给出selected-all的策略加权text品质差−76591/8149729280，固定μ仍相同。
这是选后报告的精确有理差，不返回候选选择，也不据此事后选择κ。
它展示式(1)两种测度的区别；本页没有新生成器步实际结果，不能填式(3)的第二段增益。

## 8. 最小后继合同与源码接点

| 项 | 必须冻结/核验的字段与行为 |
|---|---|
| 方法版本 | 新alternating-policy-generator方法；P的μ非劣/等号许可独立标记，旧strict B原样保留 |
| accepted_state | 同一D、完整checkpoint/layout、θ/φ块SHA、当前train tree/interval/M/C、来源终态；每次整体提交一个新版本 |
| 参数块 | 115 policy词是字节[57088,57548)；P核外部3,308,032 B原样；G核这460 B原样，全参数finite/原盒 |
| layout与来源 | baseline_layout内部SHA仍为旧dfa478；用它核结构/旧来源，再独立核新selected完整SHA ef11b38c9b2db74c51930b042ece9f682d333faf52c8dfce958d58ab7334fee2，不能混认 |
| P实际验证 | 同θ规范内容/费用/μ身份，原F32 actor和count重放、完整新law、原严格CE门；不从旧p或目标counts造结果 |
| 信息集 | actor仍为h16＋remaining两项＋mask4，同输入同law；action/chance联合律沿D，不引入target或hidden innovation作为policy输入 |
| G实际验证 | 从已接受P的checkpoint加载，显式排除policy参数更新；保φ对h的真实链式依赖，不detach成另一surrogate |
| G重建/基线 | 重做同train完整生成/评分/actor/合法菜单，废弃旧θ内容缓存；比较最新P后状态，原CE∧B不可省 |
| optional floor | 预声明κ、measure/scope/失败品质；P和G各核新law；未声明为null而不是默认通过 |
| 失败/HOLD | 保模型版本、记录实际成本/错误/unknown；partial扫描/媒体或未核误差不提交 |
| 选后eval | 选择冻结后报告；新θ的eval也须新生成，不能沿旧树或根据eval换winner/步长/κ |
| 资源/状态 | 新组合源码/调度/总树数/输出/时间独立冻结，不能把已跑inner与旧四轮额度拼起来称原预算 |
| 实际范围 | 当前inner有实际来源；新G源码另行准备，本页未验证其执行；没有自动部署/owner写权限 |

I的selection/checkpoint/word_diff可作P输出；旧W每臂重新initialized、旧M.propose更新全部SHAPES，不能直接充G。
最小实现差额是：从accepted checkpoint加载、显式两参数块、G重建且对最新baseline验收、整体更新同一评价状态。
不需另造局部最优oracle来宣称此接线完成；候选优化器、全域critic和自然总体保证仍各自独立。

## 固定来源与实际审阅范围

[J] JOINT_MODEL_POLICY_IMPROVEMENT：6925356adbc596d4a3f064b65b810f79d42e5338，190行全文，本页复用§1–4/6。
[L] LOCAL_POLICY_SWITCH_GLOBAL_NDU：c268834fd0ff8c61260dbb7e1b2330cbf3486b06，123行全文，复用§2–4/6。
[F] 质量承诺附录9d380d1b4cd3ccf9bf42aaef28d087e217df1b6a；公开occupancy合同4ef0d8b8fd43e93c0803b8e4fe1d1bb6729f2717；沿已审条件，不重证。
[A] affine有限步policy比较bd066349e26d69959e02e283f3927f1e01ae52dd；只用于明确有限affine域。
[I] policy-only源1aa2b4939347819ecc38388c1aa908db726eac60，最终合同50b9a72d825a21c3214500ace783c025dde6102e；接线稿ef60495a36e08d82a252141de6074f3915f409b9，89行全文。
[M/T/W] model9c47234440eebd7d399b041f74fb47a5571bd6a1／tree a7a224d1490d709f61f760cd1213bbcb05403793／worker a7e901fa7fa4546aee798c36ef16d050a97bdc60：沿既有完整审阅，本页复用角色与实际接口。
[R] rank正文ceaccc0a53e43029361b72e3be1d5fb8553d9e29，exact a8f1fb368643567b2b9ae89e91d04c15b3da8926，72原词2fb707efa2563f85903cebce47b9948a7d13e19e。
[R0] result41cc00eeb4114dbbd632c24fd472c9888f13fb81；manifest835e84ccf34e3716e31287fe39b1e36964955c2b。
[R1] selection766ac9fd7e4d8ebb0f2f99ce34293cececfabb31。
[R2] evaluationeb246aec098e3dea2f159028dfcc0f48a10c74dc。
[R3] word_diff feb6b55e44e4ac65f0ae774f512a699ff2969585。
