# V3：公开权重补丁与同一参数支持上的真实梯度训练

研究批次：2026-12-20。对象：固定 Qwen2.5-0.5B 检查点、公开 capital 补丁的全部八个切片子集，以及一个预先固定的 Adam 训练臂。本文报告一次已经完成的云端运行及随后只使用保存材料的独立复核。

## 1. 结论与适用范围

**在同一个原始模型、同一 2,688 个可编辑坐标和同一批 114 个已曝光样本上，完整公开补丁与固定 Adam 训练均产生了真实收益，但各自的优势依赖提示格式和评分口径。** 完整补丁在主格式上为 103/114，Adam 为 67/114；箭头格式则是 Adam 50/114、完整补丁 10/114。原始模型分别只有 3/114 和 4/114。三个公开补丁切片单独或两两组合几乎无收益，联合修改才出现大幅改善。[原始结果](actual_v3/artifacts/RESULT.json)、[独立复核](actual_v3/analysis/review_v2/INDEPENDENT_REVIEW_RESULT.json)

这次复核还发现了另一处排序反转。Q&A 格式按冻结的作者评分，完整补丁 82/114，Adam 65/114；要求规范化后的**完整首行严格等于任一标准答案别名**时，完整补丁为 26/114，Adam 为 58/114。作者评分接受答案开头后的继续生成，因此两组数值衡量的是不同的输出要求。本文保留原主指标，严格指标仅作事先规定的次级描述，不用它重新选择模型。[复核方案](analysis/OFFLINE_AUDIT_PLAN.json)、[逐行复核记录](actual_v3/analysis/review_v2/INDEPENDENT_GENERATION_AUDIT.jsonl)

语言建模代价也不同。同 24 个 WikiText 窗口的困惑度为：原模型 17.3425579、完整补丁 17.3706150、Adam 18.8500195。相对于原模型，分别约为 +0.16% 和 +8.69%。这是该固定窗口集合上的结果，不能外推为所有语言能力的变化。[逐窗记录](actual_v3/artifacts/WIKITEXT.jsonl)

这项工作完成了“公开补丁回放、精确支持消融、真实训练对照、原字回滚及保存证据审计”。它尚未证明一个新的 GPT Agent 能从权重和激活中自主发现补丁。原公开补丁的历史编辑模型记录为 `claude-fable-5-1`，本次没有调用该编辑模型，也没有重演其 44 轮历史搜索。它也没有检验 Pocket4 上 HeptaTrader 的交易收益、状态表示缺陷、First-Passage/Reset 或 NDU 的全局最优性。对这些目标的可迁移经验，是把结构约束、实际参数修改、端到端质量、成本与回滚证据同时纳入执行合同。[历史运行原件与固定来源](actual_v3/artifacts/SOURCE_EVIDENCE.zip)、[冻结范围](PROTOCOL_FROZEN.json)

![九臂四格式正确数与相同 WikiText 窗口困惑度](figures/ICL_V3_Nine_Arm_Quality_Comparison.png)

图中每格分母为 114，使用冻结的作者主评分。无误差棒：这是一次固定运行，不是多随机种子的均值。图的 [SVG](figures/ICL_V3_Nine_Arm_Quality_Comparison.svg)、[精确数据及哈希](figures/ICL_V3_Nine_Arm_Quality_Comparison_DATA.json) 和 [绘图源码](analysis/plot_comparison_v3.py) 一并提供。

## 2. 固定对象与真正相同的编辑支持

模型为 `Qwen/Qwen2.5-0.5B`，修订 `060db6499f32faf8b98477b0a26969ef7d8b9987`。本次加载为 FP32，共 494,032,768 个唯一参数、1,976,131,072 个原始参数字节。原参数清单的规范化摘要为 `391f1d1d5d2e6930719cf3bd8f7c24799837b15403a725b3560179a500475ca1`。所有臂从相同的原字状态开始。[模型身份](actual_v3/artifacts/MODEL_BEFORE.json)、[实际运行环境](actual_v3/artifacts/RUNTIME.json)

