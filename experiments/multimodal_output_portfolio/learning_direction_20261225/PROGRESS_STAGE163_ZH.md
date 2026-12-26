# 联合条件律、风险承诺与同状态原生执行的接续

记录时点为2026-12-25 15:15 UTC（纽约10:15）。已推送研究提交8585b302，并将固定main增量ace1a657合入研究分支。以下区分已经完成的首次资格、完整负结果与仍在执行的工作。它补充主报告前二十节，不改写旧实验的观察结果或费用。

## 1. 收费树的两种子研究已完整结束

收费树直接在拟合目标中计入每一次实际比较的费用，深度最多4、最小叶16，读取固定的root15信息。风险树的分裂比较使用指数矩，配对均值树使用净均值；叶节点选择七种既有静态路线。固定生成器和旧bank未重新训练或前向，两个种子都按384拟合、128校准、256开发评价执行。两种子的校准选择均为Emit。

| seed | 风险树开发CE | 均值树开发CE | 同一生成器Emit开发CE | 风险树分裂数 |
|---|---:|---:|---:|---:|
| 17 | 0.7813879049957075 | 0.7822086617885297 | 0.7822086617885297 | 1 |
| 71 | 0.7935366827983608 | 0.7929290238916166 | 0.7980209833290968 | 2 |

原结果保留所有候选。新增实际输出共1,536份PNG和UTF-8 token；新增2,128个tick、1,538次比较，费用逐行满足3+16×路线深度+树深度≤39。seed17风险树252次Emit、4次BA；seed71风险树215次Emit、23次A、18次AA。旧bank成本只在其原历史中计一次。两个外层首跑分别10.795230107秒、16.237230279秒，所有原件和源码身份一致。[完整结果及账本](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7cae1aaa169a2758cbaa91133f5a89c9be92dad4/experiments/multimodal_output_portfolio/hepta_fee_aware_tree_20261225)。

一个无需新模型调用的代数检查进一步定位了问题。净CE单调且具有现金平移性，删除一条既定策略全部比较费用所能提高的CE不超过0.0005×最大树深度。seed17风险树相对Emit差值−0.0008207567928221193，即使给足0.0005的费用减免上界仍为−0.0003207567928221193。seed71风险树和均值树给足0.001后仍分别至少落后0.0034843005307360073、0.004091959437480198。这是已保存策略的反事实上界，没有训练或评价新的免费策略。当前负差异不能仅归因于选择器收费；后续需改善状态所含的可预测优势、条件律或真实生成动态。

## 2. 联合质量、Bayes后验与原NDU的完整局部回传已资格

新接口直接接收同一未知目标与可见事件的联合质量μ。它保留事件边际、目标后验、终端输出分布、完整目标×输出收益矩阵，以及状态相关的冻结偏好核。对事件e，q_e是实际边际，β_e是同一目标的后验；分支价值再进入原weighted cubic。费用与后验链各自保留，零概率分支用显式缺席表示。

完整质量回传包含两项：事件边际对父核的影响，以及后验改变对分支价值的影响。实现先消去解析表达式中的稀有概率除数，使用分离的事件／belief偏移和成对差值，避免先把极小分支概率舍为零再试图恢复梯度。

完整源码冻结于7a649602；第一次资格一次通过，结果于2da1691f发布：

- 100项普通方向差分，最大缩放误差1.4101517541165611e−11。
- 32项400位Decimal稀有事件差分，最大相对误差4.5264613332668466e−14。
- 32项拒绝，其中25项在终端运算前；标签交换、负上游梯度、缺失分支及恒定收益检查通过。
- 一个主分支舍入相消例中，朴素路径给零，而完整梯度仍为7.915548073462693e−240；两个刻意删链例分别检出后验链和边际链缺失。
- 相同边际、不同目标—事件相关性的两个声明联合律产生不同值，说明只保存边际不足以代替联合律。

内部科学执行2.896250064秒，外层3.091728857秒。全部31个归档成员、15个源码成员及9个科学结果文件已由root独立逐哈希核对；原件已保存Library。本次资格闭合的是固定有限接口的链式回传，尚需接真实条件律学习和完整生成器训练。[源码、结果与原件身份](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2da1691f4efaec3d7a166e058bf306e8f495e0ce/experiments/multimodal_output_portfolio/bayes_weighted_interface_20261225)。

