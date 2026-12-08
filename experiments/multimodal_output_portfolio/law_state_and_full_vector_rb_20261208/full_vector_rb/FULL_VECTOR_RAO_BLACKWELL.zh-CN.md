# 完整条件目标与终端文本的梯度 Rao–Blackwell 化

## 结论与本研究边界

对当前固定 shared×3、dt=0.5、STOP、完整四媒体交付的 proper-kernel 训练，可以分别积分掉两种随机性：已知完整公开后验下的外部目标抽样，以及末端两个文本分类头的抽样。若对**整个原始参数梯度向量**做正确的条件期望，两者均保留原向量的均值；二阶可积时，协方差按 Loewner 次序下降。合并后的积分同时不劣于两个单独积分。

这一结论需要保留所有状态到生成概率的导数、p-p 项两端的共享参数导数，以及未被积分的完整 Hepta/kernel 与 raw Gaussian 路径分数。只将标量损失替换成条件均值，却照旧使用原 score，通常错误。

这里不改变已经封存的 `proper_joint_training_v1` e1c759 资格，不增加任何新神经执行。标准库 Fraction 参考已完整枚举 1,024 个事件，核对四种完整梯度、条件均值、五个协方差差和四个非零偏差负对照；另核完整 63×17 分类表的有限收缩恒等式。结果只验证这些有限代数命题，未资格化 Hepta transport、浮点梯度或实际训练效果。

冻结父代码已有针对固定单目标的 text RB 与 raw-emission CV：`kernel_score_torch_v4.py`、`kernel_control_variate_v4.py`。本附录明确扩展到完整公开后验、多个目标和整个向量的条件方差关系，并单独处理实际 CPU 核常数，不能把旧接口直接换名成新完整目标实现。

## 1. 信息、分布与参数各自是什么

令 X 是部署可见的完整公开输入，输入总体律为 μ。外部目标 Y 的条件律为 q_x，当前数据资格中它是按全部公开数组字节确定的、冻结的有限有理分布。q_x 不依赖神经参数 θ，也不是在 encoder 的有损 latent 上重新估出来的后验。

第 i 条学生完整生成路径 τ_i 在 X=x 下独立于其他路径及目标抽样。交付观察记作 Z_i=(A_i,T_i)，其中 A_i 包含 image、audio、video 的全部 canonical 坐标，T_i=(T_i1,T_i2) 包含两个实际文本类别。两个头目前分别有 63、17 类。

把该路径的非文本历史和创新记作 Ψ_i：它包含完整 core/H 路径、原始 Gaussian 增广、已交付非文本值，以及确定路径导数所需的状态。末端文本生成律记作 P_i(t;θ,Ψ_i,x)。在当前实现中，两次 categorical 抽样都发生在所有 core transition 和 STOP 之后，decoder 的两个 logit 头预先给定，因此在理想独立创新模型下：

$$
P_i(a,b)=p_{i1}(a)p_{i2}(b).
$$

这不是对任意多头或 autoregressive 文本模型的假设。后文也给出一般 63×17 联合表 P_i 的公式。

记 B_i 为未积分的完整非文本一阶路径分数向量，包括所有 global-H log mass 的导数与三路 raw Gaussian log density 的导数，状态连接保留原合法 conditional transport。记文本分数为 D log P_i(T_i)。D 是共同 θ 的总一阶导数，含 encoder、core state 到 logits 的活跃路径；不是只对最后一层 head 参数求导。

本附录从指定原始梯度向量出发证明条件期望恒等式。要进一步把其均值解释成真实理想生成律的目标梯度，还需要原混合核的正确 weak-derivative/score 表示、可交换微分与积分等条件。当前数值 transport 的局部近似与拒绝域不在此被消除。

### 必须区别三种条件信息

- F_S：X 与全部学生完整路径，包括学生文本；不含独立的外部目标创新。
- F_T：X、全部 Ψ_i 与全部目标 Y_l；不含学生末端文本创新。
- F_0：X 与全部 Ψ_i；既不含学生文本创新，也不含目标创新。

F_0 同时包含于 F_S、F_T；F_S 与 F_T 一般不互相包含。因此 target-only 与 text-only 的协方差通常没有彼此大小关系，联合条件化才同时不劣于它们。

