# NDU 条件生成训练：本轮结果与复现入口

## 结论

将多模态 encoder 的输出作为联合生成过程初态，再用全局递归效用控制生成、细化、验证、停止和资源分配，在数学和工程上可行。关键是让效用影响实际生成分布，并让控制状态保留内容、跨模态一致性、预算和不确定性。本轮完成了一个可训练的有限条件生成器，给出真实生成输出、同模型条件 NLL 对照、完整条件分布积分以及独立评分。随后固定全部 checkpoint，在 6 名新增参与者、48 个上下文上做了预先冻结的检验：NDU 的主 CE 指标小幅增加 0.0016776562，实际三次抽样的缺字正确率略低于 NLL，参与者 CE 为 3 增 3 减。它为生成层的训练和推理提供了证据；全模态神经网络、动态多输出组合和普通产品入口的统一闭环仍需要后续实现。

本轮基线为 `aa7b639acd3b3708f004fc6ee0c9791af3797a39`。仓库全树盘点、关键调用链和旧在线实验的复核位于 [CURRENT_AUDIT_ZH.md](../online_scoring_followup_20261219/CURRENT_AUDIT_ZH.md) 与 [旧在线结果](../online_scoring_followup_20261219/RESULTS_ZH.md)。全树盘点覆盖 13,294 个 Git blobs、239 个 Cargo manifests；源码阅读集中于 NDU、生成执行、worker、AppServer、CLI、HIA 和研究实现，不能解释为逐行验证了所有源文件。

## 现有实现与本轮修复的研究缺口

主线进一步核对到固定快照 `2ac92f4bc93dca813b7954177371a08df951ebb1`：相对前次 e793edc2，新加实际参数 artifact loader、Linux 程序身份与 SequenceReader provider，经既有 V2 plan、FinalUse、worker 和 WAL 消费不可变序列，共 3 提交、9 文件、1,414 新增行。它推进了真实序列评分接口，仍明确是 CPU Q24、score-only、no-encoder、no-gpu；没有加入多模态 decoder 或普通 Agentd 的统一启动路径。该增量已读源码和测试定义，本轮未在新 main 运行测试，详见 [MAIN_SEQUENCE_PROVIDER_20261220_ZH.md](../online_scoring_followup_20261219/MAIN_SEQUENCE_PROVIDER_20261220_ZH.md)。

现有 completion solver 已连接 owner、同步 worker、异步 AppServer 和独立 native generation CLI。旧文档中“只有求解器测试、尚未接到 worker”的判断已经过时。但当前 native profile 用字段存在/非空得到的 `field_mask` 作为 Bellman 状态，同一组字段下不同内容仍会合并为同一控制状态。普通 intelligence/context 入口与独立 generation CLI 也尚未统一。

上述调用链属于固定研究基线 `aa7b639a`。主线跟进到固定快照 `e793edc221216de8916d17c0db8ed7bd7458cb2d` 后，研究分支中的 `codex-rs/hepta-infer-worker-host/src/native_generation.rs` 与 `codex-rs/hepta-ndu/src/generation_completion.rs` 两个同名路径仍未加入。主线新增的 feature plan V2、持久执行和实际 SequenceReader 数值测试源码有独立价值，但没有自动接通这条生成路径；核查范围见 [MAIN_FOLLOWUP_20261220_ZH.md](../online_scoring_followup_20261219/MAIN_FOLLOWUP_20261220_ZH.md)。另一个接入差异是该研究版 native `Emit` 仍会调用模型重新生成；内容 critic 的“当前候选停止价值”必须与实际封存载荷绑定，或者把最终再生成明确计入独立随机核。

已训练的旧 online gate 在整个声明特征域内恒为 STOP；实数最大 refine advantage 为 −0.0052606196，整数门也保持负值。重新评分的 32 个测试上下文中，NDU 与 always-initial 的原始文本、tokens 和质量全部相同，整句正确数均为 0。与 always-refine 相比节约了 252 个输出 tokens，但没有产生额外恢复能力。提高该 gate 的定点精度不能解决这个问题。

