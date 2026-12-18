# HCSN 的运行资源、现有接线与 HIA 支持范围

## 审计基准与结论

代码基准为 `main@03ee8cbce7ad673a81c8c8cb616d5b96b19f75fa`。另读了
`research/hcsn-free-boundary-20261213@b2c9d384a75dda5609b3a30f698412ed85ebc8f9`
中的 12 月 13 日、14 日研究记录，以区分主线实现、分支研究结果和本轮新观察。
初始能力查询发生于 2026-12-14 06:15–06:29 America/New_York
（UTC 11:15–11:29）。本文已收录的新增平滑接收器 CPU 任务于 08:04:16（UTC 13:04:16）完成；原始测量取证继续至报告收尾。
回执保留每个操作自己的时间、源哈希、过程身份与科学状态；后续结果见文末新增章节。

主线已有可运行的边界传输模型、冻结读出编辑器和模型加载路径。继续构建
Continuous Free-Boundary Flow 可以复用这些组件。尚需完成的接线是把完整
He–Xiong/contact 数值核、训练图、候选格式和实际模型服务统一到同一个版本化契约。
本轮没有修改 HIA 分支，也没有占用 pocket4 正在训练的模型。
另在 Linux 原生 HIA backend 上建立并执行了隔离的恢复力原语，未采用为全局 baseline。

来源证据分别保存在 [运行能力与 CLI 合同](results/runtime_evidence.json)
和 [原云任务协调记录](results/cloud_reconciliation.json)。独立的新 crosscheck 使用
[单独的任务回执](results/cloud_crosscheck_receipt.json)，不覆盖原 adaptive-field 请求。

## 主线已有组件及明确边界

| 组件 | 代码位置 | 已有能力 | 与新网络的衔接工作 |
|---|---|---|---|
| QVI 边界网络 | `codex-rs/hepta-neuron/src/hcsn_qvi.rs` | 8 个单元、166 个参数；每单元保存 40 个 active 状态、8 个 refractory-age 状态与 escape 质量；跨层只传连续 boundary | 其 μ、σ、贴现、reset、步长和网格为固定 profile；完整 He–Xiong 动态参数/contact 核应使用独立版本，不能复用旧模型 magic 冒充兼容 |
| Call/Risk 胞内量 | 同文件 `PhaseFields::new`、`phase_observations_with_fields` | Call 使用 `k*y+expm1(-k*y)`，Risk 使用 `exp(-k*y)*(2-exp(-k*y))`；对 active 与 refractory 分布取观察 | 这是明确的简化 QVI profile；它不是原论文完整有限期限债务核的直接实现 |
| 群体与不应期推进 | 同文件 `law_step` | 显式 Euler 漂移扩散、质量检查、FIFO 不应期、按新边界坐标用 B3 基函数重新注入 | 数值域、正系数与步长条件是模型契约的一部分，不能从原生推理通过直接推断任意步长训练稳定 |
| 冻结 QVI 模型 | `codex-rs/hepta-neuron/fixtures/hcsn_qvi/` | 保存实际训练过的 raw/anchored 模型、训练期 development 输入及 Torch 对照预测 | 1495 个 development 样本的历史准确率分别为 1135/1495 与 1357/1495；这不是本轮训练，也不是官方 test 成绩 |
| PD01 原生预测 | `hepta-neuron/src/hcsn_pen_phase.rs`、`hepta-agentd/src/hcsn_pen_model.rs`、`shared_terminal_pen_runtime.rs` | 24-cell PenDigits 家族的加载与预测已有 Agentd 调用；加载绑定现有 artifact/current owner | PD01 与 QVI/contact 家族的参数、状态和输入不同，旧 loader 不能自动服务新模型 |
| 冻结流读出 | `hepta-neuron/src/hcsn_shadow_readout.rs` | 7 个 legacy physical features 的 FP64 仿射读出，严格校验 flow 与输入来源 | 它不计算新 flow，不编辑内部参数；主线非测试代码中未找到其产品调用 |
| 无 BP 仿射编辑 | `hepta-neuron/src/weight_edit.rs` | 冻结特征下的最小范数约束编辑；重复正交化 row QR；事件/decoder 语义、有限性、秩、残差和改变量检查 | 最大 feature width 256、outputs 16、rows 512；当前只产生候选。未找到非测试产品调用，也没有端到端表征训练 |
| HCSN 作业接缝 | `hepta-automation/src/hcsn_job.rs`、`hcsn_taskflow.rs` | 不可变作业身份、任务状态及 receipt 校验；TaskFlow Start/Cancel adapter | `HcsnSupervisor` 是需实现的 trait；主线非测试源码未发现其具体生产实现或 `HcsnTaskFlowDriver::new` 的产品注册 |
| BP 候选发布 | `hepta-learning-artifacts/src/hcsn_candidate.rs` | 把固定 worker handoff、图/时钟/数据/基准参数和 artifact publication 绑定 | 当前准备接口只接受 `TaskLossBackpropagation`，要求梯度参数数和单元数全部匹配；直接求解需要单独明确的结果契约 |

上述“未找到调用”来自对本次固定主线全部 Rust/Python 路径的符号检索，
排除了测试文件和测试目录；它描述该主线快照，不否认外部已部署代码或未合并分支可能存在实现。

### 参数求解的接线建议

现有 `compile_affine_weight_edit_v1` 的输入是已经算好的特征与期望 pre-decoder
输出，解的是线性约束最小改变量问题。适合新增边界网络的只读 head 编辑、
保留样本约束和局部修复。要把它变成实际训练路径，应由新版本契约明确：

1. 哪些参数固定、哪些参数由直接解更新，以及输出是在 logit、值函数还是概率坐标。
2. 特征生成所用的边界/contact 核、初态、时间离散和样本身份。
3. 求解器的秩/残差与完整质量评估；验证成本、特征计算成本和失败候选均计入。
4. candidate 的实际加载、保留集性能与回滚后的字节一致性。

不能为了通过现有 BP handoff，给直接求解伪填梯度数或 optimizer step。
更合适的是增加只针对该学习规则的结果类型，并复用已有 artifact owner 的发布逻辑。

### 细胞类型与数值单元的区分

`hepta-types/src/cell_role.rs` 的 `CellRoleV1` 当前有 **11** 种职责：
Representation、MemoryRead、Predictor、Value、Decision、Evaluator、Planner、
Router、ActionProposal、Plasticity、Communication。
`hepta-agentd/src/intelligence_ingress.rs` 的 seven canonical owners 是另一个组合层。
这些职责契约既不等同于 7 个已训练的生物神经元模型，也不限定 HCSN 必须使用 7 个动力学状态。
HCSN 的三状态/群体分布/不应期内部结构应由动力学需要确定，向职责层提供稳定的输入输出接口。

