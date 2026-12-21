# B36：encoder、forward、NDU、权重和冷加载的逐层核对

## 判定方法

本表只使用固定 main `9b849ab60cb26677831b3fcac409317093e9585e` 的本批 50 个完整文件。代码实际读取数值数组、进行矩阵运算、消费结果或重建执行状态，分别给出证据；名称、类型、声明参数和测试存在不代替这些事实。下述“未见”限于指定完整链，不是对未读全仓文件作不存在证明。测试与数学/科学执行次数均为零。

## 1. 已存在的数值权重加载和 forward

| 链 | 输入与权重 | 实际消费 | 保存/恢复 | 不可扩大的结论 |
|---|---|---|---|---|
| analytic_event_neuron | 四数 Q24 输入，固定解析常数 | libm Gaussian 三事件概率和 largest-remainder Q24，通过真实 NeuronModelPort/NeuronRuntime | native journal/witness | 参数不是学习得到的全模态权重；故意未资格校准、abstain/confidence0/DENY_ALL |
| learned_native R19 | LEARNED2 内 Q1600、四符号编码/发射/通道，以及 H0W1280、H0B32、H2W128、H2B4 | 真实 FP32 40→32 tanh→4 logits/softmax；四分支读观测价值 | 重新读取原 model bytes，owner 恢复四地址信念、决策、时钟和 phase | “fitted”注释不是本轮训练证据；权重固定、输入范围有限，无此链 optimizer |
| native_task_bridge | JSON norm.mean/scale 与 w,b,v,c | Q24 输入反量化、标准化/clamp、hidden tanh、prior+非负残差，输出 drive | 原 NeuronRuntime、独立 FileAnchorWitnessStore 和 externally acknowledged frontier | cell/public 身份是外部物理声明；receipt 明确未执行物理/未生产激活 |
| task_native_loop Value | JSON policy 的 67×24、24×4、bias，以及 norm/11 cell 参数、content model | 62 公共特征+5 cell 特征→FP64 critic→合法 action→onehot Q24；READ 才执行 content.read | source/public/policy/content 身份、完整 task history、cell snapshot、content receipt、native checkpoint 联合核验 | Fixed/DirectFixed 不调用 critic；onehot 是已选 action，不是 quantized critic；只有同步动作边界恢复 |

