# Pocket4 真实权重的冻结 PRICE 头编辑：公开研究记录

本目录记录真实 Pocket4 父/子 adapter、既有冻结缓存，以及同一末层支持和预算下的直接求解、Adam、PGD 对照。结论是：**8 个入选候选均未改变这 32 行的 argmax，仍只正确 1/32；没有候选获准采纳。** CE、Brier 与 log-score NDU 的小幅改善不等于分类能力、ACT、交易收益或财富 NDU 提高。

本目录不声称已经让 GPT 自动修复大语言模型内部电路，也不声称 Hepta Neuron 的状态、First-Passage/Reset、Call/Put、Belief 和 Continuation Q 已全部定位修复。最近文献与本次实际复现范围见 [LITERATURE_AND_REPRODUCTION_ZH.md](LITERATURE_AND_REPRODUCTION_ZH.md)。

## 1. 证据与数据角色

| 文件 | 含义 |
|---|---|
| [RESULT.public.json](RESULT.public.json) | 第三次编号执行的公开聚合结果，含真实 native 物化、预算、完整 32 行结果、消融与诊断 |
| [ALL_36_FIT_CANDIDATES.public.jsonl](ALL_36_FIT_CANDIDATES.public.jsonl) | 全部 36 个拟合候选的 TRAIN/selection 指标、求解残差、预算与 A 摘要；不只保留最优者 |
| [PRIOR_BASELINE.public.json](PRIOR_BASELINE.public.json) | 看过历史结果后加入的类别先验 sanity baseline；不属于同支持/同预算比较 |
| [NDU_FROZEN_HEAD_ANALYSIS_ZH.md](NDU_FROZEN_HEAD_ANALYSIS_ZH.md) | 直接法、风险调整 log-score、单调条件和数值 gap 的推导 |
| [五模块审阅](review/Pocket4_Five_Module_Review_20261230.public.md)及[公开检查](review/Pocket4_Five_Module_Review_20261230.public.json) | 输入身份、异常恢复、空选择的三个已复现实现缺陷及修复边界 |
| [实际 checkpoint 与数据源审计](audit/Pocket4_WSP_Audit_20261230.public.md)及[审计聚合](audit/Pocket4_WSP_Audit_20261230.public.json) | 对应原记录时点的运行状态、数据源故障链、权重和既有缓存身份；其中 480/226 指标明确属于既有研究，不是本轮 32 行新执行 |
| [SOURCE_IDENTITIES.public.json](SOURCE_IDENTITIES.public.json) | 本目录源码身份、publisher 身份与外部 native 依赖 |
| [CLI 补验 R3](VALIDATION_CLI_R3.public.json) | 已有匹配 Torch 环境中四个 CLI 的真实帮助命令全部通过；旧缺依赖及中断记录保留，不计为模型实验 |

**这 32 行全部已在此前研究中暴露。** 本轮仍按时间顺序划分：行 0–15 拟合，16–23 选择，24–31 回顾重放。重放检查 anchor 严格递增，并检查前一分区标签已成熟后才进入下一分区。此检查保持时间契约，但不能把已经看过的最后 8 行变成新的独立 holdout。

拟合进程只使用前 24 行，并记录未读取回顾尾部做候选评估；之后用已冻结的选择重放全部 32 行。数据暴露历史依然存在，因此全部结果属于历史诊断。新的独立未来行数为 0。公开包保留聚合数值和身份，不包含私有输入缓存、adapter 字节、行身份或本机绝对路径；真实重放需要经授权取得原输入。

## 2. 实际模型路径：不能用合并 BA 冒充原 F32 前向

缓存入口位于冻结 LayerNorm 之后，每行有 7 个有效 PRICE marker，每个 marker 为 768 维。重放严格沿用实际路径：

1. scorer.1 的 base linear；
2. 原有嵌套 LoRA `F.linear(F.linear(x, A), B)`，仅加到该层输出行 0–3；
3. exact GELU，`approximate='none'`；
4. scorer.3 的 base linear 加其嵌套 LoRA，输出共享 scalar score；
5. 对同一行的 7 个分数进行 softmax/argmax。

原 32 行的七个 marker 均有效，因此这里省略的 mask 不改变这些已捕获行；这个事实不能推广到任意新缓存。CPU 父/子重放与已有 GPU 记录的最大绝对差分别为 `6.4373016357421875e-06`、`6.198883056640625e-06`，低于固定容差 `2e-5`。它们不是跨设备逐位相同的声明。

