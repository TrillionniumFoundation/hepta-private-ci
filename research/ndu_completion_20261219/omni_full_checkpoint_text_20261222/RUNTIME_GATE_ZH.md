# 完整权重推理：新运行环境与初始化合同

状态 SOURCE ONLY；本组仅定义新作业的元数据/依赖初始化门，没有执行安装、Torch、模型、网络下载或资格。本合同不修改旧零权重 Q、旧 UNKNOWN 请求或其较窄审计 hook。

## 1. 来源闭包与版本

正式目录恰含 12 个预声明 source 和一份 SOURCE_FREEZE；输入目录恰含 30 个普通文件，不含 checkpoint 张量。26 项沿旧冻结输入原字节，另 4 项为旧纯标准库 bootstrap 辅助源。首次科学 import 前与结束后逐项核 SHA/字节及完整成员集合，拒绝链接、额外模块及控制 sidecar。正式 publication 的实际 Git 内容回读收据还须由启动器核验。

解释器固定 CPython 3.13.18，实际 6,536,120 B / SHA256 `dc9c6efba6e3583b8a2570140928b5278d8d39858dfcfe3792ca39daba7e045f`；使用 `-I -B`、禁止 `-O`，固定 Linux x86_64。保留 provider site 包路径以使用该实际 GPU 运行库，不把此门称为全部标准库和本机共享库都已冻结。

复用原七个锁定 wheel 的 URL、大小、SHA、RECORD 和依赖/API 字节门，安装到新私有 target。全部真实 required imports、TorchAudio compliance/kaldi 调用与 FunASR 所需模块须通过；缺依赖不能用 registry 或版本字符串替代。FunASR 非本路径的全发行版健康不作保证。GPU 条件、全 meta 键/形状、真实 frontend 与设备门由 worker 补齐，不能依据已有小 NF4 核通过而省略。

## 2. 正常初始化的明确只读子进程

在新任务实际 import 前，只读保存 ctypes.util、subprocess、三个 Torch 入口和 cuda/pathfinder 完整有限 Python 源集合；每件至多 256 KiB、总计至多 2 MiB。记录当场字节与结束时一致性，不能把这些新观测说成已恢复旧 UNKNOWN 的原环境。

仅 dependencies 阶段允许两个准确调用形式：`/sbin/ldconfig -p`（cwd=None，env 恰为 LC_ALL=C、LANG=C）至多 8 次；`ffmpeg -version`（cwd/env=None）至多 1 次。8 是事前工程上限，不是预先声称实际会执行 8 次。两入口先解析并核普通文件、root 所有且不可被 group/other 写；记录真实二进制 SHA，逐次重核入口/字节；ld.so.cache 首末 SHA 相同。此处没有运行 ldconfig 更新、ffmpeg 编解码或 shell。

真实上游负责这些直接子进程的等待；外层冻结 Owner 仍回收本受管进程组，并以实际 wait、终态与最终 ECHILD 判断闭合。任何审计 hook 拒绝永久锁存，即使依赖包捕获异常后继续，整次执行也不能通过。普通 ctypes 动态库加载仍被允许以执行真正的 ABI 检查，不能把 Python 审计 hook 宣称为 OS/native syscall 沙箱。

R2 最小增量：R1 已实际保存失败。CPython 3.13 的合法 `Popen(['/sbin/ldconfig','-p'])` 随后产生 `os.posix_spawn` 审计事件，R1 错把后者当作额外未声明操作。R2 只为刚通过原 Popen 检查的绝对 executable、argv 和显式 env 保存一次性许可；同一 Python Thread 对象的下一个审计事件必须恰为对应 spawn，三个参数逐项相等，仍仅在 dependencies 阶段。先消费再核验，错误、重复、无 Popen、别的线程、相对/不同路径、参数或环境不符均拒绝。任何中间审计事件或 phase 转移使许可失效；fork 路径的残留许可不延续至后续审计事件。相对 `ffmpeg` 原 Popen 不授予绝对 spawn 许可，原参数/次数上限不变，`os.posix_spawnp` 继续拒绝。
该对应记录不额外计一次 process_attempt，不放宽任意 spawn，也不关闭 Python 审计或修改 Torch/CPython。Thread 对象作为键并保留引用，避免仅按可能复用的整数线程号授权。日志失败仍永久失败；R1 的完整原件、真实0前向、停止和released回执均保留。另附15个纯审计事件序列回归；它们不启动子进程、不调用Torch，不替代下一次真实3.13依赖初始化和模型闭环。

## 3. 网络、资源与可观测范围

固定 HTTPS 下载是已审 HTTP 调用路径的合同：仅 load 阶段、逐跳验证 TLS/域、四原完整 GET、无 Range/重试。审计 hook 在该阶段限制 DNS 为官方 HF 域与 443，但 socket.connect 本身不核目的 IP/端口；原生网络 syscall 也不被此 Python hook 完整隔离，不宣称它是网络沙箱。HTTP 交付给 reader 的 body 字节单列；失败底层部分 read/redirect 的全部线速流量没有完整计数，不能填 0。

RLIMIT_FSIZE 的 soft/hard 必须原样均为 134,217,728 B，禁止进程修改。检查 MemAvailable；当前 cgroup v2 路径可安全定位时，同时检查该组及可见祖先的 memory.max/current，并取较小可用量。已保存普通 Colab 环境曾返回 `/../../jupyter-children`；若当前也不能在 mount 内解析，明确记录 current_scope_unresolved，不越界遍历、不假称得到隐藏 cgroup 内存保证。此时仅使用真实 MemAvailable 观测，未见的 provider 限制/OOM仍是可能的保留失败。

CPU 当前和进程峰值、CUDA allocated/reserved/peak 将在安装/生成各边界观测；这些失败门不是抢在单次分配前的硬内存隔离。逐阶段 deadline 与同一受管进程的完整退出另由执行合同覆盖。

## 4. 后继门

本组只交付 source/input closure、环境观测与初始化 policy。worker/launcher、日志预算、真实完整 READY、固定原 generate 签名绑定以及正式 plan/submit/release 生命周期尚须独立审阅、冻结与预发布；没有通过这些门前不得开始权重 GET 或模型执行。
