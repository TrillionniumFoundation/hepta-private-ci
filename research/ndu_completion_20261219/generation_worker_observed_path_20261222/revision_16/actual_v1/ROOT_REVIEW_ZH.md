# v16：编译已成功，首个正借用检查暴露依赖搜索阻塞

8 GiB、-j1、原profile/features/locked/offline下，Cargo实际exit0；完整1481行JSON流有1266条artifact、一条成功build-finished，四个选定真实产物与原流逐字段相同。六profile测试通过。三个已启动子进程均完成wait、ECHILD、进程组消失和双EOF；外层记录完整，失败状态保留。

首个正借用C01期望exit0却实际exit1，两条E0463分别指向明确--extern的worker与NDU crate。原参数只列target-specific deps；新增同target的host deps是待实际验证的候选修复，尚未认定具体传递依赖根因。未重跑Cargo或把失败改成通过。整轮40项尚未闭合，后续runtime/memory/audio未运行；新Native与continuation例也不在本轮。

Root完整读取4,740,814 B原RESULT与1,692,058 B原编译流，核同全部小原件、manifest、三个receipt和158项源码首末身份。已有安装树manifest新whole-file SHA与之前全读原件一致，保留可定位引用；不重复复制未变原件。
