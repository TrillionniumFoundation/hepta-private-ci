# 固定 robust96 端点：参考预测、字值、路径律与实际五门

本文只解释已冻结试验，不改变候选、网格、目标、epsilon、五门或 first-feasible 规则；不含新模型、AD、LP、exp/log 或保存数组计算结果。以下是可由本轮完整原件支持的条件性结论。来源身份见 SOURCE_BINDINGS.json，函数对应见 SOURCES.md。

## 1. 参考方向与实际字值

固定512个原训练ID、每输入320个终端历史、eta=5、epsilon=1/512；改变两个 image_refiner bias 共96字，其余参数及冻结上游保持原身份。返回F64权重归一化的 Pstar 与 positive_midpoint 整数律 q+ 是两个不同对象。[S01,S02,S04,S08,S10–S14]

令旧参数字的精确值为 b，保存方向为 z，r=1/16，t_k=2^{-k}，k=0,...,7。定义
\[
u_k=rt_kz,\quad s_k=\operatorname{value}(b_k)-\operatorname{value}(b),\quad e_k=s_k-u_k. \tag{1}
\]
b_k 是 proposed binary64 字，value 是其精确有理值；s 不是一次浮点减法的返回值。零方向保留原字（含 -0）；其余只对 b+u 作一次 RN-even，越半径时至多一次 inward nextafter，最后在实际 s 上核盒及全部2048行。[S14]

原均匀 root 目标的保存参考行为 g；实际 Armijo 使用
\[
p=g\cdot s>0,\quad p/4,\quad p-g\cdot u=g\cdot e. \tag{2}
\]
g·e 可从字值、方向与原 g 精确核算。旧理想方向斜率不能代替 p；2048行资格仍是冻结参考条件，未变成机器 q+ 的导数。[S14–S16]

## 2. 不把全部误差叫作曲率

把改善方向统一为 A=(J,quality,-pixel,-MAC)。A 按实际返回叶值、完整q+律、原评分和root混合定义，无需假设机器映射可微。另指定同一光滑参考 f（原连续图或 MAC 锚定延拓），保存线性系数为 a。没有依据时不能声称保存 AD 系数恰等于实数导数 Df(b)。

若 f 在 b 到 b+s 的线段可微，令 B=A-f 在两端定义，则纯代数恒等式是
\[
\Delta A-a\cdot u=a\cdot e+(Df(b)-a)\cdot s+C_f(s)+\Delta B(s), \tag{3}
\]
其中 C_f=f(b+s)-f(b)-Df(b)·s，ΔB=B(b+s)-B(b)。使用实际 p=a·s 后，
\[
\Delta A-p=(Df(b)-a)\cdot s+C_f(s)+\Delta B(s). \tag{4}
\]
两端可识别左边，不能据此分别识别系数误差、连续曲率、F64图/评分差及Pstar→q+误差。基线 B(b) 已知也不能界增量 ΔB。

只有已证同线段 Hessian、系数误差、paired bridge 界才可给各项预算；当前未提供的界不填零。残差除以 ||s||∞² 是描述量，不是 Hessian 上界。不同 k 的实际 s 不一定严格减半。

## 3. 一个可由保存 moment 分离的非线性项

记两端真实数学 moment 和 CE 为
\[
M_b=\tfrac1{512}\sum_x\sum_\ell q_{b,x,\ell}e^{-5R_{b,x,\ell}},
\quad J_b=-\log M_b/5,\quad y=(M_1-M_0)/M_0>-1. \tag{5}
\]
R 是原F64 reward作为精确实数的值；保存160-bit区间包围M。原源码逐行两角色共用 fresh pair cache，再按固定顺序汇总；不以 mean conditional CE 代 root。[S01,S03,S07]

精确分解为
\[
\Delta J-p=\underbrace{-y/5-p}_{E_M}
+\underbrace{(y-\log(1+y))/5}_{K_{\log}\ge0}. \tag{6}
\]
非负性来自 log(1+y)≤y。K只隔离moment→CE的曲率，不包含叶reward指数变换、参数→叶值曲率等。因此负总残差不能全归因于这一非负项。

