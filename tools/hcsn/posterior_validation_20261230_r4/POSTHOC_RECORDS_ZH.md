# 已保存记录的错误归因与下一版约束设计

## 本次新增工作的范围

这是在 93a45fc 新数据结果已经可见之后执行的**事后记录分析**，不是第二个实验面板，也不形成新的未见测试。分析只读三个固定 ZIP：新数据验证、原 R2 TRAIN 原始记录、48 维 TRAIN 拟合结果。没有调用模型、生成器、过滤器或优化器，没有更改字段、样本或任务门。

脚本 [posthoc_records.py](posthoc_records.py) 只使用标准库。执行源 SHA256 为 `eb3e8fb845400137fbd5f8bf5b614d9e0decdac56b5eeb66d0e3ca0b23ce08fe`，新分析身份 `6d6d7127-9c6a-40ac-8cdf-72bec8acb83a`，durable job `1a2cb92202e-13a23-343e`，Python 3.14.4。记录内算术用时 0.142831 秒，未将运输等待时间计入它。进程有 60 秒上限、100% CPU quota、512 MiB MemoryMax，终态 succeeded、exit 0，日志完整持久。

新面板仍按 [RESULTS_ZH.md](RESULTS_ZH.md) 拒绝两个候选。下述分析不重选消融作为新模型，不增加显著性检验，不改变任何预注册结论。完整逐例交集、分量分解及所有修复/回退在 [POSTHOC_RECORDS.json](results/POSTHOC_RECORDS.json)。

## 先回答两个关键问题

1. **TRAIN 的 b-alone 16 条失败全部是符号相反，不是正边际不足。** 两表示失败行相同：4 条 static、8 条 markov、4 条 forced。14 条中 b 对真实标签也错；另 2 条 b 对真实标签正确，只因动态合同要求保留父模型错误而被拒绝。因此不能把全部 16 条归因于不合理保护，也不能把它们称为浮点或 margin 尺度问题。
2. **新 high-hazard 回退主要由 q 通道把已经削弱的正边际推过零。** HCSN 16 条回退中，14 条的改后旧特征部分仍预测正确、加 q 后翻错；另外 2 条旧特征读出本身已翻错，q 的小幅正确贡献未能挽回。EWMA 12 条原回退的旧特征部分全部正确，加 q 后全部翻错。此处用的是原记录上的精确 Fraction 线性分解，不重新生成状态。

这两个问题并非同一批“16”：TRAIN b-alone 的 16 是旧 354 约束内的 8 个镜像对；新 high-hazard 的 HCSN 16 是另一组新 seed 的 8 个镜像对。对应行 ID 均保留，不能混写成同一个原因或同一份证据。

## 全部家族的修复与回退

表内每格为 **repair/regression episode 数**，每族分母 256。镜像仍只有 128 个独立 seed 对，表中的计数不增加独立样本量。方法的正确率见原结果报告；这里补齐相对 parent 和相对完整 candidate 的全部比较。parent 自比较与 candidate 自比较的 0/0 是恒等关系。

### HCSN：相对原 parent

| 方法 | static_iid | markov_iid | forced_iid | static_long_shift | markov_high_hazard | double_switch |
|---|---:|---:|---:|---:|---:|---:|
| hcsn_parent | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| hcsn_posterior | 22/0 | 4/6 | 0/2 | 64/6 | 4/16 | 0/0 |
| unknown_bayes | 36/2 | 10/4 | 8/4 | 72/2 | 12/20 | 14/0 |
| known_process_bayes | 52/0 | 2/2 | 20/0 | 82/3 | 18/18 | 20/0 |
| hcsn_posterior_erase_fast | 48/68 | 34/186 | 16/186 | 80/26 | 42/170 | 16/180 |
| hcsn_posterior_erase_slow | 24/0 | 2/6 | 0/2 | 66/6 | 4/12 | 0/0 |
| hcsn_posterior_erase_both | 52/24 | 28/172 | 2/234 | 82/24 | 44/158 | 20/224 |
| hcsn_posterior_reset_belief | 0/10 | 2/0 | 0/0 | 0/4 | 0/4 | 0/0 |
| hcsn_posterior_erase_both_reset_belief | 26/102 | 22/106 | 10/118 | 41/87 | 30/98 | 10/118 |

