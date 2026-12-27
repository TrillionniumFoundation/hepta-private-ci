# 参数列两阶段互操作：一次性执行接线

这份实现承接已经登记的 `PROTOCOL.json`、`DERIVATION_AND_PLAN_ZH.md` 和 `column_reference.py`。它新增真实执行入口，但作者资格检查只使用合成矩阵、本地子进程和假的 CLI 观察；没有读取实际 H/P/C/parent 数组，没有调用 provider，没有运行模型。首次真实执行由主代理在源代码审阅、Git 登记及部署以后发起。

## 数学问题与成功标准保持不变

ROG 持有 A 的前 64 列，原 cloud-v3 Colab 持有后 64 列。两个 owner 先各算自己的 18×18 Gram，协调端按照 owner 0、owner 1 的固定次序相加，执行一次带两个右端的 `numpy.linalg.solve`，随后两个 owner 各算 64×2 pullback 和 2×64 安装词值。局部 Gram 可以奇异；只有合并后的登记数值门通过，才进入下一阶段。

仍然使用 `eigvalsh(K)` 的有限、严格正及条件数 ≤ 1e8 数值门；不对 K 对称化，不用伪逆，不做 refinement。完整提案残差门为 `||AU-B||F ≤ 1e-8 max(1,||B||F)`。安装后的完整 18×2 残差保留作诊断。最终验收要求全部 256 个 RN64 加法后 RN32 存储的 uint32 词值与旧已验证候选完全一致，包括零的符号。

这里没有新的模型 forward，也没有新的模型质量试验。即使逐位互操作成立，也只是当前固定头部候选在实际参数列计算中的互操作证据；不推出完整 14m 参数训练、数据独立所有权、隐私或加速结论。

## 文件分工

| 文件 | 责任 |
|---|---|
| `verified_column_entry.py` | 在任何 NumPy 导入前验证 13 项执行源与协议；从已验证字节解析协议，避免随后读取被改写的协议 |
| `column_wire.py` | 有界、无 symlink 的字节读取；create-only、fsync 与回读；数组 shape/dtype/SHA/base64 协议 |
| `column_worker.py` | 单次 Gram 或单次 pullback；明确 owner、列区间、phase、request、packet 和 source 身份 |
| `column_inputs.py` | 四字段准入；fresh A/B；完整候选封存；封存后才物化旧安装数组 |
| `column_coordinate.py` | prepare、唯一一次 solve、finalize 三个有界子进程操作；同一新 dual 与 stage1 回执再次绑定 |
| `build_column_task.py` | 把完全相同的 worker/reference/wire 字节和该阶段请求放进无缓存假设的云端脚本 |
| `column_admission.py` | 原 v7 完成态与原 binding 的只读核验；输出空间预留 |
| `column_cloud.py` | 使用原 CLI 与原经过审阅的身份、payload、run、stop、manifest、fetch 验证 |
| `supervise_columns.py` | 固定顺序的一次性监督、完整回执和停止；不调用旧 v7 main 或 continuous chain |
| `qualified_v7_supervise.py` | 与 v7 已验证 `supervise.py` 完全相同的机械依赖；只复用指定函数与两个 CLI 方法 |

旧监督器原文件 SHA256 为 `1e9052d9824727fd308b2675984ff78e1795ebafbd8ca7ddf8c21dbe823880ba`。新入口以非 `__main__` 名称装入它，复用 `CommandRunner`、`Ledger`、bootstrap、信号标记、owned-group/wait4 清理、CLI source/make_plan 以及回执验证函数。没有实例化旧 `Supervisor`，没有调用旧科学流程、旧资源准备或 continuous-chain。

NumPy 和解释器实际版本写入每份 owner 回执；这不是把整个第三方数值软件环境宣称为密封构建。原 ROG 解释器、wrapper、dispatcher 和五份 installed adapter 源使用已有精确 SHA 准入。每次 CLI 调用先只读执行固定 dispatcher 的 `make_plan`，再仅启动原 wrapper argv 一次，并在结束后复核安装源。

## 迟读边界的精确定义

在 prepare 时会读取并哈希完整 `CONSTRUCTION.npz` 与 `HEAD_INSTALLATION.npz` 原始文件字节。这些原始字节包含未被索引的其他成员。禁止的是在候选封存前索引、物化或使用旧 `installed_two_rows`、旧 Gram/dual/proposal 等数值数组，不是声称从未读取过这些数组所在归档的任何原始字节。

prepare 实际索引顺序固定为 H、P、C、parent_two_rows。其结果记录 `old_installed_array_materialized=false` 与 `whole_archive_bytes_hashed_including_unindexed_members=true`。A/B 由这四个新读出的允许字段重新构造。所有 owner 请求均从这些 fresh packet 建立，不能接收旧提案或旧 dual。