本轮因此直接更新生成器参数，并区分两件事：

1. 推理必须考虑未来约束完成的概率，而不只屏蔽当前不合法字符。
2. 在约束后的生成分布上训练 NDU 时，必须对约束配分函数求导。

## 数学实现

给定公开输入掩码 `x`，合法完整输出集合为 `C(x)`。令 `h(p)` 为基础生成器从前缀 `p` 最终满足全部公开约束的概率，则完整条件生成转移为

\[
q_\theta(a\mid p,x)
=p_\theta(a\mid p,x)\frac{h_\theta(pa,x)}{h_\theta(p,x)}.
\]

这是基础分布在合法完整输出事件上的条件化。它保留基础模型在合法集合内的相对路径概率；单独使用这个变换并不自动最大化用户效用。精确性依赖使用真实后向概率。在本实验二阶生成器中，可按位置和最近两个字符进行动态规划；真实 Transformer 的完整前缀状态不能无条件合并成这种小状态。

令 `A_i(y)` 为训练样本缺失字符正确率，`rho = 2`。定义

\[
H_i(\theta)=\sum_{y\in C_i}P_\theta(y),\qquad
Z_i(\theta)=\sum_{y\in C_i}P_\theta(y)e^{-\rho A_i(y)}.
\]

本次最小化的全局损失为

\[
L(\theta)=\rho^{-1}\log\left[\frac1n\sum_i\frac{Z_i(\theta)}{H_i(\theta)}\right].
\]

实现同时计算 `Z_i` 和 `H_i` 的导数，以及 softmax 行归一化的导数；全局样本权重由 `Z_i/H_i` 决定。缺少分母导数会改变优化问题：即使合法集合内的奖励为常数，也可能产生错误的非零梯度。

推导、适用条件、最小 KL 解释、近似后向概率误差界和梯度反例见 [THEORY_ZH.md](THEORY_ZH.md)。这里保留实验 arm 名 `ndu`，其实际目标是明确选定的 entropic 扩展。原 NDU 主文的仿射 driver `f−λL−δY` 对应另一目标；偏好状态的主动形成机制也未由这个字符实验验证。一般递归 NDU 必须另行指定 aggregator 和形成动态，不能与本次熵风险目标直接等同。

## 实验设计与结果

模型是二阶 ASCII 自回归生成器，共 848,350 个 logits，使用 32 条自然语言 caption 的训练集计数初始化。NDU 和 conditional NLL 从相同参数开始，各训练 100 个 full-batch Adam steps，学习率 0.03。没有在评分后修改超参数、挑选 checkpoint 或重跑筛选结果。3 个采样种子只是同一个 checkpoint 的抽样，不是 3 次独立训练。

训练、校准、测试各 32 个上下文；这个 cohort 曾用于此前研究，因此本轮属于开发性实验。目录沿用的 `sealed_test` 名称并不表示它是一个此前从未查看过的新测试集。本轮训练只读取训练标签；全部模型和 2,016 条输出先冻结，独立评分器再读取校准/测试标签。

### 完整条件分布：开发测试集 32 个上下文

| 指标 | 初始计数模型 | Conditional NLL | NDU |
|---|---:|---:|---:|
| Entropic CE，rho = 2 | 0.3846017621 | 0.3926659619 | 0.4031141153 |
| 期望缺字正确率 | 43.5563% | 44.8508% | 45.9431% |
| 平均整句正确概率 | 2.4341% | 4.6095% | 4.0990% |
| MAP 实际整句正确数 | 2 / 32 | 2 / 32 | 1 / 32 |

上述前三行对有限条件生成分布求和，不依赖三次抽样的运气。NDU 相对 NLL 的 CE 增加 0.0104481534，期望缺字正确率增加约 1.0923 个百分点；NLL 的整句正确概率更高。四名测试参与者中 P21 的 NDU CE 比 NLL 低约 0.00537。目标和群体之间的取舍完整保留。

### 实际生成输出：每模型、每推理策略 96 次

