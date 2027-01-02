# ACT 原生资格：Actions 存储修订 R1（执行前冻结）

## 当前结论与历史边界

本目录只准备一个新的 GitHub Actions 资格身份，尚未触发工作流、环境探测、官方编译或原生调用。它沿用已经冻结的 8,633 条数学预期，改变的是运行控制与原件保存位置。

此前本地 native R0 的原工具终态为 exit 0，stdout FINAL 报告了 8,633 次返回和完整 ZIP 的身份；执行器随后重置，唯一完整 raw 副本在进入持久保存前丢失。R0 的独立保存件读者调用为 0，所以 R0 **整体资格不接受**。存活的终态与请求已另行私密保存，公开摘要与原 stdout FINAL 留在本目录。这里不依据期望值重建已丢失的实际返回，也不把 R1 叫作 R0 的恢复。

数学 R0 曾在完整 8,436 行之后超时，额外进入的 bigint/limb 成本与缺失 runtime-after 保留。数学 suffix R1 未执行；实际 suffix R2 只补 197 行，再独立合并得到 8,633 行。这些既有数学来源完全不重算。

## 保持不变的计算

- 原 Core：79,438 字节，SHA256 243e6b8e156c09d95667b3de11500d7ba73d576188a126145e80e0d069ceb174。
- 原合并数学 ZIP：951,996 字节，SHA256 06cbb97cfd985a7cfab9cac7dcb951d8abcf5c10cda5eebc97d1cdd3f9822215。
- 原 native_common、native_child、run_native_once、probe_environment 四份源码逐字保留。
- 原编译器固定 TrillionniumFoundation/Hepta@dc7c2d68440cc030426054e19665b6f20a85290a 的 250 个文件、3,820,564 字节；包含 245 个 Python 文件、四份 ABI JSON 与 pyproject。每份原 Git blob、SHA256、长度都要核对，完整投影另设只读目录。
- 唯一计划：assemble 1、verify 5、emit 2、compile 1、build 0、GNU ld 进程 2；原生 8,633 次，预期 success 8,591、Core refusal 39、ABI extent 2、ABI alias 1、uncertain 0。
- 原有限面板为 8,525 个保存概率/费用对、3 个真实 forecast 原八字节各配五费得到的 15 项、51 个有限数值边界、39 个 Core 拒绝、3 个 ABI 项。没有新轨迹、拟合、风险校准、VM 或 owner 调用。
- 成功的 action word 为 K，真实动作 z=(K−65536)/65536，K∈[1024,130048]。这不是旧 RNE 转换器的动作声明。

## 环境在执行前固定

工作流只从精确 triggering commit 读取本目录及专属 workflow，并从固定 dc7 commit 稀疏读取官方来源。使用固定 Python 3.12.16；其实际 binary、stdlib 全目录、已加载模块、mapped binaries、affinity 和 linker 由原只读 probe 在同一新 job 内观察后冻结。probe 有 10/12 秒 CPU、20 秒墙钟与 512 MiB 地址空间门，没有官方函数或原生调用。

运行时生成的协议只能填入路径、原 Actions run 身份和已观察的环境身份。面板、源码、调用数、算法、容差与数值阶段限额不得按环境或结果改变。source namespace 的所有文件和目录必须一致；环境或容量拒绝即留下原失败，不进行自动重试。

原 per-process 限额保留：父进程先为 CPU 60/190 秒，绑定原 child pidfd 后降为 60/65 秒；原 child CPU 180 秒、AS 512 MiB、墙钟 200 秒；父 AS 1 GiB、墙钟 260 秒；原 timeout 280 秒及 5 秒 kill-after。原 512 MiB 空闲盘预检、64 MiB raw、66 MiB ZIP、512 个原 ZIP 成员与全部逐文件限制均不降低或扩大。

## 原生服务的真实终态

新的服务是 Linux systemd 的 type=exec transient service，独占名称绑定 run_id 与 attempt 1。设置 RemainAfterExit=yes，以便在 main 退出后仍保留同一 InvocationID 的真实终态。

控制器必须在原服务存在并运行时取得实际 MainPID，打开该原 kernel task 的 pidfd，核 /proc fdinfo 与完整统一 cgroup 路径。它只等待这一 pidfd，然后回读同一 InvocationID 的 ExecMainPID、ExecMainCode、ExecMainStatus、Result。接受条件是正常退出 0，原 cgroup 已无活进程，随后原服务 stop 命令完成并再次确认原 cgroup 空或已在该有身份的 stop 后移除。权限错误、身份变化或观察缺失都不能解释成已停止。

