# 真实 actor 主资格 E 组：独立静态审核

本审核逐行读取 `stage_receipts.py`、`run_all.py` 共308行，绑定作者 `STAGE_E_MANIFEST.json`：`21313aa289caf9fdc8218047143d0a144834215346ec6eb6ddf381387fb97bf4`。两源字节与清单相符，两个 Python 文件通过 AST 解析。**在该固定版本的指定范围内，未发现确定错误。**未 import 候选、运行调度／Owner、发信号、编译、执行 native／fixture／模型；作者源码未改。

F 组 path worker 和整个大外层尚未完成本审核。它们负责的两行 NPY 解码、逐路径回放、全局7200秒监督及最终完整封存，不能由 E 组静态结论代替。这里检查的是阶段接线及成功消费顺序，不是已完成55个阶段。

## 串行计划与实际退出

run_all 的序列固定为18个 build、18个 integer、1个 fixture、18个 path，共55个。每个 stage 使用新 dispatch、artifact、owned 目录，不复用上次输出。SPEC 明确 phase、actor、完整 argv、artifact 目录和总 freeze；wrapper argv 使用当前解释器、`-B`、固定 stage_receipts.py 及逐项参数，没有 shell 拼接。

外层 `subprocess.run(...,check=False)` 等待独立 wrapper 的真实退出，关闭它的 stdout/stderr 文件后才写 COMPLETION。只有 wrapper_exit_code=0 才构造下一份 entry 并调用 verify_stage；异常或非零会立即抛出，停止余下序列，不换身份重试。COMPLETION 绑定真实退出、SPEC 和两路原输出的字节身份，以及 closed stage manifest 的 SHA。

stage 自己还检查 argv 前三项为当前解释器、`-B`、对应 phase 的固定 driver；actor='all' 仅用于 fixtures。正式 run_all 生成的余下参数与新 artifact 目录一致；完成后还要求 terminal.spec 与自己提交的 SPEC 完全相等，并核总 freeze、actor 和 profile。这里不是允许任意 argv 的通用远程执行器。

## 独立 Owner 与关闭顺序

每个 wrapper 进程新建一个 Owner，使用 D 组绑定的 ownership.py 摘要 `a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372`。在启动 driver 前进行单线程、SIGCHLD、同 namespace、初始 ECHILD 与 subreaper 检查；driver 由自己的 Popen 以新 session 创建。

顺序为 waitid/WNOWAIT 观察 leader、保留其未回收身份、一次确认自有 group 的收尾、真实 wait 回收、再 drain adopted children。成功还要求实际 driver_exit_code=0、timed_out=false、complete=true、final_waitid='ECHILD'、observed=[]。None 或任何 adopted 观察不是干净空集合；有失败则不会消费 inner artifact。

该固定 Owner 已有 v2 的正常完成资格，本审核只对照其源码与接线，不再次执行信号或进程检查。它不保证任意超时后能杀死已经逃离自有 group 的后代；本代码把无法闭合的情况保留为失败。阶段90/60/180秒由 wait_leader 约束所启动 driver 的等待，wrapper 的前后身份读写、收尾与封存是另有记录的开销，不能把这个数字说成所有 I/O 的绝对总墙钟上限；整个外层监督仍待 F 组审核。

## 清单与产物的消费条件

complete_files 要求 manifest 的成员集合恰等于目录内除该 manifest 外的全部文件，随后以 safe_member 与 bytes/SHA 逐项核对；不存在只核几个挑选成员就称完整清单的路径。owned manifest 还须 output_complete=true。

verify_stage 从 catalog entry 的 completion SHA 出发，核 dispatch 文件，再核 owned manifest、真实退出／ECHILD、SPEC SHA 和内容；artifact 的绝对目录必须等于 SPEC 所列目录，inner manifest 必须同时等于 entry 与 terminal 的绑定值。artifact 文件集合和全部字节再次检查后才返回 inner RESULT。正常写入次序也一致：driver 先写 artifact manifest 后退出，Owner 关闭 driver 的两路输出及事件后写 owned manifest，独立 wrapper 退出后 run_all 才绑定 dispatch 日志。

build command 传入固定 prepared/量化/native freeze、合成 ABI v2 两个摘要、compiler 与 linker。integer 只使用该 actor 已关闭 build 的 manifest SHA。每个 integer 须确认为228 attempted/completed/verified、198正常／30拒绝；全18项4104次完成才执行 fixture。fixture 还须合计1447且 native_calls=0，随后才生成 PATH_CATALOG，包含全部18个 build/integer entry、fixture entry、总 freeze 和固定 plan。

各 path 命令消费这个 immutable catalog 及其 SHA。每项要求60请求、16 admission拒绝、44实际路径；最终同时要求完整完成序列和总计18 builds／18 integers／4104整数调用／1447 fixtures／18 path profiles／1080请求／288拒绝／792路径。F 组 consumer 仍须核 catalog 全部内容，而非仅相信这些数值字段。

## 首次失败与未完成范围

代码保留 attempted、completed、not_started、部分计数与异常。成功计数只在阶段返回并通过对应检查后累加；完成的进程生命周期和最终科学资格仍应分别解释。任何阶段错误都退出循环，不尝试补跑未完成项；末尾 freeze identity 不一致也把整体置失败。

所有目录创建、记录／manifest 写入或 wrapper 最后 stdout 失败，可能让内层 RESULT 已存在而真实进程非零；run_all 的真实 wrapper 退出门仍会拒绝消费。run_all 自身也同样需要待实现大外层核对实际退出；本审核未把它的内层 passed 当成整体成功。

本目录保留两源原件、作者清单、前后身份和已读依赖摘要；封存后停止写入。后续任何源修订都需要新摘要及相应审核。
