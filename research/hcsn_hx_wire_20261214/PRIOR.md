# Hepta 既有模型审计与两项独立实测

**能确认的机制**有两项。现有主线 QVI 的连续边界确实承担层间通信。对另一条四状态网络，接收者只读连续边界序列，使用局部线性逆算子即可近似重建输入驱动。语音实验同时发现，时间均值与末帧合并后的分类准确率明显低于保留六帧历史的方案。以下将本次计算与历史报告分列。

## 1. 范围和模型谱系

本次 GitHub 分页检索得到 238 个名称含 `hcsn` 的分支，核对了其中 11 个名称含 202612 的 `research/` 分支头。在主线 `7f467abbd6d64bf4c939010d2f0863499f3fd09c` 的文件清单中，路径含 `hcsn` 的 447 个 blob 分布于 tools 364、experiments 30、codex-rs 42、qualification 11。以下语义检查集中在神经元内核、事件和时钟、权重可编辑范围、已有任务结果及进入产品的接口。主分支文件名中没有 HCSN 的模块也包含关键实现。分支计数不等同于逐分支全内容重放。

| 实现 | 代码和状态 | 对当前设计的约束 |
|---|---|---|
| 主线 [HCSNPD01](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/hcsn_pen_phase.rs) | 八个二维坐标、24 个单元、1,025 节点双表。超过 0.5 时反解命中时刻，按剩余时间重置，输出含相位、滤波和实际计数 | 存在硬条件分支。[标量回归](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/fixtures/hcsn-pen-phase-v1.md)保留八行，注明与 Torch 在第 1313 行有平局差异 |
| 主线 [HCSNQ001](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/hcsn_qvi.rs) | 166 参数、两层各四个群体，单元含边界、40 格活动分布、8 格不应期队列与上端逃逸量。仅发送上一步归一化边界。层内读出 Call/Risk | 事件为下端概率流，释放时按新边界坐标用三次 B 样条重新注入。该模型采用 Brownian reset QVI，金融有限期限核是另一条路线。[相关研究分支](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a5522589982f1095925d4029b3dc20fbdf97f6a5/qualification/hcsn_implicit_control_20261208/README.md)给出路径编程所需的额外观测 |
| 主线 [流式岭回归读出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/hcsn_shadow_readout.rs) | 七个输入依次覆盖事件数、两类标记、首事件概率、margin、占用率和续值 | 必须绑定特征产生规律。初始活动群体风险和完整群体风险的来源不同 |
| [12 月 13 日分支](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b2c9d384a75dda5609b3a30f698412ed85ebc8f9/research/hcsn_free_boundary_20261214/README.md) | 以股权和总债损失为通道。额外选择回收参数令总债与清算项相切，延拓后风险在零处保留非零斜率 | 额外接触条件属于新构造。该分支的二态周期、时钟和近似表结果有具体参数条件 |
| [12 月 14 日四状态接收器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7b873caf3220b72061592590905df87ff617786/research/hcsn_boundary_flow_20261214/smooth_receiver.py) | 边界通过适应状态发送，经 C¹ 饱和与六步 Newton 反解，接收者再作因果滤波。[margin 演化](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7b873caf3220b72061592590905df87ff617786/research/hcsn_boundary_flow_20261214/confinement.py)显式含 $-b_z\dot z$ | 动态坐标需保留运输项。[移动边界首达界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7b873caf3220b72061592590905df87ff617786/research/hcsn_boundary_flow_20261214/MOVING_BOUNDARY_RISK_ZH.md)要求绝对连续且速度受控，冻结边界的风险只能作有误差的特征 |
| [时间规划](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/continuous_time.rs)和[群体竞争](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/population_v2.rs) | 时钟按单调微秒划分左端采样、区间保持、末端输出。现有 Q24 群体内竞争后再全局竞争 | 物理积分间隔、任务预测窗口、金融期限三个量要分别绑定。群体竞争接口本身不执行新的四状态场 |

## 2. 本次主线 QVI 重放及机制干预

