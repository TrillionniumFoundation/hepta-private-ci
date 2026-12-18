# 全模态 NDU 输出控制：当前交付与剩余连接

日期：2026-12-18，America/New_York。本页接续 [AUDIT_AND_DESIGN_ZH.md](AUDIT_AND_DESIGN_ZH.md)，汇集最新实物；原科学运行和恢复后运行分别保留身份。

## 判断

encoder 初始化共享条件和各模态的私有随机状态，再由全局递归 NDU 管理生成、信息交换、reset 和交付，可以构成联合训练／推理框架。Merton 的动态规划、风险和资源影子价格提供方法，金融闭式持仓公式不自动适用。共同语义、生成 latent、求解 cursor、不可撤回的输出、belief、预算和交付状态都可能属于控制状态；初始 encoder 向量是否足够，取决于未来受控 law 的充分性。

[CONTINUOUS_CONTROL_DERIVATION.md](CONTINUOUS_CONTROL_DERIVATION.md) 给出了本轮 joint-CE profile 的扩散、有限强度未补偿 reset、预算漂移和 STOP 障碍的局部一致性推导。时间分配使独立扩散乘 sqrt(u)，不能直接套金融持仓的二次协方差；first-passage reset 需要边界机制；随机时长必须保留联合 law。此结果尚不包含一般 HJB 存在唯一、数值收敛或全局神经优化证明。

新增 [FIRST_PASSAGE_BUDGET_DERIVATION.md](FIRST_PASSAGE_BUDGET_DERIVATION.md) 和 [FIRST_PASSAGE_REVIEW_ZH.md](FIRST_PASSAGE_REVIEW_ZH.md) 已发布于 `eed2725856be5492811b02a934f5267c97eb2951`。在常系数单阈值cell内预留emit和reset物理费，构造hit／timeout、耗时、后状态与预算的归一联合核，保留reset后价值对真实时刻的依赖；给出截断指数积分、移动cap／阈值导数、固定核非扩张性及条件独立多cell首事件连接。无限时域的正费用指数矩可能发散，临界点函数值虽有限而参数导数发散；有限预算和显式timeout是模型定义的一部分。308行推导经过主代理独立解析复核；该推导发布时没有执行新数值实验，也未把已有F/G、renewal与reset梯度重称为本轮原创。

[RESET_NONEXPLOSION_BOUND.md](RESET_NONEXPLOSION_BOUND.md) 进一步补上一个明确的多次reset适用域：周期内连续、统一正reset距离、漂移与噪声有界时，条件指数超鞅给出次数尾界，允许历史反馈和共享噪声；正的逐次物理费用另给确定次数上限。已做独立解析复核；截断效用界仅针对额外声明的全局固定风险和有界payoff合约，未推广成一般动态NDU或整个运行时无无限循环的证明。

随后完成 [first_passage_reference/RESULT_ANALYSIS_ZH.md](first_passage_reference/RESULT_ANALYSIS_ZH.md) 的实际数值连接：完整源码先冻结于 `ff828405bf5b3f2350f8a14c1de638bd32b3265f` 并取回逐字节核对，再单次执行预注册验收，122/122通过。原始结果发布于 `16b10b111c751b5be2ed367ca793e50701ff63cc`；15个直接CE对照最大差4.440892098500626e-16，有限差分梯度最大差2.641681318138467e-11。科学脚本wall1.038582168秒、CPU0.802970858秒；这是单cell、常系数、有限预算的原子核验证，没有训练模型或接入真实生成器。

在已冻结H4模型中，给定当前前状态和确定动作后，price与d均确定，因此细化值为 -price+d*CE_(rho*d)(V_next)，动作层再用 CE_rho。内层误用rho会改变目标。首次越界原子动作的耗时、费用、折扣和后状态共同随机，须保留完整joint-CE；前状态风险固定的一次原子结算也不自动等于动作内部随状态更新风险的动态递归。价值伴随按风险倾斜概率及折扣传播，物理费用按原始概率传播；每条可达路径的预算约束不能被平均费用替代。完整encoder／generator更新还需law、reset、状态与风险图的总导数，显式adjoint或HIA原生实现不等于全面替代BP。

## 已完成的固定实验与调用接口

