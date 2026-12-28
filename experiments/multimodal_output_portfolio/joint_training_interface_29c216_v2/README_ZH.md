# 全模态 NDU 联合训练接口 V2

本版合并全文独立复审确认的三项更正：连续控制的直接 Q_a 链、可变持续时间的 h-bar，以及状态别名最优性见证所需的不相交 argmax 条件。原 V1、独立复审和更正原包完整保存在 provenance/；没有改写旧版本或任何科学实验。

完整正文见 COMPLETE.original.zip 中的 JOINT_TRAINING_INTERFACE_ZH.md。GitHub 可按章节直接阅读：

1. [状态、连续控制与偏好](01_State_Control_Preference_ZH.md)
2. [递归效用与联合梯度](02_Recursive_Joint_Gradients_ZH.md)
3. [事件、质量约束与实现](03_Events_Constraints_Implementation_ZH.md)
4. [十项推导与反例](DERIVATIONS_ZH.md)

文稿的执行范围只指其编写与复审：本次编辑没有调用候选、模型或数值求值。文稿中旧实际状态保留原观察范围；后续严格区间实验及保存数据验收另有真实作业与原件。理论接口设计不是当前后端的生产 ABI，既有条件证明不能代替未完成的联合训练和自然四模态质量验证。

当前严格区间实际已确认：原48个训练情境、原初始与第16步owner下，NDU严格上升而硬质量严格下降，因此二者合取的接受条件不满足。此结果适用于预声明的word-real问题，不是IEEE全程序的统一误差证明；完整原件另行发布。
