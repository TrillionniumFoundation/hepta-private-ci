# Hepta 主线 1ca1 增量审计：有限观察 native 桥、PRED 旧面板诊断与 Memory 检索接线

## 0. 固定对象和结论

固定仓库为 TrillionniumFoundation/hepta-private-ci，提交 **1ca1fefeb8d2adc5b60568a5f84cd629e53ae446**，tree **5228cea79e9a55b82a90bc3090ecbf15966a9763**。本稿聚焦根代理指定的三个新研究目录及 Memory/shared retrieval writer 材料，不替代全仓审计。根代理的完整树比较指出 a968→1ca1 只变 research/tools，codex-rs 整棵相同；本稿对该全树结论明确归属根代理，同时直接核对了本稿引用的四个当前生产源身份。

**新增源码与保管记录是实质进展；这三个研究切片没有新增可确认的 finite-head native 成功，也没有闭合普通 Agent/MCP 观察到任务效用、学习采用的完整生产路径。** 有限观察桥的 R1 是作者曾观察的 10/10 host 机械检查，输入明确为人工返回 buffer/receipt；新 HIA/compiler/Core VM/native 均为 0，且 R1 原日志后来丢失。旧 PRED 诊断有唯一实际启动，终态与实际科学调用数仍 UNKNOWN；终端条件风险消费者是源码与 AST 检查，数据执行 0。shared retrieval writer 仍是设计，不能算成已改生产代码。[S01][S02][S03][S04]

同时，**不能把当前主线写成“没有数值消费”**：现有 tabular cognitive ranker 的生产调用链确实读取 model.predict 的数值，并据此排序已准入候选，再被 context core 消费。这是检索排序路径，不是 Memory Cell logits 已进入 canonical Intuition utility；本轮也没有验证该路径的实际部署启用或一次新生产执行。[S05][S06]

本稿审查动作只有固定 Git 对象读取、源文本/身份比较、数学复核和审计原件保存。模型、滤波器、solver、HIA、native、Rust 编译、host 测试、provider、未知任务恢复均为 **0 次新增执行**。没有运行所读 Python，也没有导入其科学模块。NDU 新 actuals 由根代理独立审计，本稿不以本分片的“0”否定其余研究真实发生的运行。

## 1. 资格和保管状态矩阵

| 切片/阶段 | 已确认事实 | 可计入的资格 | 当前不能计入 |
|---|---|---|---|
| finite bridge R0 | 作者记录 host 9/9；旧原协议、结果和日志曾恢复并核 SHA；本稿读取的是当前观察/保管记录 | 历史 host 包装机制与人工数值夹具 | 新有限头 native 或本稿独立重跑 |
| finite bridge R1 | 作者工具观察 exit 0、10/10，test 0.144 s，完整该命令 0.389476287 s；原始 R1 文件在 reset 后已缺失 | 有准确来源和缺失声明的历史观察，不伪造原日志 | 原始日志已重新取得、10 个独立 native 用例、全 H64 资格 |
| finite bridge 新 native 计划 | 计划固定 H3、15 节点、6 admission+1 owned；materialized request protocol=null；installation 检查进程未创建 | 已审源/待执行计划 | 成功编译、native 7/7、真实 owner close/release |
| PRED 旧面板 R1 | 唯一启动 1；初次及同身份轮询观察 running；后续断连，恢复时 session/输出不可取得 | 启动事实；明确 UNKNOWN | 已成功 512 行、已经失败/取消、实际 scientific calls=0 或已知次数 |
| terminal conditional risk | consumer 源码、协议、实际 AST parse/身份检查已存在；consumer imports/executions=0 | 静态可审的定义和拒绝合同 | 条件风险实测数值、退化归因已证、原 UNKNOWN 已消除 |
| shared retrieval writer R0 | 三件设计/计划/索引；production_candidates=0，tests=planned_not_authored | 可落到现存 owner 的设计 | 同 writer 组合实现、原 ledger/consumer 回执闭环 |
| 当前 tabular retrieval ranker | model.predict→确定排序→context core 的源路径存在 | 现有生产源码中的数值消费能力 | 本轮现场运行证明、Memory004/finite-head consumer 资格 |

来源以当前 README、OBSERVED_HOST_VALIDATION、CUSTODY、EXECUTION_OBSERVATION、RECOVERY_STATUS、SOURCE_ONLY_CHECK 为准。[S01][S02][S03][S04][S07]

