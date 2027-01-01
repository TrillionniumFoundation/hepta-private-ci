# ThreadStore 元数据与真实 SQLite 写入：8 件逐源审阅


# error.rs

完整 1–55 行。ThreadStoreResult 是共享 typed Result；错误区分 NotFound/InvalidRequest/Conflict/Unsupported/Internal，后三类保留文本，未提供带 source 的底层 IO/cleanup 组合变体。reject_paginated_history_mode 仅在 Paginated 返回 Unsupported，既有 Legacy 保持通过。

本接口定义失败分类，不是权限准入或会计处理。由此不能把上层已格式化的 metadata+shutdown 两条错误字符串说成完整 typed 来源，也不应擅自把 Unsupported 变成功。未执行任何调用。


# lib.rs

完整 1–110 行。生产 facade 明确 durable thread handle 为 ThreadId，重新导出 Local/InMemory/LiveThread、ThreadStore/PersistContext、分页/元数据/项目/queue typed 接口。MAX_QUEUE_ITEMS 和 queue lease/outcome 来自 codex_state，不是本模块新定义阈值；导出并不证明所有 backing store 已支持功能。

模块可见性让 ThreadMetadataSync 留在内部；调用者走 LiveThread。该源码属于实际接口接合而非新实验，不能用 public re-export 当作全局 NDU actor/费用已实现证据。未把未读 in_memory/local 全模块计成本批覆盖。


# store.rs

完整 1–448 行。ThreadStore 是 Any+Send+Sync 的异步边界，BoxFuture 生命周期跟借用绑定。append 输入为 raw items，要求实现先用共享 persistence policy 过滤后写 durable history/投影；故 LiveThread 一边测量过滤列表、一边把 raw 交 store 有明确合同，不是漏过滤的独立证据。

Standard persist 必须完成才返回；TurnStart 允许先入队后台，但后续 flush/shutdown 必须形成 barrier 并暴露失败。flush 明示 durable/readable，discard 不强制 lazy 数据落盘。is_thread_hard_delete_fenced 是必需方法，supports_durable_hard_delete_fencing 默认 false，不能拿另一个 StateDb 句柄绕过删除权威。

大量可选操作默认 Unsupported，capability 默认 false。revert 要求调用前先关闭 live writer。update_thread_metadata 是 literal patch；None 表示成功但未物化，可需 fallback read。archive_threads 的原合同为首项须成功、后续失败 warn/best-effort；delete_threads 顺序执行、NotFound视同已删，其他第一错返回。未把这两种部分结果策略混为原子批事务，也未改变错误优先级或权限。


# thread_metadata_sync.rs

完整 1–827 行，含全部内置测试定义，0运行。for_create 从真实 cwd/git、版本/来源/权限建立 pending patch；首次实际历史前 defer。resume 观察已有 metadata/history，Paginated 清除会过期的初始git/memory重放，等待新append才发恢复观察。

关键澄清：take_pending_update 用 &self 克隆 pending，名字不是 destructive take。mark_pending_update_applied 只在 generation 相同才清 pending；更新失败/await取消不会因为“取出”丢重试状态，旧确认也不清新代。generation 是内部 wrapping u64，不是外部CAS或跨进程fence；本批不研究不现实回绕攻击。

observe_appended_items 在真正过滤后项中读取 metadata facts；TokenCount 的 total_token_usage 复制到 patch，是 last-observed token事实，未作余额预扣或物理费用估计。TurnStarted 更新 recency；仅 updated_at 的频繁touch在5秒窗内合并但pending仍留待barrier。ThreadGoal仅可提供preview，非把目标状态直接写成收益真值。

本实现保护内存 pending 的generation确认，但 LiveThread 的后端 update await 不在这个 Mutex 内；持久写乱序是否受后端/调用者串行化保护仍须阅读实际 local实现，不能由这份代码宣布全链race或全链无race。已有tests核 clone/deferral/preview/settings/coalescing，不声称正常测试已通过。


