# 固定金融场：唯一执行与资源合同

## 状态和身份

本文件冻结的是执行包装，**没有启动金融构建或科学资格**。唯一请求标识为
`hcsn-ideal-hx-field-20261230-v1`。待根代理审阅本包装及清单后，才允许一次明确的 execute。
不自动重试、不新增候选、不重复旧 renewal 或训练面板。

科学源码固定在提交 `93bbb130433dc0a2579e82bfa99a7682cee342ec`。
此前 `6fb987e3ef0453c829dfa662b36dd944f262aea3` 保留为未执行历史，
其 CompiledField 别名缺口已修正；该旧版本禁止科学执行。
独立原式参考文件的 Git blob 固定为
`f419cf2f85327a3781c05b16cef234f6a1b33296`。
`EXECUTION_MANIFEST.json` 保存所有实际源的字节数和 SHA256；
清单自身摘要由发布回读给出并作为 builder / runner 的必需参数。

运行依赖为 Linux、Python 标准库及已经安装的 **mpmath 1.3.0**。
版本不符就拒绝，不自动安装或下载替代依赖。
`build_payload.py` 仅构造明文源码 payload 并作 AST 检查；默认 payload 动作为 inspect。
inspect 仅核对源、依赖元数据和当前资源快照，不设置限制、不导入金融模块、不调用 oracle。
实际资格、源码身份和原始失败均由独立工作进程记录。

## 实际施加的两进程资源

明文 payload 在当前执行进程中加载 runner，runner 只启动一个清洁 Python worker；
不额外启动第三层包装进程。两者的所有现存线程在科学 gate 前被固定到同一个
可用逻辑 CPU，并逐线程回读 affinity。工作进程继承该 CPU，加载 mpmath 后再次检查。
固定科学源码不生成其他工作进程或改 affinity；不是仅设置 BLAS 环境变量就宣称单 CPU。

工作进程实际设置 `RLIMIT_AS=(768 MiB,768 MiB)`。
包装进程按进入时实际 `VmSize` 取：

```text
B = max(256 MiB, ceil(VmSize / 64 MiB) * 64 MiB + 64 MiB)
```

若 B 大于 4096 MiB，或继承的硬上限不足，科学前拒绝。先设置包装进程软上限 B；
fork/exec 独立 worker 后再将包装进程硬、软上限都固定为 B，
避免先锁死 256 MiB 导致 worker 无法获得已声明的 768 MiB。
worker 自身也将 768 MiB 锁成硬上限。

因此本请求两个活动进程的**地址空间上限之和是 B+768 MiB**，并实际施加。
只有 B=256 MiB 时合计才是 1 GiB；若宿主已加载 notebook 运行内核，则如实报告更大 B。
最大准入合计为 4864 MiB，即 4.75 GiB，不宣称这类情况下仍为 1 GiB。
RLIMIT_AS 不是预留物理内存；它也给这两个进程的驻留内存提供保守总上界。
宿主服务、平台控制器及非本请求进程不在此“两进程”声明中。
资源 profile 名称中的 work1g 是工作文件额度，**不是 RAM 限额**。

`RESOURCE_HANDSHAKE.json` 同时记录 parent/worker 的 PID、PGID、Linux start_ticks、
线程 CPU mask、VmSize/VmRSS/VmPeak、ru_maxrss 以及回读的软硬上限。
worker 只有收到该已落盘握手对应的唯一管道字节 G 后才导入资格模块。
mpmath 版本、round-to-nearest 模式、源码完整性在 gate 前核对；
worker 收到 G 后又核一次固定源。无静默放宽限制。

## 时限、失败与清理

科学程序保留原 `Budget(seconds=300)`。包装进程从发送 G 起等待最多 360 秒；
准备就绪另有 30 秒 gate 截止。360 秒不是在当前聊天工具内阻塞等待，
而是将来唯一远端请求内部对独立 worker 的硬外层等待。

worker 使用新 session，PGID=自己的 PID。只有 PID、PGID、start_ticks 与本请求
保存身份全部相同，包装器才向这个进程组发送 SIGTERM；3 秒后仍存活才发送 SIGKILL，
再等最多 10 秒回收。不使用 pkill，不按名称清理其它任务，不向已有未知 job 再提交。
PR_SET_PDEATHSIG=SIGTERM 以及父 PID 复核，使正常外部 owner 退出时不留下该 worker。

包装器捕获正常失败、科学拒绝和外层超时，保存原 stdout/stderr、部分科学文件、
精确源清单、执行参数、资源握手、worker 终态（若产生）和包装状态。
目录或归档路径已存在时拒绝重放/覆盖。
即使资格失败也尝试将全部原始文件打包，不删除失败记录。
`RAW_ARTIFACT_MANIFEST.json` 绑定每个被归档文件；
归档完成后另写 ZIP 字节数/SHA256。ZIP 超过 32 MiB 时保留文件并报告额度拒绝，
不截断原始结果凑齐额度。
SIGKILL、宿主消失或磁盘故障不能保证最终打包成功；此时只能保留实际存在的部分文件，
必须恢复已有请求身份，不能据此自动重跑科学。

正常平台请求总时限拟为 480 秒，覆盖准备、360 秒 worker 外限和有限清理/归档余量；
使用现有 `public-ml-600s-work1g-art32m-v1` 的上限。
平台 480 秒硬终止是最终兜底；不将其误记为包装器已经完整归档。
包装器不声称释放云端 lease；必须另外由正式 collect 结果确认 COLLECTED/released。

## 构建与执行入口

`build_payload.py --root <固定源码根> --manifest-sha256 <发布摘要> --output <新路径>`
默认生成 inspect。只有在本包装获准后，使用相同冻结清单，加
`--action execute --provider "HeptaRuntime Colab CPU"` 构建唯一科学 payload。

生成物是可直接审阅的 FILES 字典及普通 Python 包装，不压缩、编码或下载隐藏源码。
它逐字节物化并验证固定文件；已有不同文件、symlink 逃逸均拒绝。
runner 在 payload 当前进程执行，因此上述两进程内存模型与实际调用一致。

输出归档名固定为 `IDEAL_HX_FIELD_R4_V1.zip`。
科学入口为 `tools.hcsn.financial_feedback_field_20261230_r4.qualify`，
执行身份固定上述 request ID，source_commit 固定 93bbb 全 SHA。
成功必须同时满足 worker exit=0、RESULTS.accepted=true、两个身份完全一致、
worker 已退出且归档额度通过；任一不满足均保留拒绝。
仅 kernel/notebook 运行完成不等于数学资格通过。

## 平台选择与费用范围

优先普通 HeptaRuntime Colab/Kaggle CPU。只读 readiness 不是分配承诺；
应在根代理最终准入后重新获取当前就绪状态、协调一个空闲账号，再依次 plan/execute/collect。
不得抢占忙碌账号、提交同一未知任务的副本或以本地长时实验替代失败证据。

本轮只含原协议的一个全域金融场构建与固定资格，另有纯多项式表示负对照；
没有 Green 求解、逆 Laplace、新统计面板、参数训练或性能基准。
本资源合同自身不意味着金融全域精度已经通过；数值结果需来自这次真实有界执行。