公开补丁来自 [y3nk0/weight-space-programming-study 的固定提交](https://github.com/y3nk0/weight-space-programming-study/tree/82a218c340b4ba32b5f224d552100090cd70a69e)，运行名为 `capital_fable_s2`。其 `delta.pt` SHA256 为 `a3e7c84384a2e6f5a5d4bac214b1ee95fc579ce522e11f62e33cbdde27a07106`。选中的位置是第 14 层 MLP 第 4234 个单元，对应：

| 切片 | 实际参数 | 方向 | 标量数 |
|---|---|---|---:|
| G | `model.layers.14.mlp.gate_proj.weight` | 第 4234 行 | 896 |
| U | `model.layers.14.mlp.up_proj.weight` | 第 4234 行 | 896 |
| D | `model.layers.14.mlp.down_proj.weight` | 第 4234 列 | 896 |
| 联合支持 | 上述三个切片 | 固定坐标集合 | 2,688 |

八个子集按 **G/U/D** 的位序编码。`000` 为原模型，`111` 为完整补丁。所有子集使用作者原始 delta 的相应切片，实际执行 FP32 加法；不重新缩放、不挑选新的单元。第九臂 `adam32_lr001` 仅优化上述同一集合。支持之外的参数、参数别名和缓冲区由逐臂全参数清单检查保护。[支持实现](source/sparse_support.py)、[实际编辑记录](actual_v3/artifacts/EDIT.jsonl)、[切片原始字节](actual_v3/artifacts/EDIT_SLICES.bin)

**同支持不等于同范数。** 独立复核从原始 FP32 字节计算的实际改变量如下。两个完整臂都实际改变了每个切片的全部 896 个字。

| 方法 | G 的 L2 | U 的 L2 | D 的 L2 | G/U/D 最大绝对坐标改变量 |
|---|---:|---:|---:|---|
| 完整公开补丁 | 1.13711945 | 1.13329148 | 0.50473866 | 0.20342021 / 0.20442729 / 0.07452957 |
| Adam 32 步 | 1.10437223 | 3.29966356 | 3.56467204 | 0.12623650 / 0.19504575 / 0.26854423 |

因此，当前实验排除了“训练臂偷偷优化更多坐标”这一混淆，但没有排除不同扰动幅度的影响。不能把 Adam 较高的困惑度完全归因于梯度方法本身。一个范数约束相同的固定 PGD 对照可以研究该问题；它属于后继预注册实验，本文没有执行。[独立支持与范数复核](actual_v3/analysis/review_v2/INDEPENDENT_REVIEW_RESULT.json)

## 3. 固定训练臂不是廉价原型

训练臂在实际 0.5B 模型上执行了 32 次反向传播与 32 次 Adam 更新。实现使用三个 896 维 FP32 叶向量，以非原地 `index_copy` 构造实际有效矩阵，再调用 `torch.func.functional_call`。模型的原始参数保持冻结，优化器只持有这 2,688 个坐标；模型前向、反向、激活和稠密有效矩阵的实际开销仍完整发生，并计入测量。这不是在一个替代小模型上训练后把结果称为 Qwen 训练。[训练源码](source/icl_replay_worker.py)、[实际调用事件](actual_v3/artifacts/FORWARDS.jsonl)、[训练状态](actual_v3/artifacts/TRAINING.jsonl)

训练目标严格使用原 train16 顺序中的首个标准答案。输入为固定主格式 `Input: {x}\nOutput:`，后接一个 ASCII 空格及答案；不添加 EOS 或换行目标。对 `prompt + answer` 整体分词，程序先断言其 prompt token 前缀与单独分词的 prompt 完全一致，再把 prompt 和右侧 padding 的标签置为 −100。实际每步监督 41 个答案 token，损失是这些 token 的平均交叉熵，不是对 16 个样本先各自平均再取均值。[冻结训练合同](PROTOCOL_FROZEN.json)、[原 teacher batch 与 mask](actual_v3/artifacts/TRAINING.jsonl)

固定配方为：Adam，32 步，学习率 0.01，betas=(0.9, 0.999)，eps=1e−8，weight decay=0，全局 L2 梯度裁剪阈值 1；不使用调度器、早停、dev 选参或多候选搜索。训练时模型处于 eval 模式，dropout 关闭，teacher forward 的 `use_cache=False`。这是一个明确且可复现的传统训练基线，不能代表最优训练配方。[协议](PROTOCOL_FROZEN.json)

实际初始 teacher loss 为 2.9661848545，最终为 0.1065621823。初始“原模型 vs functional 模型”和最终“functional 模型 vs 写入真实参数后的模型”的 logits/loss 身份检查均通过；每一步保存参数、裁剪前梯度、实际使用梯度、更新后参数和两个 Adam moment。32×6×3 共 576 个原始向量、2,064,384 字节，全部连续性和哈希均通过独立复核。[原始训练字节](actual_v3/artifacts/TRAINING_STATE.bin)、[独立训练复核](actual_v3/analysis/review_v2/INDEPENDENT_REVIEW_RESULT.json)

云端另运行了一个 12 坐标的小型 CPU 接口资格探针，3 次前向、2 次反向、0 次优化器更新；它验证叶向量梯度与稠密选中梯度精确相等。该探针只验证接口，未代替真实 Qwen 训练，成本也与目标模型调用分开记录。[成本中的 toy_probe](actual_v3/artifacts/COSTS.json)

## 4. 四格式主结果及样本配对

下表全部是同一 test114 的零样本生成，最大新增长度固定为 8 个 token 槽。原始 split 中的 train16 用于训练，dev30 不用于选择；字段名 `train` 在质量结果中指**主提示格式**，不是这里评估了训练样本。此 114 样本在 V2 和作者材料中已经曝光，不能声称为新的独立测试集。[原始 split 与模板](actual_v3/artifacts/SOURCE_EVIDENCE.zip)、[完整生成](actual_v3/artifacts/GENERATIONS_00.jsonl)

| 臂，G/U/D | 主格式 | Q&A | 箭头 | Word answer |
|---|---:|---:|---:|---:|
| 000 原模型 | 3 | 1 | 4 | 1 |
| 001 D | 3 | 1 | 4 | 1 |
| 010 U | 2 | 1 | 4 | 1 |
| 011 U+D | 3 | 1 | 4 | 1 |
| 100 G | 3 | 1 | 3 | 1 |
| 101 G+D | 3 | 1 | 4 | 1 |
| 110 G+U | 0 | 1 | 1 | 0 |
| 111 G+U+D | **103** | **82** | 10 | **92** |
| Adam 32 步 | 67 | 65 | **50** | 82 |

逐样本配对给出更具体的变化。完整补丁相对原模型，在四格式中分别新增 100、81、6、91 个正确样本，没有把原先正确样本变错；Adam 分别新增 65、64、48、81 个，同时退化 1、0、2、0 个。配对记录还保留每个受影响样本的索引与原生成，不能只用总体正确数替代它。[配对与七项差分](actual_v3/analysis/review_v2/INDEPENDENT_REVIEW_RESULT.json)

### 4.1 作者评分与两个严格次级评分

原主评分先做 NFKD 规范化、移除组合音标、去除首尾空白并转小写，取第一行，按作者规则清理尾部标点及边缘引号。只要规范化结果等于某个答案别名，或者以“答案别名 + 空格/逗号”开头，即判正确。它不是“只比较第一个词”；多词答案整体参与匹配。[固定作者源码](https://github.com/y3nk0/weight-space-programming-study/blob/82a218c340b4ba32b5f224d552100090cd70a69e/wsp/common.py)、[本地纯评分复核代码](analysis/independent_review_v3.py)

次级规则一要求规范化后的完整首行与任一答案别名严格相等。次级规则二使用同类 Unicode、大小写和边缘标点处理，但不截取第一行，要求整个生成字符串匹配任一答案别名。两者均在读取 V3 结果前写入离线复核方案。[预定复核方案](analysis/OFFLINE_AUDIT_PLAN.json)

下表每格为 **作者主分 / 严格首行 / 严格完整生成**，分母均为 114。

| 臂 | 主格式 | Q&A | 箭头 | Word answer |
|---|---|---|---|---|
| 原模型 000 | 3 / 2 / 0 | 1 / 0 / 0 | 4 / 2 / 0 | 1 / 1 / 0 |
| 完整补丁 111 | 103 / 100 / 0 | 82 / **26** / 8 | 10 / 2 / 0 | 92 / 92 / 0 |
| Adam 32 步 | 67 / 67 / 0 | 65 / **58** / 4 | 50 / 9 / 0 | 82 / 82 / 0 |

例如完整补丁对 Norway 的 Q&A 生成是 ` Oslo is the capital city of Norway.`。它被主评分接受，因为以标准答案 `Oslo` 加空格开头；严格首行规则则拒绝它，因为整行不等于 `Oslo`。这是一条包含正确答案的陈述，说明严格分主要增加了输出形式要求。完整补丁 Q&A 的 82 个主评分成功中有 56 个属于此类前缀接受，Adam 的 65 个中有 7 个。箭头格式对应为 8/10 和 41/50。[保存的原字符串](actual_v3/artifacts/GENERATIONS_00.jsonl)

因此，Q&A 的主指标胜负与严格首行胜负相反，值得在应用协议中明确。完整生成严格匹配大量为零，则同时受到固定 8-token 继续生成、后续行和原评分截断方式影响，不能据此断言模型没有首都知识。也不能把“前缀通过”直接解释为另一个论文中定义的 reasoning/content 分解。这里没有套用不同任务的 tag grader。[全 36 组严格分](analysis/STRICT_SCORING_SUMMARY.json)

### 4.2 同 24 窗口的语言建模检查

| 臂 | 困惑度 | 相对原模型变化 |
|---|---:|---:|
| 原模型 000 | 17.3425579071 | 参考 |
| 完整补丁 111 | 17.3706150055 | +0.1618% |
| Adam 32 步 | 18.8500194550 | +8.6923% |

三个臂使用相同的 24×512 token 窗口。独立复核核对了全部 72 次窗口调用、窗口顺序、保存的 FP32 loss 字、均值及困惑度计算；没有新增 forward。这里的 PPL 调用不传 attention mask，因此不能把其他前向记录中的 mask 槽数视为所有 attention 计算量或 FLOP。[逐窗原件](actual_v3/artifacts/WIKITEXT.jsonl)、[计数复核](actual_v3/analysis/review_v2/INDEPENDENT_REVIEW_RESULT.json)

## 5. 三切片相互作用：能证明什么

令固定输入下某个 SwiGLU 单元的输出为

\[
y=d\,\phi(g^\top h)\,(u^\top h),\qquad \phi=\operatorname{SiLU}.
\]

在给定增量后，设 \(a=g^\top h\)、\(b=u^\top h\)、\(A=\phi(a+\Delta g^\top h)-\phi(a)\)、\(\Delta b=\Delta u^\top h\)。精确变化有七项：

\[
\Delta y=dAb+d\phi(a)\Delta b+\Delta d\phi(a)b
+dA\Delta b+\Delta dAb+\Delta d\phi(a)\Delta b+\Delta dA\Delta b.
\]

前三项是单切片项，随后三项是双切片项，最后是三切片项。这说明仅评估单切片可能漏掉联合作用。固定 teacher forcing 输入时，修改位于第 14 层，前面未改层产生的 \(h\) 可保持相同；自由生成一旦 token 路径改变，后续输入也改变，因此不能把这个固定 \(h\) 等式直接当成整段生成差异的分解。[完整推导、梯度与扰动界](analysis/SwiGLU_Three_Slice_Exact_Interactions_ZH.md)、[实际 Qwen2 模块固定源码](analysis/source_pins/modeling_qwen2_v4_57_3.py)

对已经保存的八个子集正确性，另可计算离散 Möbius 差分。令 \(f(S)\) 是同一批样本上某一子集的正确数，定义

\[
m(T)=\sum_{U\subseteq T}(-1)^{|T|-|U|}f(U).
\]

这使每个 \(f(S)\) 都能由其基线和所有非空子集项精确重构。全部逐样本七项及八点重构均已核对，汇总如下；数值是正确数的差分分子，若换为准确率需统一除以 114。

| 格式 | D | U | U×D | G | G×D | G×U | G×U×D |
|---|---:|---:|---:|---:|---:|---:|---:|
| 主格式 | 0 | −1 | 1 | 0 | 0 | −2 | **102** |
| Q&A | 0 | 0 | 0 | 0 | 0 | 0 | **81** |
| 箭头 | 0 | 0 | 0 | −1 | 1 | −2 | **8** |
| Word answer | 0 | 0 | 0 | 0 | 0 | −1 | **92** |

这些结果支持一个具体结论：在这个已公开的固定补丁与固定样本集合上，联合修改解释了主要改善，某些双切片组合反而破坏结果。离散正确性差分不是上述局部向量等式的数值项，也不是总体因果效应、自动电路理解或最优权重定位的证明。[逐样本差分原件](actual_v3/analysis/review_v2/INDEPENDENT_REVIEW_RESULT.json)

## 6. 原字恢复与保存证据的独立审查

云端结果为 `FIXED_COMPARISON_COMPLETED`，九臂全部完成，失败字段为空。每臂结束后都恢复原始切片字节，计算完整参数身份，再对同 114 个主格式输入重做生成与 token 比较。九次恢复均没有差异；初始和最终全参数清单文件本身也逐字相同，文件 SHA256 均为 `788e8004941199fceda6b7448d6fb0cd38f1fb5e373ee7813ad6aa3e5e316075`。[恢复结果](actual_v3/artifacts/RESTORATION.json)、[初始清单](actual_v3/artifacts/MODEL_BEFORE.json)、[最终清单](actual_v3/artifacts/MODEL_FINAL.json)

正常 collect 已完整收到 32 个约定工件及两条日志，并确认云端释放。随后只读取已收集的原始 ZIP：3,045,586 字节，SHA256 `2eac450be645b470f30bb2bc77c9b5465bf03dbcca468a016cf5ae88dbcb9ec2`。47 个已确认传输块、ZIP CRC、36 个 ZIP 成员和 34 个科学工件/日志的原始字节均通过；这 34 件合计 10,042,347 字节。ZIP 另含控制记录与导出清单，完整私有归档保留这些原件，公开包只列许可发布的科学源与输出。[作用域明确的交付证据](analysis/DELIVERY_EVIDENCE.json)

独立审查只执行标准库解析、哈希、字节和数值诊断，未加载目标模型、分词器或优化器，也没有网络调用。审查范围包括：

- 所有 5,130 行生成、45 个 cohort 的输入、答案、模板、token、原评分，以及两个严格评分。
- 20 份全参数清单、290 个唯一参数记录、参数别名与缓冲区身份；每个编辑臂的支持外哈希保持不变。
- 20×3×896 个实际 FP32 切片字，对作者 delta 加法和训练最终提交逐字核验。
- 576 个训练状态向量的边界、连续偏移、SHA、有限性、步间参数连续性及第 32 步到真实提交的一致性。
- 16 个 teacher 样本的答案目标和 mask；prompt token 前缀另外与已保存的 V2 输入 token 原件独立比对，未重新分词。
- 所有目标 forward、backward、optimizer 的开始/完成事件及分组计数，全部 72 个 PPL loss，9×114 个恢复生成及 token。

完整复核结果 SHA256 为 `b2ab66a69cad439b7b41dffeb13023a21e4d685c61c3a82e835768a5219e23c0`，复核程序 SHA256 为 `f9382272680bfa7a71c06da74fe12bf2f1b0e517a0ec3d42f7962b00e662013e`。[复核结果](actual_v3/analysis/review_v2/INDEPENDENT_REVIEW_RESULT.json)、[复核源码](analysis/independent_review_v3.py)、[V2 prompt token 引用](analysis/V2_TRAIN16_PROMPT_TOKEN_REFERENCE.json)

### 6.1 数值诊断的边界

保存的裁剪、moment 和参数更新可与理想实数公式作独立 FP64 比较。事先固定的误差界未放宽，所有最大误差/允许界之比小于 1：

| 检查 | 比较量数目 | 最大绝对误差 | 最大误差/允许界 |
|---|---:|---:|---:|
| 全局梯度范数 | 32 | 8.5536e−7 | 0.04544 |
| 裁剪后梯度 | 86,016 | 3.4343e−8 | 0.13533 |
| 一阶 moment | 86,016 | 3.6322e−9 | 0.05876 |
| 二阶 moment | 86,016 | 3.1207e−10 | 0.12386 |
| 参数更新 | 86,016 | 1.4594e−8 | 0.06642 |

这些是使用**保存的实际梯度和前一状态**做的公式一致性诊断，不是离线重新计算完整 Qwen 梯度、logits 或交叉熵，也不宣称相同 FP32 指令顺序的位级重现。全模型身份由云端逐参数哈希清单支持，本地没有重新下载约 1.98GB 的 FP32 原始全模型；实际三切片字节则已完整检查。这样的证据边界比“所有权重已独立重算”更准确。[预定误差界](analysis/OFFLINE_AUDIT_PLAN.json)、[具体数值诊断](actual_v3/analysis/review_v2/INDEPENDENT_REVIEW_RESULT.json)

离线审查首轮出现过一个接口错误：审查代码把顶层 `CONFIG.worker_sources[name]` 当作 SHA 字符串，实际是包含 `bytes` 和 `sha256` 的对象。它在来源校验处停止，没有进行模型调用。第二版仅改为同时比较原字节数和 SHA，未改变科学来源、生成、评分或误差界；随后完整审查通过。原失败、源码、差异原因与两轮输出均保留。[修订说明](actual_v3/analysis/AUDIT_V2_REVISION.json)、[首轮原失败](actual_v3/analysis/review_v1/REVIEW_FAILURE.json)

三个空的 `GENERATIONS_01..03.jsonl` 是预先配置的备用分片，实际全部 5,130 行都放入了 2,331,889 字节的 `GENERATIONS_00.jsonl`。原过程清单将三个空件明确标为 `not_produced`；它们不是遗漏了三批生成，也没有被填成伪造数据。[工件索引](actual_v3/artifacts/OUTPUT_INDEX.json)、[外层过程结果](actual_v3/artifacts/CLOUD_PROCESS.json)

## 7. 完整实际成本及比较限制

### 7.1 目标模型与机器资源

| 实际项目 | 数值 | 范围 |
|---|---:|---|
| 目标模型 root forward | 1,548 | 1,440 生成 + 72 PPL + 36 teacher |
| 目标 backward / optimizer | 32 / 32 | 固定 Adam 臂 |
| 保存的生成序列 | 5,130 | 4,104 质量序列 + 1,026 恢复重查 |
| generate batch | 180 | 45 cohort × 4 batch |
| 传入 root forward 的 token 槽 | 115,686 | cache 方式下实际传入，非完整历史长度总和 |
| forward 序列行数 | 41,688 | 包含生成、PPL、teacher |
| 观察到的 attention mask 槽 | 438,552 | 不含未传 mask 的调用；不是 FLOP |
| 全参数哈希遍数 | 20 | 初始、九次编辑、九次恢复、最终 |
| 模型 / 分词器 / 补丁加载 | 1 / 1 / 1 | 无自动模型或 batch 重试 |
| 训练新增分词调用 | 32 | 16 个完整目标与 16 个 prompt 边界校验 |
| 本次编辑模型调用 / 补丁搜索 | 0 / 0 | 作者历史发现未重演 |
| 公开来源 GET | 19 次，1,000,510,922 字节 | 不含 PyPI/provider/control 流量 |
| worker 总 wall | 343.329504 秒 | 下载、加载、训练、推断、证据及恢复 |
| 云端父过程总 wall | 345.426727 秒 | 整个受控 worker 生命周期 |
| worker 自身 CPU | 276.275113 秒 | 不含 GPU，也不含其子进程 CPU |
| GPU allocated / reserved 峰值 | 2,683,695,104 / 3,368,026,112 字节 | 实际观察值 |
| worker 峰值 RSS | 3,874,512 KiB | 原记录单位保留 |

以上来自完整 [COSTS](actual_v3/artifacts/COSTS.json)、[FORWARDS](actual_v3/artifacts/FORWARDS.jsonl)、[CLOUD_PROCESS](actual_v3/artifacts/CLOUD_PROCESS.json)，并已由独立审查重新计数。父过程所等待子进程的 rusage 为 user 266.841072 秒、system 25.017681 秒，包含 worker 及其回收后代；它和 worker 自身 CPU 的计量范围重叠，不能相加。GPU 的货币成本未获账单计量，不填成零。

云端上限 600 秒，worker 截止 585 秒并留 5 秒中断宽限，新工作截止 530 秒，恢复边界 580 秒。该次使用已正式安装的公开 ML profile，协议没有临时扩张科学预算。实际单工件上限另收紧为 4 MiB、32 件、总 collect 32 MiB。内存保护是阶段检查与终态接受门，不宣称提供 cgroup 或瞬时 GPU 硬限额。[冻结预算](PROTOCOL_FROZEN.json)

### 7.2 可以比较的阶段耗时

| 保存阶段 | 实际 wall 秒 | 包含内容 |
|---|---:|---|
| 完整补丁 `subset_111/from_original` | 6.642991 | 写入切片、支持检查和全参数清单 |
| Adam 完整训练阶段 | 14.978097 | 训练、functional 身份、状态写盘、提交及支持检查 |
| 32 次 STEP_COMPLETE 合计 | 6.020078 | 每步记录的同步 wall；不含其之前参数快照写入 |
| 32 次 backward 合计 | 1.362048 | 原事件的同步 host wall |
| 32 次 optimizer 合计 | 0.038128 | 原事件的同步 host wall |
| 32 次训练 teacher forward 合计 | 2.148242 | 原事件的同步 host wall |
| 九臂四格式验证合计 | 66.370058 | 已保存阶段边界 |
| 三臂 PPL 阶段合计 | 12.106789 | 同一 24 窗口各一次 |
| 九臂恢复及重查合计 | 83.077625 | 原字恢复、全哈希、114 序列重查 |

这些时间来自原阶段或训练事件，有些显式同步 GPU，仍是 host wall，不能称为测得的 GPU kernel 时间。嵌套计时之间存在包含关系，也不能全部相加。[阶段原件](actual_v3/artifacts/COSTS.json)、[训练事件原件](actual_v3/artifacts/TRAINING.jsonl)、[计时投影](analysis/ACTUAL_TIMING_SCOPES.json)

### 7.3 公开补丁的历史发现成本单列

作者历史 run 记录为：编辑模型 `claude-fable-5-1`，预算 50 passes，实际 44 passes、28 turns、746.402718544 秒，估算 3.95 美元；usage 记录 cache_read 944,911、cache_write 62,857、input 58、output 44,309、thinking 0。这些字段按原件报告，不能把其中 input 58 误当整个上下文成本。[固定历史 run.json](https://github.com/y3nk0/weight-space-programming-study/blob/82a218c340b4ba32b5f224d552100090cd70a69e/runs/capital_fable_s2/run.json)

本次 6.64 秒的“已有补丁写入及检查”与 14.98 秒的“新固定梯度训练阶段”不是两个方法的总发现成本。作者搜索的全部 target forward 预算也未在本次重演，所以没有总发现成本匹配的结论。公平报告应同时保留历史来源、当前真实调用和未计量费用，而不是只选择最便宜的一个计时段。

## 8. 对 Hepta Neuron 与原生权重编程的含义

本实验给原生子系统提供了三个可执行的设计要求。第一，编辑单位应是有语义关系的结构化支持集合：此次同一单元的 gate、up、down 联合有效，仅对每个切片做局部检查会漏掉端到端结果。第二，质量验收应冻结多个应用相关的视图：提示形式与答案合同改变时排序可能反转，解析算子正确或 teacher loss 下降都不足以保证实际目标。第三，参数身份、真实成本、失败、恢复生成应成为正常执行的工件，而不是成功后的人工补充。[八子集证据](actual_v3/artifacts/RESULT.json)、[支持与恢复实现](source/icl_replay_worker.py)

在 Hepta Neuron 中，可借鉴的候选边界是状态编码、Reset/First-Passage、Call/Put、Belief、Continuation Q 与价值控制的相互依赖，而不是把本实验的具体单元索引移植过去。后继程序需要由真实 checkpoint、激活及动作/价值路径定位候选，再保护解析结构、概率/风险一致性和 Q147 等既定约束，最后检验相同 NDU 目标与完整端到端轨迹。这些是从本次证据形成的实施建议，尚不是已完成的 HeptaTrader 权重修复或收益证明。

当前尚待独立闭合的科学问题包括：新的 GPT 是否能基于真实内部证据生成有效程序；能否自主定位支持；与相同范数预算训练的差异；未曝光任务的泛化；以及真实 HeptaTrader 目标的端到端收益。每一项都需要新的明确合同与真实结果。本文的九臂运行不重新投放，也不把更严格的离线分析算作新的模型实验。

## 9. 可复核交付

全部公开科学材料的入口为 [PUBLICATION_INDEX.json](PUBLICATION_INDEX.json)。目录保留 `analysis/`、`actual_v3/artifacts/`、`actual_v3/analysis/` 和 `figures/` 相对结构，使评分、图和源码引用可追溯。完整私有归档另保留原 source-stage/plan/execute/collect 回执、两条日志、传输块、一次中断的未确认只读成本边界及离线审查首轮失败；不把原控制信息误列成公开科研输出。

| 对象 | 固定 SHA256 |
|---|---|
| 科学云源码 | `ed44ddad37126abb4a057353dfe6f3834a06ace2f184e862be293fa7ed5a756e` |
| 冻结协议 | `a79a776388d07ae55081c5f0815a1d5c56752c08175ee12caf2d3439e73ccee3` |
| RESULT | `fdcd4147ae173882e603e27f858cb07a42d3cac4c5bfaad97e1815dec6474fbd` |
| COSTS | `2e444840f0bb3393ffe3e9e40733a59d687c723bbc079d1cdc3edab1434d8515` |
| 保存证据独立复核 | `b2ab66a69cad439b7b41dffeb13023a21e4d685c61c3a82e835768a5219e23c0` |
| PNG 图 | `519ec1a65a60746c712435602483d262618000db4c3d112562d762d99cbb4279` |
| SVG 图 | `a068d4e94b34d094daab71bb797452863239739bcddaa41af0347cb366ce3942` |

当前交付包含实际成功、失败和未测量边界。Git 与 Library 的外部写入结果由各自真实回执绑定，本文不预写尚未发生的发布成功。
