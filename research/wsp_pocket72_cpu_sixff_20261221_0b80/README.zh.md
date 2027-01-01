# Pocket4 当前 checkpoint：ROG CPU 六次完整前向资格

## 本次闭合的内容

固定当前 adapter、原公开基座及三条原始开发输入，在一个新的 ROG CPU 数值环境完成了 **6 次真正的完整模型前向**：输入序号 0、15、31 各重复两次。编码器、共享 scorer 和 ACT 各调用 6 次；保存了 54 个 F32 通道文件，共 559,584 B。三组重复的九个通道全部有限且逐字相同。实际执行中的 adapter word 比较和两遍完整冻结基座参数哈希检查通过。

这建立了后续研究可使用的完整前向通路，并取得以前没有保留的编码器 CLS/marker 与 LayerNorm 前 marker 输出。它没有修改权重、训练、计算准确率或交易收益，没有使用 WATCH226，没有在生产中采纳新参数。旧 Pocket、云路由、依赖下载及安装失败全部保留，不能以本次 CPU 成功替代它们。

原科学身份：`wsp0b80-pocket72-rog-cpu-sixff-v1`，H job `1a29db4e084-d253-a332`，`reused=false`，durable exit 0，完整 stdout 1,555 B、stderr 0 B。结果与完整原始回执见 [CPU_EVENT_RESULT.json](CPU_EVENT_RESULT.json)、[CPU_SCIENCE_RESULT.json](CPU_SCIENCE_RESULT.json)、[SCIENCE_ORIGINAL_H_STATUS_01_RAW.json](SCIENCE_ORIGINAL_H_STATUS_01_RAW.json)、[SCIENCE_ORIGINAL_H_READ_01_RAW.json](SCIENCE_ORIGINAL_H_READ_01_RAW.json)。

## 固定对象与范围

