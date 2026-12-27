# 固定 FIT64 / joint96：递归 NDU 训练权重的精确构造

状态：完整源码候选，尚未执行构造器、独立检查器或资格入口。没有新增拟合、Reader、encoder、模型、flow、指数计算、图重建或风险 oracle。全部新 actual 槽为 null。

本包只把已经完整保留的三个科学输出转成离线训练权重。输入是本次 joint96 的 COMMON_CLOCK_GRAPH.json、COMMON_CLOCK_TEACHER.json 和 SHARED_PUBLIC_POLICY.json，总计 8,905,210 字节。原始包为 Git blob 2996d725bc1fe9d6cc45ddf50f1327aed6408780；Root 已报告实际接受提交 877feda3aeebb0769e93dce00d16da0eb722d29a。具体逐文件长度、SHA256 与原 H 身份见 INPUTS.json。本包不重新运行这个 H。

## 1. 冻结定义和适用范围

本作者全文读取的定义是提交 20185d6f10923d1b577df05042c9e0a6faed4ce4 中的 NDU_POLICY_REGRET_TRAINING_ZH.md。Root 后续报告 247b3b2cad5a172a70a0dc5853f7346b456c0f34 的五项修订；epsilon、G、support、lambda 定义未变。本包记录后继身份，但不冒称已全文读取后继。完整训练成本 k0、条件 iid、量化裕量和 F64 更新误差属于以后真正训练与步长选择的条件，不由本次权重计算代替。

固定原 64 世界 law、共同前缀、task head、encoder、转移、费用、P、时钟和合法菜单。当前全图 3,368 个节点；本构造只为 queried 的 1,960 个节点中的 240 个选择节点造权重。其他节点保留在原输入，不被改写。用于训练的状态只能是原有 800 个公开 Q24 词和合法掩码。support、世界名与 gid 仅用于离线核验和占用率上界。

原 scalar teacher 是无额外风险限制的比较上界。对一个满足原双风险约束的候选，其相对 scalar optimum 的 regret 仍是相对 constrained optimum regret 的上界；本计算本身不使候选风险可行，也不证明共享 actor 能实现这 240 个标签。

## 2. 每一行计算什么

对选择节点 s 的合法动作集合 A_s，原 teacher 给出规范有理区间 [L_sa,U_sa]。按合法动作的最大下界选择目标 a_s；下界平局取最小槽号。四列原 Q（含非法列 null）和原合法 mask 全部原字保留。

\[
U_s=\max_{a\in A_s}U_{sa},\qquad
\epsilon_s=U_s-L_{s,a_s},\qquad
G_s=U_s-\min_{a\in A_s}L_{sa}.
\]

\[
\bar d_s=\frac{|S_s|}{64},\qquad
\lambda_s=3\bar d_sG_s,\qquad
\nu_s=3\bar d_s\epsilon_s.
\]

\[
\Lambda=\sum_s\lambda_s,\qquad
\epsilon_{\rm numerical}=\sum_s\nu_s.
\]

所有分数采用两个十进制字符串 [numerator,denominator]，分母为正、最大公因数为 1；零唯一写为 ["0","1"]。所有运算使用 BigInt 和精确有理数，不把分数转成 Number，不调用 Math.exp，不估算未来梯度、误差率或参数增益。

每行字段如下。

| 字段 | 含义 |
| --- | --- |
| index / audit_new_gid | 原表顺序及离线节点身份 |
| canonical_public_key | 原 JSON 字符串，解析后恰为 [800 个 Q24 词,4 位 legal mask] |
| legal_mask / action_map | 原合法菜单及真实动作含义 |
| target_slot / teacher_q_interval | 原 max-lower 标签及全部四列 Q |
| support_audit_only / support_mass | 离线世界集合和质量，禁止成为推理特征 |
| occupancy_upper | 精确 \(\bar d_s\) |
| upper_max / lower_min / target_lower | 原区间导出的三端点 |
| epsilon / G / lambda / numerical_contribution | 上述四个精确量 |
| training_target_weight | \(\lambda_s/\Lambda\)，若总权重为零则为 null |
| group_slot / within_group_weight | 固定离线分组及组内训练分布 |

canonical_public_key 已包含完整公开向量，不再额外复制第二份 x800。任何后续训练消费者必须解析这个原字符串，并维持全部词的顺序。

