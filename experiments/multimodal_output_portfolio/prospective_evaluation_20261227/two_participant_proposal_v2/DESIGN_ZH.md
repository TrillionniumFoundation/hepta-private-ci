# V2：开发集训练与两 participant 前瞻评价

本案与已发布的四新组 v1 分开。v1 在现有库存中不可满足；本案不修改其正文、HANDOFF、SOURCE_PINS 或失败结论。

## 固定训练与测试域

训练使用已曝光的 P25_05 与 P30_113，组为 P25/P30。允许在 development 范围继续修复算法、训练 T、比较共同预算 Direct；所有这样的试验都记为训练/设计，不能用其结果当未见数据成绩。旧23块固定 owner f7b9 与零初始化 T 的来源保持，未来任何换 owner 必须重新绑定其完整数据历史。

未来评价候选域仅为 P17/P37 **全部7个视频**。两个 participant 的其它视频也不得混入训练、校准、阈值挑选或选模。若进行 N2 方法资格，视频的选择只使用已核官方身份元数据；固定每组 lexicographic 首个 ID 的提案为 P17_01 与 P37_101。这是尚未准入的身份提案，无媒体或标签筛选；所有7个候选的原始身份均保留，未选5个也继续按 participant 封锁。

采用字典序只给确定性协议，不给随机样本或 IID 结论。不因 private 窗口缺失、codec 失败、目标太长、LP margin 小、输入冲突或动态不优而替换视频。

## 真实的暴露声明

过去已取得并读取过完整 train/validation annotation CSV。P17/P37 不在已核两组16行媒体/评分清单中，但目前没有全项目逐历史作业的否定证明，也没有基础编码器预训练去重证据。

因此本案允许的名称是“冻结训练后、按 participant 隔离的前瞻评分资格”，并附实际证明范围；不允许写“从未打开标签”“encoder 从未见过”“两个 IID 新样本已证明泛化”。如无法补全固定 owner 的拟合/选模/评分历史，仅能作为**历史重叠未知的前瞻执行**，不能升级为 holdout 证据。它与主动回避已知32组仍有区别，但不是相同强度的统计保证。

## 分阶段实现边界

1. 元数据阶段：锁定三份官方表、32组正暴露清单、整个 P17/P37 排除域、训练两组、两测试视频和窗口规则；`IDENTITY_SELECTION_INPUT.json` 只含身份，当前 authority 为 DENY_ALL。
2. 训练/开发阶段：修复后的 T 算法、Direct 算法和所有训练选择规则在开发集完成；明确 T 的目标是共享参数下真实硬质量。原付费状态与 Direct 使用同一 T 模块，费率/ψ不变。LP 返回可行性或 margin 不是实际全输出成功。
3. 训练冻结：保存最终两个 T owner、所有非 T 块、kernel、actor、readout、ψ映射、费用、路由/停止规则、候选选择准则。不得用测试结果决定选择 shared 还是 Direct、换阈值、换 action 或回调次数。
4. 私有 producer：独立新 profile 使用既有 Range/window/codec 算法。官方视频身份先冻，之后在隔离准备角色按预定 earliest-legal-action 规则构造窗口；不能把 duration×fps 当实际 frame_count。任何 annotation/目标读取都计入 operator/private preparation，而不是宣称项目级零目标读取。公开 manifest 只输出观察身份和目标 commitment。
5. 测试输入：新测试两行需新实际 foundation 编码，最多2×4=8个 forward；训练行可复用原8个已验证 modality vectors。这里只声明需求，尚无新模型或输入已执行。
6. 测试生成：对同一冻结测试输入，报告基点/零 T、shared T 的 Static 与动态、独立训练 Direct 等固定模式。完整实际 reachable 输出及所有最终同时生效参数共同验收；额外离线枚举成本与选中路径规范费用分列。不得把候选复用实际 fixed-physics/head 图说成新跑完整 encoder/head。
7. 测试目标：所有固定模式的完整硬 payload、serializer/decode 返回和封口读回完成后，才开放测试目标。测试阶段0 DP、0 LP、0 optimizer、0 VJP、0 FD；只做预注册评分和必要 fresh C0 primal。具体调用、capture、CPU/AS/字节上界须在新 runner 冻结时完整静算，不能把旧1208矩阵直接套用。

未完成新 producer、训练 checkpoint 和逐调用预算前，执行门保持拒绝。这是具体缺少的实现/身份，不是要求新实验来挑更容易的测试集。

## 解释实际结果的界限

最优控制可以立即 Emit。shared dynamic 无需必胜强 Static/Direct；若二者同输出而动态更贵，停止就是合法最优选择。需要同时报告完整费用后 NDU 和独立硬 CE，并区分学习目标与外部风险后验。

两 participant 的结果只能支持这两个冻结开发外组上的配对描述或数值方法资格。现有保存律上的严格区间、微分资格和可观测秩结论都不提供新群体泛化保证。无归一化实数概率质量合同，也不能把条件指数矩自动界在 [exp(-4b),exp(-4a)]；原新增 `PROBABILITY_NORMALIZATION_ADDENDUM_ZH.md` 的公共质量下/上界条件仍适用。
