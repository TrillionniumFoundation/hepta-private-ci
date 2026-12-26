# 2026-12-26 20:03 UTC 两仓研究复核

[上轮](UPDATE64.md) · [路径和对象](audit72.json) · [内容复核](test_audit72.py)

主干仍为 [Hepta 26eb2d63](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/26eb2d635916be55600fdd1c47cc4d07d24e2805) 与 [Chain 660e56dd](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e)。分段读取两个参考开发分支。按段记录，不去除跨段重复路径。52 份文档的 271,959 个字节均与 GitHub 报告的内容对象相符。下列参考分支实验来自其报告，不算作本分支独立重跑。

| 时间段 | Hepta 提交 / 路径 / 文档 | Chain 提交 / 路径 / 文档 |
|---|---:|---:|
| 19:24–19:46 | 37 / 140 / 22 | 4 / 13 / 4 |
| 19:46–20:03 | 32 / 107 / 25 | 1 / 5 / 1 |

[Hepta 19:19 清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c280f50195c6b904b85f5f8fd428a2e5ab676546/research/cell_utility/recheck/DEC26_1919.md)记录 5,907 个分支、346,242 份内容、30,165 份不同 Rust 内容。[第 19 次固定回归](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/50b658401ad0c3ef7859c1d426b60fb128c63b02/research/cell_utility/recheck/COVERAGE19.md)覆盖研究子树的 8,715 个文件和 4,410 个不同测试名，33 个显式跳过项另在专门环境执行。[Chain 19:54 增量](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/6fd3d320da8287fe32d2319bad7a6568a1947e31/qualification/trajectory-useful-learning/public_fit_next.md)覆盖 434 个分支、430 个根和 226 个 crate 树。路径与对象组合从 326,880 增到 327,016，独立应验位置仍至多 31/60，同时要求路径和内容都新时增加 0 个。未达到任务来源要求。

## 权重编辑的时间差由什么决定

* [逐步换教师](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/50b658401ad0c3ef7859c1d426b60fb128c63b02/research/cell_utility/neuro_joint/student_teacher_onlinefit/README.md)的 432 次更新有 254 次统计改变。24 个模拟持有者、72 个槽、85 维固定特征和一个平方损失打分头，反向传播可合并为线性梯度。五种方法都经证书或冷解回退达到相同的量化结果。对同一接收流正反序，稠密 Cholesky 的 CPU 时间分别 24.33、55.98 毫秒，Woodbury 47.98、103.08，共轭梯度 137.21、61.41，加速梯度 814.06、1,121.57。单看求解节省的时间不能直接从另测的 1.549 秒替换传输中扣除。
* [八块重放](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/50b658401ad0c3ef7859c1d426b60fb128c63b02/research/cell_utility/neuro_joint/student_teacher_subspace/README.md)中，特征变化张成 74 维，稠密 Cholesky 累计 CPU 中位 147.43 毫秒，动态扩展 149.22，首块后停止扩展 147.30，完整历史缓存 59.03。配对差没有显示子空间稳定领先。计算包括建基、更新、验收和回退。缓存的优势依赖重复系统。该结果无法回答多层网络是否可全面替换 BP。

## 端侧授权、收据与有用工作

* [同事务查询](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c280f50195c6b904b85f5f8fd428a2e5ab676546/research/cell_utility/host/native_cell/journal/weights/cross/active/delivery/feedback/bulk/README.md)把许可核验从 6.090 秒降为 3.907 秒，整轮反从 65.901 秒变为 66.504 秒。[进程中断和恢复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/50b658401ad0c3ef7859c1d426b60fb128c63b02/research/cell_utility/host/native_cell/journal/weights/cross/active/delivery/feedback/restore/README.md)区分了同一存活宿主的暂停恢复与整进程退出后只能读取阶段的恢复。需要区分已授权、实际消费、获知结果三件事。均为合成 SDK 路径。
* [压缩转发路径](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c280f50195c6b904b85f5f8fd428a2e5ab676546/research/cell_utility/neuro_joint/student_teacher_canopy/README.md)的 24 户、648 次槽变更，包含切换和恢复累计省 364,159 字节。代价是两位入口能见到各自分支其他单户内容。另一个[按需建表](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c280f50195c6b904b85f5f8fd428a2e5ab676546/research/cell_utility/neuro_joint/relay/direct_flight_lazy/README.md)实例从 215,424 张表降到 1,959 张，首包仍有成本，整段 CPU 差异随顺序改变。
* [同步对照](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/5b3541100e470c77201c4cfa8cb4db3eed30ebc8/qualification/trajectory-useful-learning/paired_replay.md)失配时，1,024 个零效应模拟全部误开。[五台设备](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/50b658401ad0c3ef7859c1d426b60fb128c63b02/research/cell_utility/budget159/service/collect/paired/devices/README.md)上反向组多对 31,736 次，失准对照却让全体及五个撤一版本都做出错误经济判断，实验靠事先标记阻止执行。对照是否跟随共同偏移需要独立证据。多端复算同意不足以确认效用。
* [一批共用的抽签](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/50b658401ad0c3ef7859c1d426b60fb128c63b02/research/cell_utility/neuro_joint/relay/direct_flight_phasebank/README.md)省 30 字节但改变了公开选择后重排任务的风险。[预付账本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/50b658401ad0c3ef7859c1d426b60fb128c63b02/research/cell_utility/neuro_joint/relay/direct_flight_solvent/README.md)中，若有序回执同时返回金额，最少准备 66 个模拟单位，收据只报成败时需 121 个。均无真实付费证明。

本分支另做[逐步分差信息暴露](CREDIT.md)、[一次一位表决](BALLOT.md)、[强制保留原调用决定](RENAME.md)和[同预算来源分离](SOURCE_EFFECT.md)。三源改名收益集中，四源配平后在零售为负。当前还缺独立可用的真实任务、受权的跨参与者部署、真实接管效用和共享隐藏表征迁移。
