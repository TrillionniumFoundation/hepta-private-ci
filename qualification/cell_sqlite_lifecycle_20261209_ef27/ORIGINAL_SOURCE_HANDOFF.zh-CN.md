# SQLite 初始化清理与 fixture 连接生命周期修复

## 已完成的范围

独立分支 `fix/cell-sqlite-lifecycle-20261209-ef27` 基于已发布 `813f003360a43273308903438e70c10a6926978b`，仅修改四个已有文件。没有改 head-width 候选、数值学习代码、HIA、eval 或 CI 入口。新增测试位于已经进入 CI 的 `hepta_cells.test_dependency_integration`，原有测试仍保留。

1. `scripts/hepta_cells/lifecycle.py`：从连接成功后的 row factory / schema 初始化开始覆盖异常清理，包括原先位于 try 外的 `executescript` 与 `BEGIN IMMEDIATE`。rollback 使用 try/finally，保证它失败时仍尝试 close。
2. 两个 population 测试文件：以 `contextlib.closing(connection)` 包裹原连接事务上下文，顺序是先原有 commit/rollback、再 close。修复一个 memory fixture 和四组各两个 corruption fixture，共九个连接。
3. `scripts/hepta_cells/test_dependency_integration.py`：新增八个资源契约；使用真实 `sqlite3.Connection`，只在指定 schema/BEGIN/settings/cleanup 调用点注入异常，并检查调用顺序、原异常对象及上下文链、关闭后真实 SQL 被拒绝。两个契约再次运行原 fixture 方法并跟踪其实际所有连接。

## 异常语义

cleanup 成功时，初始化的原异常对象继续向外传播。rollback 自身失败时，保持既有 Python 异常优先级：该 cleanup 异常向外传播，初始化异常保留在 `__context__`。若 close 也抛错，close 异常仍是最外层，链包含 rollback 和初始化错误。这里没有静默吞错、引入新错误类型、ExceptionGroup 或 Python 3.11 专属 API。

测试中的 close 故障在调用真实 SQLite close 后注入，证明异常链及 close 被执行；不声称可以强制一个实际无法释放资源的底层 close 调用成功。connect 本身失败和连接创建前的参数验证仍保留原有行为。

## 冻结的红绿验证与原件

所有行为执行均在 HeptaRuntime Rog 的独立真实 Git checkout：

`/home/qian-qi/work/hepta-sqlite-lifecycle-ef27-20261209/repo`

该 checkout 从只读 donor 克隆共享对象，再精确获取 813f；没有改 donor 的工作树。真实解释器 `/usr/bin/python3` 为 Python 3.14.4，NumPy 2.3.5。测试未安装或下载依赖。每个作业 CPU quota 100%、内存 2 GiB，内部测试上限 30 秒、外层 60 秒。

事前协议 `RUN_PROTOCOL.json` SHA256 为 `2f58bad6e706a55e8d01f5742bbc05aab55b1df3b1c72d45e9ab4263b9982738`。输入包 `sqlite-red-green-input.tar.gz` 为 64563 B，SHA256 `949bd025e8235f70595eb5334aeee1b13b8d0a539fa47e7cc87c9fa11afe4454`。红绿使用逐字节相同的新测试源码，原 source 与命令均先冻结再执行。

| 阶段 | durable job | 实际结果 |
| --- | --- | --- |
| Red | `1a25b1d7e11-e37d-233ff` | 8 方法；6 个方法失败、13 个 failure 事件，0 errors/skips；测试进程 exit 1，严格符合预先冻结的失败集 |
| Green | `1a25b1e1e35-e37d-23407` | 同一 8 方法全部通过，0 failure/error/skip；测试进程 exit 0 |
| 原仓库 formatter | `1a25b1fd1f8-e37d-23411` | `just fmt` exit 0，四文件 AST 保持，仅测试文件排版改变 |

Red 的 13 个 failure 事件包含四个生产初始化/cleanup 方法失败，以及九个真实 fixture 连接未关闭的断言。corruption fixture 内的八个连接失败是八个 subtest，因此 13 个 failure 事件不能误写成 13 个独立测试方法。两条原有正常行为契约在 Red 已通过。

每阶段额外运行原 plan/corruption fixture 方法各一次；实际跟踪 plan 的一个连接与 corruption 场景的十三个连接（正常 owner、四个预期构造失败、八个 fixture）。Green 全部显式关闭。Red harness 在发现缺口后自行关闭连接，避免回归测试本身制造遗留资源；不能用 Red 没有后续 ResourceWarning 来否定发现的缺口。

