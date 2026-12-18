# 云计算与 HIA 实际支持范围

观察日：用户时区 2026-12-13；UTC 原始时间保留在回执中。

## 已完成的实时查询

ROG 已部署的 `hepta-compute evaluate --accelerator T4 --timeout 120 --json`
于 `2026-12-14T01:23:42.123217+00:00` 返回成功，耗时 13.527 秒。
三个 Colab 账号别名与三个 Kaggle 账号别名都返回 authenticated / ready 为 true。
Colab 账号 qiqian、sunfo、tomas 的 active_runtime_count 都为 0，
allocation_blockers 为空，T4 eligibility 和 profile binding 均通过。
Kaggle 对应的 remaining_seconds 为 103866.801、108000、108000。
这只是分配前观察，不证明已分配 GPU 或已执行科学计算；不能合并账号额度。

当前 ChatGPT executor 和 x230 未安装这些 cloud launcher / account map；
真实入口在 ROG。本次只读查询没有分配资源、提交 notebook 或中断其他任务。

### 原始任务与输出

| Host | 原始 durable job | 终态 | stdout 字节 | stdout SHA-256 |
|---|---|---|---:|---|
| rog | 1a27225bf4b-10ced-15918 | succeeded / exit 0 | 3516 | f6102d62758f381ccf0a4724287794ae5b1e61b8e8e6c86cafcbf3f1ac599f14 |
| x230 | 1a272253ad0-10ced-15915 | succeeded / exit 0 | 273 | 717ef0208bf260fc5967118085f8eef94ef2bb9a05ccb93a32bc350c8960f040 |

两者的 output_complete、output_durable、terminal_publication_confirmed 均为 true。
`process_read` 出现 SSH helper 255 / connection closed；使用原任务 stdout 文件的
`read_multiple_files` 成功取回完整字节、文件版本和 SHA。没有因此重跑任务。
`process_start` 实际要求绝对可执行路径，使用 `/usr/bin/python3` 成功。

## 部署与公开源码的差异

审阅的 hepta-runtime source tree 是
`71cd458a91e8e963c616c0cbe1512ca48743e53d`，包括
`tools/cloud-compute/{README.md,router/hepta_compute.py,colab/README.md,kaggle/README.md}`。
其中公开的 Kaggle 0.1.8 / router 0.1.1 要求完整 notebook ownership readiness。
实际部署却返回 notebook_scope_ready=false、submission_ready=true，
submission_route 为 `SaveKernel.targetless-new-title.v1`，同时 ready=true。
不能将旧源码 guard 描述为当前部署失败，也不能将旧源码审计结果自动用于该新 route。
本次实际 GPU 验证选择已就绪的 Colab；Kaggle 新 route 另需审核部署源码与摘要。

Colab 原任务按稳定 request ID 绑定 source SHA、账号、runtime、kernel 和 runner；
不接管已有 runtime，不重放未知提交。公开 profile 的单任务上限为 600 秒。
router collect 会在验证并保存输出后释放该任务拥有的 runtime。
长期研究应以有明确目的的有限实验迭代，不用人为延长单一任务充当研究时长。

## 当前 HIA 合同的准确范围

实时 `hia_describe(section="backend")` 完成，声明：

- language catalog：hepta.hia.program.v8，SHA-256
  `1b2680291060df62d51179b38628fbbc9e7a1af30e17990e4e120502af2b5d32`。
- backend profile SHA-256：
  `8014880ee9d746896b56ca255831d2722a47cc2a93364eb5a5ef70e4bad6c8ee`。
- catalog SHA-256：
  `61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8`。

新 hia_read 观察返回 HIA_OBSERVATION_UNAVAILABLE / publication_invalid，不能记为成功。
但独立重新计算了 Hepta 工作树中已保留完整 backend content 的 SHA，
以及 docs/hia-opcode-catalog.v8.json 的规范 JSON SHA，均与上述实时声明完全相同。
证据 JSON 包含完整匹配 payload 和指令名，故以下判断绑定到该 declared profile，
并非推断所有可能的 HIA 实现。

