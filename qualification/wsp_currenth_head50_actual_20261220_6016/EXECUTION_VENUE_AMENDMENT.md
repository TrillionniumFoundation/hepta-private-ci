# 固定 50 个状态：当前 executor 有限 head 读回执行地点修订

## 修订范围

原科学 key 仍是 `wsp601614-currenth-head50-colab-20261220-v1`，原科学协议仍为 6070 B、SHA256 `f94051d2d85b0fa5e847c2f473653e6f24367e58e3f3c9bbeb9fd33438abf8cd`。名称中的 colab 是已冻结身份，不代表本次物理执行地。本封套的物理执行地点明确为当前 ChatGPT workspace executor，不是 ROG，也不是 Colab。独立封套 request key 为 `wsp601614-currenth-head50-executor-local-20261220-v1`。

14 个原始输入、worker、数值 profile helper、50 个状态顺序、原标量 sigmoid/两条终值运算、所有科学预算均保持逐字不变。全部 14 文件共 1,373,051 B，原始每文件身份完整附于 EXECUTION_VENUE_PROTOCOL.json。原科学 worker 的内部预算仍为 39 CPU 秒 / 49 wall 秒；不执行新 H、tanh、represent、完整 Actor、DP、反传、优化器、world、新标签、权重候选、LP、rank、λ 运算或证书回放。

本次仅准备封套源码、静态 AST 校验及身份记录。没有导入科学源码，没有 NumPy / model 执行，没有安装过滤器或开展守卫功能试验。执行必须由 root 在完整读源码和协议后准入唯一 argv。

## 使用当前 executor 的具体原因

用户优先 Colab/Kaggle。先前标准 v14 Colab 的 singleunit 与独立 joint 请求均已实际到达 private_stage_dispatch_intent，随后出现 ConnectionError，原 SDK 源的顺序表明错误发生于科学 wrapper 前。标准 ledger 仍为 unknown / RECONCILIATION_REQUIRED；这些旧任务继续隔离，本修订不重投、不改 key、不修改 ledger。

2026-12-20 15:00:48 UTC 的正常 Kaggle evaluate 对三个账号返回 ready=false / HTTP_ERROR。这只是该次探测未成功，不意味着账号凭据无效。固定 50-head 任务此前从未发生科学分派，root 因两个优先 provider 的具体阻塞准许准备独立的当前 executor 有限 fallback。

原 ROG 上 14 文件正常传输已完成并保留，但其已检查 Python 环境缺少完整所需依赖。root 现已在当前 executor 找到既有完整环境，故不继续广泛搜索、不安装依赖。所用 Python 的请求路径、实际解析路径、完整 ELF 字节数及 SHA 由封套固定。

## 执行边界

唯一 supervisor 创建新的独立执行目录，exist_ok=False；已存在则失败。它只启动一个科学 child，创建 supervisor claim 并绑定 child 的父 PID 和协议 SHA。child 只能 create-once 写入自己的 claim。无重试循环、第二候选或隐含降级。

科学 child 在导入原 worker 前固定：

| 项目 | 固定限制 |
| --- | --- |
| CPU soft / hard | 45 / 46 秒 |
| 由父进程监控的 wall | 60 秒，超时 SIGKILL 当前唯一进程组 |
| AS | 1 GiB |
| FSIZE | 每文件 4 MiB |
| NOFILE | 64 |
| CORE | 0 |
| CPU affinity | 当前许可中的 CPU 0，且仅一个 |
| nice | 15 |
| BLAS/OpenMP 环境 | 六个线程变量均为 1 |
| 原科学内部预算 | 39 CPU 秒 / 49 wall 秒 |
| 完整输出总上限 | 8 MiB，单文件 4 MiB |

这不是 cgroup 或跨请求聚合配额。科学 child 的 CPU 硬限与单 CPU affinity 保持原 v14 合同；父 supervisor 是额外的低成本 stdlib 管理进程，其 CPU / wall 和 child RUSAGE_CHILDREN 分开记录。父进程等待最多 60 秒，超时后只做最多 5 秒终止回收；不会继续科学工作。

科学导入前加载已逐 SHA 绑定的 libseccomp，并验证 no_new_privs 和 seccomp filter 状态。明确拒绝 fork/vfork/clone/clone3/execve/execveat、socket 与 send/recv/connect/bind/listen 等网络 syscall、io_uring。拒绝 clone 也禁止额外原生线程。Python audit hook 另拒绝 subprocess/os spawn/exec、socket 及列明的云 SDK import。child 起始检查实际 /proc/self/task 数为 1，结束保存实际线程数。

这些守卫针对已全文审阅并冻结的科学源码，未宣称通用对抗性沙箱。Python 解释器和标准库初始化发生在科学 worker 导入前；科学工作必须在所有守卫成功后才可开始。任一 guard 不满足即保留失败，不取消 guard、不增加资源、不换平台重跑。

## threadpoolctl 的透明集成

既有 threadpoolctl 的 _get_libc 在正常 cache 为空时使用 ctypes.util.find_library("c")，后者可能启动 ldconfig，违反无额外 child 合同。原 worker/profile 本身保持不变。

封套仅在原 worker 前导入已完整 SHA 绑定的既有 threadpoolctl，并将其正常 _system_libraries["libc"] cache 设置为 ctypes.CDLL("libc.so.6", mode=RTLD_NOLOAD) 返回的实际已加载 libc 句柄。封套验证 dl_iterate_phdr 存在、_get_libc 返回该同一句柄、NumPy 尚未导入。没有伪造 threadpool_info 返回值，没有改写 num_threads 函数或检查代码，没有预先 import NumPy。

原 profile 的真实 threadpool_info 仍在科学前后调用并要求实际 num_threads 全为 1。实际数值库、libm/libc/libpython、Python 可执行文件、NumPy core 和 BLAS image 仍由原 profile 读回 SHA、fenv=FE_TONEAREST、数组布局等。封套单独记录这一步 inventory cache 初始化及完整依赖身份，供 root 明确审阅。

## 输出与资格边界

原 worker 只计算预定 50 次四输出 row head、50 次原 sigmoid、100 条原 terminal 表达式；保存全 OUT4/P/Q6 原字和状态映射、日志、profile。300 个原保存 Q 字比较与 50 次合法动作读回属于观测，不是训练或更换标签。

封套保存执行前守卫、child 调用/退出信息、全部原输出 SHA 与大小、输入/源/依赖执行前后身份，保留部分输出。成功需要正常 child exit 0、未超时、输入不变、原 worker finite-readback qualification 为真且固定计数完整。任何其他结果为部分或未合格，不自动重跑。

即便读回成功，也不能据此宣称历史运行环境等价、原 LP H 可替换、候选浮点误差界成立、全 2288 状态动作正确、root NDU 价值合格、模型质量改善或可部署。后续原 99 λ 在当前 H 与实际终值上的精确条件性回放是独立协议，未包括在本次执行中。