不能把能恢复文本的完整 PRNG seed、末态或 categorical 随机数也算进 F_T/F_0。若已经条件于全部随机种子，文本本来就确定了，条件平均不再有这里的含义。理论使用理想独立创新；实际有限 PRNG 不因种子不同就得到独立性的数学证明。原始重放记录可以继续保留全部 seed，但不能把审计记录的可见性混同于上述概率论条件 σ 域。

## 2. 完整 U-statistic 与原始向量

采用冻结的对称核 k。m 条独立完整学生路径和 r 个独立外部目标给出：

$$
\widehat R=
\frac{1}{m(m-1)}\sum_{i\ne j}k(Z_i,Z_j)
-\frac{2}{mr}\sum_{i,l}k(Z_i,Y_l)
+\frac{1}{r(r-1)}\sum_{l\ne v}k(Y_l,Y_v).
$$

每个学生路径的系数为

$$
c_i=\frac{2}{m(m-1)}\sum_{j\ne i}k(Z_i,Z_j)
-\frac{2}{mr}\sum_l k(Z_i,Y_l).
$$

本文要条件化的完整向量是

$$
G=\sum_i c_i\{B_i+D\log P_i(T_i)\}. \tag{1}
$$

在正确理想路径分数与可积条件下，E[G|X=x] 等于条件 MMD² 的 θ 导数。p-p 项必须保留两个独立路径索引，输出值相同也不去重。目标 q 和核固定，因此 y-y 项没有 θ 导数。

目标共享同一组 Y_l、各文本出现在多个 p-p pair 中，都使向量分量相关。下面始终条件化式(1)的整个和；没有把若干局部方差下降错误地相加成全向量结论。

## 3. 先对完整外部后验积分

设 q_x 的完整交付支持为 y_s，权重为 q_s，合计 1。定义

$$
a_q(z)=\sum_s q_s k(z,y_s),\qquad
c_q=\sum_{s,t}q_s q_t k(y_s,y_t).
$$

这些支持必须是完整四模态联合观察，不能改成四个边缘独立抽样。它们也不能用私有配置 ID 代替完整公开字段来决定权重。

因为条件于 F_S 后，完整学生向量分数已确定，而目标与之独立，直接有

$$
G_q=E[G\mid F_S]
=\sum_i c_i^q\{B_i+D\log P_i(T_i)\},
$$

$$
c_i^q=\frac{2}{m(m-1)}\sum_{j\ne i}k(Z_i,Z_j)
-\frac{2}{m}a_q(Z_i). \tag{2}
$$

对应标量条件均值为

$$
R_q=\frac{1}{m(m-1)}\sum_{i\ne j}k(Z_i,Z_j)
-\frac{2}{m}\sum_i a_q(Z_i)+c_q.
$$

式(2)是真正完整向量的条件期望。一般情形中，如果 score、控制选择或核的显式参数依赖也含目标 Y，就不能简单把 k 的均值代入后继续使用一个不变 score。必须对整个乘积及全部 direct derivative 求条件期望，或证明所用分数对 F_S 可测。当前冻结 fixed-schedule 源不把目标送入生成路径，满足这项结构条件。

若 q_x 是 learned critic 或有限目标样本估计值，它不是这里的已知 q。交叉拟合只处理某些依赖关系，不能自动把估计权重变成真后验、恢复无偏或 PSD 保证。

## 4. 文本条件化必须带完整 direct derivative

固定非文本 A_i，定义

$$
\kappa_{ij}=\sum_{t,u}P_i(t)P_j(u)k((A_i,t),(A_j,u)),\quad i\ne j,
$$

$$
\kappa_{is}=\sum_tP_i(t)k((A_i,t),y_s),\qquad
\bar a_i=\sum_s q_s\kappa_{is}.
$$

完整联合积分的标量与路径系数为

$$
\bar R=\frac{1}{m(m-1)}\sum_{i\ne j}\kappa_{ij}
-\frac{2}{m}\sum_i\bar a_i+c_q,
$$

$$
\bar c_i=\frac{2}{m(m-1)}\sum_{j\ne i}\kappa_{ij}
-\frac{2}{m}\bar a_i.
$$

令 D_T 表示保持已实现非文本核常数不变，只沿全部 P_i 的活跃参数路径求导。则

$$
G_{qT}=E[G\mid F_0]
=\sum_i\bar c_i B_i+D_T\bar R. \tag{3}
$$

