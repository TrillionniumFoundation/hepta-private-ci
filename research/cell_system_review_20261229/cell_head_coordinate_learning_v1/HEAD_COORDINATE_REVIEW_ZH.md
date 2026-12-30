# 精确统计驱动的单坐标候选与真实整数损失复验

## 已实现的范围

本轮在固定基线 **511b648473c7c4adf1e1a2b227de03ae0963ac9c** 上新增了可执行的局部数值链：原始 `HeadTrainingRowV1` → 重建并匹配 `HeadStatisticsV1` → 全盒受限的整数单坐标优化 → 既有 immutable materializer → canonical bytes → 既有 decoder → 两代各自真实 `SharedFeatureBatchV1` → 既有 `CellHeadV1::evaluate` → 原行真实平方损失。

这使参数增量可以由提供的数据决定。它尚未提供真实教师、非零 prior 的数值合同、完整 bundle、独立留出评价、owner 发布、选择或下一任务采用。`Proposed` 只表示理想整数二次目标有严格下降且候选满足数值域，并不表示实际截断损失下降，更不表示生产采用。

完整变化见 [IMPLEMENTATION.patch](IMPLEMENTATION.patch)，固定输入与最终源码身份见 [CHANGE_MANIFEST.json](CHANGE_MANIFEST.json)。所用完整证明为 [坐标学习理论](../head_coordinate_learning_v1/THEORY_ZH.md)，固定发布提交 **22e2aa9fac5d6c4aa230210d52a49c5645db86cc**，SHA256 `eb0c7aa1df06287dbb38ed029e7a7a0e500fffb32398c030d37b7f2b58ec2003`。

## 输入身份和原始数据

既有 [HeadLearningContract/HeadStatistics](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/511b648473c7c4adf1e1a2b227de03ae0963ac9c/codex-rs/hepta-neuron/src/head_learning_contract.rs) 的合同绑定 encoder、generation、宽度、行动 ID 顺序和六种语义摘要。现有统计保存精确 augmented Gram 和 action-major RHS，偏置附加特征是 Q24(1)，样本单位权重。该固定版本的 `from_rows` 已拒绝空输入；新入口另外显式检查空 rows 和零样本计数，避免把理论的非空前提隐去。

新入口首先调用 `contract.require_head(base)`，从实际 rows 重建统计，并与调用方提供的统计全等比较。但统计相等仍不足以证明原行没有变化：不同 targets 可以有相同 Gram/RHS，甚至保留同一组 sample ID。因此另行计算完整有序 rows 摘要，逐行包含 sample ID、features/targets 的长度与每个有符号整数，再绑定 contract 摘要。复验阶段要求该完整内容身份一致；重排行或将反例 A 的 targets 换成 B 都被拒绝。

statistics 摘要同时绑定上述 rows 摘要、Gram/RHS 的长度与全部 i128 原整数。proposal 摘要进一步绑定完整父 head canonical bytes、外部 expected digest、下一 generation、明确行动 ID、typed 坐标、layer/parameter ID、原始 Q32 增量上下界、证据摘要和输出差预算。产生候选时还绑定既有材料化请求摘要和解码后 head 摘要。摘要用于内容身份，不认证 caller 声称的数据来源、行动含义、目标真实性或采用资格。

## 精确优化与数值约束

只支持一个 action 行的一个 weight 或 bias，其他行动、value、uncertainty、threshold、encoder 与形状保持原值。行动 ID 必须等于合同中对应 action-major 行的声明；不解析 StableId 字符串来猜参数地址。

设 `S = 2^24`，合法 feature 盒为 `|x_i| ≤ 8S`。父 head 必须先通过已经发布的全盒解析接口，包含 uncertainty 的非负条件。选中 action 行的精确条件是：

\[
|b|+8\sum_i |w_i|\le 8S.
\]

固定其他坐标后，先求保持上述条件的整数新参数区间，减去旧参数得到 step 区间。随后与两项限制取交：

- raw 输出差预算：weight 要求 `8|h| ≤ D`，bias 要求 `|h| ≤ D`。
- caller 原始 Q32 增量边界：`ceil(lower_raw/256) ≤ h ≤ floor(upper_raw/256)`。使用 signed Euclidean 除法处理负数、非整除端点和 `i64::MIN`，没有隐式舍入或更新后 clipping。

