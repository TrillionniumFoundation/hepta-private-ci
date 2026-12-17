# 固定 coarse 首次调用：计时准入失败，未取得数学结果

Source ed85657c3105c0f485548bfd6f25ba02ebf25237。
Stage job1a28608d993-774e-3213于2026-12-17 17:04:16纽约启动，实际exit0，6个源文件全部准入。
数值job1a286093e1a-774e-321f于17:04:42纽约启动，实际exit1，parent summary0.164126208秒。
request digest f07d0f206b14617e67361ac5a72d9267b6a56f9d183f08e3d49258a6bde41714。

## 确切错误

原stderr820B，SHA25613e125e9104b6cb48a91569483558179e520c63a3a64c244d5076dd2258b1ffe。
child_main在创建calculation目录、加载四个数学模块之前拒绝：
inherited finite whole-phase deadline。
原child CPU0.08525899999999999秒、peak RSS22134784B；parent已reap该child且原group消失。
原payload73373B，7件（5个source snapshot、stdout、stderr）全部回取并重新核hash；没有calculation、prompt或result成员。

## 已确认的可移植性缺陷

包装器向新Python进程传父进程time.monotonic绝对deadline，再与子进程START比较。
CPython3.9.6的Apple实现保存进程内static t0并从mach_absolute_time结果扣除它；两个独立解释器的基点不能混用。
Root直接阅读了固定版本源码的Apple分支：
https://github.com/python/cpython/blob/v3.9.6/Python/pytime.c 。
官方新文档明确macOS从3.10起才具有跨进程共同clock：
https://docs.python.org/3/library/time.html#time.monotonic 。
旧3.9文档的笼统system-wide字样不能覆盖这个具体实现差异。

窄修方案是传剩余时长，由child在自身clock上建立局部deadline；parent保留自己原来的START+240作为唯一全phase成功边界。
CPU180/181、RSS观察512MiB、cleanup2、16MiB原件预算、四个数学源、lambda500、原16prompt和原coarse网格全部不变。
新wrapper/source身份将单独发表；原v1目录、key、失败和raw成员不改、不盲重放。

此前scalar和primitive门的原数值输出及parent整段成功仍成立：它们实际远少于60秒，parent在自己的clock上执行最终时间检查。
这不使旧跨进程absolute-deadline接口成为可复用的正确合同；后继Mac包装必须修正。
本次错误不产生候选收益符号，更不构成自然媒体实验、重新训练或改变原teacher负结果。
