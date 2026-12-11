# Hepta 去中心化在线学习：源码、分支与实际证据审计

日期：2026-12-05（America/New_York）。本报告负责 `TrillionniumFoundation/hepta-private-ci`；Chain 侧结算/验证由另一份报告覆盖。

## 结论

当前最接近可交付目标的是：**在同一编码器和明确任务合同内，让多个获准的真实来源训练轻量 Cell，保留来源与模型身份，用独立评估选择候选，并逐步连接到真实后续请求。** 仓库已经有数值训练、当前 Memory 消费、原 ModelUpdate 消费和 durable Ledger 的实质实现，不能再笼统说成“只有接口、完全没训练”。2026-12-05 的 Memory source-fit 分支明确保存了 85 项原生通过证据；Reserved Decision V3 分支也推进到了原始预约祖先、原 Generator 签名核验与 durable writer 持久化。

但“真实外部 agent 轨迹自动接入 → 持续训练 → 跨用户独立提升 → 学习出的有效通信网络 → 实际采用 → Useful Work 结算”尚未在一个可运行生产组合中闭合。“用户越多必然越强”“组织结构会自行出现”“最终综合所有大模型长处”仍是待验证命题。更多 Cell 数量、更多 hash、更多通过的身份测试，都不能替代这种学习和使用证据。

本轮已做一处可复现修复：最新 Python Circuit 集成代码会接受超过各自 Cell 冻结上限、但仍在较宽 Circuit 预算内的 retained 输入/输出，并把布尔或浮点生成上限当成整数接受。修复前 8 个负例全部错误接受，修复后 20 项实际测试通过，0 skipped。此结果关闭一个资源契约缺口；不会据此把训练集成或 foundation model 标为完成。

## 1. 审计覆盖与固定版本

### 1.1 全树盘点

通过 GitHub 当前引用读取 main 的完整递归树，`truncated=false`：

| 项目 | 本次观测 |
| --- | ---: |
| main commit | `494689d10dde0883f9140b9ed6c42f1c97833fac` |
| main tree | `33e293f02f9cceb339ffeb8aea77832d1cd924f5` |
| commit 时间 | 2026-12-03 01:32:08 UTC |
| 目录树条目 | 13,096 |
| blob 文件 | 11,575 |
| Rust 文件 | 6,567 |
| main 中 `.hepta` / `.hia` 文件 | 0 |
| main 中 `scripts/cell_experiments/` 文件 | 0 |

依据：[main 固定提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/494689d10dde0883f9140b9ed6c42f1c97833fac)。全树盘点覆盖路径与身份；语义审查集中于本任务的捕获、Memory、Neuron/Cell、Circuit、Ledger、HIA、数值训练及实验链路。这里不声称逐行读完 11,575 个文件，也不把候选分支的实现算成已进入 main。

### 1.2 不能混合的分支身份

| 范围 | 固定提交 | 本次核查的关键事实 |
| --- | --- | --- |
| main | [494689d](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/494689d10dde0883f9140b9ed6c42f1c97833fac) | 已有共享编码、Q24 Cell head、TaskFlow circuit、资格用 trajectory store；Python Cell 实验和 HIA 模块不在此树 |
| `fix/learning-memory-source-fit-audit-20261205-5362` | [e5c1508](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e5c150831ed8e6005054fa9623fa45dd91c7bb47) | Memory → 精确 typed rows → 原 ModelUpdate strict fit；比本次 main ahead 8、behind 0 |
| `fix/learning-reserved-decision-core-audit-20261205-5362` | [1e87777](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1e87777f908da639e49467d1f07f8d644f598a22) | V3 外层事件保留输入预约祖先；旧消费 profile 显式拒绝 V3 |
| `fix/learning-reserved-decision-writer-audit-20261205-5362` | [4249610](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4249610f3fd0c564c857e53bde4ba0ab023b8039) | 基于上述 core，加原 writer 对 V3 Generator 签名的核验和冷历史回执 |
| `integrate/native-circuit-candidate-20261130-f84b` | [48ad021](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/48ad021075fbd44663a8166468a151fc28359ed3) | 本轮 cap 修复基线；包含 router online/resume、runtime binding 等较新集成 |
| `integration/hia-native-closure-20261205-2c241863` | [84bd4e7](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/84bd4e794cc0a95d8a3caed2eaee9ad65b16d360) | 40 模块、37 opt-in caller kernels；完整产品/性能资格尚未通过 |
| `research/hcsn-continuous-network-20261205-08cd` | [951e6f0](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/951e6f06b6b5a0595a3714df7767426f8e71c546) | 实际 FP32 固定隐藏表示加标准化 ridge 的四架构对照和完整制品 |
| `audit/cell-training-circuit-and-cas-20261204-3f50` | [6e11176](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/6e1117692ca5c30515c1be1801123e4d997df8bf) | v5 多项 patch 属 source-only 候选，不能把源文件存在写成原生已通过 |