令 `A = G[k,k]`，`B = S·RHS[k] − (Gθ)[k]`。RHS 前保留必要的尺度 S，直接 checked 计算：

\[
\Delta Q(h)=Ah^2-2Bh.
\]

仅比较 `floor(B/A)` 与其下一整数投影到可行区间后的两个值；先 clamp，再做乘法，不计算 `B²` 或未限幅步长的平方。同目标值按更小绝对步长、再更小有符号步长选择。可行时零步优先，因此没有严格收益时不人为制造 g+1 head。

| 数值结果 | 返回含义 |
|---|---|
| `NoSignal` | A=0 且 B=0；没有该坐标的数据信号，step/change 留空，无候选。即使外部边界排除 0，也不制造非零编辑。 |
| `NoChange` | 最优步长为 0；保留原 head，无候选。 |
| `SurrogateNotImproved` | 外部强制区间可能排除 0，最佳非零步仍不使理想损失下降；保留原 head，无候选。 |
| `Proposed` | 非零步且 ΔQ<0；经过材料化、canonical、解码及全盒/预算复核，返回数值候选，仍需实际 loss 复验。 |
| `NoFeasibleStep` 等错误 | 区间为空、身份/代际/行内容错误、不可支持坐标或数值前提不成立；不返回替代候选。 |

仅 `Proposed` 才以 checked `256h` 构造既有 `ParameterDeltaV2`，原始上下界和证据身份原样保留。随后实际调用 [materializer](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/511b648473c7c4adf1e1a2b227de03ae0963ac9c/codex-rs/hepta-intelligence/src/cell_head_candidate.rs) 和 [decoder](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/511b648473c7c4adf1e1a2b227de03ae0963ac9c/codex-rs/hepta-neuron/src/cell_head_codec.rs)，返回的候选 head 来自解码结果。父模型借用不变，不能把其视为已安装的新 runtime bundle。

## 实际消费和损失复验

`evaluate_cell_head_coordinate_rows_v1` 接收调用方已经取得的两代不可变 batch。它不创建 encoder、不替换 batch generation、不以相同 encoder 摘要推定相同 feature。逐行要求两个 batch 的完整数值 feature 都等于冻结原行，再分别调用各自 head 的既有 evaluate。代际、encoder、cell roster 和输出域检查仍由原消费者执行。

对选中行动，以整数累计实际 `trunc0(N/S)` 与原目标的平方误差。loss 回执绑定 proposal、原行、每次真实返回的 action digest 以及两个 u128 loss。`strictly_improves_provided_rows()` 只比较这两个有限样本整数值；false 是明确的非改善结果。测试中的 batch 都经现有 `SharedEncoderOwnerV1` 生成，driver 明确命名为 `SyntheticIdentity`，没有生产默认 provider。

## 本轮实际证据

在 ROG Linux x86_64、Rust 1.96.0、just 1.58.0 的独立工作目录执行：

```text
just test -p codex-hepta-neuron -p codex-hepta-intelligence --success-output immediate
```

原回执为 [full_tests_v1/RESULT.json](full_tests_v1/RESULT.json)，原日志为 [stderr.txt](full_tests_v1/stderr.txt)。结果为 **524/524 通过、0 skipped**，其中新增 **7 项**。harness 用时 **9.731 秒**，包含编译与启动的脚本用时 **33.10979513499478 秒**。本轮是一次新执行；未使用旧测试回执冒充。

