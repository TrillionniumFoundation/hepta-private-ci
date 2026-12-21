# F29 队列调度与 opaque cursor 往返修复

## 状态和版本

本候选从 B29 完整静态审计分出，基准 main `9b849ab60cb26677831b3fcac409317093e9585e`。原冻结审计、生产快照和历史不改。只改 store.rs 两处既有代码，并新增一个独立 integration test 文件。

生产 diff 为16行新增、1行删除；新测试476行、4项定义，共493个增删行。元数据 `c4b7b7` exit 0，647项内容/patch检查加1项最终输出回读。程序仅核字节和文本diff。没有执行 SQL、Rust parse/AST、formatter、compiler、Clippy、测试、SDK、模型、H 或云作业；测试定义不是通过回执。

## F29-01：Waiting 不占候选 LIMIT

原 claim_outbox 先按 due/hold/稳定顺序取 LIMIT，再检查 logical_stream_dependency_tx；Waiting continue 后不补候选。fenced wrapper 对空 base claim 直接返回；实际 SDK worker limit=1，空结果结束 pass。版本与完整链见 CONSUMER_SCOPE.json。

新查询在 ORDER BY/LIMIT 前加入相关 NOT EXISTS，精确沿用原 helper：stable_txn_id→current_txn→同 logical_outbox_id 的 MIN(revision) root_txn→root_message。仅 current/root revision 不同且 root 为 pending、in_flight、retry_scheduled 时暂不占窗口。

多个 fragments coalesce 到同物理消息时，仍以原 stable transaction 和 root revision 判断；没有用 nullable 历史 logical 字段替代。原唯一 logical-revision 索引保留，未改 schema/index，未测量或承诺查询延迟。

| admitted schema 中的依赖 | 新窗口与原后续处理 |
|---|---|
| current revision 等于 root | 保留；原 Root 领取 |
| 非 root，root 属于三个 Waiting 状态 | 暂不占 LIMIT；原 final Waiting branch 仍在 |
| root Sent | 保留；原 event ID 校验与 replacement |
| root PermanentFailure | 保留；原 RootFailed cleanup |
| lineage 缺失 | NOT EXISTS 不吞行；原 helper 错误仍可见 |
| root 不属三个 Waiting 字面状态 | 不因新条件排除；原 parser/校验处理 |

此论证限于原 admitted schema 和正常类型记录。入选行仍经过原 parser/helper、checked_add 和精确 UPDATE；筛出的 Waiting 行仍受原存储、冷开校验与逻辑 view 约束。没有数据库损坏/攻击复现，不声称全局扫描成本或所有公平性已证明。

BEGIN IMMEDIATE 保留，无新增跨事务窗口。同批 root 被领取后变成 InFlight，后续 revision 仍应等待。RootFailed 可能仍消耗一次 cleanup 窗口，这是原责任处理，不会标为发送成功。SDK 一次只领即将处理的一条，原 due/view/hold、owner/generation、lease/fence、entered-use、UNKNOWN 和历史均保留。

## F29-02：统一既有 V2 token 合同

V2 protocol/store predicate 和原0002 checkpoint表 CHECK 都包含 ASCII 0x20..0x7e，长度1–4096。普通 helper 原 is_ascii_graphic 拒绝其中空格；真实 SDK 在 sync 前调用该普通 checkpoint reader。

候选令 validate_sync_token 直接复用现有 sync_v2_tombstone::valid_sync_token。该函数已是 pub(super)，父模块就是 store；原模块声明不变，无新增 public API 或依赖。

兼容影响必须完整记录：该 helper 同时用于 ordinary row reader 与旧 commit_sync_batch 的 next/expected 参数。因此 reader 可读原合法 V2 值，旧 writer 也对齐现存 V2 合同。不能只说改 reader 而忽略 writer。长度界、空串/控制字节/非ASCII/超长拒绝不变，reader 原错误映射保留。

原字节、owner/revision/generation、expected-token CAS、operation identity、journal budget、事务与 replay 不变。没有 trim、编码、删除 cursor 或重登。不定义外部 Matrix 规范，不声称服务器实际发出过哪类 token。

## 四项普通回归源码

| 测试 | 预期功能 |
|---|---|
| waiting_edit_does_not_displace_an_independent_due_message_after_reopen | root 正常 claim 后排 edit 和独立 root；冷开再经真实 fenced wrapper 的 limit=1 领独立 root；原 root/edit 完整记录不变；无其他 ready 返回空；root 正常完成后 edit 仍 replacement 原 event。 |
| retrying_root_keeps_its_edit_idle_and_root_failure_still_terminalizes_it | root 正常 retry 到未来；独立消息先领；edit 无 attempt/lease 变化；到期 root 可重领；其 permanent failure 后保留原 edit cleanup。 |
| v2_opaque_tokens_roundtrip_through_checkpoint_and_cold_recovery | V2 typed commit→ordinary reader→unchanged observation→冷开→精确 V2 CAS→legacy writer→再冷开；逐字保留空格，operation ID 独立固定。 |
| opaque_cursor_boundaries_and_exact_checkpoint_fences_remain_enforced | 单字节空格和最大合法长度走真实 API；正常无效值拒绝且不写 decision；旧 expected token Conflict，旧 revision/generation AccessDenied，完整 checkpoint 不变。 |

测试各自持有临时本地 store，仅用 typed/public lifecycle API。无直接 SQL、外部请求、改环境、资格伪造、故障利用、sleep/ignore 或 deadline/retry 放宽。已有 owner/final-gate/no-prelease/UNKNOWN 回归保留；新测试不取代旧门，不宣称任何执行成功。

## 构建与兼容前提

原 production Git：`8eecbc31fd3a8d01ccf865441ba94c506259f1af`；新 production：`7fd5ebb5ae5eb77a340aac7c2095baf341d5a410`；新测试：`29a16016dee7e815320e8ccd8d790ddf4430660b`。正常 create/full-fetch 以最终 DELIVERY 为证。

Cargo 未禁 autotests；lib 的 test=false 不取消 integration tests。新文件在 tests/*.rs。原 BUILD 调用 codex_rust_crate；defs.bzl 557–562、648–667 自动发现该路径，所以无 Cargo/BUILD/registry 修改。dependencies、迁移、MODULE.bazel.lock 不变。

root AGENTS Git `faa57cc0db48123e1011f1eb47692cd3bbbcfc3a` 要求 just fmt、scoped just fix、just test；workspace 禁 expect/unwrap，新文件均未用。这里只修已有大型 store 的原查询/校验，其他字节严格保持；新增测试独立成文件，无 production 新公开 helper。

ROOT 先核实际隔离目标的精确 preimage、新测试路径不存在和实际适用 AGENTS，再 apply。fmt/fix 若产生变化，另保实际 postimage后再运行原门，不能把此静态字节冒充最终构建。GATE_PLAN.json 中每项尚未执行。ROOT 独占运行与 ref 发布。

此修复只闭合普通调度和 cursor 合同。消息内容编码、store/model、sync cursor 仍不是神经 encoder、数值 weights 或 NDU checkpoint；本包全仓覆盖增量零。B29 原覆盖仍须 ROOT 独立接受。T 同伴当前优先其他 ROOT 任务，尚未阅读本候选；不可记作 peer 通过。