| 模型 | 局部合法字符采样：缺字正确率 | 完整条件桥采样：缺字正确率 | 条件桥整句正确数 |
|---|---:|---:|---:|
| 初始计数模型 | 22.0088% | 43.4777% | 3 / 96 |
| Conditional NLL | 23.1674% | 44.0946% | 4 / 96 |
| NDU | 24.7583% | 46.7945% | 5 / 96 |

相同初始权重下 22.0% 到 43.5% 的主要增益来自完整条件推理。NDU 训练的效应应通过相同推理策略、相同模型的 NLL 对照判断。抽样整句成功排序与完整条件分布的整句成功概率排序不同，两个口径都保留。

![Frozen development results](RESULTS_FIGURE.svg)

完整原始预测见 [run/OUTPUTS.json](run/OUTPUTS.json)，训练轨迹见 [run/TRAINING.json](run/TRAINING.json)，逐例评分和解释见 [scores_20261219/RESULTS_ZH.md](scores_20261219/RESULTS_ZH.md) 与 [INTERPRETATION_ZH.md](scores_20261219/INTERPRETATION_ZH.md)。

## 验证与成本

生成核心的 6 项测试覆盖全路径枚举、配分函数、占用计数、全坐标有限差分、归一化梯度、常数奖励梯度、MAP 和抽样分布。另一个独立有限模型核验覆盖全部 48 个坐标。独立评分器先验证所有模型、源码、输入、输出与选择清单身份，再打开目标文件。

第二套动态规划不调用 `bridge.Topology` 或 `bridge.partition`，重算全部 288 个模型/上下文组合；配分函数、风险比和第一矩最大误差分别在 1e−14、1e−14 和 1e−15 量级。2,016 条输出的编辑距离独立重算；405 组经验 CE 和 45 组分布 CE 用 80 位 decimal 复核。最终训练目标也从 checkpoint 独立重建并匹配。这里是 float64 算法交叉核验，不是区间算术或未知总体的统计保证。

NDU 实际改变 370,852 个 logits，conditional NLL 改变 370,851 个。训练加生成流水线 wall 为 136.555950 秒，CPU 为 132.721278 秒；其中生成 wall 为 4.042447 秒，已经包含在总量内。两个训练分项 wall 分别为 NDU 61.584002 秒、NLL 68.987965 秒。顺序执行的单次 wall 差不能证明一种训练算法更快。主评分、独立复核是额外评估成本。

## 新参与者检验：固定模型，48 个新上下文

在看到上述开发结果后，先把选择规则、排除名单、三个固定 checkpoint 和运行源码推送到 `f4b6c93304b363ad555e040d57d6f641de2e856a`，再读取固定版本源 annotations 选样。排除明确记录的 28 名历史参与者以及 112 条历史 caption/input 记录，按固定哈希排名选出剩余 6 名参与者，各 8 个上下文。没有重新训练、调整参数或根据结果换样。全部 1,008 条输出在评分标签读取前另行推送封存到 `22d3a822efcfbb3b5b3177a4811d4e47f6de0666`。

| 新参与者检验指标 | 初始计数模型 | Conditional NLL | NDU |
|---|---:|---:|---:|
| 完整条件分布 CE，rho = 2 | 0.4107131894 | 0.4462657413 | 0.4479433976 |
| 完整条件分布期望缺字正确率 | 47.7659% | 50.6455% | 51.2250% |
| 完整条件分布平均整句正确概率 | 7.5400% | 9.6954% | 11.3451% |
| 实际条件桥抽样缺字正确率 | 48.9226% | 52.0196% | 51.6497% |
| 实际条件桥抽样整句正确数 | 8 / 144 | 15 / 144 | 16 / 144 |
| MAP 整句正确数 | 4 / 48 | 6 / 48 | 6 / 48 |

预注册主指标 NDU − NLL 为 +0.0016776562，明显小于开发测试切分的 +0.0104481534。三个参与者 CE 上升，三个下降；实际抽样缺字正确率和 MAP 缺字正确率也出现下降。这支持在固定有限模型上进一步研究该目标，不支持所有指标或所有参与者稳定占优。推理必须匹配训练的完整条件分布；NDU 在局部 mask 推理下也未优于 NLL。

