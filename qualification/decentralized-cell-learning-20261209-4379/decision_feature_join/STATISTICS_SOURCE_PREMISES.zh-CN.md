# Decision 统计视图：可核验前提与不可外推的结论

## 1. 同一真实 objective 的两个独立 run

`hepta-agentd/src/objective_input_tests.rs::request` 用同一 sequence 同时生成 transport 的 message ID、签名 sequence、run ID 及 source envelope 内的 request ID。原 `hepta-objective/src/compiler.rs::encode_objective_semantics` 把 **source request ID** 编进 native semantic bytes；`objective_admission.rs::admitted_source_digest` 还绑定原 envelope、profile 和已核 source identity。因此只调用两次 `request(1)`、`request(2)` 并不能保证同一 objective。

新增的独立双 run 测试在单一授权测试 fixture 内保留完全相同的 source envelope，第二个运行使用不同的 message ID、签名 sequence 和 run ID，并通过现有测试签名函数签署第二条实际 ingress。两次调用均经真实 `objective_start`、原 capture、同一个 Memory store 的 `save_for_replay/grant/admit_replay`、私有 feature witness、真实 `LedgerWriter` 的已签名 Decision 与原 Generator relation。`hepta-intelligence/src/objective_run.rs::compile_and_publish_objective_run_v1` 分开存储 `run_id` 和 `objective_digest`。真实运行日志按 `run_id` 索引，签名序列由 `objective_runtime.rs::require_replay_admission` 检查。

应同时核对两个 run/observation/source-support/Decision/member 互异、原正文精确相等、编码输入和特征 digest 相等，并检查把两条已验证 join 反序提交后 `G/H/n`、成员身份、来源绑定及汇总摘要全部一致。测试 principal 和 Encoder 是显式 fixture，不能据此宣称新用户、新任务收益或两个独立真实用户来源。

## 2. 当前 feature 域的固有限制

私有 Decision projection 只收当前 writer 的同一个 `objective_digest`；`join_learning_decision` 又要求其与实际 observation 的 `objective_digest` 一致。原 semantic-byte profile 的输入是经哈希核验的原正文逐字节 `byte << 16`，不包含 run ID、Decision 选择、后续观察或其他状态。

所以在**同一原 semantic-byte profile、无摘要碰撞、冻结的确定性 Encoder 只按正文向量计算**时，所有成员的特征值相同。两个 run 提供重复观测，不增加这个 feature 域的区分能力。若 Encoder 把 request ID、隐藏状态或外部时间作为额外输入，上述确定性前提就不再成立；这种变化需要自己的显式输入／状态与 epoch 证据。不能从该结论直接推断其他 JSON、历史 3072D 或 HCSN profile 的语义。

对固定特征的 SUM ridge，bias 不惩罚而 `λ>0` 惩罚全部特征权重。在同一常数特征上，所有可达预测都能由零权重和一个 bias 实现，所以唯一最优解为 `W=0`、`bias=one-hot 目标的样本均值`。这项有限结论解释了为何执行真实 `CellHeadV1` 也不能仅靠该 fixture 证明非平凡状态学习。

## 3. 整数统计与身份

只接收私有 join，按当前完整 owner projection 的 Decision 顺序遍历；最多 4096 行、128 个 canonical action、31 个严格升序坐标和 1 个常数 bias。空 mask 明确表示 bias-only。原 `hepta-learning-ledger/src/ledger.rs::normalize_event` 会排序 authenticated Decision 的候选，所以测试的 `[read, abstain]` 持久化后为 `[abstain, read]`。one-hot 目标在 `read` 列等于 `Q=2^24`，其他列为零；无需使用所选动作的 propensity，也没有补造未选动作概率。

对 `z=(feature_q24[mask], Q)` 和选中动作 `a`，整数 `G=Σzzᵀ`、`H=Σz(Qe_a)ᵀ` 都按 Q48 解释。实际 `SharedEncoder` 检查 `|feature_q24|≤2^27`，故 `|G_ij|≤2^12·2^54=2^66`，`|H_ia|≤2^12·2^51=2^63`。极端正值 `2^63` 已超出 `i64` 正端，代码使用 checked `i128`；只算一三角再镜像，严格对称。固定向量上的整数加法与输入到达顺序无关。它没有把原 FP64 HCSN 统计改称精确整数，也未改变旧数值门。

稳定成员由原逻辑 Ledger binding 与精确 Decision event 绑定。不同 encoder request ID 不产生新样本；完整来源绑定另含 invocation、profile、签名关系和 projection cut，因此相同成员换编码请求时可以有相同矩阵与成员集合、不同 invocation provenance 与完整摘要。统计视图没有公开 wire 构造器，`authority()` 始终为 `DENY_ALL`。它没有持久化 consume 事件、求解、采用或撤销已导出副本的能力。

## 4. 性能与当前性边界

记 `N` 为该 projection 的 Decision 数、`L` 为原 Ledger 有界记录数、`d` 为含 bias 的坐标数、`A` 为 action 数。纯数值循环做 `N·d(d+1)/2` 对 Gram checked 乘加，以及 `N·d` 个非零 one-hot cross 乘加；另有 `O(NA)` roster/选中列检查。矩阵存储为 `O(d²+dA)`，成员和 provenance 索引为 `O(N)`。

整个原型的**资格检查并非线性开销**。每行比较完整 projection digest，私有 `row.revalidate` 还重新选取原 Decision、检查当前 Memory 和签名，并多次重查完整 projection。全域摘要／逐行成员查找有 `O(N²)` 工作；按 Ledger BTree 记录索引计，完整活跃性重查保守可达 `O(N² log L)`。每条成功行的这一阶段还会两次读取实际 Memory 权限并两次验证 Generator 签名。此处只给出源码复杂度，不把 N=1 或 N=2 的测试耗时外推为吞吐量。

单次 `rebuild` 的 `store` 是一个真实 `CognitiveStore`，不表示跨 Memory owner 的联合快照。每行重查后其他行仍可能随后等待，早先完成的权限检查不是跨 owner lease。最终视图只说明这些行通过了各自检查及最终 Ledger cut；后续当前使用必须重建，不能以保存的矩阵绕过撤销、训练权限或候选采用合同。