| 对象 | 身份 / 范围 |
|---|---|
| 当前 candidate | `8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a` |
| 当前 adapter | 9,988 B，SHA256 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` |
| base_id | `24a87544b623b73d2a94e8e7110c7e640e1b1d88f15f234540ef252a4ed29af7` |
| 原公开基座 | `convaiinnovations/laya-multilingual@e4e9ddf21a7b1903b7acffd8814ad4307bf63a67` |
| model.safetensors | 643,835,514 B，SHA256 `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204` |
| 原始输入 | 序号 0/15/31 的 input_ids、attention_mask、marker_pos、marker_mask、qtype；不重新分词、不读取标签 |
| 六调用轴 | `(0,0),(0,1),(15,0),(15,1),(31,0),(31,1)`；当前模型重复，非父/子模型各一次 |
| 科学协议 | 20,194 B，SHA256 `94c2166847a1227fd85a23d85e311aa11be1f6c3f5955c0d9ce09ffbd520040a` |
| 完整科学原始包 | 712,848 B，SHA256 `1af0687a19f959761375e0bd640393b703d3cfd9bc5abe65b4e16332e37de47b` |

三条输入来自已经曝光的开发输入集合；它们没有成为新验证集。原输入计划内的历史 `DRAFT_SOURCE_ONLY_NO_LAUNCH` 是先前准备工件的原字，本次实际派发由新的 [SCIENCE_PROTOCOL_FROZEN.json](SCIENCE_PROTOCOL_FROZEN.json) 与 H 原请求绑定。没有据结果更换输入或增加调用。

## 数值环境与真实边界

实际 Python 3.14.4、Torch 2.15.0+cpu、NumPy 2.3.5、Transformers 5.20.2、Safetensors 0.8.0；目标包由 32 个固定 wheel 加已有 Torch/NumPy 构成。34 份实际 METADATA 和 43 条适用依赖检查已绑定。32 个 wheel 的 36,450,525 B 原文件、6,739 个展开文件 / 134,679,231 B 经完整根 RECORD/CRC/SHA 校验；展开文件在科学前后分别完整核验。

使用原 `load_verified_laya(..., enforce_gpu=False)`、原严格 checkpoint 复制及未合并 RowLoRA；不更换架构。基座存储包含 169 个 F16 张量和 1 个 F32 张量；adapter 六张量为 F32。存储精度不等于计算精度：实际所有浮点参数/buffer 为 CPU F32，共 1,287,646,020 B。配置中的训练 AMP 字段仍是 `bf16`，本次计算明确为 F32、无 CPU autocast。

固定 2 个 intra-op 线程、1 个 inter-op 线程、seed 20261007、通用及 oneDNN matmul/conv/rnn 的 IEEE FP32、关闭 denormal flush。AVX512/MKL/oneDNN 可用。`deterministic_algorithms_enabled=false`；本次三组重复一致不能推出任意进程或硬件间的一致性。`encoder_reference_compile_config=null` 原样保留，没有为了通过而关闭编译或改动模型配置；实际无子进程 CPU、无被拒的联网或建子进程事件。

Torch/NumPy 既有安装只绑定原 METADATA 及观察到的实现来源，没有完整钉住它们的全部共享库。新增 wheel 文件全部哈希，但共享 package 父目录中的非清单可选文件没有穷尽库存。Python audit hook 不是原生代码安全沙箱。这些边界在原协议中已声明。

## 成本和资源

| 项目 | 原保存值 |
|---|---:|
| 科学事件 post-fsync CPU | 21.316359049 s |
| 科学事件 post-fsync wall | 16.58943713689223 s |
| 自有 cgroup CPU 增量 | 21,318,858 µs |
| 进程 maxRSS | 2,322,564 KiB |
| 已回收子进程 CPU | 0 s |
| 完整模型 / encoder / scorer / ACT | 各 6 次 |
| 额外七类 softmax | 6 次 |
| 前向观察完成 | 6 次 |
| 优化器 / 参数编辑 / 显式 warmup | 0 / 0 / 0 |
| 科学期网络调用 | 0 |
| cgroup max / OOM / OOM-kill 事件增量 | 0 / 0 / 0 |
| 终末私有缓存 | 0 文件、0 B，2 目录 |

正式 H 配额是 2 CPU 和 6 GiB `memory.max`；进程 AS 上限另为 8 GiB，240/241 CPU 秒、180 秒 alarm、H 210 秒。实际准入验证了这两个 CPU 配额、6 GiB 硬内存、原始余量及选定 affinity `[0,1]`。主机内存快照不构成预留。CPU 模型先初始化完整 F32 图再严格复制 checkpoint；16 MiB 的哈希分块从来不是模型 RSS 上界。

成本包含原 loader 的完整 678,201,614 B 文件哈希、构造及终末各 1,287,635,980 B 的冻结参数哈希、两遍完整 overlay 校验、六次捕获和 softmax。`public_snapshot_bytes_read=0` 是已停用的科学期下载器计数，不表示原 loader 没有读取基座；完整 loader 工作另列在 `DECLARED_INTERNAL_WORK.json`。没有计量电价、物理功耗或货币 NDU。

## 相对旧 ROCm 字节的差异

新 CPU 的重复门通过；原 ROCm 的七个参考通道在三个唯一输入上均存在字节差异。它们只作跨数值环境诊断，不参与本次资格门。以下是保存报告中的最大绝对差，非新模型计算：

| 原序号 | scorer1 输入 | scorer3 输入 | PRICE logits | 原始 PRICE 概率 | ACT logits |
|---:|---:|---:|---:|---:|---:|
| 0 | 3.8146973e-6 | 2.1457672e-5 | 8.8214874e-6 | 1.4007092e-6 | 2.3193359e-3 |
| 15 | 3.5166740e-6 | 2.8848648e-5 | 1.1682510e-5 | 6.1094761e-7 | 3.6621094e-4 |
| 31 | 9.0599060e-6 | 4.5776367e-5 | 1.2159348e-5 | 4.2319298e-6 | 2.4414063e-4 |

完整逐通道 word mismatch 和差异保存在 [SAVED_DISPLAY_SUMMARY.json](SAVED_DISPLAY_SUMMARY.json) 及原科学 RESULT。报告内层字段 `historical_bitmatch_diagnostic_only=false` 的冻结实现实际存放的是 `all_historical_word_checks_passed`，不是“是否采用诊断用途”的开关；该命名问题照录解释，没有修改源或原结果。

这些差异不能直接定位某个权重缺陷，也没有给出跨 ROCm/CPU 的误差上界。它们说明以后干预对照必须在同一数值环境内匹配。两条新通道——encoder CLS+7 markers 与 LayerNorm 前七个 marker——已保存，可以支持下一阶段针对 encoder、LayerNorm 和共享 scorer 的有界机制方案；本报告没有执行该干预。

## 所有失败、修正和前置事件

| 事件 | 原状态 | 实际成本 / 保留事实 |
|---|---|---|
| public-download-v1 | FAILED | 180 秒 Python 限时；25 对象 / 689,207,395 B 完整；第26次 GET 为0 body；CPU .989608198 s；5次重定向另计 |
| public-completion-v1 | PASS | 原25对象重验，只取12缺件 / 25,444,744 B；CPU .485477103 s / wall51.568570654 s；不重取基座 |
| wheel-install-v1 | FAILED | setuptools 根与16组 vendored metadata 被旧 suffix 规则混同；CPU .308114378 s / wall2.026836156 s |
| wheel-install-v2 | FAILED | 原限制拒绝固定 SymPy manpage 的 `.data/data` 路径；CPU .405598227 s / wall2.764759315 s |
| wheel-install-v3 | PASS | 仅精准根 dist-info 与一项固定惰性文档路径；完整 RECORD 保留；CPU1.181692367 s / wall7.708811265 s |
| 本地 zlib stage 准备 | FAILED，未 dispatch | 实际压缩407,771 B / 外层543,696 B 超原限；未派发 H、未启动模型 |
| 单流 BZip2 stage | PASS | 同一 payload375,616 B / 外层500,824 B；预算不扩；10文件810,924 B完整写/readback；CPU .042386522 s / wall .053864911 s |
| CPU 六FF | PASS | 唯一 H 科学事件；成本见上表 |
| 本地保存字节核验器 | FAILED，归档 I/O | 79成员SHA、27重复、42历史比较断言完成后写结果遇共享 ENOSPC，原 exit1/零字节结果保留，没有重跑 |

另外两次仅 ZIP 目录检查都是 0 解压 payload/0 包导入/0 模型：固定 setuptools 目录与完整32-wheel目录。全部源、协议、原 H 请求、状态、日志及失败 RESULT 保留。依赖安装的修正均新建独立私有目录，不修改系统安装、不改 chmod、不删除旧部分文件。被拒的 Colab/Kaggle 原路由与旧 Pocket 准入结果不因此改变。

本地归档 I/O 失败详见 [SAVED_VERIFICATION_ENOSPC_RECORD.json](SAVED_VERIFICATION_ENOSPC_RECORD.json)。它不是科学失败，也不能包装成整体通过的独立核验事件。科学包自身已完整 SHA/CRC 回收；所有原生产检查与 H durable0 保持。只迁移了自己的、可由完整原件恢复的传输包装到 `/dev/shm`，原路径保留 symlink 与哈希索引，没有删除其他任务或用户材料。

Root 另行完成了该科学包的独立完整字节核验：80 成员 CRC、79 个清单成员 SHA 及完整集合全部通过，0 模型/PMF/hinge 重算。[ROOT_INDEPENDENT_BYTE_READBACK.json](ROOT_INDEPENDENT_BYTE_READBACK.json) 保留这次核验及另一独立包的原始合并收据；其中 CPU/wall 是该两包核验的合计，不能只归给本包。这不改写本地 ENOSPC 失败。

## 保存与复现入口

科学包包含 80 个原字文件：79 个清单成员和 OUTPUT_MANIFEST，覆盖全部54份F32输出及每次 INTENT/RETURNED/RESULT。公开基座及32个 wheel 不放进研究 Git；[DEPENDENCY_LOCK.json](DEPENDENCY_LOCK.json) 与公开基座清单固定下载 revision、URL、大小和 SHA。已经取得的唯一公开模型副本保留在 ROG 原下载目录，没有再次下载或复制643 MB基座。

**目标 Git 仓库是公开仓库。公开交付仅含代码、协议、结果门、计数、数值差异汇总与 SHA 索引；权重、原样本、密集中间激活和承载它们的编码/私有包不上传。** 完整私有复现归档另以 manifest 绑定全部小输入、源、原输出及失败回执。共享 Library 当前配额满，未伪造上传，也没有为本包重复大文件上传。Git 发布采用新研究前缀和实时 main CAS，不改生产 Rust 或权重。公开文件完整字节与 Git readback 收据另存。

完整私有快照为 `Hepta_Pocket72_CPU_Six_Full_Forward_20261221_0b80.private.zip`，4,471,680 B，SHA256 `3983339124230ab36ef38acada0c6d6888a2a135e06c0432790796f4439b9f3a`，含 346 个逻辑文件 / 316 个去重对象。它已在 ROG 本次独占研究目录中通过分块、整包 SHA 校验后原子提交；独立 file-info 再次确认大小、完整 SHA 和 0600 权限。准确位置与版本见 [PRIVATE_ARCHIVE_IDENTITY.json](PRIVATE_ARCHIVE_IDENTITY.json)。归档后产生的持久化回执和本公开发布记录单独保存，不反写已固定的归档字节。

复现源码只说明原事件如何执行；本任务不授权自动再次运行一次性的原 key。后续任何机制干预须冻结新的输入变换、明确计数和实际数值环境，继续保留未经干预的本 CPU 基线与所有失败。
