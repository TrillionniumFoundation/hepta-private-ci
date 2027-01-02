# 预算祖先与固定当前块：R2修复

原v1科学执行真实exit1，0候选；在解析288个F32词和36个保存有理数后被ORIGINAL_OLD48_WORDS拒绝。该失败完整55件/2,306,947B已保全，Library包496,570B，SHA0b48cfb4b25ccc8713ea94001e57cb88f50975291cd1655dc408296f6ea3f58c。原v1及其执行身份保持不变。

错误来自额外要求parent.old48==current.old48。原zero-posterior parent是成本锚，current是动作保护及旧48词锚；二者具有不同职责。原primary12_algebra从两者旧24列的输出行差构造old_cost，预算为old_cost+sum(cost_h*a_h)<=4。旧块差额并不因后验块为零而消失。

R2只从相等链去掉parent：仍要求current.old48==incumbent.old48==原domain.original_old24_words，parent仍须后验零且具有原中心化结构。全部10输入的固定长度/SHA保持原值，原domain及原构造审查继续是预算来源；old_cost不置零、不减掉、不替换。原budget行恒等式、379完整约束、162提案、目标、选择、RNE、最终96词及旧48独检、全部资源门均不改变。

因此该修复恢复原可行域的正确输入条件，不放宽任何候选约束。对于通过原v1错误额外前提的输入，R2所有候选和验证路径相同；当前真实原输入则在正确准入条件下继续。有限候选的非劣性仍以完整枚举、原incumbent合格及最终独立检查为条件，不预报严格改进或消费者/NDU收益。

新身份为wsp-bd719729-same12-f32-finite162-parent-r2。本修订只有源码/字符串/字节操作，尚未执行候选。需要独立增量审查、新metadata、Root实际准入及新的完整外部结果。
