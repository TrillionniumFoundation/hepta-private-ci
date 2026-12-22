# V96：固定 RN32 端点的未曝光世界确认协议（来源绑定草稿）

状态：理论与来源准备；0新世界、0新熵、0模型、0求解、0确认结果读取。初稿在环境离线时保存会话store，环境恢复后仅create-only物化与静态解析；0科学执行。

## 1. 固定模型与任务

三臂全部在接触新世界前冻结，不调参、不重训练、不径向重缩放：
- 新RN32读入F64端点：162020 B，SHA a7e7a611a340de372884e12b6225774e0a253b557130bdf9ec590e14fb5173ec；Q147 F32块588 B，SHA acd72453e3058188c5c96996ac053be1f9727376d8bfd2bc31d018b16888dfa9。
- 原E6：172222 B，SHA da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d。
- 冻结Adam：172214 B，SHA 66240c139e38315477cb6e79c68394b6306e6b187a2b2bff2128ac4b4748f9e7；标识 adam_anchor_occupancy_r0.0001_lr0.001_s1000_a0.25。

新端点的实际solve结果18443 B /54347f7bba436dd07616dd7c5b786dfc31c32d32a7b315fb1e5593e2c1401e04，与原父中心范数/nearest-even记录相连。此研究是E6家族，绝不据此闭合R3/P196的V95联合LP。

实际checkpoint family=renewal，n_grid=31，输入85、hidden48、输出4，public43。实际动作是STOP、WAIT、READ、REPAIR、SUBMIT_0、SUBMIT_1；并无名为Call/Put的金融动作。终末双通道的测试可确认SUBMIT_0/1，不能冒称真实金融Call/Put合约已被测试。

## 2. 固定原 Producer 和概率法则

使用原joint_deploy.py与joint_task.py、原source_closure、原真实Actor及相同learned/independent两法则和原价值evaluator。仅RN32参数读入F64，不改成全模型F32。三个模型的同一世界、同一状态、同一合法动作和同一法则逐项配对。两法则对象及参数只按原评估来源冻结一次，不能给每个被评模型另造一个自己的 learned law；原来源若绑定特定父版本，不得偷偷改绑。

来源（从既有MATERIALS_MANIFEST继承，执行前须实际整字核对）：
- joint_deploy.py：4445 B /c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26。
- joint_task.py：12845 B /51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5。
- 原generator run_kaggle_holdout.py：17734 B /841aad7bf946dd5485760b1883df2ffb6d3a081e56dff9958584f4e23166c484。
- 原单次proposal adapter：4874 B /427ffb340a24d94e37e32f3a0380546bf1d7493e93e188066edc1ae92b80d14d。
- 原exact_graph.py：4131 B /9f94551099b699562c22769e67b5433daed2c62de7ebdf66d7b1bfa077786e7a。
- 原value_core.py：14774 B /2f0127f8c9207a15047ec1a46fb6ecefcede8eab64f24c9f616bb2d701c0e82f。
- truth_transitions.npz：101566 B /3a62c48272d90b459622ed8818fddf36de983831fbc0c1306fc39b27345228f0。
- SOURCE_IDENTITY：3318 B /513a41c9cf3066b22eefa288cb7a5c787d9f8e5fa7f8aa63e7c343c7dbc0f643。

这是同一已声明CTMC/decoder任务分布的新公共时序，不是新市场、未知真实法则或生产收益检验。法则的oracle只供评估，不能进入Actor输入。

## 3. 先闭合暴露账本，再获取一次新随机带

现有清单实际记载KNOWN4496.private.jsonl：1814869 B /7e7488a8a40ab1336e92341bd6ce8be6e8f77235a5d9886655f95bd35fa1061a；HISTORY_RECEIPT：2343 B /885da2f606c5925feed5a111a1cb66a263701eb4a121d7700194b6756be98ec7。目前这里只读到这些元数据，没有读取新确认world/labels/results。

