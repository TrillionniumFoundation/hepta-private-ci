# Hepta 结构化权重编程：实际接受分支、收益目标与继续研究

本目录记录实际 checkpoint、数学证明、代码、固定消融和未闭合目标。本次新增最关键的结果是：**在固定 H49/B49、原 Q147 半径和原完整状态价值门下，两张既有开发图分别找到无需梯度训练的正收益权重修改**。它们是两个不同的候选，尚不能称作一个共享模型，也没有证明真实交易收益、未见环境泛化或全局最优。

原有完整研究记录保存在 [历史发现](HISTORICAL_FINDINGS_BEFORE_CLEARANCE_ZH.md)，其旧“当前”“未执行”描述对应旧提交时刻。历史失败、负收益和不确定成本全部保留；下列新增实际证据更新其状态。这是持续研究中的可审阅检查点，没有声称全部 blocker 或连续20小时要求已经完成。

## 1. 原约束不变的直接权重修改

直接拟合 continuation Q 的旧六个候选都出现完整状态价值退化。后续方法改用精确基线优势和可达路径，把“哪些动作可以安全改变”编译成实际参数的充分半空间 P。数值求解采用增加 $2^{-30}$ 余量的 P+，实际存储权重仍须通过原 P、原半径、同一固定 trunk/B49 和完整状态价值检查。

| 已见开发图 | 根价值提升 | 正 / 等 / 负状态 | 改变动作的状态 | 修改平方范数 | 原平方半径使用率 |
| --- | ---: | --- | ---: | ---: | ---: |
| IID_000 | 0.055801573485677027 | 17 / 786 / 0 | 6 | 0.0006028889636001624 | 0.1570804552% |
| IID_001 | 0.05088148116877729 | 13 / 497 / 0 | 7 | 0.004498473589043224 | 1.1720603986% |

原平方半径为0.383809025076494。两个候选完整SHA分别为 `6e8a4019fd2b51a3e555ad333cb0ab556264c5edd21da1de37065db81f9b6924` 和 `1c2921e361ef5c8fbd4dc649abdaba2c0cfa1b2e0d4a6419acbfe693c0f4a386`。

原 P 的256及168行全部通过，最小slack约为9.31322549e-10和9.31322489e-10；独立参数舍入界给出的充分门约为8.13997758e-10。P+自身仍有3行和1行极小负slack，已完整保留。P+是数值构造余量，原 P 和实际价值才是接受条件；没有按结果修改语义门。

实际执行包含两次QR、1313行hidden、2626行完整head和4次原生exact DP；独立参考检查再计算全部参数舍入、Q读出和4次exact DP。6个原生前置拒绝和16个语义篡改拒绝均符合预期。科学owner完整成本2.865741 CPU秒、3.098703871墙钟秒；构建、准备和所有失败成本另列。该时长不包含GPT研究、实现和整个方法开发成本。

