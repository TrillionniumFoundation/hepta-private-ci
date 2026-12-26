# 两候选决策前编码器：实现合同

实现目标是完成一个有限、可解释的原生数值接入模块。它使用已有 `CalibratedDecisionRequestV1`、`CellActivationIdentityEncoderV1` 和 `SharedEncoderOwnerV1`，不新增 tokenizer，不解析外部 agent 文本，不创建任何签名、Replay、ModelUpdate、adoption 或 FinalUse 凭证。

## 生产候选文件

- `codex-rs/hepta-agentd/src/calibrated_cell_activation.rs`：数值适配、语义 profile、真实 encoder-owner bridge 与分开的 teacher one-hot 映射。
- `codex-rs/hepta-agentd/src/calibrated_cell_activation_tests.rs`：编码、绑定、量化与实际 Q24 head 测试。
- `codex-rs/hepta-agentd/src/calibrated_cell_activation_learning_tests.rs`：随后补充的 SourceSet 数值集成测试；通过前一个测试模块的显式 path 引入。
- `codex-rs/hepta-agentd/src/lib.rs`：只增加私有 module 与六项明确 public exports；需要的 neuron/intuition/types 依赖已存在，无 Cargo 依赖变更。

初版六项 native 测试已完成，原始 source/失败设置/日志在 `calibrated_cell_activation_qualification/attempt_01`、`attempt_02`；该初版不包含后来发现的 OOD 阈值冻结和量化碰撞测试。修订版随后在 `attempt_04` 完成八项 native 测试，全部通过，且测试前后精确 source hashes 一致。`attempt_03` 的范围守卫失败、两项无关自动修复及最终还原均完整保留。初版通过结论没有转贴到修订文件；最终证据见 `FINAL_QUALIFICATION.zh-CN.md` 与实际 receipt/log。

## 冻结的 profile

`CalibratedCellProfileSpecV1` 规定两个有序 candidate ID、动作语义、上游评分语义、policy digest/generation、objective class、utility 的固定上下界，以及原 policy 的 maximum-in-domain OOD 阈值。构造器拒绝相同 action ID、空语义绑定、零 policy generation 和无宽度/反向 utility 区间。

profile digest 覆盖全部这些值和固定坐标/量化 recipe。它是内容与语义承诺；真实来源、授权、artifact currentness 和相应声明是否正确仍由原宿主 owner 验证。不同 utility 单位、不同动作解释或阈值不允许借用同一个原 encoder owner。

## 14 维输入与量化

| 坐标 | 原始字段 | 确定转换 |
| --- | --- | --- |
| 0–4 | 第一候选 legal、hard_veto、calibrated_confidence、ood_score、utility | 布尔为 0/Q；概率 Q32→Q24 最近舍入、half 向上；utility 固定区间仿射映射至 0–Q |
| 5–9 | 第二候选同五项 | 与第一候选完全同一转换 |
| 10–12 | Low / Elevated / High | 严格一热 0/Q |
| 13 | minimum_confidence | 同概率转换 |

`Q=2^24`。所有输出均在 0–Q，符合 identity encoder 的非负 0–8Q 合同。utility 运算在 i128 完成，完整 i64 上下界也不溢出；区间外拒绝，没有隐式 clipping。原始 Q32 `ProbabilityQ32` 的类型已保证取值 0–2^32。

`encode` 拒绝错误候选个数/顺序、不同 policy/generation/class、不同 OOD 阈值、有遗漏的候选集合声明和 CounterBased assignment。它不复刻或替代完整的 calibrated policy 校验。calibration/OOD 质量、时窗、签名和候选完整性真实性仍需原 host gate。

request 的 ID、digest、source/support metadata、assignment_probability、随机 draw、所选动作与 outcome 都不进入输入坐标。完整 request digest 单独保存以供原始关联；改变 metadata 能改变该 commitment，但不能将相同数值输入伪装成独立 holdout。

## teacher 标签与因果关联

