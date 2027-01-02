# 有界执行与失败范围

沿原 r2 的已审资源划分，不改变预算。

| 层 | CPU soft/hard | 地址空间 hard | 时限 |
| --- | --- | --- | --- |
| Parent | 1/2 s | 128 MiB | spawn 后成功观察<55 s；清理最多1 s且受总56 s约束 |
| Child | 39/40 s | 384 MiB | 新工作<50 s；52 s CPython直接退出触发 |
| 合计 | 40/42 s | 512 MiB | Root 实际外层 TERM55 s、KILL grace1 s |

两个进程固定同一 CPU。Popen/PID 登记和 reap 临界段屏蔽 ALRM/XCPU/TERM；child 安装自身限制及 handler 后解除继承 mask。先 WNOWAIT 留存 leader，再 killpg 和直接 reap；退出后重核两个日志各≤64 KiB。不存在 SDK 子进程或科学重试。

输入17件共3,742,830 B；逐件≤2 MiB，总≤8 MiB。source 每件≤256 KiB，总≤1 MiB，最多64冻结项。runtime单件≤32 MiB、总≤128 MiB；所有输入/runtime读取累计≤512 MiB。runtime是 loaded-module+mapping 观察，不能称完整OS。

每阶段最多64最终文件，单件≤2 MiB；raw+outer+STORE ZIP+receipt 合计≤3 MiB。Journal最多400条、每条64 KiB、合计1 MiB。逐候选379行写入一个证据JSON，不将1137行全部重复写入journal。超过输出或运行上限就失败，保留已有原件，不能删行/缩小精度/忽略archive以求通过。

after-runtime及diff的诊断写入使用同一52秒收尾界，只允许一次。capture失败时可保存明确capture failure；已写after但未写diff也保留。不能保证SIGKILL、环境断开、ENOSPC或权限错误时完整收尾。真实外层状态是必要条件；未观察到终态保持UNKNOWN。Root须收整个失败目录和原stdout/stderr，不只收成功ZIP。

本次SOURCE准备仅字节读取、SHA、源码AST/compile-only和文档；未调用目标算术。新fixed readout属于未来一次saved-only算术，绝不称零算术或零CPU。
