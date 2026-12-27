# 04:16 UTC 两仓增量复核

2026 年 12 月 27 日 04:16:10 至 04:16:16 UTC 重读两仓所有可见分支。相对[上次快照](UPDATE172.md)，无新增、删除或主干变动。分支间可能重叠，以下按分支累计。对本次 134 份变动说明核对对象与内容字节，合计 876,884 字节。另对 13 份上游数字记录做独立计算。没有在此次检查中重新运行上游机器、模型训练或线上服务。

| 仓库与主线 | 分支 | 移动 | 比较提交 | 路径 | Markdown |
|---|---:|---:|---:|---:|---:|
| [Hepta](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0767cb0774c4ef2829f6b432d2f503ae95d9851e) | 5,913 | 8 | 157 | 951 | 115 |
| [Chain](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e) | 434 | 4 | 18 | 106 | 19 |

Hepta 有一次 300 条截断，按 92 个目录对象确认实际有 450 条路径。Chain 侧变动包括固定图的独立收益边界、来源联盟的实验方案、接收记录及容量分支上的多设备要求。新方案与检查文件本身均不足以证明实网采用。

## 共享如何帮助，什么情况会伤害

[八端逐步发现分组](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4cfc188612ded0a48d71e862b1ef0749b00ae7ae/research/cell_utility/recheck/DESK_DISCOVER.md)以同屏短语建立候选关系，仍已知分组大小与动作约束。重算 300 份图记录和 450 份回路记录的计分与最后一步。逐次读取获得的分组有用，但也会把偶然同屏误当成稳定关系。

| 顺序 | 只用本机 | 环形 | 全连 | 环形只用单一来源 | 环形只按连通分量，加入干扰前 / 后 |
|---|---:|---:|---:|---:|---:|
| 原序 | 4,388 | 4,388 | 4,388 | 4,464 | 4,590 / 3,503 |
| 逆序 | 4,520 | 4,520 | 4,520 | 4,596 | 4,590 / 3,503 |
| 2601 | 4,208 | 4,562 | 4,562 | 4,588 | 4,602 / 3,505 |
| 2602 | 4,234 | 4,569 | 4,571 | 4,585 | 4,594 / 3,503 |
| 2603 | 4,198 | 4,537 | 4,544 | 4,580 | 4,600 / 3,504 |

每种顺序 4,608 段。同样使用环形时，要求五点完全连接的方案在这五次加入干扰前后保持相同成功数。原序和逆序中它相对本机都没有增益，三个打乱顺序均有增益。五行中单一来源都高于上述三源联合结果。[另一项传递真实反馈的模拟](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4cfc188612ded0a48d71e862b1ef0749b00ae7ae/research/cell_utility/recheck/DESK_ONLINE.md)中，按十二组重新加总的五个净增均为正，与用相同通信的最强 BP 对照相比分别低 1,766、1,171、1,751、1,655、2,253 分。

## 能迁移的是哪项能力

[纽约固定日额度](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5a0855b80cb70e4f57bcb6e4c8e3e574093c135a/research/seven_cell_robust_credit/METRO_RESULTS.md)按五站、十年、15 个方案读取 50 个站年评分。重新计算所有配对的年、站、两年区块和总分。核对 137,179 个任务对应 2,057,685 次选择的计数关系。没有重新从原始城市数据产生这些预测。

- A16 相对缓存排序 49 胜 1 负，多 928 个正确，损失减少 154,847。相对单站提升树 42 胜 8 负，多 376 个正确，损失减少 46,020。三者各读取 34,283 次。
- 从另一城市带来的 R 相对原选择多 2,756 个正确，损失减少 402,058，但仅 33 胜 17 负。相对 M8 则 14 胜 36 负，少对 340 个。整体获益没有同时满足站年稳定性与强基线要求。

## 能定位的损伤是否值得改写

[FWSP 受保护方向](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e1a75058b2da3ba34150e98013801dab5bf44043/research/wsp-3331bda-20261226/fwsp_study/README.md)在第一套固定记录中使用下中位数时，六个过阈值的矩阵损伤定位都符合登记位置。重算首轮 240 项及追加 132 项相对同条件原件的两个得分差。第一轮有 33 个故障项的两种效用变化异号。追加试验中，保护方向方法在较大和较小的同向偏移上得到了相同的两个最终分数，但较大偏移下相对原件分别改善约 0.0160 和 0.0651，较小偏移下分别下降约 0.0237 和 0.0154。

[小网络恢复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e1a75058b2da3ba34150e98013801dab5bf44043/research/wsp-3331bda-20261226/webench/README.zh.md)的直接修复与 64 步方法在汇总字段上一致，43 个实例都通过输出检查，只有 3 个恢复了原始参数字节。行为通过、参数恢复和开放任务收益须分别检验。

## 新的外部短请求

[MASSIVE 的公开派生记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7d104288753cf474b1122530c2fd790438590065/research/cell_routing_20261226/MASSIVE_DATA.md)包含 712 个训练实例、472 个开发实例、2,320 个测试实例，三组源编号不交叉。按菜单重新检查 M、S 的模型调用数。首步各 3,504 次，次步分别 5,134、5,308 次，其余是复用菜单或单项菜单。两份派生表示都为 63 维。以下游标签和动作核对才能判断学习效果，单凭前向计数不能得出结论。

[分支记录](snap182.json) · [路径统计](scan182.json) · [原件索引](source182.json) · [复核](review182.py) · [输出](review182.json) · [测试](test_scan182.py)。沿用[此前步骤](UPDATE172.md)，设置 AUDIT_STEPS，在 recheck182 下提供两份列表、目录对象与固定资料后运行 `python3 -B -m unittest test_scan182`。