证据分别为 [analytic native_head 105–377](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/experiments/analytic_event_neuron/native_head.rs#L105-L377)、[learned model 65–312](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/learned_native_r19_20261102/model.rs#L65-L312)、[bridge model 27–161](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/native_task_bridge_20261031/model.rs#L27-L161)、[task policy 52–134](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/task_native_loop_20261031/native/policy.rs#L52-L134) 与 [task port 44–117](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/task_native_loop_20261031/native/port.rs#L44-L117)。这组证据足以纠正“这些目录全都只有模型 metadata，没有数值消费者”的过度概括；也不足以反向宣称通用全模态生产模型已贯通。

## 2. 什么初态确实被恢复

R13 checkpoint 读取完整 model_file 的 generator Q 与 prior；恢复模型版本、Q bit、current/time/hazard/threshold、随机状态、计数和 history。prepared/cache 使用同一个 Q、dt exact bits 与有限工作/内存界。Q24 checkpoint 则保存概率 counts、structural support、error、clock/completed。这两类是真实数值状态的恢复，不是 neural optimizer checkpoint。[R13 checkpoint 18–162](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/identified_content_r13_20261101/native/checkpoint.rs#L18-L162)、[Q24 checkpoint 16–125](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/reachable_state_r16_20261101/numerics/q24_checkpoint.rs#L16-L125)

learned owner 实际将 160 个 belief 与 43 个决策浮点数连同 model identity 存储，区分 model/physical clocks；打开 query 后只 forecast 一次，ACT、received、观测应用、SUBMIT ACK 分阶段推进。另一个 numeric owner 在 full 或 anchored 模式下重建 40-state 信念并调用有限值递归。它们对原参数域、gap、generation 与持久 phase 的检查应完整保留，不能因“继续研究”抹平未知物理动作。[learned_owner 40–228、299–457](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/learned_native_r19_20261102/learned_owner.rs#L40-L457)、[numeric owner 118–469](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/native_numeric_r19_20261102/owner.rs#L118-L469)

R18 owner 是另一种对象：numerical_state 是 opaque string，每帧直接替换为预给 frame.after_state。它的正常持久化与 billing/reply 去重有用，但不产生新数值模型结果。provider 的候选 clone 在业务 Err 时恢复原 provider，再把回复与状态同一边界提交；本报告不会脱离这个调用者去把内层暂态修改认定为已提交错误。[R18 owner 136–179](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/native_owner_r18_20261101/owner.rs#L136-L179)、[provider 228–245](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/native_owner_r18_20261101/provider.rs#L228-L245)

## 3. forward 之后实际执行的是哪一种目标

| 位置 | 实际目标/用途 | 和用户全局 NDU 目标之间的缺口 |
|---|---|---|
| learned Model::choose | 读观测后最大正确概率的期望收益减原费用，并做原 gap 检查 | 不是本链内的非线性递归效用；没有对多输出生成过程的共享训练参数更新 |
| numeric::values | 至多三时隙的 STOP/WAIT/READ/REFRESH Bellman 递归，减动作与时间费用 | 有真实动态控制，但为有限概率目标；不能直接改名为 NDU 或无限/连续全局最优 |
| task Policy::predict/select | frozen absolute-Q 四动作选择 | Q 需要训练来源、目标和消费者版本的独立绑定；本文件只推理，不计算新 NDU loss |
| bridge/task ndu_snapshot_digest | 请求或 before-state JSON 的证据绑定 | 没有在此求效用逆函数、组内条件 law、组质量、全局梯度或 portfolio allocation |
| full_parameters/value_channels R22 | 九物理参数 finite generator / 五连续价值通道与一阶 forward 导数 | 该模型 alpha 不是自动等于 NDU 风险系数；参数箱、continuation-only、积分与 Jacobian layout 必须保留 |

对应 source pins 包括 numeric `8001d0808a896c681a3f40dc59114f8e5c6fffd5`、policy `26e59b74166f031c03cb7a90ece0c02aeb2be943`、financial `6944d0cd68001f5ef942e1962ebcd8a471925636`、channels `27a201185d416642d525d3ded6b8c2bc883d482e`。这些完整源及逐段证据均在 source manifest 中；本批未对数学研究实验重新计算。

## 4. producer 和训练来源的下一步核对

当前 task loop 明确从 round9 native/src 复用 cell/content/native。要判断其实际 READ 消费的 packet 是什么模态、如何提取特征、模型由谁拟合并如何导出，需要完整读这些 producer。它们已固定在 B37 下一菜单中；不能用本目录的 import 或 marker 提前给它们语义信用。

learned R19 复用 R18 mailbox rpc 只是传输复用。本批 R18 serve 的业务协议是固定 Job 的 LEASE/CHECK/CALL；它未提供 OPEN/ACT/SUBMIT。由此只能说此选定 provider 与所需 R19 业务协议不能直接等同，不能说全仓没有其他 producer。

unknown-generator 的 model.fit 确实从六 WRITE 做平滑计数拟合；world 构造四符号、四地址、24 维 token 的合成 Markov/高阶保留族。这里的“训练”是普通概率模型学习，不应抹掉它的实际实现，也不应外推为神经四模态 encoder。后继 campaign/统计/恢复证据消费者另列在 B37。[model.py 10–61](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/experiments/hcsn_unknown_generator_r19_20261101/model.py#L10-L61)、[world.py 7–56](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/experiments/hcsn_unknown_generator_r19_20261101/world.py#L7-L56)

## 5. 对训练/推理实现路线的具体约束

从本批可复用的机制看，实际 forward 端口、typed action、有限资源合同和 checkpoint/frontier 已有实例。把本项目研究 NDU 接入时，仍须逐一绑定：编码器产出的状态及未来转移/奖励语义；效用 profile、组/分支概率和成本单位；共享头实际参数与导数；数值权重的新旧版本；动作消费者；训练更新后的加载与原始验收回执。这里列的是消费者接口需要证明的连接，不是新的算法执行计划或已完成声明。

特别是，数据摘要字段不替代效用值；有限回放不替代未来状态充分性；声明 p95/p99 或数组 resident_bytes 不替代实际测量；同进程 fixture reopen 不替代真实进程恢复。成本字段的包含关系也要保持，不能把重叠 owner 时间与分阶段时间累加为独立成本。

本批没有 HIA 调用。R13 C ABI 与手写 FP64/FP32/Dual kernel 可以帮助明确未来后端的类型、形状、数值域、停止和预算合同；它们不证明 HIA 已覆盖相同算子、训练梯度或所有 modality decoder。已有 HIA 后端结论应继续引用独立、实际版本固定的 HIA 审计和执行证据，不能从“语言存在”或“这里是原生 Rust”推出。

## 6. 尚未关闭的实证边界

没有新的模型训练/推理运行，没有新的 cloud/CPU/GPU 可用性结论，没有新的科学 quality 或 global-gap 结果。原同类研究结果保持其自身版本和验收范围。本包只给可审的源码事实、两处维护 postimage，以及下一 50 路径的未读队列。
