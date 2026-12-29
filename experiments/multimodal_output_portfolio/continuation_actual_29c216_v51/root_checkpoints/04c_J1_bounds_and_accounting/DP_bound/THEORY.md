# 冻结 af26 的四字节文本瓶颈与 Stop 门槛

## 状态和要回答的问题

本包是**源级数学成果与待执行的有限计算程序**。封包时作者没有运行 DP、原模型、原 codec、native worker 或本包 helper；没有新实验数值。真正的运行必须由根代理在完成原件准入后，通过 Colab 私有 CPU600 合同执行。J1 独立 reader 固定为 `935cbe5935dc8323e2a820343144448ac1d01a525c92c84699f9e0ff8c1d4753`；其实际 PASS、job、RESULT/PROCESS/RECEIPT pins 在模板中保持空缺，不能由已有 producer 成功消息替代。

问题是：固定 parent、事件律、偏好、费用和原可行盒，是否有任何成功求值的 paid joint continuation 能超过原 Stop？这与验证两个已经保存的端点不同。这里计算的是覆盖一整个动作族的上界。

原源为 `af26cc3ef88c7435841120f484868056ae1c7f7add606a7c2d2a0e091da61d34`。已有 producer 是 `1a2bfd3a530-49c7-10923`；原归档为 61,538,327 字节、5,277 项、SHA256 `e00c4f3b39f62a04e041a2fc567ec57e6e862c82c0656f1d44da763c59960381`。这些标识用于锁定范围，不由摘要推导算法正确性。

## 1. 原目标与范围

设模态顺序为 T/I/A/V。原每分支硬收益是

\[
h(q)=\frac{q_T+q_I+q_A+q_V}{8}+\frac{\min(q_T,q_I,q_A,q_V)}2,
\qquad 0\le q_m\le1.
\]

记 (P=1/2000)，原费用记录中的共同已付、终端发出、一次 joint 物理推进分别为 (G,E,R)。原代码的完整费用为

\[
c_t=E+4P,\quad c_o=G+2P+R,\quad c_s=G+P+E.
\]

两个事件的 child 是 (x_\pm=h_\pm-c_t)。理想实数表达式使用

\[
F(y)=\frac{17}{16}y+\frac1{32}y^3,
\qquad F(y)=\mu-\frac18\tanh^2(z),
\qquad A=y-c_o.
\]

Stop 的精确值为 (S=h(q^{\rm Stop})-c_s)。实际选取比较使用浮点词：只有 (A_f>S_f) 才选 joint，等号选 Stop。原收益、偏好、费用不会在本包中修改。

原控制盒是

\[
\mathcal B=\{r:15/64\le r_m\le17/64,\ \sum_mr_m\le1\}.
\]

令 (mathcal B_{\rm ok}) 为这个盒内原程序所有必需生成、物理推进、codec 和 C0 均成功的控制。下文的机器结论是 (orall r\in\mathcal B_{\rm ok}:A_f(r)\le S_f)。本包**不证明** (mathcal B_{\rm ok}=\mathcal B)，也不把失败求值定义成一个新的 Stop fallback。

## 2. 全动作族的文本支持不变式

原 `text_block.positions` 只取 observed packet 的前四个 missing 字节位置。`ActiveStep.forward` 的文本选取索引是这些位置与 ASCII 33..126 的笛卡尔积；其他 raw/output 坐标从同一个 original parent 完整保留。`ActiveStep.validate` 对非选取坐标作字节级 carry 检查。`j1_joint` 的物理 carrier 换 state/cache，但 raw/output 仍来自这个固定 parent。

原 `natural400_media.compose` 在**所有** missing 位置都用 ASCII 33..126 中第一个最大 logit。非选取 missing 位置的 logits 没有改变，因而最终字节也没有改变。visible 字节由 observed packet 复制；成功输出的字节长度固定为 observed 的长度。文本 serializer 保留这些整数形成的原 UTF8 字节。

所以，若 (s=(s_1,\ldots,s_n)) 是已保存的 Stop 解码字节串，(I) 是 input-only 的前四个 missing 字节位置，则所有成功 paid 文本均属于

\[
\mathcal L=\prod_{i=1}^n C_i,
\qquad C_i=\begin{cases}\{33,\ldots,126\},&i\in I,\\\{s_i\},&i\notin I.\end{cases}
\]

这是对实际可达文本集合的**超集**。不要求 decoder 可微、logit 对 gain 连续，或四个字符可独立达到。物理耦合、所有不可达组合都被放松了，因此上界成立，但可能偏松。证明也没有使用两个端点的割线、条件梯度、经验 Hessian 或经验 Lipschitz 常数。

