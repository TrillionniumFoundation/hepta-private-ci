# 观察动作之后再跨机结算

[预定流程](SETTLE_OBSERVED_PLAN.md) · [代码提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/695666180ad1e7363ab37bbebaf2a1ffe1a4cfaa) · [跨机核对](settle_observed_cross.json) · [本机核对](settle_observed_local.json) · [拒绝条件](settle_observed_test.json)

**受控测试完成了先观察、后送评、再核对的次序。** 两次复核均表明记录可恢复。8 次采用中有 6 次在实际下一题获益。8 次保持中 7 次的候选与父代做相同动作，剩下一次拒绝了本来会在下一题命中的候选。本批仍然没有正确拒绝不同动作的实例。跨机的 16 例全部超过四秒。下一轮改用[另一个城市的独立时段](FREMONT_PLAN.md)检查这两种能力。

## 证据来自哪些调用

[测试入口](../../codex-rs/hepta-agentd/tests/support/learning_cache.rs)在 A 的六个训练动作之后使用刚拟合的真实表格模型和常量父代。每个槽位先执行十次无分数的观察，再打开五对比较的账本窗口，最后按选择执行一次 C。窗口打开前有 32 条记录，结束后共有 54 条记录。27 次实际调用、17 个带分数的动作，不能把观察和重执行视为独立样本。每个实例另有待确认与最终两次恢复。

[推理端](../../codex-rs/hepta-agentd/tests/support/learning_inference.rs)只在指定的观察运行号允许空分数，检查回执对应的实际输出、运行编号、无观测时刻和 Censored 状态。[外部结算](settle_observed.py)在本机代理收齐十条记录、检查题号、角色、实际动作和十个不同签收摘要后才发送。另一台机器收到十个动作位、批次摘要和题目对应关系的摘要。评分方重建编号和动作，独立扣费与计分，回送十个分数。代理已能看到这些分数。每个再次执行的终端请求必须有相同输出，观察者核对后才取该项分数。再向远端发送实际重执行和打分序列的摘要，取得确认才允许形成选择。前一轮的[预付协议](SETTLE_CROSS.md)仍可单独使用。

| 两机实测 | A / B / C 命中 | A / B / C 实读 | A / B / C 损失 | 采用 / 保持 | 16 次往返合计 | 8 个实例合计 | 最慢实例 |
|---|---|---|---|---|---:|---:|---:|
| 日历 [AC](settle_observed_ac_clock.json) · [B](settle_observed_b_clock.json) | 24 / 47 / 3 | 24 / 25 / 4 | 1446 / 3288 / 320 | 4 / 4 | 60.397 s | 86.084 s | 12.076 s |
| 缓存值 [AC](settle_observed_ac_value.json) · [B](settle_observed_b_value.json) | 24 / 44 / 4 | 24 / 20 / 4 | 1620 / 2475 / 189 | 4 / 4 | 58.628 s | 81.272 s | 11.739 s |

每行分母为 48、80、8。累计 432 次终端调用、864 条记录、160 个无分数观察、272 个计分动作、101 次底层实读和 32 次子进程核对。B 在 Pocket4 的服务时间合计 2.059 与 1.762 秒，包含在往返期间。其余时间包括两端的标准输入输出中继和调度，不能把差额当成链路传播时间。没有延长任何原有证据或请求时限。没有在这轮增加四分之一核资源约束。

日历分组中从零开始的 2 号槽位，B 候选比父代多命中一次，达不到大于二的门槛。实际 C 保持出错。两种分区分别有一次采用后首题出错。每项是一个固定二元选择，正确答案可以由选中动作和自身分数推出。相同动作无从展示不采用的增量价值。以上按命中计，单题命中不能保证整年净收益。

## 边界与复核

- 仍使用两个已披露的固定分区。两端属于同一操作者并已有原始 UCI 归档。模型响应端采用测试用服务，任务是固定感知状态。远端只能核对收到的动作及摘要，不能独立证明源端的真实执行。另用[事后审计](settle_observed_check.py)比较 A、C 现场签收序列和两机各自的实际账簿、计费文件、读取流水。两机从原始数据重建后，[汇总](settle_observed_cross.py)逐字节相同，摘要为 `95cc1482153cdda4a40938c3a8481c6e740a9d27a87c29b8c212f2e79ce0b0c1`。
- [构建](settle_observed_build.json)沿用 signedcheck 配置与相同 CLI，重建 1,262 项中的一项，耗时 224.41 秒。新程序分进程执行[常规集](settle_observed_suite.json) 24/24，开发配置的 learning_runtime 也是 24 通过、1 跳过。包内默认 409 通过、13 跳过，214.366 秒。依赖任务服务的用例单独在本机和跨机执行。两份 Rust 源文件通过 just fmt 和 just fmt --check，排版前后字节相同。没有在排版之后重复测试。
- [负例](settle_observed_test.py)每个分区 29 个拒绝条件，覆盖九条后提前取分、错位、重复事件、分数类型和重执行不一致。另行使用原预付程序重现原本机结果，新程序关闭额外观察时复现两组普通延后评分记录。付款后中途退出仍有成本。需要上一题反馈、状态变化或重执行本身会产生外部作用的任务不适用本方法。

按[分机说明](SETTLE_CROSS.md)准备 Z、SENSOR 和新路径 OUT，BIN 对应本次构建。分机各自运行 settle_split_setup.py 并仅从 B 导出 public 文件。两侧运行 settle_observed.py，按[本机参考](settle_observed_local.py)的 relay 转交消息。最后各运行 settle_observed_check.py 读取所在端的目录。不同运行的事件摘要和时长不会相同。以下前两行可直接复核本次汇总和原归档，后面从新目录运行本机两端。

~~~bash
set -euo pipefail
python3 -B -S settle_observed_cross.py | cmp - settle_observed_cross.json
python3 -B -S settle_observed_cross.py "$Z" | cmp - settle_observed_cross.json
python3 -B -S settle_observed_local.py "$BIN" "$Z" "$SENSOR" "$OUT"
python3 -B -S settle_observed_test.py "$OUT/clock/actor" "$OUT/value/actor" | cmp - settle_observed_test.json
~~~