[NumPy 实现](qvi_replay.py)按上述 Rust 状态更新方程单独构造向量化推进器，读取[主线二进制文件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/fixtures/hcsn_qvi/README.md)并锁定五份文件的 SHA-256。每条输入是 8 个五维向量，每个保持十步。两个模型各跑 1,495 条开发集轨迹，两组共 2,990 次分类。下表均为命中数，相同分母 1,495。数据来源为已有训练的开发集，未执行训练或 Rust 单元测试。

| 已有权重 | 原始 | 固定层间边界为初值 | 关闭 Call 反馈 | 关闭 Risk 反馈 | 队列释放后直接吸收 |
|---|---:|---:|---:|---:|---:|
| raw | 1,135 | 156 | 1,129 | 938 | 1,116 |
| anchored folded | 1,357 | 143 | 1,310 | 890 | 1,307 |

[实测记录](qvi_replay.json)中，两个未干预模型对保存的 Torch FP32 输出各有 **0 次类别不一致**，最大 logit 绝对误差分别为 $2.080\times 10^{-5}$ 和 $1.211\times 10^{-4}$，符合[既有回归阈值](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/tests/hcsn_qvi_trained_predictions.rs)。所有模式逐步检查活动质量、排队质量与外流质量之和，最大偏差低于 $3.3\times10^{-15}$。

冻结通信后，第二层接收相同初态与相同消息，所有样本必然获得同一类输出。该可预期结果检查了隔离是否生效。对已训练模型，Risk 置零损失 197 和 467 个命中，Call 置零损失 6 和 47 个；重置释放改为吸收也有损失。干预没有重新训练，通道置零改变了平均驱动和动态范围，因此不能据此断言 Risk 优于其他可学习的非线性，或归因于某一特定金融公式。

## 3. 本次四状态语音实验与因果逆算子

### 3.1 数据、初值和信息边界

在[AudioMNIST 固定声学特征](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7b873caf3220b72061592590905df87ff617786/research/hcsn_boundary_flow_20261214/data/audiomnist_6x16_v1/README_ZH.md)上，用[既有边界发送形式](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7b873caf3220b72061592590905df87ff617786/research/hcsn_boundary_flow_20261214/learning/speech_boundary_models.py)及固定 [系数表求值器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7b873caf3220b72061592590905df87ff617786/research/hcsn_boundary_flow_20261214/reference/liquidity_field.py)，检验三种读出设计。沿用每帧 16 个 $1/128$ 子步的 SSPRK3 和 $(\eta,e,\kappa)=(0.7,0.0004,2)$。输入为整句录音提取的六帧 16 维 mel 特征，训练、开发、测试分别有 480、480、1,440 条，4、4、12 位说话人，彼此隔离。这套特征曾在旧研究中使用。输入标准化、读出标准化和回归仅使用训练集。训练前端未读取文件名或说话人。三个种子 1403、1427、1459 均保留。开发和测试用于评价。

[本轮脚本](old_flow.py)固定输入投影和循环连接，按种子生成高斯投影 $P$，输入驱动为 $0.05v_t$，其中 $v_t=\tanh(Pu_t)$。将高斯矩阵经 tanh 后逐行减均值、除以 16，再乘 0.5 作为连接。行和为零使无输入时的边界保持静止，行绝对和不超过 0.5，后者由平均绝对离差不超过标准差、且原分量在 $[-1,1]$ 内得到。本研究只对输出头求解十类 one-hot 岭回归，各自标准化后，损失取残差平方和除以样本数加 $0.01\|W\|_F^2$，截距不惩罚。与原分支的[全参数 Torch 训练协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7b873caf3220b72061592590905df87ff617786/research/hcsn_boundary_flow_20261214/learning/speech_protocol_v1.json)分开报告。这里没有沿时间反向传播，已知动力学的局部导数用于建立观测模型。

### 3.2 从单时刻弱信号到有限帧可逆条件

原分支的[短时展开](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7b873caf3220b72061592590905df87ff617786/research/hcsn_boundary_flow_20261214/learning/BOUNDARY_SHORT_TIME_ZH.md)给出输入对消息的一阶影响按时间平方增长。下述构造保留整个时间序列的块结构。记 $J$ 为零输入平衡的状态场 Jacobian，$D$ 将驱动写入 16 个 margin 方程，对应对角元素为 0.05。令 $C$ 是 16 个发出边界对 64 维状态的导数。将每帧持有的 $v$ 并入扩展状态，可得到单帧一阶离散映射

