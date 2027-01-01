# Runtime 续审：当前能力、实际算力与证据闭合

本轮完成了三项可核验工作：重新读取当前 HIA 能力声明；真实执行并完整留存固定 Q24 renewal 核的全部返回；在 AMD ROCm 设备完成 80 项扫描资格与全部预登记 GPU benchmark。真实 HAR 编码器套件使用同一台设备和冻结源码启动，其最终科学结果由编码器目录汇总。下面将能力声明、历史工件、本轮实际执行分别列明。

## 1. 算力发现与实际回退

按用户优先级先探测现有 Colab/Kaggle 路由的 T4 readiness。三个已配置账户 `qiqian`、`sunfo`、`tomas` 的 Colab 结果均为 `AUTH_KEYRING_LOCKED`，Kaggle 均为 `HTTP_ERROR`。该结果只描述这次探测，不能据此推断所有云平台或所有加速器的长期可用性。没有解锁账户、改认证配置或重放历史计算请求。原始结果保存在 [T4_READINESS.raw.json](discovery/T4_READINESS.raw.json)。

随后只读检查已授权宿主。桌面端确有 RTX 4060，但既有可见 Python 环境没有 Torch。本任务建立独立环境，从官方 PyTorch 索引安装固定 Torch 2.8.0/cu128；第一次安装在 667.633 秒后因下载读取超时失败，exit 2。取消请求到达时该进程已经退出，因此不能将其描述成成功取消，也没有在该 CUDA 环境执行科学实验。原日志与实际失败状态保存在 [desktop_install](desktop_install/)；旧环境和其他任务未修改。

Pocket4 已有可用 ROCm 环境，实际 GPU 资格通过后才执行 benchmark 和真实任务。该设备是 **AMD Radeon 890M Graphics**，使用 PyTorch 的 `cuda` 兼容 API；其 `cuda_runtime` 为 null，HIP 为 `7.14.60850`。这次运行不能标记成 NVIDIA CUDA 或 Colab/Kaggle 执行。

| 实际环境项 | 记录 |
| --- | --- |
| Python | 3.14.4 |
| PyTorch | 2.13.0+rocm7.14.0 |
| NumPy | 2.4.1 |
| GPU | AMD Radeon 890M Graphics |
| HAR 启动前 GPU busy | 0%，单次快照 |
| HAR 启动前 API 可用设备内存 | 16,081,076,224 bytes |
| HAR 显式线程环境 | OMP_NUM_THREADS=2；OPENBLAS_NUM_THREADS=2；MKL_NUM_THREADS=2 |
| 设备占用范围 | 任务目录独立；GPU 与图形桌面共享，没有独占硬件预约 |

上述资源快照属于 HAR 启动前，不能倒用作此前 benchmark 的负载测量。`NumPy.show_config()` 输出已留存；该环境没有 `threadpoolctl`，未为取证另行安装。原有 rocSHMEM/libnuma 非致命 stderr 也保留。详见 [RESOURCE_PRELAUNCH.json](encoder_launch/RESOURCE_PRELAUNCH.json)。

## 2. 当前 HIA 能力应怎样表述

重新读取的 selected backend 为 `hepta.hia.program.direct-linux-x86_64.v1`，支持 Core v1–v9 声明，共 54 个操作码。其声明的外部 ABI 是整数/布尔标量，或同步 borrowed-byte snapshots；该 selected profile 没有显式声明浮点算术、矩阵、exp/log/sqrt 操作码。语言版本、注册目录、有限资格和全后端执行能力是不同层面的信息。

历史上确实已有真实 **F64 字节事务**。本轮只读核对了 `Hepta_WSP_F64_Graph_Kernels_Rebuilt_20261227.private.zip` 的完整 SHA，以及 head196 参数事务和 quality gate 两个 Core 的实际操作码与类型。它们用整数、位和字节操作核验及迁移精确 binary64 payload；这支持有限位检查、事务写入/逆写和留存资格，并不等于提供 F64 算术或图矩阵 emitter。不能把本轮的 selected-profile 限定写成“HIA 完全没有 F64 能力”。

另有一个分离的 Runtime API 声明：`h_weight_linear_forward` 提供有界的原生 Rust CPU F32 Linear。它不是该 HIA profile 的浮点 emitter，本轮也未执行它，因此没有把 API 声明当作新的算子资格。声明原文已保存于 [F32_LINEAR_API_DECLARATION.json](discovery/F32_LINEAR_API_DECLARATION.json)。