| 实物 | 已发布版本 | 实际证据 |
| --- | --- | --- |
| H4 联合风险训练 | 5afd2fe925a9c8adcd8b3fb5d472fd6b39439caa | 两方法×三 seed、各1200更新、581参数；原执行源码8843138 |
| 连续控制推导 | 4b9c6a35b3f0a02a764fbdf8dcb70c4dfbe5f251 | 明确正则性、reset、预算、STOP 和完整参数导数 |
| 首达预算联合核与独立复核 | eed2725856be5492811b02a934f5267c97eb2951 | 单cell与条件独立多cell、hit／timeout、真实剩余预算及原子CE；纯推导 |
| 反馈reset非爆炸条件 | RESET_NONEXPLOSION_BOUND.md | 无独立性要求的条件Laplace上界、次数尾／矩、费用界和适用域反例；纯推导 |
| 首达预算原子核数值实物 | 源码ff828405；结果16b10b111 | 122项固定检查通过；独立闭式／mp80级数／有限差分，逐例原始JSONL |
| 独立 actor 源码与六组权重 | b6a6de490cbba6cf5597b6111b3aa0c30bb42b82 | 单状态推理不调用转移核／Bellman；显式选择模型 |
| actor 新验证 | 32a1a380627ab8a2d8b6229f169ad8ebba698b97 | 49152正步状态、245760概率标量；max差3.21965e-15，greedy零差 |
| HIA 动作门源码 | 20efc84248f57f533dd6378f31d2bb8c865b46c8 | typed Core→直接x86-64对象→ld→真实ELF调用 |
| HIA v3 新运行原始证据 | ad38eb654d2dd0b3df7a3347f4dd8798fa5a524a | 11796 native／VM／整数参考三方一致，原始轨迹和目标字节完整保存 |
| actor→序秩→HIA 实际串联 | 217540bc85c6a18832aa1d296b5ca410c1d9869f | 六模型共61440次native调用，与Actor greedy全部一致；源码先冻结于d9b9246 |

训练比较和不利结果见 [RESULT_ANALYSIS.md](RESULT_ANALYSIS.md)。正确伴随三个 greedy seed 的留出 NDU 均值为0.104100，短视基线0.073213，精确有限 Bellman 0.117728；正确组仍有0.013628的平均oracle gap。相对短视的配对情境区间为[0.024836,0.036696]，22/128情境较差。seed 11 低于相同seed的消融，原始质量和成功率也不是所有比较都提高。

正确组平均工作量4.858585、短视3.523016，只有相同五单位上限；不能声称等实际计算量的优势。科学脚本wall 402.296773秒，CPU 390.624269秒，包含六次训练及检查。模型是给定law的16状态合成环境；未训练原始四模态encoder／backbone／decoder。

独立验证包括276个完整历史小树、48个Decimal对照、581坐标差分审阅，以及保护版对42975保存数值的零差重放。新actor另有12288强制输出状态、384非法输入拒绝、144合法端点、30参数变更拒绝和4未注册模型拒绝；源与全部三份结果文件均已取回GitHub逐字节核实。

actor新计时为41.920微秒CPU／56.821微秒wall每请求，共3072次。范围包含输入JSON解析、校验、特征、MLP和结果字典，排除启动／加载、输出编码、通信和生成器；无完整成本对照，不主张加速。详见 [actor_inference/REPORT_ZH.md](actor_inference/REPORT_ZH.md)。

HIA门只处理整数预算、剩余步数和五个排序值，预算不足返回invalid，必要时强制emit，否则取首个最大者。新v3运行82.24秒、每例VM27ticks，覆盖ties、i32极值、资源边界及第七参数栈ABI。它不执行MLP、递归CE、F64 exp/log或张量训练。原始证据见 [hia_integer_gate/results_recovery_v3/](hia_integer_gate/results_recovery_v3/)。

独立串联实验先发布源码，再逐字节核对18份源／输入，执行六模型×128情境×16质量状态×5剩余步数，共61440次真实native调用；49152个正步和12288个强制输出全部与Actor greedy一致。Python计算 r_i=#{j:p_j<p_i}，此整数映射严格保持实际浮点概率的大小与相等关系。它保留greedy动作，不保留随机策略分布；MLP、tanh/softmax和序秩仍由Python／NumPy计算。逐例11字段轨迹199526B gzip、概率流摘要及完整身份已保存；25.91秒只是复现时长，无速度对比。见 [actor_hia_bridge/results_v1/RESULT_ANALYSIS_ZH.md](actor_hia_bridge/results_v1/RESULT_ANALYSIS_ZH.md)。

新首达参考核覆盖正／负／零漂移、零风险及小风险、有限时域超临界正费用、随机折扣、真实时间／预算续值和限定梯度。96项含数值比较，另26项拒绝检查包括25项核／API域及1项实根oracle域；后者不拒绝有限时域超临界模型本身。审阅前修复了极小正风险下溢和浮点储备不足，明确拒绝rho在(0,1e-12)或机器预算端点不合法的输入；没有改cap或裁剪预算。物理核没有重归一。保存完整operator明细的14组中，最大质量残差2.220446049250313e-16；这不是所有内部调用的完整积分账本，更不是全参数域误差证明。正漂移临界例的物理hit概率0.668102与hit value敏感度0.390563不同，继续验证了资源计账与风险伴随的区别。

