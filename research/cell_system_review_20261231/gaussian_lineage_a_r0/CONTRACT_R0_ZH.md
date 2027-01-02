# Gaussian 单目标迁移 genesis 与持久 lineage：R0 完整合同

状态：仅源码设计与静态审查；Rust、native、adopt、dispatch、ref 均为 0。本合同不改变冻结的 fence12、typed prior7 或 source-pair R1。数值迁移和 ACT 尚未获得正式运行资格。

## 1. 已读原件与必须保留的边界

固定生产父为 63760bf8ee7ed802cf9b81ad2df54ad2224025ac；该父 Neuron src tree 为 f06b4348307e2058af0d28b534f1386ec05716a8。依赖候选必须显式列为 prospective，不能称已合入或已测试：

- fence12：胶囊 25c891699b8aef10ce3880b7cff52ac80b485aa9，完整 12 候选 / 6 父像；tag10 只绑定真实 Gaussian Committed return 的当前 checkpoint，公开 receipt 为 DENY_ALL。
- typed prior7：胶囊 7c2377333f478e62be3000c8146fd11a68a85abc；21,072 B request 和 17,648 B reply 是数值字节合同，不是调用来源、选择或采用许可。
- source-pair R1：原私有导入为 crate::cell_journal_codec::gaussian::RETURN_TAG。它完整 replay 共享 suffix，但仅认可 RETURN、同 model、predecessor cursor+1。不放宽此 V1 方法。
- 原 cell_journal_genesis.rs：accca6f6e2add8628b596ddaa3c2ae194e339c4f；read_retained_payload 要求 2..=64 个目标。单目标不传重复目标，不修改其基数。
- 原 cell_gaussian_checkpoint.rs：c0b28161d80def0751bf00a544fa54c5437fe4e5；19512 B，HPTAGC01，sequence=frame.cursor+1；cursor=0 当且仅当 predecessor=0。
- 原 cell_owner_gaussian.rs：85ccafc551047f56919eb193799d371124e8a485；成功、取消、过期的 owner revision 都递增，只有 Committed 替换 checkpoint。failure49 同样不能让 revision 充当 cursor 或 E。
- 原 cell_journal_codec.rs 的 MAX_FRAME_BYTES=131072；整个 File journal 上限 64 MiB / 65536 records，写入走原独占 LockedFile、sync_all、独立 witness CAS，再回 ACK。
- 原普通 witnessed_checkpoint / parent fence 使用 CellDecisionReceipt lookup，不能承接 Gaussian。

新候选先从上述完整父像作受控叠加，不写 HIA agent 的 prospective19 目录。最终组合前逐路径合并，而不是直接覆盖 journal/lib/tests。

## 2. 三个不同的权威边界

(1) 数值内容：公开 GaussianPriorMigrationRequestV1 / ReplyV1 只能验证完整字节和结构回显。任意 caller 都可构造数字，decode 成功不构成 trusted result。

(2) 持久 source：必须再次借用原 source journal；读取其当前 witness、完整 source snapshot、真实当前 origin、pending、source fence。公开 source-pair、fence receipt 或任意 DTO 的副本均不能替代这次借用和检查。

(3) 采用：仍属于原 artifact/selection/route owner。新内核不产生 selection receipt，不从非零 digest、用户声称 E、布尔 approved 或数值成功生成采用权限。

本片不建立新 registry、Map、控制 actor 或副本 writer。正向 genesis 的内部入口只能消费不可公开构造的 admitted migration 材料，材料需同时绑定原 owner 选择和原合格 worker 的完整正常 return。当前并不存在可用于 prior 的已合格生产 issuer，因此本片不会提供 public from_reply/open_from_bytes 入口，不接 default caller；结构测试可以在同私有模块构造夹具，必须明确不证明实际采用权限。后继真实 issuer 必须单独审查和运行资格。

## 3. 事件与数值状态分域