评分后另做的 [六人组成敏感性分析](followup_48/PARTICIPANT_SENSITIVITY_ZH.md) 保留原 48 例主比较：逐次省去一人，6 个 40 例子集中有 2 个 CE 差变为负值（省去 P01 或 P19）。这是固定 cohort 的描述性稳定性检查，不是新的预注册结果或总体显著性检验。

![Prospective participant follow-up](followup_48/RESULTS_FIGURE.svg)

全部 144 个模型/上下文组合由第二套 DP 独立复核，1,008 条输出用独立编辑距离复核，所有 CE 分组用 80 位 decimal 复核。生成含输入核验和权重加载 wall 为 4.842791 秒，评分与独立核验另为 2.515319 秒。完整六人结果、逐例配对及复现入口见 [followup_48/README.md](followup_48/README.md) 和 [RESULTS_ZH.md](followup_48/scores/RESULTS_ZH.md)。

## 动态组合与 HIA 的新增接口

[有限事件递归 NDU](discrete_recursive_20261220/THEORY_ZH.md) 定义了非零 `f_y`、`f_z` 的二元隐式算子、统一根唯一性和单调性条件、硬预算、当前已有候选的停止障碍与完整局部梯度。三个合成问题各枚举 151,329 个完整策略，DP 最大差异 1.33e−15；35 个算子与 21 个组合梯度坐标的差分最大误差分别为 1.67e−10、1.81e−10。反例保留了“根唯一但不单调”、多根、漏概率归一化和漏 encoder 闭环状态链等问题。首次临时原件丢失后，恢复源作为新 revision 先发布于 `78ded169`，随后独立运行并完整保存新结果；没有冒充原字节恢复，详见 [恢复记录](discrete_recursive_20261220/RECOVERY_ZH.md)。

[连续极限资格](continuous_limit_20261220/THEORY_ZH.md) 对另一个明确的 Bernoulli Euler 族证明单调稳定性、局部一致性和光滑 HJB 解条件下的价值误差界。概率统一远离 0/1、driver 导数有界、网格满足比较条件时，一般偏斜事件得到 O(sqrt(h)) 界；全域对称事件改善为 O(h)。预先封存源码后执行的六个已知 Fourier 算例观测到约 0.498–0.502 阶和 1.0001 阶；独立二项聚合差异不超过 7.99e−15。它没有把固定 text/image 候选跳跃解释成 Brownian 小步，也不从价值收敛推断神经梯度收敛；[独立审阅](continuous_limit_20261220/REVIEW_ZH.md)保留完整假设。

[GENERAL_RECURSIVE_NDU_ZH.md](GENERAL_RECURSIVE_NDU_ZH.md) 把同一前向生成过程与一般标量 BSDE 接起来，给出有明确适用条件的 HJB 验证和局部参数梯度。递归权重满足 `dΓ=Γ f_y dt+Γ f_z dW`；encoder 初值、漂移、扩散、策略反馈以及直接效用依赖均保留。两套独立解析家族分别检查 32 和 48 个参数坐标，伴随与独立导数的最大误差分别为 3.42e−14 和 1.67e−15。它区分条件效用平均与跨 context 的全局 CE，也说明固定时域公式不能直接忽略参数相关停止边界。这里核验的是已知系统的梯度，没有新增神经训练或全局最优权重求解结果。

[MERTON_RESOURCE_ALLOCATION_ZH.md](MERTON_RESOURCE_ALLOCATION_ZH.md) 明确三类不同的 portfolio：可线性组合的标量随机收益、估计任务的采样计算配额、以及实际生成时钟的动作分配。已知独立样本的连续最优配额为 `n_i ∝ |g_i| sqrt(v_i/c_i)`；四通道预算 38 的例子得到连续方差 0.38，整数动态规划和全部 1,014 个可行分配均得到最小方差 0.394。直接向上取整会花费 46，超过预算；按收益/费用贪心也有保留的反例。对状态局部线性的时钟分配，最优点常在 simplex 顶点，不能据金融资产的二次协方差项自动推导出混合媒体权重。