## 真实生成轨迹

Natural36原有11件科学产物已经完整，后验审阅核验十个payload size／SHA256及四个NPZ的CRC和完整读取，重算1264项，最大差约9.99e-16。未重跑旧科学任务或重采noise；更多步在个别noise上降低cosine的不利结果保留。审阅发布于 `e9c25fed81c562b20283d3cc1295d4d5da8088f3` 的 [posthoc_review_20261218](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e9c25fed81c562b20283d3cc1295d4d5da8088f3/experiments/multimodal_output_portfolio/control/real_backbone/muni_natural_features/posthoc_review_20261218)。

原1／7／25步分别走完各自完整网格，不能当作同一轨迹的前缀。新cursor、runner和协议已发布于 `764dce2d039e41249d0b403cb08f64d840a6a2de` 的 [shared_prefix_20261218](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/764dce2d039e41249d0b403cb08f64d840a6a2de/experiments/multimodal_output_portfolio/control/real_backbone/muni_natural_features/shared_prefix_20261218)。协议固定原模型、context、noise及25步网格，在第1／7／25步保存，丢弃旧cursor后恢复；实际执行结果必须另行记录，源码发布本身不代表验收通过。

已单次提交科学请求 `1a2881ad637-774e-49db`，HeptaRuntime返回 `launch_unknown`；随后权威状态与日志读取超时。完整source archive上传和原admission核验成功，源码与环境先核对再运行的launcher、精确request及原返回文本已在 `93e1c9e2f34b40cc4a6044fd46f8976c2cf5f2ed` 持久化。当前没有取到数值结果或退出码，不声称已经完成、已经失败或从未运行。下一步只对原identity核对；600条trace、12个终点和36个checkpoint仍是验收条件，不能填成实测计数。

第二次有界对账于02:54:07–02:55:12 EST返回原job目录FileNotFoundError；距控制器请求创建已722.121秒，超过请求的660秒窗。这两个观察均不足以证明历史执行结果；仍保持unknown，未发替代job或修改路由。新原始回执和12文件发布核验已发布于 `66de0b54863cef7ac195d0a4a2ac8ddbf403fa9a`。另一次固定10秒host_health挑战未建立SSH往返，status为ssh_failed；这不等同于判定凭据错误。

后续03:36:21 EST的host_health挑战成功认证，但03:37:15–03:37:42对原job的status／read仍超时。依据已发布launcher取得确切路径后，唯一一次typed结果读取未取得数据；03:41:43–03:43:25对同一原身份的正式future fence返回retirement_unknown，future_original_launch_fenced=null、status_authoritative=false，历史执行仍unknown。故不能宣称原任务未运行、结果不存在或隔离已经成功，也没有启动替代科学job。全部原始观察及身份核对已在 `3c4532d51a7492cefce1bb7c1c88a375259aa020` 发布，见 [PREFIX_RECONCILIATION_03.json](PREFIX_RECONCILIATION_03.json) 和 [RECOVERY_SUMMARY.json](runtime_recovery_20261218/RECOVERY_SUMMARY.json)。后续只能依据权威原身份管理结果恢复，不能重放旧请求。

这些实验属于真实CLIP／MUNI图像特征空间。它们不等于四类内容生成；中间latent也不自动成为合法STOP输出。控制器可观察的质量、可交付终值与完整实际成本仍需连接。

## 仓库范围与依赖修复

main审计快照 `1c9bba2f4add855f5f47bde99d340bad3b7ab731`，12594 tracked blobs、239 Cargo manifests、52 Hepta crates；初始5792 branch refs。全仓覆盖的是路径／依赖盘点，相关neuron／NDU／encoder／学习路径和研究前沿深入审阅；并非数千历史分支逐行验证。具体路径见总审计及 [AUDIT_INVENTORY.json](AUDIT_INVENTORY.json)。

主线已有真实局部模型，但找到的共享encoder driver使用预存特征，stem是固定投影，continuous_time主要管理时钟和checkpoint，MP1接收外部价值。HCSN r12实际训练仍使用Adam／反向传播，QR编辑限定冻结仿射头。已有研究分支已实现有限Bellman、law导数及真实Natural36；本轮不把这些已有工作重新当作新贡献。

