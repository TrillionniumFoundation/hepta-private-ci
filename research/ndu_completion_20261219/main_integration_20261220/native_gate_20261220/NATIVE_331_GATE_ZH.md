# 固定 331 的完整五包原生结果

## 1. 结论与固定源

本次实际 `just test` 已完成并返回 **100**。nextest 共运行 **1,171 项：1,168 PASS、1 FAIL、2 TIMEOUT，另 7 skipped**；其中通过项有 5 项标为 slow。测试阶段为 **971.251 秒**，包含构建和包装器的整个 just 进程为 **1,724.5762583171017 秒**，两种时间范围不能相加。

固定源码为 `33136ec68171a7a074135ac307884652deda8ee6`，tree 为 `f13a41c519659c42c23bb6c3d8a63e71a83776ab`。原 job 为 `1a292fd11c0-774e-c1a9`，nextest run 为 `f734c675-256a-456b-a1b1-13fb8675877d`。完整终态确认未被整体取消、未整体超时、未截断，两个流 complete/durable；两个单项 TIMEOUT 与这个整体状态分别记录。

## 2. 实际执行范围

沿用原 `just test` 入口、原 watchdog、`--test-threads 1`、`--retries 0` 和包装器既有的 `--no-fail-fast`。外部观察器记录了 metadata 子进程退出 0、nextest 子进程退出 100；just 同样退出 100。它没有安装信号处理器、改变断言、测试配置或自动重试。构建日志记录 test profile 用时 12m 13s，随后真正进入 49 个 binary 的 suite。

| 包 | PASS | FAIL | TIMEOUT | 实际运行 |
| --- | ---: | ---: | ---: | ---: |
| codex-hepta-infer-core | 117 | 0 | 0 | 117 |
| codex-hepta-infer-worker-host | 209 | 0 | 0 | 209 |
| codex-hepta-neuron | 319 | 0 | 0 | 319 |
| codex-hepta-ndu | 197 | 0 | 0 | 197 |
| codex-hepta-agentd | 326 | 1 | 2 | 329 |
| 合计 | 1,168 | 1 | 2 | 1,171 |

上述分包统计只读取最终 Summary 之前带 1..1171 序号的结果，每个序号恰好一次；尾部三项失败重述不重复计算。7 项 skipped 是原完整汇总的额外计数，本文没有猜测它们的分包归属。core 与 worker-host 合计 326 PASS 属于这个 331 快照，不能转移给后来新增的 native V2。

本轮新增的九项数值与 canonical 入口回归均在这份原始日志中实际 PASS：

| 序号 | 用例 | 耗时 |
| ---: | --- | ---: |
| 828 | `sngr_graph_shadow::tests::zero_mass_successor_does_not_enter_values_or_decision_trace` | 0.007 s |
| 817 | `sngr_graph_shadow::tests::every_positive_mass_successor_still_requires_a_legal_continuation` | 0.007 s |
| 829 | `sngr_graph_shadow::tests::zero_mass_successors_still_receive_full_graph_preflight` | 0.008 s |
| 679 | `evaluator::tests::negative_nonutility_observations_cannot_be_hidden_by_aggregation` | 0.011 s |
| 681 | `evaluator::tests::nonnegative_axes_preserve_zero_large_values_and_signed_utility` | 0.009 s |
| 104 | `intelligence_product::tests::signed::stale_utility_generation_is_rejected_before_owner_work` | 0.020 s |
| 101 | `intelligence_product::tests::signed::missing_utility_candidate_is_rejected_before_owner_work` | 0.018 s |
| 97 | `intelligence_product::tests::signed::extra_utility_candidate_is_rejected_before_owner_work` | 0.018 s |
| 105 | `intelligence_product::tests::signed::utility_coverage_accepts_multiple_organs_and_contribution_orders` | 0.836 s |

前五项属于 NDU，后四项属于 agentd。它们的实际通过不等于整个 suite 通过；另三项 hard-feasibility composition 增量中只有第 98、99 项通过，第 100 项仍是下节保留的失败。

## 3. 三项失败及后续边界

| 序号 | 用例 | 原观察 |
| --- | --- | --- |
| 7 | `objective_input_capture_bounds_before_clone_and_preserves_durable_replay` | TIMEOUT，60.817 秒 |
| 9 | `objective_input_replay_keeps_real_provenance_and_current_explicit_permission` | TIMEOUT，60.009 秒 |
| 100 | `intuition_cannot_select_an_ndu_rejected_candidate` | FAIL，0.035 秒；`valid external intuition request: NonCanonicalCandidateOrder` |