## 3. 动态约束必须携带剩余风险承诺

逐个总体合格策略任意按状态拼接，并不保持总体约束。为此新增有限可见历史控制器，将声明的外部净回报指数矩预算m与最大路径工作预算b同时放入动态状态；原递归NDU继续负责排序。

若分支e上的费用c_e已知、后继剩余矩为M_e，则精确递推为

\[
M=\sum_e p_e e^{\eta c_e}M_e.
\]

将费用先平均再提出期望，会改变约束。给每个实际可能后继分配m_e，并要求上述加权和≤m、每条后继路径都满足剩余工作量，才能在继续执行时保留全局可行性。执行器携带所选child的承诺；它不能在下一步忘掉该承诺再无约束选择。

在固定已知有限树、固定效用核、完整确定性策略类及分支单调条件下，完整策略的分解与拼接给出带(m,b)的Bellman等价关系。参考实现保留全部可实现记录，不做浮点前沿剪枝；外部约束使用精确Fraction，NDU仍使用原binary64核。它显式拒绝不合法树、共享历史、错误目标语义、费用／概率合同和资源超界。

完整冻结9733331d后的唯一首次资格已经完成并于7d54f66e发布：30组case/cap、372个完整策略、598个精确预算选择、1,676个child promise逐节点检查全部通过。原33项拒绝（28项在核前）之外，4项资源拒绝和2项实际分支费用检查也通过。独立原子oracle与生产组装的NDU差值为0；该oracle复用已冻结标量核，所以该结果只说明组装一致。所有费用、最大路径work及外部矩是独立精确比较。

本次同时保留四个反例：总体合格策略的错误拼接、总体约束与逐状态baseline约束的差别、分支费用外提错误，以及随机化改变控制类。主编译累计572条记录、376次backup、196条STOP；内部0.267979919秒，外层0.519323806秒。29文件的原ZIP和1,106条断言前日志已推GitHub并保存在Library，root重新核对全部28清单成员，没有重跑科学计算。[有限证明、源码和完整首跑](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7d54f66e5c648a9145f8fa764aa5dca93afa391b/experiments/multimodal_output_portfolio/ndu_promised_risk_20261225)。

下一增量已经确定为不确定条件律下的风险承诺：二事件概率区间的精确最坏矩、名义零概率但实际可能的后继、终端矩上界及整个可能支持上的最大路径成本。真实同目标联合律的兼容集合与逐节点独立的矩形外包分开；后者可以保守。此处只报告已批准的设计，尚未声称新资格或真实总体保证。

## 4. HIA两个实际核已完成工具链资格

冻结的route_quote和finite_le分别完成实际import、Core admission、direct shared ELF生成、编码检查、独立lowering和evaluate。每核baseline和candidate各执行256个native输入，同时各做对应VM执行；合计1,024次native和1,024次VM调用。

route_quote穷举256个u8，14个合法、242个拒绝，计算3/19/35基础工作量及0或4的固定critic费，cap39。finite_le对16个预先固定的F64位模式做全部256对比较，79真、65假、112非有限拒绝；正负零相等。该核用整数位运算表达有限F64的≤，并非F64乘加／训练后端。root用已保存输入与返回值逐项独立重算比较，没有再次调用native或模型。

每核5项SMT义务为1项sat非空检查和4项unsat：memory、ABI、termination和refinement。证明依赖声明的Core/x86/ELF模型、Z3及caller loader，范围保持单函数、小整数控制核。Linux x86-64、Python3.12.3、Z3 4.15.4、ld2.42的实际运行环境保留；每workload零warmup、一次测量，不能拿来推导加速。

两个ELF的SHA256分别为9aabeeca8bb4e1efb6af1476ea54d8034329b9992abdac9f84704d0fa4689d2b和72114c9f346f3ed6b45dac0aec1a0133bc7bfcf2db35f8d6e35787be6e03ce68。公共归档108成员和私有原件582成员逐哈希核对；最早一次落盘空间错误发生在dispatch前，零工具科学调用，其原始失败也保留。成果已推b542dd32。[实际资格与公开原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b542dd32cf92e9e85057837128019314a12bec40/experiments/multimodal_output_portfolio/hia_risk_control_20261225/results/qualification_v1)。

