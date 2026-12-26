# 2026-12-26 19:24 UTC 两仓研究更新

[18:34 记录](UPDATE55.md) · [比较清单](audit64.json) · [对象校验](test_audit64.py)

主干仍为 [Hepta 26eb2d63](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/26eb2d635916be55600fdd1c47cc4d07d24e2805) 与 [Chain 660e56dd](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e)。对参考研究分支再次分段读取，按段计入 85 和 2 项提交。重复路径不去重。62 份 Markdown 的 Git 对象核对一致，共 336,228 字节。

| 观测时刻 | Hepta 提交 / 路径 / 文档 | Chain 提交 / 路径 / 文档 |
|---|---:|---:|
| 18:54 | 31 / 110 / 19 | 0 / 0 / 0 |
| 19:12 | 32 / 112 / 26 | 1 / 5 / 1 |
| 19:24 | 22 / 78 / 15 | 1 / 5 / 1 |

[参考范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e9244dd9c0d30b27019cd7d60411dbb06483058/research/cell_utility/recheck/DEC26_1851.md)在 18:51 记录 5,907 个 Hepta 分支、345,811 个文件对象和 30,164 个不同 Rust 内容。[第十八次覆盖](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e9244dd9c0d30b27019cd7d60411dbb06483058/research/cell_utility/recheck/COVERAGE18.md)报告 4,228 个不同测试名，33 个跳过项在其他环境补齐。仅限锁定研究子树，上述统计来自对方清单，未在本次重做全仓逐文件校验。[Chain 19:19](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/5cf3eeb8d6b7417e10165db93fe7f84b2a994a87/qualification/trajectory-useful-learning/public_fit_next.md)的 434 个分支达到 326,880 个路径与对象组合，原始 60 个位置最多匹配 31 个，排除旧快照后仍无新位置。

## 对目标有影响的结果

1. [单端不可靠的独立复核](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/539d1d18e5008378dbb0654c420dd95704085928/qualification/trajectory-useful-learning/circuit_transfer/TWENTY.md)中，19 端即使给完整位串仍不够。20 端在给定独立模型下达到界限。新一批[两种价格历史](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/88e3af9c4ac2f2ecd80997c2304b5972e9a71735/qualification/trajectory-useful-learning/circuit_transfer/BAND_RECHECK.md)独立核对 5,040 个极值组合。调价后两组强信号收集更快，但三个环境累计净分都降低。
2. [单笔反馈撤回](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a78d35d33f0ad687b61dfac78be09c73f5fa756c/research/cell_utility/host/native_cell/journal/weights/cross/active/delivery/feedback/reserve/README.md)中，4,920 个前缀有 120×41×42/2=103,320 个删一比对。理论记录显示冷启动只存 1,176 项会有 9,922 次影响某一动作。保留 1,914 项可消除。24 环境的 SDK 汇总中 220 条增加到 384 条，工具读取仍为 1,053。其前提是同一规则可解释所有标签，多教师时仍要处理合理分歧。
3. [三站冷建](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a78d35d33f0ad687b61dfac78be09c73f5fa756c/research/cell_utility/neuro_joint/student_teacher_coldbranch/README.md)报告每次节省 1,513 字节，若探测额外发生需 401 次同条件重验才划算。[八进程调度](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a78d35d33f0ad687b61dfac78be09c73f5fa756c/research/cell_utility/neuro_joint/relay/direct_flight_desk_live/README.md)节省 249 和 456 字节，同时多写入 24 和 39 次。连接策略要按实际复用次数评价。
4. 本分支[原生核](HISTOGRAM.md)已经能直接读取 512 个模拟位置。两机完整判定的中位耗时对 NumPy 方向不一致。[五时段证明](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/b1d0c796cde44899bcedbfb28c715879289f0088/qualification/trajectory-useful-learning/circuit_transfer/RESET.md)覆盖长期共同偏移，假设诚实上报，不能与允许多次改数的结论任意拼接。

本机研究目录整体回归在新增多教师路由之前通过 Hepta 502 项、Chain 180 项。调价复核另过 3 项。保留各 end 提交的文本在 PEER_DOCS 的 peer57、peer61、peer64 子目录，运行 `python3 -B -m unittest test_audit64`，两项通过。以上没有取得真实用户的授权、正式调用、私密训练证明或结算资格。
