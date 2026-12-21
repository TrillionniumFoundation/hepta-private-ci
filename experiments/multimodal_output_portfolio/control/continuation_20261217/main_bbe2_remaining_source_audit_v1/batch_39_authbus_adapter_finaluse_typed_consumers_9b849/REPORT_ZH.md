# Batch 39 全文静态审计：AuthBus / Bao / supervisor / 跨语言类型消费者

## 结论与实际范围

本批已完整阅读固定 `9b849ab60cb26677831b3fcac409317093e9585e` 的 50 个新路径，765,075 字节、21,227 行。181 次实际显示记录中，175 段完整阅读、6 段被工具截断并保持零信用；另用 6 个新身份的完整显示精确补回。完整读取不等于项目已运行，本批没有调用 H、模型、编译器、项目测试、外部 provider 或 Git ref。

确认三项普通正确性问题：completed provider 观察的 evidence 错误出口丢失 settlement 关联上下文；lease registry 全文件 writer/reader 容量合同未闭合；B3 qualification 在正常重复 Unknown status lookup 后不能完成后续成功对账。最小修复设计与正常回归要求分别在 FINDINGS.json、FIX_REVIEW_ZH.md 和 GATE_PLAN_ZH.md。没有预填 patch、测试通过或部署状态。

本批一个正向产品链结论是：Bao settlement 路径确实按当前 issuer 注册读取后再提交 AuthBus settle，而不是只使用旧 admission metadata。另一方面，B3/B4/B5 qualification、G5 trust、supervisor intent 恢复和 generated numeric profile 都不能替代真实多模态 encoder、全局递归 NDU 求解或数值 weights 的训练/加载。

## 固定版本、正式覆盖与候选覆盖

| 项目 | 状态 |
|---|---|
| 固定源码 commit / tree | `9b849ab60cb26677831b3fcac409317093e9585e` / `87bc796d1993c52fb13ebd1a45edd7b0cc446af2` |
| 原始全树 | 12,636 blob，1,671 子 tree；完整树元数据 `dd2065c4d76fe919e0f649046336ae1fd76b380a` |
| 已获 ROOT 正式接收 | B34：固定树 1,693；DD25 快照 1,695 |
| B34 ROOT 原回执 | `ec75e90021fb53ba63cb9797d88f2883cf0a8ef0`；DD25 `29b1c588b9c7a782473e37bed4c34165f5f323bb` |
| B38 冻结候选前置 | 1,893，原 coverage `8e92ea38a5052065a347fa4695605f7f3e2ebec7` |
| 本批候选精确并集 | 固定树 1,943；DD25 快照 1,945，须 ROOT 独立接收 |
| 等待正式接收 | B35–B39；不把候选计为正式完成 |
| 候选并集后仍未读 | 全仓 10,693 路径；Hepta 目录 256 路径 |

DD25 是 `dd25ea192c1be82044066706d38d894f74865ee6` 的固定快照。ROOT 另观察 main 已前进到 `7e6060e2290d126527565933ba74a50836990ed0`，相对 DD25 四个 native terminal capture test 路径变更；本批没有执行向这个新 main 的 coverage 转移。

B38 的冻结历史原文仍保留其当时正式 1,643/1,645 与 B34 pending 的表述；本批追加 B34 正式 pins，不回写旧文。类别新计数为 implementation 28、test/support 15、path-marked generated 3、分类待原合同核对 4。合并此前 13 个类别未决后共 17 个；路径覆盖与 blob 身份精确，分类余量只作部分统计，不宣称精确分类已闭合。

## F39-01：completed observation 之后保持错误上下文

`codex-rs/hepta-bao-adapter/src/https_consumer.rs` 原 blob `2fc9ce3431897ee1a9bce4485fc5d8a230a05066`，509–558 行 `settle_observed` 接受 reservation 和 Option receipt。519 行 trusted_time producer 与 531–537 行 settlement_evidence producer 的 `?` 直接传播错误，绕过同函数后面三个 `SettlementPending` 转换出口。

这使正常 provider 已完成时，本来可提供给调用者的 reservation/receipt 关联在这两种 producer 错误下不一致。持久 DispatchAttempted 仍是保守状态，不能把它说成已释放 quota 或允许再次 dispatch。750 行 tests 全读；其正常证据 producer 总能成功，既有成功和 timeout 场景未覆盖这两个错误出口。

窄修复采用已有 `SettlementPending`，不引入新权限或重试：只保留同 reservation_id、同 receipt 和原 control_error。普通回归应让受控 evidence producer 在已经完成一次正常 provider/consumer 后分别返回错误，检查上下文、调用次数和保守 quota。详细设计已给出，未产生 postimage。

## F39-02：持久 lease registry 的完整 byte budget

`lease_lifecycle.rs` 原 blob `858b486ee74ba22073727a1d5c94d5e4e466e99c`，160–170 行冷读最多 8 MiB；477–520 行仅检查 operation/lease 数和单条 metadata。523–540 行 Unix writer 与 `lease_lifecycle_windows.rs` 74–95 行都序列化完整 state，却没有同一个完整文件大小不变量。

