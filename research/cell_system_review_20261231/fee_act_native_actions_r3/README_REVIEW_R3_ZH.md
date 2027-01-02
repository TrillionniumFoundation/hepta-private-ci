# ACT 原生资格：Actions 终态身份修订 R3（执行前冻结）

## 当前状态与原失败

本目录是尚未派发的新 Actions R3 身份。原有限数学面板、Core、四份 native/环境控制源、全部数值读者检查与限额保留。本轮只修原 systemd 服务终态及 cgroup 观察的身份条件，并以新路径、schema、工作流和 commit marker 隔离一次独立资格。R3 的 probe、官方函数、native、保存件数值读者迄今均为 0。

原 Actions R2 的环境 probe 通过，native 原进程正常退出 0，完整报告 8,633 次返回：8,591 success、39 Core refusal、2 ABI extent、1 ABI alias、0 uncertain、0 unexpected。随后 controller 在 terminal identity 拒绝：systemd 已把 ControlGroup 属性清空，而原判据仍要求运行期的非空路径。原 terminal 的 Id、Description、InvocationID 与运行期一致，ExecMainPID 仍指向原 MainPID，实际 pidfd 已观察到退出；MainPID=0、active/exited、loaded、RemainAfterExit=yes、ExecMainCode=1、ExecMainStatus=0、Result=success。第二次 pre-stop 身份检查同样拒绝，因此没有发 stop 命令，保存件数值 reader 也没有进入。**R2 的 job/run 整体仍为 failure，资格不接受。**

原 R2 外层 artifact 为 26,980,930 字节，SHA256 85b32ae36a670fb85c826fc6e1392f813be87b06533ba4dab65a98bb6fb93044；123 个成员已完整 CRC、SHA 与 namespace 核对。内层原 CLOSED_RAW.zip 为 22,477,234 字节，SHA256 b7db32cbbb579bea0c5100790d2d9640cf26bf16718bcb2e2d71b17ba86d8066，355 个成员、354 个 payload 均完整校验。这些原件及原控制链已经私密持久保管。这里的完整保管不等于数值 reader 通过；也没有补造 R2 当时未记录的 held cgroup fd 或删除观察。

原本地 native R0 曾 terminal 0 并报告 8,633 次返回，但完整 raw 在持久保存前因执行器重置丢失；其 saved-reader=0，资格仍拒绝。原 Actions R1 只在环境 probe 的静态归档逐文件 32 MiB 门失败，native=0。新 R3 之前实际报告的 native 总成本为 17,266 次（R0 与 R2 各 8,633），不能因这两次总资格失败而抹去。

数学 R0 的 8,436 完整行及超时、额外进入成本和缺失 runtime-after 保留；数学 suffix R1 未执行，实际 suffix R2 只补 197 行后独立合并成原 8,633 行。本轮不重算数学参考、不重新拟合或生成样本。

## 最小终态修复

新 controller 在原服务实际运行、MainPID 与完整 cgroup membership 已核对时，额外持有原 cgroup 目录 fd。打开使用 O_DIRECTORY/O_NOFOLLOW/O_CLOEXEC，核 fd 与路径的 dev/inode/type、前后同一目录，以及内核 /proc/self/fd 读回的原完整路径。该 fd 留到终态观察和原身份 stop 的收尾之后。

运行期仍必须有原非空 ControlGroup。终态 ControlGroup 为空，仅在以下条件全部满足后才可能接受：

1. 原 MainPID 的 pidfd 已真实观察到退出；运行期 capture 完整存在。
2. Id、Description、InvocationID、原 ExecMainPID 全部保持；loaded、RemainAfterExit=yes、MainPID=0、active/exited、正常退出 0 且 Result=success。
3. 持有的原目录身份仍匹配，并独立证明原 cgroup 已空或已移除。若目录仍存在，则从原 held fd 相对打开 cgroup.events，核普通文件、非链接、最多 4,096 字节、精确 EOF、无重复字段、populated=0，以及事件 fd/路径和目录前后身份。若路径不存在，则要求两次原路径 ENOENT，原 held dev/inode/type 保持，且内核 fd-link 在前后都精确为原路径加 “ (deleted)”；不依据普通文件系统的 st_nlink 假设解释 kernfs。

权限错误、未知状态、仍有进程、重命名、路径复用、链接、inode 变化、事件读取中变化均拒绝；缺失信息不能被当作 group gone。真实 cgroup 生命周期仍须由新 job 的原观察满足。

原 stop 前再次读取 systemctl，核完整原 terminal 的十三个稳定字段，并再次观察同一持有目录。只有同一服务身份能进入 stop；新 InvocationID、foreign unit 或不明状态均不能被停止。stop 后仍核原 unit 的 inactive/MainPID=0、原允许的加载状态及相同或已清除 InvocationID，并再核原 cgroup 空或已移除。原 pidfd 与 held directory fd 都在收尾之后关闭。没有按复用的 PID、PGID 或未绑定的目录数字发信号。

独立保存件 reader 单独核这些原观察，不 import controller 来取得结论。它核原 capture、每次目录/事件证据、严格顺序的观察标签、pre-stop terminal 一致性和原 stop 回执。原数值验证后缀在八个纯操作字符串逆变换后逐字相同；完整 buffer、原返回、SHA、CRC、source/compiler/runtime、ELF 与 8,633 个 ordinal 检查没有缩减。

## 已完成的机械回归与限度

