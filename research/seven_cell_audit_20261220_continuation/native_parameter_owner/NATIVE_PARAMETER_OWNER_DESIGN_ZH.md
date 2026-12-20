# 固定 HIA 库下 λ/ω 参数候选的最小 owner 接线方案

日期：2026-12-20。方案依据续研工作树的 Python 研究 owner；不把这些能力归入固定 main。设计阶段未生成新标签、未运行 native、未修改旧冻结源。

## 1. 可行性与分阶段目标

可行。当前 `NativeTemporalRuntime.step` 已把 `(L,O,U0,U1)` 作为每个旋转衰减块的输入，系数不必编入 `.so`。因此可用同一个固定 HIA 库，新增不可变 Q8 参数工件，复用 `CellOwner.adopt`、原 SQLite 事务、已有请求版本固定与冷恢复。

实施分三段，每段独立审阅和发布，所有新 fixture/标签执行都在主审发布并固定源码后进行：

1. **参数工件/codec 与新 component。** 定义真实参数、依赖和 lineage；只复用旧 HIA 前向。新增静态可审测试源，不运行数据夹具。旧 frozen component/runtime 不改。
2. **population 原子采纳接线。** 新 kernel/trainable 路由，显式工件类型分派；同事务核验训练观察 exact set，复用原 current/history/checkpoint 写入。旧 `hia_rot2_be` 始终 frozen。
3. **独立 EVAL 与功能闭环。** 预定接受、HOLD、NoUpdate 三种功能夹具，分 prepare→外部 pin→EVAL→真实 owner admit/HOLD→旧/新 timed request→cold/replay。先发布源码/协议，再开数据；完整保留失败与拒绝。

第一版固定一个二坐标块、两个共享参数 L/O。多个块共享参数需后续显式 block 映射及共同评价。本切片证明参数工件可被真实请求使用，不宣称自 rollout 学习、预测收益、Rust Agentd 激活或七职责共同学习。

## 2. 当前三处实际类型阻断

| 源码 | 现状 | 所需变化 |
|---|---|---|
| `population.py:93` | `hia_rot2_be` 必须 frozen | 增加不同的参数化 kernel 名与 `coefficients_q8` 范围；保留原判断 |
| `population_owner.py:104–115` | NativeTemporal 返回 `bundle=None` | 新 exact component 分支返回真实参数工件 |
| `population_owner.py:237–251` | 采纳强制解析 `Bundle` | 对新类型作明确分派；不虚构 base/heads/encoder/tokenizer 字段 |

`Bundle` 是原生 `CellCompatibilityBundleV1` 的准确编码，不能为两项系数填占位内容。`population_session.py` 主要比较 retained record、`.record()`、identity 和 execution binding，因此可复用，不必重写 session 或另建 owner。

## 3. 参数工件及身份

新增 exact type `NativeTemporalParameters`，独立 schema/canonical codec，严格拒绝未知字段、错误数值和类型。包括：

- 实际参数 `lambda_q8` / `omega_q8`，固定单块共享布局。
- 实际库 SHA256、HIA ABI、量化/驱动/时间编码与状态语义，以及 `max_gap_us` / `time_unit_us`。
- artifact id、generation；训练候选的直接 source artifact/identity、dataset/observation-manifest、update-rule 和独立 evaluation-profile 摘要。

episode、clock identity、origin 和 hidden state 是运行绑定，不是可训练参数。新 component 的 identity 必须检查实际执行系数、实际库和配置与工件一致，不能让可修改属性脱离声明的摘要。

现有 `ComponentIdentity.bundle_digest` 可以继续作为兼容身份槽：当前 frozen NativeTemporal 本就用它承载 `{ABI,coefficients}` 摘要，没有构造 `Bundle`。新 implementation/schema 必须明确新真实类型，不能声称 Rust Bundle 兼容。

研究 owner 当前名为 `bundle` 的 JSON 槽可保留，但新记录必须带专属 schema，经 exact type 解析。旧 Bundle 的字节格式和解析分支保持原样。改公共 wire 名称或原生 owner 要另起版本迁移，不能混入本切片。

完整观察清单留在独立、大小受限的不可变 manifest；参数工件只保存其摘要。采纳时验证清单；冷推理只要求参数和固定依赖，不重新访问训练标签。

## 4. 更新、状态与时间边界

新 successor validator 必须核查：

1. 当前直接 source artifact/identity，generation 恰为 source+1；不得接受过期 source。
2. 只有 L/O 改变；库/ABI/布局/维度/时间与驱动编码/state schema 均固定。
3. 严格 Q8 整数：L∈[64,512]、O∈[-768,768]；拒绝 bool、float 和不明的隐式投影。
4. 至少一项系数字节变化。D=0 或量化/裁剪后不变，记录 NoUpdate，不通过更换 artifact id 伪造参数进步。
5. update rule/evaluation profile 与初始化计划一致；独立 EVAL 评价实际 Q8 候选，不只看连续解。
6. 原 `TimeContract` 和 retained execution binding 不改变；旧 request partition 不能直接 transition。

