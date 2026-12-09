# SQLite 连接生命周期：发布证据

本目录保存基于 `813f003360a43273308903438e70c10a6926978b` 的独立四文件修复原件。测试在 HeptaRuntime Rog 的真实 checkout 上执行；这些工程执行记录不授予 CI、merge 或 adoption 权限，科学样本数为 0。

## 修复与结果

`CellOwner` 在 SQLite 连接成功后的 schema/BEGIN/settings 初始化失败时必须清理连接；rollback 失败时仍须执行 close。修复把全部连接后初始化纳入现有异常处理，并用 `try/finally` 保留 Python 原有异常优先级与 `__context__` 链。正常成功构造保持连接可用，直到原显式 close。

两个 population fixture 使用连接的事务上下文，但该上下文本身不关闭连接。本修复以 `contextlib.closing` 包住原事务上下文，先维持 commit/rollback，再显式关闭一个 plan fixture 与八个 corruption fixture 连接。

新增八个真实 SQLite 契约，位于现有 `hepta_cells.test_dependency_integration`。已有 workflow `.github/workflows/hepta-architecture-convergence.yml` 包含该模块；原 `--minimum-tests 42` 门槛无需改动。没有修改数值源、学习算法、HIA/eval、workflow 或 head-width 候选。

| 阶段 | 实际结果 | 原 durable job |
| --- | --- | --- |
| 冻结 Red | 8 方法，6 个方法失败/13 个 failure 事件，0 errors/skips；测试 exit 1，符合预先登记的精确失败集 | `1a25b1d7e11-e37d-233ff` |
| 同测试 Green | 8/8 通过，0 failure/error/skip；测试 exit 0 | `1a25b1e1e35-e37d-23407` |
| 原 `just fmt` | exit 0；四文件 AST 等价，仅新测试排版改变；原 13 个封存文件保持 | `1a25b1fd1f8-e37d-23411` |

Red 的失败包含四个生产初始化/cleanup 方法和九个 fixture 连接 subtest；13 不是独立测试方法数。异常测试基于真实 `sqlite3.Connection`，精确注入 schema、BEGIN、settings、rollback、close 故障。cleanup 成功时原异常对象传播；rollback/close 失败时保留原错误上下文。测试中的 close 故障在真实 close 完成后注入，不声称可强制一个本身拒绝释放的底层 close 成功。

实际 Python 为 3.14.4、NumPy 为 2.3.5，解释器 `/usr/bin/python3`；测试没有安装依赖，资源上限 1 CPU / 2 GiB。原 fixture 会构造小模型，但 profile 中真实 `fit_step` / `train_candidate` 调用均为 0。此处没有新增训练，也没有重跑或覆盖此前 54 例的九条 SQLite 警告。

## 原件与来源

`rog-evidence.tar.gz`：**371213 B**，SHA-256 **`50c13cfc52d7ebe88f0d9ae6ae00ce40ca8fff2b43566b9178dcb10ec0d2e95d`**。归档中包含 128 个成员/110 个常规文件：冻结 red/green 输入与命令、两阶段完整 stdout/stderr/结果、格式前后源与日志、setup 原件、50 文件源快照及 5 个真实 Git commit/tree 对象。快照文件数不等于实际执行文件数。归档保留原空 stdout/stderr，不补造输出。

`RUN_PROTOCOL.json` 是执行前冻结协议；`INDEPENDENT_VERIFICATION.json` 是执行后取回原件的 258 项只读核验，0 失败。`frozen_readonly_verifier.py.txt` 与当时 verifier 原文件逐字相同，只用标准库读取归档、日志、AST 与真实 Git 对象；后缀用于标明不可变历史源码文本，可由 Python 显式执行。

`COPY_MANIFEST.json` 绑定 39 份精确复制文件的来源相对路径、字节数与 SHA。`lifecycle/` 保留六个阶段的实际请求/返回、读取原输出及连接失败/过早读取记录。只重取原记录，没有因传输失败重复执行行为作业。`COLLECTION_RESULT.json` 单列包含压包的收集成本。

`SOURCE_CANDIDATE.json` 和 `ORIGINAL_SOURCE_HANDOFF.zh-CN.md` 是**发布整理前**的四源码 handoff 原件：其 tree `5240b5796b8a33511db9578339a7b3deb992c95a` 不包含后来新增的本证据目录；其中本地路径与 source-only patch 身份保留其历史含义。最终发布 tree/commit 由发布者另记，不冒充当时已执行的 clean CI commit。

## 只读重核入口

在真实仓库 root 执行以下命令，将解包与新的复核报告写到独立临时目录，不重跑产品测试：

```sh
sqlite_audit_dir="$(mktemp -d)"
tar -xzf qualification/cell_sqlite_lifecycle_20261209_ef27/rog-evidence.tar.gz -C "$sqlite_audit_dir"
python3 qualification/cell_sqlite_lifecycle_20261209_ef27/frozen_readonly_verifier.py.txt --archive qualification/cell_sqlite_lifecycle_20261209_ef27/rog-evidence.tar.gz --repository . --collected "$sqlite_audit_dir/sqlite-resource-evidence" --report "$sqlite_audit_dir/readonly-verification.json"
```

仓库对象库需包含精确基底 `813f003…`。核验器不联网获取对象；缺少对象会明确失败。原 tar 内容先由已给 SHA 定位，核验器另检查目录/文件类型、重复成员、索引完整性和全字节一致。

## 成本与验证边界

| 已测范围 | 墙时 | 回收子进程 CPU |
| --- | ---: | ---: |
| Red 测试子进程 | 0.214308589 秒 | 0.160459 秒 |
| Green 测试子进程 | 0.314136341 秒 | 0.200251 秒 |
| `just fmt` | 4.222452539 秒 | 0.183133 秒 |

收集另有墙时 16.722905777 秒、自身 CPU 0.12253372 秒、Git 子进程 CPU 0.116754 秒；包含读取、来源校验与压包，不含传输。setup 有 clone/fetch/checkout 墙时，未采 CPU，不把未测项当作 0 或伪称全程总成本。测试未安装依赖；formatter 按原仓库 `uv run --frozen` 可从既有缓存部署工具环境，两者范围不同。

行为测试完成后执行原 formatter；未在格式后重跑行为测试。发布整理只复制原件并编写此说明/清单，四源码仍是已格式化且 AST 等价的同一字节。没有执行全体 50 个当前模块测试、全平台或长时压力场景，公开分支仍需原正式 CI。源码 `git diff --check` 与不可变日志/patch 的原始空白分别报告，不能为排版清洗历史证据。