不能将 R0 9 和 R1 10 相加成 19 个互不重叠的新控制；R1 大部分继承 R0。不能把测试框架报告时间、外层命令时间、native kernel 时间、完整进程 CPU 混用。PRED 的预算与固定完整成功调用数是事前上界/计划，UNKNOWN 情况下并非 actuals。

旧 PRED 的 STATUS、PROTOCOL_ZH、R1_DELIVERY_MANIFEST、PREEXECUTION_IDENTITY 中“0 执行/待审”是冻结时点原件；后来的唯一启动并未反向改变这些历史字节。判断当前状态应联合读取 EXECUTION_OBSERVATION_R1 和 RECOVERY_STATUS_R1；不能孤立摘录旧 STATUS 宣称“从未启动”，也不能把唯一启动写成成功完成。[S03][S08][S18]

## 2. 有限观察头到原整数 Bellman ABI：真正闭合了哪一层

### 2.1 数学状态和完整来源绑定

BoundRequest 不是接受任意 row 的薄包装。它先用原 LoadedFiniteObservationHead 完整重建 artifact，再验证预期 head identity、精确整数 row index、tuple (k,h) 和 query/negative/positive 操作。k 是净正负观察差，h 是真实剩余额度；query 不消费观察，正负转移经原 head.observe，只有当前策略允许 observe 才可推进。bool 不被接受为整数 row。两个完整 head 即使产生相同 ABI config/query，也保留不同 head/task/state 身份。[S09]

本桥严格承载以下子域：

- 所选原 row 的 h≤3；原完整 head 的初始 H 可以大于 3，但只能选择其合法尾部 h≤3 行。
- p 必须精确落在 Q16 网格，p=2/3 拒绝；不做最近值舍入。
- 0<c≤1，固定二元隐藏态、hazard=0、discount=1、单位分类终值、零终止动作成本。
- 原完整 head、编译器标量/分母预算、初始质量位宽和原 ABI 边界全部继续适用。
- prune=False，保留整个正总质量树；没有因低概率或当前 stop 而删除反事实观察分支。[S09][S10][S21]

这让“研究头中的精确状态”和“原整数核的有限数值问题”建立了可审计联系。它没有验证这个符号来自真实工具、传感器或用户，更没有证明 caller 所指的 row 是原 Cell/Agentd 当前状态。

### 2.2 归一化、None 和平局没有被偷换

若所选 posterior 为 n/d，初始质量是 (n,d−n)，不把 posterior 再量化到 Q16。ordinary/hazard=0 的每步质量仍带原 D=65536 因子，剩余 r 步 scale 是 S_r=D^(2r)。所有返回节点必须按

V = G / (Q_w S_r M),  M=m_0+m_1

恢复概率收益。原 ABI root denominator 只有 Q_w S_r；少除 M 会把未归一化分数错误当成有限头 Q。inspect_retained 对全部树节点验证 mass、total、scale、posterior、value、最优终值、观察 Q、上界及动作；raw parser 另核原 policy rank、child rank、reason、frame 结构、计数和 root commit。[S09][S10]

h=0 时观察 Q 继续为 None、mask=false；ABI scratch 的零值只表示不可用槽，不被加入 argmax。h>0 即使最终 stop，反事实 Q_obs 仍保留。原相等时 stop 优先、stop0 优先的规则不改。H3 完整树是 15 个路径节点，只有 10 个不同 (k,h) 坐标；二者不能互换计数。

原报告的位宽说明也限定于这个数学域：所选 posterior 可以超过 64 位；路径深度 t 与剩余 r 满足 t+r≤3，所以 M_t·Q_w·S_r 的保守界约为 2^1249，相关三项幅度界小于 2^1251，远低于原 5632-bit score magnitude 容量。这个耦合界不能推广成任意输入位宽，也不能替代原 checked limb、HIA 编译和机器语义资格。本稿核到 compiler/raw/layout/adapter 的完整相关源码，没有重新逐行验证 131 KB HIA 指令文本。[S01][S10]

### 2.3 返回一致性与实际执行来源有明确分界