## 3. 占用率和敏感度为何有效

原 32 个 queried 根节点的支持各有两个世界；根支持互不相交，合为原 64 世界。两个消费者都核验这个事实。服务边的 child support 是 parent support 的不交穷尽划分，边质量等于 child support 的整数大小；选择边保持整个 parent support。全部 queried 边仍在同一程序内，并且图无环且全部节点从登记根可达。

对任意合法单条执行路径，每个节点至多访问一次，到达节点 s 必意味着原世界属于 S_s。因此，不论具体合法策略如何选择动作，
\[
d_\pi(s)=\Pr_\pi(\text{到达 }s)\le |S_s|/64.
\]
这没有将潜在世界身份交给 actor，也没有假定不同输出或模态独立。共享 public-key 策略只缩小合法策略类，不会破坏该上界。

时钟核验遵守原 producer 的实际语义：service.state 与 service.started_state 都记录服务开始时的 t，后继节点输入时钟才是 t+duration。common_clock_graph.py 先保存 node state，再调用 start_next 生成 started_state；finish_service 才使后继推进。构造器和检查器均按这一约定核首尾，不能把 service.state.t 误当完成时刻。

每条路径的后前缀服务时长由时钟逐边望远镜求和，最多为 9；held P 的两个词均在 [-Q32,Q32]。原 kernel 的
\[
a=(4Q32-P_L-P_R)/(256Q32)
\]
因此落在 [1/128,3/128]。共同前缀恰有两个单位，P0=(0,0)，且全部前缀费用已经计入原 terminal G。本构造不再次扣费。逐前缀质量和 prefix_R 到 queried roots 的接合也被核验。

对 x,y∈[-4,0]，
\[
F_E(x)-F_E(y)=
\frac{16E(x-y)}{[4+(1-E)x][4+(1-E)y]},
\quad \kappa_E(x,y)\le E.
\]
沿任何路径的累计指数最多 \(1/8+27/32=31/32\)，所以总敏感度小于 3。这里无需计算指数：\(e^{31/32}<e<3\)，后一个严格界由阶乘级数与 \(k!\ge2^{k-1}\) 得到。

在已接受 teacher 区间确实包围原 scalar Q 的前提下，
\[
0\le\epsilon_s\le G_s\le4,\qquad
\delta_\pi(s)\le\epsilon_s+G_s1_{\{\pi(s)\ne a_s\}},
\]
于是原精确 secant 展开给出
\[
V^*_0-V^\pi_0\le
\epsilon_{\rm numerical}+\sum_s\lambda_s1_{\{\pi(s)\ne a_s\}}.
\]
构造器不再次证明原 flow 区间正确性；其来源是已经接受的原科学输入和冻结 kernel。它核验的是本次转换需要的结构、标签与精确算式。

## 4. 固定至多四个组

唯一分组规则是在执行前固定的 target_slot=0,1,2,3。输出仍登记全部四个槽，明确区分空组和存在行但 lambda 总和为零的组。只有行数非零且 lambda 总和严格正的组进入 active_group_slots。

若 \(\Lambda>0\)，设 \(M_i=\sum_{s:a_s=i}\lambda_s\)，则
\[
\pi_i^{\rm train}=M_i/\Lambda,\qquad
\pi_{s|i}^{\rm train}=\lambda_s/M_i
\]
仅在 \(M_i>0\) 时定义组内分布。每个组和每行的归一化均由独立 checker 用交叉乘法核验。总和为零时全部需要除以 Lambda 的字段为 null，不构造 0/0；活跃组为空，不能把此分支认作风险已通过。

这些是固定训练目标的组权重和组内抽样法则。未来优化器选择的 sampling q_i 尚未计算，所有 optimized_sampling_q 字段为 null。它既不是输出动作概率，也不是把多模态输出物理混合的权重。以后如使用组梯度、pilot 或成本份额，须按真正组分布重新定义成本与二阶矩，保留完整固定成本 k0。

## 5. 两套独立算法

construct_training_weights.js 以规范有理数进行逐项加减乘除，并用入度/Kahn 顺序验证 DAG。它逐行保存完整的已完成结果；任何异常携带 current_phase/current_row 和 first_error。

