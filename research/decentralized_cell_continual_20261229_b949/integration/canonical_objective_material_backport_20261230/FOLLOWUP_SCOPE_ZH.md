# 后继预算范围与本次验证边界

目标固定为 `0d20b798efef7537781ee0dc15c8a0557014375a`，复用源固定为 `f564ad396e3142fa306b6a40305c6c24b33f539d`。预算和动态 selected evaluation 仍由独立后继变更负责。

## 依赖和生产变化

Agentd Cargo.toml 同 blob `75b207828f8d29d9eab70aed62ece44ddbf05337`。两提交的 hepta-objective/src、hepta-intelligence/src、hepta-prompt-optimizer/src 条目逐项同 blob。hepta-learning-ledger/src 仅三个测试文件不同，RunStart 生产类型相同。Prompt 主实现仅多 registry-read 模块及导出。本次无需依赖升级。

| 生产文件 | 作用 |
|---|---|
| objective_canonical_input.rs | 私有构造的借用材料；完整 record/publication/admission 和原始三项输入核对 |
| prompt_runtime_registry.rs | 原 live owner 的非阻塞读取、精确预期镜像、实际时钟下的有界枚举 |
| objective_runtime.rs | 原发表、journal 回读和当前信任校验之后交付材料 |
| state.rs | 原当前性 gate 后调用 provider；核对实际返回输入后继续原 admission |
| intelligence_ingress.rs | build_published 默认委派原 build |
| prompt_runtime.rs | 登记 registry-read 模块和 API |
| lib.rs | 导出两项宿主 API |

现有 intelligence_product.rs 的额外改动只有 cfg(test) 导出；其测试文件复用原 fixture 生成明确未准备好的 invocation，证明替换在 runner 前被拒绝。没有复制伪就绪七 owner 输入。

## 幂等重试和当前性

ObjectiveRuntimeHost::submit 保留原 envelope、宿主 profile 和由真实认证 issuer 构造的 context，持久发表后从原 journal 取得完整 record。非零 digest 不是授权来源；授权仍来自原签名、宿主和 owner 路径。

幂等重试复用原持久 record/publication，但本次 context.now_unix_micros 可以更新。不能强制它等于原 admission 观察时间，也不能把新 context 重贴为旧时间。provider 返回值必须等于本次真正收到的 context。

Prompt registry digest 必须等于 RunStart 所绑定镜像；枚举还核对完整 revision/frontiers、实际 objective 和 model tuple。历史调用者时间不能复活已过期 realization。观察不授予最终使用、选择或部署权限。

## owned material 与统一预算的最小后继方案

robust 的 AgentdCanonicalObjectiveWorkV1 复制已经准入的 envelope/profile/context/publication/record，保留相同 Prompt owner Arc。这部分可独立复用，不需要 CommittedRun 或 Cell V3，但它本身不提供预算。

完整预算接通必须同时做到：

1. provider 执行前预约原 runner 的 worker permit，以 durable objective 截止和签名有效期中更早者建立上限，保留 wall/monotonic 两种约束。
2. owned material 进入 bounded blocking worker；超时和取消后，已开始的同步工作仍持有 permit 直到退出。
3. provider 返回后取得 request 总预算，并从 provider 开始前的原起点扣减，不能重新计时。
4. owner preparation 继续传递同一个预算和 permit，避免二次预约和独立 timeout 重置。
5. prepared run/context 截止不超过 durable 截止；最终写锁和 context 附着之前重新读取真实时间，校验原预算。

可复用 intelligence_invocation_budget.rs、intelligence_deadline.rs、objective_deadline.rs；适配现有 Arc<dyn AgentdIntelligenceInvocationProviderV1> 即可，无需 InvocationSource/RunPorts。除 helper 外，runner、prepared outcome 与最终 admission 都有实际调用点变化，所以不能包装一个 timeout 就报告统一预算闭合。

当前目标 require_current_run_start 重验 AuthBus、generation/fence，但没有 robust 新增的 durable-objective deadline 检查；同步 provider 也不在 runner 总预算内。这些既有时效缺口未被本次材料相等检查关闭。

## 评估与 committed-cell 边界

目标原有 AgentdSignedEvaluationV1/AgentdEvaluationSessionV1 按实际 candidate、context receipt、snapshot、当前 evaluator owner 和 activated trust 验证签名。本次保留了这条路径。

目标缺少 AgentdSelectedEvaluationPortV1。独立后继应在实际选择和 context 编译后取得 use attestation，拒绝双来源冲突，避免重贴候选标签或每次在线调用重新窥视 holdout。root 正在独立回补 evaluation/product/runner；本分支不提前引用尚不存在的 API。

目标没有 robust 的 AgentdCellStageV1、Sparse/MEM/V3 committed-stage 及 CommittedRun 调用栈。直接复制 run-binding DTO 会依赖缺失 owner。材料入口、动态评估、真实 committed cell 各有独立验证要求。

## 新增回归清单

| 测试函数 | 真实覆盖 |
|---|---|
| canonical_objective_handoff_uses_real_publication_and_exact_retry_stays_unready | 真实 socket、签名、WAL 回读、精确重试、撤回及坏输入 |
| canonical_objective_handoff_keeps_half_configuration_and_production_closed | 半配置与 Production 未部署 owner 仍关闭 |
| canonical_objective_handoff_rejects_provider_returned_substitution_before_runner | 原 envelope/profile/context 替换在 runner 前拒绝 |
| legacy_provider_build_delegates_and_cannot_substitute_published_inputs | 原 build 默认委派仍受材料一致性约束 |
| signed_objective_enumerates_original_prompt_owner_and_rejects_changed_publication_inputs | 同一 Prompt owner、registry/model tuple 绑定及实际撤回 |
| registry_read_and_bounded_enumeration_use_actual_admission_and_reject_revocation | 实际注册/准入正例、镜像变化、有界枚举和撤回 |
| registry_read_refuses_empty_busy_and_poisoned_original_owner | 空 registry、写锁占用和污染 owner |
| current_enumeration_cannot_backdate_an_expired_registered_realization | 真实时钟阻止过期 realization 复活 |

本地有源差异、whitespace 和 Git 全文回读证据。Rust 编译、fmt 与测试待统一 Mac 队列；没有模型训练或质量改进结果。原四 seed 的 560 维/256 输出 Python 诊断也不符合当前 native campaign 的 64 维/16 action 上限。
