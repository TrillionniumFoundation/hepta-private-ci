# Belief 联合约束的冻结实验与独立验证

本研究针对 Hepta Neuron 的具体失败路径：Belief 校准改善会改变 Call/Put 分数，进而改变停止时间、调用费用或终端符号，导致端到端收益与尾部风险退化。

核心实现把 robust Brier 区间、首个合法 argmax 的严格 margin 和安全 Call/Put 切换条件联合起来。独立的 49 维 LP 和同目标 Adam 用真实 E6 checkpoint 做比较；外部 guard 与纯权重编辑分开报告。

## 当前发布状态

这次增量发布包含已冻结方案、源代码、数学推导与执行前资格记录。64 开发世界与 128 确认世界的正式 Colab 任务由唯一 request `belief-joint-dev64-confirm128-7b12-v1` 执行。结果将在回收并验证实际产物后增量发布。本提交不宣称新的模型质量提升、生产 NDU 提升或 Pocket4 交易收益。

科学代码/方案在新 entropy 之前冻结。原始 E6、历史 6032 个语义签名、旧 B49 和历史 gradient 的身份都有明确 pin；Fresh512 已曝光，不能复用为 unseen confirmation。开发完成后先封存候选，再抽确认世界；全部确认动作先封存，之后才评价两种 law。

## 文件

- `program/`：冻结科学代码、11 项协议测试和完整冻结方案。
- `analysis/`：精确后验凸界分析器、3 项闭式/不可行/坏 dual 测试及中文方法推导。
- `QUALIFICATION_SEEN.json`：旧 278-state 历史 fixture 的完整原 Actor 与两个 law 的集成资格；没有新世界或 entropy。
- `PRE_FREEZE_QUALIFICATION.json`：执行前测试结果及一次已修复的 solver 精度问题。
- `SOURCE_CLOSURE_PINS.json`：私有原始闭包的元数据身份，不含其完整内容。
- `INPUT_RESTORE.md`：私有输入恢复、精确证据 replay 和新实验的区别。

## 判断边界

联合 guard 的随机占优结论要求条件后验被 supplied q 区间覆盖、状态/费用/mask 不变，且继续/停止决策保持。bank[7]±1e−10 是数值 margin，不是统计置信区间。独立 law 的覆盖与结果必须实测。

逐行 controller 可行不代表共享 49 权重能实现。浮点 LP 状态也不是原始 Actor 可实现性证明。实际 producer 验证、有限拟合目标的精确最优性 gap、完整收益分布与 pooled CVaR 是不同证据。

LP 和固定配置 Adam 共享参数域和目标，但不是 compute-matched。当前 OOD 是相对原 E6 训练域；本轮开发包含 32 个该域的世界，不是编辑器的零样本迁移。物理算力价格未绑定，研究风险效用不冒充生产 NDU。没有自动部署或 production model 改动。