inspect_retained 先调用原 validate_receipt，核 image、returned/termination、三个 buffer 的角色/摘要、只读字节不变和成功 commit；随后再检查数值。可是调用者可以自行构造一致 JSON 与 bytes。实现因此明确返回 execution_origin_authenticated=false、owner_currentness_verified=false、native_profile_qualified=false；不能把“返回值正确”提升为“该次服务真实执行且当前有权采用”。[S09][S10]

transport 复用原 NativeIntegerBellman，没有另建服务或改变 ABI。freeze_protocol 绑定完整请求、源闭包和 admission workload；constructor 的三个 case 分别是成功 0、坏 magic 10、越界 p_Q16 拒绝 11，baseline/candidate 各跑一次时共六次 admission。invoke_once 要求原 exact 类型、sequence=0、未 fenced、有原 owner、source/image/protocol 匹配，并在 owned 调用前逐字比较已保存 workload，持久化完整 head 与 INTENT；失败/UNKNOWN fence 原实例，不自动重放。[S11][S10]

关键计账点：**workload mismatch 的检查发生在 constructor 之后。** 它证明此次 owned=0，不能抹掉 constructor 可能已经发生的六次 native。计划上限是一次 build、六 admission、一次 owned，总七次；Core VM/reference 与外层成本应从实际账本另列。原 adapter 的 isolated kernel slot adoption 也不是 production model adoption。

### 2.4 本次新增证据止于 host 机械检查

十个 host tests 明确用 fabricated output/receipt；包括 h0..3、平局、转移、完整 head/坐标替换、非精确 Q16 与大 h 拒绝、大头小 row、同 ABI 不同 identity、只读/模型替换、错误反事实值、一次 synthetic UNKNOWN 围栏、workload mismatch。最后两项用 object.__new__/patch 构造原类控制路径，不会创建 HIA 服务。这些测试有价值，但名称包含 native 不改变实际执行层次。[S12]

R1 original stderr 的观察 SHA 是 46d2b28ca52868665f4a8dc888751d30270131996812286488d46a749b210ae2；当前保管记录诚实标记原 PROTOCOL/RESULT/stdout/stderr 缺失、raw_reconstructed=false。本稿没有这些原 R1 日志，故不作“独立原日志重验”声明。R0 原文件恢复事实也归属作者保管记录，不冒称本稿已重新取得每个原件。[S02]

现有未执行计划还需恢复同 pin/image、取得实际 installation、物化完整 one-run protocol，再由原实例执行并记录 close/release。原 Integer 的 526 与 Stopping 的 115 是旧身份结果；尤其 bridge 使用的 raw.py 已有后续 reason-consistency host 修改，不能继承成新 runtime 的 526 native 资格。[S01]

本稿对四个桥源的 UTF-8 bytes/SHA256 重算与当前清单全部一致；对十四个原依赖，直接查询固定 1ca1 的实际 Git blob，全部与清单一致。这是来源核对，不是数值运行，也不是十四份源码全文审阅。[S28]

## 3. PRED 旧失败面板：新增了正确的诊断程序，但还没有诊断结果

### 3.1 原问题仍然成立，不能用更多记录字段冒充修复

新校准审查明确保留旧阴性结果：已发表原面板报告 regime 相对 HCSN fast 在 Markov/high-hazard 的终端准确率回退 4.6875、3.90625 个百分点；后续更密 bank、renewal 路线也有各自失败门。本稿读取了该报告和新的诊断源码，没有重新读取全部 2,560 条旧 panel 原二进制，因此这些旧数值按“所引用原独立复核报告”归属，不能写成本稿新实测。[S13]

数学上，当前隐态读出与下一观察预测确实是不同目标。对原固定概率 readout，令 w_m 为当前假设权重，μ_m 为条件隐态均值，γ_m=(2p_m−1)(1−2h_m)，ρ 为假设重抽样概率，π 为重抽样先验，则 cursor>0 时

2 P(Y_next=+ | history)−1
= [(1−ρ) E_w γ + ρ E_π γ] E_w μ
  + (1−ρ) Cov_w(γ,μ).

当前隐态分类只用 E_w μ；下一观察预测还包含假设可靠率/持续性及其相关项。首条观察在原模型中不推进假设/隐态，必须单列 ρ_eff=0、γ=2p−1。源码确实按这个时点保存 forecast 和分解，未凭终端标签回填 feature。[S13][S14]

