# CellHead canonical 解码与实际候选消费

本增量闭合了一个具体的参数候选消费缺口：现有 materializer 产生的 canonical bytes 现在可经外部预期摘要绑定的严格 decoder 恢复成不可变 `CellHeadV1`，再交给原 `evaluate`。固定开发基线为 `db82b5af77c018c494a44560387b2a820bea6e40`。两个相关 crate 的修正后完整测试实际通过 **510/510，0 skipped**；首次错误期望及其精确源码、失败记录一并保留。执行事实见 [RESULT.json](full_tests_v2/RESULT.json)、[OBSERVATIONS.json](OBSERVATIONS.json) 和 [EVIDENCE_VALIDATION.json](EVIDENCE_VALIDATION.json)。

## 实现及权限边界

新增公开函数 `decode_cell_head_canonical_v1(bytes, expected_head_digest)` 和有类型的 `CellHeadDecodeErrorV1`，实现位于独立私有模块，crate 根仅显式导出这两个入口。原 [`CellHeadV1` 编码/构造器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db82b5af77c018c494a44560387b2a820bea6e40/codex-rs/hepta-neuron/src/cell_head.rs) 与 [`materializer`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db82b5af77c018c494a44560387b2a820bea6e40/codex-rs/hepta-intelligence/src/cell_head_candidate.rs) 不改。

检查顺序为：输入总长上限 → 非零外部摘要与实际内容一致 → V1 domain → ID 长度/generation/encoder 字段 → 有界 shape 与 checked 乘加 → 权重及 bias 精确声明长度和完整输入范围 → 无尾随字节 → StableId 与参数构造 → 原 `CellHeadV1::new` 验证 → 重新编码与输入逐字节相等。

全部长度、shape 乘加及完整输入范围通过后才分配 ID 和参数向量。数值仍为原有 signed i64 Q24；没有浮点、舍入、裁剪、默认值或版本猜测。返回对象拥有数值，调用方改写原字节不会改变 head。原 constructor 的非零 encoder、参数/threshold 范围、维度和内容摘要验证，以及 evaluate 的输出/generation 检查继续生效。

调用方提供的摘要只是内容 pin，不证明授权来源、artifact 发布、当前性、独立 selection 或 state owner 采用。API 不读文件，不创建 native model artifact，不切换 live weights，不修改 owner/profile/budget/runtime 配置。

## Wire 格式及长度上限

整数均沿用 big-endian 定长编码；head digest 不包含在自身 canonical preimage 中。

| 顺序 | 字段 | 当前约束 |
| --- | --- | --- |
| 1 | `hepta.neuron.cell-head.v1` | 精确 25 字节 |
| 2 | ID 长度 u64 和 ID bytes | 1–128 字节，保持原 StableId V1 语法 |
| 3 | generation u64 | 非零，保留合法 u64 最大值 |
| 4 | encoder digest | 原始 32 字节，constructor 要求非零 |
| 5 | input/action width | 分别 1–4096、1–16 |
| 6 | threshold i64 | 原 Q24 范围 `[0, 8·2^24]` |
| 7 | weights count 和 i64 数组 | 恰为 `(action_width+2)×input_width`，保留原总参数上限 |
| 8 | bias count 和 i64 数组 | 恰为 `action_width+2` |

设 ID 长度 n、输入宽度 d、输出行数 r=action_width+2，总长为 `113+n+8·r·(d+1)`。合法最大值为 **590,209 字节**，对应 n=128、d=4096、r=18。生产常量直接使用 DOMAIN.len() 和既有尺寸常量计算；usize 转换及行数、参数数目、字节数乘加均有失败路径。该上限限制输入字节，不能解释成成功解码的堆内存峰值。

错误结构的测试重新计算与改写字节匹配的 pin，确保真正进入结构校验。六组新增 unit tests 覆盖最小/最大形状、ID 和 generation、正负参数极值、错误外部 pin、所有截断前缀、尾随数据、17 个长度/形状极端声明、非法 ID/版本/generation、零 encoder 和原参数/threshold 越界。原始测试源冻结于每轮 TESTED_SOURCE.zip。

## 实际分配与数值观测

独立 integration-test 可执行文件只替换自己的 allocator，在当前线程计数；输入和 pin 均在测量前构造。实现沿用已有 [allocation probe](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db82b5af77c018c494a44560387b2a820bea6e40/codex-rs/hepta-neuron/tests/plasticity_allocation_probe.rs) 的 System 转发方式，生产 allocator 和库的 unsafe 禁令不变。

