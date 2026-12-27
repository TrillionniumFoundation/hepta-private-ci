# 06:59 UTC 分支复查与交叉证据

[最初目录审计](AUDIT.md) · [05:34 记录](UPDATE198.md) · [Hepta 主干精确复核](UPDATE205.md) · [分支与文档身份](snap207.json) · [核对程序](verify_protected.py)

2026-12-27 06:59 UTC 按仓库完成最新一次全分页分支清点。自 05:34 以来没有观察到新增或删除，13 个分支向前移动，包括已发表的本研究材料。Hepta 主干为 [d48fa0c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d48fa0ccdf1179ba5b8764d9f3af64588e0cd7fa)，Chain 主干为 [660e56d](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e)。两仓观察时间相差 18 秒，报告在观察点之后提交。

| 仓库 | 可见分支 / 不同位置 | 前移 | 比较提交 | 路径变化 | 读取的 Markdown |
|---|---:|---:|---:|---:|---:|
| Hepta | 5914 / 5910 | 11 | 268 | 3690 | 255 |
| Chain | 434 / 432 | 2 | 7 | 18 | 5 |

数量按分支相加，跨分支可能重复。260 处 Markdown 对应 248 个不同的 Git blob。按固定提交读取，核对了 GitHub 返回的对象身份。对于比较接口达到 300 路径上限的四个分支，递归读取内容不同的目录树，按路径和类型、文件模式或对象身份计算变化。四组各计入 105、38、195、96 个目录对象，得到 614、323、1631、332 个变化路径。重命名在目录差分中可能计作删除与添加。清单包含起止提交、涉及的文档和目录根身份。联合核对只复算已存清单及其关系。没有逐行审阅所有历史代码，没有运行全部平台构建或对生产节点进行变更。

## 哪些新证据影响结论

1. [Hepta 主干](UPDATE205.md)把直接二次编辑、同一目标的 Adam、全模型 Adam、解析对照等放入同一轮评估。按五份公开表复算，216 项总体质量条件无一得到证明。某项直接解的目标差小于 5.52×10⁻¹⁶，仍有 17 项受保护的旧动作改变。训练目标与业务保留条件必须分开验收。
2. 另一分支的[分列训练](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2b4b20d79015cea47b9e36825ae1c26e8f0c6e77/research/cell_utility/recheck/MASSIVE_MESH.md)在四台机器分开训练 60 个动作的不同列，第五台复算，全员与撤回两轮 7008 个决定都与单机一致。[原生 Cell](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2b4b20d79015cea47b9e36825ae1c26e8f0c6e77/research/cell_utility/recheck/MASSIVE_CELL.md)还核过整数读出的逐列分数。这些记录支持按输出列分工，仍使用同一操作者和公开材料，有中转和离线重算。这里没有把它们重复计入本分支的试验次数。
3. [四端询价](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e214a660dcbe7c626f3c7e3fe1dc1c0b7f274771/research/cell_routing_20261226/MASSIVE_BIDS.md)在各端计算可接受邻接集合，HIA 合并定长统计。[第四批回路](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e214a660dcbe7c626f3c7e3fe1dc1c0b7f274771/research/cell_routing_20261226/MASSIVE_FOURTH_CIRCUITS.md)中，开发选图新六语答对 551，固定环 560。把相同示范重复 64 次却不去重，未保护读出从 554 降为 309。固定总数据、仅切分为 64 个逻辑 Cell 时，精确合并仍为 568，局部权重相加平均 532.44，增加八个修正方向后平均 567.69。需要记录新增独特信息、共同曲率和消息成本，单纯增加 Cell 数无法解释增益。
4. [Chain 第四批独立计价](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/00fe72e250e3745c6d1a20eba01783b82900ee91/qualification/cell-routing-20261226/ARRIVAL_FOURTH.md)的新六语四端净值为 1、−3、1、9。合计 8，允许联盟内部另选时至少需 29。三位教师按线性双侧保护重算，新六语当期净增 14，但若任意一位退出，事前保得住的收益是零。本分支[二次锚点头](LANGUAGE_ROUTE.md)的同批相应值是 34 和 12。模型、路由和资金边界要绑定在同一份证据里。
5. [推理回退](SUPPORT_GATE.md)复原[独立读出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e214a660dcbe7c626f3c7e3fe1dc1c0b7f274771/research/cell_routing_20261226/MASSIVE_GUARD.md)第四批 B16 的 595、447 和线性解的 568、444。其余几项为跨分支报告的证据摘录。各分支共享了不少原始请求，禁止把同一输入的重复复算作独立新任务。