当前能力复核及历史 Core 身份见 [HIA_NUMERIC_CAPABILITY_REVIEW.json](HIA_NUMERIC_CAPABILITY_REVIEW.json)。原始 selected manifest、backend、target 和 registry 字节均保存在 [discovery](discovery/)，摘要不能代替其限定条件。

## 3. 实际闭合：原生返回留存

原有固定 Q24 renewal 资格真实执行一次：6,426 个状态对、12,852 个标量返回和 25,706 条完整日志记录，驱动内墙钟 14.511 秒，进程 exit 0。完整轨迹与冻结基准字节相同；远端和本地两次保存字节复核均通过。14.511 秒包含驱动、参考验证及持久写入，不能当作纯内核速度。

完整结果、12 项来源绑定、每步旧状态与实际返回配对、逐整数公式复核、两字段公开投影和完整 ZIP 说明见 [NATIVE_RETENTION.md](NATIVE_RETENTION.md)。该结果支持指定整数定点 renewal 核的真实集成，不外推为完整浮点神经图编译或完整模型原生训练。

## 4. 实际 GPU 扫描资格与 benchmark

GPU 资格进程 `1a2bead7d26-49c7-d5b4` succeeded / exit 0，80 项全部通过。固定 benchmark 进程 `1a2beafe6ec-49c7-d616` succeeded / exit 0，总墙钟 152.664 秒；四个尺寸、四个臂均完成七个计时样本，全部预热和正式数值门通过。原完整数组通过 28 个版本锁定块取回，整文件 1,791,513 bytes，SHA 为 `a3a6e70328560cb6041b400acdf85a62c531dca01319504e6b0a323de1d812f5`。

完整 [QUALIFICATION.json](rocm_scan/QUALIFICATION.json)、[BENCHMARK.json](rocm_scan/BENCHMARK.json)、[outputs.npz](rocm_scan/outputs.npz)、两进程日志、来源清单和传输回执均保留在 [rocm_scan](rocm_scan/)。数值门、计时样本及共享设备限制的独立分析由 [scan 目录](../scan/) 提供。本轮没有为挑选有利结果重复 benchmark；小尺寸的不利结果和所有已完成样本均保留。

## 5. 真实任务的启动契约

HAR 套件使用源提交 `bb54ec530385cf6ae8414516454d8888d134b51d` 的冻结包，包 SHA 为 `d832b7fdb27e490f27f7ae4d47057e97e7a6b4f2de023826eacacd25b6f4d44c`。远端预检验证 18 个成员、15 项冻结来源以及 DATA/train/validation/test 四个完整文件的字节 SHA 和大小。传输过程没有加载数据数组或执行模型评分。

驱动按固定顺序执行一次合成 GPU 资格、7 臂 × 3 seed 的 21 次训练、统一选择冻结，随后才打开测试评估。每次训练上限 1,800 秒；外层 43,200 秒是容纳全部失败上限的进程预算，不是必须占满的运行时长。实际套件 job 为 `1a2bebf4f8a-49c7-d839`，在独立新输出目录启动一次。资格失败会停止训练；训练失败会先保存原始 `TRAIN_INTERRUPTED.json`，再由既定选择门判断是否可以评估。

启动、预检、数据传输、线程/BLAS/GPU 资源和首次资格记录保存于 [encoder_launch](encoder_launch/)。此节只记录启动契约；最终完成数量、全部训练计时和冻结后的测试结果以 [encoder 目录](../encoder/) 的最终汇总及原始套件回执为准。

## 6. 公开记录与原始字节

公开记录仅替换指定的私有路径字符串。原始字节另行保存，原始/公开 SHA、所有变化位置和公开值都记入 [RUNTIME_RECORD_PROJECTIONS.json](RUNTIME_RECORD_PROJECTIONS.json)。JSON 使用 Python 整数解析，以免大整数请求标识在 binary64 转换中丢失精度。未发生替换的文件保持原始字节；公开投影的 SHA 不冒充私有原件 SHA。

本目录还包括对真实周期轨道回执的 [OSCILLATION_EXECUTION_REVIEW.json](OSCILLATION_EXECUTION_REVIEW.json)：该独审只使用已经保存的数组和 JSON，核对 16 项关系及完整计账，没有增加 ODE 或神经步骤执行。