## 实际可达的计算资源

已使用 HeptaRuntime 的固定只读 `host_health` 对 ai395、desktop、pocket4、
rog、x230 五个 Linux aliases 检查，均返回 authenticated=true、reachable=true。
没有执行 Mac Codex。仅 host 健康不等于 GPU 已预留或空闲。

Colab、Kaggle 是 ROG 上 `~/.local/bin/hepta-compute` 的 provider，
不是 `host_list` 中的 SSH alias。本轮官方
`evaluate --accelerator T4 --timeout 120 --json`
在 UTC 11:15:55.236414 完成：

| Provider / 账号别名 | 首次能力查询观察（UTC 11:15） | 当时的实际含义 |
|---|---|---|
| Colab / qiqian、sunfo、tomas | ready=false，AUTH_KEYRING_LOCKED | 原登录 keyring 的认证前提未满足 |
| Kaggle / qiqian | ready=false，ACCOUNT_OR_REQUEST_BUSY | 原账号/请求占用检查未通过，不能把它当作空闲 |
| Kaggle / sunfo | authenticated=true、ready=true，remaining_seconds=108000 | 可进入独立任务的官方计划检查；不是 GPU 分配保证 |
| Kaggle / tomas | authenticated=true、ready=true，remaining_seconds=108000 | 同上；这次能力查询没有提交任务、没有合并账号额度 |

Kaggle 声明的实际路由为 `SaveKernel.targetless-new-title.v1`，
同时 notebook_scope_ready=false、submission_ready=true。这里按实际部署合同记录，
不能套用早期公开 router 的不同 readiness 逻辑来否认或升级该结果。
本轮未自动轮换账号，也没有重复提交已有 unknown 请求。

### 已存在的原云任务状态

- `hcsn-colab-gpu-smoke-20261213-v1` 是先前 smoke，不是本轮新实验。
  本轮再次 inspect，确认 `RETIRED_REMOTE_ABSENT`。历史主动 release 的
  unknown/AUTH_KEYRING_LOCKED 仍保留；absent retirement 说明原资源在该官方观察下
  不再占用账号，不能把历史 release 改写为成功。
- `hcsn-adaptive-field-gpu-20261214-v1` 同样是本轮开始前已有的研究请求。
  本轮在 UTC 11:16:15–11:18:07 对**同一身份**做了一次
  `inspect → collect → inspect`。它仍为 `RECONCILIATION_REQUIRED`，
  原 submit 为 unknown / HTTP_ERROR；collect 返回 exit 2、
  `REMOTE_COMPLETION_UNCONFIRMED`。未取得数值数组、终态或资源释放证明。

后者的“未重发”是恢复动作的准确描述，**不是该科学方法的 FAIL 结果**。
没有样本、梯度或训练质量观测，就不能据此判断算法通过或失败。
控制进程的 succeeded / exit 0、完整 durable 日志，只说明这次观察流程已经结束。

### ROG 已有 Python / Torch

实际 import 已确认已有 `~/.venvs/rocm10/bin/python` 可加载：

| 项目 | 实测值 |
|---|---|
| Python | 3.14.4 |
| PyTorch | 2.13.0+rocm10.0.0 |
| NumPy | 2.5.2 |
| HIP build 字段 | 7.15.26333 |
| CUDA build 字段 | null |
| SciPy | 此 venv 的 package spec 未发现；系统 Python 有 SciPy/NumPy |

这次初始能力查询只导入包核对版本，没有探测或占用 GPU、没有安装环境、没有启动训练。
后续在明确冻结独立任务后完成了 CPU/GPU crosscheck 和受限 CPU 训练，结果见下文。
不能将 ROCm CPU 结果标成 CUDA/T4 结果。

## 当前 CLI 合同与独立实验

UTC 11:20:20 实际查询了已部署 launcher 的五个 `--help`，
完整输出及各自 SHA 保存在 `runtime_evidence.json`。
可用的官方序列如下，尖括号表示执行前必须冻结的具体任务文件和身份：

```bash
~/.local/bin/hepta-compute plan \
  --provider kaggle --account sunfo --accelerator T4 \
  --timeout 300 --request-id <new-independent-request> \
  --source <frozen-task.py> --artifact <result.json>
~/.local/bin/hepta-compute execute --request-id <new-independent-request>
~/.local/bin/hepta-compute inspect --request-id <new-independent-request>
~/.local/bin/hepta-compute collect \
  --request-id <new-independent-request> --max-bytes 65536
```

上述是已观测 CLI 合同，不是已执行的新实验。新任务必须有独立科学内容、源码、
输出和参数冻结，并由 plan 返回的当前能力决定能否执行。没有添加 `--internet`；
当前 task source 及其输入可在本地准备，不需要让 notebook 拉取未知外部资源。
对已有 unknown 请求的协调仍使用其原 request，不用这个新身份替代。

### 新 confined-flow crosscheck 的官方输入输出约束

新增的独立请求名为 `hcsn-confined-flow-crosscheck-20261214-v1`，科学目标是
对新 confined-flow 的 SSP 轨迹与梯度做独立 Torch FP64 对照，并记录有限执行成本。
UTC 11:29:31 对 sunfo/T4/300 秒的官方 evaluate 再次返回 ready=true、
authenticated=true、blockers=[]、remaining_seconds=108000，路由仍为
`SaveKernel.targetless-new-title.v1`。这一步未产生 plan、execute 或云分配。

本轮进一步只读核对了实际部署的 `v12-colab-live-capacity-6660` 源代码，
所有源文件摘要和引用位置存于运行证据。输入输出限制为：

| 项目 | 当前官方契约 |
|---|---|
| Task source | 绝对路径、非 symlink 的普通文件；非空 UTF-8；原始和 wrapper 后源码均不超过 2 MiB |
| Request ID | 1–64 个安全 ASCII 字符；当前新 ID 满足 |
| Timeout | 1–43200 秒；本任务计划使用 300 秒 |
| 输出 | 在原始 cwd 写入 `confined_flow_crosscheck.json`；安全相对 POSIX 路径；任务不得改变最终 cwd |
| 官方 manifest | router 在任务完成后生成 `hepta-execution-manifest.json`；任务自身不能占用该文件名 |
| 完整性 | manifest 绑定输出文件名、字节数和 SHA256，并要求所有声明输出存在；不接受 symlink 输出 |
| Collection | 普通 targetless 路由默认 64 MiB；仅 completed-target-adoption 路由另受 65536 bytes 限制 |
| 网络与可见性 | 不传 `--internet`；冻结为 network=disabled、private_notebook；脚本自包含 |