新参数化 component 采用新 implementation/state schema，复用旧 NativeTemporal 前向方法；旧 `NativeTemporalComponent`、runtime 和 `.so` 不重编译、不改变行为。单块版本低于旧 component 的 255 块上限，更不能用 runtime ABI 的 512 块上限放宽 owner 合同。

`CellOwner._transition` 已在同一事务内做 population 检查、current/history/checkpoint 写入，并在 adopt 时初始化新状态。继续使用显式 reset，不能因形状一致复制旧 hidden state。采纳改变训练 partition 和 logical current；已有 request 仍持旧参数和状态，新 request 从自己的 origin/初态开始。初版使用新的明确计划和数据库，不静默迁移旧 frozen 工件。

## 5. 训练观察 exact set

当前 population 采纳会消费 source identity/epoch 下**全部未用 committed observations**。新辨识器上限 512 行，不能只拟合子集却把其余观察也标为 consumed。

新参数 validator 必须在原采纳事务中要求：dataset manifest 的 owner observation references 与实际可消费集合完全相等，逐条绑定 partition/request、原 payload 和 receipt digest。数量、epoch 或集合变化则拒绝。复用原 `population_consumed` 写入，不能在事务外先消费。

第一版一个块使一个 committed event 对应一个辨识观察。多块扩展要明确一对多关系和计数单位。当前 event 保留的是 drive；辨识所需完整外部状态 `(h,z)` 是独立监督观察，需绑定来源、可用时刻和 drive manifest，不能冒称原 owner 输出就是外部真值。只有模型自生成 rollout 而没有独立全状态观察，不满足这一解析辨识合同。

EVAL 使用独立评价上下文，不向正在等待采纳的训练 owner 追加观察。并发新观察导致 exact set 改变时，应拒绝过期候选并重新冻结前沿，不放宽校验。

## 6. 四阶段验收和拒绝分支

| 阶段 | 实际动作 | 必留证据 |
|---|---|---|
| prepare | 固定 source、训练观察/外部状态 manifest 和参数候选；打开旧 request；封存 index | 原数据、身份、Q8 投影、观察 exact set、所有成本 |
| EVAL | 外部固定 index 后，实际 native 执行 source 和候选，按已冻结规则评价 | 真输出、评价标签来源/clock、误差、native 调用、明确接受或拒绝 |
| admit/HOLD | 固定 EVAL 后构造精确 Qualification，实际调用原 `CellOwner.adopt`，保留拒绝 | 接受才前进 epoch 并消费原集合；HOLD 时 state/history/current/unused 不丢 |
| cold/replay | 新进程按 retained session 加载历史参数和同一库，继续旧/新序列，再重复 step id | 旧参数/原 clock/原 state；新请求当前参数；完整 replay receipt 相等且 native counter 不增 |

接受/HOLD 是预定独立功能夹具，不从研究确认中挑案例。范围合法但 EVAL 不合格的候选用于完整 HOLD；D=0/量化无变化用于单独 NoUpdate。不能手填“通过” qualification，也不能因解析 LS 的训练目标下降就免去 EVAL。

应检查错库/ABI/参数文件/时间绑定拒绝、父参数不变、迟到与缺失事件原规则，以及 pending intent 不自动重跑。当前 runtime 没有持久 native readback store，所以调用后但 owner commit 前死亡仍可能 pending；不能把已提交后冷恢复宣传成所有崩溃点恰好一次执行。

成本分列 host 辨识/精确算术、量化、native f0 调用/块步/native_ns、component host、owner IO、阶段 wall/CPU。回执重放不算新 forward；host 生成参数不等于 HIA 执行梯度更新。

## 7. 文件边界

第一阶段新增 `scripts/hepta_cells/native_temporal_parameters.py`、`parameterized_native_temporal.py` 和专属测试源；不改既有脚本。第二阶段最小修改 `population.py`、`population_owner.py`、`population_timed.py`，如必要增加一个显式 typed-artifact helper。`bundle.py`、旧 native component/runtime、`lifecycle.py` 首选不改行为。第三阶段在独立 continuation 目录写冻结协议和分阶段 harness/checker，root 统一发布后执行。

每个逻辑模块控制在 500 行以下，分段总改动小于 800 行。旧 macro111、owner104 和其他 frozen/source/result 目录完全不写。

## 8. 源码依据与能力范围

主要依据：`native_temporal_runtime.py`、`native_temporal_component.py`、`population.py`、`population_owner.py`、`bundle.py`、`population_session.py`、`population_timed.py`、`lifecycle.py:614–739`、`stem_contract.py:48–104`。数学合同来自 `research/seven_cell_audit_20261220_continuation/hia_temporal_learning/MATH_CONTRACT_ZH.md`；其未舍入 BE Jacobian/adjoint 不等于整数转移可微或训练必然改善。

可关闭的接口缺口是：真实参数候选可在固定 native 前向下，由现有 Python 研究 owner 评价/采纳或 HOLD，并被版本固定的请求使用。可识别性、独立误差改善、部分可观测训练、learned drive、跨任务收益和改进器进步仍分别需要证据。
