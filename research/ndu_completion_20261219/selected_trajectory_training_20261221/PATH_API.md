# A组：路径、评分、surrogate 和强制历史接口

本组只有三个 Python 候选和本说明，没有 import、Torch/Core 构造、数组读取、资格或训练执行。原 DESIGN/PROTOCOL 字节不变。资格、训练、冻结输入与真实退出 harness 在后续组完成；不能单凭本组启动训练。

`path_math.Work(model)` 接受固定旧 `JointLowCost` 的参数容器和线性原语，不调用其 `tree/objective`。`draft(model,x,work)` 对同一个 selected 模型生成一次 live encoder/draft 图，供两个副本共享。`rollout(...,mode='sample',generator=g)` 只运行实际所选 refiner；`mode='greedy'` 只固定 actor，token 仍用 g 抽样。每条路径无 target 参数，`score` 在完整路径返回后才接收训练 target/label。

`estimators.streams(seed)` 新建两份不同 Generator，seed 为协议所列 2,100,000 / 12,100,000 offset。`sample_pair` 要求两个对象和当前状态都不同，顺序调用同一模型的两个路径，不修改共享 float 张量。它不会把这种构造称为伪随机流统计独立性的证明。旧树梯度参照必须用**另一个参数实例与另一个图**，不能共享有梯度的中间张量。

`forced_menu(input_count)` 给出每输入 STOP/T/TI/I/IT 的 10/100/100/10/100 个历史及列元数据；输入需按同一顺序 repeat_interleave(320)。forced 字段是 `initial[N]`、`actions[N,2]`、`text[N]`，全部 CPU int64；未使用字段必须为 −1。`rollout(...,mode='forced',forced=...,generator=None)` 不抽样，也不改变合法菜单。强制非法动作或遗漏/多余字段均失败。

输出 `pi_logp` 包括全部实际 token 与 actor 的 live log-prob，`token_logp` 单独保留生成 score；`actor_probability_product` 是实际 actor 概率乘积，仅在匹配 greedy 的历史上作 W。`agrees_with_greedy` 检查每次真实 actor 决策，包括显式 STOP；强制 STOP 没有额外因子。路径保留决策公共状态、实际 categorical 调用顺序、前后 RNG、confidence 与 greedy 的已访问间距。

`path_surrogate` 保留 F direct，并只 detach score 系数。`objective` 实现三个 arm，给 Adam 的 `loss` 为负的平均 ascent surrogate；`sampled_utility` 与 `sampled_objective` 分开，后者也不是统计置信下界。`overlap_surrogate` 只供资格：按 greedy-compatible 历史的 detached token mass 加权，包含 live W 与 `sg(W)*token_logp`。

## 数值语义

唯一 canonical 分布为 `logp=log_softmax(masked_logits)`、`p=exp(logp)`；sampler、confidence、概率 argmax 和事件均使用这个 p，选中 log-prob 从 live logp 直接 gather。非法项 p=0/logp=−∞ 不参与被选 score。合法项 p=0、任何非有限值、完整路径概率下溢、概率不归一化都显式抛出 `PathFailure` 并保存相关张量证据；不 floor、裁剪或删掉合法动作。

旧树使用 softmax，因此 p 与旧概率只按预先固定 F64 容差比较。Torch multinomial 把有限 p 当权重，实际抽样可有再归一化的舍入差。资格必须分别保存 exp(log_softmax) 与旧 softmax 的概率/目标/梯度差和实际抽样重放，不能宣称逐位相同，或把实数解析梯度等式说成字面 F64 sampler 的无误差恒等式。

当前路径仅记录所访问的 confidence/greedy 间距，不据此证明所有未访问状态有严格排序；资格需检查完整支持，平局或跨 argmax 边界不能援用局部可微公式。`L` 上升也不保证 greedy 收益上升；H 值估计的方差关系不推成联合梯度方差关系。

## 两种成本

每条部署 ledger 从 5,792 开始，按真实动作收费，含每次288 actor和下一次STOP的预算预留；TI/IT结束不增加虚构actor。`Work.calls/attempts` 是实际训练调用，shared draft只计一次，路径账本各计一次，因此 pair 的实际 forward MAC 等于两条账本总和减去 `N×5792`。两种数字单独保存。backward、标准化、非线性、采样、检查、内存和日志不由Linear MAC覆盖；后继 harness 必须记录实际时间与反向工作，不宣称更新数等于算力。
