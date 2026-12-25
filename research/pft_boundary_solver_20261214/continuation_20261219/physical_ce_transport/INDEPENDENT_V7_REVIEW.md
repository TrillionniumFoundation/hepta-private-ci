# Physical CE transport v7：最终冻结独立审阅

## 结论与固定身份

**未发现注册执行路径内的源码或部署接合阻断。** 这是固定候选的源码审阅与字节核对，不表示 CPU 已创建、云资源在线或双 owner 闭环完成。审阅没有运行 provider、模型、真实缓存求解或既有检查，也没有修改冻结源。

| 对象 | 固定身份与复核范围 |
|---|---|
| v7 static freeze | `b274f34f223f8629f0e569b286ec055e823abd6646f6323e696a8832cde9726e`；10 成员逐 SHA 核对 |
| science v4 | `9461236022f28011553490237d133b4f1e342e062c7bc1176f2687f175e95a63`；五 Python 科学源仍逐字等 v3 |
| 部署 ZIP | 89,532 B，SHA `eafb1a2a349c4b935f4db14171ee32e40b222634547a1b0aa9e32852747328f8`；18 成员逐字比较当前源与部署清单 |
| `continuous_chain.py` | `12fc313e206cc881363e828546f58a32070ac5c11b490f4572a3f98bb5aca29d` |
| `finalize_registration.py` | `514bd741008076219b49eb29223d8c449b39e7f8a605e302a8cb3faf81e12e2d` |
| `supervise.py` | `1e9052d9824727fd308b2675984ff78e1795ebafbd8ca7ddf8c21dbe823880ba` |
| 启动模板 | SHA `0623af96061eafeb182441d362589c59708ac2d594d93016d7b13de24d3ccfcf`；入口 SHA 和 static SHA 与部署包一致 |
| 作者新增本地检查 | 13 项通过，0.346 秒；子进程 wall 0.726608102 秒；日志 SHA `d22ce9bedbf5d09c215ca7d717f306ea735fe475d8b627f9f440ab2b24f9d340` |

这里只核对已有检查的源码、日志及冻结身份，没有再次执行。原 v6 的 43 项记录不是 v7 的新运行结果；`5937…` 草案不是本次最终冻结。

## 历史退役与八字段登记

`v7_history.py` 保留历史 v6 协议、science v3、CPU-v2 回执及退役 manifest 的旧身份。它依次准入 v4 的 49 事件退役、CPU-v2 创建／绑定、v5 的 15 事件本地失败，再核 v6 固定的 52 事件／8 命令、原 streams、argv、生命周期和成本。最后失败必须是固定 runtime 缺失的已知错误；原 job 必须以同一 key／job 身份从 queued、零尝试、未派发变为本地 cancelled、仍零尝试。旧 owner0 回执不会作为新一轮求值。

当前 binding 使用独立 cloud-v3 key，要求 CPU `NONE／STANDARD／DEFAULT`、owned runtime／kernel、各自一次提交，以及与历史一致的账户摘要。profile、endpoint、kernel、client session 四字段都须区别于退役 CPU-v2；第一轮及后续 key 检查仍固定四字段。`client_session_id` 没有误用 server session。

最终模板仅开放八个叶字段：create／bind 各自的字节数和 SHA，以及四个新 binding 字段。它们来自真实管理回执，其他字段保持模板内容；finalizer 无 provider 或命令调用。最终协议、最终 transport manifest 和登记回执均 create-only 写入、fsync、原字读回。半写入、既有目标或源漂移拒绝继续，不作为重放入口。

## 连续创建、绑定与科学入口

外层先核十个 static 成员，再编译项目模块；之后核 science、历史证据、训练缓存身份、wrapper／interpreter／dispatcher、release map、12 份当前 control 源和三份 SDK 源。NumPy／SciPy 探针单独计时，不加载训练缓存或模型。管理 argv 固定为一次 CPU create，只有已知完整、owned、账户正确的创建结果才执行至多一次 bind；bind 不完整或 unknown 不进入科学 handoff。

新 key 的 journal／profile 不存在性通过打开私有父目录后的 `dir_fd` stat 取得，只有真实 `ENOENT` 被接受。既有文件、链接和权限错误均拒绝；父目录身份被记录并重核。preflight 和 create 紧前分别检查，**没有持有 bootstrap lock，也不是原子化的全云资源不存在证明**。独立读到的当前 `manage_colab.py` 为 64,212 B、SHA `02d1441298864825d8cba9250393e8be90242a70667fbe334b66cddbc72640a6`；其 `Manager.create` 在 journal lock 内检查原 key，既有 key 进入 reconcile，不另发 allocation。候选链自身没有自动 reconcile、替代、重发或取消分支。

管理与科学阶段在同一个外层进程，使用同一个已验证 core 模块和 `CommandRunner` 类。二者具有独立 runner／ledger 实例及成本范围，不能称为共用同一个实例。不存在另起竞争清理权的嵌套监督器；每条命令仍由原 CommandRunner 管理其原始进程组。全局 pending signal 不重置。逐源码段比较确认 12 个关键生命周期、退役、绑定、submit／fetch 区块与 v6 逐字相同，包括保留未 reap leader、清理后才 wait4 的算法。

预审指出的 `main` 未转交 `chain_clock` 已修复。当前显式传入 Supervisor，科学计时从 handoff 独立开始，deadline 取 `min(科学开始＋1800秒, 整链deadline)`。整链预算 2100 秒，管理命令各 120 秒，清理预留 6 秒；这些是操作系统控制与观测预算，不是硬实时保证。新增本地检查覆盖实际 main 的参数转交。

## 失败、成本及剩余证据

create 失败、部分结果、unknown 或信号后不会 bind；bind unknown 后不会 handoff。原 streams、intent、key、已知 endpoint 和回执保留，输出目录不重用。本地进程组停止不能推定云端未知 allocation 已停止，代码没有自动作此判断或取消。

科学 supervisor 的 `new_runtime_allocated=false` 仅描述它自身不管理资源。整链成功回执现明确 `registered_new_runtime_created=true`、`automatic_replacement_resource_created=false`。整链、管理命令、科学 session、历史失败、外部部署／PTY 和云端成本分别保留，不把嵌套 wall 相加。创建／绑定成功不会充当科学完成；外层还要求固定 scientific completion 身份及实际成功云 job 记录。

13 项作者本地检查覆盖真实历史档案的纯准入门、非零尝试反例、八字段限定、账户／旧绑定／部分状态拒绝、半写入拒绝、create／bind unknown、同 core handoff、clock 接合及 ENOENT／既有项／EACCES 区分。它们没有执行 provider 或真实缓存求解。现场 runtime 存活、新 owner 回执驱动的自适应收敛与真实成本仍须由首次实际记录证明；当前不新增物理训练加速结论。

机器可读审阅为 `INDEPENDENT_PHYSICAL_V7_REVIEW.json`，1,380 B，SHA `0005296d69190832b08b4d37a5cdccba99fd509abbccc6f96c45379ab2705c39`。
