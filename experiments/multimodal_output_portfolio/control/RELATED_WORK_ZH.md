# NDU 多模态输出组合：相关研究与可检验的新意边界

检索时间：2026-12-13（America/New_York）。没有在本子任务中训练这些模型、执行云端任务或验证其全部公开基准。论文中的实验数字均属于作者报告。引用只采用论文主源、正式会议页面或作者所属机构页面。

## 一、直接结论

把多模态生成视为带资源约束的随机控制问题，在研究方向上成立，也已经有相当多的先行工作。统一生成动力学、利用奖励控制扩散过程、推理时动态调节多目标权重、按预期收益分配推理算力，分别已有可复用方法。因此不能把“encoder + forward process + 多目标效用最大化”本身作为已经成立的新范式或首创性结论。

仍有研究价值的组合是：以 Hepta Neuron 的可解释状态和 continuation value 为控制器，联合优化**生成内容、模态投入、计算量、校验投入、停止/继续决策**；在同一任务内使用能够表达跨模态互补与冲突的全局终局效用；通过严格预算和因果状态观测，持续重新分配资源；最后证明或实测其胜过静态组合、独立模态控制、普通 RL 控制器与已有动态奖励方法。这是需要建立和验证的研究假设，不是文献已经支持的性能结论。

## 二、十二项优先主源

