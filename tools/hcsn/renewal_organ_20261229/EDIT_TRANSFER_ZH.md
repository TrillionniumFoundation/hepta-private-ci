# 从写入控制规则到证明任务收益

## 选型结论

针对 Hepta Neuron 和 Cell，首选输入条件化、双状态的更新核。它让每拍按输入确定的状态变换可以独立验证和组合，子代可以共享已冻结的前层，版本可以明确绑定到会话。采用这个核心的条件是任务接受有界事件输入、持续状态、独立读出及显式声明的操作。新的知识和程序应当分别写入可撤销的词汇、动态核与任务行，用可复核状态和单独的消费者检验。大参数主干与附加推理路径都要计成本。

选择依据是本项目要求的直接编程、连续状态、分裂和可恢复性。对综合能力最优的要求仍缺证据。在[相近参数的历史三模态实验](results/capsule/HISTORY_TRIMODAL_REPLAY_ZH.md)中，9,690 参数的 financial 版本相对 9,810 参数 SDPA，视觉、音频、文本三项负对数似然都更高。它的视觉贪心词元命中为 7.81%，对方 6.26%，文本整序则为 12.46% 与 12.71%。这些小模型有历史训练，不能视为此次手填的三档大主干。历史任务长度 50 时，增量状态理论载荷为 256 和 14,400 字节。计入金融查表常量和一份参数后，单个活跃序列可能反而更费空间。详见[状态与查表预算](results/capsule/HISTORY_TRIMODAL_COST_ZH.md)。对注意力并行、卷积、低维状态机和其他网络的速度优劣仍需在同一硬件、输入、精度和输出合同下分别测量。

## 近期原文怎样改变本次试验

接续[早期依据](EDIT_REVIEW_ZH.md)和[初期手填结果](EDIT_SYNTHESIS_ZH.md)。截至 2026-12-31 下列为原作者的预印本或复现报告，数值属于各自任务和原表，均未在这里重做论文的预训练或梯度微调。

