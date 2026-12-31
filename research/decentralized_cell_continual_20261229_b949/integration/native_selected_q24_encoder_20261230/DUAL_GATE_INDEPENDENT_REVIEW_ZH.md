# 双 Q24 目标门的独立源码审查

## 固定身份与结论

独立审查源为 `91736e53b9dd0ab76beb75dac4644eb1a590120d`，后续 `6b63018baabec5ce4675015b8a32f47c77233e1a` 仅补文档、Rust 源相同。具体逐文件 blob 见 [DUAL_COMBINATION_SCOPE.json](DUAL_COMBINATION_SCOPE.json)。审查包含数值循环、保留行、候选身份、拒绝成本与宿主 retained receipt 路径；没有重跑作者的数值控制或原生测试。

在此范围内未发现确定的算术、行替换、权限放行或拒绝证据丢失缺陷。该结论是静态审查；这批新 Rust 没有编译或运行成功证据。

## 实际输出算术

`cell_head.rs` 原源 blob `43e2259fd71a000c953cad69b85f024e506de1e3` 与审查源 blob `85df826dfac65e84fd71766f775f3ccd5d331bf3` 的整行循环已作精确字符串比较，相同。新私有 `evaluate_rows_q24` 将原循环抽出，保留：

- i128 中先加入 bias × Q，再累加完整特征与权重乘积；没有把 bias 挪到舍入之后。
- 最终 checked_div(Q) 按 Rust 有符号整数规则向零截断。该算术与 Encoder 的 RNE projection 是不同环节，审查没有将二者混用。
- 对全部 action、value、uncertainty 行检查算术溢出、i64 转换与输出范围；uncertainty 非负检查等价保留。
- 公共 `evaluate` 仍先核对真实 batch 的 encoder、generation、cell，再调用共享循环。候选目标计算不会制造新代 feature batch，也不会将旧 features 重贴 generation。

范围比较仅证明抽取没有改变所比较的源码循环，不替代 Rust 编译或实际 serving 执行。

## 目标尺度与严格下降含义

令 Q=2²⁴。每个原始观测行的实际 raw action 输出由上述共享算术计算。设 S₀、S₁ 分别为 source、candidate 的 raw 输出误差平方和，P 为全部 action 权重和 bias 相对 source 的 raw 参数差平方和；不包含 value/uncertainty 参数的更新。代码比较：

`C = Q² × (S₁ − S₀) + lambda_q24 × Q × P`。

raw 输出误差除以 Q，raw 参数差除以 Q，λ = lambda_q24 / Q。因此 C 恰为 Q⁴ 乘以“实际输出 SSE 加固定 source 先验”的目标差。每项乘加使用 checked i128；无法表示时拒绝，绝不以环绕值验收。

`AnchoredHeadPriorV1::new` 在固定源中要求 `lambda_q24 ∈ 1..=MAX_CELL_HEAD_Q24_V1`。source 的先验代价为零，candidate 的先验非负，故 C<0 必然推出 S₁<S₀。这是同一保留有限数据集上的严格实际输出 SSE 改善；它不证明新的输入分布、动作正确率、独立任务效用、非 abstain、模型质量或收益。

原表示目标门先运行且必须严格下降。实际输出门进一步检查真实截断后输出及固定先验。两门同时通过才保留候选。没有用后处理后的其他权重替代原 codec 中的候选。

## 身份、原始行与不可替换性

`TrajectoryHeadBatchV1` 的新增 rows 是私有 `Arc<[HeadTrainingRowV1]>`，来自原 Native/MCP 合法构造器；外部不能用反序列化 DTO 或公开 setter 写入。构造器保留来源检查和原代次检查，按 sample ID 排序后让原统计构造器检查维度、范围和重复样本。轨迹批次上限 4096；当前学习契约最多 64 个特征、16 个 action。clone 共享不可变行存储。

实际门要求 dataset statistics contract、represented check 的 contract/statistics/source/candidate、候选 declaration、固定 source prior 和 sample count 一致。结果摘要还包含 dataset digest、逐行摘要、represented result、source/candidate head 和 candidate identity。宿主训练入口在 retained candidate 复用前仍要求输入轨迹 digest 等于 request dataset digest；不能以同二阶矩的不同原始行替换原观测。

生产调用者只能提交 sealed batch 拥有的行。一般数值反例测试允许私有测试函数使用非 one-hot 目标，但未把该反例伪称为真实 Native/MCP 观测。源码中另有合法 one-hot tie 例与同矩异行例，已独立阅读而未重复运行。

## 拒绝、成本与重放

表示目标先拒绝时，runtime attempt 为 None，表示实际输出门尚未发生。真实 runtime check 一旦发生，其 attempt 在映射错误之前写入 cost；外层 `propose` 又在返回错误之前保存 last attempt。因此绑定、输出范围和 checked arithmetic 失败保留已发生工作。

`rows_started`、`rows_completed`、`head_evaluations` 分开记账；后者是进入某个 head 评估的次数，失败的一次可能尚未算完全部行。它不是 Encoder 调用次数，也不是成功完成整个模型推理的次数。输出门成功但目标不严格下降时返回 NoUpdate，保留真实 check 证据。

精确 retained receipt 重放复用旧结果，将新检查、行数、head 调用和 elapsed 置零；原结果与保留存储大小仍存在。宿主的真实 source/current owner 检查并没有因此省略。数值证据仍是 DENY_ALL，不可转化为新的训练、发布或采用许可。

保留行预算只覆盖该实现明确计算的行对象、容量等；不声称测得 RSS、allocator 元数据、Arc 控制块或构造峰值。双门的 `working_bytes_upper_bound` 明确包含保留 rows，即使参数以借用传入。原通用类型注释仍写 borrowed input excluded / incremental storage，与新双门预算口径不一致；已反馈作者，作者确认以独立注释后继澄清。该处没有发现预算放行行为错误。

同步算术的 elapsed 是结果验收预算，超期候选拒绝；它不能抢占执行，也不是整条 Native/Artifact/Memory 调用的硬实时保证。

## 与真实宿主组合的关系

组合源 `cd55c24f7dc2b0ebffcc5a06545f9c4086ab9460` 使用真实 `new_dual_q24`，继续复用既有一次 Native capture、两份独立读回的同一当前 head、真实选择的 base/adapter 字节、完整原输入、实际 Source/FinalUse/WAL、可写 Cell owner 与明确 publication。没有另建 teacher capture、假 Ready 或私有 row DTO 入口。

新增组合断言检查 dataset/head 身份、两目标严格下降、实际 SSE 严格下降、首次一行 1/1/1/2 工作、retained receipt 新工作全零。最终 publication、CURRENT/readback、原代 features 对新 head 的拒绝、bundle 未自动采用与撤回来源的拒绝均保留。上述都是已发布测试源码的要求，尚不能写作通过结果。
