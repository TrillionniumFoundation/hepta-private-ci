# HIA、Runtime 与去中心化参数场执行接口审计（重新汇编）

日期：2026-12-20，America/New_York。本报告从本轮保留的固定源码读取、工具观察及补充固定 SHA 读取重新汇编，**不是重启前丢失报告的原字节恢复**。它覆盖 PFT 研究相关的执行和学习接口，不声称逐行审完全部仓库、全部分支或所有历史提交。早期仅列出各仓前 100 个分支的目录信息，也不作为全分支覆盖证明。

## 1. 结论与固定来源

HIA 有实际用途：承载明确语义、明确容量的小型数值内核、资源生命周期、有限机器算术、可重放候选和安装记录。已有 HIA Tensor 反向和 SGD 不能被抹去；另一方面，它们不能直接证明整套 Transformer、全部 AD、设备和分布式训练能力已经完成。语言本身也不能补出单个 input/output 对不足以确定的参数信息。

| 仓库 | 本次详细读取 SHA | 最后观察 SHA |
| --- | --- | --- |
| Hepta | e3ff51605c1bb3cdfce11f734d9b73096b1fa20b | e3ff51605c1bb3cdfce11f734d9b73096b1fa20b |
| hepta-runtime | 818d86257d05f859e81ceff25f2f86e8f78e9d4c | 818d86257d05f859e81ceff25f2f86e8f78e9d4c |
| Trillionnium-Chain | 59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88 | 59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88 |
| HeptaTorch | b865ba773ff84999e10c45f67ba4379729d0d0af | 650b5d358160b13691c97152302b580a3a8b93d3 |

HeptaTorch 在详细读取之后又出现两个提交；本报告的技术断言固定在表中详细读取 SHA，不把最后观察到的分支头等同于已重新审过的完整实现。各个源码 SHA 也不证明已安装 runtime 的版本。

## 2. HIA 与 HeptaTorch 的真实数值范围

