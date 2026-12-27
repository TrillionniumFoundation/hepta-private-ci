# FIT64 新受限策略的原生参数直接构造：精确证据与验收边界

## 1. 当前结果与固定范围

本件记录一次已经完成的 V8 BigInt 参数构造，而非计划中的训练运行。它只消费已完整回读的 PUBLIC_PACKET_RANK.json 与 forbid_233_2 的 required-policy 胶囊；没有发起新的 H、encoder、task head、oracle、flow、梯度拟合或尺度搜索。实际执行了缓存公开输入上的新 critic 算术检查，因此不把它写成“没有计算模型分数”。

完整候选 DIRECT_NATIVE_ACTOR_CANDIDATE.json 已独立 immutable seal：
blob 1ea97bd2889e5f18b8a64e9ce3f63709508aee70；
40,150 bytes；
SHA256 0e2b8e7910009592521d3fd8b37a57393b4c214571a9443ceebb149e0bb52531。
它包含 weights_q24[800][4]、bias_q24[4]，不是有限动作表冒充参数。

本次源等价整数检查实际得到：新 Rπ 全部 88 个可达 choice 与目标相同；88 个最高分均唯一；最小目标差 126 个 Q24 ticks；全部 head/attention/value clip 次数为 0；原 C 每列精确满足。独立的原 Python typed exporter 与原 reader 尚待 Root/运行作者执行和完整验收。本件不将 V8 复刻核当作原模块 H 实测。

所继承的是原同图、同64世界、同物理菜单、同冻结 task/P-table 下的操作状态、路径、service、assessment、费用、风险与 NDU；raw score 日志可以不同。这里只改变原四列 action CRITIC 参数，不增加交互特征、输入维数、service、免费 gate 或新输出信息。

## 2. 输入身份与实际新策略

PUBLIC_PACKET_RANK.json：
blob cec1b761348351c651d71a7a6de22d1fb8ad8037，305,799 bytes，
SHA256 8db1c8a45270a0a0a7ce22c142b3b7d7a3790f054a7f7e23446444b24b0db777。
它给出48个左384维packet、48个右packet、5个32维control及240个公开choice绑定。左右各全行秩，control全行秩；其精确 rank 证据已由 Root 另行完成。本构造没有重复运行其 Bareiss 全矩阵秩任务。

新 required 胶囊：
blob f00729757606c4854d884287f4d06e2c42faf3a9，13,529 bytes，
SHA256 10bfa0216f5dd91d8636f27b82ebee609b3c2e8d25c6cc42759b9f239979259d。
底层 BRANCH_02.json 原 H 为 rog/1a2b66f1425-d253-3b5d6，
request digest 04a0279b015b0ce832be296c1c2b4829316421707e9fdefc9c6532e578b264b9，
原件 SHA256 ed91ff8a551d900af2660f6580a2df2cec8a5bb278420f81f3c95347831d3184。
胶囊是当时四支完整验收尚未结束的快照，不改写其历史字段。

本构造逐行接合全部88个 gid→(L,R,C) 与完整 packet，并核实际合法 mask。32个初始行的 x781=0，target 为10个slot1与22个slot2；56个后续行的 x781=Q/2，target 为50个slot0与6个slot3。没有使用旧最优表的9/23分配。全部行的目标都在原 legal 中；审计 gid 只作数据接合，不作为模型输入。

原生不可能的旧 XOR 四角只用于此前的覆盖证明。本次新表 route 和 emit 两个全局 packet 二部图均无环，并且实际共享势在每一条新 required 行上严格满足对应符号。无环本身没有被当作原参数可行性证书；下面给出真正参数。

## 3. 两个全局共享势与固定尺度

记 Q=2^24，所有本节 h 与 S 都以 Q24 整数 ticks 为单位。保持 Root 预先指定的响应尺度64，不搜索更大或更小尺度。

route 的整数 DAG 高度记 Φ。对实际初始所用的16个左packet、16个右packet，设

h_route,L(l)=64(Φ(L_l)−3/2)，
h_route,R(r)=64(3/2−Φ(R_r))。

其和为64(Φ(L_l)−Φ(R_r))：target1严格为正，target2严格为负。采用统一3/2 gauge；并未声称此 gauge 在所有可行 gauge 中范数最优。

emit 的实际 packet 集为 L33/R39，所有左侧高度恰为1。取统一 gauge=1：

h_emit,L(l)=0，
h_emit,R(r)=64(1−Φ(R_r))。

target0的势差为正；target3为负。左 emitter 的零向量就是零响应的最小范数解，因此无需第四个 Gram 系统。这里给slot3构造唯一最高分只是充分实现；最终仍逐字执行原“任何最高分 tie→slot3”的选择规则。

