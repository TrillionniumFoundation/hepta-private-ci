# 严格 Q24 接纳门：整合复核

记录日期：2026-12-30 America/New_York。源版本为 `e463ffa93e25a03931a617af736c31bf1a7fa04d`，其中实际代码最终提交 `b09e6528f9118ffd1ba03789f522b75cfc1d391a`。独立符号审查固定于 `f0240526801e0a87e236f6be49d8aeb0a13e04f2`。

## 接纳条件

本改动在既有 CellHead ridge 更新端口加入显式严格模式。对固定原 head prior、原始 unit-weight 数据和实际候选 raw words，使用 checked i128 计算原平方目标的精确差值。严格负值才保留候选，零和正值返回 NoUpdate；无法完成绑定或整数容量检查时拒绝。求解、检查和已发生时间均保留在实际 attempt cost 中，精确重放没有新的求解或检查次数。

根代理全文读取了 8 个代码文件、最终实现说明和来源清单，复核了原 statistics、solver、candidate 实现。24 组逐行独立 primal oracle 的 lambda_q24 已扩展为 Q/2、Q、3Q；7 个函数不是 24 个新增测试。整合前比较 cbb3 原基底与当前根分支，6 个已有改动路径均未被其他后继修改，新增路径没有覆盖。原 Native SparseConfig 的 width=5 修复位于另一个文件，继续保留。

## 确认的数值范围及后继

该检查针对 Q24 表示参数的原 ridge 目标，位于整行整数除法之前。独立的十行反例严格给出：表示目标的 Q^4 缩放差为 -11Q²/32，真实截断输出的正则目标差为 +3Q²。因此它可作为原目标接纳门，不能单独承担实际输出损失接纳。

一并保留反例原稿及输入，历史文本仍明确固定到 2fa 版本。其关于“24 组数值例仅 lambda=Q”的描述已由本次 e463 后继修正；实际量化输出双门将使用原 TrajectoryHeadBatchV1 生成并持有的数值行，以及与 CellHead::evaluate 共用的整行算术。训练算术核验不产生推理权限，不能通过改写旧 SharedFeatureBatch generation 取得下一代访问。

## 实际验证状态

本次 8 文件后继为 SOURCE_ONLY：尚未运行 Rust、Clippy 或 fmt。当前正在运行的 Ubuntu 资格 `52861619810` 固定于旧的合法 sparse fixture 修复源 `8c0964a9f1c156b17030dd0df975b90290415d75`，不会覆盖本次新增严格门。新功能将在源码冻结后作为独立批次运行项目原 just test；通过后按原规则执行 scoped just fix 与 just fmt。

收益评定仍须独立任务评价、完整执行成本和实际 owner 采用证据。此提交完成严格接纳的源码整合与反例审查。