这一恒等式说明两个损失不能互相替代，但**不证明协方差是故障**：正确联合推断本来就可能有非零协方差。任意强制归零并不是由该推导得到的修复。原报告的两假设反例只是代数非等价例，不是已发生于原 NPZ 的可达轨迹，也不是新运行结果。

### 3.2 诊断的输入、分割和独立参考是有边界的

contract.py 固定原 670,011 B panel ZIP 的完整哈希，六成员、manifest、原 protocol/records，以及全部 2,560 行重新投影的输入身份。选择固定索引 256:512 和 1024:1280，即两个已曝光失败族各 128 个镜像对、共 512 条，每条 64 步。所有成员都保留；镜像 pair 是聚合单位，不把 512 行叫作 512 个独立新样本。[S14]

唯一被重放的 actor 是原 2,682 B regime NPZ，原 model/runtime/source identity 固定；base/HCSN 只使用旧记录中已经保存的 score、正确性与累计观测 NLL，不重新执行，也不从 score 猜概率。actor 方法的数据流仅接收观察及自己的 state；family、seed、mirror、末端 label、真实 p/h 和未来观察不传入 actor。这是源级数据流合同，不是进程级隔离证明。

新的七个数组明确区分：

- 初态及每步观察后的 log_joint/joint：每条 65 个状态；
- 观察 t 之前的 forecast；
- 观察 t 后的当前隐态 outputs；
- 联合预测分解；
- 独立参考律的 posterior/forecast。

terminal 不再额外推进一次 hazard。原真实标签只有末端 label，故逐步只给观测预测 proper score；隐态 NLL/Brier/正确性只在终点评价，不制造逐步隐态真值。[S14]

已知律 oracle 使用 prior=1/2、p=4/5、hazard=1/8 或 1/4，并明确不在首观察前转换。其获得 actor 没有的真实参数，仅用于错设/校准诊断，不能当普通部署候选或回调权重的依据。主参考用 Fraction 标量 Bayes 更新；verify_saved 另用正负质量形式、独立概率域 bank 推进核对保存轨迹，不调用原 actor/compiler。保存检查仍有计算成本，不能因名称叫 verify 而从预算中删除。[S14]

### 3.3 预算是事前合同，不是 UNKNOWN 运行的完成账

完整成功协议要求 actor initial 512、forecast/step/outputs 各 32,768；主 oracle forecast/update 各 32,768；独立保存核对器另有 32,768 概率参考步、32,768 Fraction 更新、一次权重 decode。原模型 load 一次。65,536 内部 message evaluations 是冻结源码推导的调用数，不是独立测出的硬件指令数。[S08][S14]

数组数据合计 16,715,776 B；带有限 NPY header、其他原件、一次 ZIP_STORED 与终态后，协议保守输出上界小于 64 MiB。原计划 CPU 180 s、main wall 240 s、外层 timeout 245 s；不声称 main 计时包括 Python 解析/此前标准库导入或最后 stdout。本稿未执行这些限制，不能把数字写成 actual CPU/RSS/完整进程测量。

R1 三项边界修订值得保留：在导入 local contract 前禁用 pycache；独立 checker 核 cursor/terminal label/无逐步 truth/base 保存字段及类型；成功意向 receipt 写完后仍在取消 alarm 前检查截止。因最后检查可能失败，**内层 accepted=true 不能取代原外层 exit 0、无 FAILURE 及完整原件一致**。[S08][S14]

### 3.4 实际状态：一次启动，终态不可恢复

EXECUTION_OBSERVATION_R1 记录唯一启动和原身份 running 轮询；断连后恢复检查发现原 session 不存在、临时输出及 outer wrapper/prepared 目录缺失。因此 returncode、timeout status、科学调用数、completed rows 和 result accepted 继续为 null/UNKNOWN。不能因目录缺失推断从未运行，也不能因曾 running 推断全部完成。原冻结源胶囊与当前三份脚本、协议、身份文档一致，只证明源码保全，不恢复丢失的执行事实。[S03][S08][S18]

本稿没有接原 job、没有另投 Colab/provider、没有用新运行填旧 pin。当前没有可供归因分析的合格 512 行结果；因此“联合校准造成旧退化”“oracle 已改善”“新目标已修复旧门”都仍缺实证。

## 4. 终端条件风险消费者：定义正确，来源门仍未满足

### 4.1 三个恒等式的范围

