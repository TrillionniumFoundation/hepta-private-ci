# 显式 write/hold 记忆：长时保持、读出校准与误写反例

本轮在预声明的双地址检索任务上，实际完成了“终端目标学习写门 → 封存模型 → 新分布/长间隔测试 → 原始决策流 → HIA 原生状态回灌”的闭环。干净输入中，硬写门与精确 hold 消除了本任务的长时衰减；软门持续积累微小更新，间隔增大后失败。写入标记受到污染时，硬记忆也会忠实保存错误内容，并且本轮误差高于若干软化基线。这限定了机制结论及其适用域。[原始计划](PLAN.json)、[实验合同](CONTRACT.md)、[全部 80 项指标](SUMMARY.csv)均保留。

该结果支持给 MEM 增加明确的无损保持通道，并要求读出与状态机制一起定版。它没有验证七族协作、开放世界事件理解、生产部署或 RSI。

## 1. 现有源码与本轮增量

先核查研究头 `f564ad396e3142fa306b6a40305c6c24b33f539d` 的完整相关源文件，来源、Git blob 和 SHA256 在 [source_review/SOURCES.json](source_review/SOURCES.json)。该分支已有真实 TemporalTrace、Temporal/MEM 联合 journal、整数 parameter-memory 和绑定来源的 HCSN ridge readout。

TemporalTrace 的 Q24 递推为 `trunc((tau*x + dt*drive)/(tau+dt))`，并检查配置、scope、objective、body、序列及单调时钟；这是时间积分/低通机制。Temporal/MEM 联合表在共同 owner、锁及锚点下协调两个不同 cell，步骤仍分别提交。现有 memory/readout 输出预测，读取观察不授予执行权限。本实验保留这些语义，增加可单独检验的 payload identity branch；没有把已有 Temporal 描述为缺失。[Temporal 源码](source_review/temporal_trace.rs)、[联合表源码](source_review/cell_temporal_memory.rs)、[memory 源码](source_review/memory_model.rs)、[readout 源码](source_review/hcsn_shadow_readout.rs)。

本目录的 [adapter.py](adapter.py) 提供两个 Q12 槽、显式 validity 和 checkpoint lineage。HIA 同伴实现与资格验证位于独立的 [native_memory_hold](../native_memory_hold/)；本轮真实调用该原生状态核，学习与门推理仍在 Python/Torch/NumPy 侧。

## 2. 信息边界、训练与真正的新测试

每个原始事件是 32 维 F32：一个精确 Q12 payload、两个地址坐标、三个带抖动的事件码坐标，其余为干扰。各方法消费同一个原始流、显式 episode 边界与最终 query。payload/address/code 坐标及 query 结构属于预先给定的工程先验；任务并非从自然语言或像素中自行发现事件结构。

学习写门只有 3 个权重与 1 个 bias；读出有 2 个地址系数与 1 个 bias，共 7 个训练标量。仅使用 256 条训练 episode 的最终连续检索目标，600 步 Adam、学习率 0.03；实际训练事件 6,120 个。没有 write/nonwrite 教师。隐藏事件类型仅在拟合结束后统计错误，不进入梯度、读出拟合或阈值选择。写门固定阈值为 0.5。

经典精确表事先知道哪个事件码表示 write，拥有额外任务知识；不能将它冒充学得能力。固定 DirectProgram stem 通过原始 Torch loader/consumer 执行，训练的只是 ridge 读出；Temporal 对照复现受核查的整数公式，固定 `tau=8, dt=1`，本轮未把这项数值对照说成 Rust/HIA 执行。相同输入也不等于相同先验、参数量或训练方式。

源码/合同先封存，再训练并封存模型，随后才生成测试流。三个新 generator 使用新种子、更多覆盖写、更长前缀、更宽 payload 范围和新的干扰分布；gap 为 37、257、2049、8193，均未出现在此前 stem/causal 测试中。每个 generator 有 64 个独立 base episodes；同一个 base episode 跨 gap 复用，因此 8 个视图共 512 次检索、1,006,848 个处理事件，独立样本单位仍只有 192 个 base episodes。污染对照以 0.002 概率把非写事件改成看似有效的 write 码，目标仍指向最后一次合法写。各方法均只能看到被污染的原流，没有 latent-kind oracle。