Memory fit 与 Reserved V3 writer 是分叉，不是同一已验证工作树。精确比较 `e5c1508...4249610` 为 ahead 5、behind 3，公共祖先 `61361a05ab7e5f57e301d2472ac258a83ff66c62`。writer 是 core 的直接子提交；三份资格结果不能相加为组合系统已经通过。后续集成应冻结一个明确组合树，再检验新增跨组件路径。

## 2. 主干和最新候选究竟实现到哪里

| 原目标环节 | main 的实际机制 | 最新候选的推进与仍缺证据 |
| --- | --- | --- |
| 观察现有 agent 的轨迹 | H7 durable store 明示 `local_qualification_only`、`H7_TRAJECTORY_PRODUCTION_CALLER=false` | `NativeTurnObservationOwnerV1` 可从真实 App Server 回合取得 request、completed notification 和已 durable settle 的输出；构造是私有的，但 owner 显式启用、process-local，普通 CLI 默认未接入 |
| 从观察转成监督样本 | 记录/来源身份并不自动定义学习标签 | Memory fit 消费的是已经编码的完整 typed row 文档。它不负责最初 teacher 捕获、早先特征预处理的授权或把自然语言 success 自动变成 action/value 标签 |
| Cell 数值执行 | 共享 Encoder 单次 forward 后通过不可变 `Arc<[i64]>` 共享；Cell 为 Q24 affine head | 共享输入最大宽度 4096、单 head 最多 16 action logits，加 value/uncertainty 两行。这是明确的轻量头合同，尚不是开放词表通用生成模型 |
| Memory → fit | 已有 Replay 和严格训练/ModelUpdate 机制 | e5c1508 保持原 Memory SQLite consumer 的当前性窗口，绑定真实 rows 与所有共同授权 grant，再包住原同步 fit/persist，取得原生通过证据 |
| 输入预约 → Decision | durable ledger、独立签名和历史回读机制存在 | V3 core/writer 保留原 reservation 的 record/sequence/event/chain/context；目前输出承诺仍来自调用方请求，签名不是私有 worker completion |
| V3 Decision → Replay dataset | 旧消费者有严格边界 | writer 分支 `derive_dataset` 对同 objective 的 V3 显式返回 `ReservedDecisionProfileRequired`；Agentd V1 relation 也拒绝 V3，必须开发保留完整祖先的新 profile |
| Neural Circuit | main 的 `neural_circuit.rs` 将有界控制图编译到既有 TaskFlow owner | 版本化图和执行图已存在，不等于通过任务收益训练出的通信图。Python 分支有模型 bundle/router、answer relay、冻结执行绑定，需要与真实用户和 Rust 运行路径接通 |
| candidate → 真实使用 | 存在评估、选择、加载、shadow/adoption 接口与 owner 边界 | 尚无本轮所需“一次真实 A 训练、独立 B 冻结评估、真实后续加载同一候选”的完整运行证据 |
| Cell split/组织变化 | 有 plan、journal、ports 和幂等恢复设计 | `CELL_SPLIT_OWNER.md` 仍列 canonical startup、实际 CAS、迁移、child supervisor、FinalUse、CNS cutover 接线未闭合 |

