# 未执行确认64：资源修订 v2

v1 协议95097fcb…、源和 Library 包保持原字；v1没有启动科学事件。v2仍是原64世界、57,622原AST Actor，科学case循环AST逐字摘要核同；原始policy/public源、profile、模型、world、旧评估声明与实际old-action绑定不改。新协议只修改资源控制、执行封套和最终计账，仍需根复核后唯一一次执行。

## CPU硬限的继承

父进程若先将 hard RLIMIT_CPU 降到32，普通子进程不能再升到250。因此controller先设 soft30/hard250、SIGXCPU默认致命且解除阻塞；预创建actor/comparison两个子进程，它们在stdin门上等待，尚未导入科学阶段源或读模型/输入。preexec把每child设240/250。两个child均创建后，controller自身降为30/32，才放行Actor；Actor完整成功seal通过后才放行comparison。

正常数值工作严格串行；比较进程等待不消耗模型计算，不运行NumPy或DP。CPU额定hard合计32+250+250=532秒，比事件600秒门保留68秒给OS记账粒度。pre-fork阶段由默认致命soft30约束，之后由hard32约束。子进程soft240用于失败收尾，hard250仍由OS执行；阶段接受门≤240。全部子进程CPU由最终RUSAGE_CHILDREN计一次，单阶段delta和累计RSS保留准确标签。Linux计时粒度和信号投递不能解释为精确到实数秒的机械停止。

## 输出分区和失败写入

每科学子进程Writer最多96MiB，单文件最多8MiB；两个共192MiB。controller元数据Writer最多16MiB，包含一次锁64字节以及所有终末元数据。四个child stdout/stderr每个由RLIMIT_FSIZE限制8MiB，共32MiB。额定合计240MiB，比256MiB事件上限留16MiB余量。H自己的durable日志/运行时元数据另列，不冒充研究目录文件。

bounded_io.Writer在创建文件前同时检查单文件和分区限，并先扣除完整拟写字节。失败/部分写入不退还额度，避免异常写入绕过累计上限。controller的日志不占metadata Writer额度，其独立pins保存于PROCESS_LOGS.json。任何分区/身份/科学断言失败均停止，不能用余下分区给失败阶段加预算。

## 完整终末账

TERMINAL_RESOURCE_CHECK.json用固定点长度计算将自身字节纳入output_bytes，写盘后再次扫描严格比对；EXECUTE_ONCE.lock也计入。其后的stdout提供post-fsync CPU/wall/字节观察，仍需durable exit0。OUTPUT_MANIFEST绑定controller普通元数据，PROCESS_LOGS绑定四日志，终末收据独立由post-fsync stdout SHA绑定；科学阶段manifest/seal仍保留原规则。

每数值阶段墙钟430秒，controller接受门900秒，H外监督930秒覆盖初始化/故障收尾/解释器结束。等待比较进程的墙钟单列，其phase timer在放行后才开始；没有把等待时间丢出整个事件墙钟。只有已创建的两pid可以被controller停止。任何失败保留可取得原始文件，不自动重跑。