给定冻结参考律下 q=P_ref(Y=1|完整旧观察)，保存正类标量 p，原实际动作 d，以及 d*=1{q>1/2}，理论及 consume.py 分别实现：

- 0–1 条件超额风险：|2q−1|·1{d≠d*}；
- 单坐标 Brier 条件超额风险：(p−q)^2；
- 自然对数条件超额风险：KL(Ber(q) || Ber(p))。

Brier 是单坐标 (p−Y)^2 约定，没有额外系数 2。d 使用原 plus−minus>0，不强行替换成 p>1/2；因为原两个 F64 输出之和只在容差内归一化，这两个阈值不必逐位一致。[S15][S16]

p 从保存 binary64 精确转成 Fraction；q 从原保存规范 Fraction 读取，不重新滤波。q 在两状态名义律下有 [1/29,28/29] 范围，原 64 步分母保守 <2·40^64，故位数≤342。代码核此边界及原 F64 投影。p=0/1 时 KL 明确保留正无穷，不 clipping、不删行；逐条和逐镜像对的 0–1/Brier 精确保存，描述均值另用 Decimal。

KL 400/440 位两种公式交叉比较、差≤10^-300，仅是数值一致性检查，**不是严谨区间包络，更不说明参考概率律有 400 位真实性**。名义有理 p/h 不自动等同原有限精度 RNG/浮点比较的逐位生成分布；更不等同真实工具/用户环境的分布。[S15]

非负超额是参考最优性的数学结果，不是“候选失败原因已定位”。一次真实 terminal label 的经验差可以为负，而该参考律条件期望非负，并不矛盾。条件风险也不生成新 label 或人口层面的显著性。

### 4.2 消费者没有绕过原 UNKNOWN

admit_original_success 要求输入 pin 全部为确定哈希；当前模板四个 raw/outer/stdout/stderr pin 为 null，必拒。[S24]还要求原真实 outer returncode=0、唯一 invocation、无 timeout/failure、原完整 inner/stdout 一致、完整 512 行；原 ZIP 必须正好 23 成员、22 个 manifest 项、七数组和五份原源身份匹配，权重和原已选择记录逐字不变。[S16][S17]

该链仍只是**字节保管与一致性检查**，不是签发者/执行主机认证，也不产生当前 owner 权限。它依赖操作者从原调用真实恢复 pin，不允许用另一次重放填模板。代码没有导入 actor/filter/generator；对原七 NPY 作标准库读取与有限性核验。只有来源门通过才创建独立输出目录，不写原 artifact/log 目录。

计划 CPU 60 s、main wall 90 s、输出 4 MiB、最多 512 条风险/256 pair/6,144 Decimal ln；这是独立未来消费成本。SOURCE_ONLY_CHECK 已发生的只有 Python AST parse、import 名称检查和文本身份；consumer 仍 0 imports/0 executions。本稿完整审读 consume.py，未见所述恒等式、原动作保持、infinite KL、缺证拒绝和时点边界的必改错误；这不是运行资格。[S04][S16][S17]

当前原成功 outer/raw 缺失恰好阻断消费。不能以“代码已完成”或“AST 通过”把 UNKNOWN 改成 accepted。

## 5. Memory 与共享 retrieval writer：原拥有者可复用，但组合没有自动完成

### 5.1 已有内容来源、上下文和物理终态，应准确承认

Memory 原审查将 CognitiveStore source/citation/revision/content hash、bounded RetrievalObservation、current retrieval context、原控制 request、实际 serialized context、NativeRunRecord 和 durable capture 分层。内容来源可重验，不代表命题正确；context 已准备不代表 provider 接收；terminal completed/settled 不代表 task utility 或二元正证据；失败/缺失/censored 也不是负证据。这个分层与有限观察模型的适用条件相容。[S19][S27]

后续具体接入应优先从原拥有者读取事实：原 control 按 exact request id 读 dispatch/observation，存在 capture 时再核原 attempt/endpoint/request/immutable response。公开 struct、caller clone 或同值 digest 不自动变成认证来源。真实 terminal 后的完整 trace 只适用于后续合法用途，不能回写为当次动作前状态；生成批次/实际输入消费的证明也不能由初始 request hash 或完整最终 trace 替代。