$$
Z=\frac1{128}\begin{bmatrix}J&D\\0&0\end{bmatrix},\qquad
\begin{bmatrix}A&B\\0&I\end{bmatrix}=
\left(I+Z+Z^2/2+Z^3/6\right)^{16}.
$$

零输入时，$x,h,z$ 保持平衡。六次有限 Newton 可能使 $w$ 出现极小的共同漂移，它只经 $Ww$ 影响其余状态，由 $W\mathbf1=0$ 完全消去，且场的 Jacobian 不依赖 $w$。因此三阶 SSPRK 每个阶段的一阶矩阵相同，上式是实际离散更新的切映射。记 $m_0$ 为初始消息，$H_{ij}=C A^{i-j}B$（$i\ge j$），其余块为零。沿局部光滑分支有

$$
m-\mathbf 1\otimes m_0=Hv+O(\|v\|^2).
$$

有限步的 $H$ 是块下三角，$\det H=\det(CB)^6$。若 $CB$ 可逆，逆函数定理给出有限六帧非线性消息映射在零驱动附近的局部可逆性。构造的接收器只对 $H$ 做逐块前代，不访问发射者实际 $x,h,z,w$。其驱动重建误差为 $H^{-1}$ 作用于非线性余项及消息噪声，最坏放大由 $1/\sigma_{\min}(H)$ 控制。这个命题假设已知初态、已知动力学、每帧保持、全通道同频观测。它不赋予单个标量边界编码任意未知分布的能力。

三组浮点 $H$ 数值秩均为 96，最小奇异值约 $1.4341\times 10^{-4}$，条件数 263.65 到 263.72。各组对一个共同随机方向做完整正负扰动，实际消息导数与矩阵乘法的相对偏差最大 $1.22\times10^{-10}$。这是一项方向复核，尚无全域非线性逆的证明。

### 3.3 测试结果及代价

| 读出输入 | 维数 | 平均测试正确率 | 含义 |
|---|---:|---:|---|
| 六帧原声学特征 | 96 | 82.22% | 同一个确定性基线，种子不改变输入 |
| 直接读 $v$ | 96 | 84.58% | 不经过神经元的投影基线 |
| 边界时间均值与末帧 | 32 | 72.89% | 压缩读出 |
| 六帧完整边界 | 96 | 83.61% | 保留所有发送历史 |
| 六帧边界经因果逆 | 96 | **84.72%** | 仅以发出的边界计算特征 |
| 发送边界先舍入到 24 位小数再反解 | 96 | 84.70% | 仅发往分类器的分支量化，读出重新拟合 |
| 发送边界先舍入到 16 位小数再反解 | 96 | 84.70% | 内部反馈仍为浮点，读出重新拟合 |

小数位为二进制位。按测试说话人对三种子平均配对差做 10,000 次重采样，因果逆相对均值加末帧提高 **11.83 个百分点**，描述性 95% 区间为 [8.68, 15.44]。与同为 96 维的完整历史相比，差为 +1.11 个百分点，区间 [−0.12, 2.36]；与直接读投影相比仅 +0.14 个百分点，区间 [−0.14, 0.44]。前者与压缩引发的信息丢失、分类头参数量同时有关。其余两项没有确立优势，区间条件于三个固定种子和 12 名测试说话人，没有作多重检验调整。因果逆是固定的满秩线性换基，它不改变完整序列上允许的仿射分类函数族，却改变了岭惩罚的几何。

[逐种子结果](old_flow.json)中，无量化、24 位和 16 位读出的驱动重建 RMSE 在测试集上的三种子平均分别为 0.005846、0.005846 和 0.014484。本轮全部样本的离散向下过零数为 **0**，各子步六个状态检查点的最小 margin 为 0.01593。此处验证的是阈下连续动态编码。不能用它解释成稀疏发放带来的节能。

### 3.4 将反解写成一次线性读出

