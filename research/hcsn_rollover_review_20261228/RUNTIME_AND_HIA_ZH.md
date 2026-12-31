# HCSN 的云端执行入口与 HIA 能力核查

审查基线：`hepta-private-ci@6f9c1d5adba582098378573a56cee66a112c15ec`。
实时服务观测日期：2026-12-28（America/New_York）。本报告区分源码实现、既有真实运行证据和本轮新观察。

## 1. 结论

HeptaRuntime 的 Colab 路由已在本轮完成一次原论文边界 oracle 的真实 CPU 数值复现，并收回结果、核验源码与产物 SHA、释放本任务拥有的 runtime。401 个样本中 399 个被两种实现同时接纳，2 个被同时拒绝；最大缩放边界误差为 4.261e−13，54 个极限梯度坐标的最大缩放误差为 4.905e−10。首次执行回执出现 `FileNotFoundError`，随后观察出现 `ReadTimeout`；只用同一 request ID 的 `collect` 恢复出原单次提交的成功结果，未重复分配或运行。完整成功与中间错误均保留，详见第 6 节和[执行回执](runtime/COLAB_EXECUTION_PUBLIC.json)。

HIA 已有实际执行的 Q24 renewal 算子，以及当前 Python event stem 到原 Rust 消费者的真实接线。当前连接服务的 HIA backend profile 只发布整数、布尔、缓冲区等指令；它没有发布 F32/F64 算术、exp、log、erf 或矩阵指令。因此，现阶段能复用的是有界定点算子和身份绑定的局部原生组件；完整 He–Xiong 特殊函数链、宽矩阵主体和训练后端仍需逐项实现与测量。该结论针对本次实际发现的服务 profile，不否定其他分支或独立研究产物。[服务发现](runtime/HIA_RUNTIME_DISCOVERY.json)

## 2. 真实云端路由与本轮观察

当前 `h_host_list` 的七个 alias 是 ai395、desktop、mac、main、pocket4、rog、x230。Colab/Kaggle 不作为独立 SSH host 出现；它们由已配置 Linux worker 上的安装入口调度。因此，只检查 host list 会遗漏实际可用云端能力。

对既有入口进行只读存在性检查后，本轮在 ROG 找到 `hepta-compute`、`hepta-colab-account` 和 `hepta-kaggle-account`。安装 launcher 选择的是保留的 `v23-readiness-diagnostics` release，而公开仓库中的说明为 router 0.1.1；公开源码版本与当前部署版本必须分别记录。没有在本轮更新该安装或账号配置。

| 本轮观察 | 结果 |
| --- | --- |
| 外层 Hepta process | `1a2bf946a0e-49c7-fb0a`，succeeded，exit 0 |
| 调用 | `hepta-compute evaluate --accelerator T4 --timeout 120 --json` |
| 资格查询经过时间 | 11.111 秒 |
| 观察完成时间 | 2026-12-28 21:15:16 America/New_York；原回执为 `2026-12-29T02:15:16.195646+00:00` |
| Kaggle | 3 个配置账号，均 authenticated=false、ready=false、blocker=`HTTP_ERROR` |
| Colab | 3 个配置账号，均 authenticated=true、eligible=true、profile_binding_ready=true、ready=true |
| Colab 已观察活跃 runtime | 每账号均为 0 |
| evaluate 创建的云计算任务 | 0 |

账号名称在公开投影中映射为 account-1/2/3；同一标签在两个 provider 中保持一致。身份摘要被省略，资格、错误、时间、资源字段保持原值。`HTTP_ERROR` 不足以确定具体故障根因，不能擅自解释成额度耗尽或凭据失效。

为原论文数值复现另查了明确的 CPU 资源：同一 account-1、provider=colab、accelerator=cpu，在 21:18:32 America/New_York 返回 authenticated=true、eligible=true、ready=true，活跃 runtime=0。外层进程 `1a2bf974fb1-49c7-fbb1` succeeded/exit 0，查询 17.537 秒。该查询也没有分配资源；[CPU 资格回执](runtime/CLOUD_CPU_READINESS_PUBLIC.json)独立保留。