**证明。** B_i 对 F_0 可测，故非文本项变为 bar-c_i B_i。对任意有限文本表，有 P_i(t)D log P_i(t)=D P_i(t)。将式(1)的文本分数项对全部文本联合求和，每个 p-p pair 分别产生其左、右概率因子的导数，每个 p-q pair 产生学生概率因子的导数；合计恰为 D_T bar-R。q-q 项固定，导数为零。有限支持使求和与一阶导数可交换，归一化给出各被删除的不依赖该粒子项的零均值 score。证毕。

只做 text-only 积分时，将 bar-a_i 换成 r 个已实现目标的 kappa 平均，c_q 换成原 y-y U-statistic，同样得到

$$
G_T=E[G\mid F_T]=\sum_i\bar c_i^{\,T}B_i+D_T\bar R_T.
$$

删除 D_T bar-R，相当于只把条件均值系数乘回完整旧 score。被积分的文本 score 条件均值为零，因而漏掉真正的文本-law 导数。只反传 bar-R 却删掉非文本 score，则漏掉 Ψ 的分布变化。这两种错误都在本附录的有限例子中给出严格非零偏差。

### 共享 θ 与 p-p 的 factor 2

对任意 pair，必须有

$$
D_T\kappa_{ij}=
\sum_{t,u}\{D P_i(t)\,P_j(u)+P_i(t)\,D P_j(u)\}k_{ij}(t,u). \tag{4}
$$

两个路径共享 θ，并不允许 detach 其中一个概率因子。当前无序 pair 权重是 2/[m(m−1)]，但这个 2 是将两个有序 pair 合并；它没有代替式(4)内部两个参数端点的导数。

若只保留一端且不补因子，均值一般有偏。若依赖 IID/交换性而把单端导数再乘 2，某些总体均值仍可正确；然而对一个已实现的不同 Ψ_i、Ψ_j pair，它一般不等于式(4)，不能冒称当前完整向量的 Rao–Blackwell 条件均值。任何相应方差结论都需另外证明。

即使文本全部积分，仍须有 m≥2 个独立**完整** Ψ 路径。不能在一条共享 core 路径上生成两个独立文本，就当作两条独立四模态路径。最小反例：非文本位各以 1/2 概率取 0、1，核相同为 1、不同为 1/2。独立全路径的 p-p 期望为 3/4，共享该位的所谓“两粒子”却为 1。

## 5. 63×17 联合文本项可以直接计算

实际核只通过两个标签的相等/不等依赖文本。对固定两个非文本交付 A、A′，令 K_ab 是“第一个标签是否不同为 a、第二个是否不同为 b”时的核常数，a,b∈{0,1}。

对任意完整联合文本表 P、Q，令

$$
M_1=\sum_a P_1(a)Q_1(a),\quad
M_2=\sum_b P_2(b)Q_2(b),\quad
J=\sum_{a,b}P(a,b)Q(a,b).
$$

则四个相等模式的概率分别为 J、M_1−J、M_2−J、1−M_1−M_2+J，所以

$$
\kappa=K_{00}J+K_{01}(M_1-J)+K_{10}(M_2-J)
+K_{11}(1-M_1-M_2+J). \tag{5}
$$

这只需完整 1,071 项表的边缘和内积，不需 1,071² 个 pair 枚举，也没有 top-k 截断。对固定目标文本 (a,b)，改用 M_1=P_1(a)、M_2=P_2(b)、J=P(a,b)。

当前两个独立头允许 J=M_1 M_2，并可直接用 63、17 维向量内积。一般相关或 autoregressive 双头不允许这个替换。例如 P(00)=P(11)=1/2 的两边缘都均匀，但对目标 00、两个不相等因子各为 1/3，真实期望为 5/9，错误独立化得到 4/9。

当前相同文本距离权重使 K_01=K_10，故只有 0、1、2 个文本 mismatch 的三个不同核值。式(5)仍保留四模式表达，避免混淆任意联合表与两个独立头。

### 理想 Gaussian 表达与实际 CPU 常数分开

理想单带宽核可写成 nontext factor 乘两个文本因子 exp(−1/(2b²))。固定三个带宽的混合也可逐带宽计算。这是实数恒等式，不是 IEEE 运算顺序的恒等式。

