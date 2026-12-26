# 两份外部 WSP 实验的一手证据审查

## 结论与核查范围

**两份材料支持“已发布的 p50c 编辑可被第三方重放并取得较高分数”，不能据此宣称“独立 Agent 能稳定重新发现同等编辑”，更不能关闭 Hepta 的真实端到端验证。** OpenWSP 实际完成了一个新的 Agent 编辑过程，其 MATH-500 成绩为 12.9%；它的 50.6% 是原始团队发布编辑的校准。Türkoğlu 的 51.3% 也来自该已发布编辑，其新增实验主要是无 LLM 搜索、推理设置和 LoRA 对照。[O-live] [O-cal] [O-state] [S-full] [S-protocol]

本轮只读核查公开协议、源码、指标 JSON 和固定 Git 树；对 OpenWSP 两组公开 compact sample records 做了确定性计数复核。**没有重新运行模型、重新打分完整生成文本、训练 LoRA 或独立执行 Agent 编辑。** 以下模型成绩仍属于外部维护者报告；本轮新增的证据仅是内容、身份与统计口径的审查。

固定版本：

| 来源 | 本轮读取 commit | commit 日期 |
| --- | --- | --- |
| OpenWSP | `8d09276736034f6874bb40e7019247c9541a5551` | 2026-11-04 UTC |
| weight-space-programming-survey | `d73d9f01db18046fdc1d1edf363dc98ce6f2e23b` | 2026-11-23 UTC |

日期来自各仓库 Git commit 元数据，不将检索日期当成实验发生日期。[O-commit] [S-commit]

## 1. OpenWSP：重放成功与新编辑效果明显分离

目标是 Qwen/Qwen3.5-0.8B 的文本部分，revision `2fc06364715b967f1860aea9cf38778875588b17`。新编辑使用 GPT-6 Astra / Codex，50 个 forward passes、133 个回复、69 次 Python runs；最终提交只列出第 23 层 MLP down projection 张量，提交 SHA 为 `46d1f410c6f4d071a28911fec4264f0f266e7db3716a25112619cea2e9132cec`。维护者说明编辑器看不到原始编辑、校准成绩和测试题；本轮未重新审计整个运行时隔离来独立证明这一声明。[O-state] [O-readme]

### 实际指标

| 条件 | 样本单位 | 正确数 / 回答数 | 准确率 | token limit 占比 | 性质 |
| --- | --- | ---: | ---: | ---: | --- |
| 本地未编辑校准 | 500 题 × 1 | 36 / 500 | 7.2% | 93.2% | 同一评估管线校准 |
| 原始 p50c 编辑校准 | 500 题 × 1 | 253 / 500 | 50.6% | 31.0% | 已发布编辑重放 |
| 新 Agent 编辑 / MATH-500 | 500 题 × 4 | 258 / 2,000 | 12.9% | 84.25% | 新发现过程的一次结果 |
| 新 Agent 编辑 / GSM8K | 1,319 题 × 2 | 657 / 2,638 | 24.905% | 70.053% | 同一提交，额外 benchmark |
| 新 Agent 编辑 / IFEval | 541 条 × 2 | 417 / 1,082 | 38.540% | 29.760% | 同一提交，strict prompt-level |

以上前三行分别见 [O-base]、[O-cal]、[O-live]，后两行见 [O-gsm]、[O-ifeval]。**固定 commit 的 GSM8K、IFEval JSON 均为 `status: done`，并绑定同一提交 SHA；README 导语仍写 pending 是文档不同步，不能沿用。** 原始团队的 48.1% 与本地 50.6% 不使用同样的 samples-per-problem：原始 MATH 评估为每题 4 次，本地校准为 1 次。[O-readme] [O-gsm] [O-ifeval]

新编辑评估明确记录 H100、vLLM 0.33.0、Transformers 5.17.0、bfloat16；thinking on，temperature 0.6、top-p 0.95、top-k 20、presence penalty 1.5、seed 0、上限 32,768 tokens。本地 p50c 校准采用相同主要采样参数，但每题次数不同，因此不是两种独立发现方法的匹配试验。[O-live] [O-cal]

### 两项容易误读的对照

- **Thinking off 46.8%：** 同时改为 temperature 1.0、top-p 1.0、presence penalty 2.0，并关闭 thinking。这不是只改变 thinking 开关的单因素消融。[O-off]
- **Mechanical control 46.0%：** 借用 p50c 的两层、128 个列位置，用本轮 MATH-500 校准生成的 looping/finished 激活均值差构造方向；方法记录写明没有用正确性标签，但在同一 benchmark 上构造并测量该诊断。它既借用了已知位置，也复用了测试 benchmark 输入，不能标成独立、未见测试集的编辑发现。[O-mech] [O-readme]