# types.rs

完整 1–1059 行，含全部内置测试定义，0运行。Create/Resume/Append/StoredHistory/ModelContext/Fork/分页/搜索/元数据/归档/删除的真实载体逐项已读。输入能力roots、history_mode、source、model/permission、token_usage与opaque cursors是不同职责；模型context可以是完整history或resumable suffix，不能当 raw多模态可逆encoder。

canonical_history_mode 取首个 SessionMeta，防止 fork复制的后续源meta改变自身合同。PreparedFork 私有 boxed source_reservation 持有后端资源，阻止删除的真正行为依赖该后端对象Drop，不把任意Debug值自动视作正确lease。

ClearableField/optional_option 明确区分缺键(None)、清除(Some(None))、赋值；ThreadMetadataPatch.merge 按字段presence覆盖且嵌套git合并，不是把null与缺省混淆。token_usage字段写的是最后观察值，不声明单调计费counter。advance_recency_at 是给底层“至少此时刻”的请求，merge没有独立强制DB不回退。

分页尺寸是usize输入，schema本体不限制；真实公开caller和各store自己的合法上限才是判断依据，本批不自选cap。payload Vec与搜索字符串同理。页面或StoredTurn时间/状态只是持久投影，不证明实际进程静止、质量通过或NDU获益。全文tests的清除roundtrip/merge/firstmeta读过，未执行。


# pending_thread_metadata.rs

完整 1–58 行。registry 是共享 Arc<Mutex<HashMap<ThreadId, Arc<Mutex<Option<Patch>>>>>>。stage拒绝空patch与重复thread entry；lookup克隆entry后先释放registry锁，再await entry锁，避免持registry等entry造成固定反向锁顺序。entry guard可覆盖后续实际update；remove只删registry entry，不等待entry。

这只串行化仍有staged entry的路径，不是所有既存thread的永久metadata写锁。host取消后重新stage同ID的ABA是否可达要由真实reserved-ID owner合同决定；本包不把理论复用表当正常caller泄漏或越权，不新增阈值。


# helpers.rs

完整 1–365 行，含现有compressed逻辑路径测试源码，0执行。scoped_rollout_path 对root/目标canonicalize再验证starts_with；它不是后续open全过程同fd/no-follow保证，本包未声称抗恶意同uid路径替换。owned_rollout_paths依据真实RolloutReferenceIndex；validated文件名与thread-ID回退解析分工不同。

stored_thread_from_rollout_item 从可用metadata组装投影，缺provider用default，缺model/token留None，缺权限安全退回read_only。时间缺失可取now，因此不是原wall-clock科学成本记录。permission反序列化先现格式再legacy字符串，最终read_only；不修改sandbox/权限。

resolve_thread_names 按Legacy/Paginated选择title/name，并仅对Legacy用name索引填空。异常sectionordering读取会降为空表；restore_rollout_moves逆序rename首错即停，未声明全回滚成功。Unicode字符串切片/文件名回退及实际路径来源仍需caller约束，本批不把未证明可达的输入升成P1。


# update_thread_metadata.rs

完整 1–2314 行，生产1–850与全部内置回归正文均读，未执行。实际trait delegate在support/mod.rs634–643无附加operation锁；函数先持可选staged-entry guard并合并patch，决定SQLite必需性与history mode，再apply SQLite以及Legacy兼容marker/name索引。已有staged、explicitgit/project、Paginated等路径不忽略必要DB失败；Legacy观察性index错误保留best-effort规则。所有before/权限/费用未改。

Paginated显式name/git以SQLite为准，不写Legacy SessionMeta；name索引错误只warn。Legacy memory/git写回先验thread metadata id，保留另一字段，显式git clears走额外update防通用upsert保非null逻辑吞掉清除。项目首次创建遇已删除project/FK按原fallback，已有project变更通过独立set接口。原回归覆盖name/index失败、分区、Paginated零rollout改写、Git部分更新/clear/repair、memory、外部resume、metadata ID不匹配、权限/推理档、观察字段和archived保持；这些只是测试定义已读，不是PASS。