上节示例中 `--max-bytes 65536` 是调用者主动使用的更小收集上限，不代表 sunfo
普通 targetless 路由的硬限制。当前没有采用需要 Mac 签名的 completed-target-adoption 路由。

提交前须取得新脚本冻结字节及 SHA，再以 create-only 写入隔离任务目录、校验读回摘要。
plan 返回的源码摘要、账号、provider、timeout、artifact 列表、request digest 和 provision key
均须与此独立任务一致。之后只对该冻结身份 execute 一次；unknown 结果进入同身份官方
inspect/collect。提交前的历史准备状态为 `READY_FOR_FROZEN_SOURCE_NO_PLAN_NO_EXECUTE`。
该独立 v1 请求随后实际提交并进入 `COLLECTED`，provider 终态为 `ERROR`；当前回执保留了准备、执行与收集记录。
诊断 v2、CPU/ROCm crosscheck 的终态和科学结果分别见下文，基础设施 ready 从未作为科学通过证据。

## HIA：本轮已直接取回的真实合同

这次 `hia_read` 已成功返回完整 manifest、backend、target、lowering 内容。
重新按规范 JSON 计算三个 profile 的 SHA，均与服务返回值一致。
它弥补了先前研究记录中“live read 不可用、仅能匹配历史完整 payload”的观察缺口。

| 项目 | 直接观察 |
|---|---|
| Language catalog | `hepta.hia.program.v8` |
| Catalog SHA | `61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8` |
| Backend profile | `hepta.hia.program.direct-linux-x86_64.v1` |
| Backend profile SHA | `8014880ee9d746896b56ca255831d2722a47cc2a93364eb5a5ef70e4bad6c8ee` |
| Native target / ABI | x86_64-unknown-linux-gnu；SysV AMD64 LP64 scalar entries |
| External ABI | integer/bool scalar inputs；至多一个 scalar/unit result |
| Opcode 能力 | 整数、bool、buffer/chain、borrow/owner、分支选择、call |
| 原生 FP32/FP64、exp/log/CDF、tensor/matmul、AD | 当前 backend opcode 清单未声明 |
| GPU target | 当前 profile 未声明 |
| 编译选择 | fixed stack slots / scratch registers / source block order，profitability_passes=[] |
| 自举与完整 refinement | payload 中 self_hosted=false、universal_backend_refinement_proved=false |

HIA 可以在本构建过程中承担**可审计的数值程序/参数表达、候选构建、定点核、
状态及内存契约、显式机器计划与经过评估的版本切换**。
整数指令能够实现软件浮点、特殊函数近似和矩阵循环，前提是另行实现并核对误差、
导数和成本。当前合同本身没有这些训练 primitive；不能把“已有二进制浮点解析/打印”
当成已经具备 FP64 算术、CDF 或 GPU autograd。

面向 HCSN 的下一步原生化应绑定同一个数学算子、参数域、误差预算与 VJP/JVP，
依次对数值值、导数、边界保持和吞吐取证。权重编辑是否减少学习成本由完整任务实测回答，
不是由 HIA 语言替换或某个机器码片段推得。

## 后续实际计算：过程完成与科学通过分别记账

初始能力查询之后，已对新模型进行独立 CPU/GPU 数值检验、真实 BP 更新和两个前向导数优化对照。所有来源、失败与修正版本保留；provider 的 `COMPLETE` 或进程 exit 0 不代替科学门限。

| 实验 | 实际环境 | 科学结果 | 原始证据 |
|---|---|---|---|
| 新 Kaggle crosscheck v1 | sunfo，T4 intent，单次 execute | provider `ERROR`；旧包装器未暴露完整 traceback，不能猜测原因 | `results/cloud_crosscheck_receipt.json`、`cloud_crosscheck_v1_provider_log.json` |
| 诊断包装器 Kaggle v2 | tomas，T4 intent，单次 execute，同固定 provider collect 恢复 | provider `COMPLETE/COLLECTED`，科学 `error`：Torch `2.11.0+cpu`，CUDA unavailable，0 个 case 完成 | `results/cloud_crosscheck_v2_receipt.json`、`confined_flow_crosscheck.cuda.v2.json` |
| 同冻结算子的 CPU crosscheck | ROG，Torch `2.13.0+rocm10.0.0` 的 CPU FP64 | 10/10 case 通过 | `results/confined_flow_crosscheck.cpu.v1.json` |
| ROCm crosscheck v1 | ROG，AMD 8060S/gfx1151，HIP 7.15 | setup 前 LLVM 因临时目录配额终止，0 个 case 完成；预创建 JSON 仍为 `running` | `results/cloud_crosscheck_rocm_v1_receipt.json` |
| 仅修正任务 TMPDIR 的 ROCm v2 | 同一科学 source/cases/table，AMD/HIP FP64 | 10/10 case 通过；`cuda:0` 是 Torch 的 ROCm 接口，绝非 NVIDIA CUDA 验证 | `results/confined_flow_crosscheck.rocm.v2.json`、`.progress.jsonl`、`.device.json`、`cloud_crosscheck_rocm_v2_receipt.json` |

CPU crosscheck 也保留一次先前失败：本轮为 CPU 任务额外设置的 `HIP_VISIBLE_DEVICES=-1` 被已安装 ROCm 明确拒绝，初次进程在 setup 后以 exit −6 结束，完成科学案例数为 0。原错误、终态和源身份保存在 `results/cloud_crosscheck_receipt.json` 的 `cpu_fallback.previous_failure`。随后撤回这项任务追加的无效 mask，仍明确使用 `--device cpu`，同一科学源码 SHA `b12dd8c591bdb2f75eea695d6358a4ebf114bd0f1beeb3f5ec4f7d46172c3178` 才完成上述 10/10 检验。这是执行环境设置的修正，没有更改源、案例或科学门限；失败记录没有被最终成功覆盖。

