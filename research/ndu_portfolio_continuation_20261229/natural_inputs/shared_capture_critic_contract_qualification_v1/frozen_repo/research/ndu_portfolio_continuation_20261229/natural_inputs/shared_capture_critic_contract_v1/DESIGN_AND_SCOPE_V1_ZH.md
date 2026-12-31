# 同任务 critic 版本合同 V1

SOURCE_ONLY。新 namespace 为 shared_capture_critic_contract_v1。六份新 Python 仅处理小型元数据、有限JSON、哈希和F64编码；未导入候选、未运行模型、求解器、训练、provider或Git。旧十项 BindingSet 与所有已冻结selector原件逐字保留。

## 实际作用

TaskPreferenceManifest 固定当前八槽、十个前加载可执行计划的像素任务。评分、信息集、动作与物理报价的结构不变；模型、条件库和critic世代不属于偏好参数。profile使用六个精确F64字，费用为整数ticks。构造器限定当前delta=1、M=4、R=1/32，校验精确单调/不变域条件及保守槽费、两次最大native work的setup费用域。修改允许的rho/lambda/beta或价格会生成另一个任务身份，不能通过same-task比较。

LawBankManifest 绑定21个有序训练capture、模型世代、原始/规范化bank身份、collector/scorer源与实际receipt身份。verify_supplied_bytes只检查调用者交付的字节与原训练bank合同，不读取文件。它必须处于受信收费调用者允许读取该bank的阶段；它不自行建立该权限。

CriticTarget 明确目标是“cell经验law的generation catalog值，尚未加公共setup”。image cell均值点预测和video配对经验law是估计器定义，放在target而不是把它伪装成真实任务偏好。CriticArtifact 再绑定权重、源码、训练和可选验证receipt；uniform_error_bound在本版只能为null。没有调用模型或拟合critic的函数。

VersionBundle 将task、bank、critic、source generation、实际四成员Binding集合摘要，以及原十项BindingSet关联。更新模型后，旧bank或旧critic target不能装入新bundle。新execution objective拥有新schema，不重新解释或覆盖旧objective_digest。

## 与真实付费owner的接点

现有 PaidDecisionAdapter._paid_query 已实际实现：两票准入后inspect_batch/inspect、核四成员完整frontier/Binding、校验原payload及NEW phase，再读取已绑定past并计算整数feature。新模块复用其原PaidQuery名义类型，但不会把一个手工构造的PaidQuery当作准入证明。

受信调用者须继续执行原_pending/ticket/owner校验；随后才能创建OwnerVersion四元组、request_context_digest、VersionBundle和CriticQuery。OwnerVersion使用原Frontier的五个精确序列化字段。query对原PaidQuery做canonical字符串快照，不保留其可变features字典引用；全部四成员epoch/revision/state_digest和完整四Binding集合摘要进入绑定。

validate_response需要调用者重新获取实际live_paid_query和live_owner_versions。任意epoch变化，即使revision没变，旧响应也被拒绝；预算、capture、目标、模型、critic、bank或计划列表变化同样拒绝。预测值必须有限且在[-M,0]，每个可行计划恰一项并保持固定顺序。通过只返回DENY_ALL、不选择动作、不构造Ticket、不给执行权。

恢复已付计划仍走原owner和dispatcher，不把旧响应重新当作fresh查询。新artifact只用于新请求。后续若接真实神经critic，必须另写收费adapter的真实quote/hooks/输入与失败协议；现有PaidDecisionAdapter的零神经费用不可拿来免费执行新的网络。此版本未完成该执行接线。

## 训练、重建和换代

validate_transition有且仅有critic_only和model_rebuild两个模式。前者保留精确同一bank/model，只更换critic artifact。后者要求明确父/子模型training record，新bank的raw/canonical身份、新collector/scorer receipt及新critic训练receipt，并核新critic target绑定新模型与重建库。

这些检查建立版本链一致性，不证明引用的receipt真实、不执行recollection或训练。受信外部freeze必须核各原件；本模块返回external_receipt_truth_verified=false。模型训练数据可以不同于bank校准数据，二者分别记录，不能因为哈希存在就假设独立同分布。

同任务通过也不等于输出改善。返回的真实误差、regret、output_improvement、full_setup_value均为null。是否有统计误差界、实际生成增益、已沉没规划费和完整setup净效益，须由对应原件及外部评分单独证明。

## 源码边界

- _wire.py：严格小型编码与身份。
- task_contract.py：固定任务、精确profile与费用域。
- artifact_contract.py：bank、target、critic、完整版本bundle。
- query_contract.py：不可变四成员快照、原PaidQuery桥接、值域与freshness。
- transition_contract.py：仅同任务版本变更检查。
- __init__.py：包说明，无隐式导出或执行。

现有support_digest仍由受信registry和真实owner检查；本模块不解析support内容或证明张量状态充分性。摘要/状态字段不是执行权限，HIA单个revision比较不替代原owner全字段和原子预算事务。当前只有有限前加载计划范围，不扩大到任意interleaving、动态新观测或连续Merton份额。

所有Python只做AST解析检查。固定后继元数据资格计划见QUALIFICATION_PLAN_V1_ZH.md；尚未执行。

零模型调用不等于零宿主计算。构造、Fraction检查、哈希、JSON复制和catalog枚举都有开销；接线时必须按既定合同记录真实host时间与读字节，不能称其总规划成本为零。原bank读取和任何真正的critic计算仍须处于真实付费阶段。
