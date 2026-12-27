# 主线增量与本轮研究覆盖

原主线固定审计 `1c9bba2f4add855f5f47bde99d340bad3b7ab731` 的清单包含
12,594 个 blob、176,161,139 字节，其中12,348文本与246二进制。
这些数字属于该固定快照，不能当成任意后续分支的当前文件数。
原始清单、方法与语义审查入口见
[REPOSITORY_AUDIT_ZH.md](../../hcsn_moving_boundary_20261218/audit/REPOSITORY_AUDIT_ZH.md)。

本轮核对 `009f20254945e6a3b7220c9f43a22a0522d35940` 到
`14454b96147fb56f24b9ac83fc61c0b08a2cc6d7`；GitHub main 再读仍为后者。
两端比较为 ahead 26 / behind 0，merge base 等于前者，净变化如下：

| 文件 | 新增 | 删除 |
|---|---:|---:|
| codex-rs/hepta-agentd/src/automation_effect_host.rs | 4 | 6 |
| codex-rs/hepta-agentd/tests/support/native_capture_driver_host.rs | 3 | 0 |
| codex-rs/hepta-automation/src/authorized_effect.rs | 15 | 8 |
| codex-rs/hepta-control-plane/src/organ_registry_lifecycle_tests.rs | 4 | 0 |
| codex-rs/hepta-infer-worker-host/tests/final_use_process.rs | 9 | 2 |

合计 +35/-16。26 是新增可达提交数，不是26个净修改文件；差分没有修改
研究/神经元/NDU/权重编辑的科学子树。此次查询的文件身份保存在 `main_delta.json`。
这五个外围修改并没有把本轮研究实现接入 main。

研究分支恢复基准 `665bc25d58735ef0386a850aac973df9d71dc903` 的 HCSN 子树
另有未截断836文件清单、15,319,563字节。恢复并校验227个所选源码、理论、协议
文件，共1,650,689字节；内容按 Git blob 身份核对。其余原始结果和历史资料按
具体审查任务读取。本轮新模块逐项记录冻结源、独立参考、原始数组和复核。

全仓清单是覆盖证据；定理和数值资格属于相应文件/参数范围。这些记录不等于
逐行人工理解全部主线、全部5792个分支，或已经完成生产系统的全域形式化证明。