|原文与核查位置|原文证据|在本仓中对应的检验|
|---|---|---|
|[Weight-Space Programming Doesn't Need Transformers](https://arxiv.org/abs/2611.22055)，表 1 及不同载体比较|在其 ARC 测试，设计过的关联记忆方案最高 54.4%，指定双层 Transformer 对照 36.1%。外部编写者、选择过程和结构均有贡献。|保留等语义的普通表、稠密写入与独立端口。表等价说明控制传输成功，不为主干记额外语义成绩。|
|[Knowledge or Memorisation?](https://arxiv.org/abs/2612.26234)，表 3|给出名称和领域说明的直接赋权网络，9 个任务中 8 个优于匿名版本。平均 AUC 差 0.046，Holm 调整后 p=0.086。|分开报告手写词典、作者目录、开发别名和新造词。给定名称与字典属于信息输入。|
|[Can Weight-Space Programming Replace GRPO for LLM Post-Training?](https://arxiv.org/abs/2612.25872)，跨基准结果|严格准确率在 21 次权重编程迁移中 5 次提高、6 次降低。输出约束能解释部分增益。|分别检验精确结构、槽位、原词完整性和执行结果。约束掩码与直接改行必须同预算对照。|
|[Edited but Not Used](https://arxiv.org/abs/2612.20468)，表 4|在 Qwen2.5-1.5B 与 ROME 的匹配和打乱实验中，直接读出为 81.82% 和 81.78%，多跳结果却为 53.24% 和 9.47%。|检查每一拍由模型自己的状态选择下一地址。测试全部控制包与独立参考，再查下游执行器。|
|[Learn, Then Edit](https://arxiv.org/abs/2612.16706)，第一新任务结果|在已有 LoRA 的设置上，ALTER-N 新旧分数为 74.8 和 86.4，ALTER 四会话均值为 54.3 和 91.4。跨批漂移最高 4.5 个点。|把新任务获得、旧任务损失和不相干的控制任务分开。不能将已有 LoRA 的结论当作从零填入设备操作能力。|
|[The Labyrinth and the Thread](https://arxiv.org/abs/2605.26670)，命题 3.2|固定二次目标和规定的残差、投影及累计矩阵时，逐次增量有一次求解的等价式。|对完整有限面板检验运输，单独测随反馈变化的隐藏状态、版本号、重启和精度误差。|
|[AlphaEdit 复现](https://arxiv.org/abs/2606.26783)，长序列扩展|在复现者的任务和模型里，约 5,000 次改写附近观察到退化，不同模型后续趋势不同。|原始父版、最近接受版和新版本都保留，分别检查累积伤害和相邻回滚。次数并非跨模型常数。|

## 主线变化与方法衔接

[新增对象记录](results/clock/main_35.json)给出 221562eb 至 15d2709c 的 170 个变化路径，数组字段依次为旧 Git 标识、新 Git 标识、字节数和 SHA256。167 个新文件、3 个修改，逐个核验了新内容。其中 53 个归在 tools/hcsn、7 个归在 tools/parameter_field，另有 6 个 Bellman Rust 和 104 个 NDU 研究文件。身份核验和内容审查的范围分开，未把所有 Rust 与金融研究当成已执行的 HCSN 推断。

- [上游参数场](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/15d2709ca651c3932e32f9babf6ad813a4a62d33/tools/parameter_field)针对硬目标给出最小范数修改，针对特征变换给出 QR 摘要运输。我在锁定版本只加载这五个源码和测试文件，重新执行了两个单元测试模块，[22 项通过](results/clock/pft.json)。在[新的连续控制检验](results/large/transport/MP_ZH.md)里，首拍恰好满足 0.05 的修改可在两拍后得到 −0.24804。保护 511 个冷地址没有保护所有历史。保留整数系数副本再重发读出，可以避免累计的 F32 加减漂移。
- [七坐标可辨识性](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/15d2709ca651c3932e32f9babf6ad813a4a62d33/tools/hcsn/feature_identifiability_20261230_r2)固定物理单位后给出声明邻域里的精确函数逆。有限离散、含噪的词或语音证据没有该完整函数族。相同字面在不同隐义下的[反转实验](results/large/pizza/PIZZA_AUTO_ZH.md)直接限制新知识可辨识性。
- [Gaussian HIA](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/15d2709ca651c3932e32f9babf6ad813a4a62d33/tools/hcsn/hia_gaussian_20261230_r2)把有限输入域内的 CDF 和导数写为分段原语。[连续伴随短程](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/15d2709ca651c3932e32f9babf6ad813a4a62d33/tools/hcsn/phase_adjoint_20261230_r2)已报告 14 参数相对前向变分误差约 1.71e−13。前者在该快照的审阅是源与数值界核验，后者使用合成实例。这两项不计入新模型端到端运行次数。
- [持久组合器](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/15d2709ca651c3932e32f9babf6ad813a4a62d33/tools/hcsn/clock_organ_owner_20261230)补充了 53 个归档成员的复核。[新任务编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/15d2709ca651c3932e32f9babf6ad813a4a62d33/tools/hcsn/task_edit_20261230_r2)为监督读出另设 R2 协议，预运行文件只覆盖机械检查。这里的新[第三版条件门](results/clock/PLAN3_ZH.md)没有重用该面板或标签。它保留 theta 低通与比较代价，把长度条件下的 64 项整数门槛写入独立字段，实际与上一接受版本做[独立比较](results/clock/RESULT3_ZH.md)。

## 能力形成的反证条件

当前可直接构造的是有限规则、可观察动力学及可核验的读出。只给出一个目标符号，存在许多行为在该输入一致、在其他输入相反的权重。因此目标不唯一决定基座。若两个真实情境给可用输入、既有权重、编辑轨迹和反馈完全相同，而要求相反的二元输出，任意固定编辑器都产生相同的输出分布。两个世界等概率时，准确率上限为一半。改变母体参数规模不能消除这个信息缺口。

实际路线是让有来源的输入补充证据，限制自编辑的影响域，分开维护共享核心、任务状态、语义字典和动作授权。现有直接赋权并未证明通用知识自发出现。证明持续 RSI 仍需在未用于选择的独立任务上多次超过前一接受版本和相同信息预算的普通方法，控制累积损失，再验证真实设备端到端结果。