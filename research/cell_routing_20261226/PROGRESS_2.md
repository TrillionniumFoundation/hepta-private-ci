# 两仓进入在线训练和计量阶段了吗

[首轮盘点](AUDIT.md) · [最初 54 次动态复核](PROGRESS.md) · [Hepta 源码](HEPTA_SOURCES.md) · [Chain 源码](CHAIN_SOURCES.md) · [本分支实验索引](README.md)

**固定表示的小型读出可以在授权后更新和撤回。实际模型改善、多个改动联合采用、用户消费和 PoN 资格需要各自的证据。** 看到同一仓库内有这些模块，仍无法证明同一次任务已经走完全程。以下把别的分支报告的结果同本分支直接执行的实验分开。

## 12 月 27 日 05:56 至 05:58 UTC 的分支清点

[记录与摘要](branch_inventory105.json)按分支名排序，每行分支名、水平制表符、40 位提交和 LF，取 UTF-8 的 SHA-256。与首轮相比，新增和移动包含本项目自己的独立研究分支。分页期间引用可能继续移动。只在每个分支名唯一时计数，不能当成原子快照或逐个分支全部验收。

| 仓库 | 分支数 / 不同头 | 新增 / 消失 / 原名移动 | main / 文件路径 |
|---|---:|---:|---|
| Hepta | 5,914 / 5,910 | 9 / 0 / 12 | [fa24ba17](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fa24ba17912cf340026b16662e2a3682af198858) / 20,849 |
| Chain | 434 / 432 | 5 / 0 / 4 | [660e56dd](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/660e56ddb933c9a30740599d86ea932d07dc6f5e) / 41,872 |

最初对 Hepta 六类源码和文档的对象核对覆盖 11,275 个路径，Chain 的模块复查覆盖 18 个模块、39 项操作和 259 处符号绑定。主线全树按路径、对象和增量跟踪。以下依据研究目标进行内容审阅。源码词形命中不说明运行时必达，也没有把所有历史文件逐行审读。

## 主线新增证据

从 0767cb07 到 [731ae66e](main_files55.json)，119 个新增、1 个修改，共 966,449 字节。从这里到 [fa24ba17](main_files57.json)，76 个新增、3 个修改，共 564,586 字节。分别读回全部 120 和 79 项，按 Git blob 比较。这里按变更次数统计，改两次的路径计两次。两批均位于 WSP 研究目录。Chain main 与首轮相同。两仓的研究结果不能越过原生产开关。

- [第四批](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/731ae66ebe30e5b4591a149c1204d91d143eb571/research/wsp_continuation_20261226_29b5/FOURTH_BATCH_FINDINGS.zh.md)在 512 对新世界的两个环境律上报告，加入分布守卫后的 Direct 在独立律的经验 J 增加约 0.00446，但原先锁定的 42 个总体联合置信条件没有一个通过。其后的正下界依赖模型环境律的结构证明，不能外推到任意真实用户。
- [第五批](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fa24ba17912cf340026b16662e2a3682af198858/research/wsp_continuation_20261226_29b5/FIFTH_BATCH_FINDINGS.zh.md)给历史 Laya 的父子各自相同校准预算，32 条输入 Brier 改善从约 0.000700 缩至约 0.000000202，两者都命中 9 条。必须先把父模型也校准好，才能解释增量。另一项 E6 的 17 个参数修复在旧训练环境 J 增加约 0.000174。
- [第六批](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fa24ba17912cf340026b16662e2a3682af198858/research/wsp_continuation_20261226_29b5/SIXTH_BATCH_FINDINGS.zh.md)的同半径 49 参数直接解和 Adam 均改善代理而降低完整 J，分别约 −0.002474、−0.002393。全 MLP 的 4,324 参数 Adam 修复七项目标动作但破坏 21 个受保护动作。Q46 与 Belief17 改不同参数行，联合后却产生额外 26 个动作变化、九个新可达状态，23 个世界有交互。J 上升约 0.000195，均值下降约 0.000593，违反采用条件。因此必须在最终合并状态重放后继任务，不能只比较两个补丁的范数或各自独立的验收。

## 候选分支和执行情况

[55](checks55.json) · [56](checks56.json) · [57](checks57.json) · [58](checks58.json) · [59](checks59.json)。每轮按 PR 的实际头读取检查及 workflow，数量是不同口径，不能相加。下述研究数值来自相应分支公开报告，未重新训练其完整生成器。

- Hepta #8806 的[第 452 轮](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cac0feac43b44a59ddf8816d1a58485305353564/experiments/multimodal_output_portfolio/PROGRESS_452_ZH.md)报告两个预定方向的梯度通过差分，原硬输出没有改善。[第 453 轮](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b8025d046da637a8756090a8245608a82dea082/experiments/multimodal_output_portfolio/PROGRESS_453_ZH.md)将两行已用于训练的文字质量分别从 3/5 和 9/14 提到 1。相同共享头的递归效用为 0.835703，静态立即输出为 0.970968，递归少约 0.135265。动态优于旧静态不能推出优于新静态。
- [第 454 轮](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99d375bc909b2f416d0463ec96a757052e8dcf0a/experiments/multimodal_output_portfolio/PROGRESS_454_ZH.md)为合并提交。另对 7b8025d0 和 99d375bc 的树递归比对，230 个树比较、1,386 个相对第一父的变动路径，第二父为 731ae66e。不能用单页文件数估计整个合并范围。[第 455 轮](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6e8e32736b879f4a5d1db4bb52f95a44b1deb0ed/experiments/multimodal_output_portfolio/PROGRESS_455_ZH.md)又纳入 fa24ba17。它给出固定状态、概率和成本下统一改进向根传播的条件。实际 Runtime 在模型调用前因宿主没有带入原作业绑定而退出，不能计入模型运行成功。
- [#8809 的最新一段变更](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/e2afb5b21debef7a55479b6721a53965f5893feb...e56fd240b86d6843db9f23e3bf8eb4aeb8d42719)有 4 个文件，和旧的七个容量及依赖输入、43 个格式修订文件都无交集。更早的增量有交集。[格式分支](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b85b77869be476cd04ffe79562946142256a0acd)只是针对先前的提交，不应直接套在现版本。第 59 次复核中该 PR 有 89 项排队，#8806 有 11 项排队。#8811 和 #8795 分别有 5、4 项失败。Chain #1107 有 33 项失败，#1118 为 3 项通过、3 项排队、1 项 CodeQL 失败。不从状态名推断故障原因。
- [另一组 Hepta 研究](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/34740a74277f7e9cd958cd2749fc2fc17315af89/research/cell_utility/circuit_transfer/INDEX.md)和[其 Chain 复算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9b22925288319322929c75947a626235accadc17/qualification/trajectory-useful-learning/circuit_transfer/README.md)已延伸到多语菜单。其八条边完成 1,028，固定八边 1,020，全连 1,043，退出后仍有子集退步。训练条件、接收者和面板不同，不与本分支的[四边比较](MASSIVE_RESIDUAL.md)加总。

本分支的[观察与撤回](MASSIVE_ONLINE.md)、[匹配比较](MASSIVE_MATCH.md)、[增长分解](MASSIVE_GROWTH.md)和[独立记账复算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/c7903de7150ecf779767c6e9f073b84289f29779/qualification/cell-routing-20261226/ARRIVAL.md)保留了失败结果。真实第三方用户的持续授权、独立终局、发布后消费与撤回后停用没有被这些公开模拟替代。
