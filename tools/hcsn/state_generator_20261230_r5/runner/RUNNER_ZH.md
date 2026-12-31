# 固定 CTMC 面板：单次执行包装与生命周期

科学源固定 `91a95f434195d249c56f75e8a0da54df0572452d`。本次只修执行包装，不修改科学源、参考、网格、Poisson 截断、36 个点比较或任何验收门槛。发布和 AST 打包不等于科学执行；根代理对这一包装再次静审并放行后才能提交唯一请求。

## 1. 精确源与一次启动

`build_payload.py` 仅用标准库核对 10 个固定源文件及两个包装组件的 SHA256，AST 解析后生成不超过 256 KiB 的明文 Python 载荷。它不导入 NumPy、科学模型或参考原语。准备收据保存源码长度、所有 SHA、实际准备成本以及 0 次 provider plan/execute。

载荷在 JSON 解码与源物化前记录单调时钟。固定输出目录、外层 ZIP 或最终收据只要已存在就拒绝重跑。控制器检查源码和科学 manifest 后仅调用一次 Popen；不启动替代子进程。创建子进程前挂载 attempt，Popen 返回与子进程身份另记；如果信号发生在返回竞态中，则保留 unknown_popen_return，不把未拿到对象解释成确定未启动。

## 2. 父子资源，均在科学模块导入前准入

父地址空间预算为

\[
B=\max\{256\,\mathrm{MiB},
\lceil\mathrm{VmSize}/(64\,\mathrm{MiB})\rceil\,64\,\mathrm{MiB}
 +64\,\mathrm{MiB}\},
\qquad B\le4\,\mathrm{GiB}.
\]

`VmSize` 来自父进程实际 /proc 读数。超出 4 GiB 即拒绝。父先设置 AS 软限额 B；只在 fork 前暂留继承的硬限额，使 child 能设置自己的 1 GiB。child 阻塞等待一次性管道许可期间，父将自己的 AS 软硬均收紧到 B。父的 RLIMIT_CPU 为准入前已用 CPU 秒数向上取整后分别加 60 / 65 秒；child 为 185 / 190 秒。父 CPU 硬限额同样在 fork 后收紧；不提高继承的硬限制。

child 的 RLIMIT_AS 软硬均为 1 GiB。父与 child 的 RLIMIT_FSIZE 软硬均为 64 MiB，适用于每一个文件；最终外层归档另有 32 MiB profile 门。父子所有已存在的线程均设到同一个实际获准逻辑 CPU，四个常见数值线程环境变量设为 1。科学模块结束后再次读取实际限制、所有线程亲和性、舍入模式及 NumPy 版本。

因此声明的父子地址空间上限是 **B + 1 GiB**，绝不是合计 1 GiB。实际 cgroup / provider 限额另由派发收据记录，可能更紧。保存的两个 RSS 历史峰值之和只是保守的历史峰值和，不是同时刻实测峰值。

child 首先检查 Linux、父 PID 及 /proc start_ticks，安装 `PR_SET_PDEATHSIG(SIGKILL)`，用 `PR_GET_PDEATHSIG` 读回，并在安装后重查父 PID / start_ticks 以处理设置竞态。随后设置并读回自身资源、glibc FE_TONEAREST、二进制64参数及 NumPy 2.3.5 发行信息；到这一步还没有导入 NumPy 或科学模块。

child 发布 ready_before_gate 后阻塞。父核对 child 身份与实际限制，保存自己的硬限制和 B + 1 GiB 的 RESOURCE_HANDSHAKE，再只写一次许可字节。child 重查活父身份、PDEATHSIG 及该握手后才导入科学模块。父死亡会使独立 child session 收到 SIGKILL；这保证终止，不保证来不及落盘的 RAM 结果可恢复。

## 3. 取消、超时与回收

父对 SIGTERM、SIGXCPU、SIGXFSZ 和 SIGALRM 设置处理器，记录信号并进入已有 finally。finally 关闭许可管道，只对已识别的 owned child process group 发送终止信号并 wait 回收。若信号发生在 Popen 返回后、身份记录前，则只在 /proc 证明仍是当前父的直接子进程、且 PGID 等于 child PID 时补记身份；不会杀其他 owner 的进程。清理期间重复信号只记录，不打断 kill/reap。

整体 240 秒截止从载荷最早时钟开始，覆盖源准备、child、证据读取、压缩和哈希。ITIMER_REAL 提供整个包装的截止；各阶段及分块哈希还主动检查同一时钟。child 的软截止为 min(child 开始 + 225 秒，整体截止 − 15 秒)，然后对自己的进程组 TERM；仍不结束则 KILL 并回收。不再启动第二个 child。

一旦到整体截止，科学或归档不会作为通过结果继续；最多只做有界的强制回收（一次最长 10 秒 wait）及最小失败收据写入。这段失败清理可能越过 240 秒，必须如实记为超时失败，不是预算内成功。实际外层 supervisor 的更宽清理限额及耗时由派发记录另列。归档被信号、CPU、单文件限额或整体时间中断，只保存失败信息和现有原件，不重新压缩补考。

## 4. 三层结果口径

控制器同时检查科学 RESULTS、科学最终 EXECUTION_RECEIPT 及自己的最终 CTMC_CLOUD_RECEIPT。它核对原始 ZIP 身份、188 / 380 维、6 模型 / 12 例 / 36 点、24 个共享权重表、精确计数、39 行已存参考以及 0 新金融 / Gaussian / 参考 / 路径 / LP / 优化调用。exit 0 不代表科学门通过。任何未知、取消、资源、超时或归档失败都不能使最终 acceptance 为 true。

科学 journal 的阶段事件会 flush/fsync；PROGRESS 以临时文件替换。完整数组在正常或受控异常的 finally 归档前可能仍只在 RAM。OS 强杀时只报告已有原件；未落盘数组、许可写入竞态中尚未确认的进度及失败运行的未上报成本保持未知。

云优先采用 fresh inventory 和正式 plan；其他 owner 的未知账户隔离。任何 unknown 仅恢复原 request。provider 由真实派发环境显式标记，默认 unspecified CPU，不猜测 Colab 或 ROG。正常 collect 后还需外部权威状态确认回收，包装中的 child 已回收不代替 provider 资源释放。

## 5. 准备历史

原包装提交 `5faedd51aaed28471967f7379a8ce6629537a97f` 及其 v1 / v2 AST 准备记录保留。v2 的 104430 字节载荷 SHA256 为 `08bc2f81491b0dfb6d0150c51d7c668886130ef072b5495d47899ccfe877c513`；它没有科学派发。当前修订只补父亡清理、父进程硬限制、单文件限制和整体截止；新的 AST 准备身份单独记录，不冒充旧字节。

## 6. 未知创建结果的收据修正

若 Popen 的返回状态为 unknown_popen_return 且控制器没有拿到 child 对象，child_termination_confirmed 必须为 false。只有从未进入创建尝试，才可另记 child_launch_confirmed_absent；拿到 child 对象则必须实际 poll / wait 得到终态才能确认回收。未知分支不重新派发，也不获准进行归档为成功的后续工作。该修订仅修收据判断，科学源及数值门不变。