若要积分“将已算出的 binary64 核当实函数”的线性目标，应对每个 nontext pair，用同一冻结 CPU kernel 生成 K_00、K_01、K_10、K_11 常数；不能先分别 exp 再相乘并宣称与原一次 exp 完全一样。两个头都有至少两个合法类别，所以 0/1 标签可作为纯核 quadrature 的相等模式代表；这不是把真实 63×17 输出投影成二元类别，也不是新生成或交付的媒体。

对固定目标支持 y_s，每个 K 的 nontext 部分不同。必须先针对该完整 y_s 计算再按 q_s 相加，不能把 q 的文本边缘与媒体边缘各自平均后相乘。

P 的实际 softmax、权重乘加、核积分结果和导数仍有浮点误差。式(5)的数学精确性不等于实现的 bitwise/无偏证书；原核值与新概率加权算术需各自留误差证据。即便每个 scalar 的观察误差很小，没有全域 score/tangent 敏感度界仍不能推出总体梯度偏差界。

## 6. 完整向量的方差关系

固定 θ，假设 E[‖G‖²|X] 有限。对任一包含 X 的条件信息 F，记 G_F=E[G|F]。交叉项因条件均值为零而消失，因此

$$
\operatorname{Cov}(G\mid X)-\operatorname{Cov}(G_F\mid X)
=E[(G-G_F)(G-G_F)^\mathsf T\mid X]\succeq0. \tag{6}
$$

式(2)、式(3)及 text-only 公式给出整个向量的精确条件期望，故

$$
\Sigma_G\succeq\Sigma_q\succeq\Sigma_{qT},\qquad
\Sigma_G\succeq\Sigma_T\succeq\Sigma_{qT}.
$$

不对 Σ_q 与 Σ_T 作一般排序。条件化本身保留的是指定 G 的均值；即使原 G 对真实目标已有其他数值偏差，纯概率论恒等式也不替它消除该偏差。反之，若实际实现只近似条件积分，也不能直接套式(6)。

该保证针对冻结参数下的原始完整向量与其有限二阶矩。它不自动传给 norm clipping、Adam、训练路径、有限批次均值夹角或 TEST 效果；这些都是进一步的非线性或自适应运算。有限已观察梯度方差也不是总体二阶可积性的证明。

## 7. 与真实 Hepta/raw Gaussian 一阶接口连接

未来独立版本的函数应在全部学生路径交付后接收以下内容：

1. 固定公开 X 的完整字节身份、源/θ/runtime pins，以及 q_x 的全部非零完整目标支持和冻结权重。
2. m 条原始路径的全部已读回 nontext canonical 数组、各自两头完整 live probabilities、global-H log mass 和 raw Gaussian log density；这些量来自同一条原始路径。
3. 全部 kernel 模式常数与完整 source-bound q-q 缓存。缓存键必须含公开条件组、kernel/codec/后验版本；不可跨目标类或带宽混用。

计算 bar-R 时，非文本交付与 kernel 常数保持 detached，只有完整 P_i 保留 live θ 路径。随后采用一阶零前向修正结构：

$$
S=\operatorname{sg}(R_{\rm primal})
+[\bar R-\operatorname{sg}(\bar R)]
+[\sum_i\operatorname{sg}(\bar c_i)L_i^{\rm nontext}
-\operatorname{sg}(\sum_i\operatorname{sg}(\bar c_i)L_i^{\rm nontext})]. \tag{7}
$$

其一阶导数就是式(3)。不再加 sampled categorical log score；也不加量化媒体的 straight-through 路径项。不能将 raw Gaussian likelihood ratio 换成 quantized-cell likelihood ratio，却继续减一个依赖 raw latent 的项。若另外使用 smooth media control variate，必须沿另一份已明确的残差/补偿推导接线。

若用于与现有实际样本做配对诊断，R_primal 可以是已交付 raw U-statistic；若未来完全取消目标抽样，可以记录 bar-R 本身。两者都必须分别命名，不能把一个条件期望伪称某个实际随机目标的原始交付损失。该选择和实际数值零前向规则需在新的协议里提前固定。

实际实现仍仅支持一阶；不对 once_differentiable kernel 增加二阶调用。完整导数包括 logits 对 live core state 的路径，不能为方便 RB 将 state 或两头概率先 detach。raw coefficient 与概率表的直接导数采用不同角色：前者在 score 乘积中停止梯度，后者在 bar-R 中保留梯度，避免重复或漏项。