服务另加明确的 aggregate guard：memory.max=2 GiB、memory.swap.max=0、pids.max=64、cpu.max=200000/100000，RuntimeMaxSec=280、TimeoutStopSec=5、KillMode=control-group、OOMPolicy=stop。该控制覆盖常规留在原 cgroup 的后代，包括原 native child 的新 session；不证明有特权的主机或恶意进程不能逃逸 cgroup。原源码中只针对 child 的 per-process/pidfd scope 声明保持原样。

只有 allowlist 的 Actions context 和必要 native process 环境写入原件，不转储环境变量集合、访问令牌或个人主机资料。sudo 只用于已审的 transient service 创建与原身份 stop，不改变主机安全策略，不清理共享缓存或安装新的数值依赖。

## 独立保存件读者

R1 读者将 R0 的本地 unified-exec receipt 检查换为真实 Actions/systemd 的 authority 检查。没有制造一个不存在的本地工具退出码。它独立解析实际 stdout、systemctl 原始文本、pidfd/cgroup 观察和原请求，再保留原读者的所有数值部分：

- 原数学 ZIP 与 8,633 个唯一连续 ordinal；
- 全部 17+17 片 intent/return、每次全部 owned buffer 与 redzone；
- 真实 coherent alias、packed extent/alias/Core 拒绝；
- 官方 250 文件与原 canonical Core、ELF/loader、两个 linker 原进程；
- 源码、完整环境和 compiler 的前后身份；
- 原 RESULT/CLOSED/FINAL 之间的完整关联。

读者仅做已保存字节检查，CPU 45/50 秒、墙钟 60 秒、外层 75 秒及 3 秒 kill-after，地址空间 768 MiB。它不 import 候选、参考或官方编译器。通过仍明确要求 job 外部的 GitHub 权威和原 artifact 下载复核。

## 工件保管与最终验收

无论成功或失败，都运行独立 custody collector。它首先复制原 CLOSED_RAW.zip，不重打包这件科学原始 ZIP。若原 ZIP 已完整闭合，不重复复制整个 raw 树；晚写的原 FAILURE 会单独保留。若原 ZIP 不完整，则原 partial ZIP 与已有 raw 普通文件均保留。预备、环境、controller、reader 的原 stdout/stderr/request/terminal 和固定源一起进入不可变 artifact。

collector 的 192 MiB 是外部保管包上限，覆盖失败时同时存在的 66 MiB partial ZIP、64 MiB raw 以及控制证据；它不是放宽数值程序的 64/66 MiB 原门。收集步骤有独立 20/25 秒 CPU、45 秒墙钟、512 MiB 地址空间；收集失败本身明确留存且不能被 upload 成功抵销。

上传使用固定 upload-artifact v4 commit，overwrite=false、if-no-files-found=error、compression-level=0、retention=14 days。上传成功后仍须外部取得原 GitHub run/job/attempt/source commit 及唯一 artifact 身份，下载完整 artifact，核 provider digest、外层 manifest 的全部字节与 namespace、内层原 ZIP SHA/CRC/全部成员，再核原 saved-reader 的完整输出。工作流全部必须步骤及原 job/run 必须 success。仅 FINAL、CLOSED、上传链接或 job 中自报 passed 都不能独自构成验收。

R1 使用 main 上的专属 push 路径和明确 commit 标记 [ACT-NATIVE-R1-ONCE]；run_attempt 必须为 1，没有 workflow_dispatch。任何后续结果发布写入不同目录，避免无意重复触发同一门。原件出现 UNKNOWN 或失败后，不改参数、不自动重跑。

## 资格的限度

若全部门最终通过，只能说明固定 hosted Python direct backend、实际新环境与完整有限 native 面板的一次实际资格。它不是 native-source/B3 固定点证明，不是通用任意概率算法正确性证明，不是 owner 接线或自动采用，也没有新增统计收益或完整 RSI 的主张。

systemd 的状态/资源语义来自官方 systemd.service、systemd.resource-control、systemctl 文档和 v255 systemctl-show.c；原始 GitHub 工件语义来自固定 actions/upload-artifact v4 README。上述平台能力仍须由该 job 的实际原观察满足，文档不能代替原运行回执。
