# 条件信用实现 A 组接口

本组为两个新增 Python 模块，旧 rollout/score/OCE/输入/检查点字节不改。仅 AST 和字节检查，尚未模型执行。

- `draw_batch(model, inputs, samples, generator, scheme)` 完成全部旧 selected 路径才返回；接口无 target/label。保存共享 draft、各路径、真实 Work、语义格点和前后 RNG。支持原 multinomial、iid_grid、lhs_grid。
- `credit_losses(model, batch, target, label, critic, profile, risk_aversion)` 才读取训练目标；每个 batch 只能消费一次。独立 critic 不共享模型参数，返回两组部分梯度的 loss。原样本成本与新增条件计算分列。
- A2 额外返回既有 `model_surrogate`/`critic_surrogate` 两个 `[N,K]` live 视图，供资格按完整轨迹质量加权；原 loss 仍为负均值，不改变训练梯度或计算路径。
- `correct_suffix` 只展开实际 root=T 前缀中的正确 token，以及其真实 STOP/I 两个后继。actor 使用正确 token、原 live text 分布/encoder/image、真实 used/paid-budget；TI image 后无第三次 actor。
- `ideal_p` 使用原 p 的后续积分权重，并用原 p 的 score 实现全部权重导数；前缀及费用残差若实际按有限格点采样，仍有旧离散化差异，不称实际程序对理想目标严格无偏。
- `midpoint_q_integrand` 从与旧 quantile_choose 相同的已舍入归一 CDF，按 binary64 整数比求精确中点 cell 数。它把原 p-score 梯度被积项条件化，所有 q 权重 detach，不把 q 当可微目标律。
- 精确均值恒等式以同一数学条件核/载荷函数为前提；反事实 batch/GEMM 的 F64 舍入只由本次固定容差资格支持，不能称程序任意 batch 的字面均值精确保持。
- `p>0,q=0` 如实返回 `positive_p_zero_q`；正 p 的 CDF 浮点区间消失则失败。非法值/指数溢出/非有限值失败，无 floor、裁剪或静默改目标。
- model 部分是费用基准原路径加正确文本质量增量的完整 direct+score；critic 部分保持原固定模型/回报/概率的约定。未同时保留被替换的采样质量增量，没有额外 LOO。
- 每条 T 前缀新增 actor 288 MAC 和 image_refiner 4,928 MAC，总 5,216；本版不做跨 lane 图像缓存。原 selected 图继续真实执行；CDF、标量函数、记录和 backward wall 另外计时，backward MAC 未知。
- 资格可独立用 `draft`/`rollout(mode='forced')` 组装同形 batch，调用本实现；使用不同实例构造 full-law 参照，不混接参数图。资格将分别核 P 目标与 Q 被积项，不把 CE 梯度替代当前未最优 critic 的 OCE 部分梯度。

固定数学依据为 THEORY_ZH.md 修订 2。以上两个模块不会从文件读取检查点或训练/验证数据，也不会在 import 时生成案例或运行模型。后续资格/训练通过独立入口、预注册范围和完整冻结接入。

V2 仅修资格中的离散参考测度：完整公开 prefix 固定首行条件核，形成声明的共享 prefix 有限参考树；原 rollout、credit_losses、p-score、损失视图与数值阈值不改。该树不是任意 batch 程序的逐位 Q law；所有重复 p/logp/CDF 位差与原叶质量残差另存，详见资格协议。
