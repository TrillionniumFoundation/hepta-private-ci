# 资源、失败与外部资格

本文件是冻结控制合同的一部分。所有目标执行目前为零。

| 层 | CPU soft/hard | 地址空间 hard | 墙钟/收尾 |
| --- | --- | --- | --- |
| Parent outer | 1 / 2 秒 | 128 MiB | 真实 child 成功观察必须早于 spawn+55 秒；cleanup 最多1秒 |
| Child worker | 39 / 40 秒 | 384 MiB | spawn+50 秒停止新工作；spawn+52 秒 CPython alarm 触发直接退出 |
| 合计 | 40 / 42 秒 | 512 MiB | Root 外部 TERM55秒、KILL grace1秒；不依赖内部 alarm 作为 OS 硬界 |

parent 在 Popen 前保留 child 可继承的 hard ceiling，Popen/PID 登记关键段阻塞 ALRM/XCPU/TERM；返回后 parent 降至自己的 hard limits。child 先安装 handler、设置自身 limits，再 unblock 继承信号。两个进程固定同一个可用 CPU。没有其他业务子进程、SDK、模型或数值库。

这是更严格的预算分配，不增加原已提议 CPU40/42、AS512、work50、55+1 外层界。Python soft alarm 的触发存在解释器/调度边界；源码明确不将它描述成操作系统 wall watchdog。Root 还须实际核实其选定正常 provider 或本地外层命令能落实这些限制，并保存真正工具终态。当前包没有调用或资格化任何 provider。

## 退出和回收

正常与受控失败路径均不先 poll/reap leader。先用 WNOWAIT 保留 zombie identity，向仍持有的 PGID 发送 SIGKILL，最后直接 waitpid。每次科学 identity 只 Popen 一次，actual_once/outer 目录均 create-only；失败、UNKNOWN 与未完成都禁止自动重放。

硬 ALRM/XCPU/TERM 处理是尽力 kill child PGID 后直接退出，可能没有最终 JSON/reap 记录。这时只能用外部真实终态与原始目录前缀，不能因较早存在 RESULT 或内部 intended_exit0 就宣布成功。SIGKILL/机器断连尤其不具有完整收尾保证。

## 数据和文件

六个输入原字总 3,229,535 B，全部受 fixed bytes/SHA 绑定。运行只解码原 saved-domain JSON、两个固定 point 和 current/parent 两个384B字段；TRAIN 特征与标签保持不作语义解析。原失败 archive 的全成员 CRC/哈希是证据保管读取，不是重跑原算法。

输入单文件2MiB，总8MiB；source 单文件256KiB，总1MiB；runtime key file 单件32MiB、合计128MiB（单独覆盖实际 Python 解释器可能超过13MB），整个 owner read-accounting≤512MiB。runtime 清单只覆盖实际加载的文件和映射，不冒充完整 OS image。

每个阶段的成功证据总量3MiB，包含 child 原件、outer 日志、ZIP 与 receipt；每件最多2MiB、合计最多64件。trial journal≤1MiB，单条≤64KiB，最多400条。stdout/stderr 各64KiB，退出后再检查一次。worker manifest 写完后复核整树；parent 再逐成员比对，archive 完成后再核总量。

ZIP 使用 STORE，是原件的第二份字节拷贝，因此进入同一个3MiB总账。预先按 local+central directory 的固定长度计算需要的存储，并预留4096B receipt；不允许靠忘记 archive 或 manifest 自身“满足”上限。失败时不删除或裁剪已保存原件。若超限使 archive 不存在或不完整，必须收整个 actual/outer 目录和外部日志，明确 archive 失败。

源准备只做文本读取、哈希、CRC、AST/compile。源码包本身不包含私有系数、点或候选payload；实际输出/private包由 Root 后续保全，公共结果需独立作安全投影。