旧fresh_interfaces_4304.py实际硬编码4304历史。因此不能原样调用它并声称4496或后继全部暴露已排除。必须合并训练、开发177、所有此前生成/读取/失败尝试已暴露的时序签名，并把后续main研究的增量纳入。仅改ID或文件名不形成新world。若无法说明账本覆盖，不宣称“真正未曝光”，也不先发新随机带。

签名复用原函数：规范化整个public对象，排除id、packets、packet_sha256；固定schema和两个法则身份。历史排除仍按原public签名，不因法则ID或文件名改变而放行同一public；法则身份不是绕过历史去重的附加键。来源清单记录每个历史输入及其完整hash、覆盖区间和合并后的集合身份。不是只相信一个叫“fresh”的目录。

完成三模型、源、账本、协议与资源身份冻结后，单次取得并先耐久保存131072字节随机带。按原6次choice语义，每域最多4096个16字节种子，共最多8192 proposals。固定取IID/ OOD各前32个不在历史集合中的提议，总64个抽样位置；不按收益、状态规模、模型置信度或失败标签筛选。达到次数上限而不足样本则完整保留失败，不换带、不补抽。

保留同一新批次内重复签名及其抽样权重，并披露实际不同物理world数。它们都是相对冻结历史未出现的抽样位置，不冒称64个不同world。原生成函数不读取模型；全部接受world及拒绝记录先封存，再允许任何Actor调用。随机带hash只证明字节身份，不能单独证明随机性。


## 4. 三臂和六类可归因终点

以完整的法则特定合法状态图为共同样本域；不能只评价新策略访问过的状态再宣称全状态改善。每个状态的实际动作、六个返回分数和合法动作 mask 均保留。非法动作、非有限返回、父工件/程序身份不一致是有效性失败；较差的合法质量、oracle regret 或未见状态上的负收益都必须完整报告，不能因此跳过某世界或其 PMF。

| 对象 | 固定检查/终点 | 可以归因的范围 |
| --- | --- | --- |
| 状态表示 | 原 public、represent 返回 mass/bank、hidden 的 E6 与新端点逐字对照；无权重变化部分的 source/body 身份 | 本次只改 Q147；若同状态表示仍相同，不能称表示已被修好。不同策略占用分布下的平均指标另列。 |
| First-Passage / Reset | 固定 core/table 身份、正常化和非负性原合同；按原失败事件、pending completion、broken/REPAIR 状态分层统计实际占用和后续收益 | 当前 family=renewal。REPAIR 动作不是对物理 Reset 算子的自动等价定义；GRU reset gate 也不是该算子。若要报首次命中或重置原语误差，必须先有原原语/计数器的固定语义。不能从 marginal bank 单独反推。 |
| 双通道 | 实际 SUBMIT_0/1 的 q4+q5、终末后验和正确/错误提交质量；冻结 tie 规则 | 原 source 是任务终末双通道，不是金融 Call/Put。真正 HeptaTrader Call/Put 仍需要其实际 producer 与合约映射。 |
| Belief | 同状态 p 的 E6/new 位型一致性；各法则 oracle posterior θ 下的超额 Brier (p−θ)^2；全部状态与各自占用加权版本分别报告 | Belief 第四 readout 行和 body 均未改。同状态 Belief 无改善时不能把占用改善归因到 Belief 参数。oracle 只供评价。 |
| Continuation Q | q1..3 的实际分数/动作；基于原法则的 E6 固定策略 V、动作优势和最优任务值差；原单位 Bellman 残差 | E6/new 仅 Q147 不同且初态/转移/合法动作相同，故 Σ_s d_new(s) A_E6(s,π_new(s)) 等于根期望回报差。必须独立核等式，不能把 teacher 分数拟合叫全局 NDU 最优。 |
| NDU | 两法则各自完整净回报 PMF、全局 pooled loss-CVaR、调用数、均值、逐世界负收益数和尾部 | 费用沿原 evaluator 只计一次。不同世界 PMF 先按固定权重混合再取 CVaR；逐世界 CVaR 均值另列，不能替代 pooled CVaR。 |

