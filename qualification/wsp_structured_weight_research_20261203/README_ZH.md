# Hepta结构化权重编程：共享模型、同目标梯度对照与真实数据链

本次最关键的新增结果有两项。第一，原生Rust子系统已经用**一次参数修改生成同一个checkpoint，同时通过两张原始开发图的完整价值门**。第二，同目标、同半径的三种一阶方法及其全部24个固定检查点已完成真实参数执行、全状态价值核验和回滚验证。对照同时发现一个价值更高但不属于当前充分约束族的合法策略；因此最小改动证书没有解决最大NDU目标。

这里的图模型为4,332参数研究模型，实际编辑147个continuation Q参数；它与pocket4上321,908,998参数Laya基座身份不同。新结果没有证明真实交易盈利、未见环境改善或全参数全局最优。全部旧失败、负收益、坏参考缓存及未知成本均保留。此次是持续研究检查点，没有声称全部blocker或连续20小时要求已经完成。

此前详细研究保存在[上一检查点](HISTORICAL_FINDINGS_BEFORE_SHARED_AND_MATCHED_GRADIENT_ZH.md)；其中“未执行”“正在实现”是当时状态。更早的完整历史仍保留在原目录。当前进展和未闭合范围见[目标与blocker表](BLOCKERS_ZH.md)。

## 1. 一个实际共享候选已通过两图

原始checkpoint及原范数anchor仍为 `cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b`。本次仅生成一个delta147，执行一次Q147 ADD，得到同一个384,677字节候选：

`d2fe28fb258cacd9f64ddc2b1cf8693fb279cca5602ab35ff13f05d58ea60770`

| 已见开发图 | 根价值增加 | 正 / 等 / 负状态 | 动作变化 |
| --- | ---: | --- | ---: |
| IID_000，803状态 | 0.055801573485677027 | 12 / 791 / 0 | 5 |
| IID_001，510状态 | 0.011432723008256523 | 6 / 504 / 0 | 3 |

全部424条原P约束和426个语义成员均保留；两个完整价值门使用完全相同的实际候选。只有两个门都通过后才给出一个聚合接受决定。实际修改平方范数0.03639586139196551，原平方半径0.383809025076494，使用约9.4828%预算。原P最小slack约9.313191641914697e-10，所有行非负；P+仍有5条极小负slack，最小约−3.410424e-15，按原冻结协议仅作为数值诊断。

实际工作为1次QR、1次参数ISA、1,313行hidden、2,626行完整head和4次原生exact DP。独立检查完整参数RNE加法、全部原/新Q分数与动作、4次精确策略值、原P/半径和路径下界，没有重算hidden/exp/QR。6个原生前置拒绝、18个语义篡改拒绝均正常返回指定拒绝码，没有把panic或超时算作拒绝成功。

科学owner全部实质工作及证据核验成本2.919290 CPU秒、5.903172268墙秒；原生科学子进程为0.199861 CPU秒。源构建累计139.045058426 CPU秒，包含所有失败和格式操作；输入连接0.050412 CPU秒，完整私证提取/归档5.465014 CPU秒另列。GPT推导、实现、传输和整个研究的全部成本尚未完整计量。

该结果关闭了“两个各自有效模型是否能变成一个实际共享模型”的具体开发图缺口。它同时暴露代价：IID_001共享模型收益低于单图专用解的0.05088148116877729，修改范数也更大。未见样本和全局目标均需继续验证。