第 100 项在目标 owner 决策之前失败。该测试向 `[abstain, action.read]` 追加 `action.other` 后，没有恢复接口要求的严格 ID 顺序。已发布的后继 [48964c3c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/48964c3c2ae8bf56b2996ece042beb378bd0935d) 只在重算 completeness 摘要前增加三行排序；NDU 排除 read、intuition 偏好 read、other 可行，以及最终 Rejected/无 run 等断言均保持。修复不在本次测试输入中，其运行结果另行记录。

两个 TIMEOUT 没有断言堆栈或阶段计时，根因仍未确定。静态路径涉及多个独立 fixture、数据库迁移/验证、持久化与 RPC；完整路径的静态成本展开不代表超时前已经走完。细节见 [TIMEOUT_OBJECTIVE_INPUT_STATIC_REVIEW_ZH.md](TIMEOUT_OBJECTIVE_INPUT_STATIC_REVIEW_ZH.md)。

[原只读资源观察](FINAL_331_GATE_READONLY_RESOURCE_EVIDENCE.json) 保留了主机 I/O 等待快照和原 user-manager 单元累计计数。首次 system-manager 查询并非该任务实际所属单元，不能用其默认值解释测试；后续 user-manager 查询匹配原 job 身份。快照与累计计数都不足以确定单个 TIMEOUT 的原因。运行期间已知的三项失败另见[历史 active 观察](FINAL_331_GATE_OBSERVED_FAILURES.json)，其当时的非终态语义保留，最终结果以本报告为准。

阶段计时方案已在执行前固定于 [67a852a0](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/67a852a00fc7f1f20013af98e1e28895737d4ae0)。方案保留原 fixture、await、断言和时间限制，只在两个目标 case 启用单调时钟日志。未来插桩运行必须标记独立源码身份，不改写原 331 的 TIMEOUT，也不自动建立环境根因。

## 4. 身份与原件

原 gate 前后 HEAD/tree、**482 项输入源码**、Cargo.lock、观察器和 codex helper 逐项相同，changed_paths 与 git status 为空。Cargo.lock SHA-256 为 `6b84e0ff635464845fe5ce1fd95cedc72f3837bfbc3cd98c2210b3a706392997`，来源 manifest SHA-256 为 `365ace2d23591aa9adee0e793c2c1b8a94fa2b295ff4bb9ef0308e68ac541e46`。codex helper 为 565,222,704 bytes，SHA-256 为 `e674ba178a4ac5fdf23d4d9e4d361aee18f72763559c0144edf7cc6676d5c471`。

stdout 原件 **6,623 bytes**，SHA-256 为 `6263f63bb8562e320f854d4b15758f4f142116febab8c643c95933bf21729e21`；stderr 原件 **248,306 bytes**，SHA-256 为 `13aafdc4933bd4b84ca53a5324f575a3eb6c1e126875069b5ca24edb4699ba8a`。stderr 经原远端两页压缩快照完整取回，各 chunk、44,984-byte 压缩流和解压后的流均匹配原 native 身份；没有用重新执行替代原日志。

- [完整来源与执行结果](FINAL_331_GATE_RESULT.json)
- [实际终态](FINAL_331_GATE_TERMINAL.json)
- [独立编号统计](FINAL_331_GATE_SUMMARY.json)
- [原件与公开流身份映射](FINAL_331_GATE_LOG_IDENTITIES.json)
- [完整公开 stdout](NATIVE_331_GATE.stdout.redacted.log.gz)
- [完整公开 stderr](NATIVE_331_GATE.stderr.redacted.log.gz)

公开日志仅将 native 用户 home 前缀替换为 `<NATIVE_HOME>` 并压缩，原流另在私有证据包保存。临时本地存储随后被清理，完整已取回工具记录仍在保留状态；当前原始流从这些记录重新解码并再次核对原 SHA，不构成新的运行或新的 provider 观察。

这次有完整 suite 汇总的退出 100，不能解释更早 7fc 构建阶段退出 254 的内层原因。后继 native V2、三行排序修复和其他不同源码均需要各自的必要验证。保护主线的 GitHub 必需检查仍是另一个发布条件。
