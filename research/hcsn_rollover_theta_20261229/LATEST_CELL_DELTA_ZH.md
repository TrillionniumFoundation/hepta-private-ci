# 当前主干 Cell 集成增量

本文件补充固定快照 `26b5b860643ba82f8ce475b364257d4a92e355b2` 的 HCSN 审计。审计期间主干合入 [caa241095262e045e09579f432bddcd15f311e22](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/caa241095262e045e09579f432bddcd15f311e22)，并保留本轮 HX、theta-memory 和长期 renewal 数值修复。以下依据该提交的源码变更清单、集成说明、数学说明及执行回执；本 HCSN 任务没有再次运行其中的 Rust 测试。

## 已进入当前 main 的具体能力

25 份 neuron 源文件完成 typed/mixed Cell 迁移。sealed `CellKernelV1` / `CellCheckpointV1` 使 `K::Checkpoint` 贯穿定义、编码请求、状态、准入、proposal、owner 和 replay；默认配置继续使用 Sparse。七族、11 roles、17 个允许绑定进入运行身份，Communication 明确所属 family。TemporalTrace V1 以及冻结分区的 Sparse/Temporal 混合分派已进入主干。

持久执行保留 CJ03 的 lock、独立 witness、reservation、队列成本、pending admission、CAS、poison、丢失确认恢复与 tail repair 次序。提交前用同一纯 `validate_commit` 重算并比较完整 checkpoint，冷恢复不重新调用模型。错误 checkpoint 类型被拒绝，已有分区重开时不能更换 kernel。

该提交的实际回执报告 `just test -p codex-hepta-neuron --locked --retries 0` 为 **348 通过、0 失败、0 跳过**；Agentd、infer-worker-host、intelligence 的全部 target 编译 exit 0。fix/fmt exit 0，24 文件字节不变，另一个文件仅函数签名换行。这是其本次测试来源的执行记录，不能与其他旧树的 472 项相加成同一树的 820 项通过。

## 对本 HCSN 结论的更新

1. 当前 main 已有类型化角色和异质 kernel 的持久执行基础。固定旧快照中“主 Cell 路径仍全为 Sparse”的描述保留其历史范围，不继续作为当前主干的完整结论。
2. 这次迁移没有移入专用 MEM owner、split/CJ04/profile、decision-input 或 Agentd typed 策略接线。`propose_cell_update`、`RuntimeBindingV2` 和部分历史读取接口仍有 Sparse 合同。执行泛型化与学习、后继采用、实际宿主安装的泛型化分别验收。
3. 17 个允许绑定表示可执行身份组合，未自动产生 17 种专属学习算法。当前大事件 HCSN stem 的完整宽度、自然模态 encoder/decoder、普通 Agentd provider 和独立任务质量仍需各自接入与测试。
4. 本轮 HX 连续流的实数收缩界，不会自动转移给新的整数 TemporalTrace。应按每个 kernel 的真实舍入规则建立机器数值误差界。

## 与 theta 连续记忆直接相关的数值边界

TemporalTrace V1 的实际整数步是

\[
x_{n+1}=\operatorname{trunc}_0\frac{\tau x_n+\Delta t\,d_n}{\tau+\Delta t}.
\]

它保持合法输入的区间，但量化后未必严格收缩。新增说明给出合法反例：`tau=86,400,000,000` 微秒、`dt=1` 微秒、初值 0、drive=`2^24` 时，V1 每步都向零截断为 0，出现宏观停滞。因而“连续模型稳定”与“整数实现正确表达所需时间尺度”是两项条件。

同提交给出了后续 V2 的高精度内部状态设计与误差推导；该提交尚未交付 V2 代码和实际执行。其全域小误差结论还区分整数舍入与隐式 Euler 相对连续 ODE 的离散误差。HCSN 的正谱模式若接入这一接口，必须另外固定模式速率、内部位宽、时间单位和输出投影，不把模式数或正性直接当作原生长期精度通过。

## 固定来源

| 文件 | Git blob |
|---|---|
| `research/cell_system_review_20261229/SEVEN_CELLS.md` | `2fb57e5a226d1d2d9c1598391b632007a327a960` |
| `typed_integration/CANDIDATE.md` | `59b3ac38366ec732d0d27748dd9f1c5732a26c03` |
| `typed_integration/ARGUMENTS.md` | `4984b1c00fcd52d642bebedf990da4629624617e` |
| `typed_integration/TEST_RESULT.json` | `a668b6a01d71142e0f77bb698eddfe2e4985418e` |

原文：[集成说明](../cell_system_review_20261229/typed_integration/CANDIDATE.md)、[兼容与数值推导](../cell_system_review_20261229/typed_integration/ARGUMENTS.md)、[执行回执](../cell_system_review_20261229/typed_integration/TEST_RESULT.json)。