本轮只编辑 `model.scorer.3.A`，冻结 B、第一层、encoder 和其他全部张量。在实数有效末层坐标中：

\[
w_{\mathrm{eff}}=w_3+BA,\qquad A'=A+d^\mathsf T/B,\qquad d\in\mathbb R^{768}.
\]

这里 B 是非零标量，因此 rank-one LoRA 并不把 d 限制为固定的一维方向；A 可以覆盖全部 768 个有效行坐标。限制来自冻结表示、支持集与极小范数预算。候选随后转换为真实 F32 A，再沿原嵌套前向重放；实数合并公式不替代这一执行检查。

最后一层 bias 也由七个选项共享。实数模型中 `softmax(s + b·1) = softmax(s)`，因此修改一个共享 scalar bias 不能改变选项概率与排序。普通多类别模型的“逐类别 bias 修复”不能直接移植；增加七个独立 bias 会改变允许的模型与支持集，必须另做对照。

## 3. 32 行结果与分层消融

下表使用同一公开结果中的 all32 指标；CE、Brier 越低越好，log-score NDU 越高越好。所有下表模型均为 **1/32 正确**；所有编辑/消融相对父模型的 argmax 变化均为 **0**。

| 模型/候选族 | CE | Brier | log-score NDU |
|---|---:|---:|---:|
| 父 adapter | 2.352706005 | 0.983678833 | -2.471407592 |
| 去掉两层 LoRA 的 pretrained head | 2.352784379 | 0.983704429 | -2.471490552 |
| 只换历史子权重第一层 | 2.352678692 | 0.983670670 | -2.471378579 |
| 只换历史子权重末层 | 2.350456878 | 0.982987165 | -2.469020820 |
| 历史子权重两层 | 2.350429465 | 0.982978960 | -2.468991705 |
| direct | 2.339485596 | 0.979642995 | -2.457374721 |
| retained_direct | 2.339485321 | 0.979642688 | -2.457374462 |
| permuted_labels | 2.339484866 | 0.979639592 | -2.457374420 |
| norm_matched_random | 2.351737347 | 0.983388123 | -2.470378590 |
| CE_Adam | 2.349216295 | 0.982626910 | -2.467701337 |
| CE_PGD | 2.339484468 | 0.979640453 | -2.457373869 |
| NDU_Adam | 2.349227623 | 0.982630303 | -2.467713363 |
| NDU_PGD | 2.339484439 | 0.979640701 | -2.457373795 |

“全部候选仍为 1/32”严格指完成全量重放的 **8 个入选候选**，不能误写成全部 36 个拟合候选都做过 32 行评估。完整 36 个记录只有各自的 fit16 与 selection8 评估。历史子权重还改变了第一层，是描述性参考及分层消融，不是同数据、同计算预算的随机对照训练。

八个入选候选在最后 8 行均正确 0/8；均不满足要求严格正确数增加的采纳门。即使历史指标满足该门，缺少独立未来数据仍不能采纳。最终 `adopted_candidates=0`、生产权重写入为 0。

## 4. 相同支持、预算和选择预算的对照

共有八个可选族，每族四个候选：direct、retained_direct、标签置乱、等范数随机方向、CE Adam、CE PGD、log-score NDU Adam、log-score NDU PGD；另有四个不进入采纳选择的无约束诊断，共 36 个记录。四个梯度族合计 16 个候选，每个 128 步，总计 2,048 步。

所有可选族使用同一父 adapter、相同 768 个末层有效坐标、相同 TRAIN、同一球半径和同一 selection8 规则。目标概率为 `[0.55, 0.70, 0.85, 0.95]`；Adam 率为 `[1e-4, 1e-3, 1e-2, 1e-1]`；PGD 初始步长倍率为 `[0.25, 0.5, 1, 2]`。固定随机种子和全部候选写入记录，不能事后只选有利族展示。

预算半径为 `0.99 × 0.005 × ||w_eff||₂ = 0.0020613659990659115`。0.99 留出 F32 落盘余量。实际工件重新计算层相对范数与保守全局相对范数，要求分别不超过 0.005 和 0.0025。八个候选的实际层相对范数为 `0.004949998530335158–0.004950002429630653`；保守全局相对范数最大 `0.00010526322470055245`。这里报告的是运行时同类的有效 F32 权重预算，不是原始 A 因子范数，也不是整个 encoder 参数的任意编辑许可。

