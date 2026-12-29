# Fresh F placement V2：CPU与存储两项明确干预

这是同四模态数值计算的新控制profile，不是旧544f失败的重标签。新的source/output根为 `/data/HeptaRuntimeTasks/ndu-live-encoder-forward-29c21622-placement-v2`；实际模型、39包venv、15资产、11库源码、原四份observed及V4 preparation仍使用原/home路径，不搬移、不删除、不重复pip、不复制模型。旧V1完整保留。

## 保持原字的计算

`ep_projection / ep_recording / ep_readback / ep_replay / ep_replay_readback / ep_boundary / ep_environment / ep_bootstrap`八件和encoder依赖十三件全部原字；包括九个原Python helper、全部资产/版本清单。四个foundation forward、四次最终共享Linear、四pool/normalize、12 calls、42 captures、44 frames不变。0 optimizer、0新target/质量、0 foundation参数训练。只有成功完整F可交下游。

原八算法入口、九helper及版本/资产pins保持原字。`ep_entry.py`有明确控制差分，不能向硬锁旧entry/wholeMF的下游宣称同一来源；后续consumer须显式接受本新provider身份。已有N1/同点/三臂的冻结包不在本修订中更改，也不预填接受新MF。

## CPU placement

原DESKTOP_ENTRY先取allowed集合，02选第一、03选第二；ep_entry的min发生在已经选出的singleton中，不会重新扩CPU集合。新版本由根在实际placement metadata中提供CPU整数及原观察文件pin。入口核当前allowed集、采样时allowed集、有限有效/proc/stat计数差，再设单核affinity。没有自动选最好CPU，没有全进程扫描、signals、调度器或cpuset全局变更。

OBSERVE_PLACEMENT只做一次0.5秒短间隔；保存全部allowed CPU两份/proc/stat原文及八计数差、SMT拓扑，仅读根明确列出的最多32 PID的affinity/starttime。没有相关PID输入意味着未提供，不是无其它工作。原normal由根另保存；观察器不伪造job→PID归属。采样的idle只对应该窗口，不是独占、未来空闲或性能保证。科学入口仍nice15、100%单CPU，所有Torch/BLAS线程设置保持原1。

## 原资源完全不变

1200秒work＋180秒closing，1380绝对/1440 normal；CPU soft1260/hard1320，AS/normal16GiB；96MiB完整原档及原72MiB typed raw门、所有原return/capture门不变。入口共享原始ENTRY起点，不把环境扫描/CPU选择移出时钟，不重置deadline。

## 观测的准确范围

新控制模块在原deadline/capture检查点检查现有Calls编号/captures/last-call标志及tower计数；不读tensor内容、不增加模型hook/线程/信号或任何数学调用。状态改变或固定外层阶段才持久写一条有界原件，最多96条、单64KiB/总8MiB并仍受原96MiB完整归档限制。每条保存monotonic/wall、process CPU、rusage、main-thread schedstat、proc io和/proc/stat，完整fsync/readback后计入index。

观测区间包括原返回保全、检查与观察自身成本，不能写成纯F.linear或纯CPU计算时间。main-thread schedstat不代表所有线程；wall−CPU不能自动当作I/O等待。缺失的可选/proc观测如实记errno；不捏造0。固定外层阶段覆盖source copy、模型/环境open、四模态forward、完整seal/typed readback和closing。最终receipt另保存archive之后的真实rusage等快照；该快照在receipt写入前，完整normal仍是终态时间权威。

## 实际动机与未闭合项

旧fresh F实际job `1a2bf296dd1-49c7-e5eb` 在1200秒work截止于视频vision_tower的F.linear。RESULT失败，38 durable captures/40 frames仅是前缀，不能给N1使用。原件随provenance保留；旧结果缺少每阶段CPU/调度/I/O，无法从单个栈断定主要耗时。

独立N1相同b01a源码、CPU22、旧F02及Vminus，在/data那次保存work107.959s/user68.046s并成功；其原RESULT/PROCESS随包作为有限动机。与/home失败的对照支持存储路径可能有关，非排他因果证明，也不是本F的性能测量。

本V2同时改变CPU选择与source/output文件系统；即使实际成功，不能把改进全部归因于其中一项。当前所有新F实际/placement CPU为空，作者0 H/候选/模型/observational helper执行，只AST/元数据。