| 能力 | 该合同实际支持 |
|---|---|
| Target | x86_64-unknown-linux-gnu |
| ABI | integer/bool scalar inputs，最多一个 scalar/unit result |
| 核心类型 | 整数、bool、unit、buffer、chain、readbuf、mutbuf |
| 原生 FP32 / FP64 算术 | catalog 没有浮点类型或算术 opcode |
| exp / log / sqrt / erf / normal CDF | 没有相应 primitive |
| tensor / matmul / 矩阵分解与求解 | 没有相应 primitive 或矩阵 ABI |
| 自动微分 / VJP / JVP | 没有相应 primitive |
| GPU target | 该 profile 没有声明 |
| 直接生成机器码 | 有此受限 x86-64 profile |
| self_hosted | 该 backend payload 明确 false |
| universal_backend_refinement_proved | 明确 false |

整数指令可以构造定点、软件浮点、特殊函数近似、矩阵循环和手写导数，
但需要实现和验证，不能当作现成浮点训练后端。
现有源码中的 binary64 解析与最短打印组件是转换/格式化能力，
不是 CDF、矩阵乘、反向传播或 GPU kernel 的证据。

HIA 当前适合提供程序/参数契约、候选身份、内存和 ownership、
定点算子原型、显式机器计划和受限机器码验证。
HCSN 方法效果应先由现有数值实现与公平实验验证；HIA 原生化随后对同一算法
提供值、导数、精度和速度的对应证据，不能用语言更换代替方法有效性证明。

## 实际 GPU 结果及尚未闭合的外部阻塞

实际分配和执行已经完成，不能继续把云算力记成“未尝试”。同一任务拥有的 Colab
T4 runtime 完成了独立 smoke 和两次限定输入传输。原始 router request 为
`hcsn-colab-gpu-smoke-20261213-v1`，provider request / provision key 为
`hc-1ec36174d74ec23ff77f9d0494dcc5c3db91bf2b`。账号仅使用别名 `qiqian`。
分配前该账号 active_runtime_count=0；回执确认 owned_runtime=true、owned_kernel=true，
runtime_submit_attempts=1、kernel_submit_attempts=1，没有接管既有会话。

### 真实 CUDA smoke 已通过

`colab_gpu_smoke.py` 的原始源码 SHA-256 为
`eed0f964f34b784c5bf50272bad73dffa83d200a6521875bfd02bd3aca9b26ec`。
原 adapter job 为 `f02a6cb5-f5d4-4496-9923-231285d0aa9a`。
云端回执确认 succeeded / exit 0 / cloud_execution_stopped=true。
实际产物已通过官方 fetch 和本地 SHA 验证，完整保存为
`colab_gpu_smoke_result.json`，1720 字节，SHA-256 为
`aceb3ae1f51396f7f68873ecef1044f1a0a7f06167d9ea53d29642d44520e2e9`。

| 观察项 | 真实产物值 |
|---|---|
| GPU | Tesla T4，compute capability 7.5，40 SM |
| 显存 | 15,637,086,208 bytes |
| Python / PyTorch / CUDA runtime | 3.13.18 / 2.14.1+cu130 / 13.0 |
| FP64 矩阵平方损失反传与解析梯度 | 最大绝对误差 0，门槛 1e-11 |
| FP32 同一梯度检查 | 最大绝对误差 0，门槛 3e-5 |
| normal CDF 一阶导数 | 257 个 [-8,8] 点，最大绝对误差 5.551115123125783e-17，门槛 1e-12 |
| 脚本记录耗时 | 4.142242431640625 秒 |

这些是设备、矩阵链式法则和 CDF 导数诊断；没有多模态任务、模型质量、训练提速或
HIA GPU 后端结论。保留证据为 `colab_smoke_execute.receipt.json`、
`colab_contact_stage.receipt.json` 和原字节产物。

### C1 双通道 contact 诊断：输入传输完成，科研计算未开始

独立准备的 fixture 为 340175 字节，SHA-256
`f88200bce744a3506a8e7ed96ee1f48ebff9606e57002bfd79fa094c70fafce5`；
原 `cloud_contact_check.py` SHA-256 为
`fbfebb8408a6164ea20b92f4b17adcc3bcc1c6c4c94f0f984940085520c0a52c`。
未缩减样本、未放宽精度门槛、未改动 80 步默认诊断。

