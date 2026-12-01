# 冻结后的诊断阶梯：State / First-Passage / Reset / Terminal / Belief / Q / NDU

状态：DRAFT。此页设计有限、分层的解释工作；当前0新数组、0新DP、0新模型。诊断不增加主检验，不选候选，不向本研究训练回传数据。

## 1. 先固定语义，才谈消融

本研究的任务是原own-law deadline sign(X6)。动作ID为0STOP、1WAIT、2READ、3REPAIR、4SUBMIT0、5SUBMIT1。Q147只控制WAIT/READ/REPAIR；B49决定原terminal score，所有三臂共用它。

SUBMIT0/1不自动等于真实金融Call/Put；是否对应真实payoff、到期与执行规则必须另外有源合同。把target改为ever-hit、把REPAIR改为latent reset、把full latent class给网络，都会改变信息结构或问题本身，不能包装成同Q147权重消融。

原85=43 public+33 mass+9 bank，H49是既有encoder表示加常数。33mass是模型自己stored-table law下的filter；bank的zero-based index7（85输入index83）已有deadline方向概率。那不是从未来外部真值偷读出来的标志，也不是本轮新发现的特征。新事件记忆若不在85里，就不能仅改readout得到一个凭空增加的观测变量。

## 2. 可以直接复用的诊断，不再计算同一问题

| 模块 | 已有原件说明 | 不能从它推出什么 |
|---|---|---|
| State alias | 原160world全417word分组，最优动作集合交集无空组 | 不证明连续状态全无alias，不证明线性可表示或小球可行 |
| FP / reset | 原4840的2880对照、320同tick sensor REPAIR、公开事件记忆机制已完成 | 不证明当前H49丢失历史，不把endpoint与ever-hit当同一target |
| Terminal方向/置信 | 原SIGN/CONF/FULL的160world反事实已完成；方向改善可与置信导致坏占用并存 | 不是B49可行权重解，也不是样本外保证 |
| Q / loss | 原RAW/ALIGNED拟合loss更低而NDU更低；旧6592完整前缀已负面 | 不支持只用训练MSE验收 |
| 有限policy cell | FIXED48与旧GD紧界对原32图的条件同策略证书 | 不支持新世界策略相等或市场收益 |
| 新完整函数树 | 两个公开制造law的Bellman/RN85/fee原件已通过root读回 | 不自动资格原NumpyPolicy算序、当前H、真实wrapper或原state-space数据 |

这些资料可以用于提出假设和核源。不再重跑旧2880、旧SIGN factorial或旧full417 census来凑新证据数。

## 3. 主三臂中免费得到的识别边界

所有臂共享law、原完整states/masks、H和B49，所以：

- 一个固定状态的belief、terminal score和posterior误差完全相同。若报告的“belief MSE”随臂变化，只可能来自加权占用或错误接线，不能叫B49被训练改善。
- 新Q可以改变WAIT/READ/REPAIR及何时终止，从而改变曝光的状态、费用、读数失败和末端错误。要分开报告旧KEEP占用加权和候选自身占用加权。
- 同一原始score的small loss不等于closed-loop好；优先看候选自身动作诱导的完整回报。
- 若所有已评价世界上D/G动作与值相同，这只是该有限样本一致；不能从全0差值的无显著性推全域等效。

主评价已存每个arm的scores、actions、values、occupancy、原图、费用和exact证书，因而不需要新模型前向就能做以下既定分解：

ΔV = Σ_s d_candidate(s) A_KEEP(s, π_candidate(s))。

这里A_KEEP(s,a)=Q_KEEP(s,a)−V_KEEP(s)。分支费用必须保留Σ_j P_ij(V_j−fee_ij)，不能在非归一weighted DAG上错误换成ΣP V−fee。非负、有限DAG即可用性能差恒等式，不要求精确行和1。可按WAIT/READ/REPAIR/terminal和tick分组，但组内贡献不是某权重或模块的独立因果效应。

每world输出：候选和KEEP各自完整utility、expected fee/读写次数、正/负优势贡献、tie与minimum margin、changed-action数、可达与未达状态数、exact与ordered-F64差。所有分组规则先写入source；不在看到最坏world以后换分组或统计显著性。

## 4. 固定16world的嵌套oracle诊断

完成并封存主评价终态与统计报告后，才可进入此阶段。只取潜在序列中前8个IID和前8个OOD；不是最坏例，也不抽新的随机世界。若它们未全部完成，则该阶段NOT_RUN或保留实际失败；不换其它例补齐。

仍沿同一已存graph、stored weights、费用和mask，0新H/head/训练：

1. **Raw policy**：复用KEEP/D64/G64已存的真实动作和值。
2. **SIGN-only**：对每个raw policy，仅在原本已选择SUBMIT0/1的terminal节点，从 {4,5}∩该state原legal mask 中选同own-law terminal reward最大的动作，tie取最低action ID。该集合因原raw已合法选SUBMIT而非空。STOP与所有continuations不动。因此到达这些terminal前的occupancy、费用、停时完全不变。精确收益差可由已存exact occupancy和同图terminal reward差求和，不重跑DP；F64显示值另列。
3. **Q-oracle with fixed terminal winner**：令 T(s)={0,4,5}∩legal(s)，其中0=STOP、4=SUBMIT0、5=SUBMIT1。T非空时，t(s)严格定义为原B49 source scores在T上的最低ID argmax；不是按own-law reward最大化，也不能漏STOP或忽略mask。允许动作集为 ({1,2,3}∩legal(s))∪{t(s)}。T为空时不加入terminal；全legal为空则原图不合格而非填造动作。独立exact Bellman在这个集合求最大值。它是固定terminal身份约束下的上界，不声称Q147线性可实现。
4. **Full action oracle**：在同一graph全部原合法动作上作独立exact Bellman最大化，保原fee/branch；tie亦固定最低ID以保留可重现策略。它给模型belief-terminal身份限制之外的own-law上界，不改变真实环境，不允许输入future truth。

