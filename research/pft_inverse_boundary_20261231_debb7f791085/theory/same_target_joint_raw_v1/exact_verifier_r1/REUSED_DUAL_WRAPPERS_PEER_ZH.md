# 单候选乘子复用的独立源码审阅

## 结论与范围

结论：`NO_BLOCKING_FINDING_AFTER_SUPERVISOR_FIX`。已完整阅读转换器、生产 worker、41 组有限控制 worker、原监督器与清理源，并独立阅读最小修订 diff。原监督器有一项异步回收竞争，已修复；不能把旧版本记成没有问题。

本次只作源码审阅：没有执行资格控制、候选生产或真实 direct-S 核验，没有读取真实 INPUT 或旧 witness 求值，没有重启旧的未知终态任务。后续实验结论必须以各自保存的运行证据为准。

## 固定源身份

| 文件 | 字节数 | SHA-256 |
|---|---:|---|
| reuse_schur_dual.py | 9198 | e89bdd29ca6f77f628c4cb20e010e72ea8d657f09660cdec6a7312ebde2f5ba3 |
| run_reuse_schur_dual.py | 6568 | 0ad740f5edaf74dc1cb7acd9c5409a4006aaad3bf006a44c78747b99dbe38ab1 |
| run_exact_controls.py | 5740 | ecf916a732fae4ba619ee7791b0a0c9aa96b8aa40668966ae213e64cf8b7a8ee |
| owned_child_once_v2.py | 11111 | f52ad0bb8a27952420b04e3583bf7d59c740c40aee8c22bc7045da8932de9c19 |
| wire_process_cleanup_v3.py | 5848 | 3b522b35681a4c2e521b5277dface6bdac3d3f4e3b812844299deb2fb423a791 |
| SUPERVISOR_R1_TO_R2.patch | 6548 | 166c699fc04f270ca6525f254727def52a0365d4d279f8fbaa4f098511c50190 |
| run_one_reused_witness.py | 17103 | e7b01acc938d9dd97163e642c9ac838805a409ae5da8aba46e58a029cc800ad5 |

原 owned_child_once.py 为 10543 字节、SHA-256 61a5608fdc5f0ae5495f27443937d0a565307b6b2c6e93e34905a1b9df02c975；原 wire_process_cleanup_v2.py 为 5292 字节、SHA-256 68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2。原件保留，实际执行应使用新版本。

## 映射、目标与精确舍入

独立取得旧 Schur 生产者固定 Git blob 28dd1ff473c174bcd5f04c4637d868893a91549c，41922 字节。仓库 TrillionniumFoundation/hepta-private-ci；固定 ref 7faa09fdfad3f2680db47b108fb84058a9855743；路径 research/pft_stable_transport_20261230_9712/joint_schur_actual_v1/run_schur_extension.py。其 decode_geometry 明确 K 是 protect 后接 teacher，F 是 exposed；compatible_result 明确 update 由 old_dual 对 K 的 lift 与 L 对 F 的 lift 相加，joint_dual 是 old_dual 后接 L。该源的有关定义与保存字段已经只读核对，没有调用该旧生产者。

因此 J 的 76 列依次为 32 个旧保护、12 个 teacher、32 个 exposed。转换器的 Lambda=J[:,32:44]、Z=−[J[:,:32],J[:,44:]] 与 S=Lambda Aᵀ−Z Bᵀ 的符号约定一致。它检查旧列序、角色、row ID、capsule SHA 与 3×76 形状，共转换 228 项，保护列取负 192 项，最多输出一个候选。

当前核验仍从固定原始 F32 输入独立生成 T=Dc A 与 N=||Dc||²，不接受旧目标或旧 objective 替代。任意有理 Lambda、Z 均给出当前问题的弱对偶下界：令 S=Lambda Aᵀ−Z Bᵀ，则

