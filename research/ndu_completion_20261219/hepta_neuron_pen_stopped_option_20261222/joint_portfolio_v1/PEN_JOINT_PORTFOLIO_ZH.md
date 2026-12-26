# 可中断 PEN 的联合输出 portfolio：共享预算与一个全局递归效用

## 1. 本次真实接点和结论边界

本稿的祖先是 production commit d1c91705aead6a68ed77806f51ce77954ab93ed9 上的 PEN trace，再接固定 point-state 候选索引 1477295478a6829dcff3fc0633903ab320160ea8。后者是本包的直接源码父，不把它猜写成已经存在的正常 commit。原 predict、trace、point 内部算术一字不改；只增加双输出管理器、一个有限精确 DP 和新测试。所有本包候选尚未编译或执行。

解决的缺口是：两个输出各自可停，并不等于可以安全地共享算力预算、分别贪心，或把两个局部 CE 加起来当全局 NDU。真实执行必须共同决定下一次推进谁、何时为谁支付 readout，以及如何保留另一输出的完成费用。前缀 trace 也不能作为免费的未来 decoder oracle。

本包区分三个对象：
- **真实执行对象**：两个固定模型/输入的 point sessions，一次只推进一个 point；Emit 只在支付原 48→10 head 后产生输出，并永久关闭该 session。
- **一般数学对象**：同一过滤下、完整可拼接 stopped-option 算子及一个全局 NDU。证明有明确成立条件。
- **最小可运行 DP profile**：给定的精确 count-table 仿射效用，两个 mandatory outputs，有限资源。真实任务效用、物理价格、controller/encoder/加载/IO费用仍为 unknown/null；不据参数表编造准确率或全模态最优。

## 2. 联合状态、时钟与可观察信息

令第 i 个输出的状态包含模型/输入身份、已完成 point 数 k_i、24维 voltage/filter/sum/last、decay、reset 事件、stage、是否已经付费 Emit、已付费输出及本地操作账。共享状态还包含剩余全局资源 b、期限/模型时间 t、所需风险/累计支付状态 r、策略可见的 belief π，以及固定的数值 epoch。所有对未来 law、效用或菜单有影响的量都必须在状态中，或证明可被省去。

PEN 当前固定模型和完整16-byte输入的 forward 是确定性计算；所有输入在 start 时已知。未计算的未来不是新增 Brownian 噪声。标签/真实目标不是策略可见 state。若实际业务为分期揭示输入、随机 decoder 或 latent label payoff，应另给可见过滤和条件核；不能将训练标签或未来观测塞进 policy state。

**时钟是本次不可省略的新条件。** 当前 session 被暂停时，未选输出的 voltage/filter 均冻结。因此本源码是串行计算调度。若将它嵌入连续时间过程，合法解释之一是受控局部时钟 τ_i，dτ_i=α_i dt，未选 i 的 α_i=0，选择一个输出时只推进其局部时钟；PEN profile 的局部模型增量为固定 .2f32 字。它不自动等价于所有神经元在同一物理时间持续漏电/衰减的并行 ODE。后一模型必须在选一项期间同时更新其他项，或证明暂停等价并计其费用；不能忽略这部分动态。

即使 Emit 的虚拟模型时间为0，其480 FMA、24 feature divisions及物理运行时间也非0。一次序列中所有 admitted actions按顺序保存，供后续统一效用/资源对账；仅终末 k、总cost通常不足以重建带时间折扣的价值。

## 3. 输出 terminal utility 与全局 NDU

所有 mandatory outputs 完成时，设已付费输出为 o=(o_1,...,o_m)，统一终值
\[
G(s,o)=\sum_i w_i u_i(s,o_i)+\Psi(s,o_1,\ldots,o_m).
\]
w、单项 utility 的单位/可测性、交互 Ψ 都是合同参数。失败、截止、无合法继续动作各须给自己的 bounded terminal value，而不是丢弃该支或默认0。若 early Emit 使用 sum/8 的前缀 decoder，应以那个实际输出定义 u_i；不能继承完整8点模型的 accuracy。

