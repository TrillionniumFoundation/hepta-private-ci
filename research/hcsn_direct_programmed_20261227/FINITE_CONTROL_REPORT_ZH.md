# 直接编程的 HCSN 有限信念与控制算子

日期：2026-12-27。代码：[finite_control.py](../../tools/hcsn/direct_programmed_stem_20261227/finite_control.py)。可重跑独立核对：[qualify_finite_control.py](qualify_finite_control.py)。实际结果：[QUALIFICATION.json](finite_control_qualification/QUALIFICATION.json)。另一个 agent 的源码和数值审查：[FINITE_CONTROL_INDEPENDENT_REVIEW.md](FINITE_CONTROL_INDEPENDENT_REVIEW.md)。

## 1. 已实现的具体能力

本交付把明确给定的两状态续发/复位过程、两个动作、两个观测及奖励规则，编译成实际数值参数表。Predictor、BELIEF、Value、Decision、Planner 都有可执行语义。构造只使用 CPU 数值计算，没有训练数据、随机初始化、拟合、梯度、优化器或 GPU。

这是一套独立的小型已知模型算子，尚未写入 0.1B、0.5B、1B 稠密主体。它补足“只能保证静态仿射规则”之外的一项具体能力：维护历史相关的信念，并根据未来观测分支规划动作。它不证明通用 foundation 能力或规模优势。

| 角色 | 输入与实际运算 | 输出 |
|---|---|---|
| Predictor | 当前信念、已知动作；计算 $bT_a$ | 动作结束时的状态概率 |
| BELIEF | 当前信念、动作和观测；进行转移后的 Bayes 更新 | 后验信念及该观测的似然 |
| Value | 当前信念、决策步数；计算全部策略向量的 $b\alpha$ | 最大期望折扣 utility |
| Decision | 与 Value 相同；按固定顺序取最大值 | 已知动作集合内的一个建议 |
| Planner | 选中同一条策略向量的树索引 | 按 quiet/active 观测分叉的完整动作树 |

所有输出为建议，effect_authority=none。代码没有执行外部动作、调用 CellOwner 或改变运行中系统的入口。合法动作固定为 hold、emit，并在每个子树节点都成立；这里没有动态合法动作掩码或生产权限判定。

## 2. 人工明确给定的世界模型

状态按 not_ready、ready 排列，概率采用行向量。动作期间的生成元是：

$$
Q_a=
\begin{pmatrix}
-\alpha_a & \alpha_a\\
\lambda_a & -\lambda_a
\end{pmatrix},
\qquad T_a=\exp(Q_a\Delta t_a).
$$

ready 状态以 hit 速率 $\lambda_a$ 返回 not_ready。这是反复续发并复位的过程，不是“第一次命中后吸收”的过程。Predictor 输出的是端点状态概率，不是首次命中概率或事件数量。转移构造使用同目录 phase_primitives.py 的 renewal 语义；独立核对采用 SciPy 的矩阵指数，不复用该闭式公式。

| 动作 | 恢复率 $\alpha_a$ | hit 率 $\lambda_a$ | 时长 $\Delta t_a$ | 基础成本 |
|---|---:|---:|---:|---:|
| hold | 0.5 | 0.1 | 0.4 | 0.02 |
| emit | 0.5 | 1.0 | 0.8 | 0.35 |

速率单位为 inverse_internal_time；时长单位为 internal_time。没有把内部时长宣称为物理秒。观测按 quiet、active 排列，两行动作共用以下已知发射矩阵：

$$
E=
\begin{pmatrix}
0.85 & 0.15\\
0.20 & 0.80
\end{pmatrix}.
$$

人工声明的即时 gross utility 按动作、当前状态排列为：

$$
G=
\begin{pmatrix}
0.02 & 0.35\\
0 & 1.25
\end{pmatrix},
\qquad
R_{a,s}=G_{a,s}-c_a,
\qquad
R=
\begin{pmatrix}
0 & 0.33\\
-0.35 & 0.90
\end{pmatrix}.
$$

这组 utility 是用于可复现资格检验的已知合成目标，不是从真实任务测得的奖励，不是续发事件计数，也不是已经实现的通用 NDU。

时间顺序为：在决策前状态 $s$ 计入 $R_{a,s}$，运行动作时长，转移到 $s'$，从 $s'$ 发出观测，然后继续决策。连续时间折扣率为 $\rho=0.1$，每个动作的后续折扣为 $d_a=\exp(-\rho\Delta t_a)$：

| 动作 | 基础后续折扣 |
|---|---:|
| hold | 0.9607894391523232 |
| emit | 0.9231163463866358 |

时域 H 统计决策次数。由于动作时长不同，这是有限动作步数的半马尔可夫规划，不是固定墙钟时间预算的求解器。

## 3. 数值表如何直接编译

定义观测分支算子：