本轮 Memory 分片另有 hepta_audit 独立审阅：全文四份文档，直接核固定 1ca1 的八个生产源身份和相关路径；五个设计 before blob 仍与 d951 设计索引相同。其完整报告/JSON 已保全为不可变 bundle **5a316953f5d89a029a15865c71134e0cb49908f1**，9,749 B，SHA256 **4a33b517b48f6d7efdaca858114c6b989e83c9467097b9062c9f0fa35f758d4e**。本稿直接读回该 bundle；另亲自全文读当前 retrieval sink，并核 core/ranker/CLI 相关段与四个 current blob。没有把上游 37 个文件职责全部归为本稿重审。

### 5.2 当前确有 tabular 预测到排序的数值消费者

cognitive_ranker.rs 的 rank 在原 identity/current 校验内调用 self.model.predict(sensor,action)，按 prediction.value.raw() 降序、原位置稳定打平，写回原 admitted items。任一 candidate 不支持时整次 abstain，保持原排列；不是暗中给未支持 action 造值或伪造 propensity。cognitive_context_core.rs 实际调用 rank 并使用返回排序、policy digest 与 propensity。[S05][S06]

因此正确说法是：**现有源中有 bounded tabular retrieval 数值消费；本轮没有新增或实测该消费者。** 它不证明另一条 Memory Cell value→canonical Intuition score 路径已接通，不证明 pending Memory004 草案已安装，也不证明用户效用。deterministic propensity=1 仅说明该排序政策本身，不产生未覆盖动作的反事实可识别性。

### 5.3 共享 writer 设计仍未实施

固定当前 cognitive_retrieval_learning.rs 仍自持 Mutex<LedgerWriter>，构造 new(writer)；append 原事件后把 ProductionLedgerError 转成 String。原配置继续双向排斥 standalone retrieval learning 与 shared terminal process bootstrap。目录只有三份设计/计划/索引，没有生产 patch；生产候选 0，所有新增测试 planned_not_authored。[S20][S22][S25][S26]

设计的最窄方向合理：复用原 IntuitionPolicyLearningSink 的同一个 Arc，通过原同步短 with_writer 借用；bootstrap 内先核 identity 和原 Arc::ptr_eq，再派生内部 retrieval adapter；config 提供默认关闭、无 caller writer 参数的显式 opt-in，保留旧互斥与 standalone 构造，不新增 writer/trust/runtime state，不把 guard 带入 async。原 runtime 的消费顺序可复用，约 100 行仅是估计，不是实际 diff 或资格。[S20][S26]

这种组合即使未来完成，也只闭合“同一活 writer”。retrieval episode、原 native request、Intuition run/Decision 和 Observer attempt 是不同身份。相同 ledger、相同字段名或可 join 的 context digest，不等于已有授权的完整任务谱系。

### 5.4 两个具体产品缺口在当前代码中仍可见

第一，native_cli_shared_learning::Prepared::run 构造 NativeIntelligenceLearningRunV1 时仍是 **context_query: None**。driver 的 retrieval 能力存在，不等于这个 colocated CLI 已启用它。不能从摘要重建 query，也不能只把 None 换 Some 就宣称普通闭环。[S23]

第二，core 的 learning append 经 spawn_blocking 后，把 JoinError 和 sink String 都折为 RetrievalLearningUnavailable；成功 AppendReceipt 也没有进入返回 context。原 ledger 若已提交、随后 witness/source/transport 出错，上层错误不能解释成“没有提交”。R0 设计正确地把 typed ACK/intent consumer 单列为后续依赖；不能用临时 Map 或重新跑 retrieval 弥补原回执。[S06][S20][S22]

已存在 append_outcome/correction lineage 也不等于新 delayed-observer producer 已部署。一次 physical request 的 capture response 不可替换，冷恢复 query 原意图不会生成新的 correction。新 correction 应沿原独立 Observer、同 episode 线性 predecessor 和持久意图，不能覆写原 response，更不能计为新的独立成功观察。[S19]

## 6. 对“真实在线学习、PoUW、取代 BP”的实际含义

本次增量加强的是精确数学问题的编译/适配、诊断设计、来源保管和拥有者组合设计。它没有提供任何“更多用户→更多有效标签→权重采用→同目标净收益”的新系统实测，也不能从有限 Bellman Q 的精确求解推出 foundation representation 已训练。

