# 严格入口与实际拒绝结果的范围

只读比较原 v2 `store.decode/apply_request`、公开 `exposure.parse` 与 native parser commit `73fd0033be6d074f11f505d02893fd9e71a7ea73`。Rust 实际 gate 仍由主线执行；本文不是 Rust PASS 回执。

store.decode 在开启 SQLite 事务和 exposures_v2 写入之前检查 schema/profile、固定字段、operation、ASCII names、probe input 的 exact int ±1000000、两个 mutation 计数的 exact int [0,2^63−1]。坏 schema/op、bool/float/负计数/超限 input 是 ingress 拒绝，没有工具环境结果可供变成 public ToolObservation。公开 parser 的合法请求域与此一致；它不是任意恶意请求原字节的审计容器。坏原字节及拒绝原因应存 owner 审计入口，不能因无法构造 public body 而删除提案分母。

真正发生于已接纳合法请求的拒绝全部可表达：unknown_object、unknown_token、stale_version、stale_stage_revision、stale_cas、input_outside_registered_domain、no_current_staged_value、stage_revision_exhausted、version_exhausted。特别是 input_outside_registered_domain 来自 stage 所读当前 durable 值超过 ±1000000；它不是超域 probe 参数，所以并不与严格 probe ingress 冲突。当前值来自合法函数的结果可达10^12，read 格式保留到这个范围。

原23调用完整 SQLite journal 的五条 REJECTED：sequence5/8/15为 stale_stage_revision，21为 request_id_conflict，22为 request_id_quarantined；其原请求都在同一合法域内。新/replayed 普通拒绝、conflicted/quarantined、scope_rejected 以及合法请求的 unresolved UNKNOWN 都有明确类型。丢ACK的原call17在 journal 中有 durable outcome，但 client 原响应仍是 UNKNOWN，读取旧记录不能变成 fresh observation。

冻结旧14调用 owner 的 wire_request 会先 decode，再写 ATTEMPT。由于该工程闭环每个实际动作都合法，14/14分母未受影响；将来接不受限的模型提案时需要先持久 PROPOSAL_ATTEMPT 再验证，并记录 INGRESS_REJECTED、已 dispatch UNKNOWN、合法环境 REJECTED 三种不同事实。旧worker终止失败原件保留，但不能把其记录能力泛称通用的逐提案审计。这个新入口契约列为 C1 执行前 gate，未修改旧7文件 epoch或补造旧提案。
