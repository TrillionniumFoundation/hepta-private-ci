# 固定 CTMC 面板的执行包装

科学源固定 91a95f434195d249c56f75e8a0da54df0572452d。此目录仅准备和包装已审科学源，不运行不同的测试面板，也不添加新参考。

build_payload.py 用标准库读取固定字节并 AST 解析，生成一个小于256KiB的明文源载荷；不会导入 NumPy、模型或启动科学子进程。生成后源SHA、长度、源数量、准备时间和0-dispatch记录保留。

controller.py 先检查全部嵌入源和 manifest，再只启动一次独立 child.py。child 在 NumPy 导入前把自身 affinity 设为一个实际获准CPU，RLIMIT_AS软硬均1GiB，四个线程变量设为1；读取实际 glibc FE_TONEAREST和NumPy发行版本2.3.5，然后加载固定科学模块。结束再次读取affinity、AS、舍入和实际导入NumPy版本。

控制器225秒先对自己的child session发送TERM，给至240秒截止的归档宽限；240秒仍在运行则KILL并wait回收。绝不启动替代子进程。父控制面本身的限额、执行环境和成本另由HeptaRuntime收据记录。任何软/硬超时均不被算作资格通过。

控制器同时检查科学RESULTS和最终EXECUTION_RECEIPT、原始ZIP身份、实际188/380维、6模型/12例/36点、24共享Poisson表、精确声明计数、39保存参考行及0新科学原语调用。exit0不是科学通过，未知/失败一律保存原件，不修改误差门。

科学journal阶段会flush/fsync，阶段PROGRESS以临时文件替换。模型数组在正常/异常finally归档前仍可能只在RAM。OS强杀下只汇报已有文件，未归档数组或尚未完成的工作保持未知。压缩原包和外层receipt同时保留；坏/未核验ZIP不代替可用的原始文件。

云优先按fresh inventory和正式plan；其他owner未知账户隔离，任何unknown只恢复原request。此包装默认provider为unspecified CPU，由真实派发环境显式标记，不猜测Colab或ROG。运行必须等根代理完成源码及包装静审后单次放行。

## 父子合计内存

1GiB仅指科学child的地址空间上限，不是父子合计内存。控制器分别保存父进程实际affinity、RLIMIT_AS和RSS峰值；child保存自身峰值。最终外层receipt给出两者历史峰值的保守和，它不是同时刻实测峰值。父AS若无限也如实记录。ROG或云的父组/cgroup限制由实际派发收据另列，不能把请求值冒称已读回的限制。