### EWMA：相对原 parent

| 方法 | static_iid | markov_iid | forced_iid | static_long_shift | markov_high_hazard | double_switch |
|---|---:|---:|---:|---:|---:|---:|
| ewma_parent | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| ewma_posterior | 22/0 | 4/6 | 2/2 | 50/6 | 4/12 | 0/0 |
| unknown_bayes | 36/2 | 10/4 | 6/4 | 60/2 | 12/20 | 14/0 |
| known_process_bayes | 52/0 | 2/2 | 18/0 | 70/3 | 18/18 | 20/0 |
| ewma_posterior_erase_fast | 48/54 | 28/180 | 12/160 | 68/24 | 48/168 | 18/184 |
| ewma_posterior_erase_slow | 24/0 | 4/6 | 0/2 | 52/6 | 4/12 | 0/0 |
| ewma_posterior_erase_both | 52/20 | 24/170 | 2/238 | 70/24 | 50/158 | 18/230 |
| ewma_posterior_reset_belief | 0/4 | 2/0 | 2/0 | 0/10 | 0/2 | 0/0 |
| ewma_posterior_erase_both_reset_belief | 26/102 | 22/106 | 9/119 | 35/93 | 30/98 | 10/118 |

### HCSN：相对完整 candidate

| 方法 | static_iid | markov_iid | forced_iid | static_long_shift | markov_high_hazard | double_switch |
|---|---:|---:|---:|---:|---:|---:|
| hcsn_parent | 0/22 | 6/4 | 2/0 | 6/64 | 16/4 | 0/0 |
| hcsn_posterior | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| unknown_bayes | 14/2 | 12/4 | 10/4 | 18/6 | 20/16 | 14/0 |
| known_process_bayes | 30/0 | 4/2 | 22/0 | 22/1 | 32/20 | 20/0 |
| hcsn_posterior_erase_fast | 26/68 | 30/180 | 16/184 | 16/20 | 38/154 | 16/180 |
| hcsn_posterior_erase_slow | 2/0 | 0/2 | 0/0 | 2/0 | 4/0 | 0/0 |
| hcsn_posterior_erase_both | 30/24 | 26/168 | 2/232 | 18/18 | 42/144 | 20/224 |
| hcsn_posterior_reset_belief | 0/32 | 6/2 | 2/0 | 6/68 | 14/6 | 0/0 |
| hcsn_posterior_erase_both_reset_belief | 15/113 | 23/105 | 11/117 | 12/116 | 36/92 | 10/118 |

### EWMA：相对完整 candidate

| 方法 | static_iid | markov_iid | forced_iid | static_long_shift | markov_high_hazard | double_switch |
|---|---:|---:|---:|---:|---:|---:|
| ewma_parent | 0/22 | 6/4 | 2/2 | 6/50 | 12/4 | 0/0 |
| ewma_posterior | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| unknown_bayes | 14/2 | 12/4 | 6/4 | 18/4 | 18/18 | 14/0 |
| known_process_bayes | 30/0 | 4/2 | 18/0 | 24/1 | 28/20 | 20/0 |
| ewma_posterior_erase_fast | 26/54 | 24/174 | 10/158 | 18/18 | 44/156 | 18/184 |
| ewma_posterior_erase_slow | 2/0 | 4/4 | 0/2 | 2/0 | 2/2 | 0/0 |
| ewma_posterior_erase_both | 30/20 | 22/166 | 2/238 | 20/18 | 46/146 | 18/230 |
| ewma_posterior_reset_belief | 0/26 | 6/2 | 2/0 | 6/60 | 12/6 | 0/0 |
| ewma_posterior_erase_both_reset_belief | 15/113 | 23/105 | 9/119 | 13/115 | 34/94 | 10/118 |

