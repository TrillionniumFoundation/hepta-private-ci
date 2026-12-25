# 动态流动性场 GPU 资格验证：冻结实现及运行阻断

截至 2026-12-14 08:53 UTC，本轮已完成源码、独立打包器和两次只读审稿，CPU 前置资格已有 23/23 通过。**本轮尚未取回任何 GPU 科学结果；Kaggle 的单次提交效果仍为 unknown，不能宣称 CUDA 通过或资源已经释放。** 这与前一轮静态/向量化 GPU 结果是不同的作业。

## 冻结的科学内容

`adaptive_field_cloud_protocol_v1.json` 的 SHA-256 为 `78334932a666418c150ecb2da6f6b0f6ba488cc181c6cc3b5a67e8a7067b658e`。协议的数值预算、输入、图和 300 秒时限均未修改。

- 三种 FP64 实现：原始 Green 求积核、degree32 向量化核、冻结的 liquidity field。
- 2,048 个新随机点加 15 个边界/接触点，共 2,063 点；保存 b/A/R 和对 ell/x 的全部一阶 Jacobian。GPU 共同域为 x∈[-.1,.3]，不把 CPU 扩展负侧域自动迁移到 GPU。
- 128 个样本、两个三状态单元、12 步 RK4、dt=.02。每个阶段用当前 z 重新计算 ell；一次参数准备取得 b，再计算 x=a-b。七个其他物理参数固定。
- 原核在基础 theta 下构造一次共同绝对初态，此后固定并克隆。实际微分坐标是 3 个共享 theta 和 768 个独立绝对初态坐标，未加入优化器。
- field 的 b 显式加上 log(table_B0/original_B0)，并将校正后的 b 传入 channels；两个 B0 与常数偏移都在实际结果中记录。
- 所有科学检查通过后才计时：两种模式、每种实现每模式 3 次预热，正式测量为全部 6 个排列轮次，每次都包含动态准备、原有 guards、完整 RK4/损失及相应 BP。静态表上传耗时/显存另记，速度不是通过门。

计划取回的 `adaptive_field_cloud_arrays.npz` 包含逐点值/Jacobian、全部离散轨迹、48 个 RK4 阶段的状态/ell/b/A/R/x，以及 theta 和初态梯度；JSON 与 NPZ 打包为一个 ZIP。当前没有用空数组或历史结果伪造这些科学产物。

执行前另记录了更严格的最终收集条件：从原始数组核对每种实现、所有样本和两个单元的 **最小** |b_terminal-b_initial|≥1e-6。冻结 harness 本身使用最大变化门并同时报告最小值；这一额外条件在执行前声明，不修改原协议或源码，也尚未被实际 GPU 数组验收。

## 源码身份

| 文件 | SHA-256 |
|---|---|
| adaptive_field_cloud.py | `62391b7c01cb1db2759078372086ce16327adaae9324ad2cb1f673eb22cafb0c` |
| build_adaptive_field_cloud.py | `010420648fceafbae03478512dbfb88ec0c58b40f4c386b9ee48c4c8983dd93b` |
| adaptive_field_cloud_standalone.py | `88371a0030a40b10fcb349d2b9b28e6b00bc0ca7906507a57019e6759d8168fe` |
| adaptive_field_cloud_source_manifest_v1.json | `40612068656f93372671cde7b7a2213f1a4c8481cc4bb82d08a074bcf29d8263` |
| 前置 CPU 回执 liquidity_field_cpu_recovered_v1.json | `e48ef7fea011392e2c421108d58ef7075cf459d4c0c40d54e70689501c09b240` |

standalone 精确嵌入 7 个文件的原始 UTF-8 字节，写入临时目录前逐一校验大小与 SHA；本地已独立核对这些字节与 manifest/工作树一致。打包不执行数值实验。表与解释器仍分别为 `917aa1e199f80caffe3a8039bcae8d7791b56b7eaead58e237951b1e9923fcd8`、`807a07ecba6341ea4f05884ead447e5e44b7fa2ce6f5d3aa3c1ec502f3c7e903`。

## 官方资源路径的实际结果