check_training_weights.js 不导入构造器的有理运算函数。它重新从三个原 UTF8 输入取数据，使用颜色 DFS 核无环与可达性。它先取所有原 dyadic 分母的最大值 D，将全部端点升到同一整数格点，再计算：
\[
\lambda_s=\frac{3|S_s|(U_s^D-L_{\min,s}^D)}{64D},\quad
\nu_s=\frac{3|S_s|(U_s^D-L_{\mathrm{target},s}^D)}{64D}.
\]
此后只用整数累加和交叉乘法核验输出分数、组和及归一化。输出 numerator/denominator 的规范性也独立检查。两者共享的只有已经冻结的 UTF8/SHA256 工具，不共享权重数学、图遍历或目标选择计算。

两份源码都只消费固定 SHA 的三个原文件。任意输入字节改变会在解析前拒绝。输入中的普通 JSON number 逐项要求 safe integer；rational 端点保持字符串。静态输入结构检查仅确认原三文件包含 635,972 个 safe-integer 数字叶和零非整数数字；这不是运行新构造器或取得任何新权重。

## 6. 固定执行入口和结果保全

未来 Root 审阅后只调用一次 runJoint96TrainingWeightQualification，参数见 QUALIFICATION_REQUEST.json。runner 先核两份数学源码完整 SHA，调用构造器一次，再仅在构造成功时调用独立检查器一次。没有可调参数、备用算法、预算扩大或第二次尝试。

返回三个原始 UTF8 输出：
- WEIGHTS.json：构造器返回的完整成功结果或失败前缀。
- INDEPENDENT_CHECK.json：独立检查器若已调用，则保存其原结果。
- RESULT.json：本次调用数、来源、输出 pin、计数和第一错误。

输入源码准入失败时，两次数学调用都可以为零；构造失败时 checker 为零。成功资格要求两个实际调用各一次并完整返回、两结果 complete=true、first_error=null、独立检查的 checked_rows=240。不能只凭某个 complete 布尔值跳过原数据和输出 pin 接合。若 V8 被中止、序列化失败或运行时被替换，必须保留所观察前缀并记 incomplete，不把未返回内容补成成功。

runner 是内存函数，不写文件、宿主或普通 Git ref。Root 负责保存原结果；不能用本源包触发旧科学任务。未执行的实际输出值仍为 null。

## 7. 有界算术与工作量

每个组件独立限制：2048 位 checked BigInt，100,000 次已插桩的 checked arithmetic，4,000,000 次 gcd 余数步骤，1,000,000 个 guard，最多 4,096 节点/8,192 边/240 行/192,000 个公开词，60 秒协作式工作时间。资源 JSON 明确哪些固定位运算、比较、精确格点商、解析、排序、序列化与 SHA 工作由结构/字节帽另行覆盖；这些工作单位不冒充机器指令数或原科学 flow meter。

对固定输入，D≤2^256。以公共分母64D计，lambda 总 numerator≤5760D；归一化分数的 numerator/denominator 均小于2^270。构造器的未约分乘积和和在这些不变量下少于600位，运行时仍逐项设置2048位拒绝边界。checker 对候选线材整数先限长/位宽再交叉乘法，不依赖候选自报的位数。

单行完整序列化≤12,288字节，全部240行≤3MiB，WEIGHTS≤4MiB；检查与总结果分别≤128KiB。wrapper 另记录总 SHA/UTF8 工作帽及125秒协作式总时间。没有声称这些是 V8 RSS 或可抢占系统调用的硬限制。没有新主机、线程、文件描述符、网络、模型或底层 Owner 操作。

当前只完成原输入结构阅读、源码编写与静态接口复核；没有取得新的 Lambda、epsilon_numerical 或权重实际结果，也没有宣称能够通过所有工作帽。

## 8. 后续实际含义

本包成功只产生一个可检查的离线 NDU regret 权重表和固定训练组。它不提供 actor 参数，不改变已接受 task head，不证明任何新的错误率、NDU 改善、泛化、推理资源收益或 shared actor 表示能力。

下一阶段才能在已固定结构、量化与真实训练成本下拟合。候选是否可替换原策略，需要保持原收费/角色语义，在同一完整候选策略上分别验证 NDU 和两风险。原 geometry 的“没有发现某类矩形 XOR”也不能被本权重表升级成全部240行已可参数化实现。
