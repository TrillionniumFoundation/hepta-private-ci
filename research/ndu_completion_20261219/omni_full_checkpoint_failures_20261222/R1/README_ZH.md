# Omni 完整权重文本任务 R1：已知失败及释放
本轮已经真实使用一张 Colab T4；结果为科学 exit 1。它停在依赖初始化，尚未到完整 checkpoint 装载或真实生成。不能把官方控制 CLI 的 exit 0 写成模型成功。
## 最早错误
固定源码 2ffb76cd1bd5ef288d8ba2bab92f055013a85513 中，Torch 初始化经 cuda.pathfinder、ctypes.util 请求只读 /sbin/ldconfig -p。原策略已接受 Popen，但 CPython 3.13.18 紧接着产生的 os.posix_spawn 事件被拒绝。FIRST_ERROR_TRACE.txt 保留完整初始 traceback 及随后锁存/清理报错，不用最后一条错误替换首错。
实际前端调用0、READY前神经调用0、checkpoint HTTP GET 0、权重文件0、文本结果0、更新0。这不是模型质量、四模态完成、速度或GPU内存实验。依赖错误已明确定位，不能归为网络Unknown。
## 退出、资源和保存
安装子进程 wait 0，科学子进程 wait 1，两者最终 ECHILD、无意外遗留子进程。provider终态 failed/1，cloud_execution_stopped=true，进程组已停止。独立正式release控制实际exit0且phase=released，release_submit_attempts=1。provider窗口21.702669859秒；5.012134471秒安装子进程、4.644369205秒科学子进程、2.995507695秒worker窗口不是同一个计时范围，不相加冒称核耗时。
原完整97成员包1,871,292 B，SHA62a4c4c1477add3df9608fc517c7fc43a606e4c597c654d906dfc85e54cb8413，ROG保留原件。本公开小投影包含全部97成员的精确size/hash、两份原manifest字节、首错和精简控制回执，不重复依赖源码或二进制。BYTE_REVIEW通过仅指保存字节/身份闭合，科学仍失败。完整私有工具回包保留；本投影省去账户、nonce、会话/连接标识。
原metadata UNKNOWN任务独立保留且未重交。R2是已知失败后的新修订，另目录、另固定版本记录，不能改写R1结果。此投影仅读取保存结果，没有运行原模型或重放科学任务。
