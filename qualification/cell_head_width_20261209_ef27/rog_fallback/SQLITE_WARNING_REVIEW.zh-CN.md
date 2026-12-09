# Rog 54 原件中的 9 条 SQLite ResourceWarning

## 原件事实

警告原文件是 `collected/head-width-attempt/results/stdout.log`（SHA256 `76caf6c5dd946b19a72747cdb8c10b344b509502375ef42960ef236d307d09d4`），行 49–75。其方法区块为 `hepta_cells.test_head_width.HeadWidthTests.test_original_temporal_state_and_config_restore`；行 76 是该方法的 `ok`，行 84/86 是 `Ran 54 tests in 1.614s` / `OK`。警告真实存在；它们没有转成 unittest 失败，也没有被本记录清零。

诊断打印位置为 `/usr/lib/python3.14/ast.py:95`，上下文 `return dict(zip(map(_convert, node.keys),`。这是延迟回收发生时的执行位置，不是 SQLite 连接创建位置。没有启用 tracemalloc 的原件不能将九个对象地址分别回溯到九个创建点。因此不能把 `test_original_temporal_state_and_config_restore` 误判为连接泄漏的创建方；该方法源码行 129–139 仅执行配置、checkpoint 和数组断言，不调用 SQLite。

## 原始源码中可明确定位的未关闭 fixture

以下路径均相对于 `collected/head-width-attempt/source_projection/`，两份测试都是基底 `813f003360a43273308903438e70c10a6926978b` 的原样文件，未被 head-width 候选修改。

| 原文件与方法 | 创建点 | 次数 | 清理缺口 |
| --- | --- | ---: | --- |
| `scripts/test_hepta_cells_population_plan.py`，`test_population_policy_refuses_subclassed_plan`（258–274） | 265：`with sqlite3.connect(":memory:") as database` | 1 | 区块结束没有 `close()`，无外层 `contextlib.closing` 或 `finally` |
| `scripts/test_hepta_cells_population_owner.py`，`test_reopen_refuses_missing_policy_or_corrupt_population_admission`（524–564） | 549：`with sqlite3.connect(database) as corrupted` | 4 | 四种 corruption 各开一个，区块仅提交/回滚 |
| 同一 owner 测试 | 554：`with sqlite3.connect(database) as retained` | 4 | 同样没有关闭 |

静态可确认 1 + 4 + 4 = 9 次未显式关闭的 fixture 连接；它们的测试执行早于日志中的回收位置，数目与九条警告一致。这是有明确源码依据的归因候选，**不是已取得每个对象分配 traceback 的一一映射证明**。

Python 官方 SQLite 文档明确：连接上下文管理器仅负责事务提交/回滚，不负责关闭连接；需要关闭时可用 `contextlib.closing()`。同一官方文档记录 Python 3.13 起，连接删除前未调用 `close()` 会发出 `ResourceWarning`。[官方文档](https://docs.python.org/3.14/library/sqlite3.html#how-to-use-the-connection-context-manager)

源码身份：plan 测试 Git blob `5c793fad361f079ebb1bde1d54584c936a2439c2`，SHA256 `db2ce52dc29954e6deb78852e40fa8239c2efd23f1b4f2a8463ee769eb5b3f6c`；owner 测试 blob `52626ad03673cc1dcefd1bbe1074f9626f05755c`，SHA256 `34abb273c587784dcd5e70e1e1c86d3ae80f9e0d9fe1c2abb7c82ba790945a36`。

## 生产 owner 的边界与另一项静态风险

`scripts/hepta_cells/lifecycle.py` 的 `CellOwner` 在 63 行创建持有连接，114–115 行提供显式 `close()`；正常 owner fixture 的 `tearDown` 会在 `test_hepta_cells_population_owner.py:160–162` 调用它。依赖集成测试的成功 owner 生命周期也使用 `try/finally: owner.close()`。

本次 corruption 测试触发的 `PopulationPolicy` 校验发生于 `lifecycle.py:92`，处于 91–112 的异常清理区块；该路径会 rollback、close 后重新抛出。因此不能将本次九条警告直接归为这些失败的 `CellOwner` 构造没有关闭，也没有发现生产 owner 用 `with sqlite3.connect()` 错当连接关闭管理器的写法。

不过存在另一项独立的静态异常安全缺口：`lifecycle.py:66–89` 的 `executescript(...)` 及 90 行 `_begin()` 均在 91 行 `try` 之外。若它们在成功 `connect` 后抛出异常，当前构造函数没有针对该早期路径的显式 close。另在当前异常分支中，若 rollback 本身抛错，后续 close 亦可能被跳过。这里仅报告代码控制流风险，**本次原件没有复现这些路径，不能将其计为已发生的九条警告**。

该文件是基底原件：Git blob `720be6bac15155691f958a4834ac1409f28eed4b`，SHA256 `c73c9af7ecf8644bb5754a5e9988b9e0037116d2edca83b59db92d2cd883f720`。

## 后续最小处理范围

fixture 可另立修复，在保留原事务提交/回滚语义的同时用 `closing(connection)` 或明确 `try/finally: close()`；不能只把 `with connection` 删除，因为 corruption 写入仍需 commit。生产 owner 的早期初始化清理应另立故障注入测试，分别使 schema 初始化与 `BEGIN IMMEDIATE` 失败并观测实际 close，避免把 fixture 清理和产品异常安全混成一项无条件声明。

本次没有修改上述两个旧测试或生产 lifecycle，没有执行任何新的 SQLite/模型复现实验，没有重跑冻结 54 例。修复后的行为证据应使用新的版本与独立记录，不能替换这份含真实九条警告的成功原件。