补充读取first-passage frontier `67b04d5833f5660a22c5658a90793f7f76249aa0` 与integrated-reset frontier `6a5a02835206697d154fc4a1977b4627aad372d9` 后确认：首达／存活联合transport、一次释放后存活、第二事件完整后继、可训练reset距离梯度及moving-grid reset等已有实际源码。它们尚未因本轮推导而自动接入H4 actor或真实全模态decoder；确切来源与阅读范围列在首达预算推导中。

本轮发布期间，controlled-generation分支另有并发推进到 `3fc00eec30838ddff415cb8ed4e1e8c99484f5ce`，加入物理输出组合的条件entropic凹性／Gaussian KKT、一般NDU误差账本、端点不可识别性与policy90分析。已保留所有并发提交并读取相关增量；本轮12份运行观察以该最新头为父正常快进发布。该分支的条件理论和局部机制结论属于各自来源，不重记为本轮新实验；自然任务误差常数与质量收益仍须实际测量。

r19缺失的四件r18依赖已按原Git blob字节恢复，八项source-freeze和导入检查通过。提交 `2fe0d15cd02b06e7378b75f0a05da7f37b3c24ef`，PR [#8612](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8612) 已启用正常auto-merge；必需检查尚须实际通过，未绕过保护。依赖恢复没有被写成原科学结果重跑。

截至2026-12-18 03:50:01 EST的最后一次联合观察，main仍为上述审计快照，PR仍open／未合并：architecture和v8-canary均completed／success，blocking-ci为in_progress。具体身份、状态和真实prefix执行未知的回执汇总见 [FINAL_EXECUTION_STATUS.json](FINAL_EXECUTION_STATUS.json)。这是一份带时点的观察，不把CI运行中或无退出码解释为成功。

仓库要求的 `just fmt --base …` 已在三个隔离工作树完成，先完整物化各自5／43／86个变更路径，再核对formatter实际取得的路径集合。三次退出码均为0、冻结字节未改动；固定版本formatter对这些实验路径及新增workflow YAML没有选择格式器，因此不能将此结果称为Ruff／Rustfmt／Prettier内容校验。摘要和完整压缩原始回执见 [FORMAT_SUMMARY.json](format_verification/FORMAT_SUMMARY.json) 与 [exact_format_complete_receipts.json.gz](format_verification/exact_format_complete_receipts.json.gz)。

首达参考核另对精确源码ff828405相对a4af6634的五个新增路径完成相同完整物化与fmt步骤，exit0、工作树干净、源字节不变，同样没有formatter owner；见 [FORMAT_EXACT_SOURCE.json](first_passage_reference/execution_v1/FORMAT_EXACT_SOURCE.json)。独立复核只读检查了原始122项与绑定哈希，没有重复科学运行。

## 系统完成条件

| 连接 | 当前实物 | 尚需完成的判据 |
| --- | --- | --- |
| 有限递归控制 | 固定objective、六训练、完整树／梯度／预算检查 | 大状态critic误差、未知law校准、独立泛化 |
| Hepta Neuron预算连接 | 单cell首达joint-CE参考核、122项数值验收、条件非爆炸证明 | 相关多cell kernel、完整law／边界导数、与真实生成器和策略联动 |
| 独立推理与HIA | 六模型actor、真实native动作门、61440点串联验收 | 真实生成状态接入、完整调用成本、随机策略采样 |
| 真实continuation | 完整Natural36、同网格cursor协议 | 实际保存恢复、终点一致、中间可交付decoder |
| 原始四模态 | 预特征接口、局部真实组件和合成实验 | 四类encoder／decoder、共同语义、同步验收 |
| 联合训练 | 策略训练、law／参数导数和局部权重实验 | 同一固定NDU下encoder／neuron／generator／controller联合更新 |
| 计算优势 | 原始成本与时间完整保留 | 同实际算力的质量曲线，或同质量下训练／推理总成本 |
| HIA全栈 | 原生整数控制实测 | 所需张量、数值语义、设备后端及端到端性能 |

执行文件系统曾重置，未发布的旧actor回执与HIA原始轨迹丢失。当前结果均先持久化恢复源码、核对字节，再重新执行；旧观察和新运行身份在各自RECOVERY／PRELOSS记录中区分。未从部分日志伪造完整结果，也没有为恢复而重训策略。

计算资源优先HeptaRuntime既有Colab／Kaggle路由；此前正常路由存在超时，本轮小型NumPy训练实际在本地CPU完成。HIA目标是本机x86-64，真实prefix需保持原CPU／Torch的字节比较条件。未完成的云端请求不能作为GPU结果，进程持续时长也不能作为主动研究时长。

现有证据支持上述具体增量；尚不支持全模态基础模型完成、全面替代BP、所有系统blocker闭合或主动研究已满二十小时。

