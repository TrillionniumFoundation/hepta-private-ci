# 有限输出组合的条件标定误差与选择误差界 V1

状态：SOURCE_ONLY，待独立数学审阅。本文给出固定模型、固定有限计划集合、独立 calibration capture 条件下的数学界；没有读取数据、导入候选、求根、建图、执行模型或 native。它不把当前开发用 train bank 改称独立标定集。

## 1. 对象、信息与费用

冻结模型、encoder、decoder、评分和一个含 K 个计划的集合 A。一个计划可同时产生多种模态；A 的元素是完整可行输出组合，不是随机只选一种模态。冻结可测分区 c(X)，共有 C 个 cell。对未来随机观测 Z 和输入 X，计划 a 的终端收益 G_a(X,Z) 取值于 [-D,0]，D>0。每个 calibration capture 保留整向量 (G_a)_{a∈A} 及其共同来源。不同计划之间可以相关，证明不要求它们独立。

模型、计划集合、分区和收益函数须在 calibration 样本之前固定，或相对于一份与 calibration 独立的训练信息固定。给定该训练信息和 calibration 的 cell 成员索引，同一非空 cell 的 n_c 个 capture 独立同分布于其条件分布。本文使用固定样本数或预先固定的抽样方案；按结果反复窥看、任意停止和模型反复调参不属于该前提。

对 cell c，记
\[
 \mu_{ca}=E[G_a\mid c(X)=c],\qquad
 v_{ca}=\operatorname{Var}(G_a\mid c(X)=c).
\]
使用经验 law 的总体方差约定：
\[
 \widehat\mu_{ca}=\frac1{n_c}\sum_i G_{ia},\quad
 \widehat m_{2,ca}=\frac1{n_c}\sum_iG_{ia}^2,\quad
 \widehat v_{ca}=\widehat m_{2,ca}-\widehat\mu_{ca}^2.
\]
这里没有 n_c−1 分母。n_c=0 的 cell 不产生此经验值，应保留 unsupported，而不是返回一个零风险猜测。

共有 N 个 generation 反演，再有一个 setup 反演。用 j=0 表示 setup，j=1,...,N 表示 generation；当前八槽任务对应 N=8，共9次反演。各层参数固定满足
\[
 \Delta_j>0,\quad \rho_j>\lambda_j\ge0,\quad\beta_j\ge0,\qquad
 h_j(u)=u+\Delta_j(\rho_j u+\lambda_j\log\cosh u).
\]
设
\[
 \alpha_j=[1+(\rho_j-\lambda_j)\Delta_j]^{-1},\qquad
 A_N=\prod_{j=0}^{N}\alpha_j.
\]
各计划的费用 k_{a,j} 是放入该层 h 逆之前扣除的已定义金额，不再重复乘时间步。下面的真值和经验值采用同一费用、同一偏好、同一时钟和可行集。

本定理只讨论“最后一步接入终端随机 law、此前确定 continuation”的完整计划族：
\[
 U_{a,N}=h_N^{-1}\!\left(\mu_{ca}
 -\beta_N\Delta_N\{\sqrt{1+v_{ca}/\Delta_N}-1\}-k_{a,N}\right),
\]
\[
 U_{a,j}=h_j^{-1}(U_{a,j+1}-k_{a,j}),\quad j=N-1,\ldots,0,
 \qquad V_{ca}=U_{a,0}.
\]
经验值以经验均值、经验方差代入相同表达式。真实执行、经验模型及所有比较值必须处于所声明的合法域；若另需逐坐标单调、闭盒或预算约束，则沿用各自已证明的条件，不由本统计界补授。

这一定义不覆盖任意随机中间观测下的整个自适应策略类。若策略、模型或 continuation 函数由同一 calibration 数据任意拟合，必须给出额外的统一函数类控制、独立样本或其他有效方法，不能只把本节 K 换成当前动作数。

## 2. 引理：有界变量的同时均值和方差误差

给定失效概率 \(\zeta\in(0,1)\)，对每个非空 cell 定义
\[
 e_c=\sqrt{\frac{\log(4CK/\zeta)}{2n_c}},\quad
 b_{\mu,c}=D\min(1,e_c),\quad
 b_{v,c}=D^2\min(1/4,3e_c).
\]
则以至少 \(1-\zeta\) 的概率，所有非空 cell 和全部预先固定计划同时满足
\[
 |\widehat\mu_{ca}-\mu_{ca}|\le b_{\mu,c},\qquad
 |\widehat v_{ca}-v_{ca}|\le b_{v,c}. \tag{1}
\]

### 证明