`teacher_label` 只把独立传入的 `Selected(candidate_id)` 映射成 `[Q,0]` 或 `[0,Q]`。未知候选、SlowPath 和 Abstained 是明确的非训练结果，不能静默改标签或从覆盖率分母移除。这个纯函数不是训练样本构造器，更不是输入与 teacher 之间的因果关联证明。

真实接入仍需原 predecision capture/reservation/decision relation，以及实际当前 source/ModelUpdate 授权。调用 `encode_for_cells` 会通过现有 identity driver 的真实 `encode_for_cells` 生成私有 batch；它不从已有 feature values 反序列化私有 batch，也不改 generation 标签。相邻 generation 的 batch 由各自真实 owner 重新生成。

## 有损边界与任务范围

本模块是依赖上游 utility/confidence/OOD 的结构化 router 模仿。它没有完成这些上游评分的工作，不能因此声称替代外部 teacher 模型、节省其全部成本或学习通用文字语义。

固定 14 维 Q24 坐标不保证保留整个 Q32 teacher policy。反例测试使用实际 `decide_calibrated_v2`：一个请求的两 utility raw 值为 0/1，另一个为 1/0；其他决定字段相同且有效。两者的编码向量和 input digest 相同，teacher 分别选择第二和第一候选。这是信息丢失而非优化器不足。若这两个例子等概率出现，任何只读取该向量的固定确定性分类器至少错一例；改变 BP/closed-form/edit 算法不能让同一输入同时映射为两个不同确定输出。

因此最终执行保留原 Q32 policy 的安全/合法性门控。fresh 评估必须记录 margin、碰撞、拒绝、SlowPath/Abstain 和总体覆盖率。若以后采用比较特征或 margin-admission，应创建新 profile 并明确报告被拒绝样本，而不是事后删除困难例子。

一个可在评估前固定的 utility margin 分层判据是 `Q * abs(u_A.raw() - u_B.raw()) > R`，其中 `Q=2^24`、`R=utility_upper.raw()-utility_lower.raw()`。逆映射到原 Q32 单位时，每个最近舍入值的误差不超过 `R/(2Q)`；满足该严格不等式便保证两 utility 坐标的严格排序不因本次量化而交换或相同。整个比较可在 i128 完成，完整 i64 utility 范围也不会溢出，不需要拟合或浮点估计。它是充分条件，不是必要条件。

这个分层只覆盖 utility 坐标，不能替代原始 eligibility、confidence/OOD 阈值、calibration currentness 或最终权限判断，也不保证已经学到排序规则。低 margin、相等 utility 及依赖 confidence/ID tie-break 的样本仍须计入总体指标，单独报告，不可删除。本节是量化误差的解析推导，没有追加数值实验或宣称真实样本改善。

## 数值学习集成测试的含义

新增集成测试用人工构造的结构化请求，先冻结编码，再调用原纯数值 policy 产生标签。它使用同一 parent 和 feature ABI、两个不同原始 source scope、8 条训练行、4 条逐 source retention 行及另外 4 条 fresh 输入；action-only SourceSet 运行一次数值 proposal，复用原 receipt 验证不重复 fit，冷解码 artifact 后运行 native Q24 head，并检查 value/uncertainty/threshold 冻结与每 source 的 retention loss。

这里的 scope、digest 和 teacher 均明确属于数值测试，没有 fixture 签名来冒充真人来源。它能证明编码器与原有学习/保留接口实际可组合；不能证明生产 daemon 已路由、当前 ModelUpdate 已授权、artifact 已 adopt、外部真人轨迹有效或 foundation model 改善。fresh 是 cold artifact decode 后的数值推断，未调用产品 adoption/FinalUse 路径。

## 审查与执行记录

Root 检查了 i128 区间运算与 Q32 量化，并指出 OOD 阈值冻结和近边界碰撞问题。独立 agent `chain_pouw_audit` 只读核对当前三个文件与原 SourceSet/retention API，未见上述声明范围内的数值接口误用；该审查没有执行测试。真实 Mac teacher 对更早的未格式化初稿所做 review 由 root 单独保存，它不是当前修订版的测试证据或安全证明。
