# 59395：三个失败 fixture 的精确回归通过

固定源 `59395d7289d05f54dd4830a0a5c2d1843af79cd3` 的三个指定回归实际全部通过：**3 run、3 PASS、0 FAIL、0 TIMEOUT，453 项按原精确选择器未运行**。nextest 用时 13.787 秒；包含编译的原始 `just` 调用为 744.500797 秒。nextest、just 与外层原生任务均返回 0，完整 source/helper/observer 后置检查通过。

## 本次真正执行的用例

| 包 | 原完整用例 | 结果 | 用例耗时（秒） |
| --- | --- | --- | ---: |
| `codex-hepta-agentd` | `intelligence_product::tests::signed::intuition_cannot_select_an_ndu_rejected_candidate` | PASS | 0.172 |
| `codex-hepta-infer-core` | `durable_control::reservation_merge_tests::four_pending_journals_replay_and_release_only_their_own_reservations` | PASS | 5.287 |
| `codex-hepta-infer-core` | `durable_control::reservation_merge_tests::mixed_reservations_bound_admission_but_allow_all_four_terminal_writes` | PASS | 7.106 |

原始输出明确写出 `Starting 3 tests across 25 binaries (453 tests skipped)` 和最终 3 PASS。`TEST_COUNTS.json` 从完整原始 stderr 的逐用例行及 summary 重建；不以 selector、构建成功或退出码单独代替实际用例计数。

## 修复范围和这次验证的含义

59395 相对 054cc 只有两个测试文件变化。组合 journal fixture 原先同时给出 authority witness/frontier、却遗漏 extended group 另外五个字段，首次 dispatch 在到达组合容量断言前被拒绝；17949 补齐了该 fixture。同一 signed fixture 后来把 intuition 候选排序，但 legal 候选仍保持旧顺序；59395 对 legal 候选作相同排序，并在原失败断言附加 Debug 信息。

原来的组合容量、四类 reservation 释放/终态写入，以及 signed Rejected、无运行和 active-zero 断言均保留。本次结果证明这三个修正后的 fixture 已实际越过前置校验，并满足原断言。它不重分类 054cc/331 原失败，也没有重跑整个先前的 329 项或 1171 项 suite。

此前 objective 初始化和两项容量用例的 TIMEOUT 是独立范围。本目录没有执行这些用例；后续独立插桩诊断与 evidence 性能候选必须各自保留实际结果，不能从这里的三个 PASS 推断它们已经解决。

## 固定输入和实际执行链

源码树为 `ebb3f3afdb65f217a43c0dbf047c202583f60734`。493 项输入清单为 92,145 字节、SHA-256 `ef73f3e1fcd4be1b471e55ff4036e6d77b8f18a356880a9c41b4943f0e41ba3e`；原样清单和已成功的正常 helper 构建回执通过 `SOURCE_AND_HELPER_REFERENCE.json` 指向执行 capsule。实际 helper result 的原始 SHA 为 `ae84d968566aa2ce0888e0733ae60b001448eb5c87bf1bcdbef0da541e89c9d9`。

执行 driver 原样公开为 `GATE_DRIVER.py`，7,756 字节、SHA-256 `2c203996327c58a2a7bfeb4cf2bcee4a52bf96f05490170721e2b10f076ff628`。单一原生 job `1a2938a961b-774e-c574` 调用原 `just test` 配方，指定两个包和三个精确 selector，`--test-threads 1 --retries 0`，没有 overlay、修改 watchdog、增加信号处理或重试。observer 原始记录只有一次 metadata 返回 0 和一次 nextest 返回 0。

前后检查确认 HEAD/tree、493 文件、Cargo.lock、helper 二进制、observer 全部不变，工作区保持干净。helper 二进制的 565,222,704 字节及 SHA 是原生主机观察值；本地没有下载该完整可执行文件。

## 原件保存与公开投影

原 stdout 7,562 字节、stderr 61,450 字节均已完整取回，终态 complete/durable、未截断、未自动重试、无外层任务 timeout。exit/witness 与实际 job/nonce/日志长度逐项匹配；完整私有工具对象 bundle 为 95,103 字节、SHA-256 `3f057d608edc01670eee629ac8c2dc0c2d8239387a9fb995022ccd1758b5082d`。

公开日志只替换声明的私有 home、目标、地址、邮箱与 launch nonce，再无损 gzip；不删警告、行或原始空白。公开 exit/witness/receipt 是派生表示，witness 内的 SHA 仍指向私有完整 exit。`IDENTITIES.json` 明确列出原始、投影和 gzip 身份。旧 7fc 构建期 254 的根因仍未确定，本次 PASS 不能追溯证明其原因。
