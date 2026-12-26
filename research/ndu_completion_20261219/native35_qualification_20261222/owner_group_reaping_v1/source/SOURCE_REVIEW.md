# CLI8 关闭缺口与 CLI9 原 Owner 最小后继

## 确定事实与可修范围

原 CLI8 实际为失败，正常发表 `df848197c557fc08e152f73c3f1cce202d92eaf5`。第二个 exact 命令 `worker_original_cli3_exact_2` 的 Rust 测试输出 1 passed，但其原 Owner receipt 同时记录 rc=0、direct wait 返回、direct waitpid=ECHILD、双 EOF 和 process_group_absent=false，首错为 `child_group_not_empty`。未观测该组遗留进程的类别；不能把它认定为 zombie，也不能用 Rust assertion 替代关闭成功。完整事实与原件 pins 见 SOURCE_EVIDENCE.json。

原 `owned_command.py`（blob add9c9520cfbf54fa8cacab0e5a03dda94cb9120）在 direct child.wait 后立即检查 killpg(pid,0)；finally 发 SIGKILL 后只回收 direct child，再立即检查组消失，没有收养并等待该组孤儿子孙的机制。这是可独立改进的生命周期缺口，不是已证明的旧残留根因。

实际编译输入的三个源文件已与 Root 从 unit29_v5 完整 SOURCE_TREE 重建的行核同：native_generation_binding_async_tests.rs / test_support.rs / app_runtime.rs。exact 测试最后调用 CognitiveTestHost::shutdown；该方法取消并 abort/await 两个异步任务，并未给出所有操作系统子孙的 wait 完成证据。所读 AppServer 正常 drain、remote client shutdown 和 shell subprocess 实现说明相关责任边界，但没有把某个源码分支或进程冒认为该次残留。

## 最小修改

原 run 参数、Popen 新 session、argv/env、direct rc、双 EOF、direct ECHILD、真实 killpg 组消失、first_error/cleanup_error、磁盘与 stream 门保持。仅在同文件增加 Linux subreaper 作用域，并加入以下顺序：

1. 在 Popen 前核 main Python thread、只有一个 Python thread、SIGCHLD 默认处理和互斥 Owner；PR_GET 保存旧值，必要时 PR_SET=1，再 GET 证实。
2. 原 direct wait、rc=0、双 EOF 通过后，在 min(原 deadline, now+5s) 内只调用 waitpid(-原 Popen pid,WNOHANG)，保存每次 reap 的原始 status。ECHILD 本身不是组消失；仍须原 killpg(pid,0) 的 ProcessLookupError。
3. 自然窗口结束而组仍在，继续报原 child_group_not_empty。原 finally 的 SIGKILL 与五秒清理窗口保持，增加同组回收；forced cleanup 不会清除原首错、不会使失败变 passed。
4. 按 PR_GET/SET/GET 恢复入场前 subreaper 值并写 receipt；恢复失败属于 cleanup error。每阶段最多 1024 waits、128 reaps，每 Owner 最多 8 次 prctl；不 waitpid(-1)，不扫描 /proc。

OWNER_DELTA.patch 为 7 hunks +147/-6。两份独立真实进程回归源为 2 hunks +314/-0。总 9 hunks +461/-6，均已静态逐字正反重构。未执行、导入或编译候选 Python。

## 七个有限实际回归设计

| 固定名称 | 实际设施 | 预期 |
|---|---|---|
| direct_success | 原 Popen、无孙进程 | 原全部成功门通过 |
| adopt_waitable_zombie | fork 后用 waitid(WEXITED\|WNOWAIT) 证实未回收状态，直接父退出 | 收养并回收 status 0 |
| adopt_natural_later_exit | 孙进程关闭标准流后延迟退出 | 自然窗口回收，通过 |
| live_descendant_stays_failure | 仍活孙进程超过自然窗口 | 原首错保留，清理 SIGKILL 后回收，仍失败 |
| nonzero_stays_failure | 直接进程 exit 7 加活孙进程 | 首错 child_exit_nonzero 保留 |
| pipe_timeout_stays_failure | 孙进程持有 stdout，命令 deadline 2 秒 | 首错 absolute_deadline 保留，收流与清理证据完整 |
| unrelated_child_and_prior_one | 本组 zombie 加另一 PGID 的已 waitable child | Owner 不回收另一组，独立 exact-PID wait 收到 17；prior=1 恢复为 1 |

仅这七例：7 次 Owner、7 个 Popen leader、6 个 owned fork、1 个 qualifier 的 unrelated fork，共 14 个新进程。预期 4 返回 / 3 指定失败。资格不重跑 CLI8、原40、原6、模型或 Cargo。每个真实 receipt 和 stdout marker 绑定回收 PID、raw status、原成功/失败条件，异常立即停后续并保留前缀。完整命令、create-only 路径及有限 IO/时间/内存提议见 QUALIFICATION_PLAN.json；actual 槽为空。

## 接入与边界

CLI8 的原 run_native35.py 已把 checks.run 绑定到固定 loaded["owned_command"].run；worker_checks.command 的原成功门兼容额外 receipt 字段。因此 CLI9 可通过固定新 Owner source pin 接入，不能复用旧失败 H 或跳过原 artifact/cache/tree/compiler 门。资格先行后仍需原 Rust exact loops 的实际关闭证据。

该方案是 Linux、串行、固定进程组 Owner。subreaper 标志为进程级；Python 单线程检查不证明不存在其他 native thread/foreign waiter，部署必须保证没有竞争的 wait 或 SIGCHLD/flag 修改。逃离原 PGID 的后代不在原 group 合同内，本补丁不宣称完整 cgroup/进程树证明。清理耗尽或超过 reap cap 仍失败。若实际 AppServer 确有仍活任务，补丁将保留拒绝，而不保证 CLI9 成功。

新的 ctypes/prctl 会使用实际 _ctypes/libffi/libc；Root 应先固定该运行环境。本文所读 Linux v6.12 和 Tokio 1.48 文档/源码只支撑语义，不充当部署版本身份。原 CLI8 结果和源码全部保留，所有 H、主机与 ref 操作仍由 Root 执行。