### 本轮可以独立核实到哪里

已从固定 commit 的两份 compact JSONL 重新计数：live 为 **500 个唯一 problem_id，各 4 个不同 sample_index，共 2,000 条、258 条 correct**；p50c 校准为 **500 个唯一 problem_id，各 1 条，共 500 条、253 条 correct**。正确数、cut share、finished 数和平均 token 均与 summary 一致。对应 Git blob 为：

- live samples：`95fb942f5ffb1e2d8c274bae7f614dd86e363d56`；
- calibration samples：`98d22768aa6dae11740fa7d1fb49ad6328ad5927`。[O-live-samples] [O-cal-samples]

计数使用维护者公布的 `correct` 标志，未重新核验完整生成文本与 gold answer。live 的发布标准误为逐回答二项式 **0.750 个百分点**。若以题目为抽样单位，令每题四次正确率为 `q_i`，按

$$
\mathrm{SE}_{\mathrm{problem}}
=\sqrt{\frac{\sum_{i=1}^{500}(q_i-\bar q)^2}{500\times499}}
$$

从同一公开记录重算为 **1.079 个百分点**。这是本轮的统计重算，不是原作者新增报告；它考虑题目内重复回答的聚集，仍不估计不同 Agent 运行或不同编辑发现的方差。只看正常结束的样本会得到 live 的 79.68%，但分母只有 315；不可替代全体 2,000 回答上的 12.9%。[O-live] [O-live-samples]

可复算产物为 [replication_counts.py](replication_counts.py) 和实际执行生成的 [replication_counts.json](replication_counts.json)。脚本只接收已下载的两份 compact JSONL，逐份核验完整 SHA-256、Git blob SHA-1 与字节数；强制 500 个唯一题目及每题完整且不重复的 sample index 集合（live 为 0–3，calibration 为 0）。结果 JSON 绑定脚本 SHA，记录实际输入身份、全部计数、token 合计、两种标准误及“不重判 correct、不读完整生成、不运行模型”的范围。

```sh
python -B replication_counts.py LIVE_SAMPLES.jsonl CALIBRATION_SAMPLES.jsonl
```

默认将可重复的 JSON 写到 stdout；如需保存，可加 `--output NEW_RESULT.json`，输出采用 create-only，不覆盖既有回执。脚本不联网，也不会打开记录中的 `raw_path`。本轮复用此前取回的公开文本，没有重新下载模型或额外生成样本。

### 成本边界

新 live run 的三项最终评估 summary 合计约 **23.43 美元资源估计**；这不包括完整发现过程，时间字段还包含 margins 和 cancelled attempts，不能当端到端墙钟时间。订阅记录列出 4,880,494 input tokens，其中 4,675,840 cached；122,422 output tokens，其中 30,736 reasoning。两个 “其中” 都是子集，不能相加两次；该订阅的按 run 美元费用与 quota 占比均为 null。[O-live] [O-gsm] [O-ifeval] [O-usage]

另有早期 API 尝试的 78.292765 美元和某时刻工作区 Modal 的 88.22360932 美元 metered / 57.21 美元 billed 快照；前者属于不同尝试，后者属于月度工作区账单快照，均不能冒充当前 live run 的完整成本。225 美元是授权上限，不是测得支出。[O-readme] [O-bill]

## 2. Türkoğlu case study：更有用的对照，但不是新 GPT 编辑发现

固定的 FULL_500 表报告 500 题 × 4 回答，32,768-token 上限；V100 使用 fp16，vLLM 0.19.1、torch 2.10.0+cu126，区别于原始团队 bf16。每题先平均四次回答，再按题 bootstrap 10,000 次，seed 0。[S-full] [S-protocol] [S-paired]

| 分支 | MATH-500 准确率 | 平均 tokens | 主要解释 |
| --- | ---: | ---: | --- |
| 未编辑 A0 | 7.8% | 30,842 | 本地 baseline |
| 已发布 Astra p50c | 51.3% | 21,638 | 重建并重测原始编辑 |
| Thinking off B1c | 48.7% | 7,782 | 不改权重，其他采样参数保持不变 |
| B4 seed 0 / seed 1 | 27.9% / 26.9% | 27,283 / 27,422 | 无 LLM 的方向搜索与 ES |
| C1 自生成正确解 LoRA | 18.7% | 27,677 | 199 条保留训练解 |
| C2 4B teacher 解 LoRA | 45.0% | 18,214 | 1,286 条保留训练解 |