上表区分了“救回原来失去的正确例子”和“在其他例子上新增损害”。例如 unknown_bayes 在 high-hazard 虽然超过 HCSN 候选，却相对 parent 有 12 次修复、20 次回退，净 −3.125 pp；直接切换到它仍未达到原 −2 pp 门。known_process_bayes 在这族与 parent 的准确率相同，但逐例为 18 修复/18 回退，并非预测完全相同。

## High-hazard：原回退集合中的变化

HCSN 原回退为 16 episode /8 seed 对；EWMA 为 12 episode /6 seed 对。EWMA 的 12 条全部包含在 HCSN 的 16 条中。共同 seed 为 67410023、67410063、67410065、67410097、67410106、67410119；HCSN 另有 67410027、67410093。

“救回”只在 **原 parent 对、candidate 错** 的固定回退集合上计数。其余行新回退也完整报告。oracle/unknown 是比较方法，状态清空才是原字段的因果干预；两者不能混为同一种操作。

### HCSN

| 方法或状态干预 | 救回原回退 | 仍错的原回退 | 其余行新回退 | 相对 parent 修复/回退 | 相对完整候选修复/回退 |
|---|---:|---:|---:|---:|---:|
| unknown_bayes | 10 | 6 | 14 | 12/20 | 20/16 |
| known_process_bayes | 16 | 0 | 18 | 18/18 | 32/20 |
| hcsn_posterior_erase_fast | 0 | 16 | 154 | 42/170 | 38/154 |
| hcsn_posterior_erase_slow | 4 | 12 | 0 | 4/12 | 4/0 |
| hcsn_posterior_erase_both | 2 | 14 | 144 | 44/158 | 42/144 |
| hcsn_posterior_reset_belief | 14 | 2 | 2 | 0/4 | 14/6 |
| hcsn_posterior_erase_both_reset_belief | 8 | 8 | 90 | 30/98 | 36/92 |

### EWMA

| 方法或状态干预 | 救回原回退 | 仍错的原回退 | 其余行新回退 | 相对 parent 修复/回退 | 相对完整候选修复/回退 |
|---|---:|---:|---:|---:|---:|
| unknown_bayes | 8 | 4 | 16 | 12/20 | 18/18 |
| known_process_bayes | 12 | 0 | 18 | 18/18 | 28/20 |
| ewma_posterior_erase_fast | 0 | 12 | 156 | 48/168 | 44/156 |
| ewma_posterior_erase_slow | 2 | 10 | 2 | 4/12 | 2/2 |
| ewma_posterior_erase_both | 0 | 12 | 146 | 50/158 | 46/146 |
| ewma_posterior_reset_belief | 12 | 0 | 2 | 0/2 | 12/6 |
| ewma_posterior_erase_both_reset_belief | 6 | 6 | 92 | 30/98 | 34/94 |

**reset_belief 的改善有代价。** HCSN 救回原回退 14 条、留下 2 条，同时在原回退集合之外新增 2 条 parent 回退；EWMA 救回原回退全部 12 条，却同样新增 2 条。两者还都失去完整候选原本相对 parent 修复的 4 条，所以相对完整候选分别是 14/6 和 12/6，而不是“14/0、12/0”。

只清 slow：HCSN 救回 4 条、没有新增回退；EWMA 救回 2 条但另新增 2 条。这不授权事后部署该消融；其静态收益和所有族仍须按原冻结合同评价。

只保留 q，即 erase_both：HCSN 原回退仅救回 2 条，留下 14 条，并新增 144 条其他 parent 回退；EWMA 原回退一条也未救回，新增 146 条。不能据此说“q 没有信息”：同一 q 通过 unknown_bayes 的 b 读出得到完全不同的预测。失败位于当前学习到的读出组合，不是 posterior 状态失效的直接证明。

## 原字段的可解释线性分解

记 d_j=q_{j,+}−q_{j,−}，j 的顺序为 p 外层 (.6,.75,.9)、h 内层 (0,.02,.1,.3)。F32 两输出行差给出以下实际系数；省略项严格为零：

