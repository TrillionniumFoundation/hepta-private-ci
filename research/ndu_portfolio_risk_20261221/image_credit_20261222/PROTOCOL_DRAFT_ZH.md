# 正确文本条件展开：SOURCE ONLY 资格草案

本稿列出执行前资格问题；完成具体源码、输入与预算的冻结和静态审阅后推进执行，不修改已完成九 fit 的任何来源或结果。
先实现独立新模块；不得更改当前 rollout、score、critic 或两份旧 science freeze。

## 第一阶段：有限核身份

1. 在固定有限分类核上独立枚举原 \(g\) 与费用残差加条件质量增量，保留完整 prefix score、token score、actor score、pathwise 和 critic 项。
2. 包含 \(\gamma=0\) 的 Fraction 解析例：真均值1/16、方差31/256、错误 indicator 替换19/64。
3. 用小格点的直接逐 cell 分类，独立核对实际中点质量 \(q\)，覆盖正概率无格点、CDF边界等于中点、零概率非法动作。不得把此项称实际Q=2^52所有模型状态覆盖。
4. 明确 p-target 与 q-preserved-integrand 两种 profile；后者权重detach，score仍来自原p。未证明全支持覆盖前不加IS成功宣称。
5. 若精确有限核只覆盖线性效用，必须另列 OCE nonlinear 资格；不能借 Fraction 结果声称 exp 数值实现已通过。

## 第二阶段：固定模型执行前资格（待实现后定量冻结）

候选输入限既有512训练行；建议使用已诊断第一两条TI错误见证所对应的两个输入，并固定初始和600步8207_lhs_zero检查点。此选择用于机制诊断，不是holdout，不用于挑选最优checkpoint。
计划在两个checkpoint×两输入×β0/1/5共12个固定状态/风险组合上：
- 旧完整320叶参照与独立条件展开实例分别构图；不共享有梯度的中间张量。
- 所有18模型张量及4critic张量逐项核对，保留实际最大误差和原误差阈值依据；初次失败停机不改阈值。
- 两个grad profile分别核对；critic保持原部分梯度约定，不从model图借错误导数。
- 确认 TI image 后无随机核，I/IT完整链未替换；正确token actor用完整confidence/真实费用，强制STOP无额外score。
- 如果使用image共享缓存，先比较不共享与共享的完整梯度及实际Work计数。
- 校验original selected RNG不被counterfactual前向消耗、原路径/预算不变；target只在路径抽样完成后进入学习估计。
- 所有合法概率underflow、CDF支持消失、非有限输入/指数/梯度显式失败并保留，不floor或改变目标。

此处264张量对照只是12×22的计划数；强制路径总数、具体容差、输出成员和运行上界须在实际候选写完后由源码静态推导并正式冻结。当前不宣称已经实现或执行。

## 第三阶段：成本与信用是否真正改善

先在上述冻结参数点做保存完整梯度矩/条件矩的有界比较；不新增训练seed。
主问题是 image-refiner 块是否确有更低方差，以及这一降低能否覆盖新增actor/image/CDF/反向开销。
分别保存每输入的均值偏差、image块方差、全模型trace、费用残差相关性、实际forward MAC、forward/backward/完整loop wall。
IID与LHS分列；不由单lane条件方差界推整批LHS结论。
报告 \(\mathrm{Var}\times E[\text{cost}]\) 与实际有限窗口wall，不以相同步数冒充相同计算量。
所有非零漂移、方差或cost变差、正确分支概率过小以及零image导数都保留。
后继fit完成独立预注册、具体源码冻结与静态审阅后推进，无需用户重复授权；当前实际完成范围仍不含新训练或云科学执行。
