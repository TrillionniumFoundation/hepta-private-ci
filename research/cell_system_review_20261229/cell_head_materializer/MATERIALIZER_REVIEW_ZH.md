# 单 Cell head 的不可变参数候选

## 本轮闭合的边界

本轮在固定基线 `e3a50300889b060d951a11b6919aeb951e90e157` 上增加纯函数 `materialize_cell_head_candidate_v1`。它把调用方显式声明的参数坐标与现有 `ParameterDeltaV2` 结合，构造能交给既有 `CellHeadV1::evaluate` 的下一代不可变 head。它不修改借入的基 head，不发布 artifact，不改变 live owner，不实现 `CellUpdatePortV1`，也不签发准入或采用许可。

新实现位于 `hepta-intelligence`，复用该 crate 已有的 neuron、plasticity、types 依赖。本轮不修改 Cargo、权限、工作流或历史证据。`CellHeadV1` 新增的 `canonical_bytes` 只公开其已有摘要的精确原像，原字段编码规则没有改变。完整 Rust diff 为 762 个增删行，核心新增生产模块 219 行；文件身份和完整差异见 `SOURCE_MANIFEST.json`、`IMPLEMENTATION.patch`。

## 先核对的真实类型

以下链接均固定到本轮基线，而非可漂移的默认分支。

| 类型或边界 | 现有语义 | 本轮处理 |
| --- | --- | --- |
| [FixedQ32](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e3a50300889b060d951a11b6919aeb951e90e157/codex-rs/hepta-types/src/fixed.rs) | 有符号 `i64 / 2^32`；兼容算术并非默认 nearest-even | 只接受无需舍入的精确增量 |
| [ParameterDeltaV2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e3a50300889b060d951a11b6919aeb951e90e157/codex-rs/hepta-plasticity/src/types.rs) 与 [V2 验证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e3a50300889b060d951a11b6919aeb951e90e157/codex-rs/hepta-plasticity/src/parameter_v2.rs) | layer ID、全局 parameter ID、增量、增量上下界、证据摘要 | 原六字段全部进入请求摘要；保留增量范围和非零约束 |
| [CellHeadV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e3a50300889b060d951a11b6919aeb951e90e157/codex-rs/hepta-neuron/src/cell_head.rs) | Q24、独立权重及偏置、行主序、每项在 `±8·2^24` 内；action 行后为 value、uncertainty | 显式类型地址，最终仍通过原构造器的完整检查 |
| [HeadLearningContractV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e3a50300889b060d951a11b6919aeb951e90e157/codex-rs/hepta-neuron/src/head_learning_contract.rs) | action IDs、目标及 encoder 等语义绑定 | 不把其角色语义伪装为现成参数 ID 地址表 |
| [CellPopulationRunV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e3a50300889b060d951a11b6919aeb951e90e157/codex-rs/hepta-neuron/src/cell_population.rs) | 完整 host-selected 定义表、见证 journal、原 owner 执行链 | 保留原采用边界，未将数值候选直接装入 owner |

在完整 `codex-rs` 上执行了有关类型、地址、canonical 和权重的文字搜索，共返回 109 行命中，并审读相关实现；原结果保留于 `layout_search.txt`。这是具体搜索和审读覆盖，不推论所有可能命名下均不存在地址或 codec。

## 精确数值与身份合同

设增量的 Q32 原始整数为 `r`，基参数的 Q24 原始整数为 `w`。只有 `r % 256 == 0` 时，`d = r / 256` 才是同一实数增量的精确 Q24 表示：`r / 2^32 = d / 2^24`。非整除的正负增量均拒绝，不隐式选择 nearest-even、toward-zero 或其他舍入。

新原始参数为 `w + d`。实现使用 `i128::checked_add`，再检查到 `i64` 的转换，最后由现有 head 构造器拒绝超出 `±134217728` 的参数。增量的 `lower_bound` 和 `upper_bound` 只与 Q32 增量比较，不作为新权重的裁剪区间。结果没有饱和或夹紧。

调用方必须提供预期基 head digest，以及基 `Generation::next()` 对应的唯一下一代。基 head 的私有不可变字段已由原构造器与摘要绑定；最大代际无法回绕。权重和偏置先复制到新向量中，任一拒绝只丢弃局部候选，基 head 的规范字节保持原样。

地址区分 `Weight { row, feature }` 与 `Bias { row }`，行区分 `Action(index)`、`Value`、`Uncertainty`。action index 必须严格小于 action width，feature index 必须严格小于 input width。无效 action index 不能借用 value 行的位置。参数 ID 在所有 layer 间全局唯一，不同 ID 也不能指向同一地址。

规范顺序为所有权重在先、偏置在后；其内先 action 行的索引顺序，再 value、uncertainty，权重再按 feature 顺序。输入排列不改变合法请求的结果或摘要。空更新和超出基 head 参数总数的更新均拒绝；本入口构造非空更新候选，不取代既有 NoChange 分支。

