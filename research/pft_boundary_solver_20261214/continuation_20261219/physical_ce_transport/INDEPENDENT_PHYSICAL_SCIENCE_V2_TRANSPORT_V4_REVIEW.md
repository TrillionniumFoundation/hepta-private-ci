# Science v2 / transport v4 独立源码审阅

结论：**未发现源码层阻断**。本结论只覆盖以下冻结源、原始失败回执与已读回的实际 wrapper 闭包；不代表新版本已完成真实缓存准备、云执行或两主机训练。

## 1. 冻结身份与审阅范围

| 对象 | SHA-256 |
|---|---|
| Science `SOURCE_FREEZE.json` | `e04bdff8aa4a90dd47d51bbb80c9a4baf142c1040de9b864639772b7e5ebc9cd` |
| Transport `SOURCE_FREEZE.json` | `ed18c73007be54b45d1eaa15dffadf09ac49c19cfef0d0dc499d154272144e62` |
| 本次机器可读审阅记录 | `88b474e33145500bf056877609815d5820ba77b04ee378a805cac99408c9945c` |

比较基准为完整保存的 science v1 与 transport v3。逐一核验冻结清单中的文件字节，并检查部署差分、相关测试与作者原始测试日志。审阅只执行本地读文件、哈希、AST、ZIP 一致性检查，以及一次纯回执准入调用和一次纯源码准入调用。没有运行数值求解器、模型、CLI、shell wrapper、远端命令或完整测试套件；未修改冻结源或总报告。

## 2. 科学侧：原问题与残差门保持

原训练缓存 SHA、样本与列选择、完整词表归一化、梯度、原 trace 定义的 λ、β=16、ρ=10⁻⁶、Q 的构造及 Cholesky 检查保持。`make_problem` 中方向求解之前的语句与旧版 AST 相同；`owner_worker.py`、`coordinator.py`、`wire.py`、`build_colab_task.py` 四份源码逐字不变。Colab 的 64/32 行、16 个可写列、128 个特征仍是预先登记的独立子问题，没有冒充完整 2048/256 行、846 可写列问题。

新增修正先尝试原 F64 直接解，仅在原残差门失败后进入：同一个已物化 F64 Q 和梯度转为具有额外精度的 longdouble，计算残差；对同一个 Q 做一次 SciPy LU 分解，再以 F64 求解修正。最多五步，返回第一个通过原 F64 门的方向：

\[
\|QD+g\|_F\le10^{-8}\max(1,\|g\|_F).
\]

没有更改 λ、β、样本、Q、CE 或保护约束，没有用 alpha 或质量结果选择方向。缺少额外 longdouble 精度、SciPy、有限数值或五步内仍失败时均停止。修正并非严格的前向误差界或收敛保证；通过仍以原残差门为准。输入、逐步方向、修正、来源、耗时和失败记录先于 owner packet 写出，失败不会留下可运行的 owner 数据包。作者首次候选失败及其日志保存在历史目录。

## 3. 已知失败准备的准入

直接将 root 已保存的原始 STOPPED、LEDGER、STDERR 字节送入新 `verify_failed_preparation_predecessor`，调用成功。三份测试 fixture 也与原始审计字节相同。函数约束了完整哈希链和九个事件顺序、固定来源与训练输入、精确准备 argv、进程身份、退出状态及 stderr。

原始事实为：**9 个事件、1 条本地准备命令、退出码 1、进程组已停止且 leader 已回收、0 个云 key、空 job identity**。因此本路径接纳的是已知停止的准备失败，不是重放未知命令。新版本要求不同 run ID 和新输出目录，保留原始证据与前次成本。前次准备成本单列，不计作新版本的成功训练成本。

Transport AST 比较显示只修改了 `Supervisor.prepare`，新增函数只有 `verify_failed_preparation_predecessor`；其余生命周期、预算、原 unknown 处理及云 CLI 逻辑保持。

## 4. 部署闭包与记录证据

新 `verified_entry` 纯准入调用接受了六份精确科学源。新协议的 wrapper、固定解释器、dispatcher 与六个 runtime 模块 SHA，与本轮较早已读回保存的实际 wrapper 闭包一致，且与 v3 的相关 pin 保持。这里没有新观察远端文件；实际执行仍须经过冻结 supervisor 的现场来源检查。

| 包 | 成员数 | 字节数 | SHA-256 |
|---|---:|---:|---|
| Science v2 | 7 | 20,382 | `467945fc22e3262237ea1421212647f1266dd8ce70d1cc45abdc20a6da3e16d1` |
| Transport v4 | 5 | 23,332 | `c66d6a4b0ecfb91666d684d875aa0ccda75ef46157339e905f9f41d2c69c1859` |

两个 ZIP 的成员集合无重复，逐成员与当前冻结文件及部署清单一致；没有解包执行。作者本地日志显示 science 12 个测试、transport 28 个测试通过，原日志 SHA 与验证 JSON 相符；独立审阅没有重跑这两套测试。已有回归及本次定向准入检查覆盖了本次改动，无须为取得重复通过记录再运行大套。

## 5. 执行前尚需满足的条件

实际新执行必须保持新输出/run identity、现场 source admission、条件依赖检查与原残差门。真实 v2 准备是否通过、两位物理 owner 是否都返回、聚合是否驱动新迭代、通信与端到端成本是否完整，均须以新执行的回执判定，本审阅不预先赋予成功或加速结论。未触及其他未知任务，也没有派发任何云任务。

机器可读明细见同目录 `INDEPENDENT_PHYSICAL_SCIENCE_V2_TRANSPORT_V4_REVIEW.json`。