`run_selected_tests.py` 对真实源函数的 `fit_step` / `train_candidate` 入口做 profile，两阶段均为 **0**。fixture 会构造既有小模型，但这次不是模型训练、没有科学样本。没有重新执行之前的 54 例，没有清洗或替换其九条原警告。

## Formatter 与精确候选

行为测试完成后执行原仓库 `just fmt`；`UV_OFFLINE=1` 使用既有 uv 缓存，保留原 formatter 和冻结原件校验规则。`.github/format-frozen-artifacts.json` 要求的 13 个 Rust 历史文件已实际 materialize，全部 SHA/blob 校验保持，未关闭任何 guard。

格式后四文件 AST 与 Green 原件逐一相同。未在格式后重跑行为测试。格式工具可能通过原 `uv run --frozen` 项目环境使用缓存部署 Ruff；“测试未安装依赖”不等于声称 formatter 从未创建工具环境。

本地候选仅四文件已 stage，未 commit：

- worktree：`/workspace/scratch/ef27b88c9cac/hepta-cell-sqlite-lifecycle-ef27`
- staged tree：`5240b5796b8a33511db9578339a7b3deb992c95a`
- `sqlite-lifecycle-candidate.patch`：10741 B，SHA256 `2c630bf2c8c2c86caa4e6f03f2027d1407933e957eb96a6e66b8bd9338d8f4c5`
- `CANDIDATE.json` 包含四文件全部字节长度、SHA256、Git blob 与真实基底。

本地交付 patch 使用 `--full-index`；远端原始默认 abbreviated-index patch SHA256 为 `0469a2a995615b1bdb5933b53a56c0259dc1c610e042a7fca665998ecb258c91`。两者记录方式不同，格式后源码字节完全一致。

## 原件包与只读复核

`rog-evidence.tar.gz` 为 **371213 B**，SHA256 **`50c13cfc52d7ebe88f0d9ae6ae00ce40ca8fff2b43566b9178dcb10ec0d2e95d`**。128 个成员、110 个常规文件，含红/绿/formatter 的全部原日志、冻结源和输入、真实 setup 命令、50 文件源快照、5 个真实 Git commit/tree 证明对象。更多快照文件不等于这些文件均在八个测试里执行过。

worker 之外的只读核验 `verify_evidence.py` 检查 258 项，全部通过：原 tar/index/解包字节、冻结协议与输入、真实 Git 成员关系、红绿同测试、实际结果与日志、九个 fixture 失败、格式前后 AST、原 formatter 封存清单。它没有导入产品、NumPy 或运行行为测试。

`INDEPENDENT_VERIFICATION.json` SHA256：`275e29b5677534c67dcd3cdb9dceec5701151a22e2b268fcf11a20128b78eddc`。核验器 SHA256：`2576bf45f31df90e0adeda659b4a381c0b5da1a7d21a6462a55c8aa7ed75ba87`。这是结果取回后的源码/字节/日志复核，不冒充科学预注册或独立第三方实验。

可复核入口：

```bash
python3 verify_evidence.py --archive rog-evidence.tar.gz --repository ../hepta-cell-sqlite-lifecycle-ef27 --collected rog_collected/sqlite-resource-evidence --report another-readonly-report.json
```

`lifecycle/` 另外保留 HeptaRuntime 请求、启动、终态、工具读取原输出以及只读取回遇到的连接失败/过早文件读取；只重取原记录，没有为这些传输错误重派任何行为作业。

## 已测成本与边界

| 范围 | 墙时 | 已回收子进程 CPU |
| --- | ---: | ---: |
| Red unittest 子进程 | 0.214308589 秒 | 0.160459 秒 |
| Green unittest 子进程 | 0.314136341 秒 | 0.200251 秒 |
| `just fmt` 子进程树 | 4.222452539 秒 | 0.183133 秒 |

上述 unittest 成本已包含其进程导入/启动和嵌套 fixture，不再加 UNITTEST 内部计时。归档收集另有墙时 16.722905777 秒、自身 CPU 0.12253372 秒、Git 子进程 CPU 0.116754 秒，包含源读取、对象校验和 tar 压缩，不含传输。Setup 原件记录 clone 0.890 秒、fetch 4.747 秒、checkout 57.800 秒；该阶段没有采集 CPU，因此不把它当作 0，也不将以上分项伪称全程总成本。

这里关闭的是精确资源生命周期缺口。未运行整套 42/50 个总体契约、所有平台或生产长时压力场景；正式公开分支仍须原 CI。该记录不授予 CI、merge 或 adoption 权限，不是整体 cell 生命周期、RSI 或生产系统全部问题已关闭的证据。
