# REA 类 WSP 与最新 main 的组合诊断

## REA 参照的更正

本次从原作者仓库 morluto/rea 固定到 ec47190da03da0f7022cb23c2f8bcf3c95c120a9，读取 README 与 MCP contracts 的相关部分。REA 是 Reverse Engineer Anything：Agent 用工具检查程序产物、读取结构和完整观测，再选择下一步。它不是一个需要未公开神经 checkpoint 才能复现的权重编辑算法。R31 把“REA 完整复现/隐藏 editor 会话”并列为同一 blocker 的措辞不准确；本轮拆为 REA 式工具架构和各篇 WSP 论文各自的实验复现。

来源：https://github.com/morluto/rea/tree/ec47190da03da0f7022cb23c2f8bcf3c95c120a9

## 当前工具与实现边界

下表来自本轮实际 MCP 发现，不代表本轮重新执行所有接口。

| 环节 | 当前明确暴露的接口 | 尚需组合的对象 |
|---|---|---|
| 模型目录与原字 | rea_inspect_model、rea_read_model、rea_model_session_open/query/read | tensor 目录不等于语义电路，需对应配置、源码和因果干预 |
| HIA 结构阅读 | hia_describe、hia_inspect、hia_read | 将真实模块角色与固定 Core/依赖切片对应 |
| 候选与目标 | hia_artifact、hia_context、hia_candidate | planner 给出参数域、修改字节、成本和保持条件 |
| 字节编辑与恢复 | weight_artifact_patch、weight_artifact_restore | 当前工具说明为 Rust 原生，不能称整链已全 HIA |
| 原生验收 | hia_verify、hia_emit、hia_evaluate、weight_linear_forward | 区分 Core、native、单线性层和完整消费者的资格范围 |
| 采用与回滚 | hia_adopt、hia_rollback | 同一模型/state/epoch；恢复未来权重不撤销已完成的业务效果 |

源码与完整观测应成为 Agent 解释的依据；独立约束程序与真实消费者检验修改。当前两份保存 F32 字段的可行性和权重成本已复核，完整电路归因、金融 NDU 消费和公平训练比较仍按各自协议推进。

## 新 main 暴露的组合缺口

本次观察 private-ci main da321d218b4bb5444322873aa05080b9a8cb50c5，读取 Gaussian 因果预测的资格报告、机器可读结果和独立终态三文件；runtime main 仍为 837d0b1b78c1230b6953dcc6a35a738799961df7。本轮未重跑该预测器，也不将三文件读取称为全仓审计。

新 main 报告固定面板46次 native 调用、40个不同 case。初始化不施加 hazard；已有观察后施加一次 hazard 再预测下一观察，且不推进状态。真实 t64 状态预测第65次观察的位模式为 0x3f9f0ff4d35661c3，显示约0.030334306143773093，超出首版费用感知 ACT 的 [1/8,7/8] 输入域；新 ACT 扩域属于另一个正在实现的对象。

这给“单算子正确但端到端不足”提供了具体检查项：forecast 输出域必须落入 ACT 可处理域；完整模型、state、cursor 和下一观察的位置沿途一致。为迁就旧 ACT 随意裁剪后验或改权重，会改变原目标。应先修复域合同和组合程序，再比较实际费用/风险收益。这是工程推论，不把其他 checkpoint 的所有 ESCALATE 都归因为该冲突。

来源：https://github.com/TrillionniumFoundation/hepta-private-ci/commit/da321d218b4bb5444322873aa05080b9a8cb50c5
范围：research/cell_system_review_20261231/gaussian_causal_forecast_r2/actual_native_r0/

## 公开方法再核对

2027-01-01（America/New_York）重新核对原始页面：

- 2612.46094 仍为2026-12-29 v1。确定编译/splice 是结构化路线，不能据此声称任意已训练网络可从裸权重恢复完整语义。
- 2612.48142 为2026-12-30 v1。作者报告其最强多任务权重程序仍低于 BP；因此同数据、同域、同目标比较是实质验收条件。
- 2612.14947 为2026-12-09 v1。摘要报告147次接受修复中146次以输出层修改为主；输出层修复不等于全部内部表示已理解。
- ALTER 作者页明确先 LoRA 学习、再根据激活二阶矩闭式编辑。编辑阶段免梯度不等于上游知识获得免训练。本项目的公开小实例与保存数值已实际复核，完整机器人 Agent 会话仍单独记范围。

https://arxiv.org/abs/2612.46094
https://arxiv.org/abs/2612.48142
https://arxiv.org/abs/2612.14947
https://lzrbit.github.io/ALTER/

本次网页/新 main 核对的新增模型、训练或作者会话执行为0。两份新 F32 字段消费者和同12维域 DIRECT/BP 使用各自冻结协议。