固定 49 项机械回归 actual exit 0，共 1,015 次检查；CPU 2.80202099 秒、墙钟 2.2485271530022146 秒。源码、原请求、原工具终态、所有 case records、RESULT 和 CLOSED 已完整持久保存。公开 RESULT 为 1,679 字节、SHA256 6e7ba94757da6e41d29f8cd95cd36e48c49fbdcd0d06ee3656ac6a7be957677d。

它实际读取两份原 R2 systemctl property 快照，抽取冻结 controller/reader 的指定函数，重现旧判据拒绝，再覆盖 empty terminal、present-empty、populated、运行期属性缺失、身份变化、路径复用/重命名/链接、事件不完整/重复/非法/超界、读取中变更，以及 reader 的对应拒绝。EPERM 是明确注入的错误；删除/重命名来自普通目录；reader 的内核 namespace 记录是明确的合同 fixture。两次 stop 是 mock 调用，实际 systemd 命令、真实 cgroup 生命周期试验、official import/function、native、候选算术、样本和拟合均为 0。这支持修复逻辑进入新执行，不能代替真实 cgroup 资格。

完整修复 patch 保留其预版本 R2 名称，用于关联实际回归。最终 R3 controller/reader 只有可逆的操作名称差异。公共版本协议是原私密机械协议的限定投影；原机器/路径/完整控制身份仍在私密原件内，不把投影叫作原协议字节。

## 完全保留的原生计算和限额

- Core：79,438 字节，SHA256 243e6b8e156c09d95667b3de11500d7ba73d576188a126145e80e0d069ceb174。
- 原合并数学 ZIP：951,996 字节，SHA256 06cbb97cfd985a7cfab9cac7dcb951d8abcf5c10cda5eebc97d1cdd3f9822215。
- native_child.py、run_native_once.py、probe_environment.py、native_common.py 相对原 R2 逐字相同。旧三源复用计数指相对本地 R0；这里四源相同指相对 Actions R2。
- 固定 TrillionniumFoundation/Hepta@dc7c2d68440cc030426054e19665b6f20a85290a 的 250 个 hosted-Python direct backend 文件，共 3,820,564 字节；每份 Git blob、SHA256、长度及完整 namespace 仍逐一核。不是 B3/native-source 固定点资格。
- 原 stdlib 初始 inventory 与冻结 audit 都保留完整流式读取：192 MiB 总额、4,096 文件、至多 1 MiB 块、非链接普通文件、fd/path stat 前后身份与精确 EOF。此前完整 16 项文件回归仍按原身份保留，本轮不再改环境算法。
- 唯一计划 assemble 1、verify 5、emit 2、compile 1、build 0、GNU ld 进程 2；native 8,633。原面板仍为 8,525 个保存概率/费用对、3 个真实 forecast 八字节各配五费得到 15 项、51 个数值边界、39 个 Core 拒绝及 3 个 ABI 项。
- ABI 共同 extent=97；正向 source/output/work=32/96/0，空 loan 有真实 backing，32 字节两侧 redzone，alias 共享同一 104 字节 allocation。成功 word K∈[1024,130048]，动作 z=(K−65536)/65536。
- 父 CPU 先 60/190 秒，绑定原 child pidfd 后降为 60/65；child CPU 180 秒、AS 512 MiB、墙钟 200 秒；父 AS 1 GiB、墙钟 260 秒；timeout 280 秒与 5 秒 kill-after。原 512 MiB 空闲盘预检、64 MiB raw、66 MiB ZIP、512 原成员及全部逐文件限制不变。
- 原服务 MemoryMax=2 GiB、MemorySwapMax=0、TasksMax=64、CPUQuota=200%、100ms period、RuntimeMaxSec=280、TimeoutStopSec=5、KillMode=control-group、OOMPolicy=stop。控制层 CPU 45/50 秒、墙钟 410 秒；不证明有特权的主机无法逃逸 cgroup。
- 原 reader CPU 45/50 秒、墙钟 60 秒、外层 75 秒加 3 秒 cleanup、AS 768 MiB；collector CPU 20/25 秒、墙钟 45 秒、AS 512 MiB、外部保管总额 192 MiB/4,096 文件。collector 总额不是放宽数值门。

## 单次执行与原始工件验收

新专属 main push 路径及 [ACT-NATIVE-R3-ONCE] 标记形成新操作；run_attempt 必须为 1，无 workflow_dispatch、自动重试或失败后重新启动同一身份。任何后继结果发布写其他目录。固定 Python 3.12.16 及实际完整 binary/stdlib/loaded/maps/linker/affinity 在原 job 内 probe 后冻结；生成协议只能填观察身份与路径，不能修改算法、样本、限额或接受条件。

无论结果如何，collector 优先保留原 CLOSED_RAW.zip 字节；完整原 ZIP 不重包，partial 与迟到 FAILURE 保留。原 stdout/stderr、请求、环境、控制、reader、固定源与 manifest 同入不可变 artifact。固定 upload-artifact v4、overwrite=false、完整元数据也计入 192 MiB/4,096 限额。

接受要求新原生服务、controller、保存件 reader、collector、上传与原 job/run 全部成功，且外部权威的 source commit、run/attempt、唯一 artifact 对齐。完整外层 archive digest/CRC/manifest、内层原 ZIP SHA/CRC/所有成员，以及原 reader RESULT/CLOSED/真实退出都要读回。FINAL、CLOSED、artifact 链接或自报 passed 不能单独构成资格。

这里不宣称通用任意概率正确性、owner 采用、真实业务收益或完整 RSI。R2 的 actual native 正常返回与 controller failure 并列保留；新 R3 若通过，仍只能记为这个固定面板的新一次 hosted-direct native 资格。