[ADAPTER_NDU_GRADIENT_ZH.md](ADAPTER_NDU_GRADIENT_ZH.md) 推导真实输出 adapter 的全路径 score、四上下文各两轨迹的分组偏差与直接优化指数矩的无偏 LOO 梯度。有限八原子例中，真实 CE 损失梯度为 −0.1645110092，4×2 自归一化估计的期望为 −0.1473544569；直接指数矩估计的期望精确匹配其自身梯度 −0.1621246344。无偏性属于裁剪前估计器，不能延伸为 clipped Adam 更新或短期训练收敛保证。

[AFFINE_NDU_FORMATION_ZH.md](AFFINE_NDU_FORMATION_ZH.md) 则沿原稿的 `f−λL−δY` 路线，单独给出联合生成/耗时/费用核上的 Bellman、折扣占用梯度与外部价值约束。完整梯度包含 actor、generator、共享 encoder 及合法的直接收益/折扣项。有限模型的 27 个完整策略与 Bellman 精确一致；33 条路径、7 个参数的梯度与中央差分最大误差 1.18e−11。一个有正形成费用的反例中，内部最优从 0.75 升至 0.9，外部任务价值却从 0.75 降至 −0.1；因此偏好形成必须通过固定外部评价、可观察形成动态和费用另行检验。

[DYNAMIC_PORTFOLIO_ZH.md](DYNAMIC_PORTFOLIO_ZH.md) 给出共享预算、有限时域、生成/精修/停止的 Bellman 证明与动态风险占用梯度。固定初始风险系数下的折扣总收益目标，换到局部时间单位后须使用 `κ(t)=ρ₀ exp(−δt)`；恒定 κ 的嵌套 CE 是另一种递归偏好。逐动作条件生成核的梯度都需减去该动作合法配分函数的梯度。

手工定义的两输出、3 步预算模型枚举全部 28 个完整条件策略，与 Bellman 得到同一指数值 `5065/8192`。动态最优和单步贪心的 CE 分别为 0.4808039306、0.4098386719。它是有明确假设的有限控制核检验，通道标签 text/audio 不代表生成了自然音频。

[HIA_TRANSFER_ZH.md](HIA_TRANSFER_ZH.md) 给出概率量化、value 误差和实际算术误差如何传到动作比较。当每个动作价值误差不超过 ε、唯一最优间隙严格大于 2ε 时，最优动作保持不变。近似 CE 的有限期误差和部署政策损失也有明确递推界。该补充没有声称新的 HIA 编译、全模型训练或加速结果。

随后新增独立的 [HIA 四候选选择器](../hia_portfolio_kernel_20261220/REPORT_ZH.md)：52 个 Core 操作，从已允许且确定费用不超过预算的候选中选择最大无符号 Q16.16 原始值，并列取最小下标，无可行项返回 4。独立 safe-Core/machine 模型的 Z3 验证通过，六项远端原件已完整核对并发布。正式评估回执声明固定 workload 已完成，但逐案例 measurements 只收回 458,752 字节前缀，第八页原请求仍为 `HIA_OPERATION_UNKNOWN`，未改变请求来重放。旧 root 本地 376 例独立运行观察为全部匹配，其源码与完整结果随后随临时工作树丢失；这里明确披露，不能将丢失文件说成可下载原件。baseline 和 candidate 是同一原件，结果 `unchanged`，没有提速或净优化收益结论。成本只归属四条当前 context 记录，1,803 条无 context 历史被排除，未知成本保留。输入在本地执行前冻结，于 `5d344391` 在执行已开始后推送；完整限定见 [发布清单](../hia_portfolio_kernel_20261220/publication/PUBLICATION_MANIFEST.json)。