- HCSN：1.7730520964 u0 +0.1895165145 u3 −67.1275177002 u000 +0.2367231101 d0 −0.5342134237 d2 −0.2492810190 d7。
- EWMA：0.4175127745 u0 +0.0261413865 u3 −0.7319719791 u000 +0.0111505520 u022 +0.2563112676 d0 −0.6755999327 d2 −0.1898431629 d7。

原有 cubic 特征 u000=u0³、u022=u0·u2²。两个 q 通道成对系数严格反对称，所以均匀先验的精确 q 分数为零。d0 是 (p=.6,h=0)，d2 是 (.6,.1)，d7 是 (.75,.3)。当前字段给两个动态模型分量负系数；它不是把后验分量作非负贝叶斯混合。

负系数本身不证明学习错误：在有限 TRAIN 内它们可补偿其他特征，且已满足当时全部约束。这里的证据是具体保存行上的符号翻转。例如 seed 67410023 正镜像，带真实标签符号后的 HCSN parent 边际为 0.2344288155；修改后的旧特征贡献为 +0.0854551350，q 贡献为 −0.1065344597，总计 −0.0210793247。EWMA 同行对应 +0.2205374868 → +0.0881052115 −0.1123496332 =−0.0242444217。

另一类错误在 HCSN seed 67410027：parent 为 +0.0093328490，修改后的旧特征为 −0.0041981764，q 为 +0.0006392204，总计仍为 −0.0035589559。因此“全部回退只需删除 q”是错误结论；保留旧特征却修改其权重，也已经引入损害。

精确分解使用保存的 F64 特征、F32 权重提升后的有理数，逐条检查合成分数符号与原记录一致。它不重新求核心轨迹，也不推断改变参数后会出现什么新轨迹。

## b-alone：旧 354 条合同中的 16 个符号冲突

下表每行是一个镜像对，两个镜像均失败；signed b 取正镜像记录，负镜像只有末位浮点差。两模型失败行相同，但 required margin 因其原 parent/RMS 合同不同而不同。

| seed | 族 | 约束角色 | signed b | required μ：H / E | b 对真实标签是否正确 |
|---|---|---|---:|---:|---|
| 12010007 | static | selected_static_truth | -0.30220964 | 0.00010000000 / 0.00010000000 | 否 |
| 12010026 | static | correct_static_old_sign | -0.071776919 | 0.0068723894 / 0.0074087117 | 否 |
| 12110031 | markov | dynamic_old_sign | -0.029100761 | 0.00075731065 / 0.00013176741 | 否 |
| 12110033 | markov | dynamic_old_sign | -0.20059532 | 0.0044118788 / 0.0046433453 | 否 |
| 12110039 | markov | dynamic_old_sign | -0.30322371 | 0.014572359 / 0.014172951 | 否 |
| 12110052 | markov | dynamic_old_sign | -0.29506025 | 0.0064218702 / 0.0068359565 | 是 |
| 12210017 | forced | dynamic_old_sign | -0.11643144 | 0.016222819 / 0.015822289 | 否 |
| 12210032 | forced | dynamic_old_sign | -0.031639430 | 0.0056941580 / 0.0057458628 | 否 |

分类汇总为：

| 项目 | HCSN | EWMA |
|---|---:|---:|
| signed b <0 | 16 | 16 |
| signed b =0 | 0 | 0 |
| 0<signed b<μ | 0 | 0 |
| 所选 static 纠错目标 | 2 | 2 |
| 原正确 static 保护 | 2 | 2 |
| dynamic 原符号保护 | 12 | 12 |
| b 对真实标签正确，但被错误旧符号阻止 | 2 | 2 |
| b 对真实标签错误 | 14 | 14 |

唯一“保留错误父预测”的失败镜像对是 markov seed 12110052，行 24220104/24220105。其 b 预测是真实标签，原保护符号与真实标签相反。其他 14 条需要正确分类本身就与当前 b 的符号冲突；仅移除那一对错误保护不会使 b-alone 满足剩余要求。