固定源码依据：[H7 store](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-memory/src/h7_trajectory_store.rs)、[shared encoder](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-neuron/src/shared_encoder.rs)、[Cell head](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-neuron/src/cell_head.rs)、[TaskFlow circuit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-automation/src/neural_circuit.rs)、[Cell Split 接线合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/CELL_SPLIT_OWNER.md)、[native capture](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e5c150831ed8e6005054fa9623fa45dd91c7bb47/codex-rs/hepta-infer-worker-host/src/native_turn_capture.rs)、[Memory source-fit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e5c150831ed8e6005054fa9623fa45dd91c7bb47/codex-rs/hepta-agentd/src/cell_head_memory_source.rs)。

`NativeObservedTurnV1` 注释明确：完成的 transport observation 不等于 teacher 正确性、训练同意、完整 token/tool trace 或已固定 provider 权重。未知 teacher 候选分布、隐藏推理与 logprob 必须保留为未知；不能为了通过 Ledger 类型校验而虚构这些量。

## 3. 已有实验与资格证据：承认进展，保留边界

以下三份 Rust 结果是本次重新读取的已发布原生证据说明，本轮没有重新编译运行这些门禁。

| 已发布切片 | 报告中的实际执行 | 能证明的范围 |
| --- | --- | --- |
| Memory source-fit e5c1508 | Memory 26 + Neuron 50 + Agentd 9，共 85 个通过；0 failure/error/skipped/rerun | 原 owner 数据库事务内的来源/typed rows/ModelUpdate fit 与持久化桥；包含真实 SQLite 第二连接、授权变化、分片错误和完成记录冷读 |
| Reserved V3 core 1e87777 | Ledger 151 + relation 8；另 1 个旧 ignored 未执行 | 预约祖先、编码边界、撤销投影、旧消费者拒绝、DurableLedger 关闭恢复；不含 worker completion |
| Reserved V3 writer 4249610 | Ledger 159 + relation 8；另 1 个旧 ignored 未执行 | 原 Generator 签名域、原预约身份、current trust、durable writer/witness 与历史回执；不含训练或奖励授权 |

来源：[Memory 资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e5c150831ed8e6005054fa9623fa45dd91c7bb47/qualification/memory_source_fit_unified_20261205_5362/QUALIFICATION_RESULT.zh-CN.md)、[V3 core 资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1e87777f908da639e49467d1f07f8d644f598a22/qualification/reserved_decision_core_stage_c_20261204_5362/QUALIFICATION_RESULT.zh-CN.md)、[V3 writer 资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4249610f3fd0c564c857e53bde4ba0ab023b8039/qualification/reserved_decision_writer_stage_d_20261205_5362/QUALIFICATION_RESULT.zh-CN.md)。原报告区分 command wall、JUnit test elapsed、历史失败、修复后源码与最终 fmt；这些是工程资格耗时，不是学习算法加速数据。

### HCSN 的最新有限正例

951e6f0 保存了四架构、三个模型 seed 的实际 FP32 实验：相同训练/验证数据、24 维最终特征、25 参数 affine head、train-only 标准化、8 值 ridge 网格。十二个隐藏模型先冻结再生成新群体；96 个求解、24 次新群体预测及中间特征均保存。HCSN 在六组 ID/OOD 对照中的 MSE 都低于 `generic_rewards`、`generic_force` 和定义的 `tanh_state_matched`。

| 架构 | 三 seed 平均 ID MSE | 三 seed 平均 OOD MSE |
| --- | ---: | ---: |
| HCSN | 0.0000375184131 | 0.00074890531 |
| generic_rewards | 0.000186207054 | 0.00346394264 |
| generic_force | 0.00111919436 | 0.0096936079 |
| tanh_state_matched | 0.00105091049 | 0.0416578914 |