上述同状态比较对 E6/new 有严格保护含义；Adam 的表示和 Belief 是否相同必须按其实际工件判断，不强行套同一不变性。hidden/mass/bank 的点位身份与占用加权质量是两种不同问题。

固定 η 的风险优势分解只有在状态确实包含所需累计费用/终末目标，或已有明确且足够的误差界时才执行。原期望值状态压缩、RN64 charges 或包含多条费用前缀的节点不能直接当成精确风险状态；本轮主检验使用冻结 evaluator 的完整根 PMF，不临时更改费用计算。若没有已冻结的 cost-augmented bridge，风险归因只报告 PMF/全局尾部，不虚构局部风险优势等式。

## 5. 预声明比较规则，不在结果后挑 NDU 权重

每法则将 IID/OOD 各32个位置等权组成 1/2、1/2 的目标混合。首先完整报告逐世界、分域和全64位置的三模型结果。

编辑价值主判定（new 对 E6）在两法则均要求：
Δmean > 0，Δpooled-CVaR_0.95(loss) ≤ 0，Δexpected_calls ≤ 0。
这是有限盲确认集合上的联合标准，不是一个阈值可由另一个指标补偿的打分。

与固定 Adam 的比较使用同一三项并列标准，单独给出 pass/fail；没有通过就不宣称直接编辑全面优于该训练端点。此三臂比较不是对两条研发路线总算力/信息预算的重新配平，既有训练成本与编辑前历史暴露分别披露。

对任意固定 κ,c≥0，
J=mean−κ·pooled-CVaR_0.95(loss)−c·expected_calls，
ΔJ=Δmean−κΔCVaR−cΔcalls。
如果三项 Pareto 条件通过，则在同一费用定义下对所有 κ,c≥0 有 ΔJ>0。否则报告由该仿射式给出的整条 κ/c 边界，不能在看到结果后挑一个有利 κ 或 c 来替代上述主判定。c 是另列的技术调用价格，expected_calls 按原部署策略决策调用定义，不是本次科学评价的 Actor forward 总数；原任务 read/repair/latency 费用已在净回报中，不能再次重复扣除。

原177、此次之前已生成的 fresh/confirmation 数据、主线 target012 和 V92 development 结果都只进入暴露记录。它们不计入这64位置的未见成绩。当前根节点确认的旧177 PMF 等价、单动作差及逐世界尾部上升不改变该新协议的端点或判据。

## 6. 有限确认与总体外推分开

条件于完整冻结历史 H，原生成分布 D_d 经“签名不在 H”的拒绝采样变成 D_d(·|signature∉H)。同批重复保留，因此32个位置仍是该条件分布的独立抽样（假定原种子带来源符合独立均匀语义）；达到有限 proposal cap 却不足32时是未完成，不换带。不能把该结论改写为未经拒绝的原始 D_d，或新的真实市场总体。

每个固定世界下的 PMF 是规定法则的完整计算，避免 rollout Monte Carlo 误差；但世界本身的抽样仍有误差。有限64结果的精确 Fraction 比较不消除总体不确定性。

可以预先加入一个保守、无需 bootstrap 或新拟合的总体误差报告。先从原 domain/task 代码取最大 read/repair/latency 单价和最大 duration；在非负费用、deadline6、budget3 原合同下：
Fmax=3·read_max+6·repair_max+6·duration_max·latency_max，
净回报属于 [−1−Fmax,1]，调用数属于 [1,7]。
执行前必须核这些范围确由原 source 支持；不能从已见新样本最大值估计范围。

对每域 n=32，设 R=2+Fmax，任意模型/法则的随机世界 PMF μ_W 与其总体混合 μ 满足
E W1(μ_n,μ) ≤ R/(2√n)，
P{W1(μ_n,μ)>R/(2√n)+R√(log(1/δ0)/(2n))} ≤ δ0。
证明：逐阈值 F_W(x)∈[0,1] 的方差≤1/4；积分得到期望界；改变一个世界使 W1 最多变 R/n，应用有界差分。CVaR 对 W1 的 Lipschitz 常数为 1/(1−α)。两域混合的 W1 界按1/2相加；两个模型 CVaR 差的误差界再相加。