| 实际覆盖 | 观察与作用 |
|---|---|
| 相同 Gram/RHS、相同 sample ID 集的两组原行 | 父 weight_raw=1、候选=2、ΔQ=`−351843720888320`；A 的真实 loss **2→0**，B **22→24**。两者完整 rows/statistics/proposal 摘要不同。 |
| signed 区间与整数最优 | **245 个 fixture × 各 5 个可行整数**，以直接原样本分子平方作独立 oracle，覆盖负数除法和非整除 Q32 边界。没有把优化器自己的 ΔQ 算式复制为唯一 oracle。 |
| 无信号、零步、强制非改善、空交集 | 四种结果分别断言，无候选时没有构造下一代。 |
| 偏置跨零截断 | 理想最优 bias step=1，但实际 loss **1→1**；真实复验返回不严格改善。 |
| 输出预算与全盒端点 | weight step=1 的全盒差恰 8；实际 candidate.evaluate 在两端返回 **−134217728、134217728**。 |
| 身份和 batch 拒绝 | wrong base/generation、空证据、倒置边界、错行动、非 action 地址、越界 feature、变更原行、重排、旧代 batch 与不同 feature 均保留拒绝路径。 |
| 非零行动索引 | 选择第二个 action 的 RHS 得到 step=3，另一个 action、value、uncertainty 参数未改，所选 action 实际 loss **9→0**。 |
| 最大样本数与宽整数边界 | weight/bias 各 **65,536 行**；分别实算 A=`2^70`/`2^64`、B=`2^95`/`2^92`、step=`2^25`/`2^28`，ΔQ 均为 **−2^120**，候选全盒有效。此项不是所有 65,536 行 batch 的再次实际消费测试。 |

五条原始数值标记已无损提取至 [OBSERVATIONS.json](OBSERVATIONS.json)。大整数以 Python 精确整数解析并写回，没有经过 binary64 JSON 数值重序列化。`verify_evidence.py` 实际核对 10 成员 tested-source ZIP、四份最终源码、原日志/命令回执、精确格式差异及记录中的整数等式；它没有重新编译、执行 Rust、重跑 245 枚举或运行任何 HIA 原生核。

## 格式与审阅分段

测试后依仓库要求运行 `just fix -p codex-hepta-intelligence --lib`，退出 0、源码零改；随后 `just fmt` 和 `git diff --check` 均退出 0，无意外修改路径。遵守 AGENTS 指令，fix/fmt 后未重复测试。已测试源码保存在 [TESTED_SOURCE.zip](full_tests_v1/TESTED_SOURCE.zip)，最终四源在 [FINAL_SOURCE.zip](FINAL_SOURCE.zip)，完整转换保存在 [post_test_format.patch](post_test_format.patch)。`post_test_fix.patch` 为空。Clippy 日志仅保留已有 imbl patch 未使用提示，没有因此更新依赖。

总 source diff 为 **+985/−0**，其中生产模块 386+86 行，测试模块 504 行，lib 显式导出 9 行。根据 AGENTS 对改动大小与可审阅阶段的要求，提供两个依赖顺序明确的补丁：[STAGE_PLAN.json](STAGE_PLAN.json)。第一段 **+679**，包含完整数值接口、必要 helper 与“相同 moments、相反真实损失”端到端回归；第二段 **+306**，仅补其余六项回归，生产字节不变。中间测试文件原字节也保留。**本轮实测对象是完整组合的 pre-format 源码，没有独立执行这两个过滤后的审阅阶段。**

[限定独立审阅](INDEPENDENT_REVIEW.json) 未发现本实现与证据绑定范围内的阻塞问题。审阅者完整读了生产/测试源码及最终格式差异，独立核对所有 ZIP 成员和五条日志数值，没有编译或重跑 Rust。该审阅者同时是先行方法稿作者，因此不能把实现独审描述成第二份独立数学证明。有限 fixtures 也不等于穷举全部合法输入域。

## 仍需上游提供的条件

本实现不处理权威 target 生成、统计 prior 的数值内容、encoder 数值漂移、跨 cell 联合编辑、完整 continuation value、独立泛化评价或任务收益。所谓同数值 feature 的配对必须由实际消费者证明，batch 世代不可凭形状相同重标。

下一层需将“无候选”和“有候选但真实 loss 未改善”诚实接入现有 learning iteration 的保留路径；合格候选仍需真实 compatibility bundle、新 runtime 配置、独立 evaluator/selector、既有 artifact owner 的发布/恢复/撤销语义，以及下一真实任务的新代际消费事实。本轮没有制造这些 owner 材料，也不把局部提供样本的平方损失下降写成 LEARN、七族生产闭合或 RSI 完成。
