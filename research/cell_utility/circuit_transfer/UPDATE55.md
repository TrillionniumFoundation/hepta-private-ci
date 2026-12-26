# 2026-12-26 18:34 UTC 双库复查

[前一轮](UPDATE49.md) · [七段 Git 比较清单](audit55.json) · [校验](test_audit55.py)

所读主线仍为 [Hepta 26eb2d63](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/26eb2d635916be55600fdd1c47cc4d07d24e2805) 和 [Chain 660e56dd](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e)。17:25 后参考研究分支前进 106 和 4 项提交。下表累计按各段比较分别计数，路径可跨段重复。本机核对 88 份 Markdown 的 Git 对象，共 415,686 字节。仅列出下文实测项目，未逐行审阅全部分支。

| 观察时刻 | Hepta 新提交 / 路径 / 文档 | Chain 新提交 / 路径 / 文档 |
|---|---:|---:|
| 17:55 | 46 / 186 / 38 | 2 / 8 / 2 |
| 18:09 | 23 / 78 / 14 | 0 / 0 / 0 |
| 18:25 | 24 / 110 / 22 | 1 / 5 / 1 |
| 18:34 | 13 / 60 / 10 | 1 / 4 / 1 |

[并行目录核查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0aa5a9564ba0815a28cce616a8b1ba78178720a4/research/cell_utility/recheck/DEC26_1818.md) 在 18:18 报告 5,907 与 434 个分支，Hepta 345,379 个文件对象，其中指定 Rust 范围约 30,161 项。还报告两个末尾无法解析的 JSON，未将缺失内容作为证据。[Chain 新一轮](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8575e96cbc500ed6062a01fdc7ab1668f8b8327e/qualification/trajectory-useful-learning/public_fit_next.md) 的 326,603 项路径和对象组合中，按原排除规则仍最多 31/60，新增独立匹配为零。上述全库计数来自并行盘点，本次复核范围见表。

## 参数、迁移和原生控制

* [三维原生读出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/787e80f303d79c8dc4b032d85baceadd468a4482/research/cell_utility/host/native_cell/journal/weights/README.md)的 56 字节模型可在合成服务中单独恢复。保护读出、分区循环和查表各耗 72 次读取。无保护时零输入会受偏置影响。重新跑了两项汇总与副本对照。
* [七条示范跨组合](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b05f560724106eb4d7969db2d7d1482ae405b481/research/cell_utility/host/native_cell/journal/weights/cross/README.md) 的 960 项中，保护原生编辑、同表示最小二乘和同表示读出 BP 都错 80 次。给定观测下“仅一”和“奇数”不能区分。两项穷举和副本对照通过。[主动询问](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0aa5a9564ba0815a28cce616a8b1ba78178720a4/research/cell_utility/host/native_cell/journal/weights/cross/active/README.md)六维七问至少 4/4,920 动作错误，身份优先实际 SDK 树错 9 次。重算动作分析及汇总两项通过，未重新运行完整 SDK。
* [原十五端意见](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/400236fc60e543beadb5ac314f5cf2e527026bde/research/cell_utility/budget159/service/collect/RESULTS.md)在每端 4,096 条独立样本下可控制单端退出。上游门槛文件从程序逐字节复现，先导、整数证明和历史交叉检查共 12 项通过。[实时 HIA](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0aa5a9564ba0815a28cce616a8b1ba78178720a4/research/cell_utility/budget159/service/collect/native/LIVE.md)含 15 个进程，但使用同一批种子。[本分支](ADMIT.md)两机实际编译的规则和采样条件不同，不能把样本合并。允许相关后需[另行安排窗口](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/afe6e19bdad9e4c1249a633e9f9a1194a69bb68a/qualification/trajectory-useful-learning/circuit_transfer/WINDOW_BOUND.md)。

## 计价与组织

[历史信号](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a0d93b3aa610567c255824cb89293afb5268b958/qualification/trajectory-useful-learning/history_signal.md)的 19 个策略与 380 个选择已从固定公开输入复算，结果逐字节相符，四项测试通过。错目标价格 1 和 2 时，90% 可靠信号的收费上限分别为 6191/89 和 12672/89。服务端若知道会用学生自产历史，直接按那一列选，历史信号实验没有证明检测器存在。另有四项共同缺失界测试通过。

[退场报价](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/400236fc60e543beadb5ac314f5cf2e527026bde/research/cell_utility/neuro_joint/relay/direct_flight_deadline/README.md)在预约时间可见时将询问从 322/506 降至 161/219，但[历史可见范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0aa5a9564ba0815a28cce616a8b1ba78178720a4/research/cell_utility/neuro_joint/relay/direct_flight_overlap/README.md)扩大后原组反而可能失去成交。可见性、路由开销和获益必须一起计。

[本次独立个体复算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/17f5cae6f5f52beba91ecec2dbda5eba1ec129c8/qualification/trajectory-useful-learning/circuit_transfer/PARTICIPATION.md)确认正常组有 3 个端点亏损。保留所有者原有正收益时，下一面板增量不够补足。让不同子集复制同一服务还会带来相互矛盾的参与约束。这些条件仍来自模拟，不能支付。

可将比较清单各 end 提交的 docs 路径按原目录存于 PEER_DOCS 下的 peer52、peer53、peer54、peer55，再运行 `python3 -m unittest test_audit55`。两项均通过。主测试目录此前全回归 Hepta 465 与 Chain 140 项通过，该数字在新增候选局部特征及窗口研究之前，未含整个产品构建。
