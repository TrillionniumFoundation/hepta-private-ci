# 已有 private strict learner 的实际 Memory 源权限桥：恢复包装

## 当前状态

本片把真实 Memory replay consumer 的活授权 entry，连接到已有的 private strict learner 及原 ModelUpdate journal。实际 parent 是 `8663927d75e653dd1c329a25e9eed623b1a04b67`。五个自身 Rust 文件仍精确对应 `DRAFT_SOURCE_MANIFEST.json`，摘要为 `3138cdf97b015cb658efc67e5e94d33688dd5e4e78b0a7509d48f0362f87ae90`。十三个既有依赖仍精确对应 `DEPENDENCIES_BEFORE_NEW_SOURCE.json`，摘要为 `536d0e84afb03c465943be289dff843d9be6a2a16d8ac7ed4319803600744cae`。

这是恢复后的新包装。本说明重新编写；不宣称包装字节等于重连前的 gzip。五个自身源、十三个依赖和两份清单已分别从原始工具读取、精确补丁及已保存的依赖包恢复，逐文件摘要等于原冻结值。没有把格式化后的 Memory 依赖偷偷替换为原草稿依赖。

本片尚未运行 Rust 格式化、Clippy、编译或测试。四项 integration 是已定义的用例数量，不是通过数量。独立审查进行中；未完成的审查与 native gate 均不能从前片继承。

## 实际桥的边界

`CellHeadMemoryReplayTargetV1` 从真实父 artifact、完整 head scope、action binding 和两代 generation 派生共同训练目标，并绑定实际 consumer 的 AgentId。目标描述没有授权能力。Memory 原 owner 仍验证 consumer、workspace、用途、策略、版本、撤销与期限。

`with_cell_head_memory_replay_v1` 是唯一生产入口。它调用原 Memory consumer，并把同一个真实 `MemoryConsumerBudgetV1` 既交给原 consumer 实施，也绑定进源授权摘要。调用者不能用一个已经存在的 entry 再声称另一个执行预算。私有 entry 只存在于原 Memory 活 callback 内，不能作为普通可序列化 receipt 带出锁窗口。

每组 payload 必须来自同一个真实 Memory owner。组内每份 policy 对应一份真实 fragment；完整条目必须恰好被所有组用完，不允许重复、遗漏、混 owner 或注入组外条目。原 bounded shard decoder 验证完整 payload、分片序号、大小、摘要及规范序列化。随后完整类型化 payload 与实际 private learner 的行视图逐字段比较；外部散列相同、行 ID 相同或 source context 声明相同都不能代替实际比较。

一个完整 payload 的每份 fragment grant 都共同授权该 payload 中的所有选定行。这样模型使用这些行时需要全部 fragment 的独立权限，不能把缺少的分片权限藏到内容重组之后。所有训练和 retention 行都必须覆盖。一个 owner 的多个不同 payload 可以共用训练目标，但保有各自完整来源与权限集合。

源 frontier 和 authorization digest 绑定实际 Memory policy/revision、owner、consumer、workspace、用途、到期时刻、citation commitment、完整 payload digest 和原执行 budget。桥的 `check_use` 再确认原 journal 中 owner/source grants 与当前 entry 的真实 grants 全等、目标全等，并比较实际严格 use 的行视图。桥不替换原 ModelUpdate owner；原 `read_model_update` 和 `with_model_update` 仍负责原模型授权。

## 两次真实锁窗口

首次进入原 Memory consumer，在所有相关 SQLite owner 的锁下构造真实源适配器以及原 journal preview。退出这个 callback 后释放 Memory 锁，让实际 authority issuer 在原 registry 上颁发 ModelUpdate lease。

第二次重新进入相同 Memory sources，重新验证所有原 owner 的当前策略、内容和预算，并用新活 entry 重新构建源适配器。原 journal 在该 entry 内再次比对 preview，进入真实 ModelUpdate consumer，然后由原 permit 执行 `fit/persist`。Memory entry 生命周期覆盖实际训练与持久化；原 ModelUpdate consumer 内再检查 Memory 是否仍有效。

不允许把第一次 preview 当成持续有效授权。两窗口之间的任一策略更新、原内容变化或实际 budget 变化都应在训练入场前拒绝。已经入场后发生的模型权限撤销沿用原 journal 的 `AdmittedUnknown` 语义，不能凭空抹成没有尝试过。原 Memory consumer 的 source postcheck 与 callback 结果分开保存；如果 fit 已实际执行，后置源检查失败不能否认实际副作用。