| 证据 | 标识 |
|---|---|
| 源码与计划封存 | [PREEXECUTION_FREEZE.json](PREEXECUTION_FREEZE.json)，SHA256 `6b7187dd24f475f949425fd8608706a8b80ec24fc7028250edd8f6ee3328d37c` |
| 已训模型 | [TRAINED_MODEL.json](TRAINED_MODEL.json)，SHA256 `501850f0df6a6f2a8fa16f3a296cfdd47c27bff34ed0571905397731d2e0bcd4` |
| 拟合完成、尚未生成测试 | [TRAINING_SEAL.json](TRAINING_SEAL.json) |
| 首次测试开始/完成 | [EVALUATION_STARTED.json](EVALUATION_STARTED.json)、[EVALUATION_COMPLETE.json](EVALUATION_COMPLETE.json) |
| 数值参数身份 | [PARAMETER_IDENTITY.json](PARAMETER_IDENTITY.json)，SHA256 `013e6b5f6f9bc6a0dff702e53ad6b3adf4358b0d9ce93e1bbde78b8c4817a282` |

最后一行是参数内容的规范化摘要。完整模型文件还包含计时和临时 loader 路径，因此重新训练的文件摘要不应机械地当作数值参数是否复现的判断。

## 3. 全部方法的正负结果

下表均为 MSE。列中每项都是 64 个 episode；所有 MAE、最大误差、符号准确率、逐例预测和输入摘要保存在对应 `fresh_*.json`。表格未据测试结果删方法、换门阈值或重训。

| 方法 | 覆盖写 gap 37 | 覆盖写 gap 8193 | 密集干扰 gap 2049 | 标记污染 gap 2049 |
|---|---:|---:|---:|---:|
| 任务知识精确 last-write 表 | 0 | 0 | 0 | 0.646933 |
| 学得软门 + 原软读出 | 0.003352 | 0.419518 | 0.308118 | 0.404865 |
| 同一学得门硬化 + 保留原软读出 | 0.002285 | 0.002285 | 0.001718 | 0.701045 |
| 同一学得门硬化 + 训练集重拟合读出 | 4.24e-17 | 4.24e-17 | 3.23e-17 | 0.646933 |
| 任务知识门 + 训练集重拟合读出 | 4.24e-17 | 4.24e-17 | 3.23e-17 | 0.646933 |
| 最近 8 个事件窗口 | 0.425109 | 0.425109 | 0.321302 | 0.317730 |
| 已识别写入的历史均值 | 0.233566 | 0.233566 | 0.270786 | 0.285264 |
| 源码公式 TemporalTrace + ridge | 0.459599 | 0.435574 | 0.358310 | 0.343447 |
| 原始固定 DirectProgram stem + ridge | 1.527343 | 1.527374 | 1.273549 | 2.093494 |
| 只看当前 query + ridge | 1.620813 | 1.620813 | 1.366095 | 2.213502 |

**存储与读出是两个问题。** 干净覆盖写分布中，硬保持路径的输出从 gap 37 到 8193 的最大变化严格为 0；重拟合读出的最大绝对误差约 1e-8 以下，余差来自固定 ridge。软训练学得的读出系数约为 1.07476、1.07204；直接用于无衰减状态会过度放大，所以保留原读出时 MSE 为 0.002285。这是需要随存储语义重新校准读出的实测证据。单独“输出不随 horizon 变”也不足以说明正确：query-only 的输出同样不变，检索误差却很大。

**微小软更新会累积。** 干净事件中非写门概率均值约 0.004，软状态在长间隔内仍持续混入干扰。覆盖写分布下，其符号准确率由短 gap 的 1 降至 gap 8193 的 0.5。精确表本来即可解本任务，因此这些结果支持一个合适的存储机制，而非新算法超越经典字典。

**无损存储不修复误写。** 污染分布 gap 257/2049 分别有 41/281 次假阳性、0 次漏写，硬门与任务知识 parser 都被看似有效的标记误导。gap 2049 的硬读出 MSE 0.646933，明显差于软门 0.404865、均值 0.285264；符号准确率只有 0.609375。与此同时 hold 期间 payload 改变计数始终是 0。数值状态核正确与任务回答正确必须分别验证。