\[
q=\langle\Lambda,T\rangle-\epsilon\|Z\|_1-\tfrac12\|S\|_F^2
\leq \tfrac12\|D\|_F^2
\]

对所有 DA=T 且 |DB|≤epsilon 的 D 成立。证明依次使用 ||D−S||²≥0 与 −<Z,DB>≥−epsilon||Z||₁。故复用与量化质量影响下界强弱，不能取代独立验证。只有严格 2q>N 才是当前预算排除；等号、较弱下界或进程 exit 0 都不是预算不可行证书。

舍入对规范十六进制有理数 n/d 使用 scaled=n·2^48 和 divmod(scaled,d)。余数非负，超过半格则加一，恰好半格且商为奇数则加一；同一规则正确覆盖负数 ties-to-even。独立误差检查 2|n·2^48−k d|≤d，约分后分母必须整除 2^48。5906 位输入、6000 位临时上限足以容纳尺度乘法、商乘分母及差值；输出位长和绝对值再由精确入口复核。13 个舍入字面例与 4 个拒绝例是软件控制，不是真实矩阵实验。路径没有新的 float 求解、QR、Gram 求逆或搜索迭代。

## 固定接口与次数

两个 worker 均在入口和末端固定五个源/输入的哈希与文件身份。转换 worker 对真实 INPUT 只查字节身份。源读取、独占输出、严格路径检查、资源限额来自固定 helper。生产者只调用一次 propose，bundle 使用严格的 pft.same-target-one-reused-dual.v1 schema，来源与舍入计数另放 receipt。

run_exact_controls.py 的 run_controls(core,binding,emit) 与冻结资格源完全匹配。资格源内部核对预期计数，worker 另查 PASSED 和 41 个 case group。静态事件数为 85：源固定 1、case 起止 82、源末端检查 1、终态 1，在 100 上限内。这不是已观察到的运行通过声明。

实际入口只接受 candidate_id=reused-joint76-v1、DUAL_LOWER、Lambda 3×12、Z 3×64，一次 binder、一次 witness 适配、一次 exact verify。旧六检查点入口保留；本次不调用旧 2048 搜索。

## 异步终态阻断项及修复

原 launcher 中，wait4 可能已经 reap 子进程，但 observe_terminal 尚未写 result 时 SIGALRM/SIGINT 抛出异常。旧 cleanup 捕获随后 ECHILD 后仍 killpg(pid)，此时不能再依赖未回收子进程占有 PID 的保证。

新 launcher 将 wait4 与 observe_terminal 整段放入 ALRM/INT 屏蔽区，恢复信号前终态与 wait4 用量已经一起入账。finally 先屏蔽两种信号再 alarm(0)，屏蔽保持到清理、成本汇总与终态文件落盘结束。新 cleanup 首次 wait4 的任何异常都 UNKNOWN 早退并跳过发信号；ECHILD 有单独归属丢失原因。两项最小修订已经全文 diff 核对，未改数学公式、阈值或上限。

## 资源与结论边界

监督器固定启动一个 Python worker，不用 shell；新 session、父进程死亡 SIGKILL、父 PID 复核、CPU/AS/FSIZE/NOFILE/CORE/affinity/nice 在 worker 前生效，既有更严格限额不会提高。generic CPU 20/25 秒、外层 60 秒；actual CPU 90/100 秒、外层 140 秒。异常清理最多 5 秒，计数有限。

已审阅的 worker 不继续派生子进程，因此 wait4 用量对应该具体单子进程拓扑。没有终态时 CPU/RSS 为 null；未知不能写成零成本。此审阅不把该监督器推广为任意子孙进程树的资源证明。若 pending 信号在终态落盘后恢复屏蔽时触发，外层可能保守地非零退出，不会产生伪造的完成证明。

纯假对象 cleanup 控制、41 组资格控制、一次生产、一次当前目标 exact 的状态及成本应分别入账；本报告只解除已修复代码的源码审阅前置，不代替上述运行证据。
