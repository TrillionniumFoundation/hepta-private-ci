# 原始 hidden 到类型化词表校正的最小闭环

本补丁在既有 F64 correction consumer 上增加实际特征计算。Neuron 验证传入的完整 FEATURE_CONTRACT 文档摘要，读取该文档绑定的原 basis 身份，验证 8192 字节原始 F64LE basis，并按原始公式计算 supplied F32 hidden → F64 φ。Agentd 新组合 helper 复用已有真实 shard loader，然后调用不透明 produced-features 路径的 forward。参数仍为 B 校正，未冒充 128 维原始 output head。

## 原始数学与字节来源

原始提交为 `9c6a95edc220021af828db888ba555263b9cc29f`。`shared_field_generalization_0bf8_v1/objective.py::features` 的操作顺序是：`float64(hidden) @ basis`；除以每行 `max(1,norm(projected))`；在最前面增加常数 1；最后所有九列分别除以 `sqrt(2)`。保留原始 basis，未从 seed 重新生成，也未修改归一化规则。

`data_model.py::FrozenModel.observe` 原先从固定 Pythia-14M F32 eval / eager backbone 的 `last_hidden_state` 取位置 63 和 127；64 行来自原训练部分，32 行来自原保护部分。`FIT_INPUTS.npz` 不含 hidden。此包只恢复原 OBSERVATIONS 归档的 `train_hidden.npy` 和 `protection_hidden.npy`，连接为 49152 字节 F32LE；未解压 dev/test。精确原源码、成员身份和环境在 `provenance/`，恢复的 raw hidden 在 `cache/`。

旧 FEATURE_CONTRACT 文档字节保持不变，其中 `qualification_scope` 描述的是上一轮仅使用缓存 φ 的资格。新包的 scope、算术版本和追加资格由本包 PROFILE 与 VERIFICATION_PROTOCOL 明确绑定，不能把上一轮描述当成本轮已经执行的证据。

## 产品接口与边界

- Neuron `PftVocabularyFeatureProducerV1::load(document, expected_document, raw_basis)` 从实际文档验证原始字节和固定公式；`produce(hidden: &[f32])` 拒绝非 128 维或非有限输入。
- `PftProducedVocabularyFeaturesV1` 字段私有，没有任意 φ 构造器或反序列化入口。只读 getter 可查看实际计算值及 hidden、basis、feature document、base checkpoint 摘要。
- 原 correction 增加 `forward_produced(base_logits, &features)`。它检查 feature document 和 checkpoint 与 correction pin 一致，再调用既有真实 `base + Bφ` 实现；旧直接 φ 接口保留兼容，不等于已经迁移生产 caller。
- Agentd `load_pft_vocabulary_with_features_v1` 接受原有独立 admission 和授权文件句柄。加载阶段先检查文档 checkpoint，再走原始 shard loader。`forward_hidden` 返回恰好用于本次 logits 的 features，不重复构造另一份 φ。

这关闭的是“调用者任意提供 φ”的新组合接口缺口，条件是调用者使用新接口。它不证明 supplied hidden 来自真实在线 tokenizer/backbone，也不证明 supplied base logits 与该 hidden 出于同一次模型执行。未构造或发布 CURRENT registry，未签名、激活 actor、改变线上路由，未增加依赖。

## 固定资格，执行前须 Git 冻结和单独 GO

先编译后执行一次 96 行缓存资格；编译本身不运行资格。固定 φ 最大绝对误差为 `1e-12`，最终 4829184 个 logits 最大绝对误差仍为 `1e-8`。完整 logits 基准是上一轮 v1 已留证的 NumPy 输出，摘要 `63ba3cad8d1ac8e897a447559417dd8ab6908287d8038832c1fc92d2eaef6df6`。另按原操作顺序重算 NumPy φ 并与原 φ 缓存对照；没有新的 backbone 调用或独立样本。

旧 16 个拒绝案例源字节保持不变。新增 19 项只检查 producer 文档、basis、hidden、有限算术和跨绑定边界；增加的三个固定 hidden fixture 分别覆盖零、norm 小于 1、norm 大于 1，使用同一原 basis。这些 fixture 不计入数据样本。所有容差和 fixture 在观察新增数值结果之前固定。

真实四 crate 构建切片包含 hepta-types、hepta-learning-artifacts、hepta-infer-core、hepta-neuron，以及按原路径编译的两个真实 Agentd helper。它不是完整 Agentd actor 构建；没有 mock loader。实际 Rust 编译器、flags、所有源摘要、二进制摘要和编译成本单独留证。本机已有 stable Rust 1.100.0；仓库声明的 Rust 1.96 尚未另行资格，不能混称。

`build_slice.py` 在显式 `--allow-reviewed-draft` 下可编译已审阅、摘要锁定的冻结前草案；此选项仅用于构建。数值入口 `run_fixed_qualification.py` 要求准确 Git commit 和干净工作树，重新验证所有源字节与构建收据，以及唯一二进制的身份后才运行。资源为 CPUQuota 200%、MemoryMax 1 GiB，BLAS 为 1，H 外层超时 300 秒，子资格超时 240 秒。任何失败保留原始输出与外层费用，不重跑或调整阈值。

所有产品变更只写在本任务独立 patch tree。交付时由根审阅 additive patch 后应用、冻结并更新研究分支；此代理不更新 Git ref。
