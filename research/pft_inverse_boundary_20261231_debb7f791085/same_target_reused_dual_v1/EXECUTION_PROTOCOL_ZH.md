# 单一旧 Schur 对偶候选复用与独立精确核验

本目录接续原研究。当前版本为源码冻结阶段；编译通过不等于资格通过或真实候选验证通过。

## 被核验的问题

独立 binder 从原始 F32 capsule 重建 teacher 矩阵 A、保护矩阵 B、原存储更新 D_c、目标 T=D_c A、预算 N=||D_c||_F^2 与 epsilon=1/5000。A 的列为 teacher calls 65..76；B 为 protect calls 77..108 后接 exposed calls 1..32。任何旧 F64 wantedD、旧 Schur 目标、旧最优值均不能替代这些输入。

独立 verifier 对每个候选计算 S=Lambda A^T-Z B^T，以及 q=<Lambda,T>-epsilon||Z||_1-||S||_F^2/2。只有 exact 2q>N 才能据此证明同一目标、同一原预算的不可行性。进程 exit 0、候选合法、或一个有限下界本身均不代替该不等式。

## 一次提案

完整原件 SCHUR_WITNESS.original.json 为 2778927 B，SHA256 7dabb75f9ca4d16675b3b6fda055dc914668eedbdc5d1797c8dcabed1d4b3031，Git blob 6934367c8e3eef6d619513bc5095032826b6e3d8。原源码的列序是 protect32、teacher12、exposed32，且原更新为 J K_joint^T。因此新约定的 Lambda 取 J[:,32:44]，Z 取负的 J[:,:32] 与 J[:,44:76] 拼接。

reuse_schur_dual.py 只解析其中 3x76 个 canonical hex 有理数；228 个数各用整数 divmod 转换一次到最近的 2^-48 格点，半格时取偶数。每个转换独立检查半格误差及规范分母；输入整数最多 5906 bits、临时整数最多 6000 bits、系数绝对值至多 2^40。提案不计算当前 T、N、S 或 q，不重新求解 Schur，不执行浮点 search。仅允许这一份 reused-joint76-v1 候选。

输出严格使用 pft.same-target-one-reused-dual.v1 包；来源与运算计数写独立 PROPOSAL_RECEIPT.json。13 个固定 literal rounding 案例和 4 个特定拒绝案例先执行；通过后才读取真实原件。记录本次 worker 范围内的来源读取、JSON 解析尝试、分数解析、gcd、divmod、符号改变与误差检查。它们不是对整个历史审计读取量或 CPU 指令数的估计。

## 独立资格运行

run_exact_controls.py 只加载冻结的 exact_witness.py、bind_actual_f32.py 与 qualify_exact_witness.py，并调用 run_controls 一次。固定 41 组、82 个控制事件，36 次 verify 尝试（16 返回、20 预期拒绝），18 次 F32 固定整数 lift 尝试（12 有限值、6 特定拒绝），均不读取实际 capsule。Fraction 与内建 gcd 提供独立小例 oracle。

CONTROL_COMMAND.json 与 SOURCE_AND_CONTROL_PLAN.json 冻结本地资格命令和全部 SHA。root 完成 wrapper review 后方执行；资格无通过终态时，不执行真实候选的精确核验。

## 进程、资源、终态

owned_child_once.py 只启动一名 Python worker，使用 argv、shell=false 和收缩环境；preexec 在 Python worker 启动前设置 CPU、AS、FSIZE、NOFILE、CORE、单 CPU affinity、nice>=15 与 PDEATHSIG=SIGKILL。新进程拥有独立 session；worker 再读回资源限制。

generic 资格与转换：CPU soft/hard 20/25 s、worker 工作 alarm 40 s、结果收尾 alarm 10 s、外层 60 s。actual 独立验证：CPU 90/100 s、worker 工作 alarm 120 s、结果收尾 10 s、外层 140 s。二者 AS 256 MiB、每文件 FSIZE 4 MiB、FD 64、CORE 0；不提高既有限额。

仓库原 wire_process_cleanup_v2.py 原样复用，Git blob 4bdc74630ac81e1b61ef4571d1e4423392952eca。parent 只对其拥有的 child PID 调用 wait4；不以 poll/wait 偷换回收与成本。若未收到终态，最多 5 s 清理，只杀自己新建的进程组，并尝试回收。无 terminal 时 CPU/RSS 保留 null。Popen 尝试后无 owned handle 的状态明确 UNKNOWN，不据此重发。

全部输出目录 create-only、父目录 0700；源码/输入前后 pin；进程结束后保留 parent wait4 的完整 child CPU 与 RSS，以及包含清理的 wall。worker 自报成本注明最终写文件和进程退出未包含；不能拿其代替 parent 完整 child 成本。

## 执行顺序与遗留边界

本地软件资格一次；真实提案及核验优先使用 Hepta Colab，由 root 核对 provider 和既有 UNKNOWN 任务后派发。当前工作区重置造成的旧 56-family launch 证据缺失，不提供重发依据；旧任务仍为 UNKNOWN，由 root 负责 reconcile。本目录不创建定时任务，也不启动 2048-sweep search。

所有科研结论以实际 retained terminal 和精确结果为准。没有从源码准备推导出“全部 blocker 关闭”或“连续 20 小时已完成”。Git ref 统一由 root 作 CAS；子任务只保存已审源与证据 blob/未引用 commit。
