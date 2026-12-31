# HeptaRuntime Weight-Space Programming：工程与数学设计

版本：2026-12-31，**执行环境离线后重新整理版本**。原 /tmp 文稿未恢复，本文件不是原字节副本，不继承原 SHA。原版身份仅存档：39731 bytes，SHA-256 bf70dee081c04cbe5b4834e1268ab33e478242e42f77b16e92ac55dc2620a353。本版本依据仍可读取的冻结结果、诊断、源码和固定主线重新写成，**没有新增科学实验或候选**。

目标是让 Agent 在真实模型身份与明确编辑域内，定位可检验的缺陷，先判可达，再构造最小修改，完整评价后由原 owner 可逆采用。REA 在 HeptaRuntime 指 Reverse Engineer Anything；这里借用 inspect→hypothesis→edit→validate→restore 的工作方式，不把自然语言“理解电路”当作因果证明。[实现合同][contract]

## 1. 三类实际对象与本轮焦点

| 对象 | 已知结构与身份 | 本设计准许的外推 |
| --- | --- | --- |
| pocket4 Laya | 既有报告约3.219亿基座标量，冻结encoder，768维共享PRICE头，小ACT适配器；2379个F32 adapter存储词、3968有效编辑坐标 | 可分析effective BA、父预算、PRICE→ACT依赖；不是HCSN/Neuron全局NDU网络 |
| E6研究Actor | 4324网络参数+8物理参数，85维输入，有限任务/风险代理 | 六模块/Bellman/保护/原生正逆写的有限研究；不是Laya真实市场结果 |
| HCSN研究与本轮checkpoint | 解析首达/ready/边界及有限NDU；本轮实际是图像/语音reconstruction的CURRENT.original_ndu.pt | 解析结构用于合法候选族；真实末层编辑证据不外推到Laya或所有HCSN研究模型 |

前两者及有限桥来自固定[checkpoint桥报告][bridge]，其pocket4状态是12/29–30已保存观察，不是本文重新采样的“现在训练”状态。历史Laya parent adapter为52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73，child为94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0。七PRICE候选共享同一768维读出，不是七个独立头；ACT/ESCALATE不能改名Call/Put。[bridge][bridge]

本轮HCSN checkpoint为2842143 bytes，SHA-256 712e4f2632e4a0efa78ad1b3cf5f2d199baaaff5ddf7a43e20872db5f48701ed，原四臂研究第六次更新终态。输入manifest c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b。两层HCSN的boundary/ready拼128维，经Linear(128,64)+tanh后，图像末层64→784+sigmoid，语音64→4096+tanh。语音取最后有效帧，loss只计有效PCM。此次只编辑语音最后W/b，图像和上游冻结。[本轮协议](PROTOCOL_ZH.md)、[实际decoder数学绑定][decoder-domain]

## 2. 六模块的可定位边界

| 模块 | Agent必须观察/定位的实际对象 | 可构造的受限修改 | 不能靠权重名称推断的事 |
| --- | --- | --- | --- |
| 状态表示 | 真encoder输入、boundary/ready/记忆/年龄或posterior、时间与mask、状态重置点 | 固定字段的合法状态删除/替换、读出子空间或显式增加状态 | decoder改善不证明状态表征改好；相同均值不代表完整law |
| First-Passage/Reset | 初始距离、漂移/噪声、首事件、reset距离、不应期、事件时间 | 在明确域内改变解析参数，重放事件和后继状态 | 有限窗光滑不保证事件路径可微；改a/h不能删除首次事件 |
| Call/Put双通道 | 明确两通道收益、共享潜在过程、交叉协方差、reset映射 | 同law联合改动和守恒/风险检查 | ACT二分类不是Call/Put，两个通道不自动独立 |
| Belief | q的joint语义、归一化、来源历史、模型先验、滤波费用 | 固定q读出、合法posterior干预、条件概率有界的小编辑段 | q不是免费特征；正确law下当前二元sign(b)已Bayes最优 |
| Continuation Q | 同一策略/合法动作、真实条件核、期限、费用、终端值 | 固定law仿射继续值凸子问题、有限历史政策比较 | 当前一步收益不等于递归Q；零概率历史也需完整政策 |
| NDU控制 | 固定原子/概率、风险参数、费用、root定义、全部分支 | 同law精确/保守比较；符合前提的凸子域求解 | 原子值凹不意味着权重/概率联合凹，数值门不提供真实law |