## 四个待运行 integration 用例

| 用例 | 实际断言 |
| --- | --- |
| `actual_memory_sources_cover_strict_fit_persistence_and_cold_readback` | 真实 private Encoder 和六行 strict learner；两个实际 SQLite owner，各两份 Memory fragments。真实 preview 后释放锁、原 registry 颁 lease，再进入真实 journal 和 fit/persist。原 FileAnchorWitnessStore 的 admission/completion CAS 处用第二条 SQLite 连接 `BEGIN IMMEDIATE` 验证两个 owner 仍 BUSY。随后完整冷读、原 journal 拒绝旧尝试重入、实际撤销阻止下次 Memory 入口。 |
| `source_revision_and_actual_memory_budget_change_refuse_the_old_preview` | 实际预算变更改变 frontier；原 policy renewal 证明首窗口已释放。旧策略无法进入新 Memory entry；新策略也不能复用旧 journal owners。拒绝后 journal 为空，learner 没有尝试。 |
| `model_revocation_inside_live_source_entry_keeps_original_unknown_without_fit` | 原 Memory 活 entry 内先真实 admit，再由原 ModelUpdate owner 撤销；真实 permit 拒绝运行，只有 admission 的锁探针，learner 无尝试，原 Unknown 保留。 |
| `complete_grants_reject_other_actual_rows_and_missing_or_reused_fragments` | 缺组、缺 fragment、重复 fragment、错 owner 均在用户 callback 前拒绝。即使保持行 ID，真实 Encoder 输入变化也由完整实际行比较拒绝。 |

测试支持复用既有原 ModelUpdate authority registry、真实 private source-set learner、原 FileAnchorWitnessStore 和真实 SQLite Memory store。分片在测试中由实际 payload 拆为两份，以强制验证多个独立权限。测试 fixture 的时钟/frontier 等辅助描述不被宣称为产品来源，更不能替代真实 Memory 和 ModelUpdate owner。

## 本片没有解决的前提

已有 private strict learner 的输入必须已经具有合法的源处理、Encoder 计算和行视图导出权限。本片不给先前未获授权的预处理补发授权，也不从 Memory 冷文本创建新的 private `SharedFeatureBatch`。

本片尚未接入真实 agent 轨迹捕获、租户同意、在线采样、教学质量评估、PoUW 抗作弊结算、跨 cell 路由或全球模型能力聚合。它关闭的是已有严格 learner 的源权限生命周期缺口，不能被描述成整个去中心化训练系统已完成。

原 Memory consumer 的 budget、撤销检查和 SQLite 锁不能提供硬实时抢占，也不能让 Memory/ModelUpdate/外部服务形成跨系统原子事务。原模型 fit、持久化和 journal 的不确定性边界保持原语义。

## 后续限定资格门

先完成独立源码审查，针对具体发现做单独修订并重冻清单；随后在固定完整 parent 上材料化十八源 overlay。等原生 target 正式交接后，先确认候选组合与依赖身份，再运行本片四个限定 integration 用例及被实际改变的必要既有门。测试前的格式/修复变化必须重新审查。任何编译、用例数量、跳过或失败都按实际日志记录，不能把静态审核称作执行通过。

当前未改 GitHub，没有占用他人 native target。恢复目录是小型源码 overlay，不伪装成仍保有完整 Git checkout。最终 native 组合必须另从固定 parent 重建；此前格式化或通过过的其他组合不能给本片自动担保。

## 重连前失败保存的记录

原尝试 gzip 大小为 103149 字节，摘要为 `4821409527cde45ee7afa25922728921acdcbabf1e71962853f50f767acd4c12`。首次保存返回 `INVALID_ARGUMENT`；随后实际 desktop 只读存在性检查确认目标文件不存在。因此该旧包不能算已持久保存。重连清空临时目录后，两位审查者分别从原生产全文、原测试补丁与实际 parent lib 恢复自身五源；每份大小与 SHA256 都精确等于原冻结值。

十三个依赖从已保存的原 Rows/Memory DRAFT1 包取回，原包完整 SHA256 分别为 `ba96e36423fa6d3727f8936ce081218e10fa36bfffb8db7bf3a7a06bd17006e6` 与 `1b468bd14a9e92b58d281fe3fae793369a7e374a1a7312d475418d6fab4c3815`。本说明及外层恢复元数据是新文件；这不会改变源身份，也不能掩盖旧包保存失败。
