# NDU 输出组合研究：计算入口与 HIA 能力审计

审阅基线为 `8403ecd72bcc57559ac3b1a6cea24184d46dd1c1`。本轮读取实际运行服务的发现契约，并检查当前仓库的数值内核、主调方与源文件契约。以下状态不将文档、源码、已安装服务和完整产品执行混为一项。

## 1. 本轮云资源读数

用户时区观测时间：2027-01-01 19:43:48 America/New_York（原工具时间为 2027-01-02 00:43:48 UTC）。通过 HeptaRuntime 调用已安装的 `hepta-compute evaluate --accelerator cpu --timeout 60`，返回码为 0，约 10.37 秒。该命令只查询就绪状态，没有提交科学工作负载、分配资源或修改现有运行时。

| 来源 | 候选数 | 当前就绪 | 实际阻塞 |
| --- | ---: | ---: | --- |
| Kaggle | 3 | 0 | 三个候选均为 HTTP 401 / UNAUTHENTICATED |
| Colab | 1 | 0 | ACCOUNT_OR_REQUEST_BUSY |
| Colab | 1 | 0 | EXISTING_RUNTIME_REQUIRES_EXPLICIT_BINDING；已存在一个运行时 |
| Colab | 1 | 0 | INVENTORY_CAPACITY_CONFLICT；列表数量为 0，服务报告数量为 1 |

因此本轮观测没有可直接派发的新云任务。已有运行时的归属和执行计划必须保留；本次没有接管、释放或重绑定它们。这个 CPU 就绪读数不表示 T4 已分配，也不将历史 Colab 实验改写为本轮云执行。