来源：[实际 FP32 报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/951e6f06b6b5a0595a3714df7767426f8e71c546/qualification/hcsn_continuation_20261205/dynamic_network/standardized_fp32_readout/REPORT.zh.md)。这里的隐藏训练步数为 0，每模型还存 240 个 hidden scalar 和 48 个统计 scalar，合计 313，而非整个模型只有 25 参数。单线程 CPU 已记录阶段合计 14.126624084 秒，不含方法开发、imports、独立复核与发布。旧 FP64 合同曾出现 generic_force 更强、旧大系数头在 FP32 失效的结果，报告没有删去这些负面观察。

这为特定固定表示在小型合成记忆任务上的效果提供证据；没有真实用户轨迹、跨用户迁移、隐藏表征学习或相对于 Transformer 的完整成本对照。报告本身还指出 HCSN 训练 design 条件数约 `2.63e5–8.67e5`。下一步应直接使用这些已保存的真实制品调查 federation 与数值稳定性，避免再造一个无关的 ridge toy。根任务正在执行这项追加分析，结果应在其独立制品中陈述。

## 4. 本轮完成的 cap 修复

### 4.1 缺口和修复

基线 48ad021 的 `check_prediction` 通过 `measured_output` 限制 Circuit 的总 profile，却缺少 `actual input_tokens <= model.runtime.max_input_tokens` 和 `actual output_tokens <= model.runtime.max_new_tokens`。输出声明的 `max_new_tokens` 与冻结配置只比较 `==`，造成 `True == 1` 和 `1.0 == 1` 的类型混淆。

本补丁增加两项逐 Cell 比较和确切整数检查。已有 `_registry` 继续要求模型 native chat、配置 maxima 是正整数且不大于 bundle 预算；`measured_output` 继续检查实际计数类型。源码路径是 [circuit_bundle.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48ad021075fbd44663a8166468a151fc28359ed3/scripts/cell_experiments/online_v4/circuit_bundle.py)，真实 retained reader 调用点在 [paired_cold.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48ad021075fbd44663a8166468a151fc28359ed3/scripts/cell_experiments/paired_cold.py)。普通 `coding_sft.Predictor.predict` 已经拒绝超过模型输入上限的实际请求；补丁使 retained 验收与这一限制一致。

### 4.2 实测与交付

本地下载的 32 个依赖 Python 文件逐一核对 Git blob SHA，使用原 `CONSUMER_CIRCUIT_ORIGINALS.zip` 的真实冻结文件和 tokenizer 材料；provider 是现有 scripted fixture，因此测试没有神经 forward、没有训练、没有长期计算任务。

- 修复前：5 tests 中 8 个负例错误接受，0.117 秒；两项正向测试通过。
- 修复后：新回归 5 + online 4 + runtime binding 11，共 20 tests 通过，0 skipped，1.868 秒。
- 正向覆盖包含输入恰好达到各自 cap、不新增 provider 调用，以及现有空输出/终止行为。
- 负例覆盖两个 node 的输入、输出和 `True`/`1.0` 类型混淆；变异后重建 aggregate，防止无关 hash/成本不匹配掩盖目标缺口。
- `just fmt` 成功，实际使用 Just 1.59.0 和仓库锁定的 Ruff 0.15.13；`git diff --check`、补丁反向应用检查通过。依 `AGENTS.md`，fmt 后没有重跑测试。
- 另一 agent 已沿 `_components → _registry → measured_output → 新检查` 独立审查，确认与 Chain counterpart 语义一致。

文件位于 `producer/qualification/circuit-cell-limits-20261205/`：`SOURCE_DIFF.patch`、`SOURCE.json`、`before.log`、`after.log`、`fmt.log`、`README.zh-CN.md`。补丁 SHA-256 为 `a121600f05b303203820221c4b989b4e05303c52088e87c297d7c8ea87d37d5f`。本报告不预先宣称 PR 已创建或 main 已修改；发布结果由根任务的实际 readback 为准。