新增私有持久 lineage，不修改旧 HPTAGC01 或 RETURN 的含义：

- Returned(Seed/Observe)：源自原 admission + 正常 return + Committed；记录原 operation/semantic、before/after checkpoint。Seed 的 cursor=0；Observe 仅 cursor+1、history 增一位、clock 严格递增。
- Migrated：源自独立单目标 genesis，记录原 source header、完整 fence request/anchor、source origin、migration operation、proposal、old/new model/definition/generation、request/reply、目标 genesis identity。cursor/history/clock 原样保留。它不是 RETURN，不进入 gaussian_receipts 冒充 observation。
- 当前 owner revision、shared journal anchor、numeric sequence 和累计编辑次数 E 全部单列。目标初始 owner revision=1 表示 genesis 事件；numeric sequence 仍为旧 cursor+1，可为 1..65，绝不复制事件 revision。

提供新的 origin-aware source 读取方法；V1 source-pair 保持严格。新读取仍完整 replay 原 File 的所有共享后缀，恢复 stream position，最终比对 live snapshot 与独立 witness。返回值只作观察。当前若是 Migrated，来源为 genesis；后续 Observe 的直接前驱可以是迁移 checkpoint，而历史 t−1 不能由相同 cursor 的 migration parent 冒充。

## 4. 可信 E 与每个前缀

E 不来自新方法的 caller 参数，也不从 generation 或 owner revision 相减得到。它只来自原 journal replay 的私有状态：

- 原普通 Gaussian journal 的实际 Seed Committed 初始化 E=0，并绑定该 Seed 的完整 checkpoint / root lineage；缺 Seed 或未知旧 genesis 不推断为 E=0。
- Observe 成功保持 E；取消、过期、失败保持原 checkpoint 与 E；旧 reset 仍按原 source invalidation 契约处理，它不能携旧 posterior 冒充新 Seed。
- 每个新 Migrated genesis 使用已经验证的 source E，checked_add(1) 得到目标 E。拒绝 overflow，不接受重新标记 E=0。
- 每次迁移检查 cursor<=64 且 5*E_new <= 12+3*cursor；从实际已经通过各历史前缀检查的 source lineage 归纳。Observe 只增加 cursor，不能补救此前非法前缀。控制证明的 40 是 t=64 的算术上界，不是 40 次生产迁移许可。
- 既有 one-edit HIA 的范围不因此扩大。当前结构候选无有效生产 issuer；未来是否允许对已迁移 frame 再调用，需要独立数值/原始来源资格。即使该资格尚未提供，lineage 仍保留真实 E，不能归零求过门。

为避免把新 lineage 误写入旧记录，新增值由原 Seed/Observe replay 重建；Migrated 的值必须由专用 genesis 验证得到。无 origin / 缺上游原 owner 的 cold open fail closed。

## 5. 源 plan、fence 与跨文件次序

原 source plan 是只读准备，不冻结、不 dispatch。完整 proposal domain 至少绑定：

source scope/header/observed shared anchor/definition/frontier/epoch/revision/checkpoint；source origin/root lineage/E；migration operation；完整 old/new 1712B model；完整旧 checkpoint；完整 numeric request 与待采用 reply digest；目标 scope/definition/frontier/epoch；完整 selection 原记录引用及 worker provenance；目标 generation；保持的 cursor/history/clock。

source first fence 仍先经原 writer 持久、fsync、witness，再返回原 ACK。已有 fence12 的 proposal_digest 必须精确等于完整新 plan 的 canonical digest，不能事后换目标或回复。source fence 确认后 source 永久不可写，reset/admit/Observe/Migrate 及普通接口均拒绝。

目标建立前和原目标 ACK 前都重新检查同一个已借用 source owner 的真实 fence/current witness。由于两本 File journal 不是一个事务，不承诺跨文件原子 CAS：

