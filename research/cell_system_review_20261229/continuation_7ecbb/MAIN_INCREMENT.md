# 最新主线有界增量复核：固定策略区间 NDU

**本增量确实增加了已知有限模型中的非零策略改进证据；它没有关闭普通 Agentd、真实 learner/后继采用、HCSN 持久 kernel 或一般 RSI 的未来净收益验证。**

## 固定范围与复核方式

起点为 [4eb2ae0e2cba5bb4401f7f25916d89b9603151cc][start]，终点为
[1ef93c67b0a6b6e0c11b77e4ca2a8922c467a34f][end]。
[固定差异][compare] 共 6 个线性提交、56 个路径，其中 5 个 Rust 路径都在
`codex-rs/hepta-bellman-operator`，另外 51 个为研究、输入、资格或日志原件。

本次只读检查这项新增 API、导出、probe、六个测试、协议/理论和提交内资格回执；
对新增 API 做精确调用点检索，没有扩展成全树复审。5 个 Rust 文件的当前 Git
blob 字节数及 SHA 均与 [执行前 source freeze][freeze] 对应条目一致。
**本次没有编译、运行实验或重新执行任何测试，没有修改他人源码，也没有 Git 写操作。**
下述 99 项测试和 54 案资格属于并发上游已保存的执行，不能加进本轮测试数。
ROG 保留的两份较大原始输出未在此次复核中重新收集；发布记录保留了它们的 seal 与摘要。[gate][summary]

## 新增的实际能力

[实现][implementation] 新增 `improve_stationary_policy_interval_controlled_v1`：
从整个合法域 `L=-M, U=0` 出发，同步作固定基线策略端点备份，并取交收紧区间。
候选动作的优势下界由 `lo T_a(L)-U_s` 向外舍入得到；基线动作优势精确记为
`[0,0]`。只有严格超过冻结余量的候选才替换对应状态动作。端点、点求解、
区间求解与最终候选评价共享同一累计工作 counter；错误不返回部分候选。[implementation]

[理论][theory] 在既定单调、共同收缩的已知有限 count-model 及浮点 enclosure
假设下，得到 `V_pi >= V_b + g >= V_b`。这是一项非平凡的模型内策略改进
结论，不能继续把 NDU 当前进度只描述为上一阶段“54 案全部零替换”。

接口区分达到宽度、浮点端点停滞和轮数上限；它不保证有限浮点预算能识别任意小的正优势。
公开返回值始终为 `AuthorityPosture::DENY_ALL`，没有生产激活权限。
固定终点中该 API 的实际调用只出现在 example probe 与测试中；其余匹配为定义或导出。
[probe][implementation][tests]

## 已保存的有限模型结果

[完整资格][qualification] 与 [独立汇总][summary] 相符：
18 个四状态/两动作模型，共 54 个配置、36 个不同 model/policy 组合。
正常组与不传旧锚点组重复同一基线，不能当作 54 个独立模型或新的持出证据。

| 配置 | 案例 | 达到冻结宽度目标 | 发生替换的案例 | 替换状态 |
|---|---:|---:|---:|---:|
| 正常原策略 | 18 | 18 | 0 | 0 |
| 反转原策略 | 18 | 18 | 18 | 66 |
| 同一原策略、不传旧锚点 | 18 | 18 | 0 | 0 |

全部结果通过相应数值/身份检查；最大最终宽度约 `9.8899896e-11`，低于冻结
`1e-10`。实际批准替换的正优势下界最小约 `3.2909535e-5`。
这些改善相对于预声明的反转有限策略；没有把正常组的零变化写成质量提升。[summary]

既有 576 条 Decimal 策略参考在新决策保存并 seal 后用于核对，另有 144 次独立
标量参考求根。汇总明确记录 `training_steps=0`、`natural_model_calls=0`、
`natural_quality_claimed=false`；旧零替换阶段及旧 SciPy 失败继续保留。[protocol][summary]

已保存测试日志为 **99 passed、0 skipped**；最终回执的 test、fix、build probe、
scientific qualification 四阶段均 exit 0，fix 后未重跑测试。
probe/全资格保存耗时约 5.897/8.813 秒。这些是上游既有记录，不是本次运行或
在线 controller 的净效用证明。[test-log][gate][summary]