在仓内 NDU 定义的选定 profile 下，令每动作 a 的完整停止段产生条件算子
\[
\mathcal B_a(s;\xi)=Y_{\tau(s)}
\]
其中 ξ 是该段结束时有界可测 continuation，Y 解同一 driver、同一过滤、完整噪声/正交项合同的 stopped recursion。reset、期间资源支付和观察时序都在段内。具体 BSDE 形式、唯一性/比较性以及 bounded J(0)、L_J 等沿用已发表停止算子条件；不能只提交 endpoint/duration law。

Emit i 可以产生可见 o_i 并转到其余输出的状态，或在所有输出完成时到 G。已经计入 G 的单项输出效用不得在 Emit 又重复奖励。若把 Emit 支付作为瞬时平移或把 resource cost从 utility中外提，还必须是该 driver 允许的变换；一般非线性 f(y,z) 不承认任意现金平移。本包小 DP 明确提供动作仿射变换，不冒充一般 driver。

root 输入测度 μ 是另一层合同。两个实际输入/八个公开 fixture 只是机制检查，既非总体μ，也不能替代固定P/C或heldout评估。根同μ四个约束不因此变成逐状态矩形集合；不得在每个时刻独立重选最坏 μ。


## 4. 有限联合 Bellman 定理

**假设。** 固定模型、utility参数、epoch及初始信息状态。可达联合状态是有限 DAG，存在整数 rank，任何正概率继续支都严格下降。每个联合状态有有限的、信息可见的动作菜单；动作包含所有必要条件资源分配和规定的有限彩票。每个动作给出完整下一状态条件核与已定义的 \(\mathcal B_a\)。满足：
1. 对同域 continuation，ξ≤ζ逐正支成立时 \(\mathcal B_a(\xi)\le\mathcal B_a(\zeta)\)。Lipschitz条件本身不能替代此比较性。
2. 同一过滤/driver 的停止 tower 与按可见历史拼接成立，动作后的私有模型/资源状态确实为下一状态。
3. 资源可行性按每个正支闭合。对于 pathwise资源，\(c_a(\omega)+b_a(\omega)\le b\) 逐分量；若目标是期望/条件矩约束，则菜单必须包含上一条件预算定理中的完整预算分配，而非把根门变成局部门。
4. 所有 terminal及访问的 continuation 有界，forced deadline/failure也完整包含；至少有一个合法终止策略。菜单只能包含实际可执行的动作，不能使用未支付的 decoder 值。
5. 行动选择和下游策略共享同一联合状态，不能从多个互不一致的模型表拼出虚构状态。actor/critic改变参数时需新epoch或既有两时间尺度漂移验收，不能在本次DP中途换表。

则在固定已核菜单目录 C 上，
\[
V_C(s,b)=
\begin{cases}
G(s),&s\text{是强制终端};\\
\max_{(a,b_a)\in C(s,b)}
 \mathcal B_a(s;V_C(s_a,b_a)),&\text{其他状态}.
\end{cases}
\tag{1}
\]
最大值存在，且有信息可见的确定性选择器和合法拼接策略达到它。它是**该目录**的最优值，不是任意 generator/神经权重的全局最优。

**证明。** 按rank归纳。终端唯一值是已给G。固定非终端s，任意合法目录策略的首动作a及条件分配已在C中；每个正支后续值由归纳≤对应V。比较性给整段值≤该动作备份≤式(1)。反向取有限菜单最大动作；对每个正支选归纳已存在的最优下游策略。可见状态和完整分配使这些策略能拼接，正支资源不超限，停止tower把组合值等于式(1)。归纳结束。若连续预算分配未离散成有限菜单，不能仅用“sup”偷换达到；需另给紧性/闭图/上半连续性等存在条件。本源码只用有限 pathwise 计数资源。

