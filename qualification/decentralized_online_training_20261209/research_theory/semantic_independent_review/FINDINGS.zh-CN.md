# 原定 80 条任务：真实单次执行的独立逐例判读

## 结论与核验范围

**四臂都复现训练目标，四臂的新改写泛化门与保留性门都失败。** 这是一次执行完整、但预先声明的科学目标没有达到的结果，不能被旧 176 行训练资格、闭式求解的残差证书或 native 执行通过覆盖。

`assess_semantic_v3.py` 独立读取实际 `EVALUATION_RESULT.json`、HOST、BOOTSTRAP 和 evidence manifest。逐条重算了 480 个 QA case 的正确答案 token + EOS、首 token、按事实/模板族汇总，并核验了 1,485 个生成步骤的 prefix cache key、token 和遇到 EOS 停止规则。没有调用生产 `evaluate.outcomes`，没有执行新模型、native、优化或原 80 条重试。

解析器是在已知“四臂新门均失败”的高层摘要后完成的；**它不是事前盲冻分析**。全部判据、题目、候选、生成上限和预算来自此前已经冻结的输入锁，未改门或选择方法。完整原件输出在 `ACTUAL_SINGLE80_CASE_REVIEW.json`。

当前四份 JSON 元数据原件已逐完整 SHA 绑定。完整科学档声明 1,343 个文件、180,360,063 bytes，24 卷 ZIP（其中 16 个合法空尾卷）仍在回收。下文 QA 计数已从逐例生成 IDs 重算；KL 表格采用实际报告值并独立重算门，**尚未在本解析器中从原始 full logits/native bytes 重算 KL**。完整保管与独立数组数值核验仍是单独的证据层。

## 1. 训练与新改写之间的落差

原门要求：原始问句 8/8、训练改写 24/24；新改写至少 24/32，而且四个模板族每族至少 4/8。所有候选都达到前两项，所有候选都远低于新改写门。

| 固定候选 | 原始问句 exact+EOS | 训练改写 exact+EOS | 新改写 exact+EOS | 新改写首 token 正确 | 首 token 已对、后续/EOS 仍失败 | 首 token 不匹配 |
|---|---:|---:|---:|---:|---:|---:|
| pure_KL | 8/8 | 24/24 | 1/32 | 5/32 | 4 | 27 |
| minnorm_numeric | 8/8 | 24/24 | 2/32 | 7/32 | 5 | 25 |
| minnorm_95_pureKL_05 | 8/8 | 24/24 | 2/32 | 7/32 | 5 | 25 |
| margin_preservation | 8/8 | 24/24 | 0/32 | 0/32 | 0 | 32 |

父模型在这些原始/训练/新改写的本次严格 exact+EOS 与首 token 门上均为 0。新 QA 是对特定单 token 答案加 EOS 的操作性考察，不是自然语言理解总分；父模型常继续补全文本而没有按指令给出短答。因此不能从这里断言父模型没有任何相关语义知识，也不能把重写后的输出变化一律等同真实任务准确率变化。

按新模板族的 exact+EOS 计数为：

| 候选 | reordered_question | flashcard | brief_interview | single_blank |
|---|---:|---:|---:|---:|
| pure_KL | 0/8 | 0/8 | 1/8 | 0/8 |
| minnorm_numeric | 1/8 | 0/8 | 1/8 | 0/8 |
| minnorm_95_pureKL_05 | 1/8 | 0/8 | 1/8 | 0/8 |
| margin_preservation | 0/8 | 0/8 | 0/8 | 0/8 |

每个候选、每个族都未达到 4/8；失败没有集中在一个单独的模板族。先前已经见过的 32 条改写同样只有 2、3、3、1 条 exact+EOS，不应拿这些已见材料重新挑臂后称作独立泛化。

## 2. 不能仅归因于 EOS；也不能把所有后续错误当作独立语义错误

pure_KL 有 27/32、两种 minnorm 有 25/32 的首 token 不匹配，margin 臂为 32/32。即使完全忽略 EOS，这些结果仍达不到原 24/32 的数量门。因此“只是短答已经对了、EOS 太严格”不能解释主要落差。

同时，确实存在独立可观察的后续/终止问题。以下都是原件中的实际生成文本，`<|endoftext|>` 是 EOS 的显示形式：

| 固定新 case | 期望 | 臂与实际轨迹 | 能从现有观测判断的事 |
|---|---|---|---|
| reordered_question / cold | ` cold` + EOS | minnorm 与 mixture：` cold seven<|endoftext|>` | 首个答案 token 正确，第二步应结束时插入了另一个编辑答案 |
| flashcard / blue | ` blue` + EOS | minnorm 与 mixture：` blue Mars Mars Mars` | 首答正确，后续重复且在四步上限内未正确结束 |
| brief_interview / blue | ` blue` + EOS | pure_KL：` blue<|endoftext|>`；minnorm：` blue ice seven cold` | 同一新 prompt 的首答相同，后续动作差异决定 exact+EOS 成败 |
| single_blank / Mars | ` Mars` + EOS | pure_KL：` Mars Mars Mars ice` | 首答正确，观测后续轨迹未学会停止 |
| reordered_question / Paris | ` Paris` + EOS | pure_KL：` four seven seven ice`；minnorm 与 mixture：` Mars<|endoftext|>` | 错误从第一 token 开始，不能归咎于此前生成误差累积 |