同时对两个对照×两法则×两域的配对均值与配对调用数，用固定范围的双侧 Hoeffding 界。12个模型/法则/域 W1 界加8个均值界加8个调用界，共28项，预设总体δ=1/20，逐项δ0=δ/28。该有限并合是明确保守的，不从结果挑显著子集。

在 n=32、α=.95 时这些分布无关界可能很宽。必须允许“有限盲集合通过，但总体证据不足”；不以精确 DP 或漂亮平均数替代总体证明，也不在看到结果后增加 n。若需要有功效的总体结论，应在取新随机带以前根据业务最小效应另设计样本规模。

## 7. 实际资源与源准备方案

首选正式 Colab/Kaggle 私有 CPU 合同；ready 不等于运行时逐字相同。原比较运行时为 Python3.14.4/NumPy2.3.5/SciPy1.16.3，既有 Colab 官方记录是 Python3.13.18。V94 的映像身份联合谓词失败没有保存 offending line，不能据此判定是版本、overlay 或挂载原因。后继必须保持正常映像/浮点门；无法合格时只使用明确绑定的新 configured-host 合同，不伪造云运行。

为避免一次60秒私有进程承载不可证明的全链，可冻结三个依赖明确的真实阶段：
G：一次随机带、原 proposal、历史排除、世界与全合法状态图封存。0 Actor/solver；总法则特定非终末/终末状态记录 N≤65536。触顶则整阶段保留失败，不删除大世界再补抽。
E：三臂各一次实际 Actor，最多3N=196608 calls；E6/new最多2N=131072次另列的 represent/hidden 身份核对。保留完整 q/action，表示对照的完整计数/滚动身份和所有不一致前缀。不得用旧 cached q 代替新世界的实际 Actor。
V：固定 E 输出后，三臂×两法则×64位置=384份完整根 PMF。另做固定策略/最优任务值/占用的有限遍历用于上述归因；最多7N个 scalar-DP/occupancy state-visits，最多5,000,000次预定义 Fraction 累加贡献。每个计数原语必须在实现源中对应明确的入口，不能仅在文档估算。超限保留失败，不截断 PMF后冒称完整。

每阶段均保持正式45/46 CPU秒、60 child-wall秒、1GiB、单affinity、nice15、FSIZE4MiB、NOFILE64；合作门及最后完整收尾须早于硬限。每阶段自设32MiB artifacts总额（含两份官方回执），最多28 parts+INDEX+RESULT+2官方=32件；collect显式64MiB，其两log按正式规则各自另计上限。Private inputs≤16件/总8MiB/archive9MiB 等原接口限制必须在实际封包后验证；不因完整图较大就挪用禁止private输入的public ML档。

根节点 V92 的11.95887秒（153968 Actor、76984 extra-hidden、354完整PMF）只能作为同一ROG运行时的既有耗时参照。新世界图规模和 Colab 速度未实际观测；上面的硬限与失败保留不等于宣称全部阶段必定跑完。该划分是完整确认研究的源准备，不是把研究替换成反复metadata小作业。

## 8. 执行前必须实际闭合的身份

下一项源码包必须包含：三个模型全部原字；原 generator/adapter 的AST依赖闭合；完整且最新的历史union；相同两法则与真转移数据；原Actor/任务/PMF evaluator；RN32端点与E6保护部分；实际 runtime/浮点门；G/E/V单次命令与输入输出清单；全部计数器和失败前缀。旧4304硬编码 sampler 不能仅改文件名复用；新 wrapper 必须显式绑定完整历史数和摘要，保留原proposal语义。

当前只给出来源绑定与数学/成本规范，尚未生成任何新的世界、随机带、标签、Actor返回或确认结果，也未派发上述三个阶段。其结果将独立评价已冻结 V92 端点；不回填 V95 的 x=null，也不反向选择新模型。