把三项运算合并。设读出标准化均值为 $\mu$，标准差对角矩阵为 $S$，权重为 $W$，截距为 $b$，$m_*=\mathbf 1\otimes m_0$。解一次转置方程得到

$$
H^T L=S^{-1}W,\qquad
b_*=b-W^T S^{-1}\mu-L^T m_*,\qquad y=L^Tm+b_*.
$$

部署时逐帧累加每帧 16 维消息对 10 个类别的贡献，省去在线反解，读出需要 960 个乘加与 10 个偏置。与先反解再读出相比，双精度最大分数差低于 $1.42\times10^{-12}$。这利用了六帧固定时域，逐帧矩阵不同，不能直接用于无界流的任意长度分类。

**定点回退检查。** 对已拟合的 FP64 权重和截距同乘正数 $s$，使最大绝对值为 7。以 $q=2^{24}$ 量化权重、截距和实际发出的消息，在 64 位有符号整数内按 Q48 累加，再按最近偶数舍入 Q24。对输入和参数均限幅为 8 的合同，绝对累加不超过 $97(8q)^2<2^{63}$。编码器内部仍为 FP64。

令 $L_q$ 表示缩放后的整数矩阵，按最近舍入每项误差至多 $1/(2q)$。对理想实数的缩放头，第 $j$ 类的 Q24 误差上界是

$$
E_j=\frac{\|(L_q)_{:j}\|_1/q+96\cdot 8+2}{2q}.
$$

其中首项控制输入量化，第二项控制参数量化，最后两项对应偏置及最终输出舍入。若定点最高与次高分数差大于 $2\max E_j$，定点排序与理想缩放头的胜者相同。实际代码用等价整数不等式检查，对其余样本使用原浮点消息的折叠头重新判定。该推导假设精确的最近舍入，不覆盖整个上游浮点网络的舍入误差。保留原消息或在低间隔时重放是回退的成本；当前 Python 诊断为检查一致性，实际计算了两条路径。

三个种子合计 4,320 次测试预测，未经保护的 Q24 折叠头有 1 次类别改变，按上述间隔回退 96 次（2.22%）后，全部类别与浮点原头一致。训练和开发集分别共回退 2 和 34 次。该试验在 NumPy 检查整数算术，没有使用 HIA 机器码或声称实测加速。

各种子生成 480 条训练样本的完整四状态边界序列耗时 4.52–5.99 秒，接收器批量反解耗时 1.62–2.38 毫秒，拟合解码后的读出耗时 0.90–1.41 毫秒。完整脚本含三个种子、方向检验、所有读出和分区评价，耗时 78.65 秒。计时从已缓存 mel 开始，CPU 用时受同时运行的程序影响。这说明仅测量岭回归会漏掉主要成本。

### 3.5 全输入盒的离散不发放定理与非线性重建

上一节的廉价线性头不必精确反演整个非线性系统。进一步的问题是，**仅凭已知模型和六次边界观测能否唯一恢复六帧任意驱动**？以下给出肯定的充分条件，并同时解释这批语音轨迹为什么没有越阈。[有理数复算](old_flow_bounds.py)只读取冻结表和代码，不读取语音标签。[结果](old_flow_bounds.json)将数学界与额外浮点样例分列。这里分析的是当前系数表定义的实数离散系统，不外推到金融精确核、任意浮点执行、含噪系统或其他时间窗口。

**命题。** 令实际耦合矩阵 $W$ 满足 $W\mathbf1=0,\ \|W\|_\infty\le1/8$，这里用最大绝对行和。令初态为 $x_0=0.05,\ h_0=1.62R(0.05,0.1),\ z_0=w_0=0.1$。每帧持有任意 $v_i\in[-1,1]^{16}$，以 $0.05v_i$ 注入，按第 3.1 节的 16 个固定子步演化，消息无噪，接收器仍用六次有限 Newton 迭代。下述两项结论同时成立。

