# 原件、派生件与复现范围

candidate/ 的18个模块与 SOURCE_MANIFEST.json、主 PROTOCOL.json 均为原执行字节。第三方 threadpoolctl.py 保留原 BSD 许可。raw/ 的科学 JSON 与 entry receipt 直接复制，未重排或重新序列化；完整训练数组、PMF、参数、SPD 大证书与主机日志仍在私有原包。

FREEZE.json 是执行前历史快照，prepared_only 和零执行计数不被改成完成态；实际五阶段身份由各自 RESULT、ENTRY 和私有 trusted runtime 终态给出。两个 qualification RESULT 是独立合成/元数据资格，不计入真实world、真实fit或TEST。

proof/PAIRED_PROOF.v2.zh.md 与其单侧 EB 更正 diff 是原配对组件的证明原件。原组件设计中的计划样本量不是本研究实际样本量；本研究按主 PROTOCOL 和实际 pair_gate 固定1024对、三cohort各1024观察、15150单侧坐标。REGRET_PROOF 说明条件性的误差界，未凭缺失学生分数/occupancy填入数值。

diagnostics/SAVED_ROOT_SOURCE.public.py 仅替换原执行器中的两项任务绝对路径为显式占位符。projection receipt 记录原件与投影SHA、每次替换的原字摘要；该公开投影没有被执行。原只读诊断由私有原源完成，其完整205943B结果另存，晚于38,995,076B完整study ZIP，因此不声称已包含在该ZIP内。

METHODS/RESULTS/六组件与成本报告是事后说明。表格近似值只渲染原端点的中点或原LCB，不重跑统计engine或改变gate。母代理的独立保存结果审计另以原source/result哈希引用。

这份材料足以审阅算法、原门定义、原结果和限定范围。实际重算拟合、teacher或PMF需私有输入closure与原checkpoint，不能因有公开源码就声称无需这些输入即可复现。没有发布或部署真实交易参数。