固定 stem、query ridge 的较大误差包含冻结表示、训练样本规模和干扰分布外推的影响。本轮没有训练整个 stem，不能从该表推出所有 stem/循环网络或 agent 范式都会失败。此前已观察的 stem/causal 结果保持原样。

## 4. 条件性推导与门的区间验证

若 `HOLD(m)=m` 直接返回同一编码 payload，不做算术、类型转换、归一化或衰减，且没有其他写入、reset、损坏，同一 admitted schema/session 下的序列及时间仍可表示，则对任意有限合法步数，归纳可得 `HOLD^n(m)=m`，逐位相同。固定读出作用于同一 payload 和同一 query，自然与间隔无关。该命题只保持已经编码的值，不恢复量化前信息，也不保证先前写入正确。

软更新 `m'=(1-g)m+gv` 若要对任意 `v` 都保持 `m`，需要 `g=0`；非零小门值不能给出任意长间隔的精确保持保证。若时刻 t 的误写概率为 `p_t`，不要求独立即可得到任一次误写概率上界 `min(1, sum(p_t))`。独立同概率且每次误写均破坏目标、没有后续修复时，旧 cue 的存活率才是 `(1-p)^L`。地址不同、相同 payload 或修复写都会改变“误写事件→任务错误”的关系。

进一步执行了纯事后确定性验证：[verify_gate_box.py](verify_gate_box.py)、[GATE_BOX_BOUNDS.json](GATE_BOX_BOUNDS.json)。没有新样本、重训或候选选择。权重与 bias 转成精确 F32 有理数，按三个预声明码盒求端点；同时包住十进制中心到 F32 的偏差、jitter 的 binary64 表示与加法误差、输入 F32 舍入、至多 8 次普通 F32 基本运算的 `gamma8` 界及渐进下溢保守项。严格符号判断均使用有理数，以下小数仅供阅读。

| 预声明事件码盒 | 保守最小 logit | 保守最大 logit | 结果 |
|---|---:|---:|---|
| write | 3.1702188434 | 3.6297255097 | 严格正 |
| hold | -5.7453603802 | -5.2858537139 | 严格负 |
| query | -4.1092754560 | -3.6497715277 | 严格负 |

在该 typed-code 域、上述数值假设以及 sigmoid 实现保持 `sigmoid(z)>=0.5 iff z>=0` 的条件下，门不会因为单纯增加干净 hold 的数量而产生误写或漏写。这比单次“样本上 0 错”更具体。脚本验证的是仿射 logit 及基本算术误差界，未形式化验证 NumPy 的 `exp`，也不认证 producer 或语义写权限。被污染的非写标记落入 write 盒时，区间结果同样保证它被判为写；污染反例保持成立。

## 5. 同一模型与真实 HIA 回灌

每个分布取预声明的前 4 个 base episodes、最大 gap，导出同一封存模型实际产生的写门决策。共 50,084 条 `<QQQqQ>` 记录：49,953 hold、119 write、12 reset；跨文件分块连续回灌，不在 chunk 边界 reset。每一步下次输入都来自原生核的实际返回。

[EPISODE_LAYOUT.json](replay/EPISODE_LAYOUT.json) 由 [verify_replay.py](verify_replay.py) 在本地 NumPy 2.3.5 重建已见原流，逐项检查 input hash、模型身份、实际门决策、payload/address、reset 位置及全部 50,084 个预期状态，与 ROG NumPy 2.1.3 生成物无差异。这是既有流的事后复核，独立新样本数为 0。

原生核执行报告在 [learned replay RESULT](../native_memory_hold/learned_replay_1/public/qualification_1/replay/RESULT.json)，SHA256 `ff105ac9828ae448b9765b0a8e1eae9032345e7c2dfc50856d694531e1b0058e`。实际 50,084 调用均返回并记录，误差预算为 0，错配为 0。后继 [cross-binding RESULT](../native_memory_hold/learned_replay_1/posthoc_binding_1/RESULT.json) 又将每条 40 字节源记录与真实 32 字节请求、8 字节返回逐字绑定，未新增 native 调用。选中干净 8 条查询均正确；污染 4 条中 2 条错误 payload 也被原生核精确保留。