| 阶段 | 实际观察 | 科学含义 |
|---|---|---|
| Colab T4 只读池检查 | 三个已配置账号均 AUTH_KEYRING_LOCKED、ready=false | Colab 未 plan/execute/分配 |
| Kaggle T4 只读池检查与计划 | ready=true；官方 targetless-new-title 路由；计划明确 kaggle_private=true、private_notebook、network=disabled | 具备计划资格，不代表提交或运行成功 |
| 单次 Kaggle execute | submit.status=unknown，HTTP_ERROR，RECONCILIATION_REQUIRED | 接收、执行和实际资源归属均未确认 |
| 原请求 inspect/collect | 08:37、08:43 和 08:53 继续观察原绑定；仍 HTTP_ERROR；collect 为 REMOTE_COMPLETION_UNCONFIRMED | 未取回科学产物，未取得 release 回执 |

固定请求为 `hcsn-adaptive-field-gpu-20261214-v1`，digest 为 `e32b807d59dd907bba4263172cafee5b82b6fd6c2e7d1f78e7fa2162bba737d5`，provision key 为 `hc-3ee3be2c7f55d49edf674314b8a9a7d98e52758e`。提交只调用一次，没有在 unknown 后重发 execute、轮换账号或另建科学请求。计划的私有配置已明确，但未取得实际 kernel 创建回执，不能把计划当成实际创建证明。

`adaptive_field_kaggle_execution_attempt_v1.json` 保留原 controller 的完整脱敏 stdout、各步骤、失败终态和原请求观察；`adaptive_field_kaggle_recovery_v1.json` 保存官方 CLI 合同及后续 inspect/collect；`adaptive_field_kaggle_observation_v2.json` 保留 08:53 的同请求新观察。controller 退出码、CLI 的 ok=true 和云池 ready=true 均不等于科学通过。原 Colab 阻塞记录没有被 Kaggle 状态覆盖。

Kaggle readiness 脚本复用了旧 helper 的 `configured-colab-pool-evaluation` 日志标签；其 argv 和官方结果明确绑定 provider=kaggle。回执保留这个已执行标签并说明，不以重跑改写历史。

## 当前恢复条件

官方现有接口允许继续观察/收集**同一请求**：

```bash
hepta-compute inspect --request-id hcsn-adaptive-field-gpu-20261214-v1
hepta-compute collect --request-id hcsn-adaptive-field-gpu-20261214-v1 --max-bytes 65536
```

在当前 HTTP_ERROR 下，这些接口仍不能给出绑定 kernel/version、终态或 owned release。需要恢复官方对原请求的 provider observation：取得可验证的归属与终态/释放证据，或服务方明确的未受理证据。不能由 HTTP_ERROR、lease=0、超过 300 秒或缺失回执推断没有分配或已经释放；不能借用 CPU completed-target adoption 路由替换这个未知 GPU 请求。

另做了只读硬件快照。desktop 上是 RTX 4060，08:39:37 UTC 有 6,676 MiB 空闲显存，但利用率 39%，存在 compute 进程；查询的系统 Python 未检出 Torch。没有将其认定为空闲 T4，没有安装环境或在它上面启动 CUDA 工作。其他已查主机为 AMD GPU。这些硬件观察仅保留为资源证据，不替代本协议的实验结果。

本轮没有 GPU 数值、速度、能耗、训练质量或全模态模型优势结论。CPU 有限验收、保存系数的精确结构证明、GPU 执行与资源释放各自保持独立状态。

## 本地格式入口的独立状态

重连后临时工具目录被清空，已仅在本任务 tmpfs 目录恢复此前核验过的真实 `just 1.59.0` ELF，没有安装 Rust。08:49 UTC 实际执行 `just fmt`，退出码为 2：Git 不能识别当前工作树，格式脚本因无法获得变更清单退出。回执 `adaptive_field_cloud_fmt_v1.json` 保留完整 stderr 与六个源码的前后 SHA，字节均未改变。这是仓库对象目录恢复问题，不能写成格式通过。

恢复共享 Git 对象目录后可以用相同命令补做该入口，并另存后续回执；首次失败应保留。默认格式规则本来就不覆盖 `research/**/*.py`，即使入口成功也不构成这些 Python 文件的格式证明。本轮没有重跑旧 Rust 测试或借格式检查重新执行科学实验。