随后为补齐本地原件可用性，另在 `12886385` 发布新的恢复复核源码和协议，再对同一保留 ELF 实际调用一次全部 376 唯一输入，全部正常返回且与独立整数参考相符；完整结果、756 条逐例日志和只读交叉核对均保留于 [本地恢复复核](../hia_portfolio_requalification_20261220/RESULTS_ZH.md)。这是知道旧结果后的新运行，不是首次或盲测，也没有恢复旧文件或关闭原远端分页 unknown。376 例中 110 例含超过 2^53 的参数，新结果用十进制字符串保留整数精度；wall 2.30 秒包含逐例 fsync，不是内核性能比较。

另一个 [求解器到 HIA 的整合检查](../hia_portfolio_bridge_20261220/README_ZH.md) 在源码与方案推送 `88cd5547` 后实际执行。将前述动态 NDU 模型的精确动作指数矩作共同单调移位与 Q16 编码，17 个可达状态的原生选择全部匹配参考，整条策略的指数矩仍为全 28 个条件计划的最小值 `5065/8192`。这些值恰好精确可表示，实际量化误差为零，因此这里只关闭有限模型的求值—编码—原生选择接口；没有新增非零舍入误差或自然媒体实验。

[MODEL_AND_STATE_ERROR_ZH.md](MODEL_AND_STATE_ERROR_ZH.md) 进一步分开 encoder 信息损失、学得联合核误差和 critic 误差。在有限时域、共同硬合约和有界净收益等明确假设下，推导真实完整公开历史最优与编码策略之间的闭环损失界；9 个已知合成核分别枚举 96 个编码政策和 784 对完整信息条件计划。一个公开输入 bit 被编码丢失的反例中，压缩 critic 可以完全校准，CE 仍只有 0.3798854930，保留该公开信息的策略为 1。另有遗漏 1% 失败尾部、边际正确而联合分布错误、以及小 TV 不能保证硬预算的反例。现有自然媒体/Qwen 实验尚未验证这些统一误差假设。

真实文本 decoder 的另一条执行证据见 [Colab T4 96 次约束生成](../generative_controller/constrained_generation_v2/RESULTS_ZH.md)：96 条原始 token/字节输出全部满足公开 mask，模型权重未更新；生成、准备和 actor 总成本分别保留。[独立语义评分](../generative_controller/constrained_generation_v2/semantic_scores/RESULTS_ZH.md) 得到整句正确 0/96、开发测试切分缺字正确率 5.7705%。约 0.60 的 byte edit quality 含已知输入字符的贡献，不能解释为 60% 的缺字恢复。该实验使用此前的 96 个开发输入，与本节新增参与者的有限模型检验分开；其局部 FSA 也不等同于完整条件桥。

### 已完成的 Qwen 前视引导对照

随后保持同一 Qwen 权重、96 个公开输入、prompt、每例 seed 和采样配置，用三个固定有限生成器的绝对后向 log h 引导实际 token logits。全部 288 条原始输出在评分前推送封存到 `b6792d5e9a3eb80d05230905e84bbeba87567fb0`。每步把候选 token 的完整字节推进位置和上下文，使用 `T log h` 后再应用温度与 top-k/top-p；它近似未来约束信息，不是 Qwen 自身的精确条件律。

| 开发测试切分，32 个上下文 | 平均缺字正确率 | 经验 CE，rho=2、fee=0 | 整句正确 |
|---|---:|---:|---:|
| v2 局部 FSA，跨运行参考 | 5.7705% | 0.0465536924 | 0 / 32 |
| v3 初始计数 guide | 16.1392% | 0.1308021076 | 0 / 32 |
| v3 NLL guide | 18.3498% | 0.1437236204 | 0 / 32 |
| v3 NDU guide | 20.3215% | 0.1607816788 | 0 / 32 |

同一次 v3 运行的 NDU−NLL 缺字正确率差为 +1.9717 个百分点，CE 差 +0.0170580584；32 例只有 2 胜、29 平、1 负，P17 下降、P29 不变。全三臂 288 条输出整句正确数仍为零。该增益来自已训练有限 guide 对冻结神经 decoder 的引导，Qwen 权重没有更新；一次已复用开发 cohort 的输出不能提供未知总体优势。