依据为[实施合同][contract]及[本轮主线增量审阅](CURRENT_MAIN_DELTA_ZH.md)。当前实测只定位到末层候选、bias作用和特征敏感性，六模块全权重缺陷均不能写成已修复。要声称因果电路，至少保留同输入、无关方向、合法状态反事实、受保护任务、实际后继输出和失败反例。

## 3. 预算绑定effective BA与原历史parent

对于LoRA，用实际缩放s定义有效算子 W_eff=W_base+sBA。对任意可逆R，A→RA、B→BR⁻¹可保持实数BA，却大改因子范数；所以不能用因子小位移替代有效算子预算。反过来，实数BA相同也不能证明不同F32因子路径的实际执行逐字相同。落盘须绑定因子原字节、dtype、缩放和真正执行器，质量在最终存储精度重放。[contract][contract]

令P为不可改写的历史parent、C为当前child，原配置定义每层分母d_l、半径R_l和全局限额T。候选必须同时满足每层||W_l−P_l||≤R_l及原全局计费约束；ACT等已消耗预算不能丢掉。当前child不能被重新命名parent获得新预算。主线Laya旧配置层相对0.005、全局0.0025，均只在其原合同内使用，不能移植到本轮重建模型。[bridge][bridge]

若只准在正交子空间投影Π内加Δ，令e=C−P，则完整父球可写为：

Δ=−Πe+u，Πu=u，||u||≤sqrt(R²−||(I−Π)e||²)。

根号项负则不可行；目标右端也须按平移更新。child周围保守内接球不是完整父球；用完整球能增加可行改善，但不能消除已经对整个父球成立的不可达下界。多个层/全局耦合不能拆成独立球各自花满。F64提案、预留舍入余量、实际F32落盘预算分别记录。[bridge完整父球节][bridge]

本轮只编辑一个语音末层，θ0由W/b拼接为65×4096，半径R=ε||θ0||F，ε∈{0.01,0.1}，||θ0||F约37.028942148。这里θ0就是冻结实际父checkpoint；不同模型的历史parent不混入。[协议](PROTOCOL_ZH.md)、[RESULT](actual/RESULT.json)

## 4. 缓存依赖图：字节前缀与状态前缀分别绑定

每个缓存键至少含输入/预处理/tokenizer、模型与参数切片、状态初值与历史、时间/有效长度/mask、dtype与执行器、eval随机性、输出语义。复用条件是全部真实上游不变，不是只看当前层名字。

| 修改 | 必须失效的后继 |
| --- | --- |
| Laya encoder/tokenizer/输入 | pooled、W1后特征、PRICE、概率统计、ACT、策略 |
| Laya scorer.1 | h3及全部后继 |
| Laya scorer.3/温度/校准 | PRICE概率统计、ACT输入与输出、最终策略；detach不解除数值依赖 |
| HCSN boundary/ready/reset/记忆/噪声/时间/观测 | 后续状态、最后有效帧、128→64特征、全部decoder与NDU |
| HCSN decoder第一层 | 64维缓存和后继 |
| 本轮语音decoder最后层 | 语音输出、逐例loss、共同128原子law和U；上游64维及独立图像可保留 |
| Belief或continuation核 | posterior、动作、后继访问law、Q/费用/NDU |

尤其Reset是轨迹运算。相同前缀权重不保证相同状态，改变一次事件会改变后续控制与访问分布。只保护某些矩阵列，不能证明经过编辑列的旧轨迹继续保持。不同时间窗口串联也不能忽略实际物理时间。[contract][contract]、[主线增量](CURRENT_MAIN_DELTA_ZH.md)