| 编号 | 主源与版本 | 已有能力及其对本项目的意义 | 适用边界 |
|---|---|---|---|
| R1 | [Qwen3-Omni Technical Report](https://arxiv.org/abs/2509.17765)，2025-09-22 | Thinker–Talker MoE 将文字、图像、声音、视频输入统一处理，输出文字与实时语音。适合“理解能力强、生成输出有明确边界”的基线。 | 全模态输入不能等同于所有模态原生输出；不能据此声称已有图像和视频生成器。 |
| R2 | [OmniFlow: Any-to-Any Generation with Multi-Modal Rectified Flows](https://arxiv.org/html/2412.01169v2)，2025-03-21 v2，CVPR 2025 | 在文字、图像、音频的联合空间扩展 rectified flow，并引入跨模态 guidance。与“多输出 process”最直接接近。 | 联合概率建模与 guidance 不自动成为资源预算下的 Bellman 最优控制；其模态范围也不能直接扩展为完整视频输出。 |
| R3 | [Show-o2: Improved Native Unified Multimodal Models](https://arxiv.org/abs/2506.15564)，2025-09-22 v3，NeurIPS 2025 | 文字用自回归 head，图像/视频用 flow head，在 3D causal VAE 表征上统一理解与生成。证明共享框架允许模态特有生成动态。 | 不需要为了形式统一强迫所有输出采用同一个连续 SDE；论文没有证明用户设想的全局组合最优性。 |
| R4 | [Dynin-Omni: Omnimodal Unified Large Diffusion Language Model](https://arxiv.org/html/2604.00007v2)，2026-11-26 v2 | 单一 masked-diffusion backbone 原生联合生成交错的文字、图像和语音；共享 token 空间与联合迭代细化是很近的架构对照。 | 附录 A.1 明确视频主要作为理解输入，密集视频生成仍是未来方向；也依赖预训练 tokenizer/detokenizer。 |
| R5 | [Unified Continuous Diffusion for Multimodal Modeling](https://arxiv.org/html/2612.06732v1)，2026-12-04 v1 | 受控比较文字和图像均用连续扩散的路线。报告视觉生成/VQA 的优势，同时自回归在语言生成、短 caption、OCR 更强。 | 仅一个 1.3B backbone、30B tokens 和固定数据混合；不能推广为全面优越。输出长度须预先指定；主 VQA 用固定长度，附录使用真实答案长度的实验明确不可直接与主结果相比。 |
| R6 | [Diffusion Schrödinger Bridge with Applications to Score-Based Generative Modeling](https://arxiv.org/abs/2106.01357)，2021；2023-04-05 v5，NeurIPS 2021 | 把生成联系到路径空间上带熵正则的最优输运与双端分布约束；可用于精确区别“初始条件”与“目标分布条件”。 | 一个输入和一个输出边界不能唯一确定大模型权重；解得的是在参考过程、数据分布及约束下的路径分布问题。 |
| R7 | [Reinforce Adjoint Matching: Scaling RL Post-Training of Diffusion and Flow-Matching Models](https://arxiv.org/html/2605.10759v2)，2026-05-17 v2；[机构页面](https://www.microsoft.com/en-us/research/publication/reinforce-adjoint-matching-scaling-rl-post-training-of-diffusion-and-flow-models/)标记 NeurIPS 2026 | 将 KL 正则奖励优化转为随机控制，利用终点倾斜及解析加噪结构构造回归目标。很适合与 Hepta 解析算子对接作为后训练基线。 | 不需要 reward gradient 和完整采样链反传，不等于不需要参数梯度。论文明确使用 AdamW；中途 plug-in 近似不应被称为任意训练阶段的全局精确解。 |
| R8 | [ParetoSlider: Diffusion Models Post-Training for Continuous Reward Control](https://arxiv.org/html/2604.20816v2)，2026-12-02 v2 | 用变化的偏好向量条件训练一个 diffusion model，使推理时能够调节多个奖励的取舍；覆盖图像生成、编辑及视频实验。 | 逼近 Pareto 前沿不等于证明覆盖全部前沿，更不等于每条生成路径的硬资源预算最优。附录明确奖励模型错误会扭曲整片取舍曲面。 |
| R9 | [RewardFlow: Generate Images by Optimizing What You Reward](https://arxiv.org/html/2604.08536v1)，2026-04-09，CVPR 2026 | 在推理时用多奖励 Langevin 引导；policy 根据 prompt、时间、当前生成状态动态调奖励权重及步长。是动态 NDU 推理控制的直接相关先例。 | 研究范围主要是图像生成/编辑；动态权重和训练外控制本身不能作为新颖性；latent 优化也不等于神经网络权重编辑。 |
| R10 | [DyMO: Training-Free Diffusion Model Alignment with Dynamic Multi-Objective Scheduling](https://openaccess.thecvf.com/content/CVPR2025/papers/Xie_DyMO_Training-Free_Diffusion_Model_Alignment_with_Dynamic_Multi-Objective_Scheduling_CVPR_2025_paper.pdf)，CVPR 2025 | 根据生成阶段动态结合语义与人类偏好引导，并使用中间重复细化。适合作为简单、无新增训练的动态调度基线。 | 其训练外引导仍有推理计算成本；没有建立多模态联合任务的全局效用控制理论。 |
| R11 | [Scaling LLM Test-Time Compute Optimally can be More Effective than Scaling Model Parameters](https://arxiv.org/abs/2408.03314)，2024-08-06 | 分析搜索和迭代修正的推理算力配置；不同难度 prompt 的最有利策略不同。支持“资源应按边际收益分配”的基本动机。 | 数学推理测试不能替代全模态实验；比较需要相同实际 FLOPs、延迟或成本，不能只比较调用次数。 |
| R12 | [Adaptive Test-Time Compute Allocation for Reasoning LLMs via Constrained Policy Optimization](https://arxiv.org/html/2604.14853v1)，2026-04-16 | Solve-then-Learn：离线估计每个输入与预算的效用表，用拉格朗日价格得到分配标签，再学习便宜的部署分类器。可作预算分配思想与离线 oracle 基线。 | 当前实现依赖离线效用表与离散预算；更关键的是，附录 C.4 对确定性问题的零对偶间隙论证存在一般性反例，见下一节。 |

### 两项可替换或补充的主源

- [MMaDA: Multimodal Large Diffusion Language Models](https://arxiv.org/abs/2505.15809)，2025-09-25 v2，NeurIPS 2025：统一文字/视觉的 diffusion architecture，并以 UniGRPO 做 reasoning 与 generation 后训练。适合作为“统一 diffusion + RL”基础实现参考，而不应把该组合视为全新的概念。
- [NExT-OMNI: Towards Any-to-Any Omnimodal Foundation Models with Discrete Flow Matching](https://arxiv.org/html/2510.13721v2)，2025-10-16 v2：用离散 flow 统一多模态理解、生成和检索；附录 C 将当前训练/验证范围限定在 7B、2T tokens。阅读时应以正式实验覆盖为边界，不把 any-to-any 标题当成各模态同等成熟的证明。

## 三、不能照搬的“硬预算零对偶间隙”命题

R12 附录 C.4 声称，对每个输入选择离散预算的确定性优化问题，与允许每个输入随机选择预算的 LP 松弛有相同最优值。它的理由是：simplex 乘积与预算半空间相交后的所有顶点，仍须是每个 simplex 的顶点。这个理由一般不成立；预算切面会产生新的分数顶点。

以下是独立、完整的反例，不依赖论文实验数据：

- 只有一个输入，两个动作，成本分别为 1、3；
- 对应效用分别为 0、1；
- 预算 B = 2。

确定性硬预算问题只能选成本 1 的动作，最优效用为 0。允许随机策略时，两个动作各以 1/2 概率选择，期望成本为 2，期望效用为 1/2。其拉格朗日对偶为

\[
\min_{\lambda\geq 0}\{2\lambda+\max(-\lambda,1-3\lambda)\}
=\min_{\lambda\geq 0}\max(\lambda,1-\lambda)=1/2.
\]

因此确定性 primal = 0，randomized LP = dual = 1/2，存在 1/2 的间隙。单调价格搜索找到了凸化/随机问题的边界，不能证明确定性硬预算最优。

**对本研究的后果：** 如果声称每个请求严格不超过延迟、token、显存、能耗预算，必须将剩余预算纳入状态并强制动作可行，或者求解明确的离散动态规划/整数问题。若采用随机策略和总体平均预算，应在命题中写明“期望预算”，保留单请求可能超预算的含义。若使用拉格朗日 MPC，只能在相应假设下给出界或近似最优性；不能由“经济学价格”语言直接跳到全局最优保证。

这不是对该论文全部经验结果的否定。其 oracle imitation 思路、离线效用建模和边际算力配置仍可作为实验参考，但必须修正上述理论适用范围。

## 四、RAM 与“无需 BP”之间的边界

R7 的式 (17) 使用 stop-gradient 处理目标与端点采样，同时对前面的当前 velocity network 求参数梯度；附录 D 明确优化器为 AdamW。它省去的是某些昂贵的完整随机轨迹及 reward derivative，而不是所有模型参数反向传播。

可据此提出的、待验证的 Hepta 方案是：先用解析 Hepta 动态为 value/continuation 或回归目标提供结构，再比较普通参数梯度、低秩适配、可解析局部更新三种优化器的真实效率。只有在限定的线性头、凸块或其他确可解析的子问题中，才能把 closed-form solve 叫作“该子问题无梯度求解”。它不证明整个大模型免训练，也不证明可以仅凭输入、输出边界直接求唯一权重场。

## 五、对“新颖性”的准确定位

以下内容已有明确先行方法：

1. 多模态共用一个生成过程（R2、R4、R5）。
2. 同一模型中允许文字离散过程与视觉连续过程共存（R3）。
3. reward 最大化与随机最优控制的联系（R7），以及双端分布约束的路径空间建模（R6）。
4. 训练时学习可调偏好曲面（R8）。
5. 推理时根据状态动态调多目标与步长（R9、R10）。
6. 依难度及边际收益分配测试时算力（R11、R12）。

本项目可以争取的贡献应写成待检验命题：

- **可解释混合状态控制：** Hepta 的连续神经状态、离散 token/事件、first-passage/reset、belief 与 continuation value 在同一个可执行状态模型中协调。
- **非可加的输出组合价值：** 将跨模态互补、事实一致性、音画同步、无用重复与任务是否真正完成纳入同一终局效用；不能只把四个独立分数加权后称为组合价值。
- **预算与停止联合控制：** 计算、采样、检验、输出承诺与停止都占资源；控制器仅能看到截至当前的证据，不能看到未来生成的好坏。
- **可证伪的结构收益：** 在相同 backbones、数据、预算和奖励定义下，证实 Hepta 解析结构优于具有相同观测和容量的 MLP/GRU/普通 RL 控制器；否则只能声称一种控制实现，不能声称新神经架构的优势。
- **训练—推理一致性：** 若全局 NDU 固定，局部权重应由该目标的状态导数/影子价格/约束乘子产生；若任意改变偏好，则需要把偏好过程显式纳入状态，重新讨论时间一致性。

这些是由相关工作边界推导出的研究设计建议，不是对未知项目实现情况的断言。没有完成穷尽性新颖性检索，不能用“世界首个”或“无人做过”等措辞。

## 六、最低成本但有信息量的实验证据链

### 1. 先验证控制问题，不从巨大模型训练开始

构造两至四个可控生成分支，设置延迟、收益不确定性、共享偏差、跨模态互补与切换成本。先求小规模精确 Bellman 解作为参照，然后比较：均匀预算、最佳静态分配、只看即时收益的 greedy、均值—方差静态组合、动态 value policy。

其中应至少有一个“先投入某模态才能使另一模态后续产生价值”的非可加任务，以及一个“两个模态同时犯同一个事实错误”的相关风险任务。否则简单加权 router 就可以完成，无法验证用户提出的核心组合思想。需区分固定随机种子配对比较与训练/验证/测试分离，禁止用测试集终局收益给在线策略喂 oracle 信息。

### 2. 再使用冻结的小型专家验证真实模态

固定一个文本生成器与一个图像或语音生成器，只学习 controller。所有方法共享生成器、编码器、打分器与候选预算，记录完整端到端 wall time、模型调用开销、校验开销及最终任务质量。用预先冻结的独立评估器检查 reward hacking。已有动态权重方法是关键基线，不能只击败 uniform。

### 3. 最后才进行原生联合后训练

当控制收益成立后，再比较冻结 backbone、LoRA、联合后训练。R4 的附录 F 报告：从已有 MMaDA checkpoint 初始化后的三个适配阶段，总计仍达 63,425 H100-hours，且不含 MMaDA 预训练。这个数量说明不能把 Colab/Kaggle 的小型原型称作完整复现；它适合先检验局部核心假设。R4 报告的分阶段训练中观察到旧能力下降及后续恢复；分阶段验证遗忘和恢复比只看最后平均分更有信息量。

## 七、计算路径的执行证据

文献审读本身不构成云端运行证据。主任务已经通过 HeptaRuntime 在实际 Colab CPU 执行有限控制与静态组合的 15 项检查，并收回完整有限模型基准。参见 [云端回执摘要](results/cloud_finite_receipt.json) 和 [原始数值结果](results/finite_results.json)。源文件、包装脚本和输出均有 SHA-256 绑定，资源释放已确认。

这里的 CPU 实验验证有限控制模型；它没有训练或复现本表中的大模型。HIA 原生机器码验证与神经实验也须分别以自己的源码和执行回执判断。实际可调用的部署版本与公共仓库文档可能不同，判断云端可用性应依据 live receipt。
