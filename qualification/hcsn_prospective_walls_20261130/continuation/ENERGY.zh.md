# 原 ROG 训练的功率观测方法

这台机器的 Radeon 8060S 集成在 APU 内。PCI 设备 1002:1586 的 amdgpu 接口提供 SoC PPT 功率和 GFX 域功率。GFX 是图形/计算部分，APU 包含 CPU 核和其他同片单元。当前注册计算身份读取 package/core 累计微焦耳计数器时收到权限错误。设备未提供本项目可读取的独立显卡板卡焦耳表、当前进程专属焦耳表或交流墙插功率。因此实验报告硬件域传感器在原训练时段测到的每更新焦耳。[传感器枚举](power_inventory.json) · [硬件原始 ABI 快照](gfx_metrics.json)

该 GPU 的 gpu_metrics 标头为 264 字节、格式修订 3、内容修订 0。Linux 的 v3.0 表将 socket、APU、GFX 和全部 CPU 核功率表示为滤波后的毫瓦。训练中的一次硬件快照给出 socket 72.256 W、APU 72.256 W、GFX 25.975 W、全部 CPU 核 28.843 W、独立显卡 0 W。另一次 hwmon PPT 为 82.585 W。它们是不同时间点，不能相减推出其他部件的功耗。各硬件域共享或重叠，不能把 PPT、socket、APU、GFX 和 CPU 简单相加。[Linux v3.0 ABI 定义](https://kernel.googlesource.com/pub/scm/linux/kernel/git/torvalds/linux.git/+/f88db65aece9f9d26287b6377b7c7730ecf9f11a/drivers/gpu/drm/amd/include/kgd_pp_interface.h) · [Linux SMU 到域字段的映射](https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/amd/pm/swsmu/smu14/smu_v14_0_0_ppt.c) · [amdgpu hwmon 接口](https://linux.googlesource.com/linux/kernel/git/torvalds/linux/+/cdb3033e191fd03da2d7da23b9cd448dfa180a8e/drivers/gpu/drm/amd/pm/amdgpu_pm.c)

## 同一模型臂的采样窗口

这是在原长程优化开始后添加的只读观测。2026 年 11 月 30 日 06:10:03 UTC，原机已确认观察器开始接收 12 个原种子/编码器目录的原子 progress.json 改名事件。它在训练代码之外每秒读一次传感器，并在相邻原子事件时额外采样。限定同一种子、同一编码器、相邻持久化步骤数上升、有效优化时间相差 119–122 秒。不同编码器的衔接和暂停后的过长间隔直接抛弃。每个窗口保存两次进度的事件延迟、最大采样间隔、观察器 CPU 时间以及时间戳归一化的传感器读数。最终的功率积分按相邻实测时点做梯形求积，除以两次原始进度之间的实际步数。

观察器在当时仍未执行的臂入口前预选每个训练阶段从原有效时间约 \(t_0+120\) 秒到 \(t_0+240\) 秒的区段。起点容差为 \(t_0+[115,125]\) 秒，终点为 \(t_0+[235,245]\) 秒。另记录每种子/臂/阶段首次可观测的完整区段，和预选主区段分别命名。质量标记要求同一原计算进程贯穿全部样本、最大采样间隔低于 3 秒、两端事件延迟绝对值低于 1 秒、墙钟与同步训练秒数相差小于 5 秒。窗口含原子存档的少量额外时间，因此同时报告两种时长。观察器在三个种子、四个编码器从 960 秒起算阶段的预选窗口均落盘后结束，训练独立继续。[采样程序](energy_windows.py)

KFD 计数记录各次采样能看到的其他计算客户端数，原 worker 还须通过其确切命令、启动时钟和原始 owner 元数据验证。即使全部样本仅见一个 KFD 客户端，操作系统、桌面合成器和 CPU 活动仍可能贡献功率。采样间隔中短暂运行的其他作业也未必可见。这一观测不能自动外推到事件驱动的神经形态硬件，也不提供相同任务质量下的能耗，后者还需要完整的 held 检索曲线。
