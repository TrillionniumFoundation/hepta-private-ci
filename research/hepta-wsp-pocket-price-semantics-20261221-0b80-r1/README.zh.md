# Pocket4 PRICE 标签、评分器与固定校准语义：独立只读复核

日期：2026-12-21。对象为既定 candidate `8fe51f…` / adapter `94a8a2…`，不是当前线上活动指针或服务部署身份的刷新。

## 结论与范围

本轮没有发现可通过交换七类标签、翻转收益符号、把交叉熵改成相反评分方向、或改 argmax 轴修复的问题。原训练 32 行的标签、row ID、父/子 raw input ID、outcome receipt 与时间条件全部一致。原始评分器仍在 20/32 行选择 class 0，而这 32 行实际最小收益为 −8.931904228658416 bps，确实没有低于 −10 bps 的 class 0 真值。没有 class 0 训练标签本身不是编码错误。[本轮保存结果](output/RESULT.json)

**必须区分 raw PRICE、固定 PRICE 校准、ACT 正确性评分与交易收益。** 原始 PRICE 头为 1/32；已保存的 V3 PRICE 校准为 9/32，与同训练集先验同为 9/32。已暴露历史 480 行上的原固定校准为 193/480，同先验也是 193/480；两者在这 512 行都选择 class 3。不能将 raw 的低准确率写成整个校准后输出的准确率，也不能将这些先验主导的命中写成新权重编辑学会了状态区分。完整对照来自此前已完成的保存结果，本轮没有重新应用校准器。[旧评分表](https://github.com/TrillionniumFoundation/hepta-runtime/blob/fdd8d91f99234e906dad3b14549c9646cbb36965/experiments/weight/laya_price_readout_20261220_4e1f/saved_calibration_20261220_v1/COHORT_TABLE.csv)

本轮是对原审计的独立来源复核。此前 `d50177994d…` 已完成 512 行标签/codec 审计；本次恢复该公开证据后明确复用，**不把重复核到的 32 行一致性、七类顺序或校准公式称为首次发现**。本次新增的是 Pocket4 原件、原 training job 源 pin、当前研究 checkpoint 与既有 capture72 的重新连接，以及为联合可达性结论补清输出语义。新增模型、encoder、tokenizer、权重修改、标签置换搜索、拟合、梯度步和校准应用均为 0。[旧标签审计](https://github.com/TrillionniumFoundation/hepta-runtime/blob/d50177994d679be37a2945f25e573c993038140b/experiments/weight/laya_price_readout_20261220_4e1f/label_contract_audit_r1/PRICE_LABEL_CONTRACT_REPORT_ZH.md)

## 1. 原件和实际训练源绑定

| 对象 | 固定身份 |
|---|---|
| 子 candidate | `8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a` |
| 子 adapter SHA256 | `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` |
| 子 manifest SHA256 | `4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9` |
| 父 candidate | `76d6b1bf3d1b00505277c88a6d93159f3f17fe2511a65f21fc99647cf56b8ff6` |
| 父 adapter SHA256 | `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73` |
| 父 manifest SHA256 | `e95792264cb554d8d091d6d8e6ef65d68b293f8df2a9c29cb418e2251273f904` |
| 原 dataset | 6,280,109 B；`3d433188692b36ae93cef13192a79397f64e256a6788e0adc401b188e47452e9` |
| 原 runtime release | `08082d837b9c3d27ed2dc8dd1c87250536880120abec26a9861f983e7c08e223` |
| 原 job 文件 | 33,744 B；`22f165d29acf615af26acf361d8b1dbaaa26e6644db443cb1a17ebf04648a1d7` |
| capture72 job pin | `6aa613e66402422a3a3e8061d5d4b64543579e4823518dd39cccd2d39131b5a5` |

最后两种 job 序列化只差末尾一个 LF：已验证 `SHA256(original_job_bytes + b'\n')` 恰为 capture72 job pin。它们没有语义字段差异。capture72 前 32 个 PRICE 条目的顺序、row ID、input ID 与本轮原始样本重建的值全部相同。[连接记录](CAPTURE32_IDENTITY_JOIN.json)

本轮最初读到服务 release `5662989…`，但没有把它冒充原训练源。最终以原 job 的 `runtime_sha256` 核对 `08082d…` 中实际的 `data.py`、`dataset.py`、`resident_train.py`、`resident_predict.py`、`resident_row_accounting.py`、PRICE input 和 V3 calibration 源。父 manifest 绑定的旧 `dataset.py` 为 `c5e303…`，其区间、标签公式和问题定义与该原始训练源一致；差异主要涉及来源校验与输入字段顺序恢复。完整文件 SHA 见 [SOURCE_PINS.json](SOURCE_PINS.json)。

原 loader 还校验 Laya 0.3.28 的 `CODE_BLOBS`。本包读取的 `common.py` SHA256 为 `09367ede…1191e7f`，其 Git blob 为 `45b5e2a43d437cb50e4ac41320c4c18181749cda`，与该检查一致。没有导入这些模型源执行 forward。

## 2. 标签的单位、方向和区间

原 `data.label()` 使用第一个不早于 `anchor+300s`、且不晚于其后 5 秒的有效未来 mid。保存的数值与分类关系为：

\[
u=10000\left(\frac{M_{future}}{M_{anchor}}-1\right)/100,
\qquad r_{bps}=100u,
\qquad y=\operatorname{bisect\_right}([-10,-3,-1,1,3,10],r_{bps}).
\]

`target_scaled` 是 bps/100，数值也等于百分比点。正值表示 mid 上涨；标签量不包含 spread 执行、手续费、持仓、Call/Put 或已实现利润。原训练分桶与问题文字都采用如下顺序。

| 索引 | mid 收益区间（bps） | 原 train32 真值数 | 原父/子保存 raw 预测数 |
|---:|---|---:|---:|
| 0 | \((−\infty,−10)\) | 0 | 20 |
| 1 | \([−10,−3)\) | 5 | 0 |
| 2 | \([−3,−1)\) | 8 | 1 |
| 3 | \([−1,1)\) | 9 | 0 |
| 4 | \([1,3)\) | 5 | 2 |
| 5 | \([3,10)\) | 4 | 8 |
| 6 | \([10,\infty)\) | 1 | 1 |

本轮只 JSON 解码原 32 个指定 anchor 的 300 秒 outcome。其余 480 个 sample 的 outcome 与全部 900 秒 outcome 均只做词法跳过；全 dataset 原字先核 SHA。32 个目标都与 candidate receipt 一致，没有恰落区间边界的值，范围为 −8.931904228658416 至 10.674694274970253 bps。只读审计没有更换样本、修标签或搜索置换。[计划](METADATA_AUDIT_PLAN.json)；[审计器](extract_fixed32_metadata.py)

原 `d501779…` 审计已有更广覆盖：512 行分桶/摘要/时序一致；152 行能从同一原件其他历史输入中的报价独立复算未来端点，其中包含原 train32 的 10 行；其余 360 行没有该种独立报价覆盖。本轮没有再做这项端点复算，也没有把 outcome receipt 的哈希当成所有未来行情已独立核验。

## 3. 七个候选如何变成七个分数

原 `question(300)` 构造 choice 类型和字符串键 `"0"` 至 `"6"` 的 `crit`。`render_options()` 沿这个字典的插入顺序渲染 `k: description`；`build_head()` 在没有 `option_order` 时使用 `range(7)`。原训练和预测均调用同一 `encode_rows()`，没有传选项置换。

RAW 输入恢复固定字段顺序 `instrument, anchor_ms, reference_mid, horizon_sec, columns, quotes, quantity`。canonical JSON 的键排序因此不会直接改变原 state 文本顺序。actual child 与 parent 的 profile 都是 `LEGACY_RAW_CAUSAL_QUOTES_V1`；源码内存在的 compact 分支不是这次 candidate 的输入。

七个 marker 的表示经过共享 scorer：

\[
z_k=w_3^T\,\mathrm{GELU}(W_1\,\mathrm{LayerNorm}(m_k)+b_1)+b_3.
\]

`scorer.3` 为共享的 **1×768** 评分权重；七类是七个输入 marker 位置，不是七条独立分类权重行。`squeeze(-1)` 只去掉每个 marker 的单分数维，输出为 `[batch,7]`。训练对直接的 `target_class` 做交叉熵；预测 `softmax(-1)`，正确性 `argmax(-1)`。没有发现 argmin、符号取反或 batch 轴与类别轴混用的分支。

已有原 72 capture 的字级 codec 审计记录：七个 marker 全有效，qtype=0，位置统一为 `[49,60,76,91,106,121,137]`；前 150 个 token ID 完全相同，七个选项 span 互异，完整长度 379–846，小于 1024。这些是引用已完成记录，本轮没有重 tokenize 或重新解码词表。原源规定语义顺序、原字节核对 marker 布局，两项证据的范围不同。[原 codec 摘要](https://github.com/TrillionniumFoundation/hepta-runtime/blob/d50177994d679be37a2945f25e573c993038140b/experiments/weight/laya_price_readout_20261220_4e1f/label_contract_audit_r1/AUDIT_SUMMARY_PUBLIC.json)

### 温度、问题类型和 ACT 的区别

Laya 的三个 qtype 是 choice/score/noul；PRICE 用 choice=0。`temperature` 缓冲区长度 3，不是七个 PRICE 类的独立温度。本路径的 `forward()` 返回 raw logits，没有读取该温度；resident 训练与预测直接取 raw `softmax(-1)`。在理想算术下，对全部七类使用同一正温度本来也不能改变 argmax。

ACT 为二分类，原监督含义是 **冻结 parent 的 raw PRICE 答案是否正确**：索引 0=ACT/正确，索引 1=ESCALATE/错误。它不是 PRICE 的“第零档/第一档”，也不是买/卖或 Call/Put；原代码明示 `action_target_is_trade_permission=false`。ACT 数值输入包括 768 维 pooled 表示及 raw PRICE 的四个统计量：最高概率、前两名概率差、归一化熵、候选数/255。detach 只断梯度，PRICE 参数改变仍会改变这些值。

这还约束解释方式：raw parent 答案、child raw 答案和最终 V3 校准答案不相同时，旧 `parent_correct` 不能直接当成新答案正确性的标签。原接口明确叫冻结 parent 正确性，因此这里定位的是**目标语义不能混用**，不是将明确声明的监督擅自判成实现 bug。ACT40 上最终 V3 PRICE 答案的重新标注/评分没有在本轮执行。

## 4. V3 校准的确切公式和数据来源

实际绑定源为 `resident_price_calibration_v3.py`，SHA256 `623e2e871644d6f68efaba91e331150da0a453b557155aec4665b21b28dd0a96`。它不是 `softmax(z/T + log_prior)`，也不是只有正温度缩放。

令原 32 个训练标签计数为 \(c_k\)，各行 raw 概率经过仅处理总和舍入的归一化后为 \(p_i\)，定义

\[
\pi_k=\frac{c_k+1}{32+7},\qquad
\mu=\frac1{32}\sum_i p_i,\qquad
r_i=p_i-\mu.
\]

源码用同一批 32 行的原标签及最终 child 保存 raw 概率求 Brier 二次目标：

\[
C=\sum_i r_i^T(e_{y_i}-\pi),\qquad
D=\sum_i\|r_i\|_2^2,
\qquad
\alpha=\operatorname{clip}_{[0,\alpha_{max}]}(C/D),
\]

其中 \(D=0\) 时令 \(\alpha=0\)，全同标签时按定义令 \(C=0\)；

\[
\alpha_{max}=\min\left(1,\min_{k:\mu_k>\pi_k}\frac{\pi_k}{\mu_k}\right).
\]

若浮点非负截距检查失败，源码最多 8 次 `nextafter` 朝零缩小上限。实际输出为

\[
\tilde q_k=\pi_k+\alpha(p_k-\mu_k),\qquad
q_k=\tilde q_k/\sum_j\tilde q_j.
\]

实际保存值：\(C=0.04313058341377532\)，\(D=1.085017551295734\)，\(\alpha=0.0397510467570488\)，\(\alpha_{max}=0.09029649466914888\)。先验为 `(1,6,9,10,6,5,2)/39`。先验、均值与系数都来自原 32 行；没有新增独立校准数据。训练 cutoff、row ID digest、raw probability receipt digest、parent 和 adapter 都绑定在校准 profile 中。[保存校准摘要](CALIBRATION_SCOPE_SUMMARY.json)

这里每类的截距 \(\pi_k-\alpha\mu_k\) 不同，因此可以改变 argmax；正的共同 logit 温度则保持排序。七个类的身份从未重排。\(\alpha\ne0\) 表明概率还保留缩小后的条件变化，不能据“有限数据上都选 class 3”证明所有可能输入都输出同一概率或同一动作。

## 5. 已保存的质量结果：不同输出分别报告

以下数值直接取自此前固定校准评分的 CSV/JSON；本轮校准 apply=0、fit=0。原统计使用保存 raw 概率，不能与 FAILED552 的另一数值 epoch 末位合并。[旧完整聚合](https://github.com/TrillionniumFoundation/hepta-runtime/blob/fdd8d91f99234e906dad3b14549c9646cbb36965/experiments/weight/laya_price_readout_20261220_4e1f/saved_calibration_20261220_v1/AGGREGATE_RESULT.json)

| 样本 | 已保存输出 | 命中 | mean NLL | mean Brier |
|---|---|---:|---:|---:|
| 原 train32 | child raw | 1/32 | 2.3504294451001884 | 0.9829790930804314 |
| 原 train32 | 原固定 V3 校准 | 9/32 | 1.6834371928823815 | 0.7949825827383402 |
| 原 train32 | 原训练先验 | 9/32 | 1.6838880218104881 | 0.7950361604207759 |
| 已暴露 historical480 | child raw | 28/480 | 2.337626204365555 | 0.9841235958579619 |
| 已暴露 historical480 | 原固定 V3 校准 | 193/480 | 1.7043234473590398 | 0.7955167148973368 |
| 已暴露 historical480 | 原训练先验 | 193/480 | 1.7039796320806793 | 0.7951429980276135 |

V3 与先验在 train32、historical480 上的 argmax 分别一致 32/32、480/480，都是 class 3；概率向量则每行不等于先验。校准相对先验在同训练样本上略降 proper score，在历史 480 行上 mean NLL 高 0.00034381527836046345、Brier 高 0.00037371686972329627。它没有显示超出先验的答案区分收益。480 行全部旧且已曝光，时间窗口存在重叠，不提供新的独立泛化或置信区间。

### ACT40 的保存指标与未报告项

对 **ACT 二分类头**，原冻结温度是 2688.9150390625，接受门为 5/6。旧已完成的 actual latest GPU capture 汇总记录温度后 CE≈0.809268695；原40行的部署函数资格记录为 **ACT 接纳 0/40、平均名义成本 0.5**。四臂原 Torch 对照也均为 0/40 和 0.5。这些是原 `parent_correct` 二分类与原成本函数的记录；0.5不是实际交易亏损，raw 二分类 argmax 也不能替代带温度/阈值的接纳决策。[原 ACT40 资格结果](https://github.com/TrillionniumFoundation/hepta-runtime/blob/fdd8d91f99234e906dad3b14549c9646cbb36965/experiments/weight/laya_act_protected_edit_20261220_4e1f/TORCH_RESULT.json)

对 **PRICE 的 V3 校准在 ACT40 输入上**，本轮核查的已发布 V3 cohort 表仅列 train32 和 historical480；没有取到 ACT40 的同口径 V3 PRICE 命中/NLL/Brier。该项保留为未报告，没有调用校准器补算，也没有将 ACT40 的 raw PRICE 20/40、二分类 CE 或接受数冒充 V3 PRICE 质量。

## 6. 对权重修复结论的实际约束

原标签/选项映射一致削弱了“靠交换类名就能修复 raw 失败”的解释。共享 W3 的七个输出来自 marker 表示，必须研究可编辑表示与评分结构，而不是不存在的七条分类权重行。

已独立核验的 W3-only 上界和随后四个 W1 可改行+W3 的联合上界，针对其明确声明的 raw margin、原名义父中心预算和混合理想族，排除 31 个原错误训练行的修复。它们没有证明任意上游、不同预算、最终 V3 输出或 ACT/NDU 目标全家族不可能。本轮没有扩大参数范围或预算，也没有再做拟合。

当前源码语义资格与数值执行资格要分开：此前 552 父子尾部重放仍是 **FAILED**，CPU设备边界和 264/552 complete-NOOP 失败不因本元数据核验而消失；15 步探针的设备打开观察也没有回填原运行未记录的时序。当前报告既不晋升 candidate，也不认证所有后端/因子的数值等价。

仍未知的具体因果项包括：原表示的选项文字效应与位置效应各占多少，哪些可编辑状态电路能带来独立数据上的增益，以及 raw/校准后答案与 ACT 正确性监督如何在同一端到端目标下结合。观察到 option0 偏多不能单独决定这些原因。本次没有为搜索更高分重排输入、标签或校准参数。

## 7. 执行账本与复核材料

唯一 metadata audit job：`1a29a730e05-d253-5e61`，exit0，stdout完整、stderr0。固定 `/usr/bin/python3 -S`、nice15、CPU quota100%、RLIMIT_AS 256MiB、CPU30秒、外部wall60秒、单输出文件2MiB、NOFILE64。仅原 stdlib JSON span parser 的九个明确列出的函数经过 AST 白名单提取；模型、capture 和模块 import 均未执行。脚本还断言未加载 Torch、NumPy、Transformers、Tokenizers 或 Safetensors。

核验主体 CPU **0.931415895 秒**、wall **0.9379378291778266 秒**、RSS峰值 **41,340 KiB**；该时间截点在输出序列化之前，不能冒充包含远端读取/传输和报告整理的端到端成本。stage job `1a29a72dce2-d253-5e58` 和其他只读源发现进程单独保留。

审计器 SHA256：`89e6f1a056813e82ea2df98e4abcfc07537868718556101454774c355149c8be`。
冻结计划 SHA256：`f25ecabfba1512c0c64ad696d10b7d8cc12c4c71b19937ddfe7bd94737824632`。
原 RESULT SHA256：`fa744c64a4b6b110327f75cc97629e46f7bba47086629d652caecf9bfb56a618`。

完整私包保存所消费的原源、原 job/candidate、32行原始样本子集及 receipt、逐行核验、进程原日志与文件级清单。完整6.28MB dataset仍由已持久化的原标签包提供，依赖见 `INPUT_DEPENDENCIES.json`；不把抽出的32行子集冒充完整原文件。原源快照保留原有作者和许可身份，本报告不重新许可上游源。
