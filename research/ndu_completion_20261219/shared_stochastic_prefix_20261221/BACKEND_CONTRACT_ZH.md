# 预训练多模态后端的共享前缀接入契约

状态：静态候选。本文给出后续实现必须返回的数学对象与计费范围，未实现或执行新的模型接口。所依赖命题在同目录 THEORY_ZH.md，作用域是仿射路径回报。

## 1. 调用前固定目标类型

接口必须显式选择 `single_request_estimator` 或 `joint_deployment`。禁止让同一 `replicas=n` 参数隐式改变目标。

| 类型 | 返回给目标的随机对象 | 收益/score 组合 |
|---|---|---|
| `single_request_estimator` | 一个共享前缀和 n 条条件独立完整后续 | 平均直接导数；平均回报乘前缀 score；各回报乘本后续 score 后平均 |
| `joint_deployment` | 实际共享前缀和全部实际分支 | 一个联合收益乘一次前缀 score 与全部后续 score 之和 |

每条“完整后续”内部可以按反馈依次生成文字、声音、图像、视频，并做重新生成或停止。它的质量函数可以包含跨模态互补、同步和一致性。不能为了方便采样，把联合质量偷偷换成逐模态质量均值。

若只训练控制器，声明被冻结的参数集合与仍影响每个核的控制变量。若联合训练 encoder/backbone/decoder，声明所有 live 参数和适配器；仅证明控制器 score 正确不能覆盖这些参数。

## 2. 最小返回结构（接口设计，不是已存在的 API）

`PrefixTrace` 至少绑定：

- 输入与预处理版本、权重/参数快照、sampler/codec 版本及公共预算单位。
- 实际共享离散历史，包含长度、停止、未提交候选与选择次序等决定 law 的潜变量。
- `prefix_log_prob_live`：实际 q 的 log-prob，可通过固定离散历史重放，但不得用另一采样核替代。
- `prefix_live_state`：encoder/hidden/cache 的活图表示，或保持相同数值及参数链的重放合同。
- 每个共享随机节点属于 `score`、`base_noise_pathwise` 或 `parameter_independent` 的唯一导数责任。
- 共享前缀实际执行成本与尚未支付的交付责任；已经失败的尝试仍留账。

`ContinuationTrace` 至少绑定：

- 父前缀身份、复本用途、独立 RNG 实例或明确的联合条件核。
- 全部选择、模态更新、拒绝、重试、STOP/forced STOP 及其实际条件历史。
- `continuation_log_prob_live`，保留 θ 经前缀状态和连续结果进入 actor/decoder 的链。
- 全局回报计算所需最终多模态载荷与中间信息、完整部署费用、实际执行账本。
- 保留的随机流前后状态及法则标识；日志不能只保存最终输出。

`PortfolioObjective` 显式返回 live 的 `F` 或 `F_joint` 与费用分解。它不接受运行时隐藏标签作为 actor 状态；训练评估标签的许可与部署公共信息另行固定。

## 3. 共享值和共享随机性的两条边界

确定性 prefix graph 共享可以让反向传播自然累积各使用处贡献；不能 `detach` 所有 cache 后仍声称完整 θ 梯度。离散前缀 token 在路径导数中固定，不意味着其 embedding、hidden 或 cache 对 θ 的依赖固定。

用于延长 cache 的可变状态必须每个后续拥有自己的写入区；共享前缀部分可只读复用。若一个分支更新公共 cache、归一化状态、随机数状态或控制预算，P1 的条件独立性需要重新验证，不能只因创建了两个 Generator 对象便认定通过。

共同 dropout、公共噪声或共享候选若在复本间重复，必须纳入公共条件与实际 joint law。仅有相同边缘分布不够。若共享噪声是与参数无关的基础随机量，可条件化并保留其路径导数；若条件化产生参数相关的不光滑确定选择，也不能据此删除原 score。

重放须固定同一参数版本、已抽离散历史、sampler 设置与必要随机掩码。重放的计算另计，不能把 `no_grad` 推理入口的结果直接当成可微训练图。数值等价与梯度等价须分别验证，不继承目前小模型或 HIA kernel 的资格。