若保存区间显式满足 0<L0≤U0、0<L1≤U1，且已有gain区间 G，
\[
Y=[L1/U0-1,U1/L0-1],\quad E_M\in-Y/5-p,\quad K_{\log}\in G+Y/5. \tag{7}
\]
仅有理区间运算，零新exp/log。K区间可与[0,+∞)相交；空交集报告不一致，不能把错误上端改成零。若Y⊂[-a,a]且a<1，还可用
\[
0\le K_{\log}\le a^2/[10(1-a)] \tag{8}
\]
作包含，因为 y-log(1+y) 是 t/(1+t) 的积分、分母≥1-a。此界不是模型Hessian界。cheap拒绝未计算M/G时，这些字段必须缺省或not_evaluated。

## 4. 路径概率移动与叶质量变化

在共同320个历史标签上，对任意保存叶评分 v，
\[
\Delta E[v]=\sum q_0\Delta v+\sum\Delta q\,v_0+\sum\Delta q\,\Delta v
=\sum q_0\Delta v+\sum\Delta q\,v_1. \tag{9}
\]
可逐输入后平均精确复算。不能把交互项同时算入两个主项；换分解顺序会改变归因，这是代数记账，不自动构成独立因果效应。

Pstar_history 由每个返回F64权重除以精确总和后相乘。逐叶恒等式
\[
q_1-q_0=(P_1-P_0)+(q_1-P_1)-(q_0-P_0) \tag{10}
\]
表明 count 差还包含概率本身的变化，不能全称量化误差。P仍不是理想实数参考图的概率。[S02,S10–S12]

TV(P,Q)=sup_A|P(A)-Q(A)|，离散时为半L1。固定 v∈[l,u] 的概率移动项≤(u-l)TV；两端叶值也变时必须保留式(9)的payoff项。output_bytes_qplus_TV按token/整幅图像字/路径费作键；极小像素改变也能使字键分离，它不是pixel误差或验收阈值。[S02,S05]

对同一固定reward，若span(R)≤S、TV(P,Q)≤δ，则
\[
|\operatorname{CE}_P(R)-\operatorname{CE}_Q(R)|
\le\log\{1+\delta(e^{5S}-1)\}/5. \tag{11}
\]
证明：moment绝对差≤δ(exp(-5min R)-exp(-5max R))，每个moment≥exp(-5max R)，再界比值取log。共同固定context混合不再乘512。该式只界同reward的law差；数值exp/log界需另记成本，本文没有执行。

## 5. 本模型的 pixel 与 MAC 可作更精确的隔离

原冻结上游门要求两端 p0/pt/actor0/actor1 概率字与counts、h/初始图像、叶标签/费用/索引相同。I后的T只改token，不改图像；I_i与IT_ij使用同一image和pixel error。[S02,S04,S08]

令c为整数count，Q=2^52，w_i=c_p0,i c_a0,i,I/Q²，v_ij=c_p0,i c_a0,i,T c_pt,ij c_a1,ij,I/Q⁴。完整叶集与逐叶pixel字一致性核过后，
\[
\Delta E[pixel\mid x]=\sum_iw_i\Delta e_{I_i}+\sum_{ij}v_{ij}\Delta e_{TI_{ij}}. \tag{12}
\]
actor2 STOP/T与pit token分配严格抵消，因为条件counts之和仍是Q。pixel升高不能直接解释为I→IT增多；quality/correctness随token变化，不自动享有此抵消。

完整叶MAC依次为STOP6080、T9568、TI14496、I11296、IT14496。源码已逐行核
\[
\Delta M_x=\frac{3200}{Q^3}\sum_i c_{p0,i}c_{a0,i,I}
(c^1_{a2,i,T}-c^0_{a2,i,T}). \tag{13}
\]
这是物理概率下的期望注册Linear MAC，不用效用risk tilt。[S08]

从保存F64字精确归一 π_bi=p_bi,T/(p_bi,STOP+p_bi,T)，保留同一upstream q+权重w，令
\[
\Delta M_{\rm norm}=3200\sum_iw_i(\pi_{1i}-\pi_{0i}). \tag{14}
\]
则ΔM_actual−ΔM_norm只隔离actor2整数分配误差。至多两个正支持时reserve-one midpoint给 |c_T/Q−π_T|≤3/(2Q)，单支持精确；两端三角不等式得
\[
|\Delta M_{\rm actual}-\Delta M_{\rm norm}|\le(9600/Q)\sum_iw_i. \tag{15}
\]
无需同一quantization cell。比较原始p_T投影时，还须单列normalized−raw变化。ΔM_norm−c_saved·s不能单独叫曲率：c_saved是原锚定延拓系数，未证明它等于F64-normalized端点映射的实数导数。