这些势对同一个 packet 在所有行中共享。没有按控制组建立互不一致的独立左右表。只约束各二分类自身实际所用的 packet 子集；其他 packet 保持同一线性权重的自然响应，并在全部88行上检查其 off-phase 影响。

## 4. 精确最小范数右逆与 Q24 编译

对每个非零侧系统，以该子集原 Q24 整数 packet 作 X∈Z^(n×384)，h 为整数目标响应。真实连续侧权重 w 的响应 ticks 是 Xw，因此求

min ||w||₂，subject to Xw=h。

令 G=XXᵀ。所选子集全行秩，故G正定。精确解 Gy=h 后取 w*=Xᵀy，则 Xw*=h。对任何另一个解 w*+z，有 Xz=0 及 w*ᵀz=yᵀXz=0，因此 ||w*+z||²=||w*||²+||z||²；这是在上述已固定响应下的最小范数解。

实际做了三个系统 n=16、16、39。程序用 fraction-free Gauss–Jordan，对每一个除法先核余数严格为零，全部主元严格为正。证书保存公共正分母 d 与整数分子 n，另以原始 G 独立核 G n=d h 的全部71行。无需用浮点残差或中点替代精确解。

逐系数编译 p_j=RNE(Q·Σ_i X_ij n_i/d)。每次 RNE 均核半tick系数误差。发布 master 为 p_j/Q：它可由 binary64 精确表示；原 quantize 再读它应逐字返回相同整数。所有零系数使用正零，没有额外的负零约定。原 exporter 的 master/typed 字节和实际 reader 仍由独立原模块验证。

本件 DIRECT_NATIVE_ACTOR_EXACT_CONSTRUCTION.json 给出三个系统的 packet_ids、response_ticks、d、所有解分子及全部384个编译系数。复核者可仅验证上述整数等式与 RNE 关系，不必把 fraction-free 实现当可信前提。

## 5. 原800×4参数组装与精确 C

令 gate 的连续归一化形式 q(x)=1/64−x781/(16Q)。其实际Q24控制系数为−1,048,576，bias为262,144。在新32个初始行，控制返回为+262,144；在新56个后续行，为−262,144。

先分别对 route/emit 的侧权重量化，再用整数的正负复制组装四列：

f1=q+g_route，f2=q−g_route，
f0=−q+g_emit，f3=−q−g_emit。

其余31个 control 系数均为0。四列 bias 为[-262144,262144,262144,-262144]；第781行的四列为[1048576,-1048576,-1048576,1048576]。没有先把两个浮点模型相加再重新独立量化，因此保留整数镜像关系。

原 C 的每侧 L2 code 半径为2,097,120，平方为4,397,912,294,400；control L1 code 半径为8,388,480；bias半径为2,097,120。实际精确证据：

| action列 | 左 Σp² | 右 Σp² | control Σabs(p) | abs(bias) |
|---|---:|---:|---:|---:|
| 0 | 0 | 17,533,231 | 1,048,576 | 262,144 |
| 1 | 1,069,233 | 5,485,671 | 1,048,576 | 262,144 |
| 2 | 1,069,233 | 5,485,671 | 1,048,576 | 262,144 |
| 3 | 0 | 17,533,231 | 1,048,576 | 262,144 |

这些是新 master 的实际参数范数，不是松的 typed-parser L1 条件冒充原训练 C。各384侧的 typed L1/逐坐标界也逐项满足。全参数仍为原800×4与4bias；TASK_HEAD、固定 P-table、encoder 和动作菜单均没有改动。

## 6. 完整源等价 reader 检查

缓存原源码的直接依据是 english_pair_math.head/rnd、english_pair_fit.critic_projections/critic_scores，以及原 rollout 的 legal/top-tie selector。critic_projections 对每个 action/side 调用 side bias=0 的 head。检查器保留每侧原四个 projection dot 循环：query/key系数0、value/local为同一新侧权重；保留一行 attention、RNE、配对平均与head clip；再保留整个32control+bias的一次 RNE、最终critic clip、×64及Q24→Q32转换。未把四投影循环省略后声称具有原工作计数。

实际88行：
- 704个 head attempt/return；
- 1,081,344个 projection multiply；
- 704个 attention pair；
- 11,264个 control multiply、352个 control return；
- 全部4,576次相关整数RNE均完成；
- 所有projection/attention/head/critic clip计数为0；
- 实际合法槽上的全部88次 selector均等于新 target，且均唯一最高。

