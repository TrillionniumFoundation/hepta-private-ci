# Copy15 → Copy5：条件支配证明与实现边界

本包保存已完成独立审阅的两份 V1 证明与实现提案。其结论是：在同一已付 query、固定经验 law、相同视频前缀、原偏好与费用，以及对应 copy 计划确实可行的条件下，十个 learned / absent 计划分别被同一视频长度的 copy 计划严格支配。因此，原十五个有限计划的生成段最大值可由五个 copy 计划覆盖。

这是 SOURCE_ONLY 的数学与设计成果。本包没有实现新剪枝器，没有运行新 native、图构造、数值求根、模型、Tensor 序列化、媒体解码或训练。原 Copy15 源、实际结果和四项负的完整净差不变；原完整目录资格通过不能替代新剪枝实现资格。

## 阅读入口

- [COPY15_TO5_DOMINANCE_V1_ZH.md](COPY15_TO5_DOMINANCE_V1_ZH.md)：同 owner 下的逐槽费用差、条件支配、闭盒与有限目录最大值证明。
- [IMPLEMENTATION_PROPOSAL_V1_ZH.md](IMPLEMENTATION_PROPOSAL_V1_ZH.md)：保留原名义类型、生成身份、真实收费与恢复责任的具体接口设计。
- [INDEPENDENT_REVIEW_V1.json](reviews/INDEPENDENT_REVIEW_V1.json)：11 项数学与 5 项实现设计检查，明确未闭合事项。
- [ROOT_PUBLICATION_GATE_V1.json](reviews/ROOT_PUBLICATION_GATE_V1.json)：ROOT 全文复核与出版范围。
- [SOURCE_PINS_V1.json](SOURCE_PINS_V1.json)：26 份原来源身份。原文件不在本目录重复复制；对应完整 Copy15 冻结快照已另行发表。

原 V1 文稿和 schema 标识中的措辞按字节保留。本说明采用“支配证明”和“证明记录”，没有修改 frozen paper。

## 证明比较的对象

实际图含八个 generation 槽，之后另有一次 setup 的逆算子；setup 不计作第九个 generation 槽。比较固定图像模式与 video0…4，交付时刻、相同 capture 原子、视频参数、初态与预测回灌前缀必须对齐。图像 copy 复制已授权的过去 frame3，不能读取当前 future，也不能先执行 learned encoder 再称零神经调用。

learned 与 copy 的终端 floor 后改善未必仍是常数；证明使用共同闭盒内风险函数的逐坐标单调性。absent 与 copy 的半单位终端平移则因计价尺度的一半是整数而在 floor 后保持精确。逐槽费用在不同深度传播，因此不能先把费用总和相减，再套一个共同折扣。

严格支配的费率差来自原四成员 owner 的相同问题。旧三成员 direct baseline 少一次 decision cleanup 的费用差，不是这份同 owner 支配证明可以额外使用的优势。

## 可行性与未闭合的实现门

每个被删计划必须映射到同 query 中真实可行的 copy 计划。learned→copy 降低原物理资源需求；absent→copy 会增加 3,136 个逻辑输出字节，并在部分前缀提前一次 owner 操作。因此，absent 的可行性不能自动推出 copy 的可行性，输出余额为零就是直接反例。

此外，逻辑输出字节不是序列化 retained 字节。现有 PaidQuery 没有 retained 余额字段；原 owner 在 commit 时仍检查 snapshots 与未确认 outbox 的实际净容量。新证明记录、plan/law JSON、Tensor 容器、状态历史、envelope 和 serializer 开销都需要独立上界或可信的 admission 合同。此包的 `retained_capacity_proof_closed=false` 与 `algorithm_implemented=false` 原样保留。

后续实现须保留完整十五项问题目录，明确区分“五项真实求值”与“十项解析覆盖”。被省略的计划没有 native INPUT、OUTPUT、W 或 interval，不能伪造原 GroupValue、把未知工作填零，或把 caller 的布尔值当作证明。对应恢复也须验证原 binding、frontier、已保存计划和证明记录，不能重新读取 bank、raw 或再次求解。

## 工作量与完整收益

三组最多五项的 native 调用改为一组，首先只是调用数与最大 work 上限的设计变化。它不证明实际 W 单调下降，不测量墙钟收益，也不证明完整 setup 净值胜过外部 direct baseline。证明构造、bank 读取、hash、校验、序列化与恢复验证的 host 成本均须保留；未列入旧效用 tariff 不等于真实工作为零。

新的完整值只有在实际 W、setup、逐槽费用和 generation regret 已知之后才能比较。原 Copy15 已发表结果的四项完整净差仍为负，不能用本包的条件性生成段支配替换这些观察。进一步把五个 copy 计划压成一个计划，或完全省略 native，是另外的接口和资格问题，本包没有实现或验证。

## 数据与结论范围

全部数学结论针对身份冻结的 development 经验 law、固定偏好及合法共同轨迹。当前 capture 的 future 在 seal 后才用于评价，不能反馈选择阈值或视频长度。完整过去的真实条件律误差仍是 `null`，没有新确认集、条件校准或自然总体 IID 结论。

这份证明不覆盖图像目标改为未来、不同 coupling、改变 owner / fee / delivery time、超出闭盒的 profile、copy 权限或存储失败、在线观察 future 后重选等变化。任何实际失败仍须留存原账本和部分结果，不能据成功分支的支配关系免费重试。

## 出版与原件

本次只新增独立文档目录，保留五份原 source metadata / paper、独立审阅与 ROOT 门。全部文件由 `PUBLICATION_MANIFEST_V1.json` 绑定原绝对路径、字节、SHA256、Git blob 和小提交分组，并在普通 FF 推送后逐文件回读。没有修改原 Copy15、selector、B01 或并发上游代码。
