# 有界执行资源；全部是上限，尚无本包耗用测量

本包预定原 ROG CPU backend。不是 private CPU600/art96MiB 或现有小型 Colab profile：固定 science wall 与保守 artifact 上限均不能塞入它们。不得根据旧结果压缩率/时长擅自放行不同 host/profile。

## 进程上限

| 进程 | wall | CPU soft/hard | AS |
|---|---:|---:|---:|
| Joint math | 1100s，另最多30s封口 | 1150/1200s | 2GiB |
| Joint全图/归档 reader | 700s | 600/650s | 2GiB |
| Direct math | 1100s，另最多30s封口 | 1150/1200s | 2GiB |
| Direct全图/归档 reader | 700s | 600/650s | 2GiB |
| 串行父 outer | 总3700s | soft90s；fork前hard1250，最后一次fork后hard120 | soft512MiB；fork前hard2GiB，最后fork后hard512MiB |
| 原Joint native子进程 | 原command5s/累计IO60s | 原20/25s | 原128MiB |
| source-only installer | 60s | 40/45s | 256MiB |

正式 normal 模板 timeout=3800s、cgroup memory_max=3GiB、单CPU；这是父soft512MiB、唯一活跃child2GiB与native128MiB之和的独立上限，不把child的AS与cgroup混同。四个子进程串行，父记录每个实际耗时，后继只能使用3700s总上限剩余时间（预留最终控制封口）；因此并不保证所有子进程能同时消费各自最坏上限。若余量耗尽就失败保存，不缩减数学矩阵求通过。CPU/AS是各进程限制，不称同一个全树总CPU预算。父的高hard仅供合法继承；自己的soft始终较低，不能先把hard降到512MiB或120s再要求子进程提高。

源锁只接受原 CPython3.14.4、NumPy2.3.5、原两个数值文件和 native593656B原二进制。作者没有对远端当前状态作新探测；实际入口完整核文件身份和新增 loaded-files前后原字摘要。不是完整OS预哈希声明。

## 文件与内存

每臂：原 unique typed bytes 上限8GiB、实际 compressed evidence磁盘上限2GiB、metadata与4个完整NPZ合计32MiB；单blob/输出32MiB、逻辑capture≤24000。原每图限制不变：1M nodes、16M visits、512parts，每part节点4MiB+pool16MiB。reader只保留最多两片，不 materialize 巨大模型整图；精确的小返回才 materialize。

每臂math archive使用 **ZIP_STORED**，硬上限2.25GiB。数学输出≤2GiB+32MiB；成员≤100000、UTF8名字≤240B时，按每成员768B保守ZIP64开销上限再加固定尾部，仍小于2.25GiB。超过任一成员/文件/byte门真实失败；不以预期压缩率代替上界。

每reader读回journal≤24MiB；公开读回metadata≤32MiB。父control≤64MiB，controlZIP≤128MiB。全现场工作与三份archive的保守和小于12GiB，所以在任何模型调用前检查真实free≥12GiB。已有输入/模型只读路径不复制成新庞大资产。

每个child stdout/stderr各≤1MiB。超过时kill且明确 truncated/未完整，保留上限内实际前缀和真实seen/stored，不假称完整流。正常成功必须两流EOF、无截断、字节全同。异常、ENOSPC、强制终止不承诺仍能写所有cleanup；任何缺失都不得记成功。

新包未实际运行，不能把这些资源条件写成已满足。根在发布后另验原文件、磁盘和normal资源契约，再唯一启动。
