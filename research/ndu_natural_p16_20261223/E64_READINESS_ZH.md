# E64 执行前的实际来源与资源依据

本文件保留执行前的判断范围。此后单次 E64 已成功完成，完整私有原件和首次独立核验均已收齐，见 [实际结果](e64_verification/README_ZH.md)；下文的“待执行”描述属于当时的准入阶段。

**P16 已完成；本文件没有记载新的 E forward 或准许自动运行 E。** 当前可复用的是未改字节的真实 `encode_epic64.py`、完整自然 P 产物和当前仍吻合的模型资产。环境与资源 profile 必须支持这份具体合同，不能只看名义 CPU／内存数字。

## 必须保持的科学合同

E worker 来自 `27025a1e2a3e6f0f7211a5a7e870290792e5ee85` 的真实 V10 staging。它为 21,015 字节，SHA256 `02cdcda3b556226ef3778584cc4be1a8af8ec90a4e58f048469c538555c68a79`；本轮 P 候选保留了其全部原字节。它要求与 P 相同的五源码闭包 `2f83386a2f486018be1b793da901604d87f682502c4fbd418cab38556ebd1b4b`。源码重建入口见 [build_p16_candidate.py](build_p16_candidate.py)，此文件不生成 E 请求。

| 输入或行为 | 当前明确绑定 |
|---|---|
| P manifest | 23,320 字节，SHA256 `6f812964bc86b880df96ba05a385d37f49e076e9a6de898f9b8fd33e3682d7c3` |
| P result | 25,995 字节，SHA256 `69faf07aa92955feab6fa31543c538dd0b5e4ce7ec19568611ef70358a7b7c16` |
| cohort | 原 16 个上下文、每个 text/image/audio/video 各一次，共 64 次；原 8 train／8 eval 顺序与参与者不变 |
| 模型 | `google/embeddinggemma-2`，revision `f9972ac22e696a105c482202646979e33e4b5a1e`，15 个完整资产 |
| 环境 | Python 3.12.3、原 39 包精确版本、Torch 2.14.1+cpu、Transformers 5.19.0 及原 10 个实际源码身份 |
| 运算 | CPU binary32、eager attention、intra/inter threads 各 1、确定性算法、无梯度、无训练 |
| processor | 只接 damaged 原件；32×32 图像、16 kHz／1秒音频、4帧32×32视频；不从 clean target、split、reward 或 packet ID 构造 embedding |
| 真实塔调用 | vision 32、audio 16、language 64；每条 hidden shape 必须为 `1×实际输入长度×768` |
| 保存向量 | 每次 768 个原 pooled F32LE 和 768 个 unit F32LE；每个上下文另存实际 4×768 unit 拼接 |
| 验收 | 64 次真实完成、16 packet，完整结果／逐次记录／原始向量、模型与媒体前后身份相同 |
| 上限 | 8 MiB 输出、最多 295 文件；外层 600 秒、协作期限最多 576 秒 |

E 会将 clean targets 和 provenance 原字节复制到产物，但 `one_forward` 的参数仅含 damaged 媒体、processor、模型及计数器；目标数据不进入该前向。它使用 `torch.inference_mode()`，不产生可供联合训练预训练 encoder 的计算图。后续 bank 训练的梯度只能到达 adapter 及下游参数；要训练原 encoder 需新的在线 forward／autograd 接口与内存预算。

现 P launcher 的阶段表只允许 P。直接将其 `stage` 改成 E 会被拒绝。下一份 E launcher／请求需要明确冻结正确的 E 参数、上述 P 身份、同一源码闭包、独立输出和资源，不修改已完成的 P 请求或五份科学源码。

## 当前源与模型资产确实可读

本轮对历史真实 first12 模型目录的 **15 份确切文件**重新执行 full-file `file_info`：总共 **1,525,810,627 字节**，全部大小／SHA256 与原 `BOUND.original.json` 及模型 API 对应。包含隐藏项的目录枚举也与 15 个预期文件完全相同。另对锁定的 10 个 Transformers 源文件逐份核大小和完整 SHA256，全部与原环境锁相同。完整原 file-info 与来源绑定另存于私有的 `current_source_inputs.json`；当前公开的 [最终只读准入](evidence/e64_readiness/final_preexecution_readback.json) 和 [实际聚合核验](e64_verification/evidence/first_run/AUDIT_SUMMARY.json) 保留身份检查范围。

这次检查没有导入模型、调用 encoder 或改动缓存。它没有建立原件未来不可变租约，E 自身仍须在实际执行前后读取全部资产并核身份。已有 P 的 39 份包 metadata／RECORD 与 84 个 decoder 原生文件检查，也不能替代新 E 的 Torch／Transformers 导入与权重加载验收。

## first12 原件提供的实际成本依据

成本证据来自固定提交中的 `first12_encoder_actual_v2/originals/result.json` 和 `originals/forwards.jsonl`，分别为 SHA256 `681e07c439c7e9f7fbbf1362131d5c5a1ae570787712da0fe1826ba80033c168` 和 `000440f7138386bab9a36a7b4751c473f2075e499c2c67285879df521c85d6f2`。本轮逐字核它们与 DELIVERY 的大小、SHA 和 Git blob，同时读过当时实际 worker。其参数数目通过 `sum(p.numel() for p in model.parameters())` 取得，原结果为 **744,371,488**；这不是从模型文件字节数推算的数目。