## 6. reward 舍入与 context 风险折扣

令τ=value(float(5e-6))，m为整数叶MAC，q为保存F64 quality。原reward先实际F64乘减，不假设恰等于q−τm。逐叶定义δ_score=R−q+τm，则
\[
\Delta E[R]=\Delta E[q]-\tau\Delta E[m]+\Delta E[\delta_{\rm score}]. \tag{16}
\]
均可从叶数组精确复算，零新模型/exp；它不涵盖image生成或pixel评分的其他F64差异。[S03]

若C_x=-log(M_x)/5，则
\[
\Pi=\overline C-J=D_{\rm KL}(u\|w)/5\ge0,\quad
w_x=u_xM_x/\bar M,\quad\Delta J=\overline{\Delta C}-\Delta\Pi. \tag{17}
\]
证明：log(u_x/w_x)=log(bar M)-log(M_x)，取u平均。由保存 mean_conditional_net_CE_gain−root_net_CE_gain 得ΔΠ区间，零新exp/log；不能沿用旧64或mixed96其他候选的数值比例。root增加不要求每个条件CE、正确率或像素同时改善。

## 7. 固定 epsilon 的实际鲁棒分类必须保留全部顶点

本轮五门不增加第六个选择门。另作保存值分类时，对signed harm h=(-quality,pixel,MAC)，
\[
S_h=(511/512)\overline{\Delta h}+(1/512)\max_x\Delta h. \tag{18}
\]
有限context污染集合内hard非增等价S_h≤0。扫描全部512输入，不只旧最大输入。该集合包含均匀律，因此均匀hard已失败就足以排除实际鲁棒hard通过。

令N_i=(511/512)bar M_1+M_1i/512，D_i=(511/512)bar M_0+M_0i/512>0；对两端使用同一个context权重，最差root gain为
\[
-\log(\max_i N_i/D_i)/5. \tag{19}
\]
任意污染权重是顶点凸组合；相应ratio是按正D_i重新加权的顶点ratio凸组合，故极值在顶点。不能分别优化两端context分布后冒充paired gain。

只判严格符号可不用新log：
\[
\max_i(N_i-D_i)
=(511/512)\overline{\Delta M}+\max_i\Delta M_i/512<0. \tag{20}
\]
保存两端moment区间直接包围各差；全上端<0足以证明严格正，某下端≥0排除全顶点严格正，其余保留未决。若已求得正比值上界 r_U，则 G_worst≥−log(r_U)/5≥(1−r_U)/5；最后一个保守数值下界仅用有理运算，r_U<1 时严格正。要直接评估精确最差值或更紧的−log比值包含，才需另记向外log成本。cheap拒绝没有moment，不可据此反填root结论。

## 8. 对成功和失败分别能说什么

G=[g_lo,g_hi]是实际root gain的160-bit包含，p>0。五门原样为g_lo>0、quality≥0、pixel≤0、MAC≤0、g_lo≥p/4。[S13,S15,S16]

- g_hi≤0排除严格root改善；g_lo≤0<g_hi只是尚未证实严格改善。false gate不总等于真实下降。
- g_hi<p/4证明Armijo不满足；g_lo<p/4≤g_hi时未获证实。通过只给当前存储步p−ΔJ≤3p/4，不给全邻域bridge/曲率界。
- cheap门基于完整512行精确有理均值，失败是所定义均值指标真实违反；CE/Armijo此时保持null/not_evaluated。
- 五门通过还需父子结果、role恢复、来源/运行库身份、保存库和实际H0/双EOF闭合。模型局部表与外层失败不能互相覆盖。
- 八步全拒只拒这八个固定字值点，不证明无方向或更小步收敛。first-feasible不是网格最大gain或最低计算成本。
- hard参考余量为0时，没有paired remainder界就不能保证非零有限步。若实际signed改善ΔA≥a·s−E，hard充分条件为E≤a·s，root Armijo为E0≤3p/4；未知E不是0。
- 通过仅涉及原512训练context、固定参数/偏好/预算/完成语义及有限entropic目标；不等于未曝光holdout、全模态训练加速、一般递归NDU、共享θ全局最优或全动态Bellman残差闭合。

全部负项、未计算项、失败成本、not_run后继原样留下。诊断解释固定选择，不反向修改门、网格或借USPS重选半径。