1. 每个 SSPRK 阶段都有 $x>0.002$。该配置下向下过零发放的计数恒为零。
2. 令 $G_s(v)$ 为从共同可达帧首状态 $s$ 出发，对帧内驱动 $v$ 返回的 16 维帧末边界。对任意两个可行驱动 $u,v$，有
   $$
   \|G_s(v)-G_s(u)-\gamma(v-u)\|_\infty\le e\|v-u\|_\infty,\quad
   \gamma\simeq0.001806309,\quad e<0.000624,\quad e/\gamma<0.346.
   $$
   因而给定初始状态、参数、精确消息和每帧的固定步数，整个六帧驱动可逐帧唯一恢复。该结论关于驱动 $v$，不直接恢复任意波形或未知模型参数。

**第一步，局部域上的解析界。** 在 $0\le x\le0.1,\ 0.05\le z\le0.15$ 内，外围恢复力为零。写 $t=\tanh z$，发出的消息为 $g(z)=D(t)$，其中 $D$ 是表中第一列按 $e_{amp}=0.0004$ 归一化后乘 1,000 的多项式。表的二进制常数按精确有理数处理。用 $|T_j|\le1, |T_j'|\le j^2, |T_j''|\le j^4$，二阶导的线性项单独置零，得到 $3.4\le D'\le3.5$、$|D''|\le0.08$。故 $3.3\le g'\le3.5$。上述 $t$ 到发射范围两端 $\tanh(-2)$、$\tanh(0.6)$ 的距离超过 0.025，消息到任一端的距离至少 0.085，大于饱和过渡宽度上界 0.007。

Newton 目标是 $D(t)$，初值在 0 处切线反解。设切线初值误差为 $d_0$，则 $d_0\le0.08\cdot0.15^2/(2\cdot3.4)<0.001$，迭代满足 $d_{k+1}\le0.08d_k^2/(2\cdot3.4)$。迭代对发射端 $z$ 的导数初值不超过 $3.5/3.4$，下一步绝对值至多

$$
3.5/3.4+3.5d_k\cdot0.08|t_k'|/3.4^2.
$$

因此迭代导数至多 1.05，经过 atanh 后的接收函数 $r$ 满足 $|r'|\le1.1$ 且 $1.4|r(z)-z|<10^{-12}$。有限反解误差在下述比较中保留。

为检查局部场，令 $a$ 为表的状态缩放，$P,Q$ 为表中按 $x/a$ 求值的两个多项式，$\rho$ 为回收系数。则 $C=x^2P,\ R=1-\rho(1+x)+x^2Q$。每个系数的常数项加减其余 Chebyshev 项绝对值和给出上下界。对 $P,Q$，其零次项下界大于其余项取 $x=0.1$ 后的绝对上界和；对 $x^2P,x^2Q$ 的导数除以 $x$ 后以系数 $k+2$ 重复检查。由此得到 $0.02<R<0.2$、$-0.887\le R_x\le0$。令

$$
F=-\left(1+0.25C/(1+C)\right)(x-0.05)-1.62R-0.7\beta_z(2x-z),\qquad \beta=0.001g.
$$

直接代入上述多项式界和一阶导界，得到 $-2\le F_x\le0.5, |F_z|\le0.02$，恢复方程中 $0.03\cdot1.62(|R_x|,|R_z|)\le(0.045,0.002)$。跨单元项为 $W(r(z)-w/2)$，故 $z,w$ 的总系数绝对界可分别取 0.16 和 0.063。

**第二步，有限步归纳。** 用四个非负量 $U=(X,H,Z,L)$ 控制四种状态各自相对初态的最大绝对偏差。一个 Euler 步有逐项比较上界

$$
E(U)=U+\frac1{128}\left[
\begin{pmatrix}
 0.5&1&0.16&0.063\\
 0.045&-0.03&0.002&0\\
 1.4&0&-0.7&0\\
 0&0&2&-1.4
\end{pmatrix}U+
\begin{pmatrix}0.05\\0\\0\\10^{-12}\end{pmatrix}
\right].
$$

第一项仅需 $F_x$ 的单侧上界，因为 $1+F_x/128>0$。其余负对角同理。初态交叉输入由行和为零抵消。比较映射逐项单调。从零开始，按实际顺序计算 $U_1=E(U),U_2=E(U_1),U_3=(3U+U_2)/4,U_4=E(U_3),U_5=(U+2U_4)/3$。每一步保留全部中间量，经过 96 个子步，各分量严格小于 $(0.048,0.001,0.021,0.009)$。各阶段仍在第一步的假设域内，归纳闭合。