201 字节合法 fixture 的全部截断前缀，加 5 个 u64 最大长度/shape 声明和 1 个尾随数据案例，共 **207 个畸形输入，每例 0 次分配、0 个请求字节**。同一探针的合法 decode 得到 18 次分配、累计请求 1,870 字节，确认计数器有效；测试仅要求合法路径有分配，不把这些观测固定为跨工具链 ABI。零分配结论限定于所测结构拒绝路径；完整合法结构中的非法参数值可进入有界分配，不在该结论内。

实际材料化回归先取 candidate bytes、解码、深度比较完整 head，再由 **decoded.evaluate** 执行旧 batch 拒绝和新 batch 评估。原日志记录 cell `cell:materializer`、generation 8、202 字节；head digest 为 `9a6ba16af92d60c1c818b7c33911e8f06b1dc7ad66ea26650e9f164cb251c7fe`。显式 generation-8 batch 的输入 Q24 `[8388608,4194304]` 得到 action `[10485760]`、value `0`、uncertainty `8388608`；generation-7 batch 被原门拒绝。

报告脚本直接解析实际日志中的 202 字节，并对这个所有乘积均精确可除的 fixture 做独立整数计算，输出一致。它不重新执行 Rust，不提供任意输入的新数值定理。该合成回归不代表真实任务质量、自动采用或 population 热更新。

## 真实测试、失败历史和最终源码

实际执行环境为 ROG Linux x86_64、Rust 1.96.0、just 1.58.0。命令为 `just test -p codex-hepta-neuron -p codex-hepta-intelligence --success-output immediate`，遵守仓库要求，没有直接调用 cargo test。

| 记录 | 实际结果 | 源码对应 |
| --- | --- | --- |
| full_tests_v1 | 509 passed、1 failed、0 skipped，退出 100 | 新测试误写最大长度 590207；生产表达式已经正确。nextest 默认 profile 自动重试失败一次，两次失败尝试均在原日志。 |
| MAX_LENGTH_EXPECTATION_CORRECTION.patch | 只把测试期望改为 590209 | 独立审阅发现 domain 实为 25 字节；没有生产逻辑修改。 |
| full_tests_v2 | 510 passed、0 skipped，退出 0；harness 9.330s | 两轮各冻结 7 个文件：5 份改动源码和原 head/encoder、原 materializer。 |
| fix_v1 | scoped just fix 退出 0 | 成功测试源码逐字节未变；原有 temporal tests 两项 Clippy 警告及 imbl patch 警告完整保留。 |
| fmt_v1 | just fmt 与 git diff --check 均退出 0 | 4 文件仅布局/尾逗号变化，lib 未变；完整 patch 已从成功测试 ZIP 独立重建。按仓库规则，没有在 fix/fmt 后重跑 Rust 测试。 |

FINAL_SOURCE.zip 保存最后 5 文件，最终身份由交付 manifest 绑定。作者执行和独审者只读核验的范围分别记载；[独立审阅](INDEPENDENT_REVIEW.json) 没有自称重跑。准备阶段一次只读命令误在 codex-rs 查找 justfile，随后已实际确认仓库根 justfile；该准备失败与修正回执保留在 environment，未执行或伪造 Rust 测试。

本次没有本机 Windows/macOS、Bazel 或生产 state-owner 切换执行。已有 [codex_rust_crate](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db82b5af77c018c494a44560387b2a820bea6e40/defs.bzl) 自动发现 src/**/*.rs 和 tests/*.rs；本增量不改依赖，也不添加 compile-time 文件读取。

## 下一步采用链仍需的真实材料

[owner 路径短审](owner_paths/OWNER_BUNDLE_PATHS_ZH.md) 已固定源码定位现有 LearningArtifactOwnerHost 持久发布、独立 selection、完整 compatibility bundle、state cutover 和 LearningIteration 的 NextUse 合同。head bytes 缺少 decoder 的局部缺口由本次闭合，其余 owner 上游事实不能由 codec 生成。

实际采用仍需完整 successor bundle、共享 encoder/head roster、校准/runtime 配置、真实训练数据与独立评价、已有 writer/selector 授权，以及原 state owner 的 Reset 或经过 qualification 的 Migrate。heads digest 改变不能因 shape 相同就用 Preserve；也不能把 shared batch 的 generation 相等门概括为整个框架必须单一 generation。

本次不新增普通 invocation provider 或 CellUpdatePortV1 的生产实现，不宣称七族已接入生产或 RSI 完成。所有这些限制同时保留在实际结果、owner 审阅和独立复核记录中。
