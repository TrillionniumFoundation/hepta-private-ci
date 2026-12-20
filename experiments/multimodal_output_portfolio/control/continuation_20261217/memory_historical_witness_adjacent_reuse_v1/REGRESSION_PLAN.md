# 复用候选的原回归路径

本文件是待 ROOT 执行的计划，不是测试结果。候选只改一个 production hunk，所有现有测试源保持原字节。

| 既有测试 | 核对作用 |
| --- | --- |
| logical_turn_registry_tests::reserve_and_exact_replay_are_one_row | 第一行和普通 replay 仍走原 verifier；无 previous 时不得复用 |
| logical_turn_registry_tests::logical_turn_inspection_observes_fresh_head_after_takeover | 旧 read witness 不得跨事务缓存；新的 inspection 必须看见新 head |
| logical_turn_registry_tests::expired_attempt_without_evidence_has_one_takeover_winner | 正常 Active/Superseded/新 Active 顺序和唯一 winner 保持 |
| logical_turn_registry_tests::takeover_reopens_with_historical_witness_and_fences_old_handle | 历史 witness 的 Active 与当前 RolledBack head 区分；cold reopen 后新 attempt 可 replay，旧 handle 仍被拒绝 |
| logical_turn_registry::capacity_tests::full_registry_refuses_two_row_takeover_but_keeps_physical_terminal_path | 原 8192 attempts / 16383 rows、真实双行容量拒绝、物理 terminal、cold open 和 final inspection 全部保留，原 60 秒门禁不变 |

源码身份与正常 full Git 读取见 SOURCE_READ_LEDGER.json。current-head/CAS 的原 gate、其他原检查也留在整个 codex-hepta-memory 正常 crate gate 中，本包不缩小其既有范围。

顺序建议：ROOT 先独立审 diff 和 typed state 论证，再按项目原 just 路径做格式/静态 lint 与既有定向/full crate gate。若仍超时，保留真实阶段和原失败，再针对剩余明确定义的 read closure 提出另一个版本；本候选不自动放宽 timeout、读上限或增加重试，不预先承诺 closure。

没有为此计划生成破坏性数据库夹具、故障/攻击重现、网络流量或实际进程操作。没有新增通过镜像实现细节而缺少功能意义的 predicate 单元测试。
