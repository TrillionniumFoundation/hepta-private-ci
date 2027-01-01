# R14 紧凑数据阶段包装与资源合同

本包装器只执行 d587d0f266b79b09778a8ef3f6c47d1d39faef2e 冻结的提取或独立验证其中一个阶段。两份数据源码逐字不变。当前只有包装器 AST 解析，0 提取、0 验证运行、0 ODE。源码审阅完成后才可执行唯一逻辑请求 hcsn-r14-compact-input-20261231-v1。

## 两次独立阶段、一个逻辑请求

首次为 --phase extract，正常终态及七门通过后读取其真实收据 SHA、候选 SHA/长度。第二次为 --phase verify，绑定这些实际身份。每阶段只调用一次 runpy.run_path，不启动子进程、不重新执行编译器，不把 UNKNOWN 或超时重派成新阶段。stage_extract、stage_verify 各自必须不存在；存在则恢复原件。提取器的构造、参数解析及模块异常均在包装器已持久化的 target started 之后调用并捕获。

同一 Python 进程包括包装器和目标代码。入口在 argparse、路径检查、目标导入前设置默认 SIGALRM、解阻塞并装入从 START 起不超过 25 秒的定时器；以后不重设、不延期。地址空间 hard/soft 固定 256 MiB，CPU 23/24 秒，FSIZE 2 MiB，CORE=0。目标源码内部仍保留 20 秒完成门。两阶段顺序执行，任何一阶段失败或身份未知不得启动后续。无需 14 状态 lambda/clock/ODE 计算。

外部真实命令必须为同一核上的 taskset 和独立 GNU timeout，例如：

taskset -c CPU timeout --foreground --signal=KILL 25s python -I -B run_stage.py <固定参数>

CPU 必须与 --cpu 一致；实际 provider 写入 --provider。外层 GNU timeout 包含 Python 启动，在进程自己的闹钟之前提供完整外限。不得把声明或源码常量当成实际派发证据；保存准确 argv、执行器终态、stdout/stderr、实际耗时及源/输入前后身份。

这里只声明目标单进程 AS<=256 MiB；GNU timeout、工具执行器、平台服务和内核不属于该 RLIMIT。没有子进程或自有进程组需要另行清理。硬闹钟或 timeout 终止时，最终 ENVELOPE 不存在或仍是 started 是合法失败前缀，绝不能补写 accepted；保留原 exit/signal、已落盘阶段记录及部分候选。

## 持久路径和容量

只允许显式选择两个固定持久根之一：/workspace/scratch/3c210f35677b 或 /home/qian-qi/work/hcsn-audit-3c210f35677b。实际 resolve 后的阶段路径必须属于所选根，父目录名必须为逻辑 request，阶段名必须准确 stage_extract 或 stage_verify。解析 /proc/self/mountinfo，选唯一最深挂载点，拒绝 tmpfs/ramfs/歧义。每阶段开始时在输入已经准备后要求至少 4 MiB 可写空间；输入准备另核验全 6.8 MB 原件及已有副本，不能只检查小输出空间而忽略新增输入。

原始大 FIELD 的这次预处理在允许的普通持久执行器上进行；不将超出正式 CPU600 单件门的完整原件塞入云输入、源码、URL 或解压容器。后续科学执行只可能使用实际通过验证且满足最终输入总量的普通 compact 表。

## 身份、构造失败和阶段门

包装器固定两目标 source SHA/长度、完整 FIELD 和原独立复核 SHA/长度。验证阶段附加实际提取收据 SHA/长度及收据中的候选身份。每项流式读原文件核验，在进入目标前逐项记录 attempted/completed，结束逐项后核验；包装器自身前后 SHA 必须等于外部固定参数。

包装器本身构造失败：尚未创建自有目录时仅输出完整失败 JSON/stdout/stderr，不改任何已有结果；确实创建了自有目录时另以排他写入 CONSTRUCTION_FAILURE.json，记录 target_invocations=0。目标 Extractor/Verification 的构造失败属于 runpy 调用内部异常，包装器保存 exception、原 traceback、returned 状态和所有此前输入记录；即使目标未能生成自己的结果，也不能抹去这次调用。

目标结果必须逐字读取、限制 256 KiB、拒绝重复键/非有限 JSON，并核原七门或六门；候选文件实际字节与结果身份一致，才到阶段完成。包装器另有五门：输入绑定、目标门、输出身份、源码/输入保持、完整成本与外限。任何终态失败都不允许新科学采用输出。

所有输出和失败原件以实际字节保存并上传 Git；计准备、原件运输、2 个阶段、结果收集和发布成本。此包装器不会自行查询云、重试任务、清理他人文件或改动原科学门。具体 provider/路径/CPU 在执行前真实冻结；没有实际执行之前不发布候选 SHA、资源结果或提取通过结论。
