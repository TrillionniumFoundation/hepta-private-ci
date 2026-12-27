# 12 月 27 日 01:17 UTC 两仓增量复核

相对[上次快照](UPDATE124.md)，Chain 分页完成于 01:16:58，Hepta 完成于 01:17:06。它们不是原子快照。覆盖全部可见分支引用，核对移动端点的差异、70 篇新增或更新 Markdown 和 [16 个结果或协议对象](source130.json)，共 490,208 字节文档。统计含本研究分支。同一提交或路径可被不同分支重复计入。未逐行审阅每个分支所有历史文件。这里重新核算上游已发布的统计关系，未重训对应模型或重启节点。

| 仓库 | 分支 / 不同端点 | 移动 | 比较提交 | 差异路径 | 文档 | 主线 |
|---|---:|---:|---:|---:|---:|---|
| Hepta | 5,910 / 5,906 | 8 | 95 | 513 | 53 | [26eb2d6](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/26eb2d635916be55600fdd1c47cc4d07d24e2805) |
| Chain | 434 / 432 | 4 | 12 | 103 | 17 | [660e56d](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e) |

## 权重和轨迹

[ABCD 会话比较](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5ac7462a46f6366bdd85d644878f4c9472b83b0/research/cell_utility/action_transfer/README.md)是针对“直接写权重能否代替反传”的更严格反例。复算 1,004 段、6,665 个决策位置。三个种子的解析方案分别整段正确 128、124、120，普通八遍反传 181、187、183。误发降至 232、239、249，对照 438、426、471，但实际调用位置命中也都下降。解析拟合耗时 1.471、1.244、2.827 秒，对照 1.419、1.234、1.962 秒。此处只比较拟合，另有共同前处理开销。[完整 Qwen 编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4a47e2c96408df9bba28676a9926ab79be850642/research/wsp-3331bda-20261226/qwen_full/PROTOCOL.md)在该端点是试验方案，不能提前算作结果。

[本地教师](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/593477d47d404ca377ce7fccefcb29cf9d20d689/research/cell_routing_20261226/OPEN_TEACHERS.md)与[读出试验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/593477d47d404ca377ce7fccefcb29cf9d20d689/research/cell_routing_20261226/OPEN_STUDENTS.md)的自由条件未产生合格训练示范，禁止重复后 Qwen3 只有 4/64 条合格，全部是商品查询。在 78 项测试上，使用文本、SmolLM2、Qwen3 特征的岭读出对应 1、3、3 项正确，BP 均为 3。替换成 64 条人工真值时才分别得到 21、4、3 和 19、39、24。[原生四机记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/593477d47d404ca377ce7fccefcb29cf9d20d689/research/cell_routing_20261226/OPEN_NATIVE.md)两种条件各 4,768 次判断和 112 次恢复，中心化读出参数改变均为零。若标签恒为 c，则任一特征满足 nΣxy−ΣxΣy=0。增加相同目标的 Cell 数不能解除该退化。岭读出两条件共核对 21,104 个二元判定，禁止重复时组合题仍为 0/2,048。

## 有用功要验证什么

- [模拟业务终态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5ac7462a46f6366bdd85d644878f4c9472b83b0/research/cell_utility/neuro_joint/relay/direct_compose_state/README.md)与[跨教师交织](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5ac7462a46f6366bdd85d644878f4c9472b83b0/research/cell_utility/neuro_joint/relay/direct_compose_splice/README.md)都按两个域和两个分区核对任务摘要。剔除四个目标有异常的零售任务后，1,920 条有效轨迹有 2,795 次写调用。按全体归档计的写次数多 48，分母需分开。640 组中联合状态与答复多 2 组，限定 534 组无异常记录后增量为零。比允许单源重排多出的 4 组交织收益全在训练，216 组留出增量为零。
- [取得下一条回复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5ac7462a46f6366bdd85d644878f4c9472b83b0/research/cell_utility/host/variants/follow/README.md)令双教师的正确数由 4 到 7，错误由 33 到 26，净分从 −32.98 到 −24.71，仍低于同等待的单源 −21.71 和空建议 0。[异域替换](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5ac7462a46f6366bdd85d644878f4c9472b83b0/research/cell_utility/neuro_joint/student_teacher_crossfrontier/README.md)两种混合在零售的最高精确率仅 18.2123% 和 15.9801%。当漏报成本四、误报一，正节省需超过 20%，任何这些阈值的随机混合也无法严格节省。
- [固定读出行验证](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/be2b6f81f9a1627c140aedfd04ec389d35b84211/qualification/trajectory-useful-learning/checked_rows.md)有特征、顺序、标签与行数条件。[本地结算会话](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9e6ebea434ac58536067595ba0f315bf81e81d09/tests/experiments/cell_v10b_owner_session/README.md)四套调度均为 36 个阶段。[交付核验](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9e6ebea434ac58536067595ba0f315bf81e81d09/tests/experiments/v10b_pacer_delivery/README.md)六秒预算下，两个读者分别达到高度 184 和 178，超过要求 130，但指定的 192 和 183 尚未开始接纳，分别迟约 1.125 和 0.578 秒。仅凭高度无法证明特定交付。保留原有 HOLD_NO_GO。

[快照](snap130.json) · [扫描](scan130.json) · [核算](review130.py) · [结果](review130.json) · [断言与变动检查](test_scan130.py)。目录沿用早期清单和按版本保存的公开对象。

```sh
python3 -B scan_steps.py "$AUDIT_STEPS" 88 94 99 105 110 115 124 130 | cmp - scan130.json
python3 -B review130.py "$AUDIT_STEPS" | cmp - review130.json
python3 -B -m unittest test_scan130
```
