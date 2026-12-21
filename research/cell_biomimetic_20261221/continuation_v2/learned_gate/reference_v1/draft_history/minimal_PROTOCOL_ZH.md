# 可学习 WRITE / RESET / HOLD：最小可审阅协议

状态：这是已经落盘的独立新 draft，完整源码尚未冻结。没有生成训练/确认数据、没有拟合，也没有执行科学实验。完整源与独立 verifier 完成后，交 root 审阅并建立新的 freeze 身份，才允许生成数据。

## 问题与输入边界

原 fair-budget 实验的写入/清除字段来自协议真值。本轮改为从四维带噪传感观测学习三分类。隐藏事件来自明确的合成生成器，真值标签只供监督拟合与评估；执行 gate 的函数只接受 obs_q24[4]，不得接受 payload、MEM 内容、历史、时刻、真实事件或期望记忆。

观测为 o=Aμ(event)+n v+ε，A、μ、v、噪声幅度在 PROTOCOL.json 中完整规定。没有任何通道直接复制 WRITE/RESET 标志。所有可比较策略收到相同的四维 Q24 测量；oracle 仅是另列的特权上界。payload 与事件、观测噪声独立，只能在决策完成后被 WRITE 消费。

## 学习、确认与基线

每个新训练 seed 生成1536条有标签观测，三类各512条，只拟合一次4维加bias的三输出 ridge，alpha=0.001，无超参数搜索。8个确认 seed 与训练 seed 分开，数据均在完整源码冻结后生成。

确认包含32/128/512事件前缀，每条件64 episode；单首WRITE之后全HOLD、持续混合事件，以及更大噪声迁移分别报告。每种安排分逐事件独立 nuisance 与整段共享 nuisance；不能把共享干扰条件当作独立误写过程。

冻结比较包含 learned_float、主候选 learned_q24、固定gap门槛0.125后HOLD的 learned_margin_hold_q24、固定名义centroid、always_hold、同两数值槽history2，以及单独标记的oracle。低margin与误判样本不删，不根据确认结果调整阈值。history2每步记录最近两个payload，没有保留初始cue的特权。

## 首 / 最新 cue 与保持

两个独立寄存器：WRITE只在first为空时写first，每次都对latest执行RESET再WRITE；RESET清空两者；HOLD保留。目标由评估端根据真实事件独立计算。真实首事件为WRITE，但策略必须自行识别，不强制正确初始化。

同时报告所有episode的损失和“初始WRITE确实识别正确”的诊断子组，后者不反馈执行。两槽、present flags、history cursor、gate参数、打分运算和重置成本分别记录；未来HIA的两个width1实例和128B header开销另列，不能把参考bool开销说成native完整成本。

## margin 证书的有限含义

线性头的范数可从冻结W解析计算。数值证书只保证满足严格margin的float与Q24实现选择一致，不能保证模型预测的事件标签正确。Q24舍入、toward-zero算术和原生head的±8Q24范围需逐项记录；若超范围，报告不合格，不裁剪或事后缩放确认实验。最终整数shadow算术会在冻结前与现有合同核对。

主数据、分类与记忆误差、失去证书的轨迹、分布迁移和成本均保留。统计单位是训练/确认seed配对，前缀与共享干扰轨迹不是额外独立重复。这是有限监督门控机制研究，不声称通用门控、HIA资格或RSI。

## 接下来交付的模块

- observations.py：生成器与仅供训练/评估的标签；执行接口不返回真值。
- gate.py：监督拟合、冻结head、整数shadow、margin预算与范围报告。
- memory.py：只接受已选操作的两寄存器及history2状态。
- run_study.py：冻结校验、成本账本、确认顺序与分包产物。
- verify_saved.py：不重训的独立检查；不导入执行策略实现。

以上五个模块目前尚未声称存在。先请 root 审阅这份最小协议，随后按小模块补齐。
