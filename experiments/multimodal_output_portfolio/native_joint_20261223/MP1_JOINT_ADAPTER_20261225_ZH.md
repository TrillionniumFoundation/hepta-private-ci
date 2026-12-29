# MP1 联合估值到生成 owner 的研究资格接缝

本实现把已有经验联合估值原语接入原 MP1 四模态 owner。它关闭的是
**研究资格路径的联合估值 → 合法动作选择 → 等待真实执行确认**，普通 Agentd
生产装配、自然四模态生成器和 learned NDU/FBSDE 仍需各自完成。

## 1. 代码与所有者

- [适配器](../../../codex-rs/hepta-shadow-qualification/src/modality_portfolio_joint.rs)
  和 [集成测试](../../../codex-rs/hepta-shadow-qualification/src/modality_portfolio_joint_tests.rs)
  属既有 `codex-hepta-shadow-qualification`，Cargo registry 归 `learning.eval`。
- [原 MP1 owner](../../../codex-rs/hepta-ndu/src/modality_portfolio.rs) 仍由
  `codex-hepta-ndu` 提供；新增公共类型别名、完整状态摘要、eligibility 和成本只读接口。
- [完整联合估值表](../../../codex-rs/hepta-bellman-operator/src/joint_action_table.rs)
  仍由 `codex-hepta-bellman-operator` 提供，只增加不可变 model/target 身份 getter。

资格库提升原有 NDU、Bellman 和 types 本地 dev-dependency 为普通 dependency。
NDU 不依赖 Bellman 或资格库；没有新增生产反向导入资格库。
`learning.eval` 记录两个实际组合依赖，架构规则、writer/authority 禁止项不变。
这段代码不调用 NDU 的 durable projection writer，不执行外部副作用。

## 2. 实际调用顺序

| 接口 | 作用 |
|---|---|
| `Mp1SessionV1::new(Mp1ConfigV1)` | 原 owner 校验固定 MP1 profile 并扣初始化成本 |
| `session.decision_context_digest()` | 绑定完整 goal、policy、profile、budget、counts、phase、初始/当前 latent 和输出状态 |
| `Mp1StateBindingV1` | 状态 encoder 的结果记录：源完整 owner digest、可复用模型 state ID、encoding digest |
| `FrozenMp1JointContextV1::new(...)` | 核对 state binding、冻结 model/target、scope 和四个显式模态名到 action ID 的映射 |
| `Mp1EmitValueV1` | 独立终端值、来源、context/效用单位/净 reward 合同、完整 decoder 成本 |
| `choose_mp1_joint_v1(...)` | 核对原 owner 完全未变，求完整合法 refinement 表，全部验证后调用原 `choose` 一次 |
| `session.confirm_refinement(...)` / `confirm_emission(...)` | 调用方在实际执行完成后提供原协议要求的确认 |

冻结的 model 与 target 以不可变借用持有，owner 是私有完整克隆；context 自身
可克隆，并提供不会改变 owner 的 snapshot。state binding 必须来自当前完整
owner，不能拿旧 encoder 结果重新绑定新 goal/policy。模型 state ID 与执行
session/version 分开，以免每轮产生新 ID 后丢掉历史支持。

模态映射必须写出 Text/Audio/Image/Video。输入映射顺序任意，但重复模态或重复
action ID 会拒绝。不能直接复用 E64 的 text/image/audio/video 下标；MP1 是
text/audio/image/video。源语义与充分状态仍由调用方定义，digest 不证明 Markov
充分性、encoder 正确性或来源真实性。

## 3. 选择语义与拒绝边界

对每个当前合法 Refine，实际调用
`evaluate_joint_action_table_controlled_v1`。该固定正 eta 的经验备份为

\[
Q(a)=-\eta^{-1}\log\sum_i p_i\exp\{-\eta[r_i+U(s_i')]\}.
\]

reward 与 successor 的配对联合律被保留，当前节点输入是已含软费用的 net reward。
适配器不再减同一效用费用，不裁剪最终 F64 Q，不假定通用 NDU 已被求解。
Emit 从独立终端入口取得；缺失来源不能填零。只有原 owner 判定不合法的动作
才放协议零占位，该零不参加比较。

`Adaptive` 评估全部合法 refinement；`Clean` 只 Emit；`Committed` 只评估计划
当前指定的 refinement，计划结束后 Emit。任何合法动作缺模型支持、缺
continuation、数值失败、整表结构预算不足、取消、超时、owner/state/Emit 失配，
都会在改变 session 之前返回错误。成功后只进入 AwaitRefinement 或 AwaitOutputs；
预测 successor 不会被当成真实执行确认，也没有免费退款路径。

## 4. 成本与范围

MP1 保留注册研究 profile：总预算 351232 MAC、初始化 3584、四路 decoder 合计
330240、单次 refinement 8704、最多两次。owner 物理扣费一次并保留全 decoder
reserve。这不是自然大模型的实测完整成本。

返回记录包含完整前后 snapshot、选中动作/效用/成本、联合表、独立 Emit 来源、
context digest、估值/选择实测纳秒和 `DENY_ALL`。实测字段排除冻结、训练、encoder、
实际 refinement/decoder 与传输，不构成完整 episode 延迟或 latency reserve。
结构 work units 也不是 MAC。沿用原 owner 的 `1e-12` tie tolerance，它不是
数值误差界；原估值仍不提供 numerical/population error bound。

## 5. 验证入口与仍开放的验收

从 `codex-rs` 执行相关 target：

```sh
just test --locked -p codex-hepta-ndu -p codex-hepta-shadow-qualification
```

八项新增测试覆盖：四个具名模态分别获胜、联合相关性改变实际选择、同 latent
但不同完整 owner、旧 state binding、Emit 的 context/单位/合同/来源/成本/有限性、
缺合法支持或 continuation、Clean/Committed 的真实确认握手与 decoder reserve、
整表预算和取消失败时整个 owner 不变。这些是可执行接缝测试，不能替代自然媒体
任务、全模型训练、真实延迟、强基线、rare-event coverage 或生产启用证据。

上面的命令是复现入口，实际通过结果以本轮固定源码的保存日志为准。旧布局的
测试结果不转用为迁移后布局的测试证据。依赖变更还应检查 Cargo/Bazel lock、
受影响 crate 的 lint/format 和 `scripts/hepta-docs.py verify --profile development`。
所有原始架构禁止项仍生效。