本轮每候选真加载隔离模型，重放固定8条TRAIN核对缓存路径，再恢复父张量原字节并验证全模型身份/父输出；10候选共80条。原.pt只读。此功能验证不等于生产崩溃恢复或新数据保持。[协议](PROTOCOL_ZH.md)、[RESULT](actual/RESULT.json)

## 5. 本轮代理ridge公共球：唯一解、KKT和数值界

令X的每行是冻结64维特征加常数1，目标t为PCM，n=64，L_i为有效长度。ω_ij=mask_ij/(nL_i)，T_ij=atanh(clip(t_ij,−1+2⁻¹⁵,1−2⁻¹⁵))，R_ij=T_ij−(Xθ0)_ij。求：

min_Δ f(Δ)=Σ_ij ω_ij[(XΔ)_ij−R_ij]²+α||Δ||F²，
约束||Δ||F≤r。

α>0使目标严格凸，紧球给存在且唯一解。相同mask权重列组成组g，G_g=XᵀD_gX、C_g=XᵀD_gR_g。一个**公共**乘子μ≥0满足：

(G_g+(α+μ)I)Δ_g=C_g，
||Δ||F≤r，μ(||Δ||F²−r²)=0。

若μ=0解在球内即最优；否则所有组共享μ，使总范数等于r。特征分解后总平方范数是Σ(c_kg/(λ_kg+α+μ))²，对有非零右端的活跃情形严格下降，唯一标量根可二分。不能每列用不同μ，也不能把无约束解径向裁剪称为精确球最优。bias-only用常数列但沿用相同α；随机对照只匹配预定范数、不筛方向。[decoder_solver.py](decoder_solver.py)

对可行候选Δ、μ≥0，令s=∇f(Δ)+2μΔ。凸性与球内两点距离≤2r给出：

f(Δ)−f* ≤ μ(r²−||Δ||²)+2r||s||。

这是实数计算的条件界；保存的FP64数值没有向外舍入。direct10%实际r=3.702894214803927、||Δ||=3.7028942148039232、α=4.56236990523864e−8、μ=2.725502328772464e−6、stationarity=5.996697827812764e−19、诊断gap=4.5184909741472925e−18。45个Gram组，72次二分，bound_has_outward_rounding=false，不能称机器严格保证。[RESULT](actual/RESULT.json)

atanh目标改变原重建/NDU目标，端点裁剪又定义另一代理；本轮实际clip数为0仍不使代理与原目标相同。该唯一解不证明原NDU全局最优。准备Gram/eigh和获取特征均计费；零网络反传不等于零优化成本。

## 6. 固定law NDU、凸子域与递归NDU

本轮共同law严格由64图像+64语音原子构成，p_i=1/128：
Y_image=−0.25−MSE，Y_speech=−0.25−0.5·MSE_valid。
F=mean(Y)−0.1(sqrt(1+Var(Y))−1)，H(U)=1.02U+0.005logcosh(U)=F。
每例先按自身有效长度归一化，不能用全局padding平均改换权重。[协议](PROTOCOL_ZH.md)

对固定p，F是仿射均值减正系数范数，故对Y凹；它cash-additive。本轮固定系数下，坐标导数为 p_i[1−0.1(Y_i−mean)/sqrt(1+Var)]，在声明盒内非负。若将 0.1 换成 β≥0、仍保持上述未缩放方差定义，令 M 为所有 Y_i 所属同一盒的宽度，则 βM≤1 是一个充分门；改变方差尺度时必须重新推导系数。主线另有更尖锐盒域条件。H严格递增，所以同域最大化U与F的解集相同；这不需要把所有网络参数上的U说成凹。[decoder-domain][decoder-domain]、[bridge][bridge]

固定h、mask、目标、概率和费用后，语音tanh平方误差的二阶导为：
2(1−v²)(1−3v²+2tv)，v=tanh(z)。
对全部t∈[−1,1]成立的统一凸域是|v|≤1/3，即|z|≤log(2)/2；图像sigmoid平方误差统一域为输出[1/3,2/3]，即|z|≤log2。将真正凸预算/保护集合与这些仿射slab相交，可得原MSE对应的凸子问题：各Y凹，加上F坐标单调及凹，F∘Y凹。父模型须在域中才能保证训练最优值不低于父；非线性输出保护带不能未经证明当凸约束。[decoder-domain][decoder-domain]

