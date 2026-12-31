# ROG r2 冻结四种子：待末审具体对象

科学尚未启动。RUN_DRAFT.json 保持 run_admitted=false；两项真实 guard 控制收据尚待填入。旧 Colab 对象、原失败和所有科学源码/输入不改。

固定命令在 EXECUTION_SPEC_TEMPLATE.json：同一已核 r2 venv，经正式 H，唯一新 key，600 秒、CPUQuota 200%、MemoryMax 16 GiB、nice 15。child 在任何科学导入前设置并回读原 CPU 550/560、AS 16 GiB、FSIZE 4 MiB、NOFILE 64、CORE 0、两 CPU affinity；NumPy/Torch 仍须在原代码中通过 threads2/interop1 门。新的两 CPU 是明确的新 ROG 合同，不是修改原 Colab 闭合 profile。

外层从 guard 模块入口单调时钟计 600 秒；原 cloud_entry.py 保持5235B/SHA9249d347，自己取得的 started 原值继续贯穿原资格与 worker 的共享570秒窗口，绝不每阶段重置。外层验证/全已装环境读回耗时也在600内；不保证固定有30秒收尾。原前向预检可有真实模型调用，18项有限控制可有小型solve，均计入本次原执行预算，不称零科学准备。

新会话只包原entry和其不换组的资格/worker；WNOWAIT让leader PID保留到整组SIGKILL清理，PR_SET_CHILD_SUBREAPER使已孤立后代由guard回收。记录真实PID/start_ticks/boot_id、组成员和退出后存活；普通退出残留后代也拒绝。此为已知冻结源的监督，不是可抵御主动setsid逃逸的通用沙箱，也不把调度器或H参数称作数学硬实时保证。

同一guard的normal（6秒上限）及deadline（2秒）父/子/孙零模型控制必须实际通过并绑定全部7份源哈希，才能准入科学。控制用于覆盖清理和截止逻辑，不能冒称已等待600秒的耗尽基准。H另有45秒控制外限，科学另为600秒；没有其他科学budget。

科学一次完整执行全部原28 pins、四 seed 精确checkpoint/cache/dtype/shape/bytes/统计/原affine验证digest屏障，再最多四次冻结quadratic fit。任何失败留原件，不换容差/缓存/seed，不安装、不resume。严格接收原27科学artifact和2份明确ROG命名空间的实际输入/资源收据；原科学清单32MiB/单文件4MiB保持。额外guard原件在独立audit目录，全部与实际H终态联合验收。science_started字段不是前向/拟合次数。

原输入tar与source tar先只读复制到新create-only staging，科学开始时和结束时再核原SHA；所有源码和16,672件已装环境正文前后完整核验。正常失败可能不具备后核或全部产物，必须如实标未完成。环境准备/纯依赖成功证据在0ebaa2198d37880caf6920058c17ae74bd09b617，不能替代本次科学屏障。
