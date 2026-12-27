# 固定提交审计的现场证据补充

补充日期：2026-12-21（America/New_York）。本文更新 [AUDIT_ZH.md](AUDIT_ZH.md) 的现场执行状态，保留其固定提交审计范围。

## 1. 基线与成果归属

旧审计的研究基线明确固定为 `5a2bee2f68a8856541198d034a680ea313cf9aad`。其中“shared_backbone_batch_v1 未见正式结果”描述该 Git 提交树；随后从原执行主机回收了当时尚未纳入该提交的实际结果。现在可以确认这些实验早已完成，应补归档原成果，不能把本次读取记成新模型运行。原始文件按字节保留；回收身份见 [RECOVERY_RECEIPT.json](../theory/dense_actual_v1/run_v1/RECOVERY_RECEIPT.json)、[ADDITIONAL_RECOVERY_RECEIPT.json](../audit/prior_recovery_20261221_0bf8/ADDITIONAL_RECOVERY_RECEIPT.json) 和 [LOCAL_PROGRESS_INVENTORY.json](../audit/prior_recovery_20261221_0bf8/LOCAL_PROGRESS_INVENTORY.json)。

| 内容 | 归属与当前状态 | 直接依据 |
| --- | --- | --- |
| CPU 共享 backbone 批处理 | 原已完成、现在补回；B=8/32 相对 B=1 的中位模型吞吐为 2.51564/2.76644 倍 | [原结果审阅](../native/shared_backbone_batch_v1/analysis_v1/RESULT_REVIEW_ZH.md)、[原进程回执](../native/shared_backbone_batch_v1/analysis_v1/PROCESS_RECEIPT.json) |
| 同一批处理的 1434 项数组复算 | 原已完成的独立复核，随原实测一并回收 | [原独立结果审阅](../native/shared_backbone_batch_v1/analysis_v1/INDEPENDENT_RESULT_REVIEW_ZH.md) |
| Dense 局部场真实模型验收 | 原已完成、27 项原运行科学门通过，现在补回 | [原 RESULTS.json](../theory/dense_actual_v1/run_v1/RESULTS.json)、[原 job 回执](../theory/dense_actual_v1/run_v1/ORIGINAL_PROCESS_RECEIPT.json) |
| Dense 保存全数组的 1352 项复算 | 本轮新增；其中重新计算 18 项冻结科学门，全部通过 | [本轮独立结果](../theory/dense_actual_v1/independent_0bf8/RESULTS.json)、[本轮结果审阅](../theory/dense_actual_v1/independent_0bf8/RESULT_REVIEW_ZH.md) |
| Matched-noise HJB、Gibbs 终端与 FBSDE 推导 | 现场原文件已经存在，本轮按原字节补归档 | [原证明](../theory/matched_noise_fbsde_v1/PROOF_ZH.md)、[原静态审阅](../audit/matched_noise_fbsde_review_v1/INDEPENDENT_REVIEW_ZH.md) |
| Matched-diffusion 的另一实现及动态检查 | 本轮独立复算与补充，不能重新归为上述理论的首次提出 | [定位和差异说明](../theory/matched_diffusion_v1/MATCHED_DIFFUSION_FBSDE_ZH.md)、[13 项数值结果](../theory/matched_diffusion_v1/RESULTS.json) |
| 共享核三个 fixture 的 337 项生产检查、713 项独立复核 | 现场已有成果；本轮回收审阅和清单，没有重跑 | [原独立审阅](../audit/shared_kernel_field_review_v1/INDEPENDENT_RESULT_REVIEW_ZH.md)、[原交付清单](../audit/shared_kernel_field_review_v1/RESULT_DELIVERABLE_MANIFEST.json) |

原运行检查、本轮保存数组复算、理论推导和普通浮点诊断回答的问题不同，不合并为一个“全部科学门”的数字。

## 2. 共享 backbone：已有可用吞吐收益的精确范围

原唯一模型 job 为 `1a299f7095d-d253-536d`，源码先发布于 `810eb5528b144e3744cc5ba4d6510e7946f3b856`。原回执记录一次模型加载、0 拟合、0 新抽样、0 自动重试；CPUQuota 200%、实际 MemoryMax 1 GiB，Torch/BLAS 各 2 线程。数据为 64 个已经曝光的 128-token 前缀，Pythia-14m CPU F32/eager；模型区间是完整前缀 backbone 加最后 token 的 50304 词表 head。[PROCESS_RECEIPT.json](../native/shared_backbone_batch_v1/analysis_v1/PROCESS_RECEIPT.json)