本轮全部实际候选在捕获样本上通过uniform_convex_slab，但DIAGNOSTICS的完整父球envelope在1%和10%都不通过统一slab。例test最大包络0.4873824与4.1583801，uniform界约0.3465736；outward_rounded=false。故不能把离散候选的局部通过扩展成全预算凸性，也不能把这个未通过的充分门直接叫原目标严格非凸证明。[DIAGNOSTICS](actual/posthoc/DIAGNOSTICS.json)

常见失效情况必须由planner显式排除：

- 概率p、Belief核、访问分布或Reset随权重改变，固定law凹性不再直接适用。
- 离开tanh/sigmoid凸域，平方误差可能有负曲率；同时调LoRA两因子或固定秩约束也不保持有效参数凸域。
- F凹本身不证明坐标单调，β/域不满足门时可失去单调。
- 标签/费用/期限或共同原子权重被换掉，数值更高不代表同一任务改善。
- 单步末层F不是递归Continuation Q，更不是净交易收益；缺手续费/滑点/执行影响不能填0。

递归NDU需共同完整历史树/动作、条件law、终端值、费用与时间，包含零概率历史；满足价值盒与收缩条件时才能传播节点误差。主线restart/floor理论给出条件模型误差、政策regret及同环境采用界，未提供本轮未知真实law。这些模块在[主线增量审阅](CURRENT_MAIN_DELTA_ZH.md)逐项对应。

Q16仅将已给定有限law的F比较做成保守数值门。保留accept/regression/uncertain三态；它可以提供数值误差ν，但不能取代模型/law误差E、真实模型执行和owner来源。完整采用比较应支付E_new+E_old+ν_new+ν_old和预定task门。Q16实际机器资格以本轮单独保存的native报告为准，本设计不补造执行。

## 7. 已有结果如何指导下一次定位

RESULT SHA-256为64ab7e5fe220a1a56efbd821d42c9315f5b6ef558566513e61c4b75917fec360，DIAGNOSTICS为ee7cae2af67f30bc5c7b7babff1c516858a662ec45eed8e100631e677f8b2168；恢复后重新只读核对一致。诊断是posthoc，0新候选、0训练步、重放最大误差0，全部数据早已暴露。[RESULT](actual/RESULT.json)、[DIAGNOSTICS](actual/posthoc/DIAGNOSTICS.json)

| test语音MSE | 数值 |
| --- | ---: |
| parent | 0.0007522147484893147 |
| silence | 0.0001626565077991375 |
| direct10% | 0.00024907049397334487 |
| bias10% | 0.0002495605570699981 |
| F Adam10%，64步 | 0.00024135857957683135 |

8/10通过原开发非退化门，0/10 validation胜silence；生产采用0。bias解释约99.90%的direct测试MSE降低。64步Adam不是最强BP，direct~74ms含Gram/eigh、F Adam10%~505ms不是墙钟匹配最优性结论。[RESULT](actual/RESULT.json)

诊断的centered feature RMS：train 0.0060326054、validation 0.0008322438、test 0.0004732623；对应uncentered约0.0579/0.0576/0.0576，covariance effective rank约7.416/9.623/4.918。direct10%的test原特征MSE为0.00024907049，固定循环错配一行为0.00024905766，TRAIN均值特征替换为0.00024743938；validation原特征0.00039307599、均值特征0.00039123445。[DIAGNOSTICS](actual/posthoc/DIAGNOSTICS.json)

这些固定反事实支持“当前暴露开发集的个体特征作用很弱，应检查表示与任务尺度”的研究假设，不证明所有输入上信息为零，也不是新确认集或再拟合结果。TRAIN分布上特征替换可能更差，不能只报dev有利方向。下一轮若要修状态，应预声明合法状态干预、强无状态/均值基线、完整序列和新数据；不据posthoc继续挑第11候选。

## 8. 原生HIA的真实层级