原生P/P+实现已提交到 [HeptaRuntime draft PR #320](https://github.com/TrillionniumFoundation/hepta-runtime/pull/320)，head `343457a1a8bfec1ce15d03bb1a4ec0c7c26ed774`。72个文件与已验证源逐字相同，尚未合并；该PR不包含后来共享多图或NDU增量。

证据：[实际结果与协议](clearance_actual/RESULT.json)、[独立根复核](root_review/README_ZH.md)、[输出清单](clearance_actual/OUTPUT_MANIFEST.json)。旧strict因原参数舍入而abstain的结果仍在原目录；不能用此次新方法覆盖旧失败。

## 2. 成功权重作用于哪里

对上述两个既有候选完成了事后精确归因，没有新求解、新权重、神经前向或价值DP。完整保存所有147个改变量、49维common/contrast分解、13个改变动作的全部49项贡献及1313状态路径权重。

两个修改的common能量占比分别约1.07669e-30和2.82605e-31，几乎全部位于三个continuation Q之间的contrast。IID_000只改Q0和Q1的各49个字；IID_001三个Q行均改变。该观察不能直接证明任何单个hidden维具有某种金融语义。

精确分解为：
$$
V_{\mathrm{new}}(s_0)-V_{\mathrm{KEEP}}(s_0)
=\sum_s d_{\mathrm{new}}(s) A_{\mathrm{KEEP}}(s,a_{\mathrm{new}}(s)).
$$
这里使用原存储F64概率的精确实数值，不对行质量重新归一化。

- IID_000的根提升全部来自state773，路径权重为1；另外5个动作变化在该候选根路径中权重为0。
- IID_001的state0贡献0.011432723008256523；state127的权重约0.4383195351168801、贡献0.039448758160520764；其余5个动作变化在新根路径中权重为0。
- 全部1313个所选动作的基线优势非负，未改变动作的优势精确为0；完整根差与占用分解、gross减fees完全一致。

旧ridge候选的COMMON投影比其CONTRAST投影均值更好，并不意味着所有contrast编辑都有害。此次安全条件直接约束动作的价值意义，其成功改变量几乎是纯contrast。两组结果共同指出，编辑方向的效果依赖目标及状态条件，不能只按优化器标签或参数分解名称判断。

证据：[完整安全摘要](successful_candidate_attribution/SAFE_SUMMARY.json)、[源码与冻结协议](successful_candidate_attribution/PROTOCOL_FROZEN.json)。归因CPU0.131692秒，包装0.029678秒单列。精确仿射改变量与已存RNE分数的区别在每条归因中显式标注，未冒充重新运行的浮点读出。

## 2.1 接近最小改动的严格证书

复用原有乘子与实际参数后，已精确证明两个候选在各自固定原 P 中接近唯一实最小范数解。平方范数上下界间隔相对实际平方范数分别为2.558169378339039e-7和6.038990892297458e-8；同时给出候选到真正最小点的距离平方上界。所有界以精确dyadic保存，显示小数只是近似。

证书还完整验证stationarity/互补间隔等式。P+候选存在3/1条极小违约，因此只为P+报告对偶下界；原P则同时有可行上界。0.218179 CPU秒的证书复用了已存科学结果，0新训练/QR/神经前向/DP。这个最小改动结论没有扩大为全部策略或真实交易的全局最优。

证据：[证明、完整身份与成本](successful_candidate_norm_certificate/README_ZH.md)、[精确上下界](successful_candidate_norm_certificate/SAFE_SUMMARY.json)。完整八成员证书包395,474字节已持久保存。

## 3. 一个共享模型仍须单独求解

对旧strict的两个已存点做了完整跨图诊断。把IID_001旧点用于IID_000时，有13条原约束失败；反向有12条。两个固定旧点之间的整个实凸线段与424条联合约束的交集为空。这个结果只排除该线段和固定INNER充分条件，不能排除147维共享解。

新的共享子系统正在实现：只生成一个delta147、执行一次参数ISA、形成一个完整候选；必须同时通过两个按顺序绑定的完整图价值门后才能接受，否则保留完整父模型。源计划包含424源行、426个来源成员；去重保留全部语义成员，不截断到行数上限。本提交没有把共享源实现写成已完成联合求解。

证据：[旧点诊断](cross_world_existing_points/README_ZH.md)。该诊断与本次新的两个P+候选身份不同。

## 4. 真实收益目标存在明确的数据流缺口

原实际 `financial_value_train.py` 对冻结Laya表示训练一个768→1、769参数的独立货币头，执行16步SGD和Huber损失。随后 `native_net_reward_utility` 的请求只包含数据集、固定profile、已有reward IDs和按行构造的已观察target事件，完全没有新头的参数或预测。

因此固定D/profile及native数值函数时：
$$
U_{\mathrm{native}}(D,\theta)=U_{\mathrm{native}}(D),
\qquad U_{\mathrm{native}}(D,\theta^\prime)-U_{\mathrm{native}}(D,\theta)=0.
$$

这是完整请求依赖关系的证明，不是根据两次评分巧合相等的猜测。它只针对这条货币头调用，不能推广为所有NDU常数；PRICE Brier路径不同，完整candidate ID也可以随头部权重改变。原源码已经将该候选标为 `UNVALIDATED_FINANCIAL_VALUE_CANDIDATE`，本研究没有将这种明确的未验证状态误报为线上错误承诺。

修复需要两个不同层次的验证：候选预测参与的固定留出集评分，以及具备完整行为、输入、动作、结果、时间和可识别law的策略收益验证。预测误差改善本身仍不是策略收益证明。

证据：[完整证明](financial_utility_weight_independence/PROOF_ZH.md)、[原完整训练源码](financial_utility_weight_independence/financial_value_train.py)和[完整函数上下文](financial_utility_weight_independence/SOURCE_CONTEXT.json)。

## 5. pocket4实际奖励原件的范围

一次有界只读检查读取8个文件、69,665字节，得到5个闭合episode、32笔executions，全部属于BTC.USD。所有保存金额的精确重算、flat-to-flat条件、不可变副本与eligible子集内部一致。两个同步状态文件声明同一sync时刻，但每个文件独立版本稳定仍不等于跨文件原子快照。

3个episode的原开仓输入未绑定；2个有producer声明的request/input/forecast/behavior关系，指向同一声明的行为模型。本轮没有重读原请求前缀或原OMS结算，身份等级不能提升为独立来源认证。

现有金融价值头profile限定EUR.USD、25,000数量、USD；这批BTC episode连instrument必要条件都不满足。EUR组件明确记录 `ledger_complete=false`，原因为 `SUBMITTED_COMMAND_WITHOUT_FILL_OR_ZERO_FILL_PROOF`。没有据此扩大原训练profile或把样本接到ACT40。

保存的execution对象没有事件时间字段。快照at_ms不能用于构造episode持仓时长、First-Passage或Reset law。历史460只是调度器counter，本轮未做独立SQL COUNT，不能解释为460个当前Laya策略样本。财务原金额、行为ID和完整执行列表只在完整私有证据包保存。

观察owner完整成本0.047989 CPU秒、0.042992墙钟秒；准备0.013651秒单列。证据：[只读结果](reward_schema_actual/RESULT.json)、[安全聚合](reward_schema_actual/SAFE_SUMMARY.json)、[适用范围](reward_schema_actual/README_ZH.md)。

pocket4在美东2026-12-03 03:44（UTC08:44）已读训练快照中仍为0运行/0准入，114完成、2失败；MemAvailable为3,493,711,872字节，低于8GiB门。未改guard或生产服务。全基座643,835,514字节、321,908,998参数的扫描结果及SHA9d628fd9…由此前独立完整回执支持，当前观察未重新合并或评测该实际大模型。研究Q147候选与实际Laya大模型保持不同身份。

## 6. NDU原生接口已经通过什么

std-only NDU证书已接入native pathcrate，原数学文件与八方法案例保持原字。一次实际构建/资格运行中的25次verifier完整153,948字节trace与旧参考相同，含合法负证书和14次类型化拒绝。另一个测试验证四个函数接口的类型与路径。完整成本40.131447 CPU秒、42.6195455859墙钟秒。

这证明固定工具链与两个集成测试下的真实接入。报告身份仍为 `Unbound` 或 `OwnerSuppliedIdentitiesOnly`；它不认证外部law或真实checkpoint。Q32单后继递归、精确dyadic ratio、transient和irreducible rate是不同数学profile；不能把它们与原stored-F64分支图静默互换。

证据：[NDU实际说明](ndu_pathcrate_actual/README_ZH.md)、[完整原RESULT](ndu_pathcrate_actual/RESULT.json)。旧PR313的自然CI不自动覆盖本次及后来所有增量；完整组合构建需要另行确认。

## 7. 最新WSP源码给出的可迁移条件

新增审计作者 *Weight-Space Programming Doesn't Need Transformers* 的固定提交，完整保留四个原文件及MIT许可证。该模型的语义概念先映射成排序ID，再进入稀疏pair哈希表。前置插入概念可以改变旧pair地址；完整重编译与在旧参数坐标上作局部编辑不是同一操作。

可迁移的是语义约束、稳定身份、编译来源、完整影响验证和失败回滚。稀疏存储或局部读出不能自动保证多步价值局部性；部署推理速度不能代替构造模型的tokens、搜索和失败成本。本轮是完整源码审计，没有冒称重跑作者LLM生成或全部数据集实验。

证据：[作者源码审计与迁移条件](sparse_wsp_source_review/README_ZH.md)。此前Self-Rewriting v3、Self-Upgrading v2、CoreWSP等一手研究及版本差异继续保留在原目录。

## 8. 严格对照与剩余目标

原六臂DIRECT/PGD具有同一固定head、半径和ridge目标，完整开发验证和全部负状态均已保存；其结论是进一步优化该代理loss不足以修复价值。此次P/P+改变了语义目标，不能据两图成功直接宣布“QR优于同目标训练”。后续梯度对照需要固定同一P+/P/半径和完整价值门，并保留固定步数的全部结果及成本。

19个既有固定模型的统一原生批量评估器，首次Cargo workspace解析失败消耗0.098368 CPU秒。配置修复后的第二次构建及完整两图driver均已完成，但独立checker查出历史参考动作缓存错误，原owner仍保留失败；第二次完整成本21.078824 CPU秒，两次已知合计21.177192 CPU秒。原driver完成38模型/图组合和5个metadata负控，并不因此自动取得checker资格。

已定位原投影writer循环复用动作变量：二进制缓存写入最后一个合法continuation，而旧JSON动作列表与实际价值计算读取此前正确的首索引argmax。对当前两图36组旧参考的独立诊断，10,314个JSON动作全部匹配原Q/原mask；24个投影组有2,976个坏二进制词，全部精确符合原writer缺陷。12个FULL组不受此缺陷影响。此时源数据流已证明旧V/G/C使用JSON同一策略，但新native全部Q/V的独立复核尚未完成；只授权新checker消费同一已完成输出，全部旧坏文件、失败包和成本保留，不重运行模型。专用勘误只能匹配固定原件白名单；一般旧包不能默许动作不一致。当前没有新的随机图、总体置信区间或fresh样本量承诺。

仍开放的目标包括：同一共享模型同时通过多图；严格同目标梯度对照；完整Runtime组合接口/存储回滚资格；已冻结producer/profile上的未见环境推断；ACT40真实表示捕获；经济行为及反事实law身份闭合；有意义的NDU权重依赖与政策价值；全局最优和完整方法总成本。

计算资源优先通过既有HeptaRuntime Colab/Kaggle路径。原Kaggle请求的远端作用仍UNKNOWN、只读核查曾遭权限拒绝；未把它扩大成所有云资源不可用，也未接管其他owner的Colab。当前有界CPU数学与Rust资格使用独立AI395目录。没有创建周期续研任务、提交交易、激活模型或合并PR。

所有完整证据入口与精确身份见 [COMPLETE_EVIDENCE_LOCATORS.json](COMPLETE_EVIDENCE_LOCATORS.json)，Git文本的完整SHA见 [CONTINUATION_MANIFEST.json](CONTINUATION_MANIFEST.json)。