真实 T4 gate 通过；独立重建全部原始 token 字节及 5,608 个路径上的 current/selected-next log h，最大差 4.27e−14。共 20,079 个输入 token、2,804 个输出 token；generation wall 129.2414 秒，preparation wall 151.1346 秒，完整 actor wall 497.9732 秒。前两者是 actor 总量中的阶段，不能再次相加到总量；固定臂执行顺序的 wall 差不能作为算法速度因果结论。云计算和收回均成功，所分配 runtime 已释放。

![Guided Qwen quality, participant tradeoffs and observed work](../generative_controller/guided_generation_v3/plots/Guided_Qwen_Results_20261219.svg)

见 [v3 执行及成本](../generative_controller/guided_generation_v3/RESULTS_ZH.md)、[完整语义评分](../generative_controller/guided_generation_v3/semantic_scores/results/RESULTS_ZH.md) 与 [最终成本对账](../generative_controller/guided_generation_v3/semantic_scores/results/COST_RECONCILIATION.json)。actor 指标在执行前冻结；独立评分细则在 dispatch 后、读取新输出之前冻结，后者明确属于 pre-read。

### 已冻结的真实适配器训练方案

[neural_adapter_v4/](../generative_controller/neural_adapter_v4/README.md) 已固定 rank-4 输出头的四组训练对照：共同 8 步 NLL warmup 后，分别保留 warm 参数或追加 16 步 NLL、自归一化 NDU、无偏指数矩梯度训练。共 56 更新、256 条新训练采样、32 条 teacher feature paths，随后全部四 checkpoint 各评估 96 次。只有 32 条 train 标签进入训练，评估不携带答案。源码和两阶段协议先保留于 `918a6b0d`，独立评分源码于 `be70ed42` 保留，均在训练执行请求之前。

首次 Colab T4 请求完成了分配和 kernel 绑定，但提交接口返回 `DISPATCH_LEDGER_INVALID`，原请求进入 `RECONCILIATION_REQUIRED`。正式恢复观察器随后完整返回 `FIXED_RUNTIME_NOT_FOUND`；实现条件是匹配数不等于一，不能据此判定分配不存在、从未训练或已经释放。两项历史 collect helper 已阻止未来重放，但历史未知执行和当前静止状态仍未得到证明。所有新的云端执行、分配和重试已停止，保留 [24 份恢复交付文件](../generative_controller/neural_adapter_v4/runtime_train/recovery_20261220/RECOVERY_REPORT_ZH.md) 及原始 60 字节错误输出。56 步更新、四 checkpoint 和 384 次评估目前都只是冻结计划；实际 GPU 工作量、费用和回收状态未知。这个执行阻断不改变此前完成并回收的 v2/v3 结果。

## 复现与原始权重

核心依赖 Python 3 和 NumPy 2.3.5；绘图另需 Matplotlib。所有模型和输出身份由 [run/FIXED_BEFORE_SCORING.json](run/FIXED_BEFORE_SCORING.json) 固定，最初源文件身份由 [SOURCE_FREEZE.json](SOURCE_FREEZE.json) 固定。

原始三个 checkpoint 已原样保存在 [run/models/](run/models/)，对应首次发布 commit `53a308e7b77ea84581386e368d7fc5e5c1cbf24d`。Git blob 身份与本地原件逐一匹配，没有重新保存或训练模型，公开复现和云端引导实验可以使用同一原件。用户 Library 另有交付归档 `Hepta_NDU_Conditional_Bridge_Checkpoints_20261219_cbdf.zip`；归档及各模型 SHA-256 见 [CHECKPOINT_ARCHIVE.json](CHECKPOINT_ARCHIVE.json)。归档 SHA-256 为 `7eb4bb220b3bf22098d131e890fa6607e60436dcddbe6ed38b98940be173de97`。模型适用的数据来源与 CC BY-NC 4.0 归属一并保留。