关于随机化：上面只覆盖菜单中已声明的彩票。一般非线性NDU下，把两个动作的价值直接线性平均未必是其随机化的条件价值。若 action-lottery 具有实际公开随机源、完整条件law与资源支出，可作为新的动作重建算子。在本包仿射期望 profile、逐支资源可行且没有附加平均约束时，独立彩票的值是合法确定动作值的凸组合，因此不超过最大值。不能把这条简化推广至一般 f(y,z) 或仅平均资源约束。

## 5. 共享资源预留定理与真实代码对应

操作资源有15个分量，不把MAC和所有物理费用混成一个数。BEGIN、POINT、EMIT均取直接父 point kernel 的固定向量。POINT是24次可能hit的最坏界，Emit固定head费用。设r个输出尚未Emit。

- start 在任何模型操作前要求余额≥2 BEGIN+2 EMIT；两个constructor的实际begin费用分别结算。
- Refine i前必须余额≥POINT+r EMIT。
- Emit i前必须余额≥EMIT+(r−1) EMIT。
- 先将当前动作上界从remaining移到held，然后调用选中child一次；只在完整核对actual used增量非负且≤预约向量后结算。实际已花部分进入used，未执行部分返还remaining。
- 有数值错误时仍保存已花前缀，portfolio关闭；未知/不合合同增量保持held，不能当成0返还。这是假设固定child符合其已审上界的保障；对任意违反上界的外部黑盒，事后检测本身不构成事前资源保证。

**归纳证明。** 正常Ready状态初始remaining≥r EMIT。Refine扣实际δ≤POINT后余量≥r EMIT；Emit扣实际δ≤EMIT后余量≥(r−1) EMIT。始终limit=used+held+remaining逐分量。模型算术在调用点记费，拒绝在该调用前发生时不新增数值费用。每个child至多8 Refine+1 Emit，联合rank \(\sum_{i:\mathrm{open}}(9-k_i)\) 严格下降；最多18 admitted动作。重复Emit/已关闭输出Refine/余额不足不调用child；带记录的API尝试另有40上限；之后每次调用固定拒绝，外部调用者仍须限制总调用次数，不能把无限次便宜拒绝当成0费用。数值失败进入独立终端，不凭尚有head储备宣称产生了有效输出。

代码中的child full-pass limit只是私有 ceiling，不能让两个child各自花完整份预算。manager没有可变child出口、clone、恢复或余额重置；只能对只读view进行观察。view/日志/DP查表/controller本身也有操作和存储费用，本包不把它们标价为0。physical clock、价格表、加载/调度/IO及head外decoder费用未知，故只能报告已计操作分量，不能写完整physical-budget pass。

## 6. 可计算商状态与本包仿射 profile

固定两模型与两个完整输入，暂停未选child，且模型无外部可变依赖时，对每个k，child ready状态唯一；Emit结果也是该前缀上的唯一付费readout。真实完整state仍留在manager。若terminal utility **确实**只由(k_0,k_1)表给出，stage变换和未来菜单只依赖这两个计数、paid mask与剩余总point数，则DP可以使用商状态 \(z=(k_0,k_1,m)\)。

证明不能只说“同k”：需把payoff、未来核/算子、资源、菜单全部投影同值。固定独立前缀证明数值state唯一；实际已花resource是k和paid的函数。当前profile额外规定terminal表、仿射动作和总point帽，所以其未来价值也相同。不同动作顺序的过去已花效用可以不同，但在相同后续状态之前都构成正斜率仿射前缀变换；这保持后续argmax。恢复根值仍须保留动作顺序，不能仅查终末k。

若utility依赖实际logits、reset时刻、隐变量belief或截止物理时间，则表必须逐项绑定这些真实量，或恢复相应state。付费离线构表可作为校准数据，但不是免费推理预算；以当前请求标签生成一张表再运行actor不是合法的无标签策略。本包真实任务表明确为null。

