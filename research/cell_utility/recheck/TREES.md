# Hepta 分支树普查

2026-12-24 UTC 18:47 · [目录汇总](hepta_trees.json) · [实现](census.py) · [测试](test_census.py) · [前两轮变更](../AUDIT_REFRESH.md) · [链端文件重合](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/09fba4ca4ecaabec17d99f8160423e5120ae9a02/qualification/trajectory-useful-learning/public_fit_overlap.md)

对本次独立获取的全部可见分支，遍历全部 Git 目录对象。共 5,905 个头、5,879 个不同尖端提交、5,843 棵不同根树、92,335 个可达目录对象。各分支文件引用数 1 至 62,498。按分支和路径计数，普通文件 85,170,127，可执行位文件 561,194，符号链接 5,911，子模块 0。全体内容对象去重后为 306,471，包含链接对象。这一步只取对象标识和模式，没有按 85,737,232 条路径重复取源文件、执行旧程序或跟随符号链接。

默认分支与[首次扫描](../inventory.json)树和提交一致，18,326 条文件路径对应 17,640 个内容对象。此次研究分支尖端为 04b569a651b23fae84b18f7cf3df12c4e2d1961b。分支列表仍在变化，不假定后续重取可以得到相同摘要。

| 路径 | 存在分支 | 不同对象 | 与默认分支相同 |
|---|---:|---:|---:|
| codex-rs/hepta-neuron | 5,902 | 320 | 83 |
| 其中 src/cell_head.rs | 1,323 | 8 | 1,019 |
| 其中 src/cell_update.rs | 2,800 | 4 | 2,792 |
| 其中 src/cell_population.rs | 225 | 4 | 183 |
| 其中 src/head_learning_contract.rs | 448 | 4 | 408 |
| 其中 src/hcsn_qvi.rs | 453 | 1 | 453 |
| codex-rs/hepta-plasticity | 5,902 | 44 | 20 |
| codex-rs/hepta-ndu | 5,902 | 146 | 169 |
| codex-rs/hepta-compiled-use | 845 | 6 | 665 |
| qualification/head_learning_contract_20261208 | 448 | 1 | 448 |

相同目录对象保证下属路径、模式和 Git 标识一致。相同文件对象只比较其 Git 内容标识。测试目录完全相同仍可对应多种实现。存在某个目录也不能推出其已编译、接入或曾被消费者调用。表中任意两行不能按较小的分支数推断交集。没有把旧实现和新接口拼成一个已交付系统。

## 重读

对独立的浅层裸仓快照执行下列命令，要求指向所有待审分支的本地 heads、SHA-1 Git 对象格式及完整可达目录。不需要文件正文和历史。脚本在起止两次比较本地分支映射，禁用延迟取对象。计数复用目录对象的子树统计，父级每个出现位置都会计入。同名路径范围以当前主线结构选定，改名后的语义不自动合并。

~~~bash
python3 -B -m recheck.census "$BARE_TREE_REPO" > "$work/totals.json"
cmp recheck/hepta_trees.json "$work/totals.json"
python3 -B -m unittest recheck.test_census
~~~

分支身份摘要沿用[原算法](branches.py)，对象集合摘要对排序去重后的原始二十字节对象标识直接连接取 SHA-256。摘要用于比较，无法恢复已经移动或消失的引用。
