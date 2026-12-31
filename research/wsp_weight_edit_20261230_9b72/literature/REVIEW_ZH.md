# Hepta Weight-Space Programming 文献核查

访问日期：2026-12-30。公开论文分数均为作者报告，不是本轮 Hepta 实验结果。

## 核查结论

WSP 已有直接修改参数的实证，较可靠的用途是修复阻断已有能力的局部故障。Hepta 的解析结构可提供可检查的参考状态和局部修复目标；Agent 选择编辑位置与结构，数值工具生成候选，再以真实轨迹的全局 NDU 验证。局部算子正确或局部误差下降不能推出端到端净收益改善。

公开项目 rea.tools / morluto/rea 将 REA 称为 **Reverse Engineer Anything**，它是软件逆向工具编排层，并非权重优化算法。HeptaRuntime 中同名组件仍须按项目实际定义核验。可借鉴该公开项目的检查、跟踪、假设、修改、验证工具组织：[官网](https://rea.tools/)、[官方仓库](https://github.com/morluto/rea)。

## 一手资料

| 来源 | 证据及边界 | 复现入口 |
|---|---|---|
| **When Agents Can Rewrite Model Weights**，Sun 等，2026-12-28；v2 12-29 | 48 场匹配编辑会话，重点为行为控制、训练故障修复和保留新增能力。单输出行修复保留 96.6% 的新近正确答案。不同故障的最好方法不同；也比较无权重修改的接口。 | [论文](https://arxiv.org/abs/2612.44245)、[v2](https://arxiv.org/html/2612.44245v2)。当前未定位完整公开实验仓库。 |
| **Sparks of Weight-Space Programming**，Takehi 等，MIT CSAIL，2026-11-02，作者博客 | GPT-6 Astra 通过前向反馈修复 Qwen3.5-0.8B 的重复推理，改 131,072 参数，MATH-500 7.9%→48.1%。Gemma 3 270M 的非重复型推理错误没有明确改进。 | [原文](https://rikiyat.github.io/blog/weight-space-programming/)、[日志](https://github.com/RikiyaT/lm_understand-logs)、[编辑模型](https://huggingface.co/RikiyaT/Qwen3.5-0.8B-weight-space-programming)。固定补丁重放和重跑搜索须分开。 |
| **Weight-Space Programming Writes In-Context Learning and Matches Fine-Tuning in Language Models**，Skianis、Likas，2026-11-19；v2 11-23 | 六任务、四编辑器、三类目标模型。常见机制是把 ICL task vector 写入 MLP；prompt wording 泛化较弱，未完成运行影响与训练的比较。 | [论文](https://arxiv.org/abs/2611.26841)、[官方仓库](https://github.com/y3nk0/weight-space-programming-study)。公开 notebook 重放七个已有 delta；完整 editor harness 没有开放。 |
| **Recursive Self-Editing: LLMs Program Their Own Weight Edits for Self-Improvement**，Zhang、Li，2026-11-22 | SELFWRITE 每代构造低秩编辑，隐藏 gate 接受后由新模型继续编辑。Qwen3.8-27B 五代独立测试 avg@4 76.30%→77.75%，pass@4 82.60%→84.80%。采用 8 GPU，无梯度不等于零成本。 | [论文](https://arxiv.org/abs/2611.29513)、[全文](https://arxiv.org/html/2611.29513v1)。可复写公开算子；当前未定位完整官方实验代码。 |
| **In-Context Compilation**，Merzin 等，Findings of EMNLP 2026，10 月 | ICC 从有/无 context 激活差构造稀疏 attention output-projection 补丁，通过 ridge solve 完成，无反向传播。适合作为固定算法基线。 | [正式论文](https://aclanthology.org/2026.findings-emnlp.983/)、[官方实现](https://github.com/michaelmerzin/in-context-compilation)。迁移 Hepta 不等于原 benchmark 重现。 |
| **Can an LLM Actually Reason and Program about Neural Network’s Weights…**，Ahmed，2026-11-05 | 局部数字计算可正确，但标签置换暴露语义猜测对熟悉数据集先验的依赖；属于探索性小样本研究。 | [论文](https://arxiv.org/abs/2611.08070)。Hepta 应加入标签隐藏、神经元置换和等价缩放控制。 |
| **Tool Use and Reasoning are Key to Weight Space Programming with Open-Weight LLMs**，Krüger 等，2026-12-16 | 14 个 30B–550B 开放权重模型，无一在所有任务均表现好；工具和推理预算影响显著。 | [论文](https://arxiv.org/abs/2612.27474)、[全文](https://arxiv.org/html/2612.27474v1)。支持专用 probe/tensor 工具。 |
| **IWIBench**，2026 | 固定 checkpoint、四类有界工具、候选在新进程独立加载后评估目标与保留行为。 | [项目](https://hcltech-robotics.github.io/iwibench/)、[代码](https://github.com/HCLTech-robotics/iwibench)。可借鉴执行边界，不能当作 Hepta 收益证据。 |

### 保存输出的独立评分核查

对固定 commit 下 [capital_fable_s2 的作者结果 JSON](https://github.com/y3nk0/weight-space-programming-study/blob/82a218c340b4ba32b5f224d552100090cd70a69e/results/v2/capital_fable_s2.json) 的 114 条已归一化输出重新评分：base 原评分 3/114、严格匹配 2/114；ICL 两者均 110/114；作者补丁原评分 103/114、严格匹配 100/114。计算保存在 PUBLISHED_RESULT_AUDIT.json，未导入 Torch 或执行模型；原始生成未公开在该 JSON 中，不能据此重构额外输出。

同一作者结果文件给出的补丁准确率随提示模板变化：标准模板 90.35%，QA 71.93%，arrow 8.77%，word_answer 80.70%。这些是作者报告，尚不是本轮重测；它们说明选定任务表现与提示鲁棒性须分开。文件也报告 WikiText PPL 17.3426→17.3706、ARC-Easy 0.665→0.690，但本 pilot 未重测这些保留指标，不将原作者数据当作当前环境已经通过的验证。

### ROME、MEMIT、AlphaEdit 的定位

[ROME](https://rome.baulab.info/) 和 [MEMIT](https://memit.baulab.info/) 是定位后编辑事实关联的经典路线。[AlphaEdit 正式论文](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html) 用 null-space projection 保护参考 key 映射。

闭式写入不等于全流程零梯度：[AlphaEdit 官方 compute_z.py](https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py) 使用 `requires_grad=True`、Adam 和 `loss.backward()`。可独立借用投影结构构造 Hepta 闭式修复，不能把原版全流程标成严格无梯度。

## 面向 Hepta 的可检查编辑

以下为方法设计，非 Hepta 实测结论。设线性块 W、修复激活 A、目标残差 D、保留激活 K0。令 P=I−K0 K0†、Z=PA、λ>0，取 Δ=D Zᵀ(ZZᵀ+λI)⁻¹P。这解出冻结特征下的受约束 ridge 子问题；PK0=0 蕴含 ΔK0=0。保证仅覆盖该线性块的 anchor 映射；上游修改、量化和非线性变化后须重新检查。

K0 满行秩时 P=0，严格保留编辑只能为零，必须报告不可行。数值实现以分解和线性求解替代显式求逆，并记录秩、条件数、保留残差、修复残差、相对范数。局部子问题最优不等于全局 NDU 最优。

| 环节 | 首先核验 | 候选编辑及验收 |
|---|---|---|
| State representation | 时序、单位、normalizer、状态混叠与未来信息 | 稀疏仿射/低秩修复；时间外状态与策略收益 |
| First-Passage / Reset | hitting 边界、终止语义、reset 质量守恒 | 有语义参数约束投影；首次通过分布与 reset 后轨迹 |
| Call / Put | channel 索引、符号、尺度与退化相关 | 成对稀疏编辑；单通道消融与联合收益 |
| Belief | 归一化、校准、观察可获得性 | calibration/readout；Brier/log score 与部分观察决策 |
| Continuation Q | terminal mask、discount、bootstrap 与 reset 后价值 | 冻结特征约束最小二乘；Bellman residual、动作 margin 与 rollout |
| NDU | 执行成本、风险、换手、价值权重 | 小维结构编辑；扣费时间外 NDU |

只有确认金融语义和假设后才能使用 put-call parity；通道名称本身不足以调用恒等式。

## 严格消融

同 frozen checkpoint、同数据切分比较：no-op、支持和范数匹配随机编辑、固定闭式算法、Agent 结构选择、同参数支持 Adam/LoRA、完整训练、健康 checkpoint 回滚、无权重修改接口/normalizer 修复。失败和未完成运行也计入预算。

报告修好/损坏案例、保留能力、时间外 NDU、净收益、回撤、成本、延迟、编辑耗时、GPU 秒、前向样本/token、反向步数、Agent token/API 成本。交易数据按连续时间块与市场阶段划分，有重叠时 purge/embargo；bootstrap 按块或 episode。最终测试不回流；重复 gate 选择后仍需独立 final test，并记录候选总数。

## HIA 子系统边界

接口建议为 snapshot → probe → plan → candidate apply → verify → commit / rollback。checkpoint、normalizer、架构、参数别名与运行配置一起版本化。候选独立执行，commit 比较基准版本，拒绝训练进程前进后产生的 stale patch。回滚恢复原始 bytes，不能用浮点减去 delta；继续训练前明确受影响 optimizer moments 的处理。

本目录包含文献与冻结的官方 delta 重放协议；云端执行及失败/恢复记录见 REPLAY_AUDIT_ZH.md 和后续原始 artifact。权重重放不等于重现 editor 自主搜索。

## 本轮新增真实证据

公开 capital 固定 delta 已在 Colab T4 完成重放，三项作者准确率匹配；严格/随机/回滚消融、逐例生成差异和真实成本见 RESULTS_ZH.md。该实验未调用 editor 搜索。另完成 HIA 任意有限 FP64 稀疏替换入口的源码评审和唯一 78 例公共原生资格；64 个拒绝案例全 owner bytes 不变，14 个成功输出逐字匹配。它扩大了可执行参数修改的范围，但不替代电路定位或模型质量验证；详见 HIA_SPARSE_REPLACE_REVIEW_ZH.md。