支持 (I) 只从 observed UTF8 字符序列推导：奇数字符位置且非空白的字符必须是 `_`，累计 UTF8 字节偏移，取前四个。target 只在这一输入支持已固定后用于离线收益界。target 不参与决定可控支持。奇数位置的原字符可能是多字节 UTF8，因此输出长度 (n) 和目标长度 (m) 不必相同。

## 3. 集合 Levenshtein DP 是精确的语言松弛最小值

原文本收益使用字节 Levenshtein 距离，非逐位置准确率。对已经保存的目标字节串 (t=(t_1,\ldots,t_m))，定义

\[
D_{i,0}=i,\quad D_{0,j}=j,
\]

\[
D_{i,j}=\min\{D_{i-1,j}+1,\ D_{i,j-1}+1,\ D_{i-1,j-1}+\mathbf1[t_j\notin C_i]\}.
\]

**命题 1。** (D_{n,m}=\min_{x\in\mathcal L}d_{\rm Lev}(x,t))。

证明：任一编辑对齐的末步分别为删除第 (i) 个候选字节、插入第 (j) 个目标字节，或消耗两个字节的匹配/替换。每个候选位置在对齐中至多被消耗一次。因字节域是独立的，末步匹配的最小代价恰为 (0)（目标字节属于 (C_i)）或 (1)；此前最优前缀可与这一选择组合。删除可取任一允许字节，插入不选新候选字节。对 (i+j) 归纳得到递推的上下两向可达性。

程序输出完整 DP 表和 traceback 得到的松弛语言 witness。这个 witness 只证明语言松弛的最小值可达到；输出明确标记 `allocation_witness: false`，不能据此提交模型候选。

取 (N=\max(1,n,m))，得到

\[
q_T(r)\le U_T=1-D_{n,m}/N.
\]

另有校验界

\[
U_T\le \min(1,q_T^{\rm Stop}+4/N).
\]

因为任何 (x\in\mathcal L) 与 Stop 只差最多四个替换，而编辑距离满足三角不等式。程序还对 singleton 字节域跑一张原 Stop 的 DP，必须与原保存的精确文本质量一致。两张表各最多 (63\times63) 个非边界格；它们是**新有限数学计算**，不是声称没有任何计算。

## 4. 模态合成与理想实数 Stop 充分条件

原 (h) 对每个输入质量均单调不减。把 T 代入 (U_T)，其他三项分别放松为 1，可得

\[
h(r)\le U_h=\frac{5U_T+3}{8}.
\]

这个结论不需要证明 T 总是实际最差模态；对任意另外三个 (q_m\le1)，都有 (min(q)\le q_T\le U_T)。

