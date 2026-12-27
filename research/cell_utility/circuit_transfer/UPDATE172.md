# 03:42 UTC 两仓增量核对

2026 年 12 月 27 日 03:42:13 至 03:42:21 UTC 重新分仓分页。相对 [03:03 快照](UPDATE161.md)均无新增、删除或主干移动。16 个分支发生变化。按分支统计比较提交和路径，可能重叠。另对以下八份上游定量记录复算。没有在本地重训上游权重、重跑 T4 或替代项目方正式验收。

| 仓库与主干 | 可见分支 | 移动 | 比较提交 | 路径 | Markdown |
|---|---:|---:|---:|---:|---:|
| [Hepta 0767cb07](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0767cb0774c4ef2829f6b432d2f503ae95d9851e) | 5,913 | 11 | 219 | 1,309 | 148 |
| [Chain 660e56dd](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e) | 434 | 5 | 27 | 376 | 30 |

两个比较到达 300 条上限，分别沿 62 和 50 个目录对象重新对照，确认 Hepta 的 369 条和 Chain 的 342 条变更路径。178 份 Markdown 共 1,264,939 字节，按位置和对象核对。涉及当前实验的具体结论如下。

## 能保留哪些已有能力

[同一批 576 条路径](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/5b821d2653aa55b909d2a6837b90fca4fdceb318/qualification/cell-routing-20261226/DESK_BUDGET.md)，每个初始观察对应 12 种可能。取 13 个上游最小代价 c(j)，从只有零成功可行开始，按 48 个初始观察逐组更新 dᵢ(k)=minⱼ[dᵢ₋₁(k−j)+c(j)]。所有 577 个成本点重建一致。每条最多再看 0 至 4 张卡时，理论最多成功 48、144、288、576、576 条。

| 要求 | 额外读取的最低次数 |
|---|---:|
| 任意完成 300 条 | 764 |
| 保住中秩分流原有的 300 个成功 | 936 |
| 复现包含失败的完整动作 | 1,056 |

这里从上游单开场下界重算了任意命中数的总代价。另两项取自相同版本的固定策略逐项记录，未在本地重新穷举其约束树。保持总正确、保持题目身份和保持整条行为是三个不同验收条件。

[跨任务连接](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5b8c9853c95e67558e68f693ad09861758da916f/research/cell_utility/recheck/DESK_TRANSFER.md)把另一任务学到的词项并入本机，熟悉任务由 576 成功减至 480。新表达成功均为 288，但调用由 1,232 增至 2,032，净值按 100×成功减调用下降 800。复核全部行的分组总和、得分、相对新增和退步。这部分是离线复算。

## 分布变化与 HIA

[22 个固定策略](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ba7e8493b6420bbfcb64c7f642c5069fae26b96f/research/cell_routing_20261226/DESK_SHIFT.md)形成 462 个有方向的替换。逐行核对两个可承受上限与联合上限。零偏移有 230 个替换提高均值，仅 55 个同时通过分布条件。把 4,608 份权重的移动预算增加到 230 份时，仍有 165 个提高均值，仅 1 个同时通过。461 份时是 136 和 0。没有替换在十二类表达逐一通过严格改善。

对该任务的 HIA 记录，每个规模 9 组、每组 1,500 次，重新计算中位数。单条频数时 C、HIA、Python 各约 1.21、2.27、23.89 微秒。64 条时约 2.08、17.56、170.37 微秒。这里是已打包的比较内核。这不能替代端到端计时或链上吞吐。

## 直接编辑与持续演化

[上游 T4 合成网络](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e45074dc7bfabdc5da41de41392da557e7b09bf5/research/wsp-3331bda-20261226/contrast_gpu/README.zh.md)在两组训练中，直接解与 64 步、512 步反传保存的 FP32 权重摘要相同。正信号训练直接解七次中位耗时约 0.955 毫秒，上游记录的两种反传分别约 54.11 和 431.39 毫秒。这些拟合成本不等于重新部署所需时间。相对父模型的交叉熵变化在信号保留、消失、反转时分别为 −0.05574、+0.22352、+0.61005。三种方法在这些测试中同涨同跌。输入规律改变时，即使精确复制较慢求解器的权重也不会自动保护原模型。

[七 Cell 排序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2238c6e5f249b88f5bb634dc0c22b4c4c3b8b28f/research/seven_cell_robust_credit/GROW_RESULTS.md)中，对五个区块的汇总重算，固定排序 A16 比缓存大小 X 多 1,338 个正确动作，损失由 3,636,893 降到 3,440,916，下降约 5.39%。四轮后继检验通过数为零。已验证的是一个给定策略在该组数据上的收益，尚无自动继承带来持续改进的证据。

[变动与文档对象](snap172.json) · [量化证据索引](source172.json) · [复核程序](review172.py) · [结果](review172.json) · [变异测试](test_scan172.py)。按[上一轮](UPDATE161.md)补入步骤 172 的公开原件、分支列表及目录对象，设置 AUDIT_STEPS 后运行 `python3 -B -m unittest test_scan172`。
