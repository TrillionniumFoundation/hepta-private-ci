# 完整保全、资源与移植边界

所有数值是上限，尚未测得本 H2 任务的实际耗时、RSS 或归档大小。原 paired 的速度和压缩率不能替代容量门。

| 进程 | wall / CPU soft,hard | AS |
|---|---|---|
| math | 5400 秒，另 30 秒关闭；5200/5300 秒 | 8 GiB |
| 原 native（同一会话） | 原每命令 5 秒、累计 I/O 60 秒；20/25 秒 | 128 MiB |
| 独立 reader + 完整 math 归档 | 1800 秒；1700/1750 秒 | 2 GiB |
| outer | 7400 秒；60/90 秒 | 512 MiB |
| normal 请求 | 7500 秒，单 CPU，nice 15 | 9 GiB cgroup 上限 |

CPU 是逐进程上限，不是合计 CPU 使用保证。outer fork 前保留足够 hard limit，只有最终 reader fork 后才降低父进程自己的 hard limit，子进程无须提权。实际 normal 接口是否接受这些上限须由根核实；不能缩成 CPU600/art96 或迁移解释器后冒称原环境。

## 磁盘和对象

启动前要求同输出卷 28 GiB 可用。math evidence 至多 12 GiB，唯一原池字节总和 48 GiB，单文件 128 MiB、单 blob 32 MiB，最多 60,000 logical graph、240,000 math 文件。evidence 预留一个完整 INDEX 的 128 MiB 和一个文件；侧账至多 2048 文件/32 MiB。math ZIP 使用 ZIP_STORED，上限 12 GiB+512 MiB；reader 目录 128 MiB、ZIP 192 MiB；控制目录和所有完整 stdout/stderr 独立封口，控制 ZIP 128 MiB。

math 全量先保留再建归档，所以两份近 12 GiB 同时存在；28 GiB 门包含读取日志、控制、ZIP header 和余量。压缩 CAS 不构成上限论据；所有 pre-write 字节/文件门触发均是真实失败。每个旧 graph 自有 1M 节点、512 parts、16MiB pool 等不变，超过即失败，不删对象。

## 保全顺序

原函数 request 先进入分片 typed graph；返回或异常立即保全。每个 CAS 文件、entry、comparison、INDEX 均 create-only，文件 fsync、父目录 fsync、完整字节回读后才能给 durable ACK。原 27 类及 alias、tuple、Fraction、F64 字、数组 shape/dtype/全字节和 bytes 均沿旧 lossless reader，不把 JSON 投影当原 typed 值。

root/node/decision/输出分别保全，row index 引用这些完整返回；不重新把五棵大树拼成一张无界 graph。中间 live native handles 与 Popen 不进入类型图，但完整 native request/returned wire、conditioning、scalar、VJP、terminal 原返回全部进入独立回调账。

每个中心节点 compose 内部 serializer、decoder、byte comparison 仍由原 codec hooks 逐调用保全。584 payload 完整返回；新 target/source 正文零接触。public input 会做原八次 decode；不是把旧已授权公开媒体的再次解码说成全任务 codec=0。

独立 `finish_h2.py` 逐 CAS、逐 graph、逐原始比较报告、每个完整 payload、每个四 NPZ 的所有字读回；验证 73 路径 parent/owner/decision/输出引用及 434 native 命令完整请求返回。它不恢复 live owner、重放生成器、native、codec、目标评分或 FD。最后对整个 math 目录作 ZIP_STORED 全成员 SHA/EOF/CRC 复核，再封 reader 与 control 两档。

原错误不被清理或重新标为成功。math 失败后仍调用一次 reader 以保存有界失败前缀和整个失败目录；若完整 INDEX 不存在或原 native 异常不能闭合，reader 相应失败。归档不完整则 normal 失败。遇到资源耗尽、SIGKILL 或存储故障时不能保证所有后续封口必定完成，缺失项必须在实际交接中如实记载，不能将 source 合同写成已实际做到。

## 依赖移植

源码目录整体可移，但当前输入和环境明确锁为原 ROG 的 24 个绝对文件，见 `metadata/HOST_INPUTS.json`。解释器、两 NumPy 文件、native 及三 NPZ 不自动迁移。`preflight_inputs.py` 只 hash 字节，不运行模型/NumPy/native/codec；数学入口仍会重新准入和现场检查。新的 host、worker/profile 或资源需要单独版本合同；根先查当前资源，不修改已有所有权或权限来绕过失败。

历史 provider 发现命令与拒绝原件在 `provenance/cli/`，只提供可核来源，不表示目前 Colab/Kaggle 可用。它们不被本包自行发出。正式业务模型执行、资源分配、scientific START 和 Git ref 仍由根负责。

## V3R1 的有界进程关闭

每个子进程用 new session 建立独立 process group。pipes 尚未读到 EOF 时不 poll/reap leader；即使 leader 已退出，timeout/exception/log-cap 路径仍对原 pgid 发 SIGKILL。停止后的 drain 与 join 共用 5 秒 deadline；若正常 EOF 后 leader 未退出，先至多 wait 5 秒，然后停止并至多再等 5 秒。每个 supervisor 最多增加 10 秒显式等待，原两段 5430+1800 秒与至多 20 秒等待仍位于原 outer 7400 秒门内；这不预保证任意磁盘故障后的封口能够完成。所有 EOF 都来自实际 read 返回空字节，deadline 后强制 close 不改变 EOF 标志。原始流的已收前缀、完整长度、截断、同步/读取失败和 group cleanup 逐项返回，失败不得转为成功。
