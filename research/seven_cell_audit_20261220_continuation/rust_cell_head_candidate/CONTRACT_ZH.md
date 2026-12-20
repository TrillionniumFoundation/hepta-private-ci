# A1：真实 Rust Q24 CellHeadV1 参数候选

本切片把外部提出的最终 Q24 action 权重，变成由原 `CellHeadV1::new` 验证的不可变候选。它不拟合数据、不判断改进、不实现 `CellUpdatePortV1`、不采纳或发布模型，也没有接通 Rust Agentd。保留这些边界后，下一切片才可把本结果和真实数据、预算、来源及独立评价连到原更新端口。

## 固定接口与许可范围

原类型来自固定 main `9b849ab60cb26677831b3fcac409317093e9585e` 的 `hepta-types`、`hepta-neuron` 和 `hepta-infer-core`。`cell_head.rs` 的 Git blob 为 `43e2259fd71a000c953cad69b85f024e506de1e3`，与已审 HIA product `e20ab931d1ebe5c4facf218a1e08df998b90c58c` 相同。这里构建 main 默认特性，不声称编译或修改 HIA product 分支。

| 项目 | 固定规则 |
|---|---|
| 模型 | 输入宽度 1–64，action 宽度 1–16；后接原 value、uncertainty 两行 |
| 可训练集合 | 1–256 个互不重复的 `(action, feature)`，按调用者顺序绑定 |
| 参数标识 | `head.action-weight.r{action}.c{feature}`，十进制无前导零 |
| 数值 | 最终有符号 Q24 `i64`，区间 `[-8×2^24, 8×2^24]`；拒绝越界，不截断、量化或裁剪 |
| 冻结部分 | cell id、encoder digest、全部 bias、value/uncertainty 权重、abstain threshold、所有未许可 action 权重 |
| generation | 仅至少一项实际权重不同才用真实 `Generation::next()`；溢出拒绝 |
| NoUpdate | 所有许可值均相同则保留原 generation/pins，不生成新 head/payload，最大 generation 也可返回 NoUpdate |

`action_mask_digest_v1` 按原 `propose_cell_update` 的 `hepta.cell.trainable-mask.v1` 域和逐项 u32 大端长度绑定实际 StableId 序列；不排序。它验证唯一性和全局坐标上限，候选构造再验证坐标属于源 head。`changed_parameters` 只记录逐项比较确实改变的坐标，保持原 mask 顺序，不把未改变的许可项报作变化。源 payload 只借用，源 head 的参数由原 API 读取；新结果的 head、payload、pins 和变化集合均由私有字段只读暴露。

## Payload codec v1

所有整数为大端；Q24 使用 `i64::to_be_bytes` 的二进制补码。依次为：8 字节 ASCII `HEPTACH1`、u16 版本 `1`、u16 cell-id 字节数、原 StableId UTF-8、u64 generation、32 字节 encoder digest、32 字节原 canonical head digest、u16 input width、u16 action width、u32 weights 数、全部行优先 i64 weights、u16 bias 数、全部 i64 bias、i64 abstain threshold。最大 payload 16,384 字节，id 1–128 字节。宽度和计数在分配前检查；不接受尾字节、其他版本或其他参数形状。

调用者必须提供独立保存的非零 source payload pin，解码器先核 `Digest32::of_bytes(payload)`，再解析并调用真实 `CellHeadV1::new`。不能把“当前输入自己算出的 pin”当作外部来源授权；本 API 只验证调用者指定的字节身份。候选 head 语义 digest 调用原 `canonical_cell_head_digest_v1`，候选 artifact digest 则为规范 payload 的 SHA-256。两者有不同域和字段顺序，明确分别保留，不冒充 Bundle digest。候选 payload 中不嵌入训练 lineage；`HeadCandidateV1` 包装同时绑定源 payload/head pin、mask pin 和变化集合。以后持久化/更新端口仍须保存这份来源关联。合法参数不保证所有输入的 `evaluate` 都满足输出范围；仍须真实前向与独立 EVAL，不继承任何旧资格。

## 成本与错误

`construct_action_candidate_v1` 是纯构造接口。调用端需要成本时使用 `measure_action_candidate_v1`，其显式 `ConstructionAttemptV1` 保存请求 pins、结果和 `Instant` 实测构造耗时，覆盖 Candidate、NoUpdate、拒绝三类。耗时不进入模型身份，不充当训练步数、峰值内存或 native 时间，也不据此伪造满足 `CellUpdateCandidateV1.executed_steps > 0` 的更新。失败保留原错误；没有“保证返回候选”的降级路径。

## 真实源码验收计划

`prepare_harness.py` 逐个核 Git blob 和 SHA-256，复制三 crate 全部 `.rs` 与原 Cargo manifest；不改函数、类型、构造器或类型别名。隔离 workspace 仅提供继承元数据和已缓存第三方依赖的固定版本，正式运行前另封存 Cargo.lock。它与产品完整 workspace/Cargo.lock 不同，因此测试只证明这三个真实库在该锁定依赖配置下的 A1 行为，不代表整个仓库构建通过。所有 174 个输入文件的 pins 在 `product_sources.json`；依赖自身 tests/bin 不在本轮执行范围。

九项确定性功能检验预先固定：规范 payload/真实类型往返；真实变化集合与源对象完整不变；无更新及 generation 溢出分支；有序 mask 与重复项；外部 pin 和重算 pin 后的语义篡改拒绝；所有 payload 截断、尾字节/未知版本/长度上限；禁止坐标和数值范围；64×16 模型及 256 项 mask 边界；真实 `SharedEncoderOwnerV1`/`CellHeadV1.evaluate` 中 action 改变而 value/uncertainty/abstain 不变，旧 generation batch 被拒绝。IdentityEncoder 是显式测试 driver，复用真实 owner/batch 类型，没有替换产品类型。

源先独立审阅和发布，再冻结后执行 `just test`。固定数值夹具不属于科学新数据、拟合或资格评价；无 HIA native 调用。运行应保留 build/test 退出码、完整日志、Cargo.lock、源前后 pins、实际 wall/CPU 和 NoUpdate attempt 输出；任何编译失败如实保留，不临时用假的类型替代。`just fmt` 只格式化新研究 crate，原产品快照不改写。
