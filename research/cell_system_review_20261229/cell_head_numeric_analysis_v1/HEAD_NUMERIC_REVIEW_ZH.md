# CellHead 全域输出与参数差解析接口

已实现 `analyze_cell_head_pair_v1`：读取两份真实、不可变的 `CellHeadV1`，返回完整合法 feature 域上的逐行精确范围、最大代数数值差，以及双方全域输出范围是否满足原 evaluate 检查。实际材料化→canonical bytes→decode 消费路径也已调用此接口。两个相关 crate 完整测试 **517/517 通过、0 skipped**；命令、8 文件归档和日志见 [RESULT.json](full_tests_v1/RESULT.json)。

基线为 codec 提交 `76985a647e30fd2144ee9ae471a1fa606c22fe4c`。本次只增加数值解析与回归，不收紧 constructor，不修改原 evaluate、owner、selection、generation gate 或 adoption 权限。

## 实际整数模型

令 S=2^24，合法特征为整数向量 `|x_i|≤8S`，宽度 1–4096。每行实际计算

\[
z_j(x)=\operatorname{trunc}_0\left((Sb_j+\sum_iw_{ji}x_i)/S\right).
\]

bias 先进入分子，全部乘积累加后仅除一次；不能改成先截断乘积、再加 bias。来源为固定 [CellHead](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76985a647e30fd2144ee9ae471a1fa606c22fe4c/codex-rs/hepta-neuron/src/cell_head.rs) 与 [SharedFeatureBatch](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76985a647e30fd2144ee9ae471a1fa606c22fe4c/codex-rs/hepta-neuron/src/shared_encoder.rs)。

新模块复用原 scale 和 feature cap；这两个文件仅把常量可见性改为 `pub(crate)`。核验脚本还原这一词组后，得到两个原 Git blob，证明其余字节与基线相同，见 [EVIDENCE_VALIDATION.json](EVIDENCE_VALIDATION.json)。

独立源码驱动证明见 [THEOREM_ZH.md](../cell_head_uniform_bounds_v1/THEOREM_ZH.md)。它是数学推导，不是运行回执或 HIA/native qualification。

## 返回界的精确语义

每行的完整接口盒极值为

\[
L_j=b_j-8\sum_i|w_{ji}|,\qquad U_j=b_j+8\sum_i|w_{ji}|.
\]

极值在有符号顶点取得；顶点分子是 S 的倍数，截断不改变端点。共同数值 feature x 上两个 head 的差满足

\[
B_j=|\Delta b_j|+8\sum_i|\Delta w_{ji}|=
\max_x|z_{1j}(x)-z_{0j}(x)|.
\]

无需额外 2/S 舍入罚项，零参数差给出零分数差。B 描述数值表达式的最大差；双方全域成功时才是实际返回输出的全域精确最大差。在实际可达或共同成功的较小子域内，它仍是上界，但不保证可取到。

| 返回内容 | 语义 |
| --- | --- |
| base_head、candidate_head | 保留完整 cell、encoder、shape、各自 generation/digest、参数、threshold；复用原不可变 Arc |
| action_rows、value_row、uncertainty_row | 双方精确 L/U 和 raw Q24 的 B；比较编码行位置，不建立环境 action 语义对应 |
| base_outputs_in_range、candidate_outputs_in_range | action/value 全部满足 `−8S≤L≤U≤8S`，uncertainty 满足 `0≤L≤U≤8S` 的合取 |
| abstention_gap_difference_bound_q24 | `D=B_uncertainty+|Δthreshold|`，限制 uncertainty−threshold 的差，不直接断言 abstain 相等 |

正确绑定 batch 后，范围合取是完整合法盒上数值求值成功的必要且充分条件；对更小的实际可达集合仅保证充分性。身份、roster、宽度等原拒绝分支不会被取消。

中间运算使用 checked i128，最终类型显式转换。合法域使分子任一累加前缀绝对值小于 2^67、raw 商小于 2^43、B 小于 2^44；没有浮点近似或人为 cap。

## 身份与离散结果

配对要求相同 cell_id、encoder_digest、input_width、action_width，错误配对返回有类型拒绝。generation 可不同，真实 evaluate 仍分别需要各自合法 batch；回归保留 candidate 拒绝旧 batch，再用合法新 batch 求值。

共同数值 feature 是明示前提；相同 encoder digest 不证明不同请求/代际产生相同 feature，也不证明 encoder 到达每个顶点。相同分数不意味着 action_digest 相同，原 digest 仍绑定 head、generation 和输入身份。

实际 abstain 为 `u>threshold`。原 gap 为 g 时，整数充分条件 `g≥D+1` 保持 true，`g≤−D` 保持 false。回归保留 u=1、threshold 从 1 降到 0 的翻转，显示零 uncertainty 数值差不足以保证布尔结果。

