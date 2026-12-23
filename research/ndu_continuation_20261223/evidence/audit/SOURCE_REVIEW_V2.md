# Observable Continuation V2 独立源码审查

2026-12-23，America/New_York。审查对象为相对于 `9b0495cb42b13068b5ff451d719f952c32cf27d3` 的 `fit_policy.py`、`numpy_model.py`、`runner.py`、`PROTOCOL.json`、`test_continuation.py` 差异及完整调用上下文。源码身份见同目录 `continuation_v2_review_receipt.json`。

## 结论

没有发现阻断冻结、拟合或派发的数学、轴索引、目标泄露或新增 MAC 记账错误。本审查仅支持当前实现的机制正确性，不预测实测收益，也不把已经复用的 360 个开发图像当独立确认数据。

## 源码核对

1. `regression_design` 从第 16:26 列的当前 token onehot 分组，先检查 onehot，再以真实状态概率在各组内归一。after-T 的权重为 `p0[n,i]*pt[n,i,j]`，分组索引是当前 j；after-I 和 root 是初始 i。没有使用目标 label 选择组。
2. `fit_head` 为每个组得到 `[width,outputs]` 权重和 `[outputs]` bias，堆叠为 `[10,width,outputs]`、`[10,outputs]`。根是两输出，两个 child 各一输出。按组的标准化已经折回原始特征权重，部署不需要额外标准化乘法。
3. `predict` 按当前 token 选择样本行与对应 bank。`numpy_model.rollout` 使用实际当前 token 索引一份 bank，再执行一个矩阵乘；不是计算十份后取一份。T 重采样后正确改用新 token；I 不改 token。
4. 子策略拟合仍仅用 child 图像。root 响应按已经拟合、固定 margin 的 child 实际决策，对后继积分。当前 token-conditioned 变化没有引入目标知情 `max`。root 图像未用于拟合 child，之后也未 refit child。
5. root 相对停止优势继续扣一次将来 child 的 width MAC。当前 root 费用在动作差中相消，最终路径扣 `2*width`；child 即使 STOP 也扣 width。费用与旧静态对照保持一致，five-route cost 不遗漏新增银行参数本身的存储区别。
6. 4040 是 width100 三个 bank 模块的权重与偏置数量，实际线性 MAC 仍为 200/100。索引、数据结构检查、全部系数合法性扫描、缓存与访存仍有真实开销；代码在 rollout 计时内部执行这些步骤，协议没有将总执行成本等同于 dense Linear MAC。
7. scoring 从已封存的 `policies.json` 加载。验证集选择、静态选择、fallback 和 child/root 划分仍在测试文件读取前完成。协议明确 V1 负结果以及 V2 在同一已使用 cohort 上继续开发。

## 独立机制核验

- 原新增后 6 个 unit checks 全部通过。
- 使用封存 seed1103 checkpoint 和前三个训练输入，分别强制全部 10×10 初始/后续 token 序列，共执行 300 条真实 NumPy 生成路径；不拟合策略、不读取 validation/test、不作新模型选择。
- 构造包含真实非零内容系数和 token bank 的控制器，覆盖 STOP、T、TI、I、IT 五路线。逐路径比较公开状态、选中 bank 分数、采样分布、最终 token/像素及实际账本。
- 最大 score 差 `9.29219340362053e-10`，像素差 `1.7881393432617188e-07`，概率差 `7.530024492830023e-08`，符合单路径与批量 float32 生成的数值范围。全部 MAC 一致。
- 另外用显式三重循环、当前 token bank 和固定 child 决策独立重算 root 继续目标，最大差 `1.1102230246251565e-16`。

这些测试解决新 bank 引入的轴和执行语义风险；它们不替代真实拟合与净效用实验。核验脚本为 `continuation_v2_independent_check.py`，回执为 `continuation_v2_review_receipt.json`。

## 非阻断边界

- `predict` 的推理入口直接对 16:26 执行 argmax，依赖内部 `build_tree` 提供合法 onehot；本实验满足该契约。若以后成为外部公共接口，再补与拟合入口一致的 onehot admission。
- token_diagnostics 记录组内有效权重数量和条件数，但组归一后不保留各组原始概率质量。该信息可帮助解释罕见 token，不影响当前各组条件回归目标。
- 结果 schema 仍名为 results.v1，但有显式 `head_family`，且完整源码与协议身份被记录；避免把结果误称为 V1 additive 结果即可。

## 数学框架交付

本仓 `research/ndu_continuation_20261223/FRAMEWORK_ZH.md` 已完成：560 行、22 条可解析参考定义、35 个显示公式块。内容包含 encoder 可识别性、Hepta/HCSN 微观状态及 first-passage/reset、局部信用与全局 NDU、FBSDE/HJB 前提、三种协方差、预算和时间一致性、条件控制证明、token 交互不可表达反例、联合质量约束训练及 HIA 算子边界。历史成果均标明来源；本轮冻结 continuation 不被当作全模态完成。