## 5. Prepared400完整源码已冻结，首次原生资格正在执行

新prepare_observed只做一次原encoder→ResetDeposit，保存真实400坐标BoundaryCursor，并借用不可变的确切模型。owner不提供Clone、Copy、Debug、可变状态或外部状态替换；选路前仅公开root15和绑定。finish消费同一owner，在新增tick／head之前验证整条路线、七个身份分量、声明比较次数和uniform，再执行0/16/32tick与一个融合paired head。

root15保留训练时常量0和37/38，它们不冒充新cap39余额。新成功费用为3+16×路线深度+caller_declared_root_tests≤39；旧cap38接口保持原语义。该费用字段明确是调用方声明，尚不能证明外部树真的只进行了相应次数比较。完整初态副本只在合法请求消费完成后返回供对照，不额外初始化。

源码c777c163与清单da5cf32e已完整发布。root审读新增Rust、六项测试、probe、五份Python和协议，核对全部成员及四个被修改文件的远端基线；独立review也通过。首个stdlib准备已生成56个绑定请求，使用原两模型与四个合成观察字，没有模型调用或重新导出checkpoint。随后只执行六项新增测试与2×4×7新矩阵，比较初末完整400状态、root15、输出和真实call计数；不重跑旧350／72／1024实验。此记录时点尚未取得该新原生矩阵的完成结果。[冻结源及协议](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c777c1633d113741199349c795f5165fac7de94b/experiments/multimodal_output_portfolio/native_prepared400_20261225)。

同机硬件成本的最小执行harness也在准备。它需要在相同输入、模型、单线程和固定重复次数下分别测量准备、推进、输出及完整路径，保留warmup和失败。尚无该成本实验的结果，也未据已有抽象单位重新定价。

## 6. 最新main、并发研究与剩余工作

固定审计main c85ff8b8之后新增4个提交、38个文件，全部位于WSP续研子目录。root阅读主要证明与范围说明，并核对38个Git blob；研究分支原无该目录，已通过双parent合并8585b302原样接入ace1a657。五份主要说明的审读不等于38个文件的每行或全部私有实验复验。合并后Git比较明确behind=0、ahead=177；同一时点PR mergeability缓存仍显示behind，保持原始观察，不用缓存字段否定Git ancestry，也不把可合并当CI成功。[增量审读收据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8585b3020e067bb22d7a819140858bf311dae0f6/experiments/multimodal_output_portfolio/audit_20261225_root/MAIN_INCREMENT_ACE1_READ_RECEIPT.json)。

新增main说明区分了源世界随机Markov策略的约束最优上界、原159参数确定头的可实现性、额外根随机门和实际原生部署；这些不是同一个问题。source-world的正结果伴随归档secondary弱于support_safe，负面结果完整保留。固定decoder的冲突只排除指定续行目标，不排除该参数类的所有策略。[上游研究入口](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ace1a657dbf6fb6782db82fac17465eb04e18c9d/research/wsp_continuation_20261225_3b67)。

并发提交还加入了完整400状态weighted-root的局部训练及64个新公开合成输入评价。root已读其四份核心和主要合同，但尚未独立复验全部保存参数及执行原件，故将其结果明确归属该提交。其报告保留64个配对差全部改善而预声明总体非劣置信上界仍为正、直接Emit诊断更强，以及第一次零模型调用的入口失败。它推进了有限合成训练链，不消除当前静态基线和自然媒体收益缺口。[并发结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ccf240174d47d848e0fb7e84f383775c3beeb094/experiments/multimodal_output_portfolio/root_context_evaluation_20261225/RESULTS_ZH.md)。

15:15 UTC研究head的5项已返回check均queued；required CI尚未通过。最近保存的云认证观察仍为14:06 UTC的三个Colab AUTH_KEYRING_LOCKED和三个Kaggle HTTP_ERROR，正常解锁请求尚无完成证据；未绕过认证或重复提交未知作业。自然四模态真实实验、可校准条件律、实际净控制收益、未见数据、全模态规模与普通产品入口继续列为开放工作。当前连续推进没有创建每小时续研任务，且没有把累计计算时间写成二十小时研究完成。