新增P1经真实SQL进一步确认：没有staged entry时两个同LocalThreadStore并发literal patch都可get_thread取同旧整行，再各自改少数字段并全行upsert；底层SQL直接覆盖model/tokens_used等未显式修改字段，导致disjoint patch丢更新。完整反例与范围在FINDING_LITERAL_PATCH_ZH.md。它涉及metadata投影而不是RolloutBudget权威或实际费用，不宣称事故/资格执行。


# P1：同一 LocalThreadStore 的并发 literal metadata patch 可丢失未修改字段

## 固定来源与真实调用

固定85f378d4738b655294ff3b31647a2817ba87232c，研究f53a41051dd887d3fb80f0c4458bb70a7fc9e472五来源均OID/size相同。本包三canonical文件已全文；LocalThreadStore mod.rs仅已读101–285、405–465、615–690相关接口与锁定义；StateRuntime threads.rs只读get_thread1–62、upsert入口596–599和完整实际upsert874–1012（另571–700、1014–1050作为相邻上下文），其余不获全文信用。

真实路径：LiveThread::append_items / apply_pending_metadata_update（父70ca全源）→ ThreadStore::update_thread_metadata → LocalThreadStore trait delegate634–643 → local/update_thread_metadata.rs32起 → apply_metadata_update294起 → get_thread311–317 → patch部分赋值377–446 → upsert_thread450 → StateRuntime::upsert_thread596–599 → SQL874–1012。

LocalThreadStore存在writer/lifecycle锁，但上述trait delegate没有取得它们；可选pending registry entry仅在仍有host staged metadata时存在，已成功移除/普通已加载thread不会提供这把entry锁。ThreadMetadataSync的generation只防旧ack清内存pending，不约束后端完整行写入。

## 确定的源码反例（不是执行记录）

取同一store、一个已有合法thread、无pending staged entry，初始model=M0、tokens_used=0。A为合法patch仅带token_usage.total_tokens=100，B为合法patch仅带model=M1；两次调用使用include_archived允许的正常thread。

1. B的get_thread读取旧整行M0/0并保存本地metadata，暂停在后端写前。
2. A读取旧行，应用token patch并upsert成功，DB为M0/100。
3. B对自己的旧快照只改model，然后upsert；SQL第944行model=excluded.model、第952行tokens_used=excluded.tokens_used，最终M1/0。
4. 两次调用都可正常返回。按store.rs379–390的literal field-presence合同，任一串行次序都应保留A的100和B的M1，因此该结果不是合法串行化。

SQL对Git非null、history_mode单向promotion、recency各有专门保护，但不覆盖model/token字段；updated_at分配也没有作为WHERE compare/exchange gate。这里只证明生产公共store接口允许的交错；尚未执行确定性回归，未宣称真实Session发生过此交错或历史账目已损坏。tokens_used是SQLite观察投影，不能推成实际共享RolloutBudget被绕过。

## 最小闭合方案及必须保留的边界

优先考虑在既有per-thread ThreadCoordination增加独立metadata operation mutex，并在trait update入口贯穿read/patch/upsert/兼容写/回读。不能直接持既有writer锁，因为内部persist_thread/rollout路径可能再取writer而死锁。必须按实际调用图规定metadata→pending→writer的顺序并验证所有反向路径；若只实现同store/clone序列化，则明确不覆盖不同LocalThreadStore实例或直接StateRuntime回填。要闭合跨owner则需数据库层literal patch原子更新/事务协议，不能把进程锁说成全机fence。

有辨别力的真实回归应在实际后端read后设置一次性测试gate，安排B读旧行→A完成→B继续，验两个disjoint字段都保留；还应验正常single patch与必要SQLite失败的原返回/Legacy兼容不变。当前只设计，不实现候选、不开新数值/测试/H，不改阈值/费用/权限/锁版本。Root可据真实范围决定后继。