在 late oracle 读取前，先 create-only 写入完整 `CANDIDATE.npz`、`ASSEMBLY.json` 和 `CANDIDATE_SEALED.json`，每一项都执行文件 fsync、父目录 fsync 与精确字节回读，并重新核对封存记录与候选文件身份。之后重新核对原 installation NPZ 的完整文件 SHA，才索引 `installed_two_rows`。

逐位比较完成后保存 `LATE_REFERENCE_WORDS.npz`，其中同时保留新候选和旧参考的全部 uint32 词值。发生任一不等也不删除失败词值、不修复、不改变门限、不产生第二个候选。冻结 reference 函数里的 `durable_seal_written_by_reference=false` 只描述该无文件 I/O 函数；实际持久封存证据在独立 seal 和 comparison 记录中。

## 原资源与一次性状态处理

只允许原 provision key `pft-ce-ray-53fa14228509-cloud-v3`，与已完成 v7 registration 的 profile、endpoint、kernel、session 四字段精确一致。历史 bind 记录的 `client_session_id` 对应 runtime job 的 `session_id`。原 v7 chain/science 两份完成态、registration、bind 及稳定收集回执均以固定路径、长度、SHA 核对，原外层 PID 不允许仍为活进程。

两个新 key 固定为：

1. `pft-pblock18-53fa-v1-gram-colab`
2. `pft-pblock18-53fa-v1-update-colab`

每个 phase 的 `inspect-key` 最多一次，要求明确、fresh 的不存在与相同原 binding。gram 的只读检查发生在四字段数值提取之前；从检查结束到该次 submit 最长 60 秒。若准备期间检查过期，直接停止，不重新检查。每个 phase 的 submit、run、fetch 均最多一次。每次 submit 都独立重算固定 code、artifacts、120 秒及原 remote_runner 源组成的 payload SHA。

没有 create、bind、replace、reconcile、release 或自动重放入口。返回 unknown、超时、异常、身份不符、原资源失联时保留原 key/binding、任何可读取的原 job_id、原始 stdout/stderr、命令意图及回执，再写 STOPPED。即使 submit 命令未成功返回，仍尝试只读其已保存 stdout 以保存尚未验证的 job_id；它不被视为成功凭证，也不会据此重放操作。

输出目录必须原先不存在。已有目录直接拒绝启动；同一进程已尝试的 phase 也拒绝再次 inspect 或 run。没有借用其他资源或本地替算 Colab block 的失败回退。

## 预算与成本口径

整个 attempt 使用 900 秒 deadline，预留 6 秒清理；每个 owner/helper 子进程 wall/CPU 上限 120 秒、地址空间 1 GiB、BLAS 1 线程。原 CLI metadata 上限 60 秒，run 上限 180 秒，地址空间 2 GiB。每次新命令由原 `CommandRunner` 保留 leader PID、观察并清理自己的进程组，最终仅一次 wait4；既有 group 生命周期机制没有被重新实现。

新输出总预算 32 MiB。每个命令限制 stdout/stderr 和文件大小，在开始前为其证据副本预留 8 MiB，并在结束及最终记录后核对目录总量；正常小矩阵任务的输出远低于该预算。云端 response 最大 16 KiB。所有输入解析、源核验、代码打包、谱诊断、一次 solve、安装算术、封存和比较都在命令/会话账本中；局部矩阵运算时间另列，不能替代整个会话时间。

正常成功路径共有 15 个本地受监督命令：3 次 coordinator、2 次 ROG worker、2 次 cloud-source builder、8 次原 CLI。另外两次云端 worker 的进程 wall 来自已验证 cloud receipt，其完整进程 CPU 不可得时明确为 null。所有失败命令也计费。源准入和模块导入计入会话与相应进程；第三方 provider、真实 TCP 与根 PTY/先前部署开销未完整测量，不以零代替未知。

完整成功路径的数值边界字节仍为每 owner 23,872、两 owner 合计 47,744，其中 Colab 跨主机 leg 为 23,872。stage2 确实重新发送同一 A/parent packet，不假设跨 job 驻留。代码、base64、JSON、CLI、fetch、bundle 部署字节另记；这些量不等于 TCP wire bytes。历史 H/P 来自先前已计费的模型前向，不能把这项特征生成成本宣称为免费。

## 状态解释与首次运行

`RESULT.json` 的 `protocol_completed` 与 `interop_passed` 分开：全部流程结束但 word 不同，仍完整保存一次已完成的失败候选；进程返回码为 2，终态文件为 COMPLETED 且 `interop_passed=false`。输入、Gram、进程、资源或身份门在中途失败则是 STOPPED，保留已有部分，不假称完成两阶段。

最终精确部署包、执行源 freeze 和 `EXECUTION_LAUNCH_ARGV_TEMPLATE.json` 由主代理复核后使用。该 argv 只负责本次新流程，不启动原 v7 科学任务。原 design freeze 与已完成科学实验的源、参数、门限及结果均保持原字节。