还可得到一个不用新求解的严格小结论：对这个固定 354 行问题，无偏置标量缩放 κb 不可能满足所有正 margin。κ>0 保留这 16 个反向符号；κ<0 令其余 338 个原本满足正 margin 的行反向；κ=0 不满足任何正 margin。此结论只针对同一存储 b 的线性缩放，不能推广为任意额外状态、非线性读出或任务本身不可行。

## 下一版方法的必要区分与一个最小设计

此次记录将三个限制分开了：固定 TRAIN 可达、旧预测保持、独立任务质量。它们不能互相代替。当前旧动态合同包括保留错误的父预测；当前 TRAIN 没有 high-hazard 族；当前最小加权 L1 读出同时改动旧状态系数并允许倒转动态 posterior 分量。这些是下一版需要明确决定的约束，尚不是任何已验证改进。

建议先做**一个更窄的零 BP 可达性问题**，不追加原面板、不选消融、不扩架构：

1. 保持原 24 状态特征、原 bank、原 F32 parent 的全部旧 24 权重不变。
2. 只增加 r(q)=Σ_j a_j(q_{j,+}−q_{j,−})，约束 a_j≥0；两模型使用相同 12 变量与完全相同 bank。这样排除本次出现的动态后验符号倒转，也排除旧特征权重造成的边际塌缩，但不声称新 residual 必然正确。
3. 初次可达性诊断仍使用原 354 条约束、原 μ、1.1 缓冲、原 q RMS 尺度和预算 4。此阶段保留那两条已知错误旧符号，以便明确检验原合同与这个更受限方法是否兼容，不偷偷删约束。
4. 目标是最小 Σ_j(S_{j,+}+S_{j,−})a_j。原 parent 贡献固定后，全部约束与目标线性，每表示只需要一次 12 变量 LP；无候选枚举、无阈值搜索。若求解器拒绝，保留状态；没有精确见证就不把浮点 infeasible 叫数学定理。
5. 两个输出行按反对称方式写回 F32，并重新以原始 q 两列进行 Fraction margin/预算/舍入检查；不能把先相减再舍入的 d_j 偷换成已证明的原 q 运算。理想 q 误差传播和原存储行结论继续分开。

该设计是当前可审阅的下一单位建议，本报告**未运行这两个 LP，也没有生成任何新字段**。它是原 48 维问题的受限子空间：失败不会否定旧 48 维成功；成功也只证明新约束下固定 TRAIN 可达。非负 a_j 只保证固定其他分量时的局部证据方向，没有总体 Bayes 优越性保证。

若后续目的是保护真实任务质量而非逐项旧输出，必须另立协议：动态原本正确行保护其真实标签，错误旧符号不能再被自动称作知识；要明确纠错、容许回退与各家族权重，不能在求解失败后临时删行。high-hazard 覆盖应在新的训练/开发计划中事前固定，而不是继续把本轮看过的 seed 当未见数据。新字段的最终验证必须使用全新固定 seed，保留 unknown_bayes、known_process_bayes 和同预算 EWMA 强基线，按预先确定的区间与族门检验。

现有 128 对和宽区间不足以证明总体 2 pp 非劣性；下一版必须先确定统计目标与计算预算。不得因为本次偶然有某个消融改善，就直接把它部署或把重复使用的本轮数据称为独立泛化证据。

## 复核入口与文件身份

```sh
python -B posthoc_records.py \
  --validation-archive POSTERIOR_VALIDATION_V1.zip \
  --training-archive TASK_EDIT_RESULTS.zip \
  --fit-archive POSTERIOR_REACHABILITY_V1.zip \
  --output-file NEW_POSTHOC_RECORDS.json
```

脚本要求三个固定 SHA256，并以 exclusive-create 写新输出。此命令只重复记录算术，不加载神经模型或原 bank，不生成种子、不运行 LP。输入来源为本轮 c5623ed 的新数据原包、原 R2 df3f581 的 TRAIN 原包和 0a388cf 的 48 维 TRAIN 原包。其结果不能替代原科学资格文件，所有原失败保持不变。