`execution_binding()` 含 `circuit_bundle.py` 摘要。修复改变冻结执行身份，旧 bundle 必须保留原始历史；采用新代码应重建/重冻新 bundle 并走原准入。不能原地重写旧 manifest 冒充同一次绑定。EOS 终止 profile 未在本轮扩展，避免把没有冻结的 generation 配置假设强加给旧记录。

## 5. 真正的 source V3 接入：后续实施规格

这一部分是基于现有源码的设计规格，尚未实施或测试。它复用原 owner 和 durable 服务，不另造一个只会宣称“已执行”的 caller。

### 5.1 先确认两个拒绝边界

[shared_terminal_source_binding.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4249610f3fd0c564c857e53bde4ba0ab023b8039/codex-rs/hepta-agentd/src/shared_terminal_source_binding.rs) 的 V1 relation 只处理 `AuthenticatedDecisionV2`；遇到 V3 明确要求完整 reservation source relation。[production.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4249610f3fd0c564c857e53bde4ba0ab023b8039/codex-rs/hepta-learning-ledger/src/production.rs) 的 `derive_dataset` 同时拒绝同 objective 的 V3，返回 `ReservedDecisionProfileRequired`。所以只在 Agentd match 中解包 V3 内层 V2，既丢失祖先，也仍绕不过正确的数据集 profile。

[reserved_decision_writer.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4249610f3fd0c564c857e53bde4ba0ab023b8039/codex-rs/hepta-learning-ledger/src/reserved_decision_writer.rs) 在同一原 writer 内核验调用方提供的原 Generator 对独立 V3 payload 的签名，再持久化记录；writer 本身不执行私钥签名。`ProductionReservedDecisionV3` 仍是公开请求值，注释明确不是 worker completion。完整签名证明谁承诺了哪些 bytes；不会单独证明这些输出来自一次真实 worker 执行。

### 5.2 正确的组合顺序

1. **冻结一个组合工作树。** 以 Memory fit 与 writer 的准确公共祖先合并已有切片，先保持旧拒绝合同和各自原测试，再增加新 profile 的端到端覆盖。历史 85/159/8 的通过不能代替该组合的实际验证。
2. **从真实 worker 完成路径产生输出绑定。** 原 capture/RunStart/预约 owner 提供准确原始输入和 fresh capability；实际 worker 的结算路径生成不可由公开反序列化或旧 ACK 重建的完成值，再由原 Generator 生成 V3 请求。`canonical_envelope_digest`、`canonical_trace_digest`、`prepared_policy_digest` 应来自已完成工作的真实 bytes。历史 receipt 继续只能证明原历史，不得赋予再次运行权。
3. **在原 Ledger owner 增加显式 reservation-aware dataset profile。** 从实际 owner 读取 V3 和它唯一的原始 reservation，绑定 reservation record ID、sequence、event/chain digest、input context digest、V3 外层 event digest、objective、run snapshot、trust 身份和冻结 frontier。决定完整 dependency closure 如何进入 dataset preimage，而非允许 caller 自报任意子集。独立域/版本必须覆盖新的语义；旧 V2 profile 保持拒绝 V3。
4. **增加独立签名域的 V3→Memory relation。** 签入完整 V3 和 reservation 身份、三个输出承诺、原 Generator/controller/credential/key/scope/epoch、当前 source policy/revision、source support、consumer/workspace、parameter scope 和 artifact consumer。Decision support 与 Memory source support 是不同承诺，不能强行设为同一个值。验证器从原 Ledger records 推导 expected relation，签名者仍须匹配原 Generator 身份，不接受新 caller 自签相同字符串。
5. **复用已有 Memory source-fit 消费。** 将确切 typed rows 与上述 relation 的来源身份连接，在 `with_cell_head_memory_replay_v1` 的原 Memory 锁窗口内逐项复验。保留当前所有共同授权 grant、分片完整性、actual row equality、预算和原 ModelUpdate lease；不把只读 relation 变成新权限发行器。先做 preview，释放锁后取得外部 ModelUpdate，再重入原 sources；禁止持锁等待 issuer 或把借用工作异步移出窗口。
6. **继续保持跨阶段当前性。** fit、publication、load、FinalUse 前分别读取原 owner 的当前状态。reservation 或 source 被撤回时，历史事实仍存在，新的训练/采用受影响。保存完成记录后 ACK 丢失不得重新授权同一次训练；UNKNOWN 先读回原 owner，不盲目重放。