Kaggle 客户端字段已额外审计：已部署 `hepta_compute_base.py:322–340` 将 `T4` 映射为 `NvidiaTeslaT4`；`kaggle_jobs.py:567–586` 设置 `enable_gpu=true`、`machine_shape=NvidiaTeslaT4`、private=true、internet=false。实际安装的 Kaggle SDK 纯序列化检查输出 `enableGpu:true`、`machineShape:NvidiaTeslaT4`、`isPrivate:true`、`enableInternet:false`，未读取凭据或访问网络。证据在 `results/kaggle_accelerator_audit.json`。这证明客户端意图没有丢失 GPU 字段；它不能证明 Kaggle 物理分配了哪张卡，也不能消除 CPU-only Torch 的实际环境问题。

sunfo 的 v2 首次 plan 曾返回 `ACCOUNT_OR_REQUEST_BUSY`。已完成 v1 的 lease 为 0；只读观察发现是另一 durable job 持有真实 flock，因此没有手工删锁、取消他人任务或覆盖原请求。`automatic_account_rotation=false` 只是工具不自动轮转的行为字段，不构成用户禁止其他已授权账号的规定。在原 v2 尚未创建 provider 身份时，官方 router 对显式选择 tomas 的同一新请求成功 plan；之后仅执行一次并按该固定 provider 收集。