单条与条数上限不能推出 8 MiB 全 JSON bound。该判断来自静态接口不变量，未生成大载荷、运行容量复现或操作现实云 lease。普通 growing registry 的后继设计应在 admission 前验证 projected serialized bytes，并为已有非终态义务保留终结余量。

不能把简单的 persist cap 当已完成修复：它可能在 operation 已 admission 后阻止 terminal reconciliation 落盘。预留公式、历史增长与错误原子性还需后继实现/证明；本批明确保持这个 blocker。两平台是同一项，不重复编号，也不把这份 metadata registry 的存在说成真实 cloud owner 已接通。

## F39-03：B3 qualification 的持续 status lookup

`authbus_b3_adapter.rs` 原 blob `010da488a4c5dc0fbc565f7f4caea2ba513dcd7f`，954–990 行把一次正常查询取得的 Unknown 投影为 `LookupRetryable`；`authbus_b3.rs` 原 blob `4e765aa4f04bb3d18b01132c0d1b8e57d983e11b`，287–313 行将其从 Reconciling 转成 Backoff。下一次 status 成功时，adapter 只处理 Indeterminate/ManualRequired 的前置状态，Backoff 不接受 LookupRotated。

这仅是 opt-in 内存 qualification 模型的功能缺口。已有 `authbus_b3_adapter_qualification.rs` 414–449 行覆盖 initial Unknown 后第一次 status 立即成功，没有覆盖中间仍 Unknown。

修复应保留可继续 lookup 的明确 hold，任何 hold 仍执行原 callback fence 校验；不能以无条件早退绕过 fence，不能用新 claim/refresh/rotate 替代查询。若新增事件还需核 wire/exhaustive consumer 兼容，本批没有假装已选定 postimage。普通回归菜单与 feature gate 已列入 GATE_PLAN。

## 产品消费者的事实边界

Bao final-use 调用链是真实 HTTPS/consumer 代码，而默认 legacy secret resolution 仍返回拒绝权限的 metadata。真实路径在消费前后使用外部 authority、独立 approval/revocation 与当前 owner 条件；adapter 没有独立签 trusted-time/settlement 的生产权利。

AuthBus B1/B2 描述 fixed route、status、quota 与资源广告；不是 OS peer 验证或当前云资源实测。B4 的 weighted-EDF/五维 quota 是 qualification；B5 的 Vec WAL 和显式 fsync witness 是本地模拟，不是物理 crash 实验。CALLERS manifest 测试核声明/pin/路径，不运行所引用产品。

G5 trust 的独立 policy、allowedsigners、revocation 和 exact head 验证是已有标准库/工具的正常集成，READY 与 SIGNATURE_VERIFIED_NO_AUTHORITY 仍不产生 acceptance/promotion 权限。supervisor grant 另核当前 control revision/lifecycle generation/authority epoch；signed intent 恢复绑定当前 unresolved intent。NoProcessDriver 的测试不启动任何数值 forward。

JS/Python/TS bindings 是 ID/profile/authority metadata 与 grammar，Q32 相同 scale 不等于舍入兼容。JS profile exact membership 问题仍归原 B38 F38-03，本批仅增加其 Node/TS 消费者完整覆盖。registry benchmark 测 identity/digest lookup 且 acceptanceThreshold=null；它不测 encoder 或 HIA tensor。

## 与用户研究目标的直接关系

50 件内没有 raw text/audio/image/video encoder、训练 optimizer、四模态 decoder 或全局 NDU 数值求解器。它们改善的是未来训练/推理外层的真实资源消费与控制恢复合同，不能用新覆盖数量替代模型功能。更细逐步映射见 TRAINING_CONSUMER_CHAIN_ZH.md。

ROOT 已另行实际完成 F36 两件普通原生修复的格式化、6 个 std-only 构建及 110 项 CABI/forward/checkpoint 回归，并推 commit `931df310d043ead54407973eebf966990f69ea6a`。本批原样记录 ROOT 通知及 RESULT/回归 pins，未独立启动/回收该运行，也未把它外推成新多模态训练。

## 可审交付与下一范围

SOURCE_IDENTITY_MANIFEST、COMPLETE_READ_LEDGER、REJECTED_READ_LEDGER 和 SOURCE_READ_NOTES 给出每原件、每完整段、所有拒绝/替代和逐文件语义。SOURCE_REVIEW_MATRIX 是便于人工审阅的表。六件 context 只有 gate/调用链引用信用，不额外增加全仓覆盖。

所有新正文采用 normal Git create_blob 后完整 fetch 对比；原件保持不动。若本地 executor 未恢复，local_exact=false 与 materialization pending 会保留；不拿预期 Library 路径当已落盘。本批纯元数据 verifier 仅校字节/hash/行域/路径集合/分类余额，不能证明项目功能运行或替代 ROOT 的独立接收。

下一固定 Batch40：50 个未覆盖路径、263,917 字节，包含剩余普通 Hepta source/fixture 和实际 Cargo/Bazel wiring。两个旧 prompt test blob 与 DD25 新 blob 不同，下一批不得自动迁移其信用；NEXT_SCOPE_PLAN 已显式标出。继续原始来源与完整语义审计，不执行项目或密码分析、网络复现。