| 模态 | 原三次局部耗时范围／秒 | 原 hidden 长度 | 各取 16 次的用途 |
|---|---:|---:|---|
| text | 0.168741–0.295701 | 10 | 自然 damaged 文本长度可能不同 |
| image | 4.068734–4.249794 | 68 | 输入和原实现相似时的经验依据 |
| audio | 0.720221–0.805077 | 29 | 不是自然 PCM 的最坏执行上界 |
| video | 19.552507–19.711553 | 266 | 是原 CPU 成本主体；不是新任务完成保证 |

原 12 次局部计时总和 74.345413 秒，进程总墙钟 117.249504 秒、CPU 111.485997 秒。两者差值 **42.904091 秒包含全部其他阶段**，没有独立模型加载计时字段，不能把它全部命名为 load time。Linux lifetime RSS 高水位为 **5,148,684,288 字节**；原请求使用 12 GiB MemoryMax、100% CPU quota 和 600 秒外层期限。

各模态观察均值各乘 16，得到 396.508869 秒；加上原其他阶段差值得 439.412961 秒。若分别取原三个样本中的最大局部时间，则对应 400.994008 秒和 443.898099 秒。它们是明确可复算的资源规划外推，**不是自然 E64 的最坏时间界或成功概率估计**。实际文本长度、预处理、模型加载、I/O 与宿主竞争都仍可能不同。完整未舍入值和原来源绑定保留于私有的 `historical_cost_basis.json`；上表和本段公开汇总不替代其原记录。

因此已有证据支持提交保留 12 GiB MemoryMax／单 CPU／600秒的候选供正式审阅；它不支持把 P 的 4 GiB 或上一 digits 训练的小内存 profile 直接复用到 E。原 worker 还要求当前 `MemAvailable≥8 GiB`，该主机观测只说明当时余量，不等于预约或进程内存保证。

## 平台准入状态

用户优先使用 HeptaRuntime Colab／Kaggle 的要求仍适用。运行时已完成 [E64_CLOUD_RESOURCE_PREFLIGHT.json](evidence/E64_CLOUD_RESOURCE_PREFLIGHT.json) 所列只读准入：Colab 当时可认证、ready、无活动 runtime，但公开 600 秒 profile 只有 1 GiB 工作目录，单是 1.526 GB 模型就超出；本任务最近一次公开分配的 Python 3.13.18 也不同于锁定 3.12.3。private CPU600 虽允许新源码且地址空间上限 16 GiB，输入总量只有 8 MiB、单文件及科学子进程写文件上限 4 MiB，没有受支持的环境／模型准备步骤，不能供应完整模型。16 GiB 地址空间限制也不证明实际主机空闲内存达到 8 GiB。

另一 owned encoder profile 确有 Python 3.12.3／39 包／15 资产的准备 recipe，但它固定了科学 source SHA `7cbb6e016b0294cb69d280ef90cc17c74405490ecd051b7b7acd6b3c4ace8db5` 和六个输入名。本次 `02cdcda…` 合同没有获得该 recipe 兼容资格，未修改 allowlist 或用替换 worker 的方式绕过它。Kaggle 三个当时候选均为 `authenticated=false`、`ready=false`、`HTTP_ERROR`；没有据此推断用户永久缺少权限。

因此下一候选采用已有模型／环境缓存所在的受控运行时，而不是把 cloud 名义可用写成该 E 合同已准入。当前实际 15 资产、10 个 Transformers 源身份和主机内存观察已记录，最终仍由实际 launcher／worker guard 再检查。没有为本次 E 分配或运行过任何云任务。

只有取得具体可执行的云端合同，或明确记录云端合同不满足并审阅已有缓存所在运行时的有限 E 请求后，才进入单次 E 执行。此处的当前资产核验、历史成本外推及 P 成功，均不代替该执行决定。E64 成功之后仍有自然四模态梯度桥接、实际 codec 全局目标、训练对照和生成策略收益这些独立工作。

## 可复建的新 E-only 候选

[build_e64_candidate.py](build_e64_candidate.py) 从已固定 P 包构建新 `e64_affinity_exec.py`：只改变 SELF 和 STAGES 两个顶层赋值，STAGES 仅允许 E；不改原五科学源码。它复用原 P 媒体目录，使用新的 bank 输出，生成独立私有 stdin／process request。[E64_PROTOCOL.json](E64_PROTOCOL.json) 绑定候选身份与资源；私有请求没有附入公开源码包。

[qualify_e64_candidate.py](qualify_e64_candidate.py) 首次通过 12 项无媒体资格：拦截而不执行实际 execve，检查正确 E 参数与单 CPU 收窄；拒绝 P 阶段、其他输出、错误内存／CPU、改动 worker／closure、错误 Python／stdin digest 和过期时限；并调用原 E bootstrap 接受同一 P 闭包、拒绝修改 helper。回执在 [source_qualification.json](evidence/e64_readiness/source_qualification.json)。这里的 OS／cgroup 观测均为显式模拟，没有调用真实 encoder，不能替代实际运行时来源与资源 guard。