先给出所需的有界集中论证。若 W 的取值区间长度是 L，令
\(F(t)=\log E\exp(t(W-EW))\)。有界性允许求导，\(F(0)=F'(0)=0\)，而 \(F''(t)\) 是指数倾斜分布下的方差。任意取值于 [a,b] 的变量满足
\(\operatorname{Var}(W)\le(EW-a)(b-EW)\le(b-a)^2/4\)；第一步由 \(E[(W-a)(b-W)]\ge0\) 展开得到。倾斜后仍在同一区间，故 \(F''(t)\le L^2/4\)。两次积分得 \(F(t)\le t^2L^2/8\)，正负 t 都成立。独立性、指数 Markov 不等式及对 t 的优化给出
\[
 P(|\overline W-EW|>Lr)\le2e^{-2nr^2}.
\]
这也是经典 Hoeffding 界的有界同分布特例；本段列出本稿使用的证明，不以文献引用代替假设核对。

分别用于 G_a（区间长度 D）和 G_a²（长度 D²），再对至多 CK 个 cell/计划和两种矩作并集界，得
\[
 |\widehat\mu-\mu|\le De_c,\qquad
 |\widehat m_2-m_2|\le D^2e_c
\]
同时成立。每个 cell/计划的每种矩分配失败概率 \(\zeta/(2CK)\)，所以即使各 n_c 不同，合计仍至多 \(\zeta\)。条件于成员索引应用此论证，再解除条件即可；不同计划不需要独立。

由于 \(|\widehat\mu|,|\mu|\le D\)，
\[
 |\widehat v-v|
 \le|\widehat m_2-m_2|+|\widehat\mu-\mu|\,|\widehat\mu+\mu|
 \le3D^2e_c.
\]
均值之差恒不超过 D。真实分布和经验分布都在 [-D,0] 上，二者方差均在 [0,D²/4]，故方差之差恒不超过 D²/4。与集中界取较小值即得(1)。∎

风险项使用联合收益的方差。分别估计各模态均值后丢弃协方差，不满足这里关于同一个 G_a 的样本定义。

## 3. 定理：完整 setup 后 NDU 的统一误差

在(1)的同一事件上，对全部非空 cell 和计划，
\[
 |\widehat V_{ca}-V_{ca}|
 \le \varepsilon_c
 :=A_N\{b_{\mu,c}+(\beta_N/2)b_{v,c}\}. \tag{2}
\]
此界已包含全部 N+1 个逆映射，费用在两个对象中各扣一次。若真假费用表不同且逐层误差有界
\(|\widehat k_{a,j}-k_{a,j}|\le d_{a,j}\)，在合法域条件仍成立时，右端再加
\[
 \sum_{j=0}^{N}\left(\prod_{i=0}^{j}\alpha_i\right)d_{a,j}. \tag{3}
\]
没有可用界的真实费用不满足(3)，应保持未知。

### 证明

\[
 h'_j(u)=1+\Delta_j(\rho_j+\lambda_j\tanh u)
 \ge1+(\rho_j-\lambda_j)\Delta_j>0.
\]
h_j 两端分别趋于负、正无穷，因此全局可逆；均值定理给出逆函数的 \(\alpha_j\)-Lipschitz 性。风险函数
\[
 r_N(v)=\beta_N\Delta_N(\sqrt{1+v/\Delta_N}-1)
\]
对 v≥0 的导数为 \(\beta_N/[2\sqrt{1+v/\Delta_N}]\)，介于0和 \(\beta_N/2\) 之间。故最后一层之差至多
\(\alpha_N(b_{\mu,c}+\beta_Nb_{v,c}/2)\)。此前每个确定层再乘其 \(\alpha_j\)，包括 setup 层 j=0，得到(2)。

若第 j 层费用误差为 d_{a,j}，本层逆映射把它放大至多 \(\alpha_jd_{a,j}\)，其前 j 层再分别乘 \(\alpha_0,\ldots,\alpha_{j-1}\)。逐层三角不等式得到(3)。这个推导同时说明，外部便宜基线与 NDU planner 的不同 setup 费用必须分别进入各自的完整值，不能只比较 generation 值。∎

已知且共同使用的费用表可以由之前的合法观测确定；本界对同一指定表逐点成立，且上面的 Lipschitz 常数不依赖费用。它不把尚未发生的随机求解成本、未知失败 W 或未报价的 CPU 工作变成该共同费用表。

若前面每层本身也有新的随机信息，不能把整条路径压缩为上面的一个终端方差。那种多层随机问题需要对应的条件矩控制和可拼接策略误差递推，另行证明。

## 4. 推论：选择、基线差与样本规模

假定另有可靠的数值/量化/求解误差界
\[
 |\widetilde V_{ca}-\widehat V_{ca}|\le\eta_{ca}.
\]
\(\eta_{ca}\) 必须覆盖实际使用的整条数值计算；一次高精度回算的残差、parser 通过或声明的误差字段本身不等于该误差界。令 \(R_{ca}=\varepsilon_c+\eta_{ca}\)，若另有(3)的费用误差，也加进 R。

以真实 cell 值的最优计划为 \(a^*\)，若实际选择满足
\[
 \widetilde V_{c\widehat a}\ge\max_a\widetilde V_{ca}-\xi_c,\quad \xi_c\ge0,
\]
则在同一事件上
\[
 0\le V_{ca^*}-V_{c\widehat a}
 \le R_{ca^*}+R_{c\widehat a}+\xi_c
 \le2\max_aR_{ca}+\xi_c. \tag{4}
\]
证明是在
\(V_{a^*}-\widetilde V_{a^*}\)、
\(\widetilde V_{a^*}-\widetilde V_{\widehat a}\)、
\(\widetilde V_{\widehat a}-V_{\widehat a}\)
三项上分别用误差界和近似选择条件。由于事件对整个预先固定集合同时成立，允许 \(\widehat a\) 使用这份 calibration 数据来选择计划；不需要为最终选择再假设一次独立性。

对一个预先包含在同一固定集合中的基线 b，
\[
 V_{c\widehat a}-V_{cb}
 \ge \widetilde V_{c\widehat a}-\widetilde V_{cb}
      -R_{c\widehat a}-R_{cb}. \tag{5}
\]
因此完整净值差超过两边误差半径之和，才给出所定义 cell 目标下的正优势。事后新发明的基线或新模型须纳入有效的统一控制或另取独立数据，不能免费沿用原来的 K。

忽略有利的范围截断，记
\(B=A_N(D+\tfrac32\beta_ND^2)\)。由(2)有
\[
 \varepsilon_c\le B\sqrt{\frac{\log(4CK/\zeta)}{2n_c}}.
\]
当统一数值误差为 \(\eta\)、选择误差为 \(\xi\)，希望(4)不超过 \(\tau>2\eta+\xi\) 时，一个充分的每-cell样本条件是
\[
 n_c\ge
 \frac{2B^2\log(4CK/\zeta)}{(\tau-2\eta-\xi)^2}. \tag{6}
\]
这是给定假设下的保守充分规模，不是已取得的样本量、当前模型的经验质量声明或必要下界。小 cell 的界可以很宽；增加标量求根精度不会增加 n_c。

如果事先证明某些计划在所有合法真实条件律下被支配，可以先固定缩小后的集合再使用其 K。若剪枝依据本次 calibration 的经验数值，原统一事件应覆盖剪枝前的预先固定候选集；不能在看完数据后仅把 K 改小而保持原概率声明。

## 5. Cell 标定与完整输入条件律的距离

统计样本趋于无穷只能消去经验 cell law 的估计误差。若当前输入 x 的完整条件 law 与其 cell law 不同，这个压缩误差仍然存在。

设整收益向量在两种条件下的分布分别为 P_x、P_c，并另有有效界
\[
 d_{\rm TV}(P_x,P_c):=\sup_B|P_x(B)-P_c(B)|\le t_x.
\]
这里是总变差的 sup 约定，取值在 [0,1]。对所有计划，同时有
\[
 |\mu_{xa}-\mu_{ca}|\le Dt_x,\qquad
 |v_{xa}-v_{ca}|\le D^2\min(1/4,3t_x).
\]
证明：取值区间长度为 L 的可测函数，其两分布期望差至多 L 倍该总变差，可由层集积分直接得到。分别用于 G_a、G_a²，再用第2节的方差分解及范围界。

若两种值使用同一当前输入费用表和偏好，完整输入真值与 cell 真值之差至多
\[
 \nu_x=A_N\{Dt_x+(\beta_N/2)D^2\min(1/4,3t_x)\}. \tag{7}
\]
费用不同时还须用(3)。将 \(\nu_x\) 加到所有计划的 R 后，(4)和(5)才成为该 x 的完整条件律结论。未知的 \(t_x\) 不能填零；身份摘要、cell编号和数值求解通过不能给出这个分布距离。

### 反例一：无限数据仍有状态压缩误差

X 取0、1各半，两者被压入同一 cell。两计划的终端收益为
\[
 (G_A,G_B)=
 \begin{cases}(0,-1),&X=0,\\(-1,0),&X=1.\end{cases}
\]
偏好相同且所有费用为0。两计划在该 cell 的 law 完全相同，因此任何固定 tie-break 在一个输入上选择收益−1的计划；观察完整 X 的控制器每次都能选收益0。经过任何固定有限个严格递增的 h 逆，差距仍严格为正。calibration 数量趋于无穷、数值误差为零都不能消去这个差距。若允许把 X 保留在充分状态中，障碍就转化为状态/模型设计问题。

### 反例二：相同模态边际不能决定组合风险

两个输出的边际收益都为0、−1各半。联合分布 P_+ 在(0,0)、(−1,−1)各放一半概率；P_- 在(0,−1)、(−1,0)各放一半概率。等权共同收益 G=(G_1+G_2)/2 在两者下均值均为−1/2，但方差分别为1/4和0。只要 \(\beta_N>0\)，同偏好、同费用下的 NDU 严格不同。所有后续确定逆映射保持这个严格顺序。

因此 collector 必须保留同 capture 的联合观测；把独立模态均值拼成一条“共同样本”不满足定理。当前 copy 分支的已知图像目标确为常数0时，其图像协方差项为零是数学事实；一般 learned image 的 cell 均值替代随机图像收益则是额外模型假设。

### 反例三：训练集回算不满足独立标定

令 calibration 输入在连续分布上抽取 n 个点。若允许模型看完这些点后定义“这些点的收益为0、其他点为−1”的记忆函数，则训练回算的经验收益恒为0，而该已选模型在独立新输入上的期望收益为−1，几乎必然如此。另一个固定常数收益−1/2的计划会被经验选择错误地淘汰。这里不是(1)失效，而是收益函数在样本之前冻结的前提被破坏。

新权重、WSP 修改、训练后的新 decoder、按同一标定集重新切 cell 或按其结果扩展计划集合，都必须重新满足相应独立性/统一控制条件。把旧 bank 的模型 generation 改名，不会修复这种统计依赖。

## 6. 对实现的直接要求

1. 在收集 calibration 之前冻结模型/预处理/decoder、完整计划集合、评分、价格单位、合法进度和分区。模型拟合、方法选择和独立标定的 capture 来源分别记录；同一视频的重叠窗口不能无依据地计为独立样本。
2. 每个实际独立 capture 保留所有被比较计划的共同收益向量、真实读取边界和实付成本。若只是未执行计划的预测值，需要另一个模型误差论证，不能当作该计划的真实 calibration 输出。
3. 统计使用 n_c、均值和经验 law 方差；零样本 cell 保持 unsupported。报告(2)的统计半径、(3)的费用不确定性和可靠的数值误差分别是什么。
4. 以(4)/(5)处理使用同一 calibration 选择计划的多重比较。要声称完整输入 X 的最优性，还需充分状态依据或(7)；要声称任意网络全局最优，还需有限集合之外的逼近/优化分析。
5. critic/模型/价格/评分换代时绑定新目标和数据来源。既有52案版本合同只有元数据行为资格；真实 collector、critic 拟合、独立 calibration 和 paid owner 接合仍须各有执行证据。
6. calibration 的模型工作、输入读取、矩统计、数值界计算、失败、存储和恢复都属于工作。本文没有替执行器报价，也没有赋予权限。

当前既有训练 bank 和四个反复开发用请求不因本稿获得独立标定资格。当前未知的真实条件误差继续为 null。本文建立的是明确前提下从采样误差到完整递归净值、有限集合选择及基线比较的数学传递链；实际独立样本和误差实现要继续完成。

## 7. 依据与复核

- Wassily Hoeffding (1963), “Probability Inequalities for Sums of Bounded Random Variables”, Journal of the American Statistical Association 58(301), 13–30, DOI https://doi.org/10.1080/01621459.1963.10500830。出版方记录 https://www.tandfonline.com/doi/full/10.1080/01621459.1963.10500830。这里只引用有界集中思想；第2节给出本稿所用特例的证明，其余 NDU 传播、费用和选择推导在本稿内完成。
- 本仓 finite_state_jump_ndu_v1/FINITE_STATE_JUMP_NDU_THEOREM_V2_ZH.md：固定偏好/有界域/有限状态前提的独立理论。本文不把有限计划统计界等同于该连续时间离散极限。
- 本仓 encoder_state_sufficiency_v1/ENCODER_STATE_SUFFICIENCY_V3_ZH.md：充分状态与初态记忆的条件；本稿第5节给出独立的有限反例。
- 本仓 natural_inputs/shared_capture_conditional_selector_v1/README_ZH.md：既有十计划实际结果及经验条件律范围。新稿不修改任何历史结果、样本身份、精度阈值或费用。

独立审阅应核对：随机 cell 数量的条件化；并集常数；经验总体方差；setup 层索引；风险导数中的时间尺度；费用误差每一层的乘积；自适应计划选择所用的统一事件；总变差约定；三个反例；当前 bank 不适用独立标定前提。所有实际实验字段保持未执行。
