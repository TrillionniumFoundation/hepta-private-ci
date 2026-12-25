# Selected-path 联合训练：协议候选，尚不执行

本稿固定下一项候选的科学预算与比较口径，不构成运行许可。没有新模型源码、权重读取、训练、validation 或 test 访问。实现、完整输入身份、实际资源和工具链仍须另行冻结并预先发布，资格真实通过后才可进入一次正式训练。

## 固定比较与预算

| 新 arm | 每输入轨迹 | 更新目标 | baseline |
|---|---|---|---|
| `path_zero` | 2 条独立 π | 随机期望 Jπ | 0 |
| `path_loo` | 2 条独立 π | 同一 Jπ | 另一副本 F |
| `event_bound_loo` | 2 条独立 π | `Jπ−1.04208·TV(Pπ,Pg)` | 另一副本 `F+D I_A` |

π 指随机 actor，token 也随机；greedy g 只固定 actor 为同一 masked softmax 概率的首个最大项。事件 I_A 检查每次真实 actor 决策，包括显式 STOP，不为强制 STOP 添事件。没有第三条 g 训练轨迹；`E_g W` 形式仅进入资格交叉检查。若以后比较 2π+1g 的训练方法，必须先另写固定消融与新增预算，不能在看到结果后悄悄追加。

三 seed 为 1103/2207/3301，每 seed 三个新 arm，各 600 步、每步 64 条有放回训练输入，总计 **9 fits、5,400 次更新、691,200 条 π 训练轨迹**（仅全部完成时达到）。同初始 generator 与已保存 preconditioned confidence actor，mean/scale 冻结，所有 16 个 θ 张量及 alpha/beta 均更新。已闭合的完整树 joint、已训练 static_T 和初始策略保留为固定参照，不重跑旧训练，也不选择最有利 seed。

批次严格复用 `default_rng(seed+1200000).integers(1078,size=(600,64))`。Adam 新建状态，theta lr=1e−4、phi lr=1e−3、betas=(0.9,0.999)、eps=1e−8、weight_decay=0；不加学习率调度、早停、梯度裁剪、CE、熵奖励或温度调参。9 个 fit 顺序固定为 seed 外层、上表 arm 内层。非有限损失/梯度/参数或记录异常，保留首次失败与已闭合结果，停止其余 fit，不自动重试。

公共硬预算固定 18,000，actor 每次 288 Linear MAC；STOP/T/TI/I/IT 分别为 6,080/9,568/14,496/11,296/14,496。目标费用5e−6，静态 T 8,992。此候选没有多预算外推、虚拟坐标、HIA 或量化部署变更。

## 随机流与图语义

每 fit 两个独立 CPU Torch Generator，初始 seed 分别为 `seed+2100000` 与 `seed+12100000`；三个 arm 使用相同初始流 recipe，但各自独立实例，不共享可变 Generator。实际轨迹选择不同后，流消耗可能不同，不能宣称所有 arm 后续 draw 逐项相同。资格 g 流另用 `seed+22100000`。固定 seed 是复现合同，不是概率论条件独立性的证明；理论仍以前述条件独立抽样为前提。

categorical 采样只决定离散索引；log-prob 从 live 计算图取得，actor feature 保留全部 θ 链。baseline 系数停止梯度，第一项 F 不停止。sampler 的概率、稳定 log-prob 和 greedy 首项 argmax 的实际 F64 语义在源码中统一并资格核对；不能将 raw-logit argmax 默认等同于概率 argmax，也不能把非法动作 `log(0)` 与零权重相乘制造 NaN。

每步记录两个 RNG 的前后状态、批次索引、实际 token/action/route、两条 F/I_A、score/direct 组成、更新前后身份和失败快照。用于 actor 的状态只包含当前生成公开信息；目标图和标签只进入终端回报及训练控制变量。

## 执行前资格

固定旧完整树 source/input/checkpoint 身份；原训练前两行 ID 1059/205，3 seeds，1,920 个 forced π 历史。全部18参数张量的均值 surrogate 梯度与旧树精确梯度比较，枚举权重必须 detach。分别检查 actor θ 状态链、token score、F direct、mask/STOP 与费用。

用实际 Torch 双副本代码重现已证明的 baseline/LOO 标量反例。对事件目标，完整树 `Σ_{A_g}pπ`、π 的 `I_A Sπ` 和 greedy 的 `∇W+W S_g` 三种导数交叉核对。记录 confidence 与 greedy 的全部有限状态排序；有平局或差分跨界时保留失败，不把非光滑差分当普通导数证明。随机 sampler 还需真实状态重放及 selected-only Linear 观察。

数值容差采用 DESIGN 第4节的固定值，资格无优化器更新；第一次失败保留原件，不按结果放宽。资格 owned-process 等待上限候选为 900 秒，正式9-fit训练上限候选为7,200秒，均不被宣称所有I/O的绝对上限；进程所有权、收尾和真实退出由后继外层源码明确并先审阅。

## 成本与评分

拟保持与旧参考一致的 float64 CPU PyTorch 数学实现（旧资格工具链为 Python3.14.4、NumPy2.3.5、Torch2.14.0+cpu、2 intra-op/1 inter-op线程），但当前没有为本候选核实任何新运行资源。执行前优先检查 HeptaRuntime 的 Colab/Kaggle 可用性，记录实际工具链和资源；来源不满足时先解决身份与数值资格，不能假称现成环境可运行。此阶段不创建云任务。

实际训练 forward Linear 工作按真实 active-row batch 计数；单条推理账本另计。保留 backward 次数、CPU/墙钟、峰值内存、初始化/初末评分/写盘阶段，未测得 backward MAC 就明确缺项。同为两条路径、同600步，因路线和图不同仍不等于同算力。

每 seed 的初始全训练诊断只做一次供三个 arm 引用；每个完成 fit 的最终训练诊断一次，完整报告 stochastic/greedy、TV、lower、收益与路线。采样 surrogate 数值不是实际 utility，下界的随机估计不是置信下界。所有训练组保留，不根据结果选 checkpoint 或切换部署模式。

后续 validation 导出/评分另立冻结协议，必须保留全部9个final、初始、旧 exact joint 和 static_T 的 stochastic/greedy/实际路径，并按同 input ID 配对；本候选不执行这些评估。不将训练提升或 lower 上升写成验证 greedy 提升；要基于界声称改进须新 lower 超过旧 upper，并限定输入分布与同时区间条件。
