# 对 Hepta 权重编程的可迁移部分：源码审阅结论

本文件依据两个固定官方源码闭包，属于方法边界分析；已完成的 SCAN 与 R1 实测分别见 README 和原结果。本文件不增加模型调用，也不将官方示例收益解释为 HeptaTrader 交易收益。

## WeightCode：把语义结构变成可审计的稀疏程序

固定 SCAN 程序的优势来自明确的 token、输入 embedding、输出 readout 与模型前向接口。它把目标规则定位到 jump 输入行、I_JUMP 输出行及一个 bias，实际期望改变 257 个标量。保留程序先进行大量前向探测，再提交稀疏参数编辑；官方复现要求子模型参数的完整内容身份与原记录一致。模型架构、forward 和测试划分没有更换。

因此，本次复现可检验“这个已发现、已选择的固定参数程序能否在封存模型上重建同一结果”。它不能单独检验 GPT 是否能从任意权重自动找到最优程序，也不能把历史发现阶段的语言模型调用、51 个 cell、验证查询和 1,860 秒记录成本视为零。原程序还利用了已知语法生成器，不能把被固定测试集称作本次的新独立分布。

对 Hepta 的直接用途是强化已经存在的 typed edit contract：把 tensor 名、row/column 语义、可写集合、预期旧字、数值有限性、目标函数和 rollback 全部绑定。若 state/Belief/Continuation Q 没有相应的可观察特征与语义支持，单凭参数形状不能恢复语义。一个接口定位正确，也不推出 NDU 端到端质量提升；我们已经保存的 LS159 负面结果说明两者必须分开验收。

## WeightLoop：固定反馈下的候选程序与有限差分

官方合成示例暴露 128 维 preactivation、输出权重和 hidden bias。有限菜单分别尝试输出层和多层修改，使用相同 feedback folds 选择候选。多层分支以 32 个随机正交方向构造有限差分敏感度，然后 ridge solve；输出分支也通过明确的局部线性特征求解。全部选择完成后，才对 150 个 query 评分并把参数保存、重载到同一 forward。

这套机制可迁移的是：候选只能消费规定的反馈包；模型坐标和半径固定；选择不读取 query outcomes；最终执行与验证必须消费真实存储参数。但它不支持把“没有 autograd”一概改写为“完全不利用梯度信息”。有限差分是函数敏感度估计，有真实的额外前向成本；历史原生任务的同信息 Adam 比较也不能由这个单一合成 demo 替代。

## 对本轮 Hepta 六组件的操作性含义

| 组件 | 可借鉴的程序结构 | 仍需本任务自身证明或实验的条件 |
|---|---|---|
| 状态表示 | 固定 encoder 输出的行/列与可写坐标绑定 | 表示是否遗漏决策所需信息；简单 readout 编辑能否表达目标 |
| First-Passage / Reset | 显式数值接口、输入域和边界拒绝 | 解析算子与调用参数的真实一致性、舍入与 first-passage 传播误差 |
| Call / Put 双通道 | 分别声明通道语义与最终 decoder | 两通道约束、合法动作与终端 decoder 是否保持同一合同 |
| Belief | 固定可观察反馈，不给算法额外 oracle | teacher/训练/选择/测试能访问的信息是否相同，law 身份是否泄漏 |
| Continuation Q | 同坐标局部线性或稀疏程序 | 局部拟合误差与实际策略收益的关系，decoder 的不可表示误差 |
| NDU 价值控制 | 候选选择、拒绝和完整参数恢复 | 原 law 下 mean、真实 CVaR、calls 及全局质量门，不能仅验拟合损失 |

这些条件中的部分工程原语已在本轮独立资格中实现，部分模型质量门仍是开放问题。本文件不增加任何 Hepta 模型、DP、PMF 或训练调用，也不变更原已封存负面结论。

## 固定来源

- WeightCode / Weight-Intelligence：`Gen-Verse/Weight-Intelligence@1f44b6601aeb2d0ec9925ca657f2b51bed5e1c0b`，`weightcode/examples/scan.py`、`weightcode/examples/replay.py`、`weightcode/sandbox/program.py`，以及 HF revision `4c27541829737b8a4c438634d12792043409706d` 的 `centroid_meanrow_floor.py`。
- WeightLoop：`limengran98/WeightLoop@cbd76b57e6ecfc0be0fda3c797146cb06e82f7be`，`examples/feedback_demo.py`、`weightloop/functional.py`、`weightloop/selection.py`、`scripts/reproduce_tables.py`。
- 本会话既有 LS159 结果保持独立；此处仅引用其已保存结论，不重新计算或合并样本。