部署单段代码上限为 262144 UTF-8 字节，因此通过官方已绑定 profile 顺序提交两段
输入任务，分别验证 170088 / 170087 字节分块，再验证拼接后完整 fixture 的 SHA。
两个云端 job 均 succeeded / exit 0 / cloud_execution_stopped=true：

| 步骤 | 原 job ID | 产物 SHA-256 |
|---|---|---|
| 分块 1 | 6fe57bb6-10d7-4885-85a4-b07232a7d8b5 | ea6cb66ff5b12d66a11132fc047d5d1c28955f2ea583d246d4b87516a266ffca |
| 分块 2 与完整 fixture 校验 | 892948c1-0c4e-44b7-91be-f7533aac40ee | 9283caa96a38a5029b00f4ba9a449013d0178ecbb4320788139ec215e308e743 |

两份 `colab_contact_part*-upload_receipt.json` 保持原始字节。
来源及分块源码摘要见 `colab_contact_input_manifest.json`；完整提交、运行、取回回执
见 `colab_contact_transfer.receipt.json`。三个后续 job 绑定到同一个原 runtime / kernel / session，
没有增加 GPU 分配。

第三个原 job `38e9de9d-f755-4554-8b27-ab9f88649d34` 已本地入队，随后官方
`run --job-id` 在执行前返回 `AUTH_KEYRING_LOCKED`。只读原 job 状态确认
queued、submit_attempts=0、dispatched_at=null、cloud_receipt=null。
对该同一 job 进行一次官方重试仍返回相同错误，没有复制 submit 或换账号。
因此 **contact CUDA 前向、真正反传、FP32/FP64 比较和 teacher 诊断均未执行**，
不得将 smoke 的 PASS 代替这项科学结果。证据见
`colab_contact_reconcile.receipt.json`、`colab_contact_auth_retry.receipt.json`。

### 清理已尝试；runtime 释放尚未确认

原 queued contact job 已通过官方 cancel 成功取消：state=cancelled、
submit_attempts=0、local_only_cancel=true。这里的 local cancellation 不等于 runtime 释放。
随后对原 router request 执行官方 collect，已完整验证、保留 smoke 产物和日志，
但 release 阶段同样返回 `AUTH_KEYRING_LOCKED`。
`2026-12-14T01:48:57.275324+00:00` 的原 request inspect 仍为 REMOTE_TERMINAL，
release effect 为 **status=unknown，error_code=AUTH_KEYRING_LOCKED**。
当前不能声称 runtime 已释放，也没有留置人为延时、保活或长训练脚本。

之后在 `2026-12-14T02:27:16.610210+00:00` 完成了一次同一原请求的官方 `inspect → collect → inspect`。结果仍为 `AUTH_KEYRING_LOCKED` 与 release `unknown`，新增科学执行、新分配、新 cloud job 都为 0。原始清理回执不变，新增 [后续回执](colab_cleanup_followup.receipt.json)；没有安排自动循环重试。

清理过程中还遇到一次 ROG 控制进程 launch_unknown；原 remote job 目录不存在，
随后用官方 `process_retire_unobserved` 对该精确 digest 建立不可重启的 fence。
回执明确历史执行仍 unknown，不把 fence 当作业务效果撤销。后续清理使用新的核验操作，
先读原 Colab job 再取消、collect，没有重新执行科研任务。全部见 `colab_cleanup.receipt.json`。

该锁由部署认证代码的 Linux SecretService collection.is_locked() 检查报告，
恢复需要 owner 在 ROG 的既有桌面会话中解锁原登录 keyring；不需要把口令或 token
粘贴到聊天，也不应改成明文保存、绕过检查、轮换账号或新建授权身份。
解锁后首先复核 **同一原 router request** 的 inspect 和 collect / 官方释放协调结果，
确认 owned runtime 的 release 后再安排新的有明确身份的科学任务。
已取消的 contact job 不应原地改写或伪装成成功。
