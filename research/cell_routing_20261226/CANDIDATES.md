# 从 Cell 候选到两仓接收，2026-12-26 晚间补查

基于 UTC 的非原子观察。[21:48 的主跟踪组](checks37.json)、[21:57 的扩大组](checks_extra.json)、[22:09 的主跟踪组](checks38.json)分别保留固定分支头、失败项目与状态。检查数与工作流数按各自标识统计，不相加。重跑和历史检查可以属于同一提交。这里没有把所有失败都归因于候选本身。两次主线均为 Hepta 26eb2d63、Chain 660e56dd。未重新遍历每个旧分支的每一行。

## 扩大组

|候选|提交前缀|失败检查/全部|排队检查|失败工作流/全部|目标分支|
|---|---|---:|---:|---:|---|
|[Hepta #8589](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8589)|114a6418|0/6|6|0/6|main|
|[Hepta #8791](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8791)|d4ec3923|17/73|0|4/5|main|
|[Hepta #8781](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8781)|3c3ceeda|11/53|0|2/4|main|
|[Hepta #4198](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/4198)|50e55cfa|5/43|0|1/3|research/native-agent-20261027|
|[Hepta #8792](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8792)|0344d651|9/65|0|2/4|main|
|[Hepta #8794](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8794)|09c41762|3/28|0|1/4|main|
|[Hepta #8667](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8667)|8c1456ba|17/61|0|3/4|rewrite/hia-integrated-candidate-758fa3df|
|[Hepta #8790](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8790)|7eb5d848|12/53|0|2/4|main|
|[Hepta #8807](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8807)|dd2a8a8e|2/43|24|0/4|main|
|[Chain #1114](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1114)|df192d0d|39/153|0|12/26|main|
|[Chain #1113](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1113)|d9083dd1|33/149|15|12/25|main|
|[Chain #1112](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1112)|c8fdf60a|12/147|0|3/22|main|
|[Chain #949](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/949)|1851ea03|102/152|2|4/6|main|
|[Chain #1103](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1103)|eaa41d97|17/66|0|3/10|fix/chain-usefulness-mixture-current-20261209-0910|
|[Chain #1096](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1096)|2a5e879a|3/14|0|1/1|feature/chain-hia-native|
|[Chain #1098](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1098)|7abd83da|37/61|0|8/9|fix/chain-usefulness-mixture-current-20261209-0910|

- [Hepta #8781](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8781)是研究草稿，提出共享执行主干、四个核族和七种功能角色。原始私有执行材料未随公开投影提供。该方案与工程接收分别看待。
- [Hepta #8792](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8792)将 Sparse 与 HIA MEM 的已提交输出接向 Agentd 选择与后续评价。该候选自身还列出默认采用、完整任务和递归改进的分开验收。它表明简单持久化与消费路径未打通的早期诊断已有对应修复尝试。当前检查未全部通过。
- [Chain #1098](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1098)只针对明确来源对做桥接。其先前测试结论受旧源码路径约束。[#1112](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1112)、[#1113](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1113)、[#1114](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1114)分别记录当前主线整合、分支组合和原有测试。共同祖先和重用的上游结果不构成多份独立证据。最新的 [#1118](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1118)在 22:09 仍有 9 项检查失败、106 项排队。
- Hepta [#8806](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8806)从 5058b70e 变为 099f1a64，均观察到 9 项排队。#8811、#8795 仍分别有 5 和 4 项失败。Chain #1107 有 33 项失败。

## Hepta #8809 的具体复核

[固定父提交](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f83159b4eebcf5ecf23a969fc4481e7ae3976226)上，失败检查从 6/106 变为 9/106。

|问题|复核结果|
|---|---|
|[架构原头](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51996529826/job/160766573068)与[合并预览](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51996529826/job/160766572741)|均在 durable_scaling_tests.rs 的第 64 行收到 CapacityExceeded。前三级规模成功。下方给出硬容量上界。|
|[检查范围](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51996529755/job/160766573870)|两项断言不符，分别涉及 Starlark 构建输入集合、Agentd 原生测试的 CLI 构建次数。|
|[Synapse ARM64](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51996529001/job/160780417841)|依赖单一版本验证失败。锁文件中没有要求的 anymap2 0.13.0，matrix-sdk 和 matrix-sdk-sqlite 均为 0.20.1，要求值为 0.19.1。锁文件已能说明原策略不可满足。未改变策略或伪造环境。|
|[Windows 观察](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51996529865/job/160766566825)|冻结输入核对失败。原断言和资格结论保持不变。|
|四项 Windows 格式检查|单独分支三次提交，详见下表。仅格式层已复核。|

用 [candidate_8809.py](candidate_8809.py) 对固定父提交的检出目录运行，结果应等于 [candidate_8809.json](candidate_8809.json)。七个源码与输入均按内容锁定。原测试每次添加一个保留在 Pending 的新请求。普通请求逐条预留 16,384 字节直至后续状态变动。历史超额时允许原有义务收缩，不能放入这批单调新增的义务。即使所有其他负债为零，也必须满足写入后的日志长度加总预留不超过 67,108,864 字节。

|待处理数|按原编码计算日志字节|预算余量字节|
|---:|---:|---:|
|64|15,350|66,044,938|
|256|61,586|62,852,974|
|1,024|246,698|50,084,950|
|4,036|975,602|7,438|
|4,037|975,844|−9,188|
|4,096|990,122|−990,122|

前三个日志长度逐一匹配 CI。后面是同一格式的推导。4,037 是仅按这两项计算的首个超额点，CI 只报告了失败行。若验收意图是 4,096 条历史记录，可另测包含终结操作的真实历史。若要求 4,096 条同时未完成，必须另作有依据的存储容量设计。未降低并发要求或削减终局预留。

|独立修复|文件数|失败定位|
|---|---:|---|
|[adddd183](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/adddd1837046d8fb8b6f5d3f11f88b6e02ac4e1b)|6|[core](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51996529604/job/160766566355)|
|[b1c1d16b](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b1c1d16baf91026b1f1cff3c8a655c952beaa7fc)|12|[NDU](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51996529989/job/160766572660) 和 [supervisor](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51996529062/job/160766564181)|
|[b85b7786](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b85b77869be476cd04ffe79562946142256a0acd)|25|[Agentd 与 contracts](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51996529505/job/160766569763)|

三组都在两个隔离稀疏副本中使用 Rust 1.96.0 与原 just fmt 生成字节相同的补丁，限定输入的格式检查从失败到通过。第三处核对父提交、树、补丁和远端文件。稀疏副本的全量格式入口不可用，相关 just test 在解析缺失的 utils/yaml 工作区成员时中止，未到编译。没有证明全仓格式、功能测试、CI 或原 PR 通过。未更改原 PR 和主线。

## 相邻研究

- [任务间迁移方案](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0516c7c62caffa9624c3eb4f1cbf97b089d7e9fe/research/cell_utility/circuit_transfer/REUSE_PLAN.md)把前一教师学习的表示与下一教师读出编辑分别计时，还要超过随机冻结表示。此处引用计划，未计为收益。
- [55 项任务重复选教师](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ce7530de63c42cb964d89ff0f9889924470a72e2/research/cell_utility/neuro_joint/relay/direct_repeated/README.md)第四次从 36 提到 37，但四次合计都为 148/220。航空任务无法按档案时间在第四次前收齐前三次反馈。不能从最后一次独立推出在线优势。
- [四端合作](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/265454885a65061afee2239e7eed7f62c816c343/qualification/trajectory-useful-learning/circuit_transfer/SUBSIDY.md)在 128 回合等权时只看单人退出的六组有四组无需补贴，允许任意子集时只剩两组。该研究的净转移条件与[本分支重复来源](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/5ffdca2d48d989f57a1f8ad65f85c47484817903/qualification/cell-routing-20261226/ONLINE_VALUE.md)非负固定预算不同。
- [有符号统计的 HIA 计划](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/c1f93ed527c2cff2c2dfc9bd245e0749bbc1d66c/qualification/trajectory-useful-learning/hgm_plan.md)涉及固定宽度 48 的 Gram 和十类和。与本分支的[稀疏区间程序](HIA_INTERVAL.md)是不同任务。