本轮 installed HIA v9 source 请求 `ndu128-q16-bd7197/v1/source` 仍为 UNKNOWN；ROG R2 的离线原生资格不补写该原请求的终态。再次按原 job 只读查询仍返回 private_job_directory 缺失，不能据此推断原操作从未发生，也没有分配替代请求。

本轮已捕获manifest artifact a-6a52baa79b384478a0a4db9c9b1d823d，内容SHA e9525cc95adda2b6a3600f56c1f710dad75708733dfd114104622cf754a68e53，catalog e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9。原始回执保存在 /workspace/scratch/bd719729a748/hia_wsp_work/LIVE_HIA_MANIFEST.json；这是本轮捕获身份，不是本文重新发现服务。

| 层级 | 捕获manifest的事实 | 设计要求 |
| --- | --- | --- |
| Core/compiler | Core v1…v9，hia-direct，x86_64-unknown-linux-gnu，object/shared | 固定精确profile、Core、object和最终ELF，不能只贴native标签 |
| 前端/worker | parser/renderer/source positions和worker均hosted-python | 包装层调用HIA核不等于全系统自托管 |
| 整体资格 | whole_worker_self_hosted=false；whole_native_delivery_qualified=false；universal_refinement_proved=false | 局部成功不翻转全局状态 |
| 机器proof | 有界unsigned acyclic scalar supplied-ELF，另v8/v9 2–4函数无环调用profile | 样本测试不是全输入证明；有内存/资源/float大模型不能自动套标量profile |
| execution/consumer | acquire_slot/invoke_lease/release_slot；执行来自原provider准入 | discovery与proof不授予新执行/采用权限 |
| 成本 | unknown_external_costs=null and incomplete | 不把未测成本记0 |

主线已有真实FirstPassageMass、有限HCSN条件核、Gaussian与其他算术ELF；Rust也已有实际小adapter patch/restore及受限质量门，不能说“全部只有论文”。但已安装weight_guarded_linear_patch是单tensor线性图，不能把一个A3向量当完整七候选PRICE图；外部Python评分后调restore不等于正式原生完整模型门已接好。[contract][contract]、[bridge][bridge]

本轮strict receipt适配强化状态、generation和形状类型，可防坏回执被当成功；它本身是host适配，不是新HIA编译器或生产owner部署。Q16有限law门可承担原生数值比较，但供给law仍须来自受控真实模型。文件内所有拟议模块都不因设计完成而改成已部署。

## 9. source→edit→quality→owner→reversible adoption

下图是拟议事务状态机，不是当前生产已完成的声明。

```mermaid
flowchart TD
  P["父模型与原事务身份"] --> S["隔离写入最终候选字节"]
  S --> V{"完整模型与质量门"}
  V -->|失败或不确定| R["恢复原字节并验证全摘要"]
  V -->|通过| C{"原 owner 的代际 CAS"}
  C -->|确认| A["可逆采用与消费回执"]
  C -->|结果未知| U["保留原事务，查询原身份"]
  U --> C
  C -->|明确拒绝| R
  A --> M["后继监测与保护任务"]
  M -->|回退触发| R
```

### 9.1 Inspect和hypothesis

Inspect冻结整checkpoint、tensor名/shape/dtype/切片、base与adapter、执行器、输入生成/时间/mask、目标/概率/费用、owner/epoch、暴露状态、允许预算。记录哪些量实际可读、哪些仅数学假设。hypothesis写成可反驳预测：特定合法输入/状态干预应改变哪个实际后继量；至少有no-op、无关方向、保护组。神经元置换/LoRA换基使裸索引解释不唯一，优先绑定功能与有效算子。

### 9.2 Plan与edit

先做可达性/区间/对偶检查。固定表示已证明目标不可达则停止该域；条件可解的凸子域使用严格定义的求解器；一般非凸仅报告候选与实测，不称最优。编辑程序、RNG、预算、dtype和源身份预先冻结。获准原owner分配稳定事务身份，snapshot保留完整原字节及预期parent/head。阶段失败保留失败原因与已耗计算。

