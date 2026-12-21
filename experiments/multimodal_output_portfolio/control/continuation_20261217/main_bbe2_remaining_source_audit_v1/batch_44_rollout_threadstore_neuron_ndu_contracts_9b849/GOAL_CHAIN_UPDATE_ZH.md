# B44：从当前研究模型到实际产品消费者的接线更新

## 已有联合输出，不应改写成只会生成单模态

本更新继承 B43 已冻结的主目标附录 Git `88000224068844965fc78577c296f2839c7e0ddd` 与六项差异 Git `df6bb0cc0933b3331880ab56d45d506f21677a58`。ROOT 已全文接收并确认当前生成树：初始就有四模态输出，每个叶保有四个 payload IDs，之后最多两次修订。联合质量是 `sum(q)/8 + min(q)/2`，费用一次扣除。分类动作概率与显式联合资源暴露仍不同，但不能据此否认已经实现的四输出 joint 评分。

当前 Python 数值合同、827123 参数、16 blocks、bank 的四个预编码 768 维向量、真正 adapter forward 与递归 adjoint 的范围保持 B43 原证据。此审计没有启动模型、重新编码原始媒体或读取一份新的科学终态。ROOT 后继执行的 unknown 状态不能在这里改成成功。

## 本批新增的具体产品链证据

### 1. Agentd → Control → NDU V2 确实执行评价，但当前具体任务是上下文交付

本次正常固定 Git 读取并核了：

- `hepta-agentd/src/cognitive_context_core.rs` Git `4e3d21695929f1459d96df6f22355e532ed03806`：344–403 行先绑定 selected read、序列化 response，再把 verified_item_count、JSON bytes、owner/generation、source/read digest 送到 `plan_observed_context`；read_allowed=false 时清空返回 items。
- `hepta-control-plane/src/planner_context.rs` Git `8526bf8b9afcd46c25c66fe173d341c222212999`：62–224 行创建 `read-context` 与 `abstain` 两候选。utility 轴是 verified-context-items，资源轴是 context-bytes，限制 4 items/24 KiB；不调用 Python 四 decoder、真实 public-history partition 或 cubic inverse。
- `hepta-control-plane/src/planner_ndu.rs` Git `9ed0897a941bed8b1a688a7733271c9644bf40f9`：完整 205 行再次阅读，86–201 行核 candidate/owner coverage 后真实调用 `evaluate_candidates_with_policy`，绑定结果，再 `finalize_plan`。它不只是把外部自称的 NDU 结果重新命名。

因此“完全没有 NDU 产品 caller”不准确；“该 caller 已实现用户要求的全模态递归 NDU 训练/推理”也没有证据。缺口在于给这个边界提供同一生成树、质量/成本、信息集、数值 profile 和参数版本的真实 producer。

### 2. 学习账本、评估与 artifact 有可用 owner，仍需训练器真正消费

本批全文文档同时说明并指向具体实现：

- learning.ledger：LedgerWriter、完整候选与实际 behavior propensity、独立 outcome、credit、journal/witness。
- learning.eval：ProductEvaluationRunnerV1 的 metric/holdout/estimator/持久发布组合；判定不是模型自评分。
- learning.operator：有 tabular terminal/value 的训练和 artifact consumer；default train/eval/select loop 不能由这一个 reference trainer自动推定。
- learning.artifacts：CellParameterBundleV1 是 source_contract_registered_owner_only；`docs/learning/ARTIFACTS.json` 固定 Git `ac2df6e72356bdc3fe200a3945519dbd3bad7d3d` 的 161–194 行明确绑定 tensor inventory/版本/预处理与状态，但 runtimeActivation 仍 not_granted。它没有自动把任意 Python checkpoint 变成该模型 port 的可执行字节。
- learning.plasticity：AgentdLearningPlasticityProducerV1 与长期 PlasticityRuntimeOwnerV1 是实际 source seam；CURRENT_IMPLEMENTATION 的 56–60、119–128、271–283 行仍明确非测试 control.engineering/selfiteration 上游 coordinator 未接通。其 bounded Q32 eligibility×modulator×learning-rate×scale 提案不等同于本研究 fullθ adjoint 或实际 optimizer。

最小研究接线必须让真实训练器产出具体数值参数及 optimizer lineage，经过既有独立评估/兼容发布，再由实际冷加载 consumer验证与执行。不能只创建 receipt、类型或 proposal。

### 3. Neuron 的数值 profile 与当前研究模型需要显式适配

`docs/modules/neuron.runtime/TECHNICAL.md` 的当前描述是 feature receipt → 稀疏状态更新 → owner journal/checkpoint → calibration/OOD/independent anchor。V1 durable owner 是 Q24、单 population、相同宽度；V2 population 纯数值机制与 durable V2 migration 分开。readiness 文件进一步声明 sparse tick 时间不含 Laya inference 或训练，shared weights 也不消除 question-conditioned encoder 运算。

B43 已实际读过的 `CellHead` Q24 affine、native task head F32、SharedEncoderDriver、IdentityEncoder 和 Python 模型是不同 profile。可用接口不能替代以下实现证据：原始四模态输入 → 真实 encoder → 与训练一致的初值 → 同一完整 checkpoint → 实际四 decoder → 同一 NDU/law → 产品输出 → 冷恢复一致性。

### 4. 资源与语义目标应基于已实现的 joint law 继续扩展

现有四输出联合质量可作为小规模研究起点。仍需明确：

1. 原始 encoder 是否实际运行、是否需要 joint training，或只是消费已冻结 bank；
2. 输出修订行为的物理预算、时间与停止成本如何进入状态，保持一次记账；
3. 跨模态语义一致性如何由独立任务指标量测，而非只有各 codec 局部失真；
4. 共享参数下的可行集与真正联合暴露/资源分配变量如何对应；
5. exact F32/real/Q32 误差及动态 public-history law 的一致消费者；
6. 谁持续触发训练、谁写候选参数、谁独立验收、谁冷加载实际模型。

这几项是具体 producer/consumer 连接和方法合同，不能靠把 fixed-catalog upper 套到 fullθ 上闭合。后者可能改变 decoded output、质量和 public partition，旧上界的类必须保持原范围。

## 本批会话持久化修复与研究目标的关系

B44 的新 F44-01 解决初始化时 live writer 清理责任空档。rollout/model context 记录的是会话、响应条目和上下文重建；没有数值权重 tensor inventory 或 optimizer 写回。修复会提高会话恢复正确性，但不增加模型训练能力。正式接收计数与候选计数、源码事实与实际执行都继续分开。