$$
M_{a,o}=T_a\operatorname{diag}(E_{:,o}).
$$

给定当前信念 $b$，观测似然为 $p_o=bM_{a,o}\mathbf{1}$。当 $p_o>0$：

$$
b'_o=\frac{bM_{a,o}}{p_o}.
$$

明确请求一个零似然观测的后验会抛出 ValueError，不会制造“后验证据”。在期望值枚举中，这个分支的贡献恰为零，可以跳过而不定义后验。

终止向量为 $\alpha_0=(0,0)$。每个动作和每一对观测后续树生成一条向量：

$$
\alpha^{(h)}_{a,i,j}
=R_a+d_a\left(M_{a,0}\alpha^{(h-1)}_i+
M_{a,1}\alpha^{(h-1)}_j\right).
$$

这些向量不是随机参数，也不是优化器找到的近似值，而是已知矩阵和规则的直接数值展开。给定信念的值与动作来自：

$$
V_h(b)=\max_k b\alpha^{(h)}_k.
$$

**为什么枚举完整。** 零步只有终止树。若前一层已包含所有 $h-1$ 步树，则任意 $h$ 步确定性策略都由一个根动作及两个观测后的子树组成；编译器对这三项取完整笛卡尔积。由归纳，每条策略树均被保留。随机混合策略的期望是这些确定性策略值的凸组合，不能超过最大项。对固定树，Bayes 递推中 $p_ob'_o\alpha=bM_{a,o}\alpha$，所以向量表示与逐分支计算相等。

策略数满足 $N_0=1,\;N_h=2N_{h-1}^2$：

| 决策步数 | 完整策略树数 |
|---:|---:|
| 0 | 1 |
| 1 | 2 |
| 2 | 8 |
| 3 | 128 |
| 4 | 32,768 |

代码不进行数值剪枝。顺序固定为根动作、quiet 子树索引、active 子树索引；精确浮点并列时选第一个最大值。近并列没有被重新定义为数学相等。H>4 明确拒绝；仅 H=5 就有 2,147,483,648 条树，因此不能把这个方法直接宣称为长时域可扩展规划。

默认实际保存 H=3。每代包含 **317 个 float64 标量、417 个 int32 标量**：其中 278 个浮点数是各层 alpha 表，39 个是原始或派生模型表；整数是动作和子树索引。它们来自 **17 个字面量标量槽位**。概率行和约束及重复参数使独立自由度更少；317 个数不等于 317 条独立知识。每代 parameters.npz 为 9,698 字节。

## 4. 三个可恢复的实际参数代

| 代 | 成本 $c$ | 折扣率 $\rho$ | 参数文件 |
|---|---|---:|---|
| base | [0.02, 0.35] | 0.10 | [parameters.npz](finite_control_qualification/base/parameters.npz) |
| cost_edit | [0.02, 0.50] | 0.10 | [parameters.npz](finite_control_qualification/cost_edit/parameters.npz) |
| discount_edit | [0.02, 0.50] | 0.35 | [parameters.npz](finite_control_qualification/discount_edit/parameters.npz) |

各目录的 manifest.json 保存张量形状、dtype、逐张量内容摘要、父代身份、单位、合法动作、源码摘要和构造方式。编辑保留父代，重新物化目标相关的数值表。

**成本编辑。** emit 的每次决策成本增加 0.15，即直接修改 reward 表对应的一行，再解析展开整个树。对同一条固定策略树 $\pi$：

$$
\alpha'_\pi(s)-\alpha_\pi(s)
=-0.15\,\mathbb{E}_{s,\pi}
\left[\sum_{k=0}^{H-1}
\exp\!\left(-\rho\sum_{j<k}\Delta t_{a_j}\right)
\mathbf{1}\{a_k=\mathrm{emit}\}\right].
$$

右侧统计折扣后的 emit 决策次数，不是 renewal hit 次数。独立程序对 H=3 全部 128 条树、两个初始状态核对这条恒等式，最大误差为 **4.0939474033052647e-16**。成本变化后最大值包络可以切换策略；它不是所有策略共享的一条固定梯度。

具体例子：ready 概率为 0.9 时，base 的 H=3 根动作是 emit，cost_edit 切换为 hold。对应值分别为 1.3652792621190022 和 1.1683520798516107；这两个数来自不同目标，不能用大小判断外部任务“改善”。

**折扣编辑。** 在 cost_edit 上令 $\rho=0.35$，直接写入两个新的 $d_a$ 并重新展开：hold 为 0.8693582353988059，emit 为 0.7557837414557255。没有拟合步骤。

三代的 rates、duration、generator、transition、emission、gross_utility **逐字节相同**；目标相关 cost、discount、reward、alpha 按定义改变。保存后重新读取三代均得到相同数值摘要；读取 base 可以恢复所有数值字节。

