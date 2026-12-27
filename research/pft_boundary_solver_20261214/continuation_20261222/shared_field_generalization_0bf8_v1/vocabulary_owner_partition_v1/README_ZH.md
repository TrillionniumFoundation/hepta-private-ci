# 缓存宽词表的常驻坐标 owner：三点功能与完整成本实验

登记日期：2026-12-22（America/New_York）。本目录承接 `../theory/VOCABULARY_OWNER_PARTITION_ZH.md` 的坐标分片推导。当前阶段是源码、协议与只读环境检查；只有父协调器冻结 Git commit、明确计时窗口并发出 GO 后才执行一次。

## 精确范围

沿用已冻结语言实验的 `FIT_INPUTS.npz` 与 `COEFFICIENTS.npz` 原件。矩阵为 50304×9，训练 64 行、保护 32 行。固定三个点为零矩阵、0.5 倍归档 `matrix__shared_mu_0.1`、该归档矩阵本身。μ=0.1、γ=1，训练与保护分别按任务等权。没有优化器、新候选、模型推理或测试集读取。

比较的是原优化目标的理想 F64 值：缓存的 F32 父 logits 先转 F64，再加 φBᵀ；不进行部署评估中的 F32 存储往返。固定保护分布来自完整父词表，KL 保留目标熵常数。

中央参考在完整词表上按 16 行计算。两个常驻子进程分别持有 [0,25152) 与 [25152,50304) 的词表坐标，每个点经全局逐行最大值、全局指数和两个 collective 得到全局 softmax 概率，然后计算本块的全局梯度。拼接两块覆盖全部 452,736 个坐标。每个点都完整核对梯度、96 行归一化量、训练 CE、保护 KL、正则与梯度平方范数。

训练 CE 由包含正确标签的 owner 记账，保护 KL 与正则按坐标求和。这些标量是同一全局目标的记账分量，不意味着各 shard 可以独立优化自己的分类损失。

## 资源与可比性

ROG 的现成 `/usr/bin/python3` / NumPy 2.3.5 可用，无需安装。只读检查发现 threadpoolctl 不存在，但已通过现有 OpenBLAS 0.3.32 的原生 getter 观察到配置 2 线程时实际为 2。运行时再次严格检查：中央 2 线程、两个 owner 各 1 线程，整个托管进程组 cgroup CPU 上限为 2 核。缺失实际 getter 或预算不符会在科学调用前失败。

这是一台物理主机上的两个独立常驻进程。协调器仍集中，不能用此结果声称真实多主机训练、无中央共识或网络加速。记录主机 boot/hostname 摘要、亲和性、cgroup 层级和负载；其他用户任务可能同时存在。中央先运行、分片后运行，不清缓存，不做额外预热，也不把单次结果当性能分布。

父协调器已经记录 Colab 正规申请的运行时归属阻断；现有 endpoint 属于其他任务。另一个账号的正规 plan 也要求既有运行时的明确绑定。只读 `diagnose-inputs --help` 只显示既有 request 诊断入口，不能推导新任务有权派发。这里按已授权退路使用 ROG 原缓存，不绕过 ownership gate。

## 成本如何计数

每点两次 collective 的原始 F64 向量为 6,144 字节，三点共 18,432 字节。为完整验证梯度，每点另外读回 3,621,888 字节，三点共 10,865,664 字节。两者分列，审计读回仍包含在完整运行成本内。JSON 中的标量和所有协议头算入实际 wire bytes；`numeric_payload_bytes` 仅指裸 F64 ndarray 字节。

初始化还要写入并装载两个词表 shard：父 logits、特征、固定保护 log-probability、全局权重、标签和归档 B 块。这部分是本地文件 I/O，不冒充实测网络负载。保存裸数组字节、文件字节以及分发、进程启动、内核、collective、审计读回、关闭和回收的成本。

`RESULTS.json` 保存各阶段单调时钟 wall 与 CPU；`LAUNCH_RECEIPT.json` 由外层标准库进程记录子解释器启动至退出回收的总时间，覆盖两个实验臂、验证和子进程产物写入。外层自己的最终收据/清单写入、H 调度和源码传入使用外部工具收据另列，不能把不同时钟域的单调时钟相减。子进程 CPU 由实际回收后的 RUSAGE_CHILDREN 计入；maxrss 不是可相加的同时峰值内存。

推导中的 2358 是特定数值传输约定的解析负载比，绝不能作为实际速度、吞吐或端到端收益倍数。

## 版本、故障与重复贡献

每个帧绑定 model_id、owner、probe 和精确阶段，包含原始数组的形状、dtype、字节数及 SHA256。model_id 又绑定冻结源码/协议、两个原始文件、各 shard、μ/γ、权重和三点列表。frame 使用本地二进制 pipe；没有通过 H 工具传二进制字符串。

每个完整帧使用同一个 30 秒绝对期限，头与主体不能各自重新计时。重复、过期、未知版本、错误阶段、非有限值、EOF 和超时都使本次试验失败。没有科学请求重发、owner 重启或自动补梯度。失败保留原始 stderr、部分字节计数、阶段与生命周期；只终止本次创建的进程。重新科学运行必须另冻协议并重新获得 GO。

## 文件与执行

- `field_core.py`：冻结输入验证、全词表中央目标、线程/cgroup 实测。
- `wire.py`：有界帧、绝对截止时间与实际 pipe 字节。
- `owner.py`：常驻词表 owner 和三个固定 probe 的阶段机。
- `run.py`：中央与两 owner 实验、全坐标比较、成本与完整数组产物。
- `launch.py`：外层生命周期测量、一次性启动 guard、总收据与归档清单。
- `PROTOCOL.json`：输入/源码摘要、顺序、容差、资源、成本及拒绝条件。
- `PREFLIGHT.json`：只读检查与 AST/compile 检查，科学评估次数为零。

冻结后由 H 托管进程以 CPUQuota=200%、MemoryMax=1 GiB、timeout=600 秒调用 `/usr/bin/python3 -B source/launch.py`，参数为：

```text
--inputs /home/qian-qi/.local/state/hepta-compute/jobs/70d5d60759d9173b9218f0fe3ebeb5653163df881d10ffe77eca6209a8f4f60a/outputs/artifacts/study_run_v2
--out /home/qian-qi/HeptaRuntimeTasks/pft-vocab-0bf8-20261222-v1/run_v1
--protocol-sha256 <冻结后实际 PROTOCOL.json 摘要>
--frozen-commit <冻结后的完整 40 位 commit>
```

源文件与协议的 SHA 在启动前检查，运行目标目录必须不存在，旁路一次性 launch guard 防止覆盖或重跑。完整输出包含中央和分片的全部三组梯度、归一化向量、每一帧的元数据与摘要、原始 owner 身份及退出码、源码快照和文件清单。主函数没有加载任何 held-out 观察文件。