任意正的归一化事件权重都给出 (mu\le U_h-c_t=:U_x)。风险项非负，且 (F'(y)=17/16+3y^2/32>0)，所以

\[
A_{\rm real}(r)\le F^{-1}(U_x)-c_o.
\]

**命题 2。** 若

\[
M_{\rm real}:=F(S+c_o)-U_x\ge0,
\]

则理想原表达式在这个动作族中无法严格超过 Stop。

程序用 exact Fraction 给出这个 margin，并用 128 次精确有理二分提供 (F^{-1}(U_x)) 区间。起始区间为 (0) 与 (U_x/(17/16))，单调三次函数保证它包根。这是上界计算，**不重跑**原 `_solve_cubic`；实数证书不能单独当成原浮点实现证书。

## 5. 真实 native 均值的统一误差界

原 native 数值实现已恢复到本包 `provenance/native/`。关键定义为 `weighted_conditional_moments.rs::centered_mean` 与 `CompensatedSum`；入口 `ndu-finite-law-numeric.rs` 构造固定顺序的两原子 `[minus, plus]`，返回 `lin.moments().mean_utility[0]`。`finite_law_sensitivity.rs` 保留这一 moments，无回写或替换。源定位与原 build 后 manifest 对应；仅有 binary 摘要本身不构成正确性证明。

设 (p_f,q_f) 是原保存词，(q_f={\rm RN}_{64}(1-p_f))，且 (p_f\in[1/16,15/16])。令

\[
w=\max(q_f,p_f),\quad s_-={\rm RN}_{64}(q_f/w),\quad s_+={\rm RN}_{64}(p_f/w).
\]

(T) 是原 `CompensatedSum` 对这两个 scaled words 的返回词。代码用整数/Fraction 的 RN64 实现逐步计算固定的 (s_\pm,T)，并与保存的 maximum、scaled total、两个 normalized diagnostic words 完整比较。此处只验证固定事件律的有限算术，没有调用 native worker。

必须满足 (0<s_\pm\le1, T\ge1, s_+\le T)。因此精确比值 (k=s_+/T\in(0,1])。这些量不随 allocation 改变。

原 anchor 是 minus。对任意成功 child 词 (x_-,x_+\in[-0.35,1]\subset[-1/2,1])，第一次 centered term 为零，第二次为一个有限词。补偿求和对“零和单个词”在数值上恰好返回该词。因此真实 mean 的算术路径为

\[
\mu_f={\rm RN}_{64}\!\left(x_-+{\rm RN}_{64}\!\left(
 {\rm RN}_{64}\!\left(s_+{\rm RN}_{64}(x_+-x_-)\right)/T\right)\right).
\]

**不能**把诊断返回的 normalized probabilities 直接替换进一个点积。

下面的机器证明假设原这些运算采用 binary64 round-to-nearest ties-to-even、逐源表达式舍入、无 fast-math 重关联/融合改变；成功分支中必需运算有限。令 (u=2^{-53},\eta=2^{-1075},R=3/2,B=1)。对有限无溢出的基本运算使用统一绝对误差 (|{\rm RN}_{64}(v)-v|\le u|v|+\eta)。定义

\[
e_1=uR+\eta,\quad e_2=u(R+e_1)+\eta,
\]

\[
e_3=u(R+e_1+e_2)+\eta,\quad
e_4=u(B+R+e_1+e_2+e_3)+\eta.
\]

减法误差被 (s_+/T\le1) 缩放，乘法误差被 (1/T\le1) 缩放，后两个误差直接相加。于是

\[
\left|\mu_f-[(1-k)x_-+kx_+]\right|
\le e_1+e_2+e_3+e_4\le2^{-49}.
\]

最后一个不等式由程序的 exact Fraction 检查；它是**整个成功 child 盒上的统一界**，不是两个观测点的误差估计。

原 child 从精确 (h-c_t) 转 float。RN64 单调，故 (x_\pm\le U_f={\rm RN}_{64}(U_x))，并有

\[
\mu_f\le U_f+2^{-49}.
\]

因为 (mu_f) 自身是可表示词，单调舍入进一步给出

\[
\mu_f\le M_f:={\rm RN}_{64}(U_f+2^{-49}).
\]

这里 RN64 即使向下舍入也仍有效：从 (mu_f\le b) 对两边应用单调 RN64，左边不变。无需把 RN64 误称为向外舍入。

## 6. 不借助 tanh/pow 精度的机器上界

原 Python 源计算 `rhs = mean - amplitude*t*t`，其中 amplitude 精确为 (1/8>0)。对任何成功有限返回，按源顺序舍入的乘积仍非负，所以 (rhs_f\le\mu_f\le M_f)。这里不需要 `tanh` 的误差界，也不需要把 native 的 (z) 假定成准确的连续导数。

原 `_solve_cubic` 的起始端点是 `endpoint = rhs/(17/16)`，区间为 `min(0, endpoint), max(0, endpoint)`。每次更新只把一个端点换成计算中点；最后从两个端点和同类中点中选择值。

**中点引理。** 对同号有限 binary64 端点 (L\le H)，按 RN64 计算的 `L + (H-L)/2` 位于 ([L,H])。若 (L=H) 显然。否则 (delta=H-L>0) 是最小 subnormal 量子的整数倍，且不会溢出。若 (delta) 位于 subnormal 范围，差值可精确表示，半差舍入仍位于 ([0,\delta])。若 (delta\ge2^{-1022})，令 (d={\rm RN}_{64}(\delta)\le(1+u)\delta)。当 (d/2) 正常时除 2 精确；当它进入 subnormal 范围时，误差最多 (eta\le u\delta)。因此舍入半差至多 ((1/2+3u/2)\delta<\delta)，且非负。最后对位于 ([L,H]) 的精确加法结果舍入，RN64 单调、两端点已可表示，仍在此区间。

由归纳，原求根代码无论 residual 的符号判断怎么影响左右端点，**只要成功返回**，所选 (y_f) 都在初始区间内。因此

\[
y_f\le Y_f:=\max\{0,{\rm RN}_{64}(M_f/(17/16))\}.
\]

这一结论不宣称 `pow(x,3)` 正确舍入，也不需要任何经验 libm 误差。它放松掉有利的三次项，因而通常比理想界更保守；目标里的三次项没有被修改。

令 (C_f={\rm RN}_{64}(c_o))，最终实际 subtraction 单调：

\[
A_f\le A_f^{\rm UB}:={\rm RN}_{64}(Y_f-C_f).
\]

**命题 3。** 若 exact word comparison 得到 (A_f^{\rm UB}\le S_f)，则在上述 arithmetic/source/origin 假设下，所有 (r\in\mathcal B_{\rm ok}) 都选择 Stop；实际 selected J 在这一成功集合上恒等于原 (S_f)。

程序只在此机器条件成立时输出 `CERTIFIED_NO_SUCCESSFUL_CONTINUATION_BEATS_STOP`。条件不成立则输出 `BOUND_INCONCLUSIVE`，包括“理想界通过、机器保守界未通过”的情形。后者不是反例，也不是改善候选。

## 7. 最小输入与真实运行应报告什么

原 host 在独立 reader 实际 PASS 且根完成准入后，调用 `extract_admitted.extract(ret, actual_reader_admission)`。adapter 仅从八个 retained inert records 复制字段；不导入 producer，不再次加载 target，不跑 codec、不重放 C0。完整映射见 `PROTOCOL.md`。

Colab 的三个私有输入是 `INPUT.json`、`ieee64_exact.py`、`bound_core.py`。其中 INPUT 只含三份最多 63 字节的已保存文本、四个精确 Stop 质量、原 Stop 精确值及浮点词、原费用、固定事件律的六个词、native binding 和完整来源映射。新有限数学算法最多两张 64×64 表、128 次 rational cubic bisection、128 条带原始词记录的基本运算；source/输入都有限制。原 61MB archive 不上传 Colab。

预期产物是完整 `DP_BOUND.json` 与 `PROOF_CHECKS.json`，各不超过 4MiB。它们必须连同本次实际退出成功、protocol 的输入前后核验、resource receipt、exact source/input pins 一起接受。任何部分失败或中断结果不构成证书。封包时没有这些新实际结果。

## 8. 如果界未判定，什么新增信息有用

先看缺口来自语言松弛还是机器包络。若 (U_T) 太高，下一步应限制四个位置中**可能成为第一 argmax 的类别集合**，而非反复重跑同一两个 gain 端点。需要原 full parent logits、各候选 head 权重/偏置、实际文字 flow 定义，以及对整个控制盒有效的状态/readout 区间。

对类别 (c)，若存在较早类别 (k<c)，且可证明整个盒上 (L_c-L_k\le0)，则 (c) 不可能赢；较晚类别 (k>c) 需要严格 (L_c-L_k<0) 才能排除 (c)。保留所有未排除类别形成新的超集，再运行同一个集合 DP。不能把两个端点相同的 argmax 当作全盒稳定证明。

静态可先用原 readout 成功门规定的统一 feature 范围做粗区间；需要机器结论时，必须把矩阵乘法、加法和 flow 的浮点误差一起包入。更紧方案沿原 16 tick/400-state 方程做区间传播或 subdivision，每一支都保持同一原目标和费用。

原两 sign 的 offsets 若固定，可以先精确利用盒的耦合而非独立四维 box：写 (r_i=15/64+\delta_i)，则 (0\le\delta_i\le1/32,\sum\delta_i\le1/16)。对任一线性 drive 坐标的已保存系数 (O_i)，实数上界为 baseline 加 ((1/32)) 乘最多两个最大的正 (O_i)；下界类似取两个最负项。这是该小线性规划的精确支持函数。随后仍需逐运算的浮点包络，不能用该实数公式直接冒认 BLAS 词级界。

如果语言界已经很紧而仅机器 cubic 包络松，进一步结论需要明确可信的原 `pow(x,3)` 误差合同或一个新来源、单独资格化的有向舍入求根实现。不能把原已保存的小 residual 或 binary digest 单独当作这个合同。本包没有偷偷换原 solver。

## 9. 这项结果的科学含义和非保证

本包能排除“在当前四位置控制能力内，只要继续搜索 gain 就一定可提升原 paid J”的可能性；若证书成立，支持不变式实际上比原小盒更强，覆盖同一固定 parent 下任何仍满足这些输出/费用/事件律前提的成功 gain 搜索。因此仅扩大候选搜索不一定增加可达输出能力。

本包不证明大模型总体最优、其他输入上的改善、训练收敛、跨样本泛化、校准正确性、全域 Lipschitz、完整 HJB/BSDE 数值收敛或 HIA 机器核验。它也不把更换偏好、降低费用、改变 target、换成平滑代理或新 Stop 基线当作原目标改善。

如果四字节支持本身构成严格瓶颈，后续应设计能改变真正可达输出集合的科学能力，例如更多可控文本位置，或能把前一步 decoded output/remaining mask 纳入下步状态的多步生成。新的动作与状态定义必须记录新 source identity、完整费用和同一外生偏好，并回到原完整 paid J 做比较。这是下一阶段方法设计；不包含在本冻结源的实际执行声称中。
