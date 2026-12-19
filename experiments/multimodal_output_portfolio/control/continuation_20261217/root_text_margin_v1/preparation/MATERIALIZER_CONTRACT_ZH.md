# 18原件纯数据物化接线

复用已实际成功的 0702167b26b52bf5aeff83161dcb9f87f6ce2f13 / INPUT fe7c5d883236752cf16a6669847c94e0fa5b1dc6，仅将 source 中十个旧TASK绝对路径换为新root-margin TASK；108行全部函数、50秒alarm、stdin1MiB/单件256KiB/总512KiB、create-only与完整readback不改。

新INPUT仍18条：九source/manifest与RUN十条新task payload合151351 B，另八个外置origin payload原字不变，总299114 B；INPUT原字403661 B。第九个current installation原路径继续由训练admission读取，不由物化器重写。

ROOT先正常mkdir新TASK的control和sources，再使用60s/128MiB/CPU100/nice15的独立数据任务。source以原-I -S -B -u -c方式传入，原程序精确核sys.orig_argv中的源码SHA及完整stdin SHA；新CREATE母文件只是外部原件保全，不声称-c从该磁盘文件执行。

不得把十科学task文件直接native CAS逐件写入，以免产生.hepta-lock额外文件；普通物化器只O_EXCL写入或验证已存在完全相同对象，不删除任何旁侧或失败文件、不放宽训练parent exact namespace。SOURCE_CLOSURE与STAGING_FILES仅数据清单，不授予执行成功。

以上30s目录管理／60s数据物化是显式独立管理请求，不并入或偷加原600s科学子预算；没有模型、科学导入、网络、下载、测试或自动启动training。任何物化失败保部分文件，后续训练不自动派发。普通H终态与完整源码/数据读回由ROOT决定。