`InputReservationContextV1` 目前绑定的是一个有界输入 profile，源码明确不覆盖全部七类输入。新接入只能声称覆盖其实际记录范围；若要训练全部 agent/tool 轨迹，必须额外定义并捕获那些原始事件和监督语义，不能把这份较窄 reservation 解释成完整 teacher trace。[原 input context](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4249610f3fd0c564c857e53bde4ba0ab023b8039/codex-rs/hepta-learning-ledger/src/input_reservation.rs)。

### 5.3 最小验收门

| 检验 | 必须观察到的结果 |
| --- | --- |
| 一个真实、明确启用的捕获回合 → 原预约 → 实际 worker → V3 → 新 dataset → Memory rows → 原 fit | exact input、worker output、训练样本、候选 bytes 和各阶段回执形成同一条可复核链；没有测试专用假 caller 替代物理执行 |
| 祖先替换、相同 record ID 的另一条 chain、missing reservation、内层 V2 降级、cross-owner source | 拒绝，且不发布候选、不获得额外运行权限 |
| 原预约非最新头但仍活动 | 在正确原始历史上可接受，不要求错误的“必须最新头” |
| 授权/信任轮换、源 revision 变化、预约撤销、模型 generation 改变发生在 preview 与消费之间 | 根据原当前性合同拒绝或终止新采用，旧完成记录保持可读 |
| 丢失 ACK 后冷读、进程重开、重复请求 | 返回原历史完成身份；不重复物理训练、不重复采用或结算 |
| 新 profile 的完整 records 集、source order、correction/revocation cut、水位 | 从原 owner 确定性重建，拒绝自洽但错误的 caller 重摘要 |

该规格包含真正的新工程工作；本轮 cap 修复和旧 source-fit 测试均不代表这些门已通过。

## 6. Cell 如何真正获得跨用户学习与高效 Neural Circuit

### 6.1 共同坐标先于融合

要合并参数或充分统计量，模型家族必须固定 encoder bytes/generation、tokenizer、输入 mask、pooling/projection、标准化、目标词典/动作语义、样本权重和正则化定义。共享一个产品模型名不够。不同大模型的 hidden 坐标、层宽、tokenizer 和动作语义并不自动一致；需要在共同 student 上蒸馏，或显式训练投影/adapter，并测迁移效果。

当前共享 Encoder 的机制有现实价值：同一请求一次编码，让多个轻量 head 读取同一不可变 feature slice，可避免重复编码与每 Cell 拷贝。它还没有证明每增加一个 Cell 就增加一份独立能力；相同特征和重复数据可能只增加冗余。

首个能力闭环应固定一个监督目标和模型家族，在 A 用户获准轨迹上训练，用未参与选择的 B 用户/任务家族进行冻结评估，再在真实后续请求中加载同一个 candidate。应同时报告旧任务保留、错误率、成本和失败样本。随机拆分同一用户的相邻 turn 不能充分检验跨用户泛化；持续查看同一 B 集挑选候选会把 B 变成选择集。

### 6.2 通信和路由的工程目标

建议以任务独立收益减去完整执行/通信成本来评价图，而不是最大化边数：

\[
J(G,\theta)=\mathbb E[U]-\alpha C_{\rm compute}-\beta C_{\rm bytes}-\gamma C_{\rm latency}-\delta C_{\rm retained\ state}.
\]

每条消息需要版本化的表示、发送方模型身份、适用任务、大小、deadline、预算和失败语义。高频 token/state 通信尽量留在同设备或低延迟计算组；跨 WAN 适合较低频结果、压缩特征、同坐标统计量或参数更新。让每个 token 等待地理分散节点会把尾延迟放入生成关键路径。先做稀疏 top-k、允许 abstain/超时退避，再根据可重复收益增删边。