direct 使用中心化特征、扣除父 logits 的目标残差，解带 ridge 与球约束的二次问题；SVD 后通过单调标量乘子二分满足预算。这一段不使用反向传播。retained_direct 对 TRAIN 上原正确样本的目标残差设为 0、权重设为 16，是软保持惩罚，不能称逐样本硬保持。

选择规则先要求预算合格、selection8 正确数不下降、CE/Brier 不增加、log-score NDU 至少增加 `1e-8`，再按 NDU、候选序号选定。正确数是聚合条件，并不逐个锁定原正确样本。训练 Adam 直接优化有效 delta 并加 L2 正则，不等同生产 AdamW 在 LoRA 因子上的完整训练程序。

因此，本比较支持“冻结头、相同支持/半径/候选数/反馈划分下的求解方法比较”。各族没有等量墙钟配额，不能声称严格等算力或一般训练成本优势。记录的整个 fit 墙钟为 10.153078241 秒、CPU 为 8.72031544 秒；不应把它冒充每族成本。本轮新 encoder/GPU 调用均为 0。

## 5. 优化残差、标签置乱与可达集合

选中 direct 的 KKT 最大绝对残差为 `9.769962616701378e-15`；中心化拟合矩阵的数值秩为 96。它是目标 logits 的严格凸 ridge 代理问题的数值解，不是财富 NDU 的全局最优解。

加入强 PGD 避免把弱 Adam 当成唯一梯度基线。选中 CE_PGD 的数值凸 gap 为 0，NDU_PGD 为 `-8.673617379884035e-19`。后者的极小负值保留原样，反映普通 F64 舍入；没有外向舍入，不能称严格区间上界，也不能据该 gap 给出 top-1 可达上界。

方向诊断进一步限制收益解释：

| 比较 | cosine |
|---|---:|
| direct 与标签置乱后的有效增量 | 0.9997383096993483 |
| direct 与 CE_PGD 的有效增量 | 0.9998664638840923 |
| 原标签与置乱标签的 CE 梯度 | 0.9991774827887464 |

原标签/置乱梯度的相对差为 0.13852016147077179。接近的方向与接近的 CE 改善支持“当前小预算修改主要沿共同校准方向”的解释，不足以证明学到了样本特有状态或定位了内部语义电路。诊断中的 state fraction 为 0.5547401915538093，是代码定义的范数比，不是解释方差比例，更不证明 encoder 的全部表示无信息。

对原错误行，实数仿射读出有必要条件 `||d||₂ ≥ margin / ||h_y-h_top||₂`。本轮 31 个错误行全部在该理想化球内被 margin 诊断排除。这个结论明确标记 `not_a_full_F32_or_two_layer_bound=true`：它没有覆盖未合并 F32 的全部舍入、同时编辑第一层或改变状态输入。可以据此停止在同一个理想化末层球内反复搜 top-1 提升，不能据此证明整张网络或其他支持集都不可修复。

## 6. 放宽预算与事后先验：保留负结果

与选中 direct 相同目标概率的无约束诊断，其有效增量范数约 61.47，层相对变化约 147.61，远超 0.005 门限；它没有经过 native 物化或采纳。fit16 从 1/16 升到 9/16，但 selection8 和回顾 8 行仍为 0/8；回顾 CE 从 2.769433794 恶化到 4.115427456。放宽预算显著提高拟合能力，同时暴露过拟合，不能包装为端到端改进。

事后类别先验只用前 16 行类别计数 `[0,0,5,7,2,1,1]`，加一平滑后始终预测类别 3。它在全 32 行为 9/32，回顾为 2/8，全量 CE 为 1.822748998。该 sanity baseline 在看过历史结果后才提出，既不属于同权重支持/预算，也不参与候选选择或独立验证。它提示应检查类别先验、选项语义与原模型失配；它不能为某个权重编辑算法提供公平胜利证据。

## 7. log-score NDU 的证明范围

本轮目标为真实标签 log-probability 的均值减平滑标准差：