- 未 fence：不得写目标。
- fence 已持久但 target 未写/失败：source 继续冻结；只能用同一个完整 plan 恢复同一个目标，不可重新领取 source dispatch。
- target 完整 frame fsync 后 ACK 丢失：通过原 witness / recover 和同 identity 读回；不再计算、不另建 target。
- target 半写/损坏：遵循原 incomplete unwitnessed-tail 与 witnessed-history 规则，不宣称自动完成。
- source/target任一 witness 不明：保留事实并 fail closed；不返回“可发送/可采用”对象。

## 6. 单目标 journal 与 checkpoint 格式

新增独立 single-target Gaussian genesis reader，不借用 2..64 的旧 split reader。恰好一个真实 target；header 使用原 genesis admission-header 方式绑定完整 target table + 新 genesis identity，且 identity 的 domain/version 独立。

迁移 checkpoint 采用明确的新 magic HPTAGM01，保持现有 216+1712+17584 字节结构及数值 sequence。原 decode_retained(HPTAGC01) 的检查原样保留；新私有 decoder 只供已验证 migration genesis 使用：

- kernel、scope、目标 bundle/body 和完整新 model 绑定目标定义；
- objective 来自真实 source checkpoint，不能由 caller 换目标；
- input/plan digest 绑定本次完整迁移；
- predecessor 指向完整 source checkpoint，允许同 cursor、新 model；即使 cursor=0 也非零；
- sequence=cursor+1、clock 等于源原 clock、history/cursor/nonce等原 typed contract 要求不变；
- 原 frame 的 128/136/144 来自已验证新 numeric reply，不能复制旧字段充当迁移。

后续 Observe 仍产生原 HPTAGC01，并由原 worker admission 检查目标 model/generation、previous digest 和严格 clock/cursor。新 owner lineage 保留 E 和迁移根；不要求数字 frame 填装 E。旧 V1 decoder 不“兼容”接受 HPTAGM01，旧 source-pair 仍不能把 migration 前驱认作 t−1 RETURN。

genesis payload 将原 source checkpoint、request、reply、目标 checkpoint及 canonical binding 有界保管；四件固定大块共 77744B，剩余所有 ID/元数据在编码前设总限，整件仍 <=131072B。不复制整条历史，不递归加载文件系统路径。

## 7. 冷 reopen / complete replay

冷目标 opener 必须持有按原定义和原独立 witness 成功恢复的 source journal，重新取得真实已持久 source fence，而不是传裸 receipt：

1. 验 original source fence / full plan / current source origin 和真实 source E；
2. 取得目标 File 原 exclusive lock，核目标 header 与唯一 genesis identity；
3. 从原 File 读第一帧，有界严格解析、canonical round-trip、完整字节绑定；
4. 用 source 真实 E +1 和原 proposal 重建已验证 bootstrap；
5. 调原 open_with_bootstrap/replay_journal，在第一帧原位安装新 checkpoint 与私有 lineage；
6. 所有共享 suffix 继续走原 apply_frame；RETURN、failure、fence、pending、capacity 和 final witness 均不绕过。

cold 不调用 prior/native，不重做训练，不重算历史 posterior。源不可用、缺真实 fence、旧 source 换了 frontier 或被篡改、目标字段冲突均拒绝。新 journal 不能由旧普通 open 降级读取。没有跨磁盘快照回滚防御声明。

多代恢复只接受已在上一步完成上述验证的原 source owner，不新增自动目录遍历；链深及 E 明确有界。若上游证明缺失，本片宁可拒绝，不把 checkpoint 或数字 E 当认证链。

## 8. 再迁移、exact retry 与 rollback

当前 origin 为 Returned 时，原 tag10 fence 仍只能查真实 Committed RETURN，旧行为不变。当前 origin 为 Migrated 时，不允许借用其迁移 operation 去普通 Gaussian receipt lookup。

