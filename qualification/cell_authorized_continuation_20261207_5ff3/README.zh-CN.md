# 原始 gen2 父本与新 ModelUpdate 正式生成并发布 gen3

本回归闭合了 Stage 1 尚未完成的第二批正式授权路径。第一次在真实 Memory Replay / ModelUpdate / strict journal 下拟合并发布 gen2；第二批读取同一 CURRENT gen2，在新的真实 Memory owner 与新 exact purpose 下先冻结原 journal preview，释放 Memory 锁后单独颁发新的 ModelUpdate，再在双来源 live consumer 内完成 gen2→gen3 的原生训练。

两套 HostCurrentCut owner 属于同一 authenticated agent/workspace，使用不同实际数据库，由同一 operator 管理；不证明跨独立用户 A/B 授权。两批 purpose 不同，旧 grant 没有重标、新 grant 没有冒充旧授权。父本 artifact 和 ordered action binding 必须与 fresh learner 完全相同。gen3 的发布重新进入两个原 Memory owner，重验父本 CURRENT、完整祖先和新源 strict completion，使用真实签名 Artifact owner 写出 payload 和 CURRENT；随后重新打开原 gen3 journal、独立 witness、Artifact owner，从原发布文件读回同一 gen3。

第二批固定 2 个新 authored training rows 和 1 个第一批已有 retention input；全数据在拟合前写入文件并固定 SHA256 955dd4dbd1dabeda3b432ed3e9339f419f59f8983a290a9971e2793bfba6b452。数值计划未放松：原 retention error 增量上限仍为 0。这是一行保留回归，不证明所有旧能力保持；没有真实用户、teacher provider 或独立测试主体。

## 实际结果与边界

gen2 原父本 SHA256 10b17ffaa25088dbb610bd91d4e942af6755470c6fa2b743e5e1e16e06b91f50；正式 gen3 SHA256 0ad7061e67085f0ae212ecd01f6bd832c1be08a3a5132fe39f733efadbdfdf63，691 bytes；gen3 action binding c83bcff75f0cbfe5df2ae6126f215eefbfb6a3fe142dfa3593f1089c6cef15be。原 fit 和 publication outcome、两边后置结果、实际 signed publication receipt 均保留在本目录。

真正撤回祖先数据集后，gen3 消费在 admission 前返回 Manifest(WithdrawnDataset)。另外在一个已进入的 paired callback 中真实撤销新 Memory registry lease，仍返回已完成 outcome，并保留 Memory Ok 与 Current [Ok, Err(SourceUseDenied)]；再次进入被拒绝。无回退 grant 或重做拟合。

`just test --locked --offline -p codex-hepta-agentd --test cell_head_authorized_continuation --test-threads 1 --retries 0` 首次运行即 1/1 通过，4.635 秒（Nextest 4d1d32e2-9e69-4cc4-a75e-901cdcd97e91）。本回归共 2 次真实授权合成拟合（第一次 gen1→2、第二次 gen2→3），无自动重试；Memory pair 自身的两个先前失败已在前一阶段完整记录。

实际测试 codex-rs 树 c088b7bd61f2450ba22c082a92925a43d757fa3b，基于与上游代码一致的本地 projection。source-identities.json 同时保留测试时和格式化后逐文件摘要；.github / qualification 仍是投影差异，不能声称全仓 checkout 测试。scoped just fix 与 just fmt 均返回 0；格式化后按 AGENTS 未重跑测试。新 include_bytes fixture 已被原 BUILD.bazel 的 dense_cell_head_publication/** compile_data glob 覆盖，未添加依赖。

## 单次分段计时

| 实际边界 | 纳秒 | 包含关系 |
|---|---:|---|
| 双 Current / SQLite / binding admission 到 callback | 74097250 | 位于训练 join 内 |
| parent wrapper | 347923125 | 含下列 fsync 与 strict run |
| parent admission fsync | 4139084 | 位于 parent wrapper 内 |
| fresh journal.admit(...).run() | 184070666 | 含授权、数值 attempt、日志完成 |
| 数值 learner attempt receipt | 998875 | 含 fit 与 1 次 parent / 1 次 candidate retention |
| 训练 pair 总 wall | 469247250 | 含 admission、wrapper、postchecks / release |
| candidate.publish(...) 调用 | 165627334 | 位于发布 pair 内 |
| 发布 pair 总 wall | 548064458 | 含再验父本、publication、双来源后置检查 |

这些嵌套区间不能相加。没有把纯 solver 与完整训练比较；也没有足够证据把非数值开销单独归因给签名、磁盘或某个检查。此为一个固定小 fixture 的单次观测。

## 剩余产品缺口

生产 operator CLI 仍缺显式的既有 owner/Artifact 恢复配置和持续批次调用；本阶段闭合的是原生 library route 加真实 owner 集成回归。candidate_adopted=false，provider_calls=0，proof_of_useful_work=false；并未形成独立用户 B 的 prospective utility、实际策略采用或奖励结算。测试末尾祖先及 fresh Memory owner 已真实撤回，存档 bytes 只能表示历史数值结果，不能被当作当前采用/结算授权。

## Stage 4 补充：冷恢复范围

本阶段重开了原 journal/witness 与 Artifact owner 文件，但仍保留内存中的
PublishedCellHeadArtifactV1；不能据此声称该对象消失后的完整进程冷恢复。
后继 publication_ack_recovery_20261207_5ff3 已验证不保留旧 Published 值、
从实际 ACK 在新作用域重建；Artifact CLI 独立进程恢复另行验证。