最小source采用 \(G=T_{k_0,k_1}/64\)，整数\(|T|\le2^{30}\)，非负费用单位也为1/64；Refine备份\(d y-c_R\)，d∈{1,1/2}，Emit备份\(y-c_E\)。两个输出mandatory，各k≤K≤8，总Refine≤B≤2K。所有未Emit的动作由上述shared cap约束。

用共同分母\(64\,2^B\)存储精确值；终值整数乘\(2^B\)，每次1/2备份必须整除2，否则明确reject，不能悄悄截断。剩余正支最多B次折半，故所有合法profile整除。最坏18动作、数值上界小于\(19\cdot2^{46}<2^{51}\)，checked-i128远足够；没有F64值冒充精确比较。最多324 slots/states、1296动作候选，固定顺序R0,R1,E0,E1择最早最大值。数学max因d>0有比较性；并非通过一个误差小的Lipschitz估计取得。


## 7. 独立贪心和逐输出 CE 的失效，不是模型噪声问题

即使没有随机驱动，交互项已足以使独立贪心失败。固定两个输出各可在k=0/1 Emit；单项基础utility分别从2升到3；共同终值在两者都Refine时另扣4。每次Refine与Emit均扣1/64，最多两次Refine：
- 不Refine：\(4-2/64=127/32\)。
- 恰一次：\(5-3/64=317/64\)，为最优。
- 独立贪心都Refine：\(2-4/64=31/16\)，反而更差。
这是明示的合成interaction，不是原PEN标签质量，也不由八行输出推得。固定tie规则选R0,E0,E1。

即使Ψ=0，共享预算也会破坏独立选择。第二个profile的联合terminal为\(4+k_0+2k_1\)，k_i∈{0,1}，总Refine最多1，无utility费用。独立都会Refine；联合可行最优必须选输出1，值6。先给输出0花掉唯一point再看输出1的收益，最多得5；余额不足不能由局部最优“借未来预算”覆盖。

第三个profile有全局折扣：发生一次Refine时continuation乘1/2，Emit各扣1；有一个Refine后terminal=8。先R再两个E值3，先E再R再E值5/2。模型终末输出/总point/head个数相同，动作顺序改变全局递归价值。把两个局部终值相加或只保存总费用不能重建它。

更一般地，固定η entropic也不支持任意边际CE求和：令X取±1等概率，两个目录中Y分别等于X或−X。两输出各自的边际law/CE相同，但联合G=X+Y的CE分别为\(-\log\cosh(2η)/η<0\)与0。只有在明确的条件独立、可分离terminal/费用、独立可行菜单及无共享时间/预算耦合下，指数矩因式分解才给出相应可分离形式；权重w_i还会改变各项有效风险参数ηw_i。

因此独立贪心成立需要整个动态问题可分离，而不只是单项utility可相加：状态转移、约束、deadline、cost、driver及可观察信息都须相应分解。Merton资产组合闭式解还要求其原市场/自融资等条件；PEN output不是可交易资产，本接口不声称已满足这些金融假设。

## 8. Oracle与真实路径检查的固定范围

新增三Rust测试，原测试不重跑：
1. 全部三个固定profile的40个合法商状态，独立枚举完整动作词，共88个终末候选，逐状态核DP的精确值与首个最大动作；这独立于生产DP的反向缓存。根完整动作词分别14/8/8。另直接核独立贪心及动作次序反例。
2. 使用原模型原字节与原rows最前两条ID0/1。理由仅是预先固定最小两个真实输入，不按标签或未来收益挑选。执行profile1选出的R0,E0,E1，确认只推进一个point；每个Emit各产生一次head，两个未付费输出一直为None。再以四个独立付费child端点覆盖两输入各k=0/1，选中前缀的10个logit词逐字比较、spike与全child view一致；四端点全部费用另计，不能伪装免费构表。
3. 错输入/缺head储备、绑定错总预算、跨输出预算耗尽、已Emit输出再Refine、全关后调用、40调用帽与真实首cell数值失败的账；失败保留部分操作，不返还已执行工作，不产生有效输出。

