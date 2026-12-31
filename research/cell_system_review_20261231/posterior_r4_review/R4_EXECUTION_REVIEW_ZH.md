# R4 执行、冷消费身份与失败留存独立审查

审查固定基线：`4316505c3c540dcf183de84d7a827a99d3d1c908`。范围为 `tools/hcsn/posterior_validation_20261230_r4/execute.py`、`run.py`、`SOURCE_MANIFEST.json`，为核对身份和计数读取 `contract.py`、`verify.py` 与协议。统计、posterior 时点、镜像抽样和 oracle 的独立审查由另一审查者负责。

本审查没有启动 R4 科学 worker，没有调用注册 seed 生成器、核心模型、过滤器、训练或校准。只解析源文件、读取既有冻结 NPZ，并执行六个字面数组组成的身份边界用例。

## 发现并修复：冷消费的全输入身份没有被检查

基线 `verify.py:111–120` 比较了 cold prediction 与 COLD_EXPECTED，并检查源、字段和调用数，但整个检查器从未读取 `cold["input_sha256"]` 或 `COLD_INPUTS.npy`。因此，对任何原本通过的整份验证，仅修改冷回执的输入摘要，原验证的所有判断都保持不变。

这不只是元数据上的遗漏。既有 `evidence_fast.npz` 与 `evidence_slow.npz` 中的 `input_projection.weight` 都为 4×32，其唯一非零元素均为 `[0,0]=1`。两份冻结细胞与 bank 不使用其余 31 个干扰坐标，终端输出相等不能证明完整 numeric32 输入相同。

独立 staging 中的修复只增加四行：读取保留的冷输入；要求 F64LE、形状 `(64,32)`；按 C 顺序计算完整字节摘要；要求它同时等于 cold 回执摘要与 EPISODES 首行输入摘要。字段、参数、科学协议、门槛、种子、比较和算术均未修改。

| 源文件 | SHA256 |
|---|---|
| 基线 verify.py | `0c6ecedd476b923aef1f1a61ae225bfdd136fcce693d727595492dfda2bb3da8` |
| 修复候选 verify.py | `876c9ca95d48d581cc8aff34fe289ab2b4509b72446d96049899d8151d0404bc` |

实际执行的六个边界用例全部符合预期。原始冷检查块接受六例；修复后只接受不变输入。其余五例分别为只改回执摘要、只改保留输入、同时改输入与回执但首行不变、改变形状、改变 dtype。用例从真实文件 AST 中提取原检查块和新增四行，执行前强制核对上述两个源摘要；并未运行完整科学验证器。预测字典和账本是边界检查所需的构造 fixture，不冒称真实实验结果。

补丁、可重放检查脚本、六例结果及候选清单与本文同目录。`check_cold_binding.py` 支持显式 `--base-source`、`--candidate-source` 和 `--output`，可用固定基线 Git blob 与候选文件重放。`CONSTRUCTED_COUNTEREXAMPLES.json` 记录 **6 passed / 0 failed**。

## 源与字段绑定：已核对的范围

本地 execute/run/contract/verify/manifest 的 Git blob 标识逐字节对应固定基线。20 项依赖的 SHA256 和 Git blob 均与 SOURCE_MANIFEST 一致。原字段归档 2606 字节，归档 SHA256 为 `b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade`。四数组均为 2×48、F32LE、每数组 384 字节；两个 candidate 的原始数组摘要分别匹配清单中的 `d6da1a…` 与 `0d9a565…`。

候选 `SOURCE_ONLY_CHECK.json` 已重新生成，记录新增 verify 字节的摘要、五个 Python 文件的 AST/py_compile 成功、20 项依赖、既有字段摘要和声明计数/内存算术。没有沿用旧 verify 摘要，没有导入或执行科学模块。

`--source-commit` 在入口只校验 40 位十六进制格式，不在进程内证明该 commit 与文件树相等。own-source 前后摘要证明本次磁盘字节一致；它需要外层提交读取、输入归档摘要以及 provider request 的冻结身份来绑定发布版本。不得把自行填写的 commit/provider 文本或进程 UUID 当成 provider job 身份。

## 进程与资源：通过范围及必要前提

execute 依次启动 main、cold、checker，各使用新进程组并等待前一 worker 退出；当前已检查调用链没有新增科学子进程。main 与 cold 共用 240 秒，cold 自身最多 60 秒，checker 最多 120 秒，科学阶段共用 360 秒。超时清理为组 SIGTERM，5 秒后主进程仍存活则 SIGKILL，再最多等待 5 秒。入口固定单 CPU affinity。wrapper AS 软限 64 MiB、唯一活动 worker AS 960 MiB，声明和为 1 GiB；这个应用进程账不包括 provider/Jupyter 服务。

420 秒外层监督是调用方契约，源 wrapper 本身没有另启动 420 秒 watchdog。归档路径为执行 CWD 下固定的 POSTERIOR_VALIDATION_V1.zip，并使用排他创建；因此真实运行必须使用该文件尚不存在的新工作目录。这些是外层派发前需要核对的实际条件，不是本次已经观测到的执行结果。

## 计数与失败留存

六场景长度合计 480，每场景 128 对、每对两镜像；主观测为 122880。正常核心调用 248832，抹除额外调用 3072，主共 251904；首条 64 步历史冷消费为 130，总共 **252034**。主 bank 更新 122880，加冷后 **122944**；乘 12 假设为 **1475328**。这些静态算术与清单、run 和 verify 的断言一致。冷输入没有引入新 seed 或新独立样本。

一般 Python 异常会通过 run.finally 保存当前账本、部分逐例与 traceback。硬超时的默认 SIGTERM/SIGKILL 不保证执行 finally；RESULTS 通常只到上个已落盘场景，cold 也只在成功后写完整回执。wrapper 正确使用 `last_persisted_ledger` 和 `counts_finalized=false`，不能将这种失败档案称为完整实际调用总数。本次保留这一诚实边界，没有为失败路径引入大量同步 I/O 或改变科学预算。

EXECUTION_IDENTITY 在打 ZIP 前写入，artifact 大小/摘要随后才加到打印回执；收集时应同时保留原 stdout，而不能期望 ZIP 内的 identity 包含 ZIP 自身摘要。ZIP 排他创建、磁盘和压缩错误发生于 finally 封装段，不能把“源码计划保留失败”当作任何外部终止条件下都保证成功归档的承诺。

## 已有 provider 身份观察

本次审查没有派发 R4，未观测到 R4 plan/request/job；并行执行审查的近期 inventory/collect 中也没有 R4 或 POSTERIOR_VALIDATION_V1 对应身份，其已执行身份是 morphology V1/V2。源协议与 SOURCE_ONLY_CHECK 仅声明源冻结。本结论是这些已观察记录的范围，不能据此断言其他会话或全部 provider 从未发起 R4。没有创建任何新 plan 或 execute 请求。

## 交付界限

建议先发布四行身份修复、候选 SOURCE_ONLY_CHECK 和本审查证据，再按新固定版本执行一次真实 R4 运行。此处没有科学通过结论，也没有实际 provider 运行成功结论。原冻结 runner、协议、字段和参数均未在原位置覆盖。
