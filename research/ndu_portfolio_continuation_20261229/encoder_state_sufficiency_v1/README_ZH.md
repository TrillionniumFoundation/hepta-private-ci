# 编码初态、持续条件与充分状态：V3 理论

阅读入口为 [ENCODER_STATE_SUFFICIENCY_V3_ZH.md](ENCODER_STATE_SUFFICIENCY_V3_ZH.md)。本包是已审阅的条件数学稿，新增模型、数值求根、训练、native 与 provider 调用均为 0。原 SOURCE_ONLY、审阅待办和修订时序保留原字节；最终通过依据是 [ROOT V2 审阅门](../known_target_copy_dominance_v1/review/ROOT_THEORY_GATE_V2.json)。

## 已明确的结论

在相同后续驱动和动作、逐步收缩与 Lipschitz decoder 的条件下，仅存于快状态的输入差异会按收缩因子衰减。持续上下文 C 可以使稳定平衡点依赖输入；显示的 C 偏导固定初始快状态，若初态同时依赖 C，还必须加上初态链的导数。条件误差传播的上界不能当成可辨识性的下界，零 head 也不保证任意方向的信号非零。

有限时域状态反馈结论要求状态决定合法动作、费用与观测的联合条件律、终端评分；还要求 continuation 逐坐标单调、实际费用位置下的闭域、可测拼接，以及每层最大值取得和可测选择。根有限、唯一、可测不足以替代这些条件。V3 将取得/选择条件放在价值表示与最优反馈两个结论之前。

文中保留一个精确反例：某个 Markov、根唯一的有限模型若不满足 continuation 单调性，采用局部较高的下一状态价值反而可能降低上一层价值。该反例在冻结实验的已证非负风险/负值域单调门之外，不修改或推翻原实验记录。

## 版本和证据

- [V1 原稿及同行发现](source_history/v1/)保留遗漏 continuation 单调性、初态偏导范围的问题。
- [V2 原稿、修订与 freeze](source_history/v2/)保留补齐单调性、闭域、可测拼接和反例的版本。
- [V3 精确补丁](REVISION_V3.patch)和 [修订说明](SOURCE_REVISION_V3.json)只收紧取得/选择前提的位置。
- 共享的 ROOT V2 门同时撤回了另一份 copy 稿的层数误记；encoder 本稿的 V3 数学内容不因此变更。

## 实现范围

恢复对象需要显式涵盖编码 E、持续 C、快状态、进度、长度/mask、输出承诺、预算及版本。owner epoch、revision 和摘要验证身份，不证明真实条件 law 的充分性；策略自产输出也不能充当真实未来已被观测。读取、投影、head、保留和恢复的成本均要计入。

已发表的 [E+C 实际资格](../natural_inputs/structured_context_qualification_v1/README_ZH.md)有自己的固定环境、输入与数值门；它不把本稿的条件充分性命题变成任意模型的经验结论。本包没有新增质量比较、独立条件误差界或全局网络最优性证明。