单独JS oracle只使用既有BigInt有理库，枚举这些40状态/88动作词而不调用Rust DP、PEN、模型或标签。Root可先执行一次并保存完整40行，再与真实Rust JSON逐行比较case/points/paid/action和同分母整数值。这不是又一个训练实验，也不替代真实Rust编译和路径验收。

真实测试费用按被冻结源码可预先精确列出固定项：3次模型加载（其中1个已有固定projection-error变体）、10个child begins、4个完成point及1个首cell失败point、8个付费head。固定数值操作为 normalize10、decay10、projection97、table192、sigmoid192、shape96、headFMA3840、feature divisions192、cells started97/completed96、points4、boundary finite words384。hit ln/exp/expm1各以实际hit数计且≤96。加载3×48个softplus，分支实际exp/ln1p≤144。没有调用原全树predict/完整trace，没有免费原reference forward。

DP实际Rust计划是五次solve：profile1三次、profile2/3各一次，共80slots、72states、18terminal、104backups/subtractions、28products、4halvings、50value comparisons；数字validation/分支/查表/日志等控制工作另记，不把所列算术当总CPU指令。JS另有其独立有限计量。实际elapsed、内存、Owner/compiler/runtime身份与全部输出仍未取得；后继使用隔离crate/target，不修改当前活动Native树。

## 9. 真实任务接入的必要材料与停止条件

真实usage需要事先固定：
- 模型/输入/decoder/profile/数值epoch身份；各paid prefix的实际output及reset时刻/操作账。
- 一个可观察且量纲一致的terminal utility/交互函数或有误差界的条件critic；用于训练/校准的label不进入部署policy参数以外的实时state。若只有拟合误差未验证，保留参数化结果。
- 完整全局driver与segment filtration/time合同、forced failure/deadline值；当前串行冻结模型和真实连续并行过程之间的等价或误差。
- controller、decoder、encoder、model load、RNG、通信等物理资源及价；若成本能以非负价格向量和独立overhead包围，再给实际物理预算门。不能拿操作账差值冒称总费用优势。
- 根同μ硬门的完整条件预算/信念状态，或直接完整根评价。根静态重加权集合不可由逐时刻独立inf代替。共同输入依赖费用会重加权根entropic测度，不因“两边都有”就自由抵消。
- 算术失败、来源变化、合同不符、预算不足均停止接受；不换样本、调阈值或把失败支条件化掉。

当前source提供真实可中断调度接口、严格shared操作预留和可复核的有限仿射DP，而真实多模态任务utility/完整physical成本为null。固定generator的控制优化和神经参数训练严格分开；后者必须重建或有界控制law漂移、资源正支和critic误差，沿既有两时间尺度定理重新验收，不能复用本次参数表最优结论。

## 10. 精确来源

直接源父/差分逐件见 SOURCE_BINDINGS.json；原NDU含义来自固定NDU_FBSDE_SPEC.md（d7ecc62df03eb1cf9456787b5cc7d916c414b258）及已核内部NF稿，非SSRN摘要。停止算子条件使用本项目停止桥接source a5cf8a07703a993c5b2ae05c5368f73ab6fcb687 / actual5831f971882a1abd851f056bb004de94cd2ea25a；条件预算目录75e5a6617b6c932efc24c1409ba915fa339cbd56。上述actual是旧检查已运行的来源事实，不为本包新代码预填实际结果。

本包source-only：0编译、0模型、0JS候选执行、0H/宿主写、0ref。Root后续独立审阅与执行；新检查不得回改旧trace/point/科学结果。