证据：[共享实际结果](shared_candidate_actual/RESULT.original.json)、[完整成本](shared_candidate_actual/COMPLETE_COST.original.json)、[全部调用及拒绝](shared_candidate_actual/ALL_CALLS_AND_REFUSALS.json)、[实现与限制](shared_candidate_actual/README.md)。原生增量已提交[HeptaRuntime draft PR #328](https://github.com/TrillionniumFoundation/hepta-runtime/pull/328)，固定head `9841c5241f7263777d2769509169ff0e3480da75`，叠加在PR320的 `ac368109dd8d3c178bccc53b4c2dff202ef70277` 上；均未合并或部署。

## 2. 同目标一阶对照：全部固定点已实际执行

原来的DIRECT/PGD ridge对照和这次P/P+目标不同，不能混用。本次固定与直接编辑相同的原P、增加余量后的P+、原始Q147和R0，对每张图从零乘子开始，分别运行dual projected gradient、dual FISTA、固定行序cyclic coordinate方法。每条轨迹固定16,384步，保存16/256/4096/16,384四个点，合计6条轨迹、24个点，没有提前停机或按结果筛选。

三个算法均针对同一对偶目标，独立程序精确核对每个点的非负乘子、全部C转置乘法的RNE存储、真实参数加法、原P/P+每行slack、原范数与对偶下界。后续24次原生独立事务均从相同原父模型开始，保留全部请求、原生结果和独立完整值数组；没有只评价P通过的4个点。

| 方法 / 图 | 16步价值门 | 256步价值门 | 4096步价值门 | 16,384步价值门 |
| --- | --- | --- | --- | --- |
| PGD / IID_000 | 拒绝 | 拒绝 | 拒绝 | 拒绝 |
| FISTA / IID_000 | 拒绝 | 拒绝 | 拒绝 | 拒绝 |
| 坐标下降 / IID_000 | 拒绝 | 拒绝 | 接受，P通过 | 接受，P通过 |
| PGD / IID_001 | 拒绝 | 拒绝 | 拒绝 | 拒绝 |
| FISTA / IID_001 | 拒绝 | 拒绝 | 拒绝 | 拒绝 |
| 坐标下降 / IID_001 | 拒绝 | 接受，P未通过 | 接受，P通过 | 接受，P通过 |

5个候选通过实际完整价值门，4个同时通过原P、原半径与严格目标族；另外19个均验证了完整父checkpoint字节回滚。坐标下降4096与16,384步在每张图达到相同权重和策略，根增益分别0.055801573485677027、0.05088148116877729，与原单图直接编辑相同；修改平方范数也在最后舍入位内一致。

PGD和FISTA在16,384步的原P最小slack分别仍为：IID_000的−0.00158229、−4.06122e-8；IID_001的−0.00109515、−4.20576e-7。很小的凸目标差或约束违约并不保证离散策略与完整状态价值相同。例如IID_000 FISTA的根增益已经为正，仍有5个状态价值下降，因此被完整门拒绝。

这里不能把三种一阶方法等同于端到端backprop训练。这一组比较补充了此前相同ridge目标的DIRECT/PGD模型训练实验，回答的是“用同一个语义约束目标时，求解器的精度、成本及实际策略后果是什么”。不能据有限两图宣布直接法普遍优于梯度方法。

固定优化器、编译、5个数值测试和精确诊断合计4.803146 CPU秒、8.536005463墙秒。全部24次实际质量事务和完整独立核验另用12.552637 CPU秒、13.079162538墙秒；其中独立checker阶段6.245218 CPU秒。以上不同实验的控制、保存与编译范围不同，不拿完整owner时间和单次QR核心时间作虚假倍数对比。

证据：[固定目标方法](same_objective_first_order/METHOD_ZH.md)、[原始全部优化结果](same_objective_first_order/OWNER_RESULT.json)、[全部24点实际质量结果](same_objective_native_quality/QUALITY_RESULT.json)、[完整质量owner](same_objective_native_quality/OWNER_RESULT.json)、[合并对照表](MATCHED_OBJECTIVE_ALL24_SUMMARY.json)。

## 3. 反例指出目标族仍然保守

IID_001坐标下降第256步未满足原P，目标族不匹配只发生在root0，但实际价值门给出：根增益0.14528974250703225、13正/497等/0负、6个动作变化。这个合法候选的根增益超过同图严格族最小改动解的0.05088148116877729。

因此“精确找到P中的最小范数参数”与“在原参数球内最大化根价值”是不同问题。现已完成全部24点的精确后验归因，明确高收益候选没有任何负局部优势，也没有超出固定B覆盖；它只违反BFS强制的根动作2。实际策略保留原根动作1，其根局部优势精确为0，收益来自下游state330与373，贡献分别0.10509983226641627和0.04018991024061599。state330根占用为1，state373为0.4465545582290505。原编译器在根找到第一个正优势动作后停止搜索，因而排除了这条更优的安全继续路径。

对固定候选策略，有精确恒等式

\[
\Delta V=A_{\mathrm{KEEP}}+P_{\pi}\Delta V,
\qquad
\Delta V(s_0)=\sum_s d_{\pi}(s)A_{\mathrm{KEEP}}(s,\pi(s)).
\]

有限DAG上P非负且幂零，所以单步优势逐状态非负足以保证完整值不下降；它一般并非必要条件。本次严格接受的P外反例并不需要负优势补偿，优先改进的是目标路径选择。诊断独立核验15,756个候选状态的Bellman等式及差分、24次根占用恒等式，0新NN/QR/编辑/反向策略值求解；完整成本0.422439657 CPU秒、0.487533593墙秒。全部33个原输出成员、逐状态精确数和外部owner收据均保留。下一方法将按可证明的路径收益下界选择目标，同时保留原anchor半径与完整真实值门；本提交尚未宣称该新规则已有编辑成功。证据：[全部24点归因](all24_policy_diagnosis/SAFE_SUMMARY.json)、[数学与范围](all24_policy_diagnosis/METHOD_ZH.md)、[原始成本](all24_policy_diagnosis/RESULT.json)。

两个原单图直接解的精确对偶/可行上界证书仍有效，见[最小改动证书](successful_candidate_norm_certificate/README_ZH.md)。它们仅针对各自固定P，未升级成共享模型的最优证书或全NDU最优证书。

## 4. 统一19模型评估器和原生产器资格已经补齐

旧19个固定候选在两张已用开发图上的38组完整原生结果，现在已经全部通过独立检查：32,661个Q词、10,887个精确状态价值及动作一致性均通过。DIRECT/PGD在这两张图每个对应teacher/projection下的实际策略及值相同，即使最后权重略有区别。该现象仅适用于这两个已经使用的图。

历史投影writer把二进制动作写成最后一个合法continuation，旧JSON动作和实际V/G/C使用的是正确argmax。24个投影组的2,976个坏二进制词保留，并由固定原件白名单专用勘误检查；12个FULL组不受影响。修复仅重跑checker，0新NN/DP/训练；原失败owner保持失败。累计已知资格成本21.575077 CPU秒，含初次workspace失败、原driver及失败checker和0.397885秒checker恢复。没有推广为未重新核验的其他旧图全都无问题。

原图生产器在当前Python3.14.4/NumPy2.3.5上已完成一次旧图逐字资格：573状态、596边、48,705个X85浮点词全部与旧原件一致，0 ULP差。原build前15条语句保留，移除最优Q/value DP独占的末尾语句及返回字段；0新seed、0NN、0策略DP、0最优DP。完整owner0.883989 CPU秒、3.233049789墙秒。两例资格不等于对全部参数域证明二进制等价。

新未见实验正固定为256 IID及256 OOD图、原19模型加共享候选共20模型。新图没有旧KEEP策略，因而旧batch19接口不能直接接受占位动作；独立只读观察类型正在资格准备，旧事务父策略身份合同保持不变。尚未抽取新熵或运行本批fresh模型，样本量、失败规则、完整证据容量与同时置信界都须在此前冻结。

证据：[19模型完整资格](batch19_qualified/REPORT_ZH.md)、[坏缓存勘误](batch19_qualified/HISTORICAL_ACTION_ERRATUM_SAFE.json)、[生产器实际结果](producer_profile_qualified/REPORT_ZH.md)。

## 5. pocket4真实数据已追回，但因果收益链仍未闭合

已完成的真实奖励只读核验取得5个闭合BTC.USD episode和32笔execution，内部金额、flat-to-flat及eligible规则一致。其中两条原请求和forecast的**实际内容**现在已从两个声明前缀追回：946,641字节原始前缀、2个唯一匹配REQUEST、2个逐字canonical匹配forecast，以及关联RESPONSE/DECISION/COMMAND_BINDING均完整保留；原版本在读取前后稳定。

两条完整REQUEST的prompt及其SHA、模型/工具控制字段、历史快照和forecast原返回对象已经独立关联。历史源码还明确证明本地 `gpt-6-luna` 到 `openai/gpt-5.6-luna` 的CLI别名，以及provider五字段被包装成完整forecast的过程；这两条行为不是已扫Laya checkpoint的行为重放。详见[真实forecast来源与Laya诊断方案](actual_forecast_source_closure/SOURCE_CLOSURE_AND_PROBE_PLAN_ZH.md)。此次读取的8条相关记录中没有768维数组或feature字段，这只描述该明确范围，不宣称其他文件中不存在表示。没有独立fill/close事件时间，不能拿request、forecast、快照或command创建时间代替；BTC数据仍不满足原EUR.USD/25,000/USD金融头profile。

对金融评价的元数据Rust边界另已通过24个实际测试，包括完整身份、768→1形状、目标种类、时间与隔离约束。它只返回Unbound或尚待证明的完整声明，不通过元数据本身授予收益或checkpoint认证能力。完整owner0.633718 CPU秒、1.114038820墙秒。

原金融训练函数的关键问题仍是已证明的权重依赖缺口：它训练769参数货币头，但随后调用的native收益请求不含参数或预测。固定数据和profile时，该请求的效用与theta无关。因此更充分训练该头并不能改变这个收益调用。需要把theta产生的预测真正接入独立留出预测评分，再用独立行为/结果时间及可识别law评价策略收益；两层证据不能混为一谈。

pocket4在美东2026-12-03 05:28（UTC10:28）的独立只读文件观察仍为0 RUNNING、0 ADMITTED、114 COMPLETED、2 FAILED；44个完成记录没有forward trial，不能把它们解释成44次模型质量失败。admission的MemAvailable为5,283,602,432字节，低于8GiB阈值。候选仍为8fe51f…，订单0、自动交易关闭、无promotion。没有改资源guard或重启生产服务。

完整Laya基座643,835,514字节、321,908,998参数的既有扫描结果及SHA9d628fd9…保留；当前研究Q147编辑没有作用于这份大模型。后续真实历史输入的Laya数值probe仍在准备，尚未据此宣称模型质量或真实收益提升。

证据：[原请求内容追回](actual_input_prefixes/README_ZH.md)、[完整读取结果](actual_input_prefixes/RESULT.json)、[金融边界资格](financial_binding_qualified/README_ZH.md)、[theta无关证明](financial_utility_weight_independence/PROOF_ZH.md)、[最新pocket4观察](pocket4_1028/SAFE_SUMMARY.json)。

## 6. 原生系统的实际接入范围

共享增量在Rust中实现稳定坐标注册、完整图/参数绑定、单一权重规划、一次ISA、联合价值验证与失败父模型恢复；原始完整checkpoint、所有被保留参数和原范数anchor都被逐字检查。规划abstention、普通拒绝回滚、运输UNKNOWN与生产持久事务是不同状态，不能互相替代。

已经单独资格的ACT、NDU pathcrate和batch19没有被本次PR328静默合并。25次NDU verifier完整trace与旧参考一致，涵盖Q32单后继、精确dyadic ratio、transient和irreducible rate的固定profile，但不认证外部市场law。完整Runtime自然CI已暴露真实终态读取缺口：原生strict的“目标不可用、保留父模型”结果已写出，但durable reader未登记该状态；新增共享终态也有同类遗漏。正在集中修复终态到final checkpoint要求的映射，并以真实持久结果损坏负控和自然CI核验。已知EXECUTION_UNCONFIRMED仍可作为未确认结果读取，但必须没有final checkpoint；任意未知字符串和中间READY不予接受。整体组合树和async路径仍须按实际提交闭合，源码哈希不是执行闭包或外部数据认证。

最新WSP一手论文及作者源码审计继续见[sparse WSP源码研究](sparse_wsp_source_review/README_ZH.md)和此前研究目录。可迁移的是语义结构、稳定坐标、可核验编译目标、完整价值验证和回滚；GPT规划开销、失败搜索和参数构造成本不能被部署推理速度掩盖。

计算继续优先使用已有HeptaRuntime Colab/Kaggle路径。原Kaggle提交远端作用为UNKNOWN且只读核查曾被拒绝，其他owner的Colab任务没有接管；这些事实不等于所有云计算不可用。当前短时CPU数学、完整Rust资格在独立AI395目录完成。没有周期续研任务、交易发送、生产模型激活或PR合并。

完整证据位置与SHA见[证据入口](COMPLETE_EVIDENCE_LOCATORS.json)，全部Git文本身份见[累计清单](CONTINUATION_MANIFEST.json)。
