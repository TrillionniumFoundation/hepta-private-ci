# 第二十二轮　固定地址能快速更新，新的程序性对话仍未追上反传

[01:13 双仓复核](recheck/DEC27_0113.md) · [00:35 材料复核](recheck/DEC27_0035.md) · [上一轮](ROUND21.md) · [公开复算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/be2b6f81f9a1627c140aedfd04ec389d35b84211)

**可以在授权范围内直接更新小型读出。要在没见过的任务上让更多 Cell 一起训练出更好的模型，仍缺可重复的质量优势。** 本轮把记忆、泛化、交付和使用逐项实测。没有启用真实采集、资金结算、共识变更或生产发布。

## 直接编辑的适用边界

* [六个残差模型的有界舍入证书](recheck/RESIDUAL_CERT.md)把 48 项定点要求各做两套保护，96 项均有五阶子式排除固定读出、指定预算和指定算序下的四通道方案。不能扩大到只问分类、允许更改读出或无界参数。
* [原 TensorCell 重建](recheck/OWNER.md)复用原始 384 维地址、检查点和原生导出。[按首次全对停训](recheck/OWNER_STOP.md)后，直接法对两次修改仍约快 5.18、4.14 倍。固定 600 步的 Adam 损失更低。三法对所有逐一留出的地址均未完整命中，不能由直接记忆推断迁移。
* [整数外积与撤回](recheck/OWNER_UPDATE.md)核对 32 次单删和 112 组双删，与保留集重建完全相等。[公开验证器](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8e745579d711d0a45630364a533364851075f34e/qualification/trajectory-useful-learning/minimum_readout.md)核准 148 个数值状态并拒绝 300 个错配。[事前验证全部标签列](recheck/OWNER_TABLE.md)后每次核验可降至亚毫秒级，语义和技能纠错分别需约 30 与 15 次复用才能摊薄计算费用。八地址表每份 384 KiB，存储随地址数指数增长。数值验收不能证明数据授权或服务副本消失。

## 更严格的真实任务检验

[ABCD 首次留出](action_transfer/README.md)用人类角色扮演的公开对话，按 8 个模拟来源学习 53,093 处动作。1,004 段测试里解析联合头全对 120–128，普通 BP 181–187，旁路 BP 184–199。[等价分块](action_transfer/FACTORED.md)把两轮数字上行由 29.78 MB 降到 8.94 MB，轮换实验的拟合中位数低于两种八遍 BP，全部动作未变。[事后调阈值的精确上界](action_transfer/THRESHOLD.md)也只达到 149 段。训练提速与控制质量不能合写成同一项通过。该面板已经使用，后续视为开发材料。

[模拟档案双向迁移](neuro_joint/student_teacher_crossturn/README.md)中三教师首选漏掉全部 169 个业务操作或转交。[先验修正](neuro_joint/student_teacher_crossalerts/README.md)增加召回却导致误报费超过不提醒。[采取更晚示范并加入历史](neuro_joint/student_teacher_crossmemory/README.md)只在一个方向改善。[固定监督替换来源](neuro_joint/student_teacher_crossreplace/README.md)、[随机阈值](neuro_joint/student_teacher_crossfrontier/README.md)与[非单调映射](neuro_joint/student_teacher_crossinformation/README.md)均有同成本反例。对[可定向购买的模拟旧记录](neuro_joint/student_teacher_crosscatalog/README.md)，很小的检索费用即可抹掉理论增益。

## 回路和 HIA 的实际成本

[稀疏分支](neuro_joint/relay/direct_poll_sparse/README.md)在旧面板可提前结束 97.58% 行，稠密输入仍有额外成本。[延迟依赖](neuro_joint/relay/direct_poll_joint/README.md)和[最坏配对](neuro_joint/relay/direct_poll_floor/README.md)给出的盈利条件不同。[识别下界](neuro_joint/relay/direct_poll_cover/README.md)及[价值代价](neuro_joint/relay/direct_poll_trade/README.md)约束了接收方需要多少次独立观测。[固定时序](neuro_joint/relay/direct_poll_sequence/README.md)改为[自适应](neuro_joint/relay/direct_poll_adapt/README.md)后，最低场数从 203、312 变到 201、309。按预设假想费率，整个周期只多出一个收费单位的余量。[本地 HIA 和跨进程对照](neuro_joint/relay/direct_poll_state/README.md)核对 603,108 次状态转移，HIA 单次中位约 56 纳秒，优化 C 约 5–6 纳秒。逐场外送使总净值降为 −7.0442、−10.8244。没有观测这些场数的独立现实用户。

## 能否按有用工作计价

* [交付清单](host/native_cell/journal/weights/cross/active/delivery/feedback/inventory/README.md)、[80 路容量](host/native_cell/journal/weights/cross/active/delivery/feedback/capacity/README.md)和[48 路复验](host/native_cell/journal/weights/cross/active/delivery/feedback/absolute/README.md)表明紧凑证明有实效，16 KiB 每域时各策略都能交付全部 164 个任务，额外学习没多交付独立任务。
* [离线可读库存](host/variants/README.md)中，两教师混合完整命中 4、错 33。[等一次澄清](host/variants/follow/README.md)后为 7、26，改善主要来自不再提交未答者，仍低于单教师与空建议。已保留初始状态冲突和去冲突结果。
* [三教师拆分](neuro_joint/relay/direct_compose_parts/README.md)、[业务状态复核](neuro_joint/relay/direct_compose_state/README.md)、[动作级交叉](neuro_joint/relay/direct_compose_splice/README.md)只在训练组看到四次跨来源额外成功，216 个保留组均没有。[运行后选路](neuro_joint/relay/direct_compose_rank/README.md)对固定教师有增益，其中零售不及避错多数规则，额外调用必须计价。

独立实现、进程和设备的结果分开记录。未获得授权的真实在线示范及独立经营者付费验收，也未证明扩大用户规模后能自动形成稳定的新基础模型。源分支上保留试验失败与修订。GitHub 限流期间部分材料用本地内容摘要先后封存，恢复后才按顺序发布。晚于运行的提交不作远端预注册依据。
