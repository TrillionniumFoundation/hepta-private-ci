# 已完成价值事务重入：独立源码静审

结论：对已经完整完成的同一事务，在相同 request、按序 roots、state 路径、owner 实现和 kernel 身份下，所读路径支持“复用保存结果、0 次新增 native patch，原 owner journal 内容不改写”。没有发现需要修改生产源码的阻塞。这不是本次 MCP 运行资格：还需实际前后 journal／artifact 全字节清单及原始返回才能证明一次具体重入确实走了该路径。

本次只有源码读取和哈希比较；没有编译、导入目标、发 MCP 请求、native 调用、价值重算、Actor／DP 或新候选。六个 owner／路由源在 restored proposed 与本次 production 准备副本间逐字一致。

## 已完成分支

`weight_saved_value_transaction::execute` 的 request binding 包含完整请求、roots、state、owner、implementation 与 kernel。其 request／forward.subject／outcome 都通过 `put_json` 写入；`cohort::write_record` 遇到已有目的文件立即调用 `read_exact_record` 并返回，只有字节完全相同才接受。已有完成记录路径不会进入临时文件创建、清理或原子发布分支。

`operate` 在核 request binding 后先读取已有 outcome，再全读 artifact，核 request_digest、operation、owner、implementation 与 kernel。完成分支直接报告 `actual_native_patch_calls_this_invocation=0`；没有再次 snapshot／projected／native_request 的执行入口。

`validate_owned` 同样先绑定请求与 forward artifact。已有 `validation.outcome.json` 必须 request_digest 相同且 recovery_complete=true，若有恢复工件则继续核其父工件和原目标身份，然后直接返回新增 native 次数 0。该分支不会重新调用 `check_gate` 或 restore。外层事务继续核完整 gzip 恢复字节、generation=1、direction=1、parent artifact、原 target head、owner／implementation／kernel 一致。

外层 outcome 不含本次特有的调用数，实际调用数被单独返回；因此一次已完成重入可与原 outcome 保持精确字节一致。保存负价值结论仍保留为负，不升级为模型／NDU／生产通过。

## “内容不变”的准确边界

`store_root`／`private_directory` 会读取并验证已有目录，`lock_store` 对目录只读打开并 flock；它不改写一个持久 lock 文件。`journal_directory` 仍可 fsync 目录。目录读写时间、访问时间或锁状态不属于“所有文件系统元数据不变”的承诺，本审只讨论完成分支下的 journal／artifact 内容。

这个结论要求完整 completed 前缀，不能推广到缺 outcome、部分临时文件或 UNKNOWN native intent。未完成路径可能补充尚缺的元数据，或拒绝继续；不得用本报告证明其天然只读。更换 roots 顺序、真实路径、owner 源或 kernel 都可能改变绑定，应保留不匹配失败，而不是修改旧记录。

`read_artifact` 会做宿主端 codec／投影／精确门核验。因而“0 新 native／价值调用”不等于“0 宿主算术或文件读取”。后继成本应分别记录。

## MCP audit 与 owner 身份

`implementation()` 明确拼接 12 件 owner 源／配置／Cargo.lock 原字；request-audit 源、某次 audit 文件内容和 MCP 调用计时不在该 12 件身份输入里。`owner_identity` 只绑定 state、上述 implementation 与 kernel。MCP 路由另外绑定其 adapter identity，二者不能混用。

普通 request audit 可在 request-audit 等自身命名空间增加一次请求的 accepted／completed／unknown 元数据。这不自动改变 owner 12 源 identity，也不应被算作 owner journals 全字不变失败。真实验收需分别列出 owner 工件内容清单与本次 audit 新增项。audit admission 若拒绝，原工具 dispatch 不能被宣称已经运行；audit finish 未知也不允许擅自重复 native。

## 已核源身份

| 文件 | 字节 | SHA256 |
|---|---:|---|
| weight_saved_value_transaction.rs | 6626 | 38ff4ff18d1f0d9738c87f58e192d7e24eb28b87dede1a7283b4f1665a14bd6c |
| weight_artifact_f64_gzip.rs | 38449 | 3fdd2a031172f3703ecc6a4770f45234bc051fe0efed13fb332462648138bd0e |
| weight_artifact_cohort.rs | 31500 | 638ef4bbfad384cf11dad21030fd01736922c83fc4d0b7495523d00dd2f8cdd7 |
| weight_artifact.rs | 19879 | 1227afbc79779480b06207e6171d88226cf3da76675680c65c8ec0825e11d0d2 |
| weight_gzip_tools.rs | 12709 | aae46da08787ffcf31c1d63ca20b78e5e18a96ac27eb20d7f8b91a0424946a42 |
| server.rs | 203151 | 0032110a96a8e1a50c253705b8eb18bab98d044bfe902ef8cc16cdeeacfa7848 |
| request_audit.rs | 69015 | a786f7fc3c65378fe50725c8ca7531a06cf11b1f2a7b6c0178bf0b144c048972 |

审阅范围是已完成事务控制流及其身份／持久化边界，不重新资格整个 server、audit 实现或所有 12 件 owner 算术。现有五 patch 结果与本次静审分开保留，不重复原资格。
