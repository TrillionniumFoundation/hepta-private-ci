# v3 真实提取回执与云冻结链独立核对

## 结论

已独立核对本次真实 terminal 的 61,947 字节与完整 SHA256，逐条检查 211 个 stage 的名称、顺序、状态和时长。回执记录 2 次完整母模型加载、98 次完整前向，attempt 与 completed 计数一致，全部 stage 均为 COMPLETED。v3 提取器与最新 freezer / input_contract / runner 之间未发现静态字段阻断。

这是“真实完成回执已验，三份 NPZ 内容待验”的阶段结论。未读取尚在传输的 NPZ，未执行新的模型、求解器或科学测试，也未修改根流程源码。terminal 的身份是 `3c270700a5d33253a0e73667903158cec51cea0d390ab69e3d238dc71faf356d`；提取器身份是 `730b1aeedcb3467e3c6528e8ce0b8edd28c80fd0aaf6de23b8cb24bac3d74e28`。

## 真实计数与成本

| 项目 | 回执值 | 独立核对 |
| --- | ---: | --- |
| 母模型加载 attempts / completed | 2 / 2 | 一致 |
| 完整前向 attempts / completed | 98 / 98 | 一致 |
| original loader 全快照检查 | 2 | 与两次加载一致 |
| stage 总数 | 211 | 源码预期的完整有序列表逐项匹配 |
| 完整前向 stage / encode stage | 98 / 98 | 两父分别 32 训练、16 保护、1 开发 |
| 入口至 terminal 墙钟 | 287.849077312 秒 | 小于 900 秒原合同 |
| 进程 CPU | 257.059216 秒 | 小于 900 秒原合同 |
| 峰值 RSS | 2,413,645,824 字节 | 小于 8 GiB 原门槛 |

所有阶段时长有限且非负，无重复名称；stage 墙钟合计 287.462091921 秒、CPU 合计 256.642805466 秒，均小于对应进程总额。总墙钟不包含父启动器解释器启动耗时；本报告不将其称为完整端到端训练成本。

环境为 Python 3.12.3，Torch 2.13.0+cpu、NumPy 2.4.1、Laya 0.3.28、Transformers 5.20.2、Tokenizers 0.23.1、Safetensors 0.8.0，均与冻结版本相同。单计算线程、单 interop 线程；grad、CUDA 初始化、CUDA/HIP build 均未开启。回执记录原 8 GiB cgroup / 地址空间门、单核 affinity / quota、nice 15，实际可用内存超过 8 GiB。这里核查的是回执内容；未重新远程读取进程或 admission 文件。

## v3 字段和两个父版本

新增 scorer1_base_preactivation 来自 scorer.1.base 的完整 Linear 输出 hook，随后取 0..3 行；不是另做四行切片 GEMM。scorer1_preactivation 来自完整父 adapter 作用后的 scorer.1 输出，两者分别保留。

| 字段后缀 | 三组形状中的 N | dtype | 当前契约 |
| --- | --- | --- | --- |
| scorer1_input | (N, 7, 768) | float32 | 强制 |
| scorer1_preactivation | (N, 7, 4) | float32 | 强制 |
| scorer1_base_preactivation | (N, 7, 4) | float32 | 强制 |
| features，即 scorer.3 输入 | (N, 7, 768) | float32 | 强制 |
| logits / action_logits | (N, 7) / (N, 2) | float32 | 强制 |

N 依次为 32、16、1。terminal 的全部相关数组声明已核验；实际数组字节需等 NPZ 完整到达。两个特征文件各声明 53 个数组，head 文件声明 30 个数组。

freezer 使用本次冻结的 input_contract 验证新增字段，并把相同 validator 嵌入六模块 bootstrap；protocol 记录六模块 SHA，runner 在使用输入前复核。解析来自同一份已核 SHA 的 BytesIO。两个父 binding 与各自候选、adapter、base、输入、source、extractor、admission 身份逐值绑定；head bundle 另绑定两父。原 4 张量和 6 张量 mask 分开检查，输出保留各自 mask。

32 条 construction 标签只进入训练构造和训练指标；保护、开发禁止 label/target 数组和额外原始标签字段。1 条 development 仍为历史暴露输入，独立 heldout 数量为 0。nonlinear_first_layer 没有嵌入这批六模块，不能把本次结果称为已完成第一层非线性编辑。

## 完成门和大小合同

freezer 只接受 COMPLETED_FULL_BASELINE_FEATURE_EXTRACTION，并要求 attempts/completed、全部 stage、无生产修改、无 optimizer、无开发标签读取、无独立评价、无 CUDA 初始化等字段一致。metadata-only、RUNNING、FAILED 均不接受。terminal 原始 SHA 进入 feature_extraction_identity，两父 canonical binding SHA 分别进入 protocol。

| 限制 | 作用 |
| --- | --- |
| 每私有输入 4 MiB；总输入 8 MiB | 三 NPZ 加实际生成的 protocol 逐个、合计检查 |
| extractor 三 NPZ 总额先预留 256 KiB | 供 terminal 使用；freezer 仍重新核实际 protocol 总额 |
| NPZ 解压后每文件 32 MiB | 解析内存防护，不扩大运输预算 |
| ZIP_STORED 包 9 MiB | 按实际四输入加 manifest 计算 |
| source 262,144 B；manifest 131,072 B | 代码和身份文件限制 |
| 云科学子进程 FSIZE 每文件 4 MiB | RESULT 与 PROPOSALS 各自仍受限 |
| 云输出工件总额 96 MiB | 不扩大 4 MiB 单文件或 8 MiB 输入门 |
| 云 stdout/stderr 8 MiB | 与私有输入用途不同 |
| collect 默认 64 MiB | 收集预算，不是科学运行上限 |

本次 terminal 声明三 NPZ 分别为 2,209,173、2,209,187、506,815 字节，合计 4,925,175 字节；加 terminal 为 4,987,122 字节。声明值通过原限制，但本报告未将声明当作实际 payload SHA 校验。生成 protocol 后仍需再次核总量。

runner 输出小 adapter 因子与有限诊断；不会把完整 encoder 或特征写入输出。margin 返回的 delta、dual 在 JSON 报告前移除。源码没有预先检查 RESULT/PROPOSALS 的实际输出字节；正常 FSIZE 执行硬限制。bootstrap 可捕获失败后写 FAILED RESULT 与空 NPZ，但 SIGKILL、硬资源终止、磁盘故障仍需以正常 runtime 终态为准。

## 上云衔接和后续核验

实际用户工件名称应为 RESULT.json 与 PROPOSALS.npz。runbook 中 CANDIDATE.safetensors / FORWARD_CHECKS.json 是模板，不能直接用作本次 artifact 列表；自动 attestation 由 runtime 添加。

margin_edit 还依赖 scipy.optimize，缺失必须显式失败，不能静默换算法。建议最终 RESULT 同时记录 SciPy 版本，当前源码只记录 Torch/NumPy。成功 RESULT 当前没有明确的正向 status 字段；后续独立审查需同时核进程终态、两父 parent_results、每个方法接受门和产物 SHA，不能仅把“没有 FAILED”当作成功。

等三 NPZ 完整到齐后，再核 bytes/SHA、数组内容与 terminal 清单、32/16/1 输入绑定、两种 scorer1 preactivation 的内容一致性和两父独立身份。下一步无需重复 encoder。此时仍不能宣称独立泛化、生产采用或所有研究 blocker 已闭合。