route 的自身32行 |S_route| 最小64、最大192，目标间距最小128 ticks。
emit 的自身56行 |S_emit| 最小63、最大65，目标间距最小126 ticks。
全88行（包括off-phase）最大二分类幅度为205 ticks，远小于262,144 ticks的gate；最大 |mixed|=262,349，小于原clip阈值1,048,576。

候选逐行保存 projection、mixed、Q32 scores、legal、ties、selected。它保留原slot3真实语义；本次6个slot3恰好均为唯一最高，但验收器没有把唯一3设为普遍必要条件。

这是对固定缓存输入的源等价 V8 整数复核。只有原 typed exporter/reader 实际通过，才能将它与正式参数验收合并，不能在报告中用“原模块已经运行”替代这一边界。

## 7. 可继承的收益与可收紧的最优性

已有 same-slot 源语义证明适用于本profile：每次已付router查询返回的 critic raw 分数只通过原 selector 选槽；commit 后它不另写入held P、冻结task分数或service条件。完整新参数在目标策略诱导的 Rπ 上逐槽相同，按首次可能分歧作路径归纳，64个世界每次操作状态与选槽均相同，因而继续使用相同的service、assessment、费用与双风险计数。这里无须强求240个counterfactual桶匹配一个任意补全表。

该继承仍须前件：Root完整接受原四支结果与同一branch witness，且独立原typed-reader确认这组参数在相同88个公共输入上执行相同slot。胶囊提供的风险为[10,11]/64，gain区间约0.007547328231099744；本构造不重新求flow、不重算或替换该数值。

可进一步得到比“可执行正收益候选”更强的有限类结论。先前已证明四个“禁掉旧目标”的受限表类之并覆盖原 queried native 家族：四角均在共同paid router后正质量必达，任何原native参数都不能同时复现旧XOR四个目标。因此设四支被正式接受的有效最优上界为U_j，U=max_j U_j。若本参数通过原reader，令L为其同图witness的有效NDU下端，则

L ≤ 原C/native家族在双风险预算下的最优值 ≤ U。

故U−L给出原family有效的最优性缺口上界。上端必须取实际四支oracle/global upper字段；不能仅拿胶囊中policy value区间的上端冒充全族upper。无可行见证的分支不能制造lower，WorkLimit不能冒充穷尽；本次Root报告四支均optimal_value_enclosed，仍以完整原件验收为准。

此夹逼只针对原 queried native家族、同一有限图、同law及风险预算，不自动包含免费cheap程序、新I0选择器、新交互层、其他encoder或未见世界。已构造参数无需新增交互kernel或服务钟，因而不需把此前额外交互的成本充分界套入这个原头实现。

## 8. 确定算术工作与交付接口

精确构造的三个系统合计：
- 1,052个Gram点积、403,968个整数乘积；
- 71个正主元，65,478次fraction-free整除，逐次余数为0；
- fraction-free更新130,956次乘法；
- 独立G·n=d·h复核2,033个乘积，71行全相等；
- Xᵀn编译27,264个乘积，1,152次系数RNE；
- 中间除法前整数最大3,287 bits，保存矩阵元素最大1,664 bits。

上述是实际记录的明确算术计数；未声称是CPU指令总数或H计费。构造源对单项计数有10,000,000帽、BigInt有8,192bit帽；源等价reader单项计数帽2,000,000。失败会抛出确定未完成，不自动改变尺度、重试fit或填造参数。

direct_native_actor_compile.js 是纯函数表达式，接口：

const compile = eval(source);
const { candidate, basis } = compile(packetRankObject, requiredCapsuleObject);

完整代码的内层Gram函数与源等价reader已经各实际执行；最终 assembled driver仅作语法/接口检查，尚未再次重放整构造。其生成规则与实际执行顺序一致。候选内容按 JSON.stringify(candidate)+"\n" 固定；源码没有网络、文件、Git、H或随机数调用。

DIRECT_NATIVE_ACTOR_EXACT_CONSTRUCTION.json 保存所有非零系统的完整整数证书、实际参数、source组件身份与计数，连同候选40,150字节文件可独立检查。正式运行方只需读取原800×4及4bias code，构造精确p/Q master，原quantizer全字核回，执行8个原typed导出，再消费新Rπ全部输入作原reader/selector复核。无需200步目标拟合、重新求oracle或重新跑免费cheap。

独立原模块若不通过，必须报告不通过并保留本件源等价结果的有限范围；不得仅因表风险可行或本件JS一致就宣布实际部署成功。通过后仍区分有限FIT64数学/协议闭合与全模态系统的泛化、数据和生产部署结论。