\[
F(u)=\mu-\beta\sqrt{\varepsilon+\operatorname{Var}(u)},\qquad
\beta=0.1,\quad\varepsilon=1.
\]

16 个均匀 TRAIN 样本满足全域坐标单调条件 `beta ≤ 1/sqrt(n-1)`。固定仿射读出下，负 F 加正 ridge 是严格凸目标；推导与梯度见 [NDU 分析](NDU_FROZEN_HEAD_ANALYSIS_ZH.md)。这只描述固定表示和该风险调整 log-score。它不是金融财富效用，没有手续费、滑点、库存或动作状态转移，公开记录始终为 `financial_return_ndu_measured=false`。相同 beta 在更大样本集合上能否满足全域条件，必须重新检查。

## 8. 真实 native 物化、离线恢复与已修复缺陷

本次真实 F32 HIA 调用为 **9 次**：8 个入选 A 的物化各 1 次，另 1 次为旧字不匹配拒绝。错误源工件摘要在 native 调用前拒绝，不能再记成一次 native 调用。发布器固定真实 F32 内核/ABI、loader 身份和完整收据，检查有限值、有界读入与目标外字节保持，并保留 intent/pending/recovery 证据。

每个候选进入独立离线 selector 后，用同一冻结 PRICE 缓存评估；finally 恢复固定 SHA 的父 adapter，并逐位核验父 PRICE logits。八份恢复收据均记录成功，最终 selector 指向父模型。**这是离线选择器与 PRICE 输出的八次精确恢复，不是生产激活的崩溃安全回滚。** SIGKILL、断电、磁盘耗尽及恢复过程自身失败没有获得成功保证；失败收据必须保留失败状态。

独立五模块审阅修复了三项已复现缺陷：替换输入绕过原 fit 绑定；候选选中后异常未恢复；全 None 合法选择导致目录或缺失方向错误。修改仅涉及 replay/diagnose，公开审阅给出前后源码摘要。该审阅的异常夹具使用显式 native/publisher 替身，其 native 调用计数为 0；它们不重复计入上述 9 次真实 HIA 调用。

ACT 前向没有被测量。PRICE 的精确恢复、其他张量未改和解析梯度核验都不能代替 ACT、实际下单路径或金融 NDU 验证。源工件身份只在已记录检查时点相同；发布器不是 production CAS，遇到 uncertain 异常不得推断“没有产生候选”或自动覆盖重试。

## 9. 依赖、固定源码和显式复验命令

记录环境为 **Python 3.12.16、PyTorch 2.10.0+cpu、单个 Torch CPU 线程**，使用 NumPy 读取 F32 缓存。重放不需要新 encoder 或 GPU。下列命令按真实 CLI 编写；它们需要已授权、身份匹配的私有输入，不会从公开仓自动获取这些输入。