ROCm 第一次失败有可核查的环境原因：只读 `Q_GETQUOTA` 显示 `/tmp` 与 `/dev/shm` 两个 tmpfs 的当前用户各只剩 **3072 bytes** 配额。`statvfs` 的全局剩余容量仍有十余 GB，不能据此断言当前用户可写。任务目录所在 ext4 未启用这些 tmpfs 配额，启动修正诊断时可用约 2.80 GB。因此后续诊断只把 `TMPDIR` 指向本任务新建的普通磁盘目录，未改 UID、未调 quota、未删除共享缓存；此后同一冻结科学源通过。变量合同见 [LLVM/Clang 官方命令指南](https://clang.llvm.org/docs/CommandGuide/clang.html#environment)，配额查询接口见 [Linux man-pages](https://man7.org/linux/man-pages/man2/quotactl.2.html)。

ROG operator host 的已声明接口允许受限进程，未声明另需 GPU 租约。GPU 检验设置 1 核 CPU、2 GiB 进程组内存上限、300 秒外限，未获取独占权。启动前只读快照显示 GPU busy 1%，同账号仅有桌面显示客户端；第二次在进程内另检查没有其他同账号 `/dev/kfd` 计算客户端。其他账号或不可读瞬时进程不在观察完整性保证内。实际训练与 GPU 数值检验串行执行，未停用其他任务。

### GPU 数值通过不等于本轮小任务加速

冻结成本协议为 batch 32、128 步 SSPRK3、FP64、一次 warmup、三次计时，包含输入张量构造、严格 stage/domain 检查、损失、`autograd.grad`、有限性检查及 GPU 同步。CPU median 为 **0.884089038 秒**；AMD/HIP median 为 **2.338759760 秒**，此实现的 GPU 约慢 **2.65 倍**。GPU peak allocated 为 101,026,304 bytes，peak reserved 为 102,760,448 bytes。这个严格检查的小批实现包含大量标量控制与同步，不能用它推断融合核、大批量或其他网络的性能，也不能隐去当前 GPU 更慢的事实。

## 三个共享参数的真实学习与前向导数对照

三项任务使用同一组 12 条训练/12 条留出合成轨迹、同一 teacher 与初值、同一冻结质量门限。监督覆盖全部 `(a,h,z)`，没有观测噪声。CPU FP64、1 线程、1 核、2 GiB，内部预算 240 秒、外部上限 600 秒，按顺序完成。每个 payload 均执行前冻结、create-only 上传并核对远端 SHA，每项都有完整进度、结果和回执。

| 方法与冻结预算 | 训练 MSE | 留出 MSE | 端到端秒 | 优化阶段秒 | 科学门限 |
|---|---:|---:|---:|---:|---|
| BP/Adam，128 次更新 | 1.059040376e-8 | 1.057482202e-8 | 56.395964 | 52.353330 | 通过 |
| 前向解析导数 LM v2，16 外迭代 | 1.549013650e-3 | 6.343543362e-4 | 12.065730 | 6.774936 | 质量失败，完整保留 |
| 失败后设计的有界 Gauss–Newton，16 外迭代 | 1.805381849e-22 | 1.968444321e-22 | 8.928148 | 2.597161 | 通过 |

证据为 `results/system_identification.cpu.v1.json`、`lm_identification.cpu.v2.json`、`box_gn_identification.cpu.v1.json`，以及各自 `.progress.jsonl` 与 `.receipt.json`。算法与独立数值复核见 `learning/` 的协议、源码与报告；本表只是实测回执摘要。

BP 完成 27456 次 RHS 和 36751 次 stage 检查，三个共享参数与固定物理初态的梯度检查均通过。BP 最终参数约为 `(0.41793962,0.90080343,0.000287509)`，teacher 为 `(0.3,0.9,0.0004)`：低轨迹误差不能当成一般参数可识别性的证明。

LM 使用独立 NumPy 前向切线，不使用 BP；42 次目标/导数评估、30 个候选、96768 次带导数 RHS、129528 次 stage 检查均计费。它仅把训练/留出误差降到原来的 80.29%/77.74%，不能凭耗时更短宣布同质加速。

有界 Gauss–Newton 保留 27 面 QP、真实投影候选步、预测/实际下降比及所有拒绝/停滞记录。16 次外迭代有 12 次 QP 尝试和实际候选、12 次接受；24 次目标/导数评估、55296 次带导数 RHS、74016 次 stage 检查均在成本中。最终参数约为 `(0.3000000113448,0.9000000001537,0.000399999984928)`。在这个固定三参数任务中它同时达到较低误差与较短实测时间，但它是在看见 LM 失败后设计的改进，并非预注册的普遍算法竞赛；没有系统搜索 BP 最优 time-to-quality，也没有计入整个方法研发过程。

这些结果支持新连续模型可经 BP 训练，也可在小维参数识别中使用前向导数优化。它们没有训练多层全隐藏矩阵，没有使用真实多模态任务，也不证明神经权重编辑能替代大模型预训练。

### 同一 NumPy 核的前瞻确认

为减少前述 Torch/NumPy 跨实现比较的干扰，另在执行前封存两组新的 teacher/input 任务，使用同一 NumPy 数值核比较离散 adjoint/Adam 与前向导数 box-GN。每个任务预先安排三次顺序交替的计时配对，总计 12 个方法实例，均串行执行；没有在看到确认结果后修改源、目标、门限或次序。

冻结 payload SHA 为 `204cf820a4f888d628cd59868379ba71a45a56f80d8ec1b51dca837bf504d31d`，manifest 为 `6279403009874409a68c28e71252cfe35be12e68269d3b1fdaa91b9fe08bfeb5`，protocol 为 `f1edfdd7eb6b5c07e59eb5f62feb277cd5bc9fe5f182c726aa0922e3ace9815f`。三个身份在远端执行前实际核对。现有 ROG CPU、1 核/1 线程/2 GiB、内部 480 秒/外部 600 秒；所有实例完成且科学总 gate 为 pass。

| 新任务 | 同训练及留出门限通过 | 配对端到端 Adam/box-GN 中位比 | 三对范围 |
|---|---:|---:|---:|
| moderate_excitatory | 3/3 对，6/6 方法实例 | 1.497088091 | 1.496139069–1.595955545 |
| inhibitory_fast_adaptation | 3/3 对，6/6 方法实例 | 3.019795754 | 2.929801690–3.052002677 |

完整 payload 从入口到完成结果耗时 **35.556037031 秒**，peak RSS 为 **42,070,016 bytes**。每个方法的计时从重新准备 field/table 与 train teacher 开始，包含 baseline、共同的前向/反向初始梯度检查、所有更新/候选/导数成本和最终 heldout teacher/baseline/final 评估。共享 Python/NumPy 导入、冻结输入读取和历史 Torch 梯度 preflight 单独记录；外部排队及方法研发时间不在方法比值中。历史 Torch 梯度、前向/反向导数与固定物理初态链式法则的 preflight 均通过。

原始 `results/prospective_confirmation.cpu.v1.json` 为 179,116 bytes，SHA `7d4ec2e53c15898773e7302bad055bbab5354511c2b655a93cb138582432bba7`；完整 progress 为 133,052 bytes/106 行，SHA `886606b0a68c9a05b100c2fa413be06b7f9a8bd7d46fb33c0f808258ea94a16b`。官方 64 KiB 分块读取绑定同一文件 version，逐块 SHA 与重组全文 SHA 均已验证，过程在 `.receipt.json`。一次只读分块 SSH 连接关闭按同一版本和 offset 恢复，未重复训练。

这一步支持两个新合成识别任务上同核、同门限的实测成本优势。三次重复是计时观察，不是三个新学习任务；总共只有两个新任务。该结果仍不证明一般优化器优越性、真实多模态训练、基础模型效率或从头权重编辑取代 BP。

## HIA 新恢复力原语的实际原生资格

当前整数 ABI 已承载一个新恢复力 `C(x)` 原语：Q24 的 `i64 -> i64`、49 个 Core 操作，保护核心严格为零、外侧饱和。Linux x86-64 后端实际生成 13720 bytes 共享库并执行 300 个冻结输入。两次实际 native run 的返回值分别对独立 Python 整数 oracle 核对，均 300/300 bit-exact；298 个实数点最大绝对值误差为 `1.430511471278706e-6`，低于固定 `5e-6` 采样门限。

说明、源到机器身份链、独立 oracle 和测量在 `hia/README_ZH.md`、`hia/hia_operations.json`、`hia/native_measurements.json`、`hia/verify_native.py`、`hia/native_qualification.json`。相同 artifact 放在 baseline/candidate 两个位置不能提供相对速度改进证据；正确性由实际 native 值对独立 expected 支持。Core admission 与 encoding_check 不代表整个语言或机器后端的普遍 refinement 证明。

retained measurement 全文已取回 20 页、1,129,001 bytes，SHA256 与官方 artifact 声明的 `a7b69f5f30044878908a9309d980789ab68e06e6bef36cf1cb19fd2edf4ccbb3` 一致。`hia/measurements.retained.json.gz` 保留原始字节，`hia/artifact_integrity.json` 给出全文与压缩文件 SHA。验证器先核对原始全文，再连接其中的实际 native 返回值与冻结整数 oracle；这项完整性缺口已经闭合，读取恢复没有重复执行候选。

此原语只处理加性恢复力，没有实现完整 Call/Put 场、自由边界、AD、时间积分或训练；未修改 HIA 分支、未切换 baseline、未 adoption。采样误差不是全实数误差定理，ctypes 标量调用成本不是网络训练成本。

## 平滑接收器的实际资格核验

新接收器使用 C1 二次饱和器和 **六步无裁剪 Newton 逆映射**，与此前干净接收器分开冻结。静态复核首先发现并修正了理想精确逆和有限 Newton 静态结论混用的问题：当前版本对理想逆证明静态完全保持；对实际有限六步的精确算术图，证明零噪声下盒内唯一平衡，并给出非零的边际偏移上界。全部迭代、投影核、自映射和收缩条件均显式检查。独立审查详见 `theory/SMOOTH_RECEIVER_STATIC_REVIEW_ZH.md`。

冻结 payload SHA `215552f4a090dd45b66e719f49a9cf8b080f01bb80e713b7caea8187014e3436`，83,057 bytes；protocol SHA `8c666cb8928126b99cf696866bf5c34440c6f17b6a3abeedfa9abe39d15b78d4`。执行前实际核对全部 11 个嵌入文件、本地版本和远端源。官方 ROG 以 1 核、1 线程、2 GiB、600 秒外限单次执行；科学 probe 26.125487562 秒，payload 26.280382452 秒，exit 0。此耗时只是资格核验的观察，未定义性能竞赛。

**24 项有理数检查和 11 项数值检查全部通过。** 有理数结果只解释冻结系数与六步图的精确实数语义；其极小 Newton 截断界不当作 CPU 舍入误差。零噪声有限逆的核心收缩上界为 0.513730355，所有盒内静态边际被约束在约 [-0.1,0.199773008]。任意外生噪声的证明仅使用接收值域和原输入预算维持状态盒，不宣称任意噪声下唯一平衡或稳定。

| 数值检查 | 最大观察误差或数量 |
|---|---:|
| 反解对独立二分 oracle | 4.884981309e-15 |
| 核心反解对原坐标 | 5.551115123e-17 |
| 局部状态 Jacobian | 1.863144972e-9 |
| 局部参数 Jacobian（按冻结尺度缩放） | 5.865996083e-9 |
| 局部噪声 Jacobian | 3.683906957e-9 |
| 完整 SSPRK3 轨迹的初态梯度 | 5.009406778e-11 |
| 完整轨迹参数梯度（按冻结尺度缩放） | 8.283860967e-11 |
| 域检查 | 16 个图/参数/噪声案例，98,304 个阶段状态向量 |
| 域检查中的实际逆映射求值 | 196,608 次 |
| 全域案例访问到的最大反解 residual | 1.776356839e-15 |

全部 16 维初态坐标和 4 个参数的轨迹导数均按冻结四阶中心差分检查，状态/参数扰动时噪声保持固定。极端消息噪声幅度覆盖到 1e300；饱和平台上的零导数属于该模型本身。数值有限案例不代替全域证明，也不提供闭环长期误差界或梯度始终非零的保证。

原始证明、probe、进度、执行 manifest、完成回执全部完整取回：

- `results/smooth_receiver_bounds_v1.json`：13,166 bytes，SHA `638b035bf05f72a9aebdd7ff68bcb0a54f12f2dda7457d4d1e07df67c604dbdf`。
- `results/smooth_receiver_probe_v1.json`：28,561 bytes，SHA `c244424e9bbf5ae0028b06804d41b1f40a92098872ba2c635491c652d7560a35`。
- `results/smooth_receiver_probe_v1.progress.jsonl`：19,515 bytes，SHA `56b79622927c2003811ed8aed97fa7a68860a25e450b1bb260a12de19a385273`。
- `results/smooth_receiver_payload_manifest_v1.json` 和 `smooth_receiver_payload_completed_v1.json` 保留源身份与执行输出 SHA；本地已逐项核对。
- `results/smooth_receiver.cpu.v1.receipt.json` 和 stdout/stderr 记录官方单次进程身份、终态及一次只读 SSH 读取恢复；没有因读取中断重算实验。

## 非线性轨迹实验的启动与终局记录

`theory/causal_spiking_v1/execution_manifest.json` 是源码在启动时 create-only 写入的身份与环境快照。其中 `completed=false` 刻意保留为当时状态；该文件没有承担后续终态更新职责，也没有被改写成最终成功。

终局由同目录的 `summary.json` 给出：`numerical_case_count=30`、`numerical_verification_pass=true`、`failures=[]`，并列出 33 个案例或比较文件的 SHA256。本轮收录审查已确认这 33 个文件全部存在且 SHA 匹配。数值终局、启动清单和运行协议的身份各自保留；读取方应使用 summary 判断这一实验是否完成，不能把启动清单中的 false 当作仍在运行。对应索引在 `results/runtime_evidence.json` 的 `causal_spiking_artifact_lifecycle`。

## 完整阶段可观测下的矩阵与速率直接辨识

新增 `stage_operator_v1` 是一个条件辨识实验：观测每次 SSPRK3 的三个实际 RHS 状态及下一状态，已知金融场、边界幅度、外部驱动和接收噪声；拟合接口不接收 teacher 权重或速率。先由两组标量回归辨识 eta 与 alpha=eta*kappa，再解多输出线性最小二乘辨识完整物理 W。程序不调用反向 BP 或参数 Jacobian，也不把该观测合同扩展为普通语义任务训练。

冻结 payload SHA `e5fce4d0e942345c4da37752cca69da766736f61e557f0676cc4f2096404274e`，58,438 bytes；协议 SHA `56e630897bfa9372d3d820694ae9cc10ead27f76295d5c5259a7ff81bf32d466`。8 个嵌入文件、本地源及远端源均在执行前逐项核对。官方 ROG CPU 使用 1 核预算、1 数值线程、2 GiB、600 秒外限，单次执行完成，3/3 案例全部通过且 errors=[]。

| 案例 | 辨识参数数 | 设计矩阵条件数 | 最大 W 绝对误差 | 留出检查点最大状态误差 | 条件拟合秒 / 单案例窗口秒 |
|---|---:|---:|---:|---:|---:|
| 4 单元，清洁消息 | 18 | 1.794846 | 6.66134e-16 | 2.46331e-16 | .019536 / 1.094708 |
| 16 单元，清洁消息 | 258 | 6.089621 | 7.63278e-16 | 4.71845e-16 | .052855 / 1.268802 |
| 16 单元，饱和消息 | 258 | 704.660475 | 9.23220e-15 | 4.44089e-16 | .052580 / 1.212134 |

每例采集 24×32=768 次转移、2304 个实际 RHS 阶段状态；留出使用新的 8 条初态/驱动轨迹各 128 步。所有阶段重放、秩、参数域、权重预算和留出门限均通过；刻意构造的秩不足观测集被拒绝。两个 16 单元案例分别辨识 256 个 W 元素及两个速率，边界幅度仍是已知量。饱和噪声幅度为 1000，拟合期间噪声已知；没有把输入噪声当作观测标签噪声。

probe 记录 3.583481997 秒，payload 记录 3.724749585 秒；这些是进程内资格核验成本，未计排队、启动及产物回收，也没有进行 BP 速度比较。观测采集、拟合（含完整阶段重放）、留出 teacher/student/baseline 和保存分别记账。此结果不能证明只有稀疏轨迹标签时也能一次解出 W，更不等于无 BP 语义预训练。

完整产物位于 `results/stage_operator_v1/`：3 个观测 NPZ、3 个案例 JSON、execution_start、summary，以及 payload manifest/completed、stdout/stderr 和 runtime_receipt。4,029,536 bytes 的传输 ZIP 经 62 个固定版本块取回，全文 SHA 为 `dff70f7975be266b054cfa323dc979c6a76dad9d5cb0063f7f3e83ab475ef11e`；8 个 ZIP 成员的大小和 SHA 全部与完成清单相符。ZIP 只保留在工作临时目录，仓库保留原成员。3 次只读块读取中断按相同版本和偏移恢复，没有重复科学执行。

终局 `summary.json` SHA 为 `365b92f42335fcbadc373480d02db43f9a7032d5b12c8bf94d2613fe74ac115a`。另由 `learning/stage_operator_euler_review_v1.json` 使用独立第一 Euler 阶段关系与接收投影/二分反解复核，3/3 案例通过；它没有重跑 teacher 或留出实验。

## 普通轨迹监督的四态实际学习：共同质量验收未通过

另一个独立任务只以四个声明时刻的物理 `(a,h,z,w)` 作为监督，不向优化器提供 SSPRK 内部阶段、单步增量或 teacher 参数。使用同一个实际六步 Newton 接收器、相同 NumPy 场与 SSPRK3 导数，学习两个互连单元的四个共享参数；训练和留出各 4 条不同初态/驱动轨迹，每条 32 步。已知边界消息扰动既包含小幅噪声，也包含饱和输入；标签来自同一模型且无观测噪声。

冻结 payload SHA `ad53d488af9d254e5f61458cbc891f1985dec59640e4805756618c135279bcde`，103,011 bytes；protocol SHA `9ca200cbc9a3b9d7fe9ba918a3ff84512fe80afa0f7c9bc6c9d7e1de80ebed34`。执行前核对全部 14 个嵌入源。源 manifest SHA `ce61a3d042416ea9c2a0ab8b64e0b645ed6d1ce6386c75cfc29cfff475af153b` 与远端写出 manifest SHA `4ea78c8ea7d736885877190e94a0139ab3822426411cebbd94c29d94604add36` 的区别仅为 JSON 键序；对象、各文件身份和预先重建的远端序列化均一致。

官方 ROG 以 1 核预算、1 线程、2 GiB、600 秒外限单次串行运行 Adam 与四维 81 面 Box-GN；没有与其他本轮 ROG 科学或取证任务并行。每方法训练窗 210 秒、完整预算 240 秒，整体预算 540 秒。实际 payload 14.803636664 秒，峰值 RSS 40,611,840 bytes；进程 exit 1，科学状态 **quality_fail**。这次是按预定门限拒绝结果，没有执行异常或预算耗尽。

| 方法 | 已完成更新 | 训练归一化 MSE | 留出归一化 MSE | 方法完整窗口秒 | 科学验收 |
|---|---:|---:|---:|---:|---|
| 离散 adjoint/Adam | 6 | 1.821538814e-5 | 5.907176064e-5 | 6.374555330 | 留出绝对 MSE 门限失败 |
| 前向导数 Box-GN | 2 | 3.383476238e-7 | 7.766750774e-7 | 3.737180845 | 全部门限通过 |

共同绝对 MSE 门限为 2.5e-5，且误差须不超过初值的 10%。Adam 在第 6 次更新满足训练停止条件；随后留出绝对 MSE 超过固定门限，相对门限仍通过。Box-GN 满足训练与留出全部条件。QP、初始有限差分预检、首末前向/反向梯度、完整计数、实际阶段状态域、同 teacher/初值及时间预算检查均通过。

因此 `qualified_single_cost_comparison=false`，本任务没有输出同质量耗时比值，在该原冻结任务内没有调整门限或继续 Adam 直至看到留出通过。两方法都未精确恢复教师参数：边界幅度的相对误差分别约 −3.686% 和 −5.357%。这项记录支持实际四态学习路径能够执行，并给出明确的预定验收失败；它不支持稳健优化器优势、准确参数恢复、真实多模态训练或基础模型训练声明。

完整结果 `results/smooth_identification.cpu.v1.json` 为 43,550 bytes，SHA `a9fac02ff8aa8cbc41f0123072e95b8b51367bc0b64274341b7195fff751b83e`；完整 progress 为 29,736 bytes，SHA `7e9f03229fd537319cfbca870dbe86e7da349d6ffb0813071422bc7f2f4019a9`。远端 manifest、payload_completed、stdout/stderr 和官方执行 receipt 均已保存，完成清单逐项 SHA 与本地原字节一致。结果与进度已交独立审查，历史三态实验和完整阶段辨识结果均不替代这项四态质量失败。

## 四态 BP 的固定 128 步后验修复

在保留前一任务第 6 步留出失败之后，另行冻结一次停止规则修复：维持原模型、四条训练轨迹、teacher、Adam 日程、参数域与质量门限，取消训练门限触发的早停，固定完成 128 次更新并且只选第 128 步。训练期间记录首次满足训练门限的位置，仅用于诊断，不选最佳检查点。另生成 12 条新的留出轨迹，全部在优化结束后才计算；它们没有参与更新或停止判断。这是看见旧失败后的协议改进，不能改写为最初实验即通过。

冻结 payload 为 125,408 bytes，SHA `4104b6ada4160c7fda5b72d9c8122152471f1b3e5a8c04e9b554d0d9d8a406cb`；protocol SHA `740305cceaf4a489ae34eae932293f612f8ca33001fd4c8acdc4eca2386d1c24`。执行前核对全部 16 个嵌入文件与远端源。源 manifest SHA `0d45ffca4c46ec12815a5f05429fa2afe3cde50a98d2b4668f664670194d1e85`，实际写出的 manifest SHA `4155bd724e06f36d202ad5f5e6816c876c0e278ad0cb426bbc8f6cb14ca455b1`；二者对象相同，字节差异为归档键序，远端序列化已在提交前核验。

官方 ROG CPU 单次执行，1 核预算、1 线程、2 GiB、600 秒外限，无并行的本轮 ROG 计时任务。进程终态 succeeded/exit 0；科学状态 pass，14/14 检查通过，128 次更新全部完成且仅选择最后一步。原始训练 teacher 字节 SHA `6f233ce4b63ef669294cd8b137d78549c91d020e599c7dcce6218c848061b274` 与旧任务一致。

| 指标 | 训练集 | 新的 12 条留出轨迹 |
|---|---:|---:|
| 最终归一化 MSE | 7.377510265e-8 | 3.779540911e-7 |
| 最终归一化 RMSE | 2.716157261e-4 | 6.147797094e-4 |
| MSE / 同集初始 MSE | 1.218974667e-4 | 2.921632441e-4 |

最终四个参数为 `(0.2799560030, 0.8986333543, 0.00040883587, 2.0018705755)`，相对 teacher 的误差约为 `(-0.0157%, -0.1518%, -2.6581%, +0.0935%)`。这次通过的是冻结轨迹质量门限，边界幅度仍未精确恢复。

实际记录 16,640 次带导数 SSPRK3 步、1,280 次纯前向步、49,920 次局部导数调用、107,520 个阶段状态向量、207,360 次逆映射与 1,244,160 次 Newton 迭代。全部更新及反向导数耗时 85.675414568 秒；从方法准备到新留出评估完成为 89.859542333 秒；包含导入与共同梯度预检的结果总窗口为 94.397731576 秒，payload 完成回执为 94.402249798 秒，峰值 RSS 39,161,856 bytes。排队、远端启动、读取和方法研发未包含在这些进程内时间中。

原始结果 `results/smooth_adam_repair.cpu.v1.json` 为 187,558 bytes，SHA `962064ce88cce9aae7d36229f4269e3e8ad04df522a7f80365d872ac2a4a41b6`；完整 progress 为 137,661 bytes，SHA `5363a529e794b0134efd0016ff6304c0462f371ab9cbf24f7ab1499addda562f`。两文件共 6 个固定版本分块均已校验，并与 payload_completed 的全文 SHA 一致。manifest、completed、stdout/stderr 和 `.receipt.json` 全部保存。未改写原 6 步 quality_fail，也没有把此次 128 步和旧 Box-GN 的耗时组成同质量比较；`same_quality_optimizer_speed_comparison_performed=false`。

独立复核 `learning/smooth_adam_repair_independent_review_v1.json` 已逐条重放 128 次更新、梯度、动量和最终新留出观测并通过；原前 6 步序列完全保留。该复核没有再做优化或重新挑选检查点，重放时间不算作训练成本优势。

## 首次事件时间的实际离散伴随训练

下一项独立冻结任务直接监督首次向下穿越 `x=0` 的事件时间。模型为一个实际四态 `SmoothNoisyFlow` 单元，使用相同有限六步 Newton 接收器和 SSPRK3；eta、边界幅度与 kappa 固定，只学习 gain。teacher gain 为 0.18，初值为 0.05；两个训练恒驱动和两个不同的留出恒驱动事先声明。固定物理初态在不使用 teacher gain 的条件下准备。训练步长为 1/128，最长 512 步，目标是首次实际离散端点跨越的线性插值时间。

事件导数由两个端点对插值时间的解析系数注入，然后沿真实 SSPRK3 的 A/B 图反向累积。每个事件都检查端点内插位置与实际左端、内插点、右端向下速度；有限差分要求所有扰动仍属于同一个首次跨越区间。优化固定 16 个外迭代，投影 Armijo 候选逐个重新计算实际事件目标，拒绝的候选和发生的事件区间全部保留。留出标签、留出梯度检查与连续流参考均在固定训练结束后才计算。

冻结 payload 为 69,674 bytes，SHA `446a83f6f793560d6c3789d7439b74618d956ec8421c6b65c77dedd6a720331d`；protocol SHA `1e50152c2311cc4bd47c8ea68156142d95acfdcd8a7f0375a0cf03451e56af5c`；manifest SHA `ec823ce1f3b03fe33ecac0ea24c6c292b40489a3a6b48cbafb86e705ad1d2bf6`。9 个嵌入文件、本地源和远端源逐项吻合。原 Torch venv 不含 SciPy；只读导入检查确认已有系统 `/usr/bin/python3` 可用，因此使用 Python 3.14.4、NumPy 2.3.5、SciPy 1.16.3，未安装包或修改冻结程序。该环境选择记录在官方 receipt，依赖检查没有运行 teacher/student 轨迹。

官方 ROG 使用 1 核预算、1 数值线程、2 GiB、600 秒外限，内部协作截止 550 秒，在修复任务终态并收回之后单次执行。官方 succeeded/exit 0；科学 `complete=true, all_pass=true`，**14/14 检查通过**。固定 16 次更新全部完成：32 个 Armijo 候选中 16 个接受、16 个拒绝，没有停滞占位、缺失事件候选或线搜索耗尽。全部已接受步长为 0.5，训练损失单调下降。

| 项目 | 实测值 |
|---|---:|
| 最终 gain | 0.18000002664171302 |
| gain 绝对误差 | 2.664171303e-8 |
| 训练事件时间 RMSE，初值 → 最终 | 0.196826636 → 4.648764004e-8 |
| 留出事件时间 RMSE，初值 → 最终 | 0.153194112 → 3.552707343e-8 |
| 训练 loss / 初始 loss | 5.578369287e-14 |
| 全部实际事件 adjoint/forward 最大差 | 4.884981308e-15 |
| 8 个 gain/驱动检查的四阶差分最大误差 | 3.087384126e-9 |
| 初始事件 loss 梯度差分误差 | 2.696884938e-10 |
| 普通/加密连续参考的最大事件时间差 | 2.800493171e-11 |
| 离散插值时间与加密连续参考最大差 | 2.365589073e-6 |

训练后连续参考以相同有限 N6 RHS 的 DOP853 稠密解配合 Brent 求根，普通和加密容差分别执行；这只是独立于训练目标的 binary64 数值参考，未用其事件梯度训练，也不是区间事件包络证明。有限差分与离散伴随的比较限定于固定首次事件区间；候选实际重算支持本实验跨区间的优化执行，不给任意事件序列的全局可微性结论。

完整离散研究记录 144 次 rollout、7,461 次带导数 SSPRK3 步、17,887 次纯前向步、152,088 个阶段状态向量。加入独立连续参考后共 48,786 次参考 RHS、147,645 次逆映射和 885,870 次 Newton 迭代。训练优化窗口为 53.279871039 秒，整个科学研究窗口为 106.266675534 秒，payload 完成为 106.502743658 秒；包含所有候选、差分、留出和连续参考成本，未包含外部排队、启动与回收。本任务没有性能对照或速度优势声明。

完整产物位于 `results/event_time_v1/`，包含 25 个原 ZIP 成员、manifest、payload_completed、stdout/stderr 和 `runtime_receipt.json`。传输 ZIP 为 149,798 bytes，SHA `4af719a5482715a9be6226aebc536cc02c259b21dd021159e4e6a424b991fd3c`；3 个同版本分块、全部 25 个成员和 summary 内列出的 24 个前序文件 SHA 均匹配。ZIP 只留在工作临时目录，仓库保存原成员。summary 为 329,673 bytes，SHA `e912f03d21a2e0bc723ccab85abbeaf2a8bf9d1d6bc028527f1854bfcd932a72`；83 条完整 progress 共 312,348 bytes，SHA `ddf9f2ab0a7211b3a59c40e4ee24c1d5fb89e8463aa6d25dc4622a9022ea6ff6`。

这项任务证明一个明确配置下的首次事件损失能够沿实际离散计算图训练，并通过事先冻结的留出及连续参考验收。它没有加入 reset、refractory 或多事件序列，不是自然数据的脉冲识别任务，也不证明一般 SNN、Transformer 或全模态模型的效率优势。

## 本文件覆盖的最终范围

本文件覆盖静态接线、官方云请求协调、CPU/GPU 实际数值结果、受限训练过程与 HIA 原生子算子证据。旧 qiqian adaptive-field 请求仅按原身份 inspect/collect，保留最后一次未确认状态；新科学任务不作为原 unknown 的换身份重试，也不把不重发旧请求写成科研失败。所有新任务的 terminal/provider/scientific 状态分别存档。未使用 Mac、未占用 pocket4、未安装模型或包、未修改正式额度和访问策略。