### 6.3 必须冻结的比较矩阵

| 对照或干预 | 识别的混淆 |
| --- | --- |
| 最强单 Cell、固定图、随机稀疏图、学习图、扁平 ensemble | 图学习是否胜过简单组合，收益是否只来自更多模型调用 |
| 同训练数据、teacher 成本、前向/更新调用、通信字节和截止时间 | 是否将额外计算伪装成组织结构优势 |
| 冻结参数后删消息、置换消息、跨任务替换消息、控制消息长度 | 正确信息是否对优势有因果作用，是否只是额外 prompt 或身份提示 |
| 随用户数/Cell 数的质量、保留、P95 延迟、带宽和失败曲线 | 非 IID 增长是否带来净收益，何处出现协调成本反转 |
| 断开 teacher，保留固定 student/circuit 权重与预算 | 是否形成独立模型能力，还是运行时仍借用外部强模型 |

用户数量带来数据和算力机会，同时带来任务分布差异、重复、噪声和竞争；“自发涌现”需要上述曲线支持。main 现有 TaskFlow 图的存在，或 HCSN 固定隐藏网络的有限正例，都不替代这组验收。

## 7. HIA 现在有用到哪里

最新 HIA 分支已经是可构建、带实际 Rust owner 对照的组件系统，不能写成只有语言设想。[README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/84bd4e794cc0a95d8a3caed2eaee9ad65b16d360/hia/README.md)、[toolchain](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/84bd4e794cc0a95d8a3caed2eaee9ad65b16d360/hia/toolchain.json)、[verification](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/84bd4e794cc0a95d8a3caed2eaee9ad65b16d360/hia/verification.json) 固定 compiler 为 Hepta `0de5657a80f96b138525ac7ee9ce11712a83a10d`。

| 项目 | 当前证据 |
| --- | --- |
| 模块 | 40 个 build modules：37 opt-in caller kernels、3 oracle-only |
| ABI | 38 borrowed-buffer profiles、2 scalar profiles；8 build owners 共 37 links |
| 最新组件 | 文本输出/truncation/helpers；其余包括 patch、模板、字符串、stream parser、network policy 等 |
| 新组件原始对照 | 1,547 public calls、1,037 observations 的完整输出相符；1,224 raw ABI calls 通过 |
| 原消费者 | native 332、default 328 通过，均零 skipped；两个选择重叠，不能合计成 660 个独立测试 |
| 未闭合状态 | 15 能力组全未闭合：13 pending、2 partial；完整 workflow、安装、平台、产品、性能和默认 release 资格仍缺 |

`whole_codex_rewritten=false`、`workspace_qualified=false`、`performance_qualified=false`，default Rust dispatch 仍然启用。native39 旧完整 workflow 的失败历史还保留；native40 组件通过不能抹去旧失败，也不能自动授予当前全 workflow 通过。

对原目标，HIA 最有价值的位置是实现明确的 Cell state/message ABI、有界资源、确定数值语义、编译可复核算子和精确工件身份。还需实际加入神经核、矩阵计算/布局、必要的设备后端和通信路径，并测完整端到端成本。语言不会自行产生正确训练目标、跨模型表征对齐或有效路由。现有 40 个模块不是 40 个已学会 agent 能力的神经 Cell，不能拿模块数当模型规模或神经组织证据。

## 8. 无 BP 与权重编辑：本仓库能支持的最强结论

目前有依据的无 BP 优势候选，是**固定表征上的有界 head/关联记忆问题**。给定同坐标特征矩阵和目标，二次目标可直接求解，也可跨参与方合并统计量。在实数和完整合同相同时，若

\[
G=\sum_i w_i x_i x_i^\top,\quad B=\sum_i w_i x_i y_i^\top,
\]