为闭合“迁移后尚未 Observe 就再次迁移/rollback”的持久来源，需要独立 V2 lineage fence（计划新 tag11，最终先核完整 fixed tree 未占用）：request 明确 SourceOrigin::Returned 或 ::Migrated，实际 origin/E 均由原 owner 比对，记录与旧 tag10 分域；旧 parent API 和 enum match 都必须显式拒绝不匹配 variant。不能只放宽 V1 检查去接受同名 operation。

exact retry 比较完整原请求、source origin、proposal、target table、request/reply与 witness；同 scope / 同 op 但任一内容不同都冲突。已有目标的同 genesis 只能原样 reopen；不能二次安装。Routing/activation 的一次性保证仍属于原 route owner，本片不把新 File 的相同内容当独立采用资格。

rollback 是一次新的 prior edit：新 operation、source 为当前目标原 owner、新 fence、新 target genesis、新更高 generation、E+1，并保持当前真实 cursor/clock。旧 source 不解冻，旧 E 不回退。若需要恢复已经在运行过的旧模型参数，也只是新 model 内容下的新 lineage；不能搬旧 posterior 覆盖当前事实。

## 9. 最小分块与可审源码位置

不在一个大补丁改全部控制系统。按原 AGENTS 把逻辑分为可独立审阅的块：

A. 私有 lineage / origin 与 checkpoint：新增小模块；原 Gaussian install/replay 后维护 Seed/Observe lineage，迁移 checkpoint 独立 decoder；真实失败不清 lineage。公开 DTO 不可转私有授权。
B. 原 File/witness 的单目标 genesis：新增 codec/验证/open/reopen 小模块；只在 genesis 第一帧安装 private lineage；所有已有 GenesisReceipt exhaustive arms 显式并列，不改旧 split 基数。
C. 新 origin-aware source observation 与 V2 lineage fence：原完整 replay、原容量/poison/final witness；将后续迁移与 rollback 的来源留在原 owner，旧 source-pair/fence V1 保持不变。

先落 A 的独立候选并给完整父像与差异；B/C接在已经审定的实际父上。完整合同包括 A–C，任何仅 A 的交付必须明确 target cold-reopen 尚未闭合，不将未实现设计写成通过。Cargo、lock、native HIA 和其他 kernel 不改。所有源码仅 prospective，后继格式/编译/测试封套另冻。

## 10. 必须保留的真实测试与失败情形

仅 author，不运行：
- Seed 和 t>0 的迁移 checkpoint 同 cursor/clock、新 model/generation、独立 origin；原 decoder 拒绝；
- 原 File 原 witness 的完整 genesis drop/reopen 后 checkpoint、E、proposal、receipt全部相同；
- 首次 Observe 从迁移 checkpoint 正确 +1，source origin 返回真实新 RETURN，E 不变；
- 取消/过期/失败递增 revision 但不动 cursor/E；
- 旧 E self-report、无 Seed、伪造 DTO/裸 receipt、换 objective/dynamics/clock/scope/target、pending、过期 witness、旧 header降级都拒绝；
- 每 prefix 5E<=12+3t；同 cursor 重复 edits 最终拒绝，且拒绝前后原文件/witness/snapshot不变；
- 原 source fence 永久不可 reset/dispatch；exact retry无追加；改 proposal 或目标冲突；
- target complete-before-ACK 冷恢复、partial/unwitnessed/acknowledged truncation、完整重哈希但坏来源，保留失败字节；
- 再迁移/rollback经新 origin-aware fence，E+1/generation上升，旧 source始终冻结；
- 与 ordinary parent/genesis 和旧 source-pair 回归并列，不能把 Migration 写进 RETURN receipt域。

## 11. 本合同尚未宣称的事实

无生产 adopted model、无新 worker 调用、无 native 编译/资格、无业务 route activation、无跨文件事务。未来正向 issuer、实际 selection 当前许可、prior worker 完整正常返回与消耗成本仍需接到原 host/owner并单独资格。source fence 和 canonical 数字绑定只解决状态与历史的一部分，不能代替这些缺失权限。