## 对原问题的影响

| 待闭合问题 | 此差异是否改变判断 | 直接依据 |
|---|---|---|
| 普通 Agentd 请求使用这些 Cell/NDU 更新 | 未关闭 | 该范围没有 Agentd 接线变更；新增 API 调用仅在 probe/tests |
| 真实 learner、候选采用与后继持续消费 | 未关闭 | 无模型训练/自然模型调用；返回建议策略及区间，authority 为 DENY_ALL |
| HCSN 成为持久 Cell kernel | 未关闭 | 没有 hepta-neuron、HCSN、owner/journal 或对应状态迁移变更 |
| RSI 的未来、扣除成本后净收益 | 未关闭 | 只覆盖已知开发模型；无真实模型误差、生成任务持出收益或生产计算成本闭环 |
| 有限已知模型内可验证的非零策略替换 | **有实质推进** | 18 个反转基线案例全部发生替换，共 66 状态，保留正优势下界与独立对照 |

下一项真实接线仍需：实际 controller 消费候选并遵守权限/采用合同；为 learned model
在自适应访问端点提供同时有效的误差界；把评价、候选查询和失败成本纳入同一状态与预算；
在预声明的未来任务上检验采用后的持续净收益。现有有限模型不劣性不能替代这些证据。[theory]

[start]: https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4eb2ae0e2cba5bb4401f7f25916d89b9603151cc
[end]: https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1ef93c67b0a6b6e0c11b77e4ca2a8922c467a34f
[compare]: https://github.com/TrillionniumFoundation/hepta-private-ci/compare/4eb2ae0e2cba5bb4401f7f25916d89b9603151cc...1ef93c67b0a6b6e0c11b77e4ca2a8922c467a34f
[implementation]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ef93c67b0a6b6e0c11b77e4ca2a8922c467a34f/codex-rs/hepta-bellman-operator/src/stationary_ndu_policy_interval.rs
[probe]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ef93c67b0a6b6e0c11b77e4ca2a8922c467a34f/codex-rs/hepta-bellman-operator/examples/stationary_policy_interval_probe.rs
[tests]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ef93c67b0a6b6e0c11b77e4ca2a8922c467a34f/codex-rs/hepta-bellman-operator/src/stationary_ndu_policy_interval_tests.rs
[freeze]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ef93c67b0a6b6e0c11b77e4ca2a8922c467a34f/research/ndu_portfolio_continuation_20261229/rust_moment_ndu/POLICY_INTERVAL_SOURCE_FREEZE_V1.json
[theory]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ef93c67b0a6b6e0c11b77e4ca2a8922c467a34f/research/ndu_portfolio_continuation_20261229/rust_moment_ndu/POLICY_INTERVAL_THEORY_V1.md
[protocol]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ef93c67b0a6b6e0c11b77e4ca2a8922c467a34f/research/ndu_portfolio_continuation_20261229/rust_moment_ndu/POLICY_INTERVAL_PROTOCOL_V1.md
[gate]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ef93c67b0a6b6e0c11b77e4ca2a8922c467a34f/research/ndu_portfolio_continuation_20261229/rust_moment_ndu/actual_policy_interval_v1/gates_v1/FINAL_GATE_RECEIPT.json
[summary]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ef93c67b0a6b6e0c11b77e4ca2a8922c467a34f/research/ndu_portfolio_continuation_20261229/rust_moment_ndu/actual_policy_interval_v1/gates_v1/QUALIFICATION_SUMMARY.json
[qualification]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ef93c67b0a6b6e0c11b77e4ca2a8922c467a34f/research/ndu_portfolio_continuation_20261229/rust_moment_ndu/actual_policy_interval_v1/gates_v1/qualification_v1/QUALIFICATION.json
[test-log]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ef93c67b0a6b6e0c11b77e4ca2a8922c467a34f/research/ndu_portfolio_continuation_20261229/rust_moment_ndu/actual_policy_interval_v1/gates_v1/just-test.stderr.log
