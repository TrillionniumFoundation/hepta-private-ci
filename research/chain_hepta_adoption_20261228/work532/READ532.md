# P532　把历史证据完整性与当前源码适用性分开验收

接续 [联合报告](../work530/REPORT530.md) 与 [72 个有限模型策略选择](../work531/READ531.md)。观察于 2026-12-29 UTC。[固定 Chain 提交](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/660e56ddb933c9a30740599d86ea932d07dc6f5e) 对应的 [基线运行 51581706042](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/51581706042) 未通过。**[已验证]** 复现了其中一项首个失败，并将原因定位到保留证据与清单的字节差异。**[未解决 / 纯概念]** 当前主线放行、授权恢复历史材料、其余三项直接失败的内部根因。

## 1　控制变量复测

使用 [主线原检查器](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/scripts/ci/check_pon_evidence.py)，由同一个程序读取 [固定历史树](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/5d59b9540268914794a62e8fa237caf999499314) 和当前树。取两个提交中的 877 个不同 blob，逐一核对 Git 身份与原始清单。两套快照有同一份清单，均覆盖 43 个保留文件及 704 个源码绑定。取源通过 HeptaRuntime 上的只读公开 Git 访问。运行在无外网的临时目录，Git 对象只读，每次单独建立临时索引。没有重新执行历史模型训练或原生基准。

|输入投影|43 份证据与清单一致|704 项源码与清单一致|原检查器退出码|返回的当前源码适用性|
|---|---:|---:|---:|---|
|历史证据 + 历史源码|43|704|0|真，仅对历史投影成立|
|当前证据 + 当前源码|37|581|1|未返回，提前停止|
|历史证据 + 当前源码|43|581|0|假|
|当前证据 + 历史源码|37|704|1|未返回，提前停止|

后两行仅用于诊断，均非真实提交。四组均调用固定当前检查器，历史树中自带的旧检查器未参与。两个外层解释模式的结果完全一致。当前文件总计 459,584 B，历史文件 484,372 B。两个失败都先定位到 campaign-logs/native-probes.log。完整差异还涉及 campaign.json 及四份原生日志。源码差异 123 项，分布在 trillionnium 84 项、formal 34 项、config 4 项、scripts 1 项。源码发生变化本身不会触发这次证据摘要报错。检查器返回成功也没有授予独立接受或生产激活。

[维护约束](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/modules/M17_EVIDENCE_SECURITY_TECHNICAL_SPEC_V1.md) 与 [历史包说明](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/evidence/pon-v1/README.md) 要求保留旧版、失败和原始绑定。没有改写旧摘要、恢复或再次发布原始日志、切换判据或修改主线。恢复动作依赖历史材料的发布许可与保留要求。可以在隔离环境中继续复核历史完整性。当前源码需要另立带版本、执行环境和真实测量的新证据，不能借用历史通过记录。

## 2　基线失败分类

[已验证] 严格按 GitHub 作业结论统计，共 14 项，5 项成功、4 项跳过、4 项直接失败、1 项汇总失败。详见 jobs532.json。关联三项作业只复核公开日志及工件元数据，尚未展开工件内部的子程序回执。

|作业|可确认的最深执行位置|尚缺条件|
|---|---|---|
|[external-evidence-contract](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/51581706042/job/160321540017)|首个历史文件摘要不符，已复现|满足历史保留要求后重跑原始检查序列|
|[protocol-contract](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/51581706042/job/160321540398)|第 8 步，构建准备成功，服务返回 1|工件 17922745514 中子程序结果、原始 manifest|
|[cross-arch-cost x64](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/51581706042/job/160321540277)|第 12 步，构建准备成功，服务返回 1|工件 17919531726 中逐阶段结果|
|[Rust quality](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/51581706042/job/160321540338)|依赖策略拒绝，未按日志推定具体依赖|原策略结果与修订后同源复测|
|[rust-baseline](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/51581706042/job/160727526867)|要求两个分片都通过，runtime 通过、quality 失败|上游分片均通过后重跑汇总|

跨架构一致性作业本身成功，不能从中推出 x64 原生服务已通过或满足速度目标。父进程返回 1 的日志不足以断言超时或某个具名测试首败。

## 3　复现

在包含两个提交和所需对象的本地 Chain 克隆中运行以下命令。令 R 指向本目录绝对路径。脚本需要 Python 3.11+、Git 和临时磁盘。脚本退出正常只表示复现实验跑完。读取结果时须核对每项 checker.exit_code。脚本不作为生产准入开关。

```sh
python3 -ISB "$R/replay532.py" | cmp - "$R/results532.json"
python3 -ISBO "$R/replay532.py" | cmp - "$R/results532.json"
```