三轮预定轮换顺序全部保留。从原 [ROUND_TIMINGS.csv](../native/shared_backbone_batch_v1/analysis_v1/ROUND_TIMINGS.csv) 重新聚合得到：

| Batch | 每 64 行模型区间中位数 | 相对 B=1 中位吞吐 |
| --- | ---: | ---: |
| 1 | 392.442508 ms | 1 |
| 8 | 156.001129 ms | 2.5156388964 |
| 32 | 141.858506 ms | 2.7664362122 |

九组完整词表门均通过，最大 logit 差为 1.049041748046875e-5，最大逐行绝对 NLL 差为 5.390149201645045e-6，argmax 变化为零。原 worker 墙时 5.582114245 秒，supervisor 墙时 6.128853143 秒；225 对 backbone/head 调用、617 次行评估和 78976 输入 tokens 含热身及重复三轮，不能作为独立样本数。原分析另列模型加载、复制、持久化、验证和内存成本。[COST_AND_TIMING.json](../native/shared_backbone_batch_v1/analysis_v1/COST_AND_TIMING.json)

这关闭固定 CPU、固定输入和原数值门下 B=8/32 相对 B=1 是否提高吞吐的问题。原实际场面板路线已经使用 B=16，本次没有测 B=16，也没有测队列等待、自回归生成、原保护 P16 或场安装后的端到端表现。本轮工程门与历史保护门不同：观测到的最大差略高于旧保护阈值 1e-5，不能据此判断另一组 P16 必然通过或失败。应按旧门另验具体采用路径。这项 CPU PyTorch 收益也不改变旧审计记录的 HIA 整数预筛慢于 NumPy 的结果。[原结果边界](../native/shared_backbone_batch_v1/analysis_v1/RESULT_REVIEW_ZH.md)

## 3. Dense：原 27 项门与本轮 1352 项独立检查

### 原模型实测已经完成

原 job `1a29a123444-d253-55b9` 成功结束，`RESULTS.json` 为 135785 字节，SHA256 `008b1ff2a22e5e0258771057c9e234bbe4f6bd2fffbf59766a95a47180732835`。原 27 项门全部通过，teacher 路径概率 0.9510000288485206，自由 greedy 的 33 步含 EOS 与目标完全一致；七面板 368 行均未激活，parent/candidate 全词表 F32 logits 逐位不变。模型调用成本为各 182 次 backbone/head、467 个前缀和 61360 输入 tokens。[原结果](../theory/dense_actual_v1/run_v1/RESULTS.json)

这是已冻结 `dense_mixed` 系数在真实模型上的一次独立验收；没有重新拟合系数，也没有撤销原 `dense_stored` 主表示 stationarity 超门的失败。这里使用 hidden-dependent 局部场，不能等同于恢复整个 LLM 唯一的固定权重矩阵。[回收结果审阅](../theory/dense_actual_v1/run_v1/RECOVERED_RESULT_REVIEW_ZH.md)

### 本轮增加的是完整保存数组的独立复算

本轮独立校验器 [verify_saved_0bf8.py](../theory/dense_actual_v1/verify_saved_0bf8.py) 读取完整保留数组和固定候选，不导入原指标函数，不加载模型、不拟合、不抽样。保存结果为 19355 字节，SHA256 `3eaa4809ce3dd69b106a1736e8c1eb0af010a2d9c14816e859ff7352288f95e2`；检查组计数合计 **1352**，失败项为空，其中 **18 项冻结科学门**重新计算全部通过。[本轮 RESULTS.json](../theory/dense_actual_v1/independent_0bf8/RESULTS.json)

覆盖全部 12 个公开 NPZ、101 个数组哈希、38 个不同文件前后身份、434 个 dense 观测行与 33 个 baseline 行。独立重建全部 21831936 个 candidate F32 输出字并逐位比较；全部 99 个保存序列前缀和 greedy 的完整词表 argmax 逐步核对。最大诊断差为 2.6645352591003757e-15；诊断对照容差没有放宽冻结验收门。[完整覆盖与范围](../theory/dense_actual_v1/independent_0bf8/RESULT_REVIEW_ZH.md)

