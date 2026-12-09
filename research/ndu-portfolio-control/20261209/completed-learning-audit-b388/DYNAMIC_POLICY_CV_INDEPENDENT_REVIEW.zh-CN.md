# 动态 actor 与随机停止 CV 的独立数学审阅

审阅源为 `/workspace/scratch/b388dab2e1a1/ndu-dynamic-policy-cv` 的 `objective.py`、`PROOF.zh-CN.md`、`path.py`、`PROTOCOL.json`、资格关键接线，以及冻结父源 `model_v3.features/action_mask`、CV 的 `build`。本文件位于新执行源 seal 之外。该审阅计 0 新神经路径、0 新梯度向量、0 optimizer updates，不替代将来的实际资格。

## 接线结论

- proper joint 的粒子系数 c_i 正确对应 PP 的两个端点及 PQ 的本粒子项。父 loss 已有 core、媒体和显式终端文字导数；新增 raw 仅需 c_i D log pi_i。不能把实际抽到的适应动作视作外生常量。
- 原 Gaussian CV 的 fixed/transport correction 在完整前缀和其 transport Jacobian 条件下均值为零。它不产生额外的同路径 proxy actor 修正。`objective.py` 的 CV actor 系数为 c_i-b_i，b_i 来自其它三个完整路径且 detach，和原 core baseline 的扩展相容。
- 若从 actor 系数扣掉本路径 proxy，会少掉一般非零的 E[C_i D log pi_i]；当前实现没有这个错误。文字多项式显式导数、Gaussian proxy fixed 的导数和 PP 双端路径仍保留。
- 实际 path 的 actor 输入使用 live realized state；`features` 不 detach 生成器状态。选择概率使用全部合法动作的 masked log-softmax；随机 STOP 的 log probability 在停止前已加入。强制 STOP 是概率 1，不调用 actor 或 policy RNG。
- 原 action mask 读取预算、已发生离散步骤、verification freshness 和 horizon。沿固定离散历史不随连续参数改变，故该限定域没有被遗漏的连续支持集边界。未来若添加 learned threshold 或依赖生成内容的硬 mask，须另证。
- VERIFY 的反馈是已可见公开输入与当前 decoder mean 的确定性比较，不是隐藏 Q 或未来采样媒体。反馈梯度保持 live；全部目标读取在四条完整交付之后。终端文字才抽样，因此当前 terminal text integration 没有删掉曾影响后续动作的 token。
- 可选 service 成本项使用 C_i/4 乘完整 actor+core score；C 在 emission 前由实际路线收费确定，故不需 Gaussian media score。其 baseline 是其它完整路线成本的均值除以 4，当前 qualification 仍固定 lambda=0。

## 数学条件与结论范围

actor/core 每项 score 的均值零需条件于动作或事件抽样前的信息与 transport Jacobian；随机停止有有限 horizon。不同完整学生路径在给定输入、参数后必须独立，终端 baseline 不是 actor 可以读取的跨粒子信息。

公式要求首阶微分与积分交换；协方差比较还需平方可积。新接线没有证明有限 PRNG、浮点概率和 numerical rejection 下的完整舍入程序无偏，也没有证明有限资格通过意味着生成器在所有创新上均有定义。保持拒绝和失败原件、固定分母、无重采样十分必要，不能以成功子集推导总体概率结论。

所有公式的目标仍为完整 joint proper risk，未冒充 harmonic recursive NDU。若进一步使用正 running-income NDU，需要逐层条件 continuation 及相应梯度对象；目前 3×shared 终端样本不能独自识别它。

就本次只读范围，没有发现阻止固定参数、零训练资格的新增公式或接口问题。真正的 296 条路径、145 个完整 autograd、完整费用/STOP/VERIFY 与强固定族比较尚须按封存协议分别执行、审计；本审阅没有报告这些工作已完成。

## 封存前父接口修复复核

作者在未封存、未执行神经资格时发现原 `loss.build_forms` 严格只收六个 factor 字段；新 path 的 actor/prefix 扩展需要显式投影。首轮本审阅侧重数学，没有发现这一父 guard 接口问题，不能把首轮审阅当作端到端调用通过。

随后独立核读的新 `objective.parent_factors` 先严格要求原六字段加 actor_score/prefix_score，再仅投影原六字段供 unchanged parent loss 与 CV；`qualify.py` 和 `build_dynamic` 均已使用该 helper。actor score 仍在外层显式补回，kernel_score 原义没有改变，父 guard 没有放宽。该修复保持上述数学结论；其运行适配仍由随后完整资格检验。

作者随后声明的最终源 seal 为 `ddfa227477c5e7bb1e726c174df82beb786297c7389a7568c4f1adfd2cb59bf3`（11 文件），protocol 为 `ff328002099eccb0484c9801c71bb12954182699d4a8fa5c3ab0768676f3a59f`。此处记录交接身份，不把作者封存消息等同于本审阅者重跑全部源或神经资格。