从本目录运行核心校验：

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -B -m unittest test_bridge
python3 -B verify_theory.py
```

完整训练复现与评分命令、后续发布的评分专用标签及来源见 [reproduction/README.md](reproduction/README.md)。复现始终使用新输出目录，不能覆盖本次冻结的 `run/` 或评分目录。重训练可能因平台数值库不同产生细微浮点差异；重新打包的 NPZ/ZIP 也可能有不同容器元数据，不能据此宣称与原始字节完全相同。

数据来自 EPIC-KITCHENS-100 annotations，保留 CC BY-NC 4.0、固定源版本、原始 narration 及公开缺字变换的归属信息。原始媒体未参与本次实验，文本恢复分数不能当作视频/音频语义质量分数。

## 向全模态 NDU 训练和推理推进

实现上应维护共享语义状态、各模态生成前缀或 latent、KV/cache、剩余预算、实际时间戳和可观测的不确定性。动作包括生成下一段、切换模态、追加细化、做一致性验证和停止。输出效用应评价联合结果：例如语音和字幕的内容一致、视频和音频对齐，以及用户任务完成度。资源权重用于分配计算量；字符、波形和图像像素本身不能按金融资产权重直接相加。

训练必须更新共享表示或实际 decoder/adapter 参数，并同时学习可部署的控制策略。前向过程提供内容轨迹，后向 value/utility 估计提供继续计算的价值。对 Transformer 的完整条件概率通常需要可训练近似，不能照搬本实验的精确小状态合并；近似误差和控制模型误差需要单独评估。

HIA 可承担有明确边界的预算状态机、动作筛选、定点效用比较、事务执行和小型动态规划内核。现有 HIA 证据还不能替代大张量算子、GPU/NPU 后端、自动微分和分布式训练。本轮 NumPy 参考实现给出了今后 HIA 内核必须逐项匹配的数学与数值行为。

尚未闭合的主要交付为：内容敏感的部署状态、至少两个真实同步输出通道的联合训练、真实 decoder 的条件生成验证、完整计时/费用模型、普通入口的一体化调用和具有足够独立样本的新评估。研究分支上的有限生成器结果不应被标记成这些交付全部完成。

具体初态、联合动作核、参数更新与现有 Rust 接口的连接见 [MULTIMODAL_IMPLEMENTATION_ZH.md](MULTIMODAL_IMPLEMENTATION_ZH.md)，其中补充核对了 ICML 2026 的表征/生成联合学习与 latent policy 工作。工作期间主线两次跟进见 [MAIN_REFRESH_ZH.md](../online_scoring_followup_20261219/MAIN_REFRESH_ZH.md) 与 [MAIN_FOLLOWUP_20261220_ZH.md](../online_scoring_followup_20261219/MAIN_FOLLOWUP_20261220_ZH.md)；本研究分支、所核对的固定主线快照和普通 Agentd 启用状态分别记录。

## 相关已发表研究

- Merton (1971), *Optimum Consumption and Portfolio Rules in a Continuous-Time Model*, Journal of Economic Theory. [论文](https://www.sfu.ca/~kkasa/Merton_71.pdf)
- Duffie and Epstein (1992), *Stochastic Differential Utility*, Econometrica. [作者论文](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)
- Zhang et al. (2023), *Tractable Control for Autoregressive Language Generation*, ICML. [正式 proceedings](https://proceedings.mlr.press/v202/zhang23g.html)
- *Adaptable Logical Control for Large Language Models*, NeurIPS 2024 (Ctrl-G). [正式 proceedings](https://proceedings.neurips.cc/paper_files/paper/2024/hash/d15c16cf5619a2b1606da5fc88e3f1a9-Abstract-Conference.html)
- Wu et al. (2024), *NExT-GPT: Any-to-Any Multimodal LLM*, ICML. [正式 proceedings](https://proceedings.mlr.press/v235/wu24e.html)

条件生成、自动机约束和多模态 encoder/decoder 均有明确先行研究。本轮贡献是当前仓库中的可复现实现、正确归一化的全局 NDU 训练对照与完整证据链，不主张首次提出这些一般概念。