已确认成功的本轮只读 job 为 `1a29b41db35-d253-6d7c`，内部墙时约 1.4854 秒。最初管理启动因连接故障处于 launch_unknown，之后按运行时机制封存未来启动，再恢复只读复算；原历史执行结果仍保留 unknown。两个回执均保存，不能改写为最初确定未执行，也不能把恢复操作计成新的模型实验。[初始回执](../theory/dense_actual_v1/independent_0bf8/EXECUTION_RECEIPT.json)、[完成与恢复回执](../theory/dense_actual_v1/independent_0bf8/COMPLETED_EXECUTION_RECEIPT.json)

本轮关闭“已有 dense 实测的完整保存数组缺少独立复算”这一缺口。原实时模型内存、梯度/路由元数据、熵源及抽样时序没有重新观察；保存数据的自洽性不单独证明原程序从未读取目标。结果中的 `reported_live_checks_not_reexecuted` 明确保留这些边界。

## 4. Matched-noise 原推导与本轮独立 diffusion 的关系

原 [PROOF_ZH.md](../theory/matched_noise_fbsde_v1/PROOF_ZH.md)、[PROTOCOL.json](../theory/matched_noise_fbsde_v1/PROTOCOL.json)、[check_synthetic.py](../theory/matched_noise_fbsde_v1/check_synthetic.py) 在现场已经存在，证明 SHA256 为 `0cce785eb2a0c18a6e981aa985dbf2b9b76ca4844c40038cade715d7323f662e`。原静态审阅已经讨论匹配扩散指数变换、Gaussian 终端倾斜、FBSDE、乘子方差导数、移位 proposal、有限样本界和计算成本。它也明确修正了任意强控制的路径熵等式假设：一般情形只能使用相应不等式，最优 Markov/规范漂移达到性需满足条件。[原独立静态审阅](../audit/matched_noise_fbsde_review_v1/INDEPENDENT_REVIEW_ZH.md)

本轮 `matched_diffusion_v1` 使用另一实现复核这些关系，并补充精确条件 bridge 律下的动态控制能量积分、伴随鞅均值、终端 score 恒等式及候选策略平方性能差的具体推论。本地与Colab使用同一科学源码均保存13项通过，维数为一、二个二分类gauge坐标；普通 F64 求积一致性没有严格误差包围。该目录已将自身定位修正为独立复算与动态验证，不把经典指数变换、现场原推导或匹配噪声子问题再次记为首次理论闭合。[本轮定位和差异](../theory/matched_diffusion_v1/MATCHED_DIFFUSION_FBSDE_ZH.md)、[本地数值记录](../theory/matched_diffusion_v1/RESULTS.json)、[Colab结果与释放回执](../theory/matched_diffusion_v1/cloud_v2/EXECUTION_RECEIPT.json)

匹配条件是噪声协方差与控制度量满足指定关系；固定完整损失、共享核和表示仍是输入。显式积分/FBSDE 表示保留高维求值成本，终端 adjoint 也不是已知输出 token 本身。本轮没有由这些算例得到一般 LLM 端点反解或物理去中心化训练的结论。

## 5. 新的G18总体试验与当前完成边界

预注册提交1add7c9固定候选、来源、5391次有放回IID位置和单次条件错误预算1/20，逐文件Git读回之后才执行。原模型任务完整完成5391次观察、690048输入tokens，0个原生支撑命中，13项运行检查通过，父状态与全部绑定身份保持。[原结果](../theory/dense_population_0bf8_v1/run_v1/RESULTS.json)、[原执行回执](../theory/dense_population_0bf8_v1/execution_0bf8/EXECUTION_RECEIPT.json)

本轮另一个只读校验器独立复算5391×33=177903个支撑对：DISTANCES2、ACTIVE、GAIN、GATES四组完整数组逐位一致，43387项检查全部通过，50个有放回重复位置保留。最小距离平方比为2.7372525722451297，精确有理舍入下界约2.7372525722450503>1；所有保存样本均有严格外侧余量。其模型/拟合/抽样调用均为0，内部墙时约.2354秒。[独立结果审阅](../theory/dense_population_0bf8_v1/independent_0bf8/RESULT_REVIEW_ZH.md)

结合冻结G18逐点包络及精确整数设计，这关闭本次固定语料分布、声明算术/IID条件下的E|ΔNLL|≤.01单次统计验收缺口。它不增加新的置信预算，不代表全参数bank或跨分布同时保证。原执行保存了inactive完整logits的哈希及alias/位比较记录，独立读回复算hidden与路由，未重建没有归档的inactive完整logits。

