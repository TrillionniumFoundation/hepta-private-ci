# 当前 event stem 的原生接入审查

审查基线为 `a09f6a410113eea200c5d4651d1c61d8dc7e0fea`。本地 6,971 个跟踪 Rust 文件均存在；精确符号/调用者检索与 28 份针对性源码的 SHA 记录在 [SOURCE_AUDIT.json](SOURCE_AUDIT.json)。这不是逐行审完全部仓库的声明，也不是对未纳入该基线的分支作缺席断言。新桥接文件不计入基线检索。

## 原有代码实际连接到哪里

| 位置与实际接口 | 已有行为 | 与当前 direct event stem 的关系 |
|---|---|---|
| `codex-rs/hepta-neuron/src/shared_encoder.rs`：`SharedEncoderDriver`、`SharedEncoderOwnerV1::encode_for_cells` | 先校验输入/模型/generation，调用一次 driver，再验输出；多个逻辑 Cell 共享 `Arc<[i64]>` | 是可复用真实入口，未在基线找到当前 HCSN event body 的 driver |
| `codex-rs/hepta-neuron/src/bin/hepta-cell-population/models.rs`：`Population::evaluate` | 实际构造 SharedEncoderOwner、调用 encode_for_cells，再计算 CellHead | 其非测试 driver 明确为 `IdentityEncoder`，原样返回输入 Q24，不是 HCSN body |
| `codex-rs/hepta-neuron/src/cell_head.rs`：`CellHeadV1::evaluate` | 原生有界整数 affine action/value/uncertainty；严格 encoder/generation/Cell 身份检查 | 可消费真实模型产生的特征；角色/数值行本身不产生语义或校准能力 |
| `codex-rs/hepta-infer-core/src/pinned_projection_v1.rs` | 原生完整 dense Q24 投影，ties-even，实际权重/偏置与源身份绑定；写入真实 SharedFeatureCacheV2 | 已有投影算术，不应重新包装成新科学结果；缺的是实际 producer 到这些消费者的接线 |
| `codex-rs/hepta-infer-core/src/stem_feature_binding.rs` | 真实有界 buffer 与 borrowed request；scope/principal/epoch/generation/lease/head 校验 | 纯绑定，明确不认证外部 access claim；返回 DENY_ALL，不能替代最终授权 |
| `codex-rs/hepta-agentd/src/hcsn_pen_model.rs`、`shared_terminal_pen_runtime.rs`、`shared_terminal_runtime.rs` | 实际 typed actor 的 LoadPenPhase→已注册 artifact 冷加载、PredictPenPhase→真实 native 模型计算；源/registry/withdrawal 重新校验 | 仅旧 `HCSNPD01`：10,664 字节、24 cells、八点 PenDigits、十 logits、每次从零状态开始。不是 0.1B event stem 或 `(b,ready)` 连续会话 |
| `codex-rs/hepta-neuron/src/hcsn_qvi.rs` | 独立研究用 166 参数、八 cell 的 QVI CPU 模型；有真实数值实现 | 不是当前两状态 phase-type renewal event stem，且自身明确没有生产选择/激活权 |
| `codex-rs/hepta-neuron/src/hcsn_shadow_readout.rs` | 读取给定七个 flow 特征的 ridge readout；验证声明的来源和数值 | 不生成当前 event hidden，不负责 candidate adoption |
| `codex-rs/hepta-neuron/src/continuous_time.rs` | 时钟身份、间隔规划、checkpoint 绑定 | 文件首部明确不是数值 kernel；不能据其 HCSN 名称推定已有 event body |

上述路径完整绝对定位均为 `/workspace/scratch/882a59df1c02/hepta-private-ci/` 加表中路径。源码哈希和实际匹配行保存在 JSON，避免引用另一个提交的实现。

`LoadPenPhase` / `PredictPenPhase` 在基线有实际 actor 分支和 loader/predictor 实现，外部调用样例主要在对应 runtime tests。它们是进程内 typed request，源码明确不是公共 wire API。不能由“有真实 kernel、可调用 actor”进一步推定当前普通产品请求已经选择并使用新 event stem。

## 冷恢复、编辑和 owner 的边界

`cell_journal.rs` / `cell_journal_readback.rs` 已有独立 witness、锁与 acknowledged replay；`reset_at_frontier` 明确重置 temporal state。`runtime_binding.rs` 将完整 runtime tuple 绑定到新一代 native config，明确不自动升级旧 V1 head-only journal。这些强机制存在，但它们没有读取本轮 Python `ADOPTED.json`、NPZ `(b,ready)` 或 direct-stem checkpoint 的实现。不能把两种 checkpoint/owner 当成同一接口。

Agentd `plasticity_learning_producer.rs` 是真实非测试 façade，并由 `state.rs` 保存长期 runtime handle。基线检索 `submit_parameter_plasticity_v1` 只找到定义和两处 lifecycle test 调用，未发现普通 outcome→credit→候选→采用→下次模型使用的完整 event-stem 调用链。

`main.rs` 可配置 intelligence product runner；`runtime.rs` 接收可选 invocation provider，`state.rs` 则要求二者齐全，否则返回 `canonical_composition_required`。本基线中 `with_intelligence_invocation_provider` 的检索仅找到定义，不能据此认定任何仓外宿主永远不可能注入 provider；可以确定的是此源码快照没有显示 canonical main 安装当前 event-stem provider。

发布方面，`hepta-learning-artifacts/src/hcsn_candidate.rs` 是专门 task-BP handoff：检查非零 optimizer budget、全部参数/Cell 梯度覆盖、gradient digest 和对应 worker receipt。解析 head edit 不能伪报 BP 通过它。另一方面，已有 `pft_boundary_candidate.rs` **确实提供单独的非 BP boundary handoff**，检查约束求解身份、线性/真实 forward 证据并委托同一 artifact owner；不能说仓库没有任何非 BP 发布路径。该 PFT 协议也不是把任意研究 marker 自动变成生产采用权限。

## 本轮最小接线与明确未完成项

新增 [native bridge](../../../../tools/hcsn/editing_continuation_20261228/native_bridge/README.md)使用真正的当前 Python event stem producer 和原 Rust 数值/消费者类型。完整 ACT old/new 矩阵作为显式投影；实际 SharedEncoderOwner 一次调用供两个 CellHead 使用，并经过原 borrowed Stem request。原 BP/PFT handoff、原生产 owner 和 routing 均不修改。

生产接入仍需要宿主在真实输入 owner 和模型 worker 之间安装 driver、从受信 owner 取得独立 pins/current access、维护跨请求 session/current generation，并在最终使用前做真实授权和撤销检查。这里的 owner fixture 只验证字段接线和数值拒绝，不能伪称已部署这些机制。0.1B 的原件 native 消费是保存证据重放；新 body 执行只发生在独立 tiny fixture。

接口宽度需分别记录：SharedEncoder/light CellHead 为最多 4096 输入，infer-core cache/StemFeature 边界为最多 512；原 pinned projection 的完整源向量最多 1024，故当前 `.5B/1B` 更宽 hidden 不能静默截取后假称兼容。数值主体的精度、任务质量和训练成本仍由其独立实验决定。