**第三步，同一帧首状态的比较。** 设 $d=\|v-u\|_\infty>0$。对两条轨迹之差除以 $d$，将上式左上角换为 2、末项常数换为 0，做 16 个子步得阶段逐项上界 $U^\Delta$。驱动之外的 margin 右端之差至多

$$
d\,\delta,\qquad \delta=2X^\Delta+H^\Delta+0.16 Z^\Delta+0.063 L^\Delta<0.01534.
$$

从零出发，对 $\dot p=1,\ \dot q=1.4p-0.7q$ 同样做 16 个子步，得帧末 $q_*=0.010625346\ldots$。各 Euler 因子和阶段组合对注入项的响应非负。因而 $z$ 之差与 $0.05q_*(v-u)$ 的偏差至多 $q_*\delta d$。应用 $g'$ 界，得到命题中的 $\gamma=3.4\cdot0.05q_*$ 和 $e=q_*(3.5\delta+0.1\cdot0.05)$。

对目标消息 $m$，可用
$$
v^{k+1}=\Pi_{[-1,1]^{16}}\left(v^k+\frac{m-G_s(v^k)}{\gamma}\right).
$$
逐坐标投影在最大范数下不扩张，故该迭代在整个驱动盒上收缩。对真实可达的 $m$，真实驱动就是唯一不动点。由已知初态逐帧求解，再按恢复出的驱动更新状态，可唯一确定完整驱动。该存在性论证按精确极限传递状态；有限轮误差会延续到后一帧，不能把每帧的收缩率直接当成整段噪声上界。

三张实测图的最大绝对行和分别约 0.0982、0.1205 和 0.0882；浮点行和残差不超过 $1.05\times10^{-17}$。每张图再生成 8 条合成驱动，包括恒正、恒负、随机角点和区间内部样例。接收端每帧从零初始化，做七次投影更新后再前向一次取得下帧状态。共 24 条轨迹的 2,304 个驱动分量，最大绝对重建误差在 $9.55\times10^{-13}$ 以下。此处需要反复运行确定性模型，成本明显超过第 3.4 节的折叠头，不能称为训练加速。

对网络设计的直接推论是，若要求本窗口出现实际发放，必须改变上述假设之一，例如调整静息 margin、驱动尺度、时间长度或连接条件。仅对投影 $P$ 做更多次 BP 或直接编辑，仍有 $|\tanh(Pu)|\le1$，无法突破该不发放结论。

## 4. 应保留的历史结果与反例

以下结果来自仓库已封存材料，本次没有重新训练这些原模型。语音原始报告、计时 JSON、图文原始报告和 JSON、两均值反例报告均通过 GitHub 取回，并比对[原文件清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7b873caf3220b72061592590905df87ff617786/research/hcsn_boundary_flow_20261214/audit/source_receipts.json)中相应 Git blob 身份。