数值均为维护者的 FULL_500 表，本轮未运行这些模型。[S-full]

对固定分支的配对比较：p50c 比 thinking off 高 **2.6 个百分点**，后者减前者的 95% CI 为 **[-5.1, -0.1]**；p50c 比 C2 高 **6.3 个百分点**，C2 减 p50c 的 CI 为 **[-8.6, -4.0]**。关闭 thinking 回收约 94% 的报告增益，并用约 36% 的 p50c 输出 tokens；这在该协议上是很强的便宜对照，但不是所有运行模式或任务上的等价性证明。[S-full]

### 训练与搜索公平性

B2 用 MATH train 的 DIR/DEV/HOLD 分割，均值差方向加固定网格，21 passes；B4 含 B2 共 44 passes，以实践集选择的低维系数继续进化搜索。它是无需梯度的独立搜索对照，**不是新的 GPT 权重理解实验**。50-pass frontier editor 的推理成本、不同 pass 的文本长度和训练 backward FLOPs 没有被一个 forward-call 数量统一计量。[S-protocol] [S-seeds]

C2 使用 Qwen3.5-4B 生成训练解；C1/C2 从 2,000 道 MATH train 题中筛选已完成、正确且总长不超过 8,192 的轨迹。LoRA rank 16、alpha/r=2，覆盖 24 层多类线性映射；AdamW 1e-4、2 epochs、每 optimizer step 16 sequences、seed 0，提交最终步而非挑 checkpoint。它提供了明确的训练对照，但数据来源、教师、可修改参数族和发现预算与 p50c 不相同，**不能当作相同 X/y/λ 的直接解 vs BP 实验，也不能概括为 WSP 普遍胜过训练**。[S-protocol] [S-train]

### 统计与发布限制

协议明确披露了顺序修订：早期先测前 50 题；看到结果后再扩展至全部 500 题。B4 seed 0 是前 50 题上的 best-of-3，随后补测 median seed 1；全 500 仍包含这已观察过的 50 题。C 分支也在此前实验结果已知后设计。不能把整个研究描述成从未查看结果的单次完整预注册或新的独立 500 题 holdout。[S-protocol]

`paired.py` 的按题 bootstrap 比逐回答二项式更契合重复采样设计，但代码通过字典覆盖重复 id，并使用两个分支 id 的交集，未自行强制“恰好 500 个 id、每题恰好 4 条”。固定仓库的完整 Git 树没有发布 case-study 的 `samples_shard*.jsonl`，因此本轮未从逐题数据独立重算 FULL_500 的数字与 CI；这是可审计性限制，不是证明实际数据缺失。置信区间描述已提交分支在这些题目上的不确定性，不覆盖 Agent/训练 seed 方差、设计适应或多重比较。[S-paired] [S-tree] [S-full]

### 成本边界

公开 sacct 汇总报告：MATH 工作 646.1 V100 GPU-hours，含其他任务后 804.8；11 月 23 日更新至 **1,042 V100 GPU-hours**，其中两项 LoRA 分支合计 generation 约 53、training 约 3 GPU-hours。论文约 1,100 小时还包含继续运行的大模型评估。它不是“每个编辑耗费 1,100 小时”，也不是 matched H100 dollars 或原始 Astra 的完整发现成本。训练本体只占小部分，生成数据、搜索和评估可能主导实际算力。[S-cost]

## 3. 对 Hepta 的直接约束

1. **保留重放与发现两条证据链。** 外部 p50c 的重放成功不能替代新 Agent 在 Hepta checkpoint 上定位、编辑、验证成功。
2. **加入便宜而公平的行为对照。** 对 Hepta 应检验固定权重下的状态/Reset/通道/预算逻辑修正；若同时改多个行为参数，不能声称已定位某一个权重缺陷。该建议是从上述混杂对照得出的研究设计判断，不是已测出的 Hepta 收益。
3. **按独立单位报告不确定性。** Hepta 多步轨迹不能逐 tick 当成独立样本；应按冻结的 episode/day 单位配对报告，保留终止、缺失与失败轨迹。OpenWSP 的 finished-only 分母问题说明不能只报告幸存子集。
4. **训练质量主比较继续采用同 X/y/λ、同预算中心及约束。** 三值全枚举、岭闭式解、LoRA 和任意 Agent 编辑属于不同候选族；不能靠跨协议成绩或“无需 backward”推断统一全局最优与更省总算力。
5. **本轮外部审查不改变任何门槛。** 不据此打开 October 后续阶段、重选已冻结候选或把 21/88 的 Stage 0 写成完整实验。