已有工具采用稳定 request ID：先 `plan` 冻结源码、参数、账号和身份，再 `execute`，随后以原 ID `inspect` 与 `collect`。部署中的 `plan --help` 已核对这些命令，还支持明确的 `public-ml-600s-work1g-art32m-v1` Colab profile。公开 [cloud-compute 文档](https://github.com/TrillionniumFoundation/hepta-runtime/blob/main/tools/cloud-compute/README.md)和 [router 文档](https://github.com/TrillionniumFoundation/hepta-runtime/blob/main/tools/cloud-compute/router/README.md)说明：ready 允许分配尝试，资源额度不保证得到设备，未知提交只按原身份恢复，collect 留存结果后只释放本任务拥有的 runtime。

原论文边界和 PDE 残差验证应优先使用 CPU 双精度。若分配的是带 T4 的 runtime，而脚本实际只在 CPU 执行，结果必须标为 CPU 数值复现。无需为了使用 GPU 而增加没有科学必要性的矩阵负载。比较 GPU 性能时，另冻结真正使用 CUDA 的运算、同步、预热、批尺寸与数值精度。

## 3. 当前 HIA 服务究竟提供什么

本轮调用 `hia_describe(section=backend)`，再按服务返回的不可变 artifact 读取 backend profile、manifest 和 target。关键身份在 [HIA_RUNTIME_DISCOVERY.json](runtime/HIA_RUNTIME_DISCOVERY.json) 中。

| 层 | 实际发现 |
| --- | --- |
| target | `x86_64-unknown-linux-gnu`，Linux、SysV AMD64、baseline x86-64 |
| backend profile | `hepta.hia.program.direct-linux-x86_64.v1` |
| 公开输出 | object、shared |
| 外部 ABI | v1 整数/布尔标量；v2 显式 readbuf/mutbuf 字节快照及一个 u32 结果 |
| 指令范围 | checked/wrapping 整数运算、位运算、比较、选择、调用、缓冲区及所有权操作 |
| 当前整 worker 自举 | false；compiler/frontend owner 为 hosted-python |
| 已配置 HIA worker | x230；effective_config 本身不证明已安装身份或可达性 |
| 通用 backend refinement | 未证明；独立验证必须按确切 subject 和已声明 profile 解释 |

这些事实没有把 HIA 等同于“只能处理整数”。它们说明本次连接服务的已发布执行契约。在这个契约上，可以构造定点近似、查表、结构化算术或已有字节操作；不能把未发布的浮点指令写进汇编后声称已执行。若另一 backend 提供浮点或加速器目标，应取得那一 backend 的具体声明、原生运行和误差证据，再将其纳入比较。

## 4. 仓库已有原生 HCSN 证据

### 4.1 两状态 Q24 renewal 核

[`native_renewal.py`](../../tools/hcsn/direct_stem_20261227/hia_renewal/native_renewal.py) 的模块说明明确：只有两状态仿射转移是 native，矩阵投影、channels、exponentials 和系数准备仍在外部。

当前 Q24 域取 `Q=2**24`，状态与系数有限且归一化。量化前验证不变域与收缩条件，量化使用 floor，量化后再次验证精确整数门；原条件包含 `db+g <= 122/125` 和 `da <= 122/125`。这与 Rust bridge 中投影权重和偏置的 nearest-even 转换是不同算法，不应混写成一种量化规则。

[最新真实返回资格](../hcsn_continuation_20261228/runtime/NATIVE_RETENTION.md)记录了：

| 指标 | 固定源码既有结果 |
| --- | ---: |
| 长序列 | 12 × 512 = 6,144 状态步 |
| 服务序列 | 4 × 32 = 128 状态步 |
| Torch 衔接序列 | 2 × 77 = 154 状态步 |
| 原生标量实际返回 | 12,852 |
| 原资格最大边界误差 | 1.3383468335792514e-6 |
| 原资格最大 ready 误差 | 1.274517831273414e-6 |
| 完整资格 wall | 14.510979868995491 秒 |

每个请求与原返回均保留，完整轨迹与既有冻结轨迹 SHA 相同。14.511 秒包括 Python 驱动、参考判断和逐条持久写入，不能作为纯 HIA 核吞吐或跨 backend 加速比。本轮读取了既有证据，没有把它重新计作新科学实验。

### 4.2 Python producer 到真实 Rust owner/CellHead

[原生桥接结果](../hcsn_continuation_20261228/editing/native_bridge/RESULT_ZH.md)和[集成审查](../hcsn_continuation_20261228/editing/native_bridge/INTEGRATION_AUDIT_ZH.md)记录了独立 ROG 资格 45/45 通过。桥使用仓库原类型 `SharedEncoderDriver`、`PinnedQ24ProjectionV1`、`SharedFeatureCacheV2`、`SharedEncoderOwnerV1`、`CellHeadV1` 和 borrowed Stem buffer。

新 tiny body 实际执行 7 个事件；0.1B 路径消费的是先前保存的 hidden 与 ACT，而非本次重新执行 0.1B body。16 行完整 dense Q24 投影都与 Python 任意精度整数参考逐元素一致；对应 Float32 参考最大误差分别为 1.1920928955078125e-7 和 4.172325134277344e-7。

两个 CellHead 是公开声明的 echo/negate 数值夹具，不是学到的智能策略。当前 projection 源宽上限 1024，cache/Stem 输出上限 512；更宽模型必须增加完整接口支持，不能通过截取隐藏向量来声称已经接通。

该桥缩小了工程接入距离；完整 body 仍为 Python，普通产品请求尚需真实 driver 安装、输入 owner/session 管理、当前 generation、最终权限与撤销、恢复和采用路径。它也不是 HIA float emitter、全原生模型推理或训练加速证据。

### 4.3 F64 字节身份与 F64 算术分开

[已完成的 HIA F64 primitives](../wsp_hia_f64_primitives_20261221_0b80/README.zh.md)通过 u32/u64 操作检查 F64 原始位型、有限值和元素范围。它们对精确权重编辑很有价值，既保留 NaN/Inf 判别和旧字身份，也可避免把 F64 提前转成 F32。该能力没有进行浮点乘加、自动求导或优化；F64 payload 的原样运输不能作为 F64 神经算术实现的替代证明。

### 4.4 后续分支补查：已经存在更完整的定点数值链

本轮追加的 [分支范围核对](BRANCH_SCOPE_ZH.md)发现，`research/hcsn-renewal-evidence-20261228-09b4c80a@c56e4c4ea57792e90bbddb841669edbd8410c7cb` 相对科学基线 ahead 18，且这些特定源码和结果不在基线。该分支的 [HIA_FIELDS_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c56e4c4ea57792e90bbddb841669edbd8410c7cb/research/hcsn_evidence_20261228/HIA_FIELDS_ZH.md)已将有界 Q29 指数近似、sigmoid、固定物理通道与系数、Q27 RMS、门控和残差交给整数 HIA 核；连同稠密线性核，保存了三档完整两事件数值路径。不能把本报告主树中的仿射核范围扩展成“全部研究仅有仿射核”。

本次读取了具体 Q29 源码、host bridge、[核资格 JSON](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c56e4c4ea57792e90bbddb841669edbd8410c7cb/research/hcsn_evidence_20261228/HIA_FIELDS_CHECKS.json)与[三档轨迹 JSON](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c56e4c4ea57792e90bbddb841669edbd8410c7cb/research/hcsn_evidence_20261228/HIA_FIELDS_TRAJECTORY.json)，确认两个源码摘要与保存构建/轨迹一致，四项保存证据核对通过。没有重新运行该分支试验。所读记录的 8,233 个物理通道检查、4,097 个指数网格点和三档各两事件都有限定数值域；宿主仍负责装载、排布、量化、调度、独立整数复核及动作选择。

该进展与第 3 节服务 profile 没有原生浮点指令并不冲突：它使用整数定点实现非线性数值计算。这里的固定分段 Call/Put/Hit 不自动覆盖原 He–Xiong 论文全部参数与特殊函数。后续工作应复核、复用这些已有核，再补缺失的参数域、误差传播、正反向一致性和真正产品采用，而不应从零重复已有定点实现。

## 5. 对本次自由边界网络的作用与实施顺序

HIA 的明确作用是把数学定义、数值域、误差与机器执行绑定起来。最先应固定的不是整网语言重写，而是可独立验证的算子接口：输入、输出、允许参数域、条件数、异常行为以及正反向使用的同一数值定义。

1. **参考与可微实现。** 用 Float64 建立原论文的 equity/debt/first-passage 算子与独立残差 oracle；用显式参数域和根条件数守卫训练接口。BP 是否有效由真实动力学与导数决定，HIA 编码本身不会消除自由边界退化。
2. **有界原生核。** 首先复用已资格的仿射 renewal 更新与整数边界守卫，并审查第 4.4 节分支已有的定点指数、RMS 和通道核。对尚未覆盖的 log、正态尾函数和参数域，选择经验证的新 backend 或设计有限域近似，分别报告函数值、导数和根误差。不能只验函数值后假设反向导数也正确。
3. **批处理与成本。** 把多通道更新、channel 计算和投影融合，减少 Python FFI、逐标量调度和往返成本。成本计入参数加载、系数生成、求根、反向、编辑求解、验证与落盘，不能只选择最快的核内计时。
4. **Cell 接入。** 使用真实 producer 与原消费者，共享同一 allocation，明确持续状态的来源、profile、generation 与游标。解析 head 编辑须进入自己的合法采用路径，不能伪造 BP 的 gradient/optimizer receipt。
5. **跨平台验证。** CPU、GPU 和手机后端分别保留真实算术与精度记录。当前 x86-64 service profile 不能代替 ARM64、Adreno、Hexagon 或大矩阵训练后端的实测结果。

在相同输入序列上，若原生近似每步误差上界为 ε、真实离散转移在相同范数下收缩率不超过 ρ<1，则状态偏差可按 ε(1−ρ^T)/(1−ρ) 控制。该通用递推只能在真实转移与其域确实满足假设时使用；动态自由边界求解、参数准备误差、事件时刻误差和梯度误差必须另外计入。现有 Q24 qualification 的专用误差门不能直接转移到完整 He–Xiong 神经元。

## 6. 本轮原论文 oracle 的 Colab 实测

### 6.1 冻结源码与实际执行身份

采用 [rollover_colab_job.py](runtime/rollover_colab_job.py) 作为一个 25,609 字节的单文件任务，内嵌本轮独立 oracle、qualification 和原冻结 kernel 的原样字节，并在运行前核对三个摘要。包装脚本 SHA256 为 `f35d8f8bd9cd309ab0b35a217ff3185d2e1b9595ae1a27c63cd0d205967c1625`；[CLOUD_SOURCE_BINDING.json](runtime/CLOUD_SOURCE_BINDING.json)保留 plan 的确切源码绑定、参数和外层终态。

| 项目 | 本轮实际值 |
| --- | --- |
| 唯一 request ID | `hcsn-rollover-oracle-014ef8a0171a-cpu-v1` |
| Plan digest | `56132b00bbbfa23c6f9ed9b1cc1df8fa738d1494afe8480ba92fd8a69b024bed` |
| Router version | `0.1.11-private-owned-encoder-v1+adoption-v1` |
| Provider / 实际资源 | Colab / STANDARD，accelerator=`NONE` |
| 计算方式 | CPU 数值积分；未申请 GPU kernel |
| Task timeout | 120 秒 |
| 资源 profile | `public-ml-600s-work1g-art32m-v1` |
| 科学运行环境 | Python 3.13.18、NumPy 2.4.6、SciPy 1.16.3；Linux 6.6.159+ x86-64 |
| 最终 provider / router 状态 | `succeeded` / `COLLECTED` |
| 云计算提交次数 | 1 |
| Runtime / kernel 分配提交次数 | 各 1 |
| 已拥有 runtime 的释放次数 | 1，phase=`released` |

三个源码身份分别为：`oracle.py` 的 `6aea651e087c1ed5b0717f42615ff2885f48a55bdfec633901ebeb599506668f`、`qualify.py` 的 `7a81396e06f2a6599e6f4105936cf0a26d3ee08cee44e28ccdc6d52dd7f1852a`、`kernel.py` 的 `1a7fb9480bca8fd127241b2488834bc682626f817469f8a69e07097f74adf4b6`。返回结果内另含实际读取的源码摘要；回收验证将其与包装文件和当前仓库文件逐字节对应。

### 6.2 原提交出现 UNKNOWN 后的恢复

首次 `execute` 的外层进程正常退出，但内部运行回执是 `unknown`，error=`FileNotFoundError`，router=`RECONCILIATION_REQUIRED`；随后的原 ID `inspect` 保持 UNKNOWN，error=`ReadTimeout`。外层 exit 0 只说明调度命令完成，不能据此推断科学计算成功。回执没有提供足够信息定位第一次错误的具体缺失路径，本轮没有擅自修改路径或部署配置。

在同一 request ID 上执行一次 `collect` 后，既有 adapter job `6609b3c3-7ce5-4b13-ae4b-bba12c720939` 被观察到 `succeeded`，`cloud_execution_stopped=true`，`submit_attempts=1`。结果和日志经过摘要验证与保留后，工具释放本任务拥有的 runtime，最终记录 `COLLECTED` 和 `compute_succeeded=true`。全过程没有更换源码、账号或 request ID，也没有第二次提交科学任务。

| 阶段 | 外层 process ID | 外层终态 | 内部状态 |
| --- | --- | --- | --- |
| plan | `1a2bf9882ce-49c7-fbf3` | succeeded / exit 0 | PLANNED |
| execute | `1a2bf98e450-49c7-fc0a` | succeeded / exit 0 | RECONCILIATION_REQUIRED；首次运行 FileNotFoundError，观察 ReadTimeout |
| inspect | `1a2bf9ad856-49c7-fc6f` | succeeded / exit 0 | RECONCILIATION_REQUIRED；ReadTimeout |
| collect | `1a2bf9ba8c6-49c7-fca6` | succeeded / exit 0 | COLLECTED；provider succeeded，owned runtime released |

[COLAB_EXECUTION_PUBLIC.json](runtime/COLAB_EXECUTION_PUBLIC.json)保留四个外层终态、两个中间 UNKNOWN、原运行错误、最终完整路由记录以及分配、提交、观察、结果保留和释放事件。公开投影仅遮去账号身份摘要、端点、会话和工作目录等字段，保留 job 身份、源码 SHA、数值、错误、状态、时间和效果计数。最终记录中的旧 `receipts.run.state=unknown` 与 `effects.run.status=unknown` 没有被改成成功；它们是原执行回复，后续成功依据是同一绑定下的 observation、artifact manifest 和 outcome。

产物在 2026-12-28 21:23:19.183 America/New_York 保留；释放回执时间为 21:23:26.252，随后完成资源对账。完整 plan 到最终收集约 220.6 秒，含分配、连接、未知状态观察与恢复；不属于纯数值计算耗时。

### 6.3 数值结果及其范围

[RESULTS.colab.json](runtime/RESULTS.colab.json)为云端原始结果的完整字节，6,263 字节，SHA256=`c1170d9e3e25a2ca6dbc75efe6b441e9096f271f72683855eddf32173e22fa81`。[COLAB.stdout.json](runtime/COLAB.stdout.json)是 5,137 字节的原始 stdout；[COLAB.stderr.txt](runtime/COLAB.stderr.txt)为空。结果与 stdout 的 JSON 对象完全相同，二者文件摘要因排版不同而不同。

| 指标 | 实测 |
| --- | ---: |
| 固定随机种子 | 28122026 |
| 抽取参数 profiles | 401 |
| 两种实现同时接纳 | 399 |
| 两种实现同时拒绝 | 2 |
| 最大缩放边界误差 | 4.260630473018152e−13 |
| 流动性极限点 | 0、1e−16、1e−12、1e−8、1e−4、0.01 |
| 极限梯度坐标检查 | 6 × 9 = 54 |
| 最大缩放梯度误差 | 4.905451473578053e−10 |
| 两个有限差分步长的最大缩放分歧 | 6.005699343580683e−10 |
| 数值 qualification 计时 | 1.9655894239999725 秒 |
| 包含科学模块导入的脚本计时 | 2.4660695799998393 秒 |

被拒绝的是索引 220 和 306；两种实现均报告非正或局部不可接纳的边界，完整参数与错误保留在结果中，未从样本总数中删除。五类检查全部通过：边界值、极限梯度、有限差分步长一致性、风险通道次序与单调性、零流动性公开域保持不变。极限值的内部验证没有扩展原冻结 runtime 对外声明的合法参数域。

这是一份冻结源码的独立云环境采样资格，支持实现间边界数值一致性、所测极限梯度和风险次序；它没有证明全参数域，也没有产生神经网络训练、全模态模型或 GPU 加速比。该环境的计时不能与不同硬件的本地计时直接换算训练提速。

### 6.4 收集证据的离线复核

[verify_cloud_collection.py](runtime/verify_cloud_collection.py)仅使用 Python 标准库，复核已保留结果的大小和 SHA、stdout 与 result 的对象一致性、源码三方绑定、四个外层完整终态、初次错误与中间 UNKNOWN 保留、单次分配/提交、同任务成功和产物保留先于释放。它不会重新运行数学实现或云任务。

本轮 [COLAB_COLLECTION_VERIFICATION.json](runtime/COLAB_COLLECTION_VERIFICATION.json)记录 36/36 检查通过。可在仓库根目录运行：

```bash
python research/hcsn_rollover_review_20261228/runtime/verify_cloud_collection.py
```

此复核验证的是保存字节、绑定关系和保留回执，不声称提供独立远程硬件证明。

## 7. 本轮范围与剩余条件

本轮已完成实时云入口发现、安装 CLI 核对、Colab 实际 CPU 复现、原 ID 恢复与产物回收、已拥有 runtime 释放，以及当前 HIA 执行契约和原生衔接证据核对。未修改 provider 凭据、旧任务、运行时配置或已安装 HIA 版本。Kaggle 三个已配置账号在本轮资格查询中仍为 `HTTP_ERROR` / not ready；具体根因未由回执给出，不能将其记为已恢复。

这次恢复消除了该 oracle 的云端复现与原任务结果回收阻塞。完整 He–Xiong 特殊函数的 HIA 原生实现、整网训练与实际产品采用仍须独立资格，不能由本次成功代替。