[Hepta CURRENT](https://github.com/TrillionniumFoundation/Hepta/blob/e3ff51605c1bb3cdfce11f734d9b73096b1fa20b/docs/CURRENT.md) 记录 typed Core、effects/resources、x86-64 ELF 与明确选中的 selfhost 路径。四模块 v5 编译器保留 126 个原函数，另有 140 函数、10,296 operations 的规模样例；完整 backend owner 模块重建还有 16 模块、172 函数、12,058 operations 的独立记录。不能用旧单镜像 8,192 operations 限额否认这些模块化实测。普通 native 编码、源码准入、进程与存储 owner 仍有 Python/Rust 依赖，完整产品自承载及各设备安装/重启资格仍未闭合。

[固定 selfhost 支持表](https://github.com/TrillionniumFoundation/Hepta/blob/e3ff51605c1bb3cdfce11f734d9b73096b1fa20b/docs/HIA_SELFHOST_CORE_SUPPORT.json) 的 scalar types 是 u64、usize、u32、u8、u16、bool、i8、i16、i32、i64、isize、unit。这只限定该 Core 支持表；它不推出整个 HIA 生态没有浮点。

[HeptaTorch README](https://github.com/TrillionniumFoundation/HeptaTorch/blob/b865ba773ff84999e10c45f67ba4379729d0d0af/README.md) 公开默认为 **3844 / HTOPT067**，已有真实 HIA Tensor 算术、backward、梯度读回和 SGD 例子；F64 clone/view、nested view 和 complex scalar 分别对应自己的候选源码、镜像、容量和验证范围。复杂标量候选目前是 no-AD、rank 0–4 的有限域，不能把其结果转授给默认镜像。

[完整准入账本](https://github.com/TrillionniumFoundation/HeptaTorch/blob/b865ba773ff84999e10c45f67ba4379729d0d0af/compatibility/full-acceptance.json) 为 HOLD，whole_pytorch_rewrite_complete=false；17 个完整 gate 均仍为 OPEN 或 IN_PROGRESS。尤其：

| 范围 | 当前完整 gate | 对本研究的意义 |
| --- | --- | --- |
| 反向、前向、高阶 AD 与 transforms | IN_PROGRESS | 已有一阶有限实现，不等于通用 JVP/VJP/create_graph 完成 |
| 完整神经网络与优化器语义 | IN_PROGRESS | 参数、buffer、train/eval、优化器状态需要完整原模型验证 |
| accelerators | OPEN | 不能宣称已取得 GPU/NPU Transformer 训练能力 |
| distributed | OPEN | 集合通信、失败恢复、DDP/FSDP/分布式状态仍需资格 |
| serialization、compiler-export、data-pipelines | OPEN | 全模型检查点、图与数据管线不是有限内核自动附带能力 |

因此适当的接入是先明确一个实际需要的 F64 求解或 F32 安装内核，再在指定 HIA image 上验证原矩阵、完整残差、容量、舍入和生命周期。当前 NumPy/SciPy 计算并不因被 Runtime 调度就变成 HIA 实现。

## 3. Runtime 已有接口与 case03 的具体容量差距

| 接口 | 已实现内容与上限 | 当前 case03 的差距 |
| --- | --- | --- |
| [weight_ridge.rs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/818d86257d05f859e81ceff25f2f86e8f78e9d4c/src/mcp/weight_ridge.rs) | Rust F64 proximal weighted ridge；rows≤2048、features≤64、outputs≤8；80,000,000 work units | H 的宽度128、可写输出28均超原 profile；整体路径 softmax 约束也不是 ridge 目标 |
| [weight_ridge_qr.rs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/818d86257d05f859e81ceff25f2f86e8f78e9d4c/src/mcp/weight_ridge_qr.rs) | centered augmented Givens QR 的未约束回退，保持原 lambda，不加 jitter | 可借鉴数值工程，不能冒充当前概率凸问题已由该接口实现 |
| [weight_artifact_cohort.rs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/818d86257d05f859e81ceff25f2f86e8f78e9d4c/src/mcp/weight_artifact_cohort.rs) | 最多32个tensor、总1024处元素编辑；完整不可变 artifact；逐成员旧字节、依赖和范数检查 | 128×28=3584处 F32 更新超上限，需另审容量 profile 或原 owner 安装路径 |
| [weight_forward.rs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/818d86257d05f859e81ceff25f2f86e8f78e9d4c/src/mcp/weight_forward.rs) | Rust 顺序F32线性；batch≤64、各维≤4096、weights≤1,048,576、MAC≤16,777,216、输出值≤16,384 | 完整 head 为50304×128=6,438,912值，输出维度与weights同时超上限；也没有Transformer图语义 |

cohort 明确保留 inference-only 或新 stateless SGD/PGD 合同，optimizer_state_migrated=false、incumbent_pointer_modified=false、production_eligible=false。把 3584 处切成多个现有请求不自动得到原子安装语义。完整 head、优化器和 buffer 的 owner 回读/恢复必须另有明确合同。

本轮实际暴露的工具列表有 weight_artifact_patch、weight_artifact_restore、weight_linear_forward；源码中存在 ridge/cohort 文件，不代表此次安装的同名工具已经暴露和可调用。

## 4. 去中心化执行的可接入位置

参数列分片可以让节点持有本地特征列及原父模型分片，返回经固定版本绑定的充分统计，再由已审过的全局方程形成一致更新。各节点独立解自己的目标后直接平均，一般不等于全局受保护最小能量解；必须保留全局度量、保护约束、共享路径概率及重复样本的正确关系。加权 Gram 与原空间验证是可具体实现的接口方向，其数学成立域由单独证明文件限定。

需要闭合的工程条件有：

1. 每个贡献绑定原 checkpoint、目标、保护集、特征生成版本、分片范围、任务身份和真实执行记录。
2. 聚合协议明确使用同一全局方程；本地求解、全局求解和质量评价不能混为一次调用。
3. 候选包含完整 F32 安装规则与全部修改字值；原 owner 在采纳前检查完整版本依赖，拒绝则恢复全部状态。
4. 评价保留完整词表概率、真实模型前向、保护约束、样本外观察、无更新选项与多轮遗忘/干扰。
5. 成本包括隐藏特征产生、所有求解尝试、通信、装载、控制面、安装和评价。零网络反传不等于零梯度，也不等于端到端加速。

这套执行接口可以支持分散资源上的受约束候选研究；目前证据不能推出完整去中心化大模型训练及其收敛、质量和效率已完成。

## 5. Chain 学习材料的边界

[learning iteration join](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/docs/development/specs/pon/CELL_LEARNING_ITERATION_JOIN_V2.md) 和 [business readback](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/docs/development/CELL_LEARNING_BUSINESS_READBACK_V1.md) 是有界只读材料复核。其当前 reader 只接受 HEPLCP02；HEPLCP03/04 需要分别审阅的新格式支持，不能改标签后算成兼容。材料一致、不同 run identifier、selected descriptor 都不能独立证明完整模型已加载、下一任务受益或独立评价成立。

这些文件保留 full_learning_iteration_completed=false 和 HOLD_NO_GO。它们没有自动提供新的 scheduler、trainer 或模型采纳 owner；[RELEASE_READINESS](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/RELEASE_READINESS.md) 仍把真实多主机、当前 Hepta 集成、前瞻模型收益等列为未闭合。此报告只评价训练相关接口，不研究密码学攻击或安全难度。

## 6. 安装端与云入口实际观察

本轮 HIA describe 成功返回安装端 language catalog **hepta.hia.program.v8**，catalog SHA256 为 61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8，backend SHA256 为 929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe。随后独立 manifest read 返回 HIA_OBSERVATION_UNAVAILABLE；追随同一个原请求发现旧解释器路径失败、exit127。它不能被写成一次新 manifest 成功，也不证明所有安装服务都失效。源码 v9 的存在尚未等价为当前安装端已升级。

[cloud-compute 源码合同](https://github.com/TrillionniumFoundation/hepta-runtime/blob/818d86257d05f859e81ceff25f2f86e8f78e9d4c/tools/cloud-compute/README.md) 有真实 Colab/Kaggle manager，host_list 没有 cloud 别名并不意味着不能动态分配。本轮按用户优先级先走 Colab，正式 plan 返回 NO_READY_ACCOUNT / AUTH_KEYRING_LOCKED；随后三个 Colab 候选均不 ready/authenticated，三个 Kaggle 候选均 HTTP_ERROR。原 request 查询为 REQUEST_NOT_FOUND，因此本轮云 runtime 分配和云科学任务都是0。完整公开原始状态见 [CLOUD_ATTEMPT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bb8cc17f5357dfe7c0bb1457ce577a19c99602b9/research/pft_boundary_solver_20261214/continuation_20261220/path_probability_case03_array/colab/CLOUD_ATTEMPT.json)。

在这些证据之后采用的是另立任务目录、单CPU、固定预算的既有 operator 主机回退，并清楚记录 provider。它不是 Colab 成功，不能省略先前失败，也没有修改凭据或释放他人的共享资源。

源文件、容量、未闭合条件与公开观察另存 RUNTIME_HIA_EVIDENCE_RECOMPILED.json。没有账户名、凭据、私有 controller 路径、launch nonce 或主机配置。
