# 六 fit 配对训练的独立执行外层：源码候选

当前 source-only；没有导入新候选、启动进程、发信号、打开科学数组或训练。科学八源仍是已停写的候选，不因本外层存在而获得执行授权。正式运行必须等根任务审阅、两份 SOURCE_FREEZE、Git预发布和逐文件回读，再给唯一执行授权。

## 来源与绑定

本外层的 contract/collect 从已实际通过的共享资格外层逐项派生，保留其真实 wait、日志错误锁存、关闭日志后才发布收据的流程。派生前固定 contract SHA `831551dc3d585e0009b81833d86fe37069522184a306eeeecb5270f30d87fffa`、collect SHA `300b72d0af37de2c49729cfc042626fa8d1cc2b23f3a05033b70079b9e87925f`；只改变八源入口/参数、等待窗口、结果资格及schema。完整差分留于 source_review/DERIVATION.patch。

复用原 `selected_trajectory_evaluation_execution_20261221` 的四源支持，freeze SHA `b599ffb7c092e43c88c9754383f4e088bc791984f4d0ca96e6deeb074766f621`，其中 Owner SHA `a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372`。不修改或另造 PID/namespace/processgroup 管理器，不改 MCP、用户工具链或其他任务。

新科学目录和本执行目录相邻。真实 driver 必须是科学 freeze 中的 `train.py`；启动前核对实际路径、字节及冻结身份。先验证八科学源、三个外层源、四支持源和两新freeze，再导入固定 stdlib byte gate/Owner/io。字节门完整验证旧共享资格27原件、真实driver wait与固定H终态，继而核15helper/7输入/参考model/共享核和实际解释器。不会以内部passed替代上游真实退出。

命令明确传 inputs、helpers、reference-model、shared-source、qualification、qualification-terminal、runtime-prefix、output、两个publication和两个freeze SHA。`qualification-terminal`应放独立receipts目录，不能让新输出覆盖它或任何源码、原件、输入、runtime目录。只创建全新输出，旧raw保持不动。

## 自有执行、等待与关闭

固定 CPython3.14.4，实际 binary SHA `52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41`；禁优化模式。外层以 `sys.executable -B` 启动唯一科学child。Owner先验证本命名空间与初始ECHILD、启用subreaper；新leader独立session，保留waitable leader身份，按已审条件仅对自己进程组进行清理，再真实Popen.wait并等待已收养child最终ECHILD。

driver等待窗口固定7200秒，leader reap与adopted wait宽限各5秒；上游HeptaRuntime wholejob另设7800秒、CPU200%、4GiB、nice10。该7200+5+5不是包括全部导入、I/O、fsync或清单哈希的绝对上限；任意逃组live descendant也没有完整终止保证。未确认清空就整体失败，保留cleanup_incomplete，不猜PID、不改控制、不自动换key补跑。

日志写入/flush/fsync错误只锁存，不得穿透到Owner并打断已经创建child的清理。末次emit与journal.close也计入最终失败条件；只有无日志错误、driver真实0、未timeout、清理完整、科学闭合均满足，才发EXIT_RECEIPT。最终ECHILD后只有已导入的纯字节/JSON操作，不再创建子进程或导入科学库。

## 科学结果门与成本口径

driver真实0后，核对三个seed×两实现完整固定顺序、六fit/3600更新、每fit600更新及601参数行/600梯度行、12初末诊断/204诊断batch，实际更新前向92,167,372,800和诊断前向5,174,813,952 MAC；backward MAC保持null。每fit完整清单和结果与父RESULT一致。

只读比较必须覆盖32,454参数张量行及32,400梯度张量行、三个seed，各自完整结果与字节身份匹配。有限参数漂移、旧诊断带超限、负效用差或某seed较慢都是应保留的结果，不能作为执行失败条件或重跑理由。外层不验证“参数近似相等”阈值，不要求任何加速成功，也不把3对AB/BA/AB时间称作显著或普适效应。

完整前向/反向/Adam、记录/轨迹/哈希的时间分开保存；fit函数实际调用返回的wall/CPU含其封存工作，内部 `wall_before_result_seal` 窄范围另保留。环境窗口由根任务协调本任务其他ROG CPU科学作业；其他作者或系统负载不可控。记录干扰而不修改其他任务。

## 首失败证据的确切范围

科学fit内受保护区域失败时，程序尝试保存FIRST_FAILURE参数/梯度/Adam与当前forward或诊断offset；I/O本身失败可能令该保存不完整，仍整体失败。模型构造、布局/优化器初始化发生在fit的内部try之前；这些更早的失败只有上层traceback、已有原件及真实stdout/stderr/退出，不承诺必有FIRST_FAILURE数组。更早的外层参数/bootstrap/字节门失败甚至可能没有本地RESULT；调用者必须保存权威H失败终态和完整streams，不捏造内层成功。

任何失败都不改冻结源、不放宽阈值、不自动重试。已返回fit和部分失败fit分开记录，不能把预分配NaN行或仅优化器进入事件当作完成更新。全量原件留ROG持久目录，可按fit串行归档；本地不同时回收全部约834MB轨迹，/tmp不存唯一原件。

成功时保留真实DRIVER_WAIT、EXIT_RECEIPT、两层RESULT/MANIFEST和9类owned事件；外层RESULT写出时仍明确自身OS退出尚待外部观察。调用者必须另外取得上游权威成功/exit0/output完整持久化/终态发布确认，并保留原回包，才报告本次执行通过。