则合并各方未重复的 `G/B` 再加一次共同正则项，与集中定义同一目标一致。平均已经训练好的参数、逆协方差、不同本地标准化下的统计量，则一般不是同一问题。共享 encoder 一旦变化，旧统计量也不能默认继续使用。

有限精度又增加一层约束：满列秩、未加正则时，2 范数条件数满足 `cond₂(XᵀX)=cond₂(X)^2`。HCSN 原训练 design 已有约 `10^5` 量级条件数，直接转成 FP32 Gram 再求解有明显风险；平方根 QR 等方式可以调查这一真实数值问题。这里是稳定性判断，不提前宣称任何性能实验通过。4096 维完整 FP64 Gram 本身就约 128 MiB，另计右端、偏置、solver、撤回元数据和通信；不能把充分统计量当免费网络消息。

main 的 [Neuron 执行合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-neuron/EXECUTION.md) 将 eligibility 定义为有界局部更新，并明确其不是完整 dense weight-gradient estimator。Cell head 的 Q24 范围和确定算术同样是执行约束，不是通用表征学习已经解决的证明。

直接编辑可解决有明确子空间和监督目标的参数修复；固定编码器读出求解可完全避开 encoder BP。这些结论不能外推为“最新权重编辑普遍替代 BP，训练所有模型都更快”。完整比较要计入 teacher/搜索、特征提取、更新、精度转换、候选失败、保留评估、分发和冷加载，且在同一质量门下对比。隐藏表征不训练的固定网络与完整可训练模型承担的任务不同。现存权重编辑文献的最新外部证据由根任务独立研究，本报告不以旧仓库综述冒充本日文献检索。

## 9. 剩余真实 blocker 与关闭条件

| Blocker | 当前状态 | 可接受的关闭证据 |
| --- | --- | --- |
| 逐 Cell retained token cap | 本轮已修、20 tests 通过；待根任务发布 readback | 两仓相同合同、原正例保持、重摘要负例拒绝、新 bundle 身份明确 |
| Memory 当前来源 → 原 strict fit | e5c1508 的有界桥已通过原生资格 | 集成到明确组合树时维持这些原 owner 语义；不能扩大成全部生产链已闭合 |
| 真正 source V3 profile | 未实现完整接入 | 原 Ledger reservation-aware dataset、完整签名 relation、真实 worker 完成来源与生命周期门通过 |
| 可见 teacher → 正确监督 rows | 仍缺完整生产路径 | 一次真实获准回合生成可追溯样本，未知概率保持未知，进入原 trainer 产生新 artifact |
| 精确候选 → 独立 B 测试 → 后续实际使用 | 尚无完整本轮证据 | 冻结候选和 B 集、独立评分、原 runtime adoption、真实请求加载身份同一条链 |
| 学习 Circuit 的真实净收益 | 尚未建立 | 强基线、等完整预算、删消息/置换消融、未见用户与多 seed 的一致结果 |
| 用户/Cell 数量的扩展收益 | 尚未建立 | 质量/保留/延迟/带宽/失败的规模曲线，而非只增长并发数 |
| 通用无 BP 同质量时间优势 | 尚未建立 | 同模型家族、同任务质量、完整生命周期成本下，胜过强 BP/PEFT/解析基线 |
| HIA 神经训练后端与产品迁移 | 现有组件资格有限 | 实际神经算子/消息路径、原消费者与目标平台通过，完整性能测量 |
| 独立 foundation model | 未证明 | teacher 断开后，在未用于选择的跨域/长时/工具任务上保留和扩展能力 |
| Useful Work 的经济闭环 | Hepta 局部证据不足 | 原订单中同一执行、独立效用、真实采用与一次支付闭合，Chain 侧另行资格 |

持续推进应以这些可测问题为单位：优先原组件的真实接线、已有制品的诊断与修复、满足门槛后的短而明确实验。不能把固定运行 20/24 小时本身当科学进展，也不能用小时续研计划替代当前可以完成的工程工作。已经关闭的小项保留证据，尚未证明的科学命题继续标为未证明。
