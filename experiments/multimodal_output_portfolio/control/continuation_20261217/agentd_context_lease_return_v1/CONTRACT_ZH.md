# Agentd cognitive context 返回边界租约修复

## 固定范围
- Repository: TrillionniumFoundation/hepta-private-ci；研究源 529bfacebcf1f6e5f4027675cf5a700294184c20，tree 57bcd6be46192439a5ea84d8e3afc7e9d407db38。
- 仅改 codex-rs/hepta-agentd/src/cognitive_context.rs 与既有 cognitive_context_hnmf_tests.rs。
- 原件分别 3fc00b99c1f4a63e35712b4307f782179c815471 / 2aa44bc51ffe0c9a36b727bc71123aa99463d3a4。
- 候选分别 1b5ca292b7725d4f08edda8ac59fdd3f3ac078ed / a4be9ba63351396590a31532ad67edad029da762。
- 本包是防御性正确性修复；没有 H、AST、Rust 编译/测试、旧版绕过演示、模型调用、CI 触发或 ref 修改。

## 真实调用与问题范围
1. AgentdState 在 state.rs 的常规构造中拥有 ContextPlanningHostV1；不是新增的外部 issuer。
2. state_control.rs 的 CognitiveContextRevalidate 分支调用该 wrapper；之后保留真实生命周期/代际核验。
3. 原 wrapper 先读取当前 retrieval/ranker 身份并 validate_plan_lease，随后 await core 并直接返回。
4. core::revalidate_with_retrieval_context 会 await owner snapshot、retrieval provider、可选 ranker、最后 owner cut；这些工作可能跨过原发布租约的截止点。
5. 此补丁只在 core 成功之后、同步返回之前重用相同 validate_plan_lease，不续租、不注册新 plan、不改变 owner 当前性规则。
6. validator 的 Instant 在 registry mutex 成功获取后采样，避免把等待该锁以前的时间用于返回检查。
7. 原核心错误仍由 ? 原样传播。返回复核失败沿原 Conflict → AgentdError::Protocol 路径处理；不会使 SQLite store 被标成 corrupt/unavailable。
8. 新结论仅限返回检查时同绑定 plan_lease_key 在 registry 当前登记的租约仍有效。两次校验都重新查询当前条目；既有 register_plan_lease 可按同 key 覆盖，因此不保证并发重新发布时仍沿原 publication 的 expires_at。补丁自身不续租；这不是跨 await 原子租约、不是后续物理 attachment 的未来有效保证，也不能撤回 core 已经发生的读取。
9. 原公共 API/wire/schema、默认 profile、owner、授权 posture 和 DENY_ALL 约束均无源变更；没有声称默认四模态 numeric producer/decoder 或一般 BSDE 已闭合。

## 两项修复后测试
- cognitive_context::core::tests::hnmf::final_use_rejects_lease_expired_during_awaited_core_read。
- cognitive_context::core::tests::hnmf::final_use_preserves_success_while_original_lease_is_current。
- 复用既有 SQLite/HNMF fixture，两个用例各持有独立 ContextPlanningHostV1，无共享全局 registry、sleep、网络或外部目标。
- 测试将自己的期限放入明确未来；到期分支仅由 fixture provider 在 core awaited read 时把该私有期限置于当前 Instant。
- 两例都必须完成 wrapper/provider 与 core/provider 的两次调用；到期例只接受原到期 Conflict，正常例比较完整 CognitiveContextRevalidation。
- 原 434 行测试全文保留，新两叶尚未执行。没有运行原版本，也没有把旧 CI 结果视为新字节通过。
- 候选静态差分共 +141/-3 Rust 行，两个生产替换和一个测试 append；无依赖、特性、构建文件或新模块变更。

## 后续正常工程验证
- ROOT 应先重新核研究头的两个完整前像和规则，再应用两源及审阅原件。
- 取得实际新 source commit/tree 后，复用正常 Agentd 工程门：真实同源 CLI 依赖与短 TMPDIR 如原门要求，whole just test -p codex-hepta-agentd → scoped just fix -p codex-hepta-agentd → just fmt。
- 必需叶应在原 required 集上增加以上两项；测试总数未知，不能用本文猜测数量或过滤掉旧用例。
- 原预算与保护比较保持；若测试/后处理改变源字节，记录完整日志、JUnit、snapshots 和 postimages。实际格式后像不自动获得先前测试的字节覆盖。
- 当前只给验证计划，不生成已固定的 CI event/RUN、不请求额外资源、不触发执行。

## 规则及阅读边界
- 根 AGENTS.md faa57cc0db48123e1011f1eb47692cd3bbbcfc3a 已在 529bface 正常全文核取；实际目录树无 codex-rs/、hepta-agentd/、src/ 的 AGENTS.md。
- 沿已有测试依赖使用标准 assert_eq；Agentd 没有 pretty_assertions 依赖，不为此新增依赖。新 positional numeric/None 传参使用实际参数名注释。
- READ_LEDGER 给出全文与选段的精确区分；目录/旧 catalogue 仅用于去重定位，不代表全仓逐行或全分支语义验收。