| 问题 | 原结果 | 可得判断 |
|---|---|---|
| [手写数字序列](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1936e7e39c4f7ad82e2cb064086b5a04b290747d/experiments/hcsn_rollover_flow/bench/README.md) | 五次重叠切分，有限期限 hx_safe、LIF、Transformer、tanh 干净图像为 95.39%、90.83%、97.00%、97.06%，随机缺行时为 82.39%、77.61%、69.06%、82.50%。32 轮平均训练用时分别为 5.455、1.283、1.640、1.057 秒 | 相比 LIF 有优势，缺行时强于该 Transformer。tanh 缺行表现接近，关掉风险的 hx_no_run 干净图为 95.44%，未分离金融双通道的独立贡献 |
| [图文检索原始报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/caff3c40a6c97623ee1ebe9408d70b99734e1bb2/qualification/hcsn_cross_corpus_8559/RESULTS.md) | RSICD 训练、2,099 张 UCM 外部图片。双向配对一致率 HCSN 0.60456、平滑消融 0.60263、因果 SDPA 0.60256、线性 CCA 0.64044 | HCSN 减注意力的字幕簇区间 [−0.01216, 0.01801]。三种神经架构均有种子未达 0.60。这是配对一致率，不能当作 R@1 或生成能力 |
| [旧语音隐藏权重编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9db378b9a7d1f6d317eca0ddc2afa2d6abed9aba/qualification/hcsn_finite_multilayer_edit_20261128/primary_results/matched.json) | 两个隐藏矩阵共 336 标量，前向灵敏度 LM 相比 Adam 在 A/B 均高 1.25 个百分点，两组区间均跨 0。完整时间比为 18.902/18.015 = 1.049，固定声学校正为 0.664 | 不走反传的 LM 需要端到端导数，完整时间未达原定的 0.8 倍。固定特征局部校正与隐藏表示学习须分别评价 |
| [三参数同模型辨识](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7b873caf3220b72061592590905df87ff617786/research/hcsn_boundary_flow_20261214/learning/PROSPECTIVE_CONFIRMATION_RESULT_ZH.md) | 两个新任务上 Adam/前向 Box-GN 达共同误差门限的配对用时中位比为 1.497 和 3.020，每个任务各三次重复 | 已知方程、全状态无噪教师、小维优化可以加速，未涵盖普通标签任务 |
| [整张连接矩阵辨识](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7b873caf3220b72061592590905df87ff617786/research/hcsn_boundary_flow_20261214/results/stage_operator_v1/summary.json) | 两个 16 单元案例，包括饱和接收器，256 个连接最大绝对误差分别为 $7.63\times10^{-16}$ 和 $9.23\times10^{-15}$ | [所需信息](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7b873caf3220b72061592590905df87ff617786/research/hcsn_boundary_flow_20261214/STAGE_OPERATOR_IDENTIFICATION_ZH.md)包括内部 RK 阶段、已知场与噪声和满列秩激励。这里的可观测性强于只读边界 |
| [GPU 共享成本与记忆](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b2c9d384a75dda5609b3a30f698412ed85ebc8f9/research/hcsn_free_boundary_20261214/README.md) | T4 上 8 组共享参数的 12 步前后向，原核 103.445 ms、向量 16 核 60.636 ms；独立 256 行参数窄域时 16.493 ms 升至 22.297 ms。另一个带标记回忆任务 150 次更新下金融模型 MSE 0.01587、GRU 0.01048 | 共享表可摊薄求值成本，每个单元独立参数与时变参数应分开测量 |
| [跨阈动力学](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7b873caf3220b72061592590905df87ff617786/research/hcsn_boundary_flow_20261214/NONLINEAR_SPIKING_RESULT_ZH.md) | 特定补偿输入族在模型时长 2,048 中，同一低增益下小扰动 0 次、大扰动 31 次下穿。[单参数事件时间学习](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7b873caf3220b72061592590905df87ff617786/research/hcsn_boundary_flow_20261214/FIRST_EVENT_LEARNING_RESULT_ZH.md)已有实际离散伴随 | 有限发放、首次事件可训练与所有参数都存在稳定吸引极限环是三个不同命题 |

[同边界及双均值反例](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bdde9361bd1daf8e0693dd9b7a929c53c590f67b/qualification/hcsn_query_intervention_20261127/dual/RESULTS.md)约束了“单通道足够”的说法。两种 513 点群体的平均股权与一年首达概率在 FP32 中完全一致，但强度改变后下一季度首达概率为 0.875766 和 0.502767。若接收者要预测新扰动下的群体事件，应保留分布、额外矩或历史，或者证明受限状态族中的可观测性。第 3 节给出另一种观察条件下的局部正例。

## 5. HeptaTrader、WSP 和主线接入

