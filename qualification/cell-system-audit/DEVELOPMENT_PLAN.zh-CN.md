# Cell 研究与 HIA 实施的下一步依赖

本计划接续已实际执行的资格结果，按机制依赖推进；不以固定每小时任务数或长时间占用算力替代研究进展。新的正式执行先固定源码、协议与输入，保留开发暴露和失败。

## 1. 七类 Cell 的交付与验收

| 职责 | 研究问题 | HIA/运行时交付 | 有辨识力的验收 |
| --- | --- | --- | --- |
| PERC | 共享表示能否降低多任务总费用 | 实现现有encoder port；版本化processor/projection/normalizer；共享feature与原生小head | 真实现有encoder、已共享baseline、同信息小模型；中文/代码/跨模态、缺模态、p99、峰值/常驻内存和预处理费用 |
| MEM | 私有记忆提供了哪些当前输入/PRED没有的信息 | 原owner管理事实来源；可学习检索/head为候选；显式state版次 | 状态擦除/无记忆/等历史对照；保持、删除传播、冲突、错误检索和总费用 |
| PRED | 动作条件预测能否跨长延迟与切换 | GRU/BPTT浮点参考；逐步迁移门控、矩阵乘、梯度、optimizer；先小型完整敏感度HIA核 | 同历史encoder/GRU/对角/稀疏递归；长度8/16/32、变化、校准、梯度误差、恢复 |
| CTRL | 如何权衡信息、计算、风险、保持 | 消费原NDU receipt与router/head；显式可行域/abstain | 同动作集/预算的规则及flat控制；全部候选费用、未来净效用、校准 |
| VERIFY | 哪些语义错误可被稳定识别 | 保留确定性检查；可学习head独立版本；任务VERIFY与候选EVAL分开 | 错误分层、假接受/假拒绝、校准、OOD、成本；候选不得改写自身确认输入 |
| ACT | 技能是否真实完成效果且可读回 | 复用HostToolPort、intent/outbox/receipt；参数只产生建议 | 受控实际任务、effect/readback、中断恢复、未知效果不重复执行 |
| LEARN | 回路信用何时正确、有偏，长期是否保塑 | state/参数/Jacobian/规则同版；采用显式reset/migrate；接原coordinator | 差分/BPTT对照、方向/误差/单步损失；保持+新学习速度、真实NextUse、总搜索费用 |

## 2. 原生代码的依赖顺序

### P0：有限数值闭合

完整敏感度参考、native Q24前向、原生已学候选的原owner消费分别有独立冻结与结果。继续固定两细胞回路的state和完整2×2敏感度一步更新，验证逐步RNE和累计误差。敏感度针对光滑参考模型，不是对舍入离散程序求普通导数。

单核通过只支持明确位宽、维度、状态界、ABI和累计误差范围，不支持任意大模型或产品接线。

### P1：明确执行实现迁移

原研究policy migration只允许update_rule；ordinary head update冻结numeric_profile/composition。host→native前向必须有新的execution identity，不能在已接受bundle后替换函数。

参考main CellCompatibilityBundleV1的共同版本语义，给已有owner添加scope受限的execution migration。参数可保持，但source/target provider、numeric与composition必须显式不同；检查当前cohort、参数、数值域、评价与状态迁移。在同一原owner事务中切换、reset或迁移，并由新进程消费目标版本。旧已提交结果沿用旧identity精确回放。

原概率点积CTRL的动作结果需要整体margin检验：head分类保持不代表两个action-value排序保持。应冻结使用rawQ48还是roundedlogit产生概率、host sigmoid误差及value误差界。

验收包括错误artifact、旧snapshot、缺decision、变参数、错误numeric和状态schema拒绝；成功切换、postcommit中断读回、完全回放零新调用。不得新建一个同时任意改候选和批准自己的全权owner绕过现有约束。

### P2：原生时序学习

小系统梯度正确后逐算子迁移实际PRED的GRU门控、梯度和optimizer。明确BPTT、RTRL、e-prop、GLE/COLA的内存、计算与近似；完整S通常按状态维×参数数增长，2×2结果不证明大回路高效。

同任务、信息、参数和精度比较总训练成本、梯度方向、量化/饱和、保持与新任务学习速度，不能仅用未溢出判学习正确。

### P3：主线真实模型与独立评价

接typed encoder/update ports、共享feature、bundle/state owner和LearningIterationCoordinator，保留NoUpdate。先受控实际小任务，再扩大多模态、长序列和并发。需要可调用Rust工具链及目标宿主回执；当前未编译的新主线接线不能标成完成。

## 3. 全搜索预算与统计评价

复用IterationEnvelope/Ledger、fenced holdout owner、physical-work/pricing和inference reservation。一个trial在首次计算/确认暴露前绑定候选、数据、update rule、evaluation plan、最大费用和原identity。计训练、搜索、编译、评价、失败及拒绝；未知不退款、不换ID重试；exact replay不双算双扣。

固定有限确认次数可预分配总和受限的alpha；这只是一种固定多重比较方案。自适应停止需要有效统计程序，不能把递减计数器叫作sequential test。将这些binding接到原Evaluation/Selection/NextUse，不建平行真值账本。

## 4. 四项能区分方法的研究

1. **等信息family。** 历史encoder、小GRU、对角/稀疏递归读同一历史，另设状态擦除；排除baseline看不到历史的假优势。
2. **反馈信用与延迟。** 精确小回路对照后交叉改变延迟、回路长度/深度；比较局部迹、向量反馈、local/shuffled/global diffusion，分别计任务效益和消息费用。
3. **长期可塑性。** 新规则连续学习后重学旧规则；冻结/head-only/适中及过强稳态/有效秩与等距正则的预定有限对照。测保持、学习曲线面积、休眠和饱和。
4. **分化收益。** 不同任务冲突和状态时标下比较共享/私有参数；同信息、同参数、同费用flat控制必须保留。已有完全相同动作结果限制架构优越性主张。

RSI另设外层试验：旧/新改进器以同预算改进未见targets，比较其后代；实际采用新改进器后在新targets做下一代。任务能力、效率和改进器能力分别报告。

## 5. 计算资源和当前开放项

优先hepta-runtime Colab/Kaggle。初次接口返回`-32603 Internal error`；恢复后host discovery已成功，原evaluate请求因要求绝对命令路径而明确拒绝，后续只读路径发现尚待原身份回执。没有新provider job。已完成的小规模算术/事务执行按真实本地CPU记录；继续inspect原operation，再做有预算provider计划，不把排队/旧归档算成新云训练。

开放项：真实共享encoder E0–E4、长切换失败、完整原生时序学习、execution migration、typed ports/coordinator生产安装、独立EVAL和总费用、跨代未见任务RSI。必须以相应运行和实验闭合，不能仅以文档或单个有限数值核关单。