| 原目标所需环节 | 本次切片新增了什么 | 仍须取得的实际证据 |
|---|---|---|
| 授权 Agent/MCP 可见轨迹 | 本范围未新增生产 collector/cohort/consumption 接线 | 原普通客户端/事件 spine 的实际来源与动作前消费边界；不能读取 hidden reasoning |
| 真实观察内容 | 原 Memory/native capture 入口及复用路径被精确定位 | 原 owner 持久消费关系、registered decoder、撤回/缺失/重复语义 |
| 精确有限观察政策 | 完整 head/row→原整数 ABI→完整返回树的 host 适配 | 同 frozen source/install 的首次真实 native 构建、admission、owned 和关闭回执 |
| 当前 scorer 消费 | 承认已有 tabular retrieval 排序；定位另一数值消费缺口 | 所选 Cell 数值真实进入所声明 objective 的原消费者，且默认/显式安装状态可核 |
| 学习 writer/谱系 | 同 Arc 组合的窄设计 | 实际 patch、原 same-owner/cold-reopen tests、完整 typed ACK 与 Decision/Outcome join |
| PRED 目标一致性 | 完整旧轨迹诊断程序、三个条件风险恒等式 | 原唯一诊断 actuals 恢复；任何新机制另冻协议，不能改写当前 UNKNOWN |
| useful work | 正确区分次数/成本/终态/效用 | 同目标独立 Outcome 与全部成本；正确 native 输出不是净有用性 |
| BP 替代 | 未新增相关证据 | 表示学习/泛化/持续训练和精度成本的实际比较；不能把 authored policy 编译称权重学习 |

[S01][S03][S16][S19][S20]

有限头 h 只数已接受有效观察，不限制付费失败次数、未知保留、总费用或物理截止。原预算报告已指出 A（attempt）、C（consumed）、R（reserved）、D（绝对 deadline）与 h 不可互换；新数学 head/rebase 不返还它们。同一自适应观察流若并行派发多个调用，还可能在第一结果已应 stop 后继续付费；仅守总 H 不证明执行了原策略。这些是接线必须保留的合同，不是本次已实现的观察所有者。[S27]

不存在一个可由当前三个研究目录消除的“所有 blocker 已闭合”结论。当前最窄实际断点依次是：

1. finite bridge 的真实 native qualification 与实际 instance closure 仍为零；
2. 原内容/terminal 到注册符号或独立 utility 的真实消费关系尚未建立；
3. shared writer、typed ACK、明确 query/current provider 及任务谱系仍未实现组合；
4. 唯一旧 PRED 诊断终态和原件缺失，条件风险消费者没有合格输入；
5. 源码和数学恒等式不能替代任务收益、在线采用或跨用户泛化的实测。

这些是本固定 cut 的证据边界，不能靠借用旧 526/115 native、旧 owner tests、另一个研究分支的 243 方法，或把 AST parse 记作运行来关闭。后续任何资格应绑定新精确 source、输入、机器、预算、真实终态和保管链；UNKNOWN 原任务继续沿原身份查证，不新开替代任务填旧结果。

## 7. 本审实际读取范围、交叉审阅与限制

READ_SCOPE.json 逐文件列固定 path/blob、UTF-8 bytes/SHA256、全文或所读行段、当前身份验证以及“只核身份”的依赖。它包括：

- 新 finite bridge 四源、原 compiler/layout/raw/adapter 全文和该目录全部九份研究记录；
- PRED 三份诊断源、协议、身份、状态、恢复/执行观察、diff、交付清单；原 source capsule 仅核 metadata 和八份 current 文件嵌入内容相等，不声称全文重审其中保留的 R0 内容；
- terminal conditional risk 完整 consumer、theory、protocol、template、status、README、AST/source check、root review 和交付清单；
- Memory 原审查、共享 writer 三份设计材料、预算/时钟审查及 PRED 校准审查全文；
- 当前生产 sink 全文，以及 core 的排序/append、ranker 的 rank、CLI request 构造段；同伴八源核对另有独立归属。

本稿不重审原 HIA 全部指令、不重取旧 panel ZIP 全部数据、不执行 source-only consumer、不接任何未知 Colab/HIA/host job，也不宣称覆盖 Memory 原报告 37 源的全部职责。当前所核范围未发现必须改写上述有限数学映射、风险恒等式或资格声明的实质错误；真正未闭合项是已明确记录的执行、消费、owner 组合与任务收益证据。