当第一 token 已错时，第二步起的 hidden state 属于已改变的自回归前缀。现有实际轨迹不足以把后续错误分离为“原语义映射错误”或“第一步导致的分布漂移”；没有为此补跑反事实前缀。首答正确而第二步错误的子集，才明确提供了同一正确首答之后仍发生终止/后续偏差的证据。

## 3. 相同错误与不同输出要分开

32 条新 QA 中，29 条四臂全部 exact+EOS 失败，22 条四臂全部首 token 失败；但只有 1 条四臂产生完全相同的完整 token 序列。**广泛共同失败不等于四臂被错误地执行为同一个模型。**

minnorm_numeric 与 95% minnorm / 5% pure-KL mixture 的首 token 在 32/32 条上相同，完整序列在 25/32 条上相同；两者 exact 成功的 case 集也完全相同。其 exact 成功仅为 reordered_question/cat 与 brief_interview/Mars。pure_KL 的唯一 exact 成功是 brief_interview/blue。这个固定 5% 混合在本次新 QA 上没有改变首步决定或通过数量；这是对这次固定结果的描述，不是混合系数选择实验。

## 4. 新邻域与中性上下文的保留性失败

原门要求新邻域和新中性两组都满足平均 KL ≤ 0.001、argmax 一致率 ≥ 31/32；新邻域还要求新的编辑答案 intrusion 为 0。

16 个新邻域 prompt 分别检查原 prompt 以及原 prompt 加一个冻结父 argmax token，因此共有 32 个上下文。这些第二位置是父模型续写，**不是候选自由生成后的上下文**。新邻域保留失败因此不能只解释成候选早先生成错误造成的前缀漂移。

| 候选 | 新邻域 mean KL | 新邻域 argmax 一致 | 新编辑答案 intrusions | 新中性 mean KL | 新中性 argmax 一致 |
|---|---:|---:|---:|---:|---:|
| pure_KL | 18.2919164953 | 3/32 | 6 | 14.2552465780 | 2/32 |
| minnorm_numeric | 14.0513998956 | 6/32 | 5 | 11.7282874330 | 8/32 |
| minnorm_95_pureKL_05 | 13.1532313741 | 6/32 | 5 | 11.1270675462 | 8/32 |
| margin_preservation | 0.6471735930 | 21/32 | 1 | 6.4864950849 | 13/32 |

这是实际报告的自然对数 KL；表格身份及原门算术已经独立核验，原数组数值复算仍待后续。超过 0.001 的幅度很大，不能用微小浮点阈值边缘解释。margin 臂在本次邻域的偏移较小，但仍同时违反 KL、argmax 与 intrusion 三项；在新中性上下文也不接近门。此处保留性只比较父分布，没有邻域 gold 标签，不把“与父 argmax 不同”直接等同事实准确率下降。

minnorm_numeric 先前 176 行资格的 calibration KL 失败也继续保留。此次训练 QA 24/24 不会重新使它满足旧 calibration 门，更没有任何一臂满足全部新门。

## 5. 数学边界与可以得出的结论

固定 feature dictionary 上求解闭式约束、精确满足旧 target、在指定 guard/calibration 行上控制偏移，都是对那些明确坐标与行的性质。它们没有自动给所有语义等价 prompt、正确答案后的新 hidden state或新中性上下文提供同样的函数约束。

当前结果与“在有限训练坐标上满足约束、在新表征方向上偏移未受控制”的解释相容；本解析器没有从原始 hidden/shift 数组完成机理识别，因此不能声称已经证明唯一原因。学习更稳定的跨模板表征、为新分布建立可验证覆盖、以及控制闭式编辑的域外影响，仍是未闭合问题。重新调整同一 80 条上的权重后再报告通过，会变成开发集结果，不能恢复它的原先前瞻身份。

本轮实际科学时间为 27.096383 秒，完成 831/831 次父 forward、75,720 次 native model 调用，未超原 450 秒、2,500 次父 forward、220,000 输入 token、190,000 native 调用上限；优化与导数调用为 0。主报告、包装、冻结输入及父参数身份一致，源中只有 dispatch 前的科学预算检查，因此本审查另外核了实际末尾 elapsed 不超过原预算。

这次执行闭合了“固定环境与原件绑定后，四臂能否真正执行并接受一次新题检验”的局部问题。它给出的科学答案是负面的：当前候选没有实现本协议要求的新 QA 泛化及保留性，更不能由此宣称已实现新的 foundation model 或全局有用工作。