Stage只写隔离产物，用最终存储字节重算effective位移/预算。若重分解BA，必须验证实际因子路径，不用代数等价代替数值结果。不允许Agent口头覆盖immutable parent、试后阈值或数据暴露标签。

### 9.3 Quality来源

完整质量回执必须由受控执行器绑定候选最终字节、base、模型图、输入/标签期限/mask、dtype、原始输出、完整law、费用、评价代码及阈值。任意caller自报accuracy、SHA或正确的128个数不能替代实际执行来源。只改末层时缓存路径须与真实完整前向核对；改动力学则重放全序列和受影响动作。

原始质量门保持逐项拒绝原因：数值非法、预算超出、保护回退、任务无益、退化强基线未过、确认数据不足、law误差不足、owner不可用。总平均改善不能抵消必须保护的任务；0/10胜静音不改写成模型执行错误。

### 9.4 Owner与恢复

Quality通过只形成研究候选，不自授部署权。Owner以原parent、generation/epoch及唯一op_id进行CAS，保持线性谱系；同一候选的前向/质量/采用/回滚身份一致。结果UNKNOWN时保留reservation和journal，先observe原op_id，不创建替代事务，不把超时当未发生。

恢复写回snapshot原字节，验证全文件/全模型摘要及原parent输出；浮点减delta不保证逆操作。崩溃恢复须有真实fresh-process从durable日志恢复、未知提交分支和active-pointer一致性证据。旧未完事务使用原执行器身份，不能用新guard版本抹去历史。当前80条隔离重放/恢复不证明这些生产故障分支已完成。

## 10. 继续/停止的计算投入判据

| 当前证据 | 应采取的动作 | 才能关闭的blocker |
| --- | --- | --- |
| 解析/数值正确但任务损失上升 | 保存坏候选，按原门拒绝；修目标方向而非继续磨相同代理 | 对应任务方向，非全模型能力 |
| 同编辑族严格不可达 | 结束该族训练/编辑；新表示或坐标另冻合同 | 有限域不可达已解释，不是用户全目标关闭 |
| 改善几乎全来自bias、仍输silence | 冻字段做合法状态归因、新样本和强基线；不再挑第11开发候选 | 状态信息与泛化分别需新证据 |
| 对固定law保守门通过 | 继续真实模型来源、完整任务与owner绑定 | 数值比较，不是交易/生产采用 |
| native核通过但worker hosted | 保留层级事实，逐个迁移缺失环节 | 对应核/ABI/profile，不是全HIA |
| 事务UNKNOWN/权限不确定 | 原身份观察与恢复；不重发科学作业 | 终态与恢复，不是质量提升 |
| 研究采用满足但新确认缺失 | 冻结候选等待独立数据；费用/统计预算继续计入 | 新数据保持与风险，不靠重命名split |

公平比较需同parent、允许域、实际预算、数据暴露和质量目标；direct代理与同代理梯度比较，原NDU梯度另列。计特征提取、Gram/分解、模型前向、过滤、求解、辅助推理、失败/恢复和完整资源。有限64步Adam不叫最强训练；优化seed不增加独立数据。

当前优先疑问是状态/任务尺度与个体信息、未见保持、完整模型law到保守原生门的来源链、owner故障恢复。理论能明确排除的域先停，缺真实对象的模块先补身份，不把20小时壁钟或周期续研任务当研究成果。本文本身新增科学调用、候选、训练步和生产采用均0。

## 来源与发布身份

本版以恢复后仍可核对的 RESULT、DIAGNOSTICS、decoder_solver 和固定主线材料重新整理。相对路径指同一研究包；这些文件本次未修改。原系统设计SHA仅作丢失原件身份，不是本版字节校验依据。本文件实际SHA由写入后的字节摘要单独报告。

[bridge]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/research/wsp_checkpoint_bridge_20261229_c072/README_ZH.md
[contract]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/research/wsp_checkpoint_bridge_20261229_c072/WSP_IMPLEMENTATION_CONTRACT_ZH.md
[decoder-domain]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/research/wsp_checkpoint_bridge_20261229_c072/NDU_ACTUAL_DECODER_CONVEX_REGION_ZH.md