公开的调用顺序是 `evaluate → plan → execute → inspect → collect`。每个有实际副作用的请求保持原始请求 ID 和冻结的源码、账户及资源约束；未确认完成的阶段需要核对原始记录。该接口及约束见 [cloud compute README](https://github.com/TrillionniumFoundation/hepta-runtime/blob/main/tools/cloud-compute/README.md) 与 [router README](https://github.com/TrillionniumFoundation/hepta-runtime/blob/main/tools/cloud-compute/router/README.md)。当前本地有界科学验证应明确标注实际执行位置；云资源重新就绪后再对相同冻结源码做独立复现。

## 2. 已安装 HIA 服务的实际边界

读取了 `hia_describe` 的 manifest、language 和 backend，并通过 `hia_read` 读取具体契约。当前选中的 direct backend 为 `x86_64-unknown-linux-gnu`，输出为 object/shared。语言清单支持 Core v1–v9，公开汇编入口包括 `hia-asm.v1` 和 `hia-asm.v2`；发现时使用的精确语言目录为 v8。

后端 opcode 清单覆盖整数、布尔、分支、函数调用、字节缓冲、借用及所有权操作。当前清单没有原生浮点指令或张量/GPU 算子。该事实不排除通过整数位运算实现特定浮点算法，仓库已有这类源码；它也不能单独证明这些算法的完整产品资格或性能。

当前服务报告 worker/parser 仍由 hosted Python 承载，`whole_worker_self_hosted=false`，`whole_native_delivery_qualified=false`。独立机器码验证仅覆盖指定的有界标量/无环调用配置及其显式假设；默认契约没有声称所有 Core 程序到机器码的普遍精化已经证明。发现操作本身没有执行目标程序，也没有授予部署权限。

## 3. 仓库已有的可复用实现

| 层次 | 当前代码与语义 | 对本研究的作用 |
| --- | --- | --- |
| 递归效用 | [`recursive.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-ndu/src/recursive.rs)：有限时域、标量、零噪声，`U[k] = project(instant[k] + discount[k] * U[k+1])`；`hia-native` 路由调用原 HIA 数值入口 | 可以执行已给定路径的精确定点后向折算；需要另行实现随机转移下的条件递归及反馈求解 |
| NDU 传输桥 | [`tools/hia-ndu-bridge/README.md`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/tools/hia-ndu-bridge/README.md)：递归、聚合、候选准入、Pareto/标量化等走 HIA；JSON、类型校验、回执、驱动仍由 Rust 承载 | 已存在原算法主调路径；其披露范围为给定候选路径，`whole_ndu_owner_rewritten=false` |
| 输出组合 | [`output_portfolio.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-ndu/src/output_portfolio.rs)：有界确定性贪心 QP/MPC 坐标选择 | 可复用预算、协方差和协议兼容检查；不能将其结果称作一般随机控制的全局最优解 |
| 模态控制主调方 | [`modality_portfolio.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-ndu/src/modality_portfolio.rs)：比较提供的行动价值、扣除登记成本、等待实际神经计算确认 | 可复用状态机和动作确认；需要外部正确的价值与转移模型，源码没有自行求解 Bellman 方程 |
| 多模态初值投影 | [`neuron_multimodal_affine.buffer_contract.json`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/hia/neuron_multimodal_affine.buffer_contract.json)：有界 Q24 仿射投影；每个输出行一个 native 调用 | 为 encoder → 初始状态提供已定义的数值入口；本契约标记 SOURCE_ONLY、whole_owner_migrated=false |
| HCSN 数值入口 | [`binary64_affine.buffer_contract.json`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/hia/binary64_affine.buffer_contract.json)：以字节承载 IEEE binary64，规定有限结果加法、乘法及七项 readout fold；另有 `neuron_phase_belief.hepta` 源码 | 证明已有具体软件浮点实现方向；该 affine 契约仍标记 SOURCE_ONLY、general_floating_abi_qualified=false，不能外推为完整 HCSN 生成系统 |

一个 `output_portfolio` allocation 当前要求同一种 `OutputProtocol` 与同一个 composition domain。共享 encoder 特征不自动赋予 token logits、flow velocity、音频、视频或离散 unmask 操作可加的语义。因此全模态控制应在**任务/资源分配层**协调异构过程，在每个模态内部使用其合法的生成操作；不能直接将不同输出的数值表示线性相加。

对本表关联的 NDU/Neuron/binary64 源码契约进行了字节数与 SHA-256 一致性检查。具有显式 `source_bytes` / `source_sha256` 字段的 18 项均与当前源码一致；另外 4 个角色/算法契约没有这两个字段，未将其计作通过或失败。这是源文件绑定检查，没有编译、执行或重跑 native 产品验证。

## 4. HIA 的近期实现用途

适合优先迁入 HIA 的是规模有界、语义可独立检查的控制操作：可行动作枚举、预算单调扣减、事件标记及后继状态索引、固定精度递归、停止/继续选择、状态快照绑定、候选回滚和实际费用累加。它们使控制器的数值语义与执行行为可核对，并能沿既有借用缓冲 ABI 接入主调方。

本研究的新数学对象仍需单独闭合：同一个事件的费用必须和该事件的后继状态在同一条件递归内处理；不能为了方便代码或解析求解缩放原来的非线性 `Phi`。HIA 承载这个确定的计算契约，不替代转移分布识别、效用校准或全局控制定理。

大规模模态 encoder/decoder、稠密张量、训练及 GPU/NPU 调度还需要相应的数值与设备执行路径。当前服务发现与上述源码检查不足以宣称端到端训练已是全 HIA、已有硬件加速或在自然多模态数据上产生收益。这些性质需要各自实际执行与同成本对照。

## 5. 本轮记录范围

公开稿记录已核读的服务、能力与源码证据，不包含账户标识、设备路径或凭据。未修改账户、运行时策略、云任务或部署配置。有限 marked-event 实验仅检验规定递归和事件费用处理；随后两轮自然模型训练具有独立冻结源码、实际执行和原件。收尾时执行器重连使临时工作区重置，已推送的 Git 对象与 ROG 科学原件保持；本地副本从这些对象恢复，没有重跑科学实验。

## 6. 运行环境的实际恢复

2027-01-01 19:57:03 America/New_York，通过 HeptaRuntime 对原训练回执中的私有文件做只读核对：原输入、bundle 输入和 actual 输入三个位置分别 14/14 的字节数与 SHA-256 相符；原运行保留的 28 个张量同样相符。文件存在性没有计作模型质量证据。

原指定 Torch 环境的分发元数据仍为 `2.9.1+cpu`，但包的 `__init__.py` 已缺失，只导入空 namespace。使用 `-I` 隔离启动后现象相同，没有修改这个旧环境。随后复用另一个已存在的健康解释器，实测 Python `3.12.3`、Torch `2.9.1+cpu`、CUDA `null`、NumPy `2.3.5`。线程与 interop 线程各为 1；二元素张量前向值 5、反向梯度 `[2,4]`，原图像/语音权重经身份核对后以 `weights_only=True` 读取。这些是环境检查，不是自然训练。

科学入口使用一核 CPU quota、2 GiB 内存、低调度优先级、16 GiB 虚拟地址空间上限，以及原有 450/540/600 秒科学活动、完整子进程树和外部运行时上限。运行前检查容量；输入原位引用，源码和结果写入独立目录，没有下载依赖、覆盖旧环境或自动科学重试。实际环境投影与输入前后身份保存在两轮公开证据 ZIP；私有设备路径由单独续接记录保存。

## 7. 两轮真实候选执行

固定 `fcc783be...` 候选实际执行一次：科学活动 35.047920347 秒，完整科学进程树 35.394406856 秒，退出码 0。34 源文件与 14 输入执行前后身份一致。四臂的 24 次试探全部被训练语音保留门拒绝，接受更新为 0，候选 validation 调用为 0。功能完成与最终质量拒绝同时成立。见 [RUNTIME_EXECUTION_ZH.md](../baseline_preserving_training_20270101/RUNTIME_EXECUTION_ZH.md)。

局部下降分析后另行冻结 `1c21825d...` 小步长窗，并执行新的四臂协议：科学活动 30.657512244 秒，完整进程树 30.913281458 秒，退出码 0；源文件与输入身份保持。四臂各接受 2 次，共 8 次；12 个试探中 8 次实际进入候选 validation 且均通过，另 4 次在训练保留门拒绝。全部拒绝计算计费。验证与测试的两模态误差均较初态降低，但最终质量门仍为 false。原冻结实验及负结果保持。

第二轮见 [step_window_v3/RUNTIME_EXECUTION_ZH.md](../baseline_preserving_training_20270101/step_window_v3/RUNTIME_EXECUTION_ZH.md)与[逐臂实际结果](../baseline_preserving_training_20270101/step_window_v3/ACTUAL_READOUT_ZH.md)。两轮 stage、science、collect 已完成，两个科学进程树已静止；仅指本轮拥有的任务。临时工作区重置后，再次只读核对远端 RESULT 与归档 hashes、原 job 终态及监督回执，均与此前记录相符。两次 CPU 实验没有改变本报告对云资源与 HIA native 能力的观测结论。