请求摘要的域为 `hepta.intelligence.cell-head-candidate.v1`，依次绑定完整基 head canonical bytes 的长度与内容、预期基 digest、下一代、条目数，再按规范顺序绑定每个类型地址及原始 delta 的全部六字段。ID 使用长度加原字节，整数使用固定宽度 big-endian，证据摘要保留原 32 字节。证据非零不等于来源已认证。

结果保留私有的基摘要、请求摘要和已验证的新 head，只提供只读访问。新 head digest 是输出内容身份。encoder digest、cell ID、shape、abstain threshold 保持基值；只有所选参数和 generation 改变。

## 本轮实际验证

本轮在独立 ROG 工作目录使用 Rust `1.96.0`、`just 1.58.0` 执行 `just test -p codex-hepta-neuron -p codex-hepta-intelligence`，实际为 **503 tests run: 503 passed, 0 skipped**。这是两个受影响 crate 的本轮完整选择，不是全 workspace 测试。整个命令含编译约 39.230 秒，不据此声称速度提升。精确测试源码、命令、环境、原日志和退出码保留于 `full_tests_v1/TESTED_SOURCE.zip`、`full_tests_v1/RESULT.json` 及原始 stdout/stderr。

新增 8 个候选回归和 1 个原 canonical 格式回归，覆盖正负精确更新、全部语义行和权重/偏置坐标、全部原 delta 字段及地址的摘要绑定、输入排列、错误基摘要和代际、代际耗尽、重复全局 ID、重复地址、空/过多条目、越 shape 坐标、正负非整除、零增量、空证据、反向或不满足的增量边界、`i64` 极值、参数范围及其端点、合法增量导致的新参数越界，以及基 head 对象和规范字节不变。

新 head 也实际经过既有 `evaluate`：旧 generation 的共享特征批次被拒绝，显式新 generation 批次成功消费。这里使用明确的测试 identity encoder 和合成输入。旧 action/value 为 `Q24/2`、`Q24/4`，更新后为 `5·Q24/8`、`0`；这是预定数值行为验证，不是学习收益。`ASSERTION_EVIDENCE.json` 将数值标为由实际通过的断言验证，没有伪称 stdout 逐项打印了这些值。

独立 Python 编码脚本和 `.bin` 文件是固定格式的**期望参考**，不是 Rust 实际导出的模型。Rust 回归实际生成 head/request 摘要并与独立期望核对。原 head fixture 的 247 字节 SHA256 保持 `8d3ba669c568bb8d9588a13b48d4cb6182514d56e4d1490010b36e7f4e0818be`。

按 AGENTS 要求，测试后执行限定 `just fix -p codex-hepta-neuron -p codex-hepta-intelligence --lib`，退出码 0，源码无变化；日志保留原 `cell_temporal_split_fault_tests.rs` 的两项既存 Clippy 警告。随后 `just fmt` 退出码 0，`git diff --check` 退出码 0。四文件包括全部生产代码与已测试字节完全相同，仅候选测试的布局/导入排版发生变化，完整差异保留于 `post_test_format.patch`；按仓库指令不在 fix/fmt 后重跑测试。

## 仍未闭合的生产接口

1. **权威地址与语义。** 本函数接受显式声明，不认证 ID→地址、action IDs、目标单位或学习合同。生产方必须把真实所选 artifact、head、学习合同和地址表绑定，随后按已有 mutation policy、norm profile、窗口、dataset、预算和独立评价门处理。
2. **持久化 decoder / owner artifact。** 本轮公开已有 head digest 原像，没有新增原像 decoder，也没有将其认作 NativeModelArtifact。现有 [population CLI loader](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e3a50300889b060d951a11b6919aeb951e90e157/codex-rs/hepta-neuron/src/bin/hepta-cell-population/models.rs) 从独立 JSON 字段重建 head，固定 identity encoder，使用 population 共用 generation；它不能作为任意单 head canonical bytes 的无损 loader。构造器→数值评价已经核验，通用 bytes→持久化 artifact→owner load 仍需真实格式和引用合同。
3. **完整 bundle 与共享代际。** 现有 `evaluate` 要求 head generation 等于 `SharedFeatureBatchV1` generation。单 Cell 候选升到 `g+1`，不能直接混入仍为 `g` 的其他 head 使用同一批次。本轮保留该门；真实采用需要 owner 整组代际合同，或有版本控制的 encoder/head 独立代际合同，不能靠测试中构造新批次冒称生产热更新。
4. **输出有效性与收益。** 参数形状、幅值合法不保证所有未来输入的输出均在范围内，也不保证 uncertainty 非负或任务质量提升；既有评价时拒绝仍有效。独立 holdout、选择/采用、下一普通请求实际消费新 bundle，以及通用 CellUpdatePort/provider 接线仍未由本候选构造器实现。

本轮闭合的是实际 head 布局上、精确量化且身份绑定的不可变候选构造及已有数值消费者验证。它是后续真实更新链的一块实现，不能等同七族全部生产集成、LEARN 闭环或 RSI 完成。