## 实际观测与保留的反例

四个二维顶点在两份合法 generation batch 上实际调用原 evaluate，观察到以下 raw Q24 端点和最大差，均等于解析结果；两 head 在完整域都满足输出范围。

| 行 | base 精确范围 | candidate 精确范围 | 实际最大绝对差 |
| --- | --- | --- | ---: |
| action 0 | [-41943040, 58720256] | [-41943051, 58720261] | 11 |
| action 1 | [-58720256, 41943040] | [-58720256, 41943040] | 0 |
| value | [-33554432, 33554432] | [-33554431, 33554433] | 1 |
| uncertainty | [0, 33554432] | [0, 33554432] | 0 |

参数合法但输出失败的反例也实际执行：一维 action 权重从 S 增加到 S+1，bias 为零，其余行零；合法 x=8S 下，base 返回 134217728，新表达式端点为 134217736，新 head 返回 `OutputRangeViolation`。同样保留 value 行和 uncertainty 行的相应越界，以及单独的负 uncertainty 情形。没有为通过测试调整原合法域或输出门。

真实材料化消费案例复用已发布 candidate digest `9a6ba16af92d60c1c818b7c33911e8f06b1dc7ad66ea26650e9f164cb251c7fe`。它实际从 202 字节解码后进入分析和 evaluate：原样本点求值成功，但 action 的完整域范围为 `[-201326592,201326592]`，即 `[-12S,12S]`；差界 67108864，即 4S。base 全域判定 true，candidate 为 false。接口报告这种区别，不自动拒绝构造、选择或修改候选。

日志中的 9 个向零截断案例同时覆盖负数、跨零点及 bias 必须在除法前的情形。例如 raw bias=-1、raw weight=1、feature=1 时，实际输出是 trunc0((-S+1)/S)=0；若错误地单独加 bias 则会得到 -1。

[OBSERVATIONS.json](OBSERVATIONS.json) 保留从原日志提取的 6 条记录。`verify_evidence.py` 另用 Python 整数对这些有限 fixture 的顶点和截断值核对；它不重跑 Rust/native，也不把有限检查冒称完整盒穷举。全域结论来自独立数学证明与当前源码语义。

## 测试与最终字节

实际环境是 ROG Linux x86_64，Rust 1.96.0、just 1.58.0；执行 `just test -p codex-hepta-neuron -p codex-hepta-intelligence --success-output immediate`。总计 517 passed、0 skipped，harness 9.411s，外层命令 32.856s。此前基线测试与本轮覆盖重叠，不能相加为独立覆盖数。

7 个新增测试覆盖：四顶点端点和差最大值、不同 generation 的零数值差与旧 batch 门、三种输出角色的失败反例及负 uncertainty、9 组有符号截断、4 种身份/shape 拒绝、最大 4096×18 形状与正负参数、零分数差下 abstain 翻转。已有 intelligence 材料化测试增加实际 decoded 候选消费者接线。

成功执行时冻结 8 个精确源码成员：6 份本次改动加未改变的 codec 与 materializer。后续 scoped `just fix` 退出 0 且不改变源码；`just fmt` 和 `git diff --check` 均退出 0。格式化只改变 analysis、其测试和 intelligence 测试的布局、闭包括号及尾逗号，其余 3 文件逐字节未变。完整差异从成功测试 ZIP 独立重建；按仓库规则没有在 fix/fmt 后重跑 Rust。

[INDEPENDENT_REVIEW.json](INDEPENDENT_REVIEW.json) 记录另一 agent 的只读公式、源码、回执和身份复核；独审者没有编译或执行测试。FINAL_SOURCE.zip 保留 6 份最终源，交付 manifest 绑定所有文件及 Git blob。本轮没有本机 Windows/macOS、Bazel、实际 encoder 训练、HIA/native 执行或生产 owner 采用验证。

## 尚未由此闭合的边界

这是一项可用于后续候选检查的纯数值接口，不是训练信号、数据授权、独立评价、策略性能或学习收益证明。B_value/S 不能仅凭字段叫 value 就变成真实完整继续值的统一差界；还需共同真实后继/行动语义、完整继续值函数、encoder 耦合及必要 remainder 合同。参数差零也不覆盖 encoder 漂移或下游动作切换。

完整 successor bundle、calibration/runtime 配置、writer/selector 授权、state owner Reset/Migrate 与下一次真实 NextUse 仍沿既有 owner 合同推进；本接口不制造这些材料，不增加普通 provider 或生产 CellUpdatePort，不宣称 RSI 闭合。