- **信息缺口不一定能靠改权重解决。** [离散采样反例](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9d1417aa8b410a67bd77ade376669c414f5cc08/qualification/wsp_semantic_20261214/semantics/README.md)中，三条稠密轨迹可以产生相同的 24 点输入，其首达方向和重置次数不同。[R18 既有历史档案](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9d1417aa8b410a67bd77ade376669c414f5cc08/qualification/wsp_semantic_20261214/signals/README.md)中 0.25 bp 阈值下有 83/482 行首达方向和 111/482 行末重置方向随采样改变。密集 First 模型在 C 选择后，F 的 12 个成本与延迟压力测试均未通过。该结果不能作为收益或实时训练证据。本次仅读取已发布汇总，没有连接交易设备或访问原始行情。
- **固定输出优化有条件地省时。** [R17](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7b873caf3220b72061592590905df87ff617786/research/hcsn_boundary_flow_20261214/audit/wsp_r17_readout_recheck.json)中 15 次成对读出求解的时间比中位数为 1.455，所选 FP32 权重相同，两者均未通过质量验收并回退。[R18](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9d1417aa8b410a67bd77ade376669c414f5cc08/qualification/wsp_semantic_20261214/fullridge/README.md)中直接平方目标与充分收敛 PCG 在 F 上均为 221/426，日期 NLL 约为 1.555。固定先验为 228/426、1.326。[完整校准输出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9d1417aa8b410a67bd77ade376669c414f5cc08/qualification/wsp_semantic_20261214/contract_audit/README.md)与原始 raw head 必须区分，原件计入既有校准后是 228/426，不能把 17/426 当成完整系统成绩。
- **发生状态改变就要重新编码。** [旧重编码实验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1936e7e39c4f7ad82e2cb064086b5a04b290747d/experiments/hcsn_rollover_flow/directgate/README.md)中 47 次整步有 20 次在冻结码字下改善、实际重编码后变差。主线 [compile_affine_weight_edit_v1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/weight_edit.rs)只处理冻结特征的仿射输出约束，使用两次重正交的行 QR，支持最多 256 维、512 行与 16 输出。EndpointSign、FirstHitSide、EverHit、ContinuationQ、NduValue 的解码语义各自独立。新读出须获得自己的类别目标类型，禁止将分类 logits 伪装成续值。
- **工程接口尚有明确边界。** [多模态前端](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/multimodal_stem.rs)按顺序拼接模态投影与缺失掩码，[共享编码器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/shared_encoder.rs)使用 Q24 和身份摘要。[TaskFlow](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-automation/src/hcsn_taskflow.rs)由监督器接收作业，[候选交接](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs)当前明确检查 TaskLossBackpropagation。若要提交直接写入结果，需增加匹配实际学习规则的版本与独立验证。[权重更新接口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/cell_update.rs)生成有限预算候选，采用前仍要执行解码、保留集验证及回退。现有[PEN 消费者](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-agentd/src/hcsn_pen_model.rs)与[历史分支 QVI 消费者](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/codex-rs/hepta-agentd/src/hcsn_qvi_model.rs)均是只读模型入口。

## 6. 复现

从本目录运行下列命令。第一项使用主线提交 `7f467abbd6d64bf4c939010d2f0863499f3fd09c` 的 `codex-rs/hepta-neuron/fixtures/hcsn_qvi`。第二项使用 `b7b873caf3220b72061592590905df87ff617786` 的 `research/hcsn_boundary_flow_20261214`。三个脚本都先核对文件摘要。数据、模型与历史脚本经上述固定提交引用，未复制到本目录。实际计算使用 CPU 和 NumPy。

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -B qvi_replay.py --fixtures "$MAIN/codex-rs/hepta-neuron/fixtures/hcsn_qvi" --out /tmp/qvi-replay.json
FLOW="$LEGACY/research/hcsn_boundary_flow_20261214"
python3 -B old_flow.py --upstream "$FLOW" --audio "$FLOW/data/audiomnist_6x16_v1" --out /tmp/old-flow.json
python3 -B old_flow_bounds.py --upstream "$FLOW" --out /tmp/old-flow-bounds.json
```

`MAIN` 和 `LEGACY` 取上述两份检出目录的绝对路径。也可仅恢复脚本开头列明的输入文件并按相同相对路径放置。比较时排除运行时间和机器信息。输入音频特征的许可和来源记录见[AudioMNIST 许可](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7b873caf3220b72061592590905df87ff617786/research/hcsn_boundary_flow_20261214/data/audiomnist_6x16_v1/LICENSE.AudioMNIST.txt)与[数据论文](https://doi.org/10.1016/j.jfranklin.2023.11.038)。