## 4. 实际概率、数值和停止合同

原模型 logits、temperature 后概率、top-p/top-k 后归一化概率、合法动作 mask 和失败回退一般是不同对象。log-prob 必须匹配实际抽样核。确定 argmax 的局部固定分支并不提供随机 token 的无偏 score；不能把随机训练的结论自动应用到 greedy 部署。

固定支持内使用一致的稳定 log-prob 语义，公开其与浮点 sampler 的归一化/排序边界。合法概率为零、下溢、非有限值、未知回退 law 必须使本次资格失败并留原件，不得暗中 floor 概率或删样本。硬支持变化需要另行数学处理。

前缀长度或分支数若依结果停止，须将实际停止选择纳入 joint law，不能继续援用固定 n 的 LOO 公式。强制预算 STOP 是确定映射，没有虚构 log-prob，但其实际控制调用和交付费用仍记账。连续时间可训练跳转还需要等待生存项，沿用已有 jump-clock 文稿而非只计事件 token。

## 5. 两种 surrogate 的接线

对单请求 Monte Carlo 目标，保存 `b0`（抽前缀前可测）与 `b_loo[i]`（只由其它后续计算）。使用

```text
mean(F)
  + stop_gradient(mean(F) - b0) * prefix_log_prob_live
  + mean(stop_gradient(F[i] - b_loo[i]) * continuation_log_prob_live[i])
```

对联合部署，使用

```text
F_joint
  + stop_gradient(F_joint - b0) * prefix_log_prob_live
  + sum(stop_gradient(F_joint - b_i) * continuation_log_prob_live[i])
```

后一形式的 bᵢ 只有在其它分支对本分支满足相应条件独立时才可读取 D₋ᵢ；存在序贯依赖时使用真实选择前的信息。两个公式只停止系数梯度，保留 F 直接项及 log-prob 的状态链。不得对两个公式共用一个“减 batch 均值的总 log-prob”快捷实现。

## 6. 资源和预算字段

分别输出三类账本：单请求目标费用、联合部署总费用（如启用）、训练实际执行资源。每项记录相同资源单位及归属，费用可为 MAC/时间/能量向量；不以某项正时间开销推断它含正 Linear MAC。

Monte Carlo 复本各自模拟在 B 内可交付的单请求。训练共享 prefix 一次的实际资源是另一账本，不摊薄目标中的 prefix 费用。联合部署则在同一 B 中容纳所有实际分支及 selector/finish 费用，需为未完成交付预留已声明责任。

测量范围含 prefix、selected continuations、log-prob 重放、baseline、forward/backward、优化器及必要记录；各项 wall/CPU/GPU 时段与未知算术量分开。缓存复用减少理论 MAC 不保证降低 forward 或端到端时间，已有配对结果也保留了这一区别。

## 7. 分阶段资格与停止条件

第一步仅运行随附有限有理数检查，检验前缀/后续 score 分离、条件 LOO、两个目标、方差与账本反例；必须预先冻结并保存真实退出。它不调用大模型，也不证明浮点后端。

第二步另提 SOURCE-ONLY 真实后端 adapter：在固定小型可枚举路径或受控强制历史中，对所有可训练参数比较完整 law 的解析/自动微分与独立差分，检查 live cache 与重放。此步骤尚未授权执行，输入、参数、预算、终止条件和容差必须单独预先固定。

第三步才可设计训练/推理比较：独立前缀组数与组内后续数分别记录；相同 update 数不代表相同总计算。以实际全局质量/完整交付/费用评估，随机目标提升和 greedy 改进分别报告，不按新增开发结果改变 checkpoint 或臂。

HIA 可承接版本化 trace、预算责任、只读共享状态与动作 ABI 的检查；要让 HIA 执行大型 encoder/decoder、反向图或随机核，仍须独立实现和资格，不由现有整数 dot/转换通过自动推出。

本候选没有新增模型执行、数据读取、数值结果或新的训练授权。