## 精确一手来源

下列链接均固定到本轮读取的 commit。GitHub 页面若暂时不可读，可按相同 commit/path 读取原文件；不能改用更新分支内容而不重新记录身份。

[O-commit]: https://github.com/openwsp/openwsp/commit/8d09276736034f6874bb40e7019247c9541a5551
[S-commit]: https://github.com/bturkoglu/weight-space-programming-survey/commit/d73d9f01db18046fdc1d1edf363dc98ce6f2e23b
[O-readme]: https://github.com/openwsp/openwsp/blob/8d09276736034f6874bb40e7019247c9541a5551/README.md
[O-live]: https://github.com/openwsp/openwsp/blob/8d09276736034f6874bb40e7019247c9541a5551/replications/exp8/results/live-runs/codex-20261103/math500/summary.json
[O-cal]: https://github.com/openwsp/openwsp/blob/8d09276736034f6874bb40e7019247c9541a5551/replications/exp8/results/calibration_p50c/summary.json
[O-base]: https://github.com/openwsp/openwsp/blob/8d09276736034f6874bb40e7019247c9541a5551/replications/exp8/results/calibration_base/summary.json
[O-gsm]: https://github.com/openwsp/openwsp/blob/8d09276736034f6874bb40e7019247c9541a5551/replications/exp8/results/live-runs/codex-20261103/gsm8k/summary.json
[O-ifeval]: https://github.com/openwsp/openwsp/blob/8d09276736034f6874bb40e7019247c9541a5551/replications/exp8/results/live-runs/codex-20261103/ifeval/summary.json
[O-state]: https://github.com/openwsp/openwsp/blob/8d09276736034f6874bb40e7019247c9541a5551/replications/exp8/results/live-runs/codex-20261103/state.json
[O-off]: https://github.com/openwsp/openwsp/blob/8d09276736034f6874bb40e7019247c9541a5551/replications/exp8/results/control1_nothink/math500/summary.json
[O-mech]: https://github.com/openwsp/openwsp/blob/8d09276736034f6874bb40e7019247c9541a5551/replications/exp8/results/control2_mechanical/method.json
[O-live-samples]: https://github.com/openwsp/openwsp/blob/8d09276736034f6874bb40e7019247c9541a5551/replications/exp8/results/live-runs/codex-20261103/math500/samples.jsonl
[O-cal-samples]: https://github.com/openwsp/openwsp/blob/8d09276736034f6874bb40e7019247c9541a5551/replications/exp8/results/calibration_p50c/samples.jsonl
[O-usage]: https://github.com/openwsp/openwsp/blob/8d09276736034f6874bb40e7019247c9541a5551/replications/exp8/results/live-runs/codex-20261103/subscription-usage.json
[O-bill]: https://github.com/openwsp/openwsp/blob/8d09276736034f6874bb40e7019247c9541a5551/replications/exp8/results/provider-billing-20261104T161144.json
[S-full]: https://github.com/bturkoglu/weight-space-programming-survey/blob/d73d9f01db18046fdc1d1edf363dc98ce6f2e23b/case_study/results/FULL_500.md
[S-protocol]: https://github.com/bturkoglu/weight-space-programming-survey/blob/d73d9f01db18046fdc1d1edf363dc98ce6f2e23b/case_study/PROTOCOL.md
[S-paired]: https://github.com/bturkoglu/weight-space-programming-survey/blob/d73d9f01db18046fdc1d1edf363dc98ce6f2e23b/case_study/code/paired.py
[S-seeds]: https://github.com/bturkoglu/weight-space-programming-survey/blob/d73d9f01db18046fdc1d1edf363dc98ce6f2e23b/case_study/results/SEARCH_3seeds.md
[S-train]: https://github.com/bturkoglu/weight-space-programming-survey/blob/d73d9f01db18046fdc1d1edf363dc98ce6f2e23b/case_study/code/c_train.py
[S-cost]: https://github.com/bturkoglu/weight-space-programming-survey/blob/d73d9f01db18046fdc1d1edf363dc98ce6f2e23b/case_study/results/compute_gpu_hours.md
[S-tree]: https://api.github.com/repos/bturkoglu/weight-space-programming-survey/git/trees/79a00bc5c0f718e3b32a5322ae8822c8542b096d?recursive=1