ROOT_SOURCE_REVIEW_R1 中 e88de376… 的字段名 final_transport_git_blob 指的是完整 transport **JSON bundle**，不是 transport.py 源 blob。已读该 bundle 并核其桥源/文档与当前内容相等；实际 transport.py 仍为 421fe1eaf3cbc00eca1a3daaec66dee14dbf5ec5。不能把两个不同角色的 SHA 当成源漂移。

本稿保持原冻结“零执行”元数据作为历史原件，同时将后来唯一启动的 UNKNOWN 单列；没有覆盖原件、没有重建丢失日志、没有更改任何仓库 ref。报告与范围/状态会以完整 UTF-8 不可变 Git blob 保全，后续统一归档与 ref 发布由根代理处理。

## 固定来源

[S01]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/research/cell_system_review_20261231/finite_observation_native_bridge/FINITE_OBSERVATION_NATIVE_BRIDGE_REVIEW_ZH.md
[S02]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/research/cell_system_review_20261231/finite_observation_native_bridge/OBSERVED_HOST_VALIDATION_R1.json
[S03]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/research/cell_system_review_20261231/pred_old_panel_diagnostic/EXECUTION_OBSERVATION_R1.json
[S04]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/research/cell_system_review_20261231/pred_terminal_conditional_risk/SOURCE_ONLY_CHECK.json
[S05]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/codex-rs/hepta-agentd/src/cognitive_ranker.rs
[S06]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/codex-rs/hepta-agentd/src/cognitive_context_core.rs
[S07]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/research/cell_system_review_20261231/finite_observation_native_bridge/CUSTODY_AFTER_RESET_R1.json
[S08]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/research/cell_system_review_20261231/pred_old_panel_diagnostic/PROTOCOL.json
[S09]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/tools/hcsn/finite_observation_native_bridge_20261231/bridge.py
[S10]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/tools/hcsn/integer_mass_bellman_native_20261231/
[S11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/tools/hcsn/finite_observation_native_bridge_20261231/transport.py
[S12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/tools/hcsn/finite_observation_native_bridge_20261231/test_bridge.py
[S13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/research/cell_system_review_20261231/PRED_CALIBRATION_GAP_REVIEW_ZH.md
[S14]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/tools/hcsn/pred_old_panel_diagnostic_20261231/
[S15]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/research/cell_system_review_20261231/pred_terminal_conditional_risk/THEORY_ZH.md
[S16]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/tools/hcsn/pred_terminal_conditional_risk_20261231/consume.py
[S17]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/research/cell_system_review_20261231/pred_terminal_conditional_risk/PROTOCOL.json
[S18]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/research/cell_system_review_20261231/pred_old_panel_diagnostic/RECOVERY_STATUS_R1.json
[S19]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/research/cell_system_review_20261231/MEMORY_RETRIEVAL_OBSERVATION_REVIEW_ZH.md
[S20]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/research/cell_system_review_20261231/shared_retrieval_writer/SHARED_RETRIEVAL_WRITER_DESIGN_R0_ZH.md
[S21]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/tools/hcsn/integer_mass_bellman_20261231/compiler.py
[S22]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/codex-rs/hepta-agentd/src/cognitive_retrieval_learning.rs
[S23]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/codex-rs/hepta-infer-worker-host/src/native_cli_shared_learning.rs
[S24]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/research/cell_system_review_20261231/pred_terminal_conditional_risk/INPUT_PINS_TEMPLATE.json
[S25]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/research/cell_system_review_20261231/shared_retrieval_writer/SHARED_RETRIEVAL_WRITER_DIFF_PLAN_R0.json
[S26]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/research/cell_system_review_20261231/shared_retrieval_writer/SHARED_RETRIEVAL_WRITER_SOURCE_INDEX_R0.json
[S27]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/research/cell_system_review_20261231/FINITE_OBSERVATION_OWNER_BUDGET_CLOCK_REVIEW_ZH.md
[S28]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/research/cell_system_review_20261231/finite_observation_native_bridge/SOURCE_MANIFEST_R1.json
[S29]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/research/cell_system_review_20261231/pred_terminal_conditional_risk/STATUS.json
[S30]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/research/cell_system_review_20261231/pred_old_panel_diagnostic/STATUS.json
