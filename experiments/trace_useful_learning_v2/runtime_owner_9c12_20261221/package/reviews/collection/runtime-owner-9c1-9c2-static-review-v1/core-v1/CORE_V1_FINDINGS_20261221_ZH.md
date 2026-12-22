# §9C.1 core v1 独立静审记录

## 身份与范围

候选为 main `/private/tmp/hepta-ridge-runtime-owner-d01ae8c518bc/candidate-9c1-core-v1/`：MANIFEST 2415 B / SHA256 `b4c97d5aa8928704857abca6f1611f3bdc12878eb237783aff263e1efcfbdc6f`；完整 patch 23771 B / SHA256 `4fc871918a08f3f4ce9e3a7a24b3e59a02487c91dab6d2ba90e99a6781026bed`。7 个文件已完整读取并核长度/SHA，原字见 `source/` 和 [IMPLEMENTER_MANIFEST.original.json](IMPLEMENTER_MANIFEST.original.json)。

两新模块全文审阅，5 个已有模块按完整 diff 及真实 owner 上下文审阅。没有编译、功能测试或修改实施者树。v1 尚不包含 tests 或 §9C.2 slot/journal；不能记录为整体通过。以下两项已及时反馈，实施者确认采用修订，但本文没有预先认定尚未读到的修订已正确。

## 发现一：父 consumer 的取消关闭缺口

新 `shared_ridge_descendant_sources.rs` 入口在 88–90 /109–123 行只于 await **返回 Err** 后 `parent.loaded.take()`。内部首次旧 closure 重建（146–148）经原 `prepare_ridge_continuation_sources_v2` 成功后已将 loaded 归还 parent。随后在 160 或219 行的真实 Memory await 被 drop/timeout 取消时，外层 Err 分支不会运行，parent 仍保留 live consumer。

原 state/prepared.inner 已消费，但不能据此声称本次 parent 也关闭。后续 API 仍有真实 owner 复验；这项发现是生命周期合同缺口，不是已经证明的 grant/verifier 绕过。

最小修复为新入口外围取消安全的 RAII close-on-drop guard，跨越全部内部 await，仅完整成功后解除。target factory 本身已经从首个 await 前 take loaded，末尾才归还，无同样窗口。实施者已确认将补此 guard，并用真实 Memory 驱动取消路径，特别覆盖第一次旧闭包复验完成后的阶段；本审阅未运行该回归。

## 发现二：parent/prepared 未绑定原 Memory composition

`ridge_descendant_target_v2` 的两个新 host 确实从同一个 self.source Arc 克隆；但 self 可以是另一个 Agentd host。v1 CurrentPublishedRidgeParent 没有原 Memory Arc 或 composition token，旧 `check_ridge_parent_current` → `revalidate_ridge_source` 仅从 self 的 store 读 SharedExperienceUse 并比较值。该 use 的 owner/policy/revision/consumer/purpose/expiry/Memory 记录不包含物理 store identity，两个等值 store 可得到相同值。

因此 parent 最初从 A 读出后交给 B host，当前 factory 无法区分 owner composition 已换；PreparedDescendant 也只保留原 snapshot/batches，没有记录创建它的 Memory 实例。Ledger identity 的强绑定不能代替 Memory 绑定。这与协议“不能以另一 Memory store 的同名 receipt 替代”的承诺不一致。

最小方向是在新 9C 私有对象中保留实际 Arc<CognitiveStore> 或等价进程内 identity，factory、parent、prepared 重验核同一实例。冷重开应由真实 owner 重建对象，不能把 Arc 地址写成持久权限。实施者已确认 parent 增加读取时 Arc、factory/prepare 使用 Arc::ptr_eq、prepared 保留并复核同 Arc；实际修订和双 store 负例仍待审阅/资格。

## 其余已核到的约束

- 目标固定 g1/g2/g3 代际，绑定 g1 manifest/head/contract、lambda、ordered schemas、normalization、action-only mask、真实 Ledger/trust/principal 域、consumer/workspace 和 g2 artifact/manifest/payload/head。它不签名或颁发 grant。
- genesis_manifest 只在现有真实 load_ridge/with_head 后保留；没有单靠 manifest flag 构造 parent。
- 新 relation 仍走原 `verify_decision_replay_bindings_v1`，核精确原 Generator；旧 V1 `SharedRidgeSourceV1::from_current` 的 parameter_scope guard 未放宽。
- 新 rows 复用原 `compile_rows`，保留完整 action roster、原 Decision 标签、Q24/schema 检查。原 state 经真实旧来源全重建；新集合与旧集合比较完整语义 key、sample identity、features 和 targets，再按原 g1 contract 重建/比较 statistics。只相等 G/B 不足以通过。
- 旧、新闭包分别当前复验；训练 closure 与 running_g2_source_frontier 分字段。batch、record、row、Memory 源字节和 dataset dependency union 有界。
- 本 patch 没有新增 fit、publish、install、adoption 或外部 effect 入口；原 V1 learner 输入类型不变。

`new_authorization_count` 实际为去重后的新 row-source entry digest 数，不是单独 Decision 签名数，也未必是唯一 Memory grant 数。报告/API 文档应保留该计数口径，避免将 wrapper 数当新增有效训练量。

## 后续

保留本 v1 和发现记录，修订后仅重审实际 delta/更新 pins。§9C.2 的实际 head consumer、journal/witness CAS、容量预留、epoch、部分提交、历史与撤回、冷重开尚未在此候选出现，不能从本记录推导其资格。