本目录较早的 `EVALUATION_COMPLETE.json` 仍保留 `native_execution_claimed=false` 原字节；后续真实 native 证据由独立阶段记录。原生训练步骤为 0、原生门预测为 false，生产 slot 没有修改。

## 6. 成本、边界与工程接口

| 项目 | 实测或明确限定 |
|---|---|
| ROG 环境 | 既有 Python 3.11.15 / Torch 2.5.1+cpu / NumPy 2.1.3；单线程 CPU |
| 新依赖安装、模型下载、云提交 | 均为 0；复用此前已授权环境 |
| 最小源包 | 57,596 字节；[源码与清单](rog/SOURCE_BUNDLE.json) |
| 训练阶段内部计时 | 3.6065 s；其中 600 步优化 0.9655 s；另有 adapter 检查 0.2547 s |
| 首次全部测试内部计时 | 7.0816 s，含原 Torch consumer 的全部固定对照 |
| durable job 创建到终态 | 训练 5.016 s；测试 8.249 s |
| 训练/测试峰值 RSS | 302,649,344 / 505,098,240 字节 |
| 原生 learned 回灌 | 内部 0.4737 s；子进程总 wall 0.5771 s，CPU 0.5506 s |
| 每 episode 数值状态 | hard packed 8 B；soft payload 8 B；Temporal 16 B；DirectProgram 1024 B |
| 身份元数据 | 两槽研究 checkpoint 的 JSON body 示例 479 B；上述状态字节不含身份、模型、输入 batch 或 Python 对象成本 |

durable job 均 exit 0、日志完整且未截断；[EXECUTION_RECEIPT.json](rog/EXECUTION_RECEIPT.json) 公开能力、时间与原始 stdout/stderr 摘要。含账户/端点的原始过程封装只留在 `rog/private/`，排除出公开清单。运行秒数是这一小型实验的实测成本，不是 20 小时工作量声明。

研究 adapter 实查 10,001 次 identity hold 与 16 项 lineage/非法事件拒绝。它绑定 scope、session、model artifact、codec、objective、source frontier、generation、writer epoch、下一序号、单调时钟及 predecessor。reset 通过新 session 明确执行。hash 是一致性检查；checkpoint 恢复依赖可信调用者，持久化 frontier、防回滚及 producer 权限仍须由实际 owner/runtime 提供。原生 8 字节核只处理数值状态。

据此，下一步 MEM 接口应同时绑定写门 artifact、存储机制版本与读出版本；从软状态切换到硬保持时，不应默默沿用旧读出。PERC 提交带来源的 typed event，LEARN 产生写候选与读出，CTRL/runtime 检查可接纳的写入及预算，MEM 执行 admitted write/hold，VERIFY 独立检验状态与任务结果。producer 合法性和内容是否值得写入是两个条件。容量、淘汰、跨会话持久化、真实任务语义及七族闭环仍需各自的新合同与实验，不能由本轮两个槽的数值正确性替代。

## 7. 复现与公开文件

首次执行与每条原始结果均已保存。复现时将 [source_bundle.tar.gz](rog/source_bundle.tar.gz) 解压到新的空目录，使用具有已记录版本依赖的 CPU 环境，设置 `OMP_NUM_THREADS=1`、`OPENBLAS_NUM_THREADS=1`、`MKL_NUM_THREADS=1`，依次执行：

```bash
python -B research/cell_rsi_audit_20261228/memory_hold/run.py check
python -B research/cell_rsi_audit_20261228/memory_hold/run.py train
python -B research/cell_rsi_audit_20261228/memory_hold/run.py evaluate
```

源包已经包含封存合同和 source hashes，不包含本轮已训练模型/输出。脚本以 create-only 保存结果，拒绝重复覆盖已经开始的测试。重跑同种子是复现，不能计为新的盲测。本次已见生成器须退出下一轮候选选择所使用的最终保留集。

[PUBLIC_FILES.json](PUBLIC_FILES.json) 精确列出本目录可公开源码、源包、原始科学输出、过程投影与 replay 字节流；单个 blob 不超过 512,000 字节。HIA 原生构建、实际 journal 和交叉绑定由其独立公开清单负责，引用关系保持可查。
