# Strict SourceSet ModelUpdate v2：Neuron owner 侧独立只读审查

本审查由 SourceSet durable Neuron 切片实施者独立阅读 Agentd v2 新增源码完成。没有修改适配器源码，没有运行编译、fmt、Clippy 或测试；没有把 Neuron 已有 428 pass 转移为新组合资格。

## 固定输入

三份新源从 `/home/qian-qi/hepta-strict-model-update-recovery-5362-wsp1/v2/source/codex-rs/hepta-agentd/` 完整读取：

| 路径 | SHA-256 |
| --- | --- |
| `src/cell_head_source_set_model_update_lease.rs` | `4a157ffc4cd640642561cb65e5eb8d8f549d782c45d52d6d73db865f9764f781` |
| `tests/cell_head_source_set_model_update_owner.rs` | `ea5d27a3eeb55090377da320e3fefaf31a18fda2d2080357df546d4b8455abf6` |
| `tests/support/cell_head_source_set_model_update.rs` | `9a21f377191311c16e956ed35f52d613765687b9437c7b1cb121ab20c7dce42a` |

实际 Contracts `authority_lease.rs` 对照 SHA-256 为 `970c90c5a86c801211f170e0749b5b064c47e9a97580ff17a3cb33163a8e0fb8`。实际 Neuron 入口是 Stage4 `final.json` 的 24 个源码哈希，完整输入树 `bee3a0bb3f8f9635eccdf076f7e69b9052b69211`；其中 Use/Preview 构造私有、journal 的真实 run、codec 与 source cover 均使用这一最终字节版本。

另完整读取 `integration_exports.patch`（SHA-256 `b4f70add9df1b957ac07a87403db59cf38f07c91dcd164a7f558ad4b430231c5`）：仅在既有 raw model module/export 旁增加一个 private module 与两个明确 public export，共三行，没有改 raw export 或其他生产调用点。组合 lib SHA 由作者清单绑定为 `a37328971a3b8f40e5ce805a0b6078a7d2caaea81e94afd51653232469cc2f8b`；本审查读的是精确 patch，不声称另外下载全 lib 验证该 hash。

## 核心结论

**在声明的 model-authority 切面内未发现 P0/P1 功能阻断。** 新 operation 与 destination 独立，原 raw operation 不因此获得 strict 权限。binding 由 Neuron 的私有 Preview/Use 取得，而不是任意 caller digest 或冷 JSON；payload 直接绑定完整 use。scope 又明确列入 material hash、原始来源覆盖与所有 owner/数值预算，避免只绑定一个不完整的外壳。

适配器的 `read_model_update` 只返回公开 observation 并丢弃其临时 token。真实 fit 使用 `with_model_update` 获取新 token，从同一个 `token.lease()` 借用完整快照生成 observation，再调用该 verifier 的 `with_verified_use`。没有另行 `read_lease` 带来的快照竞态，也没有从公开 receipt 重建 opaque capability。

Contracts 的 `with_verified_use` 在实际 ConsumerEntry 重新验证 owner Arc、binding、当前时间、完整 lease 与撤销状态；检查结束后释放 registry 锁，再执行有界同步 consumer。Neuron 在这个闭包内比较 admission 时的完整 observation，冷验材料，执行实际 `learner.propose`，检查结果与 artifact，编码并 persist completion。新的 epoch 即使重签同 ID/revision，也会被 journal 在 propose 前比较拒绝。

## 回归的区分力

- `FinalEntryExpired` 将 fixture clock 设为第二次后续读取时到期。第一次是 `verify_use`，第二次是实际 ConsumerEntry，确实覆盖“前读有效、实际入口过期”；不是仅让 admission 提前失败。
- Changed-authority 的五种变动检查预期错误、consumer entries、source reads、无 attempt/artifact 和完整 journal bytes 不变，随后冷开 UNKNOWN 不可再次 admit。epoch 重签的 entries=1 是正确语义：进入 consumer 后、fit 前被原 observation 拒绝。
- 22 类输入变动不只断言摘要不同，还要求原 model lease 拒绝并保持 Empty。GrantCover 移除的行仍被其他 coauthor 覆盖；MissingCoauthor 也仍有全量数值覆盖。另给变动材料明确 fixture source permission，使失败归因于旧 model lease 的完整绑定，而非较早 source 拒绝。
- 三个 grants 与两个 contexts 故意不同数量，一个 grant 跨全部 context，验证 context 与 grant 没有被强制一一对应。
- 公开 forged readback 可让人为 fixture admission 写 UNKNOWN，但无实际 lease 时真正 `with_model_update` 拒绝，entries=0，无拟合。这说明 receipt 不是 consumer capability。
- `RevokeAtCompletion` 在真实 witness 的 sequence=2 CAS 内检查 consumer active 并撤销 registry lease；如果 completion 被移到消费闭包外，断言路径会拒绝。它还验证 entry 后撤销不会抹掉已完成的持久事实，与 Contracts 的既有线性化点相符。
- 正例使用真实 identity encoder、SourceSet、逐来源 retention、ridge learner、file journal 与 witness。父 action 输出为零，训练/保留 target 为 action0 且特征为正，正则拟合改善两组保留损失在数值上可达；没有看见依赖不可达 Candidate 的明显断言。实际结果仍以新组合 native gate 为准。

## 明确未关闭的边界

source consent、时钟和外部 frontier 是标明的 fixtures。本 patch 不认证原始 row provenance、不替 Memory 签发训练许可、不发现未知共同权利人。宿主必须在 encoder/moments/preview 等预处理前有真实源权限；顺序 source reads 与 model consumer 不是跨 owner 原子事务。

lease 可为同一 binding 再获取不同 token，token 一次消费不是全局工作计数器。UNKNOWN 防重训依赖宿主持续路由到同一个 original journal 和独立 witness；不能把改 file path 或新 witness 说成合法重试。

material/frame/solver 各预算覆盖不同对象。adapter scope 序列化、克隆、预处理及整个宿主峰值 RSS 不因存在这些字段而成为已测费用。Candidate 的 DENY_ALL、冷 artifact 数据也不产生 adoption、FinalUse 或 PoUW 权限。

尚需 root 唯一 native gate 对最终组合源执行实际编译及相关 integration/Contracts 回归。此报告只提供静态审查结论，不预报“5 项已通过”。