当前 terminal text 没有反馈进入后续动作，这是有限积分可用的重要接口条件。若未来 text 决定后续 action、额外生成或 STOP，则当前 F_T 的固定历史不再成立，应对完整后续控制树积分或重建相应条件估计器，不能只替换最后一行 loss。

## 8. 当前已知 q 的实际规模与费用

只读原 POSTERIOR 文件 c0694c7a2a2644408be884d76d64ee137238bf81291f3bf9264b4e309f381c23 得到：560 组的支持大小分别是 1（384组）、2（128组）、4（16组）、8（32组）。该原数据的 64 个完整输出互不相同，故这里完整输出支持不因重复模板再缩小。

对一个固定输入配置的全 15 mask，支持大小合计 50；当前 r=2 方案则是 30 个目标引用。m=4 时每个 mask 保留 6 个 student-student pair，完整 target integration 最多 32 个 student-target pair。所有 mask 合计 90+200=290 个有学生端的 pair，对比当前抽样目标的 90+120=210 个；text 模式的多次 kernel 求值另算。q-q 可以从相同完整 target/kernel 缓存计算。

这些额外核运算、原媒体读取、CPU 时间和证据体积必须记录。部署每条完整路径的 service account 没有因此免费获得 target oracle；这里是离线训练数据上的可知条件分布。自然语义全模态数据通常没有已知有限 q_x，本方法的 full-q 分支不能直接套到那里。

同样，当前文本只是两个固定分类字段。一般长序列语言模型的完整文本支持远大于 1,071，不能凭此例宣称已经解决了所有文本序列的精确积分或 foundation-model 训练扩展。

## 9. 已执行的有限检查

`verify_full_vector_rb.py` 独立使用 Fraction 与两参数一阶 Jet，未导入任何神经或作者训练模块。固定 θ=(2/5,1/3)，每个学生有一个 Bernoulli nontext 状态和两个条件二元头，共 8 个完整状态；两个学生、两个共享的独立目标（4点联合目标支持）合计 1,024 个完整事件。核为非文本不同乘 1/2、每个文本不同乘 1/3 的严格正定乘积核，作为有限代数见证，不冒称当前 Gaussian 数值实验。

检查先直接对总体完整分布风险求精确 Jet 导数，再独立枚举所有 raw 梯度与条件分组均值。64 个 target-only 条件格、64 个 text-only 条件格、4 个联合条件格全部与上述闭式相等。五个协方差差的两个对角及 determinant 都经 Fraction 检查；本例五个差均严格正定，而一般定理只保证半正定。

本例精确总体风险约 0.1054996052，完整两参数梯度约 (−0.2691948335, −0.0941676774)。原、target-only、text-only、联合积分的协方差均保存在结果原件。四个负对照均有严格非零偏差：漏 direct text 导数、漏非文本 score、p-p 漏一个共享参数端点、将完整目标 q 换成三个边缘的乘积。

另构造两个完整正权 63×17 表，按 1,071 个左标签分别收缩完整右表的四种相等模式，与式(5)精确相等；没有声称穷举 1,071² 个 pair。相关头的 5/9 与 4/9 反例也已检查。

原结果 SHA 为 ebb439c9314333c37a1ec8e01cf61eedb86cf4d16870b7b6d0e43ec2c1fff174；原 checker SHA 为 0731ab0f412cf614d61042cc8ae8ee9a967482f1f49407a6d9b2a1729a3f32b8。所有分数、均值、协方差、负对照偏差和完整事件 payload 摘要均保留，不通过浮点显示来判断相等。

## 10. 可以关闭什么，不能关闭什么

这里关闭的是该有限 proper-kernel profile 的**完整条件积分公式与一阶向量方差定理**，并给出与当前实际采样图对接的必要接口。它为另立估计器资格提供具体实现方向。

尚未关闭真实模型上的数值接线、全域 transport/score 条件、完整 raw replay、物理计算量和训练效果。当前 sealed 原资格继续按原人口运行；任何新的 RB 实证必须另立源/协议和完整固定比较，不能依据尚未看到的 TEST 效果选择是否使用积分、截断支持或调整误差门。