每world至多两个新exact optimal DP，16world共≤32；三个raw policy共48个SIGN保存值运算。原build内F64 optimal已另外计入主评价，不能冒充这32个exact新pass没有成本。该阶段单独40CPU/60wall上限；具体源码和retain容量未闭前不能执行。

### 源定义与上界的严格量词

已完整读回原 value_graph.py（c4f8f2ce，11788 B / a668aacd…）：TERMINAL=(0,4,5)；strict_scores输出六列 (0,Q0,Q1,Q2,1−2belief,2belief−1)；evaluate先用mask把不合法动作置−inf，再argmax(1)，所以并列取最低action ID；其predicted_terminal亦在有序TERMINAL中先mask再argmax。这些是本定义的源依据，未执行数据。

若某个raw Q147头在state s选择了terminal，它必然选择上述t(s)：任何更高score或同score更小ID的合法terminal都会在原完整argmax中胜出。若选continuation，该动作已在Q,B动作集。前提是三臂共享且已资格的同一terminal score字、同legal mask、同动作顺序；单有B49参数字相同而算序/数值来源不同还不够。

于是原raw策略逐state属于Q,B的可选集；Q,B又是full的子集。在同一有限非负weighted DAG、同terminal reward和边内fee下，逆拓扑归纳给出

U_raw^exact ≤ U_Q,B^exact ≤ U_full^exact。

这里三个量均为同一保存图/策略在精确有理解释下的初值。左端不能偷偷替换成主检验的ordered-F64 utility；两种数值另列，任何F64不等式需要自己的误差证明。新增诊断的exact值不替换主统计estimand。

SIGN-only^exact受U_full^exact上界，但不一定受U_Q,B^exact约束，因为它允许改变选定terminal方向。三个gap不能未经证明相加作“根因占比”。score词不一致、非法或空动作集、图/费用来源不一致时拒绝该诊断，保原返回，不临时放宽。

| 保存观察 | 可缩小的解释范围 | 仍未排除的替代解释 |
|---|---|---|
| SIGN-only获益，原occupancy不变 | 当前被访问terminal处的方向选择损失 | B49线性可实现性、现实概率校准、未访问状态 |
| Q,B−raw明显 | 在固定B49和完整状态信息下，continuation决策还有可利用余量 | 原H49表示/147线性表达、预算、learning objective、runtime误差 |
| full−Q,B明显 | 原B49选定terminal身份限制了该图可达上界 | 模型law本身错误、需多少信息/参数才能修复 |
| margin很小且exact/F64差影响动作 | 数值鲁棒性是候选解释之一 | 不能从这个关联断言总体收益根因 |
| 同完整decision key且最优集合交集空 | 在这些已认证状态上形成精确表示冲突证据 | 不代表必须从root可达、不代表所有初值收益不可能改善 |

若做最后一行分组，只消费这16world已经得到的exact oracle集合与完整decision words；用最优集合交，不用任意单argmax标签制造tie冲突。它是事后解释同一测试集，不是第二次独立验证。此后这16world以及其余已揭晓test都永久进入development账。

## 5. State、FP、reset与belief为什么不能用一个臂全修

需要区分三个因子：

A. **可见信息/表示**：原85/H49，或明确新增joint event-memory schema。
B. **任务target与physical law**：deadline endpoint，或ever-hit；物理reset与sensor REPAIR。
C. **求解/训练方法**：直接构造或传统训练。

本主研究只改变C中Q147构造，并严格固定A、B。任何FP/reset假说必须先写清要改变A还是B，不能从主研究输赢推出它们已被修复。

若以后确立一个真正ever-hit任务，正确最小对照是先把同target、同观察、同reset和payoff给所有臂，再在原可见state与额外history-state之间做独立表示因子；每个表示下再比较同信息的方法。必须新的数据/端点/协议，而不是把已经通过的公开40policy事件例再算一遍。

sensor REPAIR只改变broken/read legality等状态，不自动清ever-hit flag；episode restart才可按新任务定义清flag。源中已有endogenous physical reset并不等于sensor reset。单一步骤行为相同也不能证明它们未来费用/观测等同。

在当前deadline任务，33mass已提供模型posterior，不意味着与真实世界校准相同。测试这种model error需要独立标签/事件来源。当前0/24 feed与旧quote不提供这样的新证据；不拿full latent state作为对网络的合法新输入后仍称weight-only。

## 6. Call/Put和真实模型的隔离

当前SUBMIT奖励是±方向效用，不包含完整交易行权、流动性、价差或真实资金风险。真实Laya/ScaleNet各自的wrapper、inputschema、checkpoint、当前quote与可用window必须独立闭合。不能把此三臂synthetic fit53结果借给同名Call/Put通道或真实当前训练。

有监督标签不可用时，最多说明source-defined conditional utility。市场前瞻研究需要新时间窗和分组防泄漏（同交易日、标的、事件/重叠轨迹作为cluster）；IID synthetic schedule的e-process前提不能直接移植到时间相关行情。

## 7. 不把交互当因果证明

直接法、state扩展、belief校准和continuation改变可能互补，单步不涨分也不必然无用；但A/B/AB的交互值只能描述冻结干预与目标的交互，不能定位真实根因。

本次不加入新A/B/AB候选搜索。所有post-primary诊断只解释这三个预定有效管线。若后续决定新增模块、token策略、history state或repair动作，其设计已经使用了本次test反馈，必须再分配新的未看世界，不能继续沿本次e-process累积显著性。
