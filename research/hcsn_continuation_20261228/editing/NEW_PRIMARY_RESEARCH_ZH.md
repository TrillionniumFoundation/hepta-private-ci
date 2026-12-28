# 新增原始文献：直接构造权重的知识来源与完整成本

本轮只新增对当前问题有区分力的原始论文或作者官方实现；不再重复已审过的
ROME、MEMIT、AlphaEdit。以下是论文报告和对本项目的推论，不是本仓复现结果。
共同结论是：**输出权重可以很快，但有用表示的来源与获取成本必须另列。**
已有显式规则可编译；未知任务的表示仍可能依赖预训练、元训练、标签或反馈。

## 1. PITH：目标网络不微调，不等于没有学习

Xu 等，*Unlocking Pre-trained Weights: Parameter Inheritance for Zero-Shot
Initialization*，CVPR 2026。[官方论文](https://openaccess.thecvf.com/content/CVPR2026/papers/Xu_Unlocking_Pre-trained_Weights_Parameter_Inheritance_for_Zero-Shot_Initialization_CVPR_2026_paper.pdf)。

PITH 生成投影矩阵，将已有预训练模型的实际参数映射到目标架构，再与直接生成
参数的路径融合。论文报告 ViT-Base 在 ImageNet-1K 的生成后准确率为 53.35%，
比 TAL 高 6.54 个百分点。这里的 zero-shot 指目标网络不用再训练。
原文设置同时说明各 hypernetwork 在 ImageNet-1K 上训练 200 epochs；
Decathlon 的 PITH/TAL 进一步联合微调 100 epochs。

对 HCSN 的意义是继承有来源的表示并摊销生成成本，不能把 DCT 初始化解释为
已获得预训练知识。论文没有给出任意 Transformer 到本项目 renewal HCSN 的
函数等价映射；跨结构迁移仍需接口、误差与任务验证。

## 2. UHN：统一生成接口仍采用反向训练

Xuanfeng Zhou，*Universal Hypernetworks for Arbitrary Models*，2026 预印本。
[原文](https://arxiv.org/html/2604.02215v1)、[作者代码](https://github.com/Xuanfeng-Zhou/UHN)。

UHN 用参数索引、模型结构和任务描述生成权重，覆盖其测试的视觉、图、文本等
架构。原文 §3.2 明确从生成后的模型损失反向传播；§4.1 使用 AdamW。
§H.1 明示额外优化和内存成本，可能需要比直接训练更长的计划。
单模型表中，AG News 为 UHN 0.9099、直接训练 0.9186；IMDB 为 0.8638 与
0.8853，不能只挑正面的 MNIST 示例。

它提供可组合的权重生成参数化和有条件的摊销能力，没有消除表示学习。
HCSN 应比较元训练加生成的总成本、未见任务和未见结构收益，不能只报告
目标模型没有执行 optimizer step。

## 3. VILA：解析头更新的限制可能在表示本身

Binyu Zhao 等，*Advancing Analytic Class-Incremental Learning through
Vision-Language Calibration*，ICML 2026，PMLR 306。
[正式论文页](https://proceedings.mlr.press/v306/zhao26ca.html)、
[官方实现](https://github.com/byzhaoAI/VILA)。

作者把预训练模型上解析 class-incremental learning 的主要瓶颈归为表示刚性。
双分支结合任务适配 ViT 和冻结视觉语言模型，以几何对齐及语义校准改善结果。
正式论文页报告八个 benchmark；官方项目列出预训练组件，不能忽略它们的来源。

这与本仓“有限锚点保持不等于旧任务保持”的证据方向一致，但不是本仓复现。
固定特征下递归最小二乘的代数等价，不保证表示变化或分布变化后的旧任务零
遗忘。HCSN 的闭式头基线应与主体学习分开计账。

## 4. Meta-GNN：结构化程序族中的有条件生成

Wenhao Li、Yudong Xu、Elias Khalil、Scott Sanner，*Structure-Aware Graph
Hypernetworks for Neural Program Synthesis*，ICLR 2026。
[正式论文页](https://proceedings.iclr.cc/paper_files/paper/2026/hash/d1e2f808a51842eedaf6ef0099d716c6-Abstract-Conference.html)。

该研究对用户意图到固定架构权重作元学习，用网络图与参数共享处理置换对称性。
作者在声明的数组操作和 1D-ARC 等程序族中报告对未见程序参数化的更好泛化。
它支持先限定明确技能族，再构造可组合权重的研究方向；它不是一般自然语言
知识、任意多模态或本仓 HCSN 的证明。本轮没有复现生成器，也没有核得可以
直接转移到 HCSN 的完整费用优势。

## 5. WSP 反事实负控：熟悉的权重图案不等于网络行为

Laven Srivastava、Harsh Nandwani，*Extinguishing the Sparks of Weight-Space
Programming: What Frontier LLMs Actually Do When They Read and Edit Neural
Network Weights*，2026 预印本。
[原始摘要](https://arxiv.org/abs/2612.07194)、[原文](https://arxiv.org/html/2612.07194v1)。

作者保留容易识别的部分输入/输出层而改变中间网络及行为，发现模型仍判断为
旧任务。故障修复实验中，同一编辑器只看权重为 3/12，有 64 个标注示例为
9/12；受限数据和评价的早停 ResNet 编辑通常未提高准确率。作者同时保留小
网络构造和修复的成功，没有把负结果升级为不可能性定理。

这支持本项目采用真实行为、反事实干预、匹配信息访问和总成本的接受门；不能
否定明确规则的有效编译。检索页显示的提交日期与 `2612` 标识的月份不一致，
因此本报告不依赖精确提交日期排序。用户的 Hepta Weight-Space Programming
是项目研究概念，不应与外部论文的特定任务及约束混为同一研究。

## 6. 对本项目可执行的费用分解

| 路线 | 可直接提供什么 | 不能省略的成本与验证 |
|---|---|---|
| 显式规则编译 | 已知算子、约束、坐标映射、有限技能 | 正确性、数值误差、覆盖域和真实用途 |
| 冻结表示＋解析头 | 固定特征平方损失解或明确键约束 | encoder 获取、特征抽取、求解和旧任务评价 |
| 学习型权重生成器 | 训练分布内快速生成或继承权重 | 预训练、元训练、选择成本与分布外验证 |
| 主体学习＋局部编辑 | 获得表示后作局部修改 | 导数/优化、目标发现、保留回放与采用成本 |
| 有来源的外部记忆 | 可撤销事实及检索条件 | 编码、检索质量、来源与更新失效 |

本项目推论：先用真实任务识别当前事件主体的表示收益，再在满足条件的线性
接口使用显式约束解。主体或 encoder 变化必须使旧特征缓存与保持保证失效并
重验。总费用包括知识获取、特征计算、目标构造、求解、失败候选、完整回放、
身份核验和保存/冷加载；省掉一次反向不能自动换算为整体训练加速。

访问失败的全文和仅有二手摘要的候选没有用于扩大数值或理论结论。例如本轮
新 RFM 论文的全文读取失败，因此未扩展引用其定理和实验范围。