Native 依赖固定到 HeptaRuntime commit [aa477e92f51562b90824619d19287f32532156f4](https://github.com/TrillionniumFoundation/hepta-runtime/tree/aa477e92f51562b90824619d19287f32532156f4/research/wsp_native_chunks_20261230_a9c0)。使用该目录中的 wrappers、runtime manifest、HIA 源码和 portable build；编译器来源及固定文件见其中 [DEPENDENCY_GIT_SOURCE.json](https://github.com/TrillionniumFoundation/hepta-runtime/blob/aa477e92f51562b90824619d19287f32532156f4/research/wsp_native_chunks_20261230_a9c0/DEPENDENCY_GIT_SOURCE.json)。依赖身份检查不会把整个 Python、系统库和操作系统环境宣称为完全封闭。

同目录的 [weight_artifact.py](weight_artifact.py) 是该 runtime publisher 的逐字副本，SHA-256 必须为：

```text
f7a49cebc7c8394f3ec237c8b49fb04eddc3a6fd678e84c161f3b88ac5b46cd3
```

从本目录运行。先把以下环境变量明确设为对应文件/目录的绝对路径：`POCKET_CAPTURE` 为真实 capture；`POCKET_BINDING` 含 CPU_INPUTS.json 与 FEATURES.json；`POCKET_PARENT`、`POCKET_CHILD` 为原 adapter；`POCKET_NATIVE` 为上述固定 runtime 研究目录；`POCKET_COMPILER` 为 manifest 对应 Hepta language 树。选择一个尚不存在、可持久保存的 `POCKET_RUN_ROOT`。所有阶段必须继续使用同一份输入、源码和位置，不修改旧结果的 pins 迁就新文件。

```bash
export POCKET_PYTHON="${POCKET_PYTHON:-python3.12}"
: "${POCKET_CAPTURE:?set authorized capture directory}"
: "${POCKET_BINDING:?set authorized binding directory}"
: "${POCKET_PARENT:?set fixed parent safetensors file}"
: "${POCKET_CHILD:?set fixed child safetensors file}"
: "${POCKET_NATIVE:?set fixed runtime native research directory}"
: "${POCKET_COMPILER:?set qualified Hepta compiler directory}"
: "${POCKET_RUN_ROOT:?set a new persistent run directory}"
"$POCKET_PYTHON" -c 'import platform, torch; assert platform.python_version() == "3.12.16"; assert torch.__version__ == "2.10.0+cpu"'
mkdir -- "$POCKET_RUN_ROOT"
```

若 native 目录中的两个 ELF 构建子目录尚不存在，可用固定 compiler 在新 checkout 中构建；已有相同身份的 ELF 可复用。构建器拒绝覆盖既有构建目录。

```bash
"$POCKET_PYTHON" -B "$POCKET_NATIVE/portable_build.py" \
  --compiler-root "$POCKET_COMPILER" --source-root "$POCKET_NATIVE" \
  --output-root "$POCKET_NATIVE" --format both
```

先在新目录冻结候选及源身份，再做诊断和 native 重放：

```bash
"$POCKET_PYTHON" -B pocket_fit.py \
  --capture "$POCKET_CAPTURE" --binding "$POCKET_BINDING" \
  --parent "$POCKET_PARENT" --child "$POCKET_CHILD" \
  --output "$POCKET_RUN_ROOT/fit_001"

"$POCKET_PYTHON" -B pocket_diagnose.py \
  --capture "$POCKET_CAPTURE" --binding "$POCKET_BINDING" \
  --parent "$POCKET_PARENT" --child "$POCKET_CHILD" \
  --fit "$POCKET_RUN_ROOT/fit_001" --output "$POCKET_RUN_ROOT/diagnose_001"

"$POCKET_PYTHON" -B pocket_replay.py \
  --capture "$POCKET_CAPTURE" --binding "$POCKET_BINDING" \
  --parent "$POCKET_PARENT" --child "$POCKET_CHILD" \
  --fit "$POCKET_RUN_ROOT/fit_001" --native "$POCKET_NATIVE" \
  --compiler "$POCKET_COMPILER" --output "$POCKET_RUN_ROOT/replay_001"

"$POCKET_PYTHON" -B pocket_prior_baseline.py \
  --targets "$POCKET_BINDING/CPU_INPUTS.json" \
  --output "$POCKET_RUN_ROOT/PRIOR_BASELINE.private.json"
```

capture 必须含被下载 manifest 绑定的张量文件、ROW_METADATA.private.json 和原父/子 logits；binding 必须保留原目标及捕获特征身份。父/子 adapter SHA 分别固定为 `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73`、`94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`。不匹配会拒绝，不应删除验证或替换摘要“修好”运行。

生成文件名带 `.private` 的原始结果保留输入/源码路径与恢复轨迹，应继续作为私有证据保存。公开报告只复制已经审查的聚合字段。移动既有 fit 或修改它所绑定的 publisher 后，应使用新编号重新冻结；原证据继续保留。

## 10. 本研究关闭与未关闭的边界

本轮已验证固定真实 PRICE 路径、同支持预算的求解对照、真实 F32 参数物化、拒绝与离线恢复，并修复三项 Python 控制流/身份绑定缺陷及独立 publisher 的三个发布缺口。它把“优化不足”与“当前允许集合过小、共同校准主导、目标/数据语义尚待验证”区分开，避免在同一个冻结末层配置上无目的增加训练步数。

后续需要独立未来样本和真实状态/动作契约，才能讨论状态表示、First-Passage 精确命中与 reset、Call/Put 通道、belief 校准、continuation Bellman 递推及财富 NDU。它们不是把七个 PRICE 分数或这里的 log-score NDU 改名即可获得的能力。ACT 未测、交易收益未测、生产激活未做、过程崩溃安全未证明；公开记录必须保留这些未闭合项。