### 当前状态及下一步证据

| 事项 | 目前直接证据与仍缺部分 |
| --- | --- |
| 已知输入输出能否唯一恢复全模型权重 | 当前证据是指定表示、度量、支撑和目标下的局部场/控制求解；没有历史全权重唯一识别结果，也没有一般非线性大模型边界逆解。 |
| Dense G=18 的本次条件总体风险门 | 已完成5391次新抽样、零命中及43387项独立检查；固定分布和声明算术/IID条件下的单次.01界成立。跨分布、变化backbone和连续bank的同时风险仍需新的分析与预算。 |
| 学习与跨分布迁移 | 33 步单目标及有限面板保持已有实证；新任务、多用户、非 IID、backbone 改变和支撑重叠尚缺直接结果。 |
| 高效去中心化训练 | 已有两个物理 owner 的固定 33-cell 求解，但控制器集中，启动/通信成本明显；本次 CPU 批处理没有测跨 owner backbone、反向传播或共同训练。 |
| 批处理进入真实场路线 | 需要与现有 B=16 比较，并在原 P16、路径、风险门、请求等待和完整成本下验收；B=1 比值不直接给出部署收益。 |
| HIA 主要计算路径 | CPU PyTorch 批处理收益不说明 HIA 浮点矩阵、attention 或设备后端完成；原整数核慢于 NumPy 的负结果保留。 |
| 生产采用 | 候选/分片/账本接口存在；同一候选贯穿真实输入、独立评估、发布、加载、实际采用和回滚仍需完整实证。 |

系统集成、两 owner 与 HIA 的固定版本证据及具体接口见 [旧审计第 2–7 节](AUDIT_ZH.md)。本补充更新现场进度，不扩大旧审计为全组织逐行或全仓测试。

## 6. 原始论文、当前正文及本地构造的对齐

本轮另直接审阅 `hepta-papers` 的原稿、journal 正文、相关定理条件和模型实验记录。`main` 的家族卡仍引用9月旧稿并标记 `concept_only`；`journal/jmlr` 的11月正文已有完整优化器状态、训练观察场、条件定理与全 backbone 更新实验，不能据旧卡否定这些成果。[完整来源一致性审计](PFT_PAPER_SOURCE_ALIGNMENT_ZH.md)

论文中的训练观察场为给定观察映射下的优化器状态波动；本地共享核场为固定 backbone 后的权重函数。匹配扩散构造选用参数坐标积分器、二次能量和指定协方差，可以嵌入一般控制模板，但尚未证明它与论文真实优化器或强耦合系数族等同。论文终端代价或终端伴随梯度也不是输出 token 本身。现有唯一性定理针对指定动力学，不能用于断言端点唯一识别全部历史权重。

论文归档的14M和70M各四条独立评估路径均有全部可训练参数组更新；myopic-minus-rolling目标均值分别约为+7.947818和−1.046675，后者不支持普遍收益。本轮只读核对这些历史记录，没有把它们重新计算为本轮实验，也没有用33步局部编辑替代它们。接通两条研究仍需证明同一参数空间、观察映射与目标的对应，测量投影残差和实际噪声协方差差异，再比较等质量总成本。

## 7. 归档清单与保留范围

[COMMIT_FILES_RECOVERY.json](COMMIT_FILES_RECOVERY.json) 是仓库相对路径数组，包含原回收的小文件、回收回执、本补充、固定基线审计及 dense 本轮独立复算文件。原字节文件保持不变；当时尚未冻结的population文件和私有文件不在这份历史回收清单中；本次population有其独立MANIFEST、REGISTRATION和执行/复算回执。

共享 backbone 的完整独立 replay 仅核对元信息：664519 字节，SHA256 `2c8f0ce64dab9f2937e860c1998349e2ff44c4187acc1a6126e20c824db051f1`，没有传输正文。共享 backbone 的 18 个 NPY 和 dense 的完整 NPZ 仍在执行主机；本次小文件归档不能解释为这些大数组已进入 Git。[共享 backbone 数组清单](../native/shared_backbone_batch_v1/analysis_v1/RAW_ARRAYS_MANIFEST.json)、[dense 产物清单](../theory/dense_actual_v1/run_v1/PUBLIC_ARTIFACTS.json)