加载器同时验证固定状态/动作/观测/单位/并列语义/源码摘要，并从保存的字面量重新编译，对照全部派生数组和索引。故加载包含 CPU 重编译成本，不是零成本反序列化。它校验功能一致性，不赋予执行权限。

## 5. 独立资格检验结果

独立脚本用 SciPy matrix exponential 重建转移，用标量 Bayes/Bellman 递归枚举动作和观测，不用编译器的 alpha backup 作为参考值。46 个信念包括完整边界、规则网格和额外非网格点；它们是测试输入，没有参与拟合。

| 检查 | 实际结果 |
|---|---:|
| 三代 H=0..3，加 base H=4 的价值比较 | 598 次 |
| 最大价值绝对误差 | 4.440892098500626e-16 |
| 根动作有明确间隔的比较 | 460 次，全部一致 |
| 近并列记录 | 0 |
| 转移表对独立矩阵指数的最大误差 | 5.551115123125783e-17 |
| H=3 全部树的两个初始状态值最大误差 | 4.440892098500626e-16 |
| 成本编辑的解析占用量恒等式最大误差 | 4.0939474033052647e-16 |
| H=4 完整动作/子树组合 | 32,768 条，无重复或缺失组合 |
| 保护组字节、三代读取、base 恢复 | 全部一致 |
| 零似然观测、未知动作/观测、非法信念、负成本/折扣率、H>4 | 按定义拒绝 |
| 有限字面量导致派生 utility 溢出 | 拒绝，不返回无限 Value |
| 重新标注动作的 manifest | 拒绝 |
| 即使重写内容摘要，仍越界的子树索引 | 拒绝 |

运行环境记录在 JSON 中：Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0。本次源码 SHA-256 为 7aa8df10b5d02e11ca03069d5fab681f5206a9f7025061c691ca92cd9c6ba6c2。独立审阅 agent 另外执行了自己的递归对照和读取/边界检查，审查的是同一源码摘要。

## 6. 状态记忆是否真的影响决策

从信念 [0.5,0.5] 出发，均连续执行三次 hold，只改变观测历史。然后比较接下来 H=3 的控制。基线保留完全相同的已知转移、utility、折扣和有限规划器，但每次选择动作时丢弃历史与先前动作，只用固定先验 [0.5,0.5] 和最新观测构造一个代理信念。它是一项刻意限制记忆的对照，不是最强可用基线。

| 三次观测 | 实际后验 ready | 完整信念动作 | 仅最新观测动作 | 完整期望 utility | 基线期望 utility |
|---|---:|---|---|---:|---:|
| quiet, quiet, active | 0.6655105399138791 | hold | emit | 1.0571374964739169 | 0.9954228522354992 |
| quiet, active, active | 0.9473205292091819 | emit | emit | 1.4399171628616092 | 1.4399171628616090 |

两种历史的最新观测都是 active，但最优动作不同。第一例记忆受限基线的损失为 **0.06171464423841766 utility**；第二例在浮点误差内相同。这说明在所声明的合成模型内，状态历史确实参与了控制，并能影响价值。完整算子与独立精确有限模型求解器相符，**没有超过后者的优势**；这里也没有把收益归因于稠密大模型的参数规模。

## 7. 重现与使用

从仓库根目录运行，输出目录必须不存在：

    python research/hcsn_direct_programmed_20261227/qualify_finite_control.py \
      --output /absolute/new-finite-control-output

该命令构造三代真实参数表，执行独立枚举与边界检查，然后保存 QUALIFICATION.json。它不访问 GPU，也不启动训练。

Python 可通过仓库 namespace 导入有限算子：

    from tools.hcsn.direct_programmed_stem_20261227 import finite_control as fc
    seed = fc.make_seed(horizon=3)
    belief = fc.Belief(not_ready=0.5, ready=0.5)
    posterior, probability = fc.update_belief(seed, belief, "hold", "active")
    advisory = fc.decide(seed, posterior)
    conditional_tree = fc.plan(seed, posterior)
    edited = fc.edit_generation(seed, "cost_v2", cost_delta=(0.0, 0.15))

## 8. 与 HCSN stem 的实际关系

现有 phase 语义提供“恢复—ready—hit 后复位”的状态演化约定；本算子把已知有限世界中的状态预测、信念更新和条件规划放在同一明确契约中。这样的模块可以作为 hepta neuron/cell 的小型能力基元和测试参照，且目标编辑可以保留状态动力学及观测知识。

真实环境的观测如何进入信念、utility 如何得到业务定义、作用域如何隔离、何时允许动作、原生 HIA ABI 如何绑定，以及如何与稠密 stem 交换状态，仍需独立实现和验证。本交付没有声称已经接入 CellOwner，没有用人造奖励替代真实任务验证，也没有通过增大参数表获得已证实的 foundation 能力。
