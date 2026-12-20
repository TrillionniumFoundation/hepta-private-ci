# 固定 677d 共享连续策略：精确占用量、严格余量外松弛与表示边界

状态：纯保存数据与数学准备；未执行新的 LP、rank、模型、exp/log 或优化。原 normalized 训练负结果、原 κ、原 96×2 配方与当前 HIA 准备均不修改。

## 1. 固定问题和已经完成的事实

输入 original_inputs_v2.zip：670,503 B，SHA256 `74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d`，16 件展开 2,903,455 B。生成器为 `677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8`；32 个底线仍来自 `95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2`。模态顺序 text、image、audio、video。

每个输入有 9 个决策发生、73 个完整叶；共 360 个 action occupancy。旧 112 个等式与 392 个不等式来自原 mapping，不重评分。72 个完整 actor feature 原字有 40 组；8 根彼此可区分，同输入每个首动作的 ± 后继有同一 feature 且相同 reach。

此前一次独立纯保存数据读核完成 39,681 项。SAVED_BASELINE_AUDIT.json 绑定逐 member SHA、全部叶 payload 品质、count/1024、原矩阵、额外 feature alias 与 ratio 行。本轮保留原结果，不重跑。原 leaf_scores 是整数 73；最初把它当集合的只读检查发生 AttributeError，已保存负记录。

## 2. 连续参考与整数执行是不同的策略类

精确实数连续参考为
\[
f_h=(h_{1:16},r,1-r,1,1,1,1),\quad
\ell_{hi}=\tfrac32\tanh(\theta_i\cdot(f_h,1)),\quad
p_{hi}=\frac{e^{\ell_{hi}}}{\sum_j e^{\ell_{hj}}},\quad
q_{hi}=\frac{1+11p_{hi}}{16}. \tag{1}
\]
五个动作均合法，原每个参数词属于 [-4,4]。这不是 Hamilton 的整数 count/16 映射，也不是已认证的 Torch forward。下述 ratio 外包是精确实数 (1) 的必要条件；浮点 backend 只能在另有实际 ratio guard 或误差界时沿用。

由 tanh 范围，所有 p 正且 max p/min p < e³ < 21。纯有理数证明：e ≤ 8/3+(1/24)/(1−1/5)=87/32 < 11/4，故 e³ <1331/64<21；不需要数值调用 exp。

定义闭凸外包 P21={p≥0, Σp=1, p_i≤21p_j，i≠j}。它放松精确 e³ 边界、共同 θ 与参数 box。其 p_min≥1/85、p_max≤21/25，故 q_min≥6/85、q_max≤16/25。可行不等于共享网络可行。

P21 顶点恰有 30 个：对非空真子集 I，I 内 p_i=21/(5+20|I|)，其余为 1/(5+20|I|)。证明：sum 与 pair 约束先保证所有 p>0；紧比值只能连接全局高、低两层。有中间层或无紧比值时，紧约束和 sum 的秩不足 5，可双向微扰；无中间层时完整二部紧约束秩 4，加 sum 唯一得到上述点。q 的仿射变换保顶点。本节没有执行顶点优化。

旧 P50/Hamilton 多面体不能直接替代 P21。D16 的 n_i=1 允许 q_i=1/16，而 (1) 严格大于它；反过来 P21 可有 q_0=29/46>10/16，例如 p=(19,1,1,1,1)/23。两种接口的 law 与梯度不同。

## 3. 固定树的线性占用量外包

令 u_h=(u_h0,…,u_h4)，r_h=Σ_i u_hi。每输入根 r=1；首动作 a 的两个 chance 后继 reach 均为 u_root,a/2。令 v_hi=16u_hi−r_h=11r_h p_hi，则
\[
u\ge0,\quad \sum_i u_{hi}=r_h,\quad v_{hi}\ge0,\quad
336u_{hj}-16u_{hi}-20r_h\ge0\quad(i\ne j). \tag{2}
\]
根 ratio 行为 336u_j−16u_i≥20；后继行为 336u_j−16u_i−10u_root,a≥0。每节点 20 行，共 1,440 行。保留原 360 minmass 与 32 quality 行后，共 1,832 个 ≥ 行。

相同 actor feature 的 sibling 实际 reach 已由 flow 强制相同，故可加 u_plus,a=u_minus,a。旧 public alias 有 40 行；新增非 text 的 120 行，得到 72 flow+160 feature alias=232 等式。不同 reach 的同策略不能直接等同 occupancy；需固定 reach 比例或交叉乘积，本数据恰是同 reach 特例。旧 112 行继续保留。

任一此表域合法 occupancy 可令 q_h=u_h/r_h；当前 minmass 保证实际后继 reach>0。flow 与 leaf chance 重建相同固定树 law。这个双向结论只对可独立选择各 feature 表值的放松成立，不赋予共享 115 参数任意拼接能力。

## 4. 原 κ 已有精确见证，不需要再解宽外包

71 节点为 n=(3,2,2,3,6)，P08_25 根为 (3,2,3,2,6)。取 q=n/16、p=(n−1)/11；每点 max p/min p=5<21。根 u=n/16，后继 u=(n_root,a/32)(n_child/16)。保存核已验证 360 occupancy、232 等式、392 原不等式、1,440 个严格 ratio 行、584 叶概率与 32 原 κ。

该表还属于各 feature 独立的 box4 tanh-softmax 类：v=n−1∈{1,2,5}，取 ell_i=log v_i−(log5)/2。由 log5<2<3tanh4，独立 bias_i=atanh(ell_i/(3/2))∈(-4,4)，softmax=v/11。同 feature 目标表一致。这些独立 bias 不是原共享头，目标 p 也不是保存初始 θ 的连续输出：原 n 来自另一次 Hamilton 映射。

因此原 κ 的 P21 / 独立局部连续类不可行已被明确见证排除；共享 θ 类仍未知。normalized 两组 97 iterates 均未过数值门，不单独证明共享类为空；原负结果全部保留。

## 5. 原底线与数值选择余量是两个问题

令 s_cm=max_73 Q_cm−min_73 Q_cm。8 个 text 行全部 Q=κ=1，由 exact support 证明可行，不要求正余量。其余 24 行 s>0、min Q<κ≤max Q。baseline 8 个 audio 行正 slack，16 个 image/video 行恰为零，故不能通过任何正 raw margin。

定义 a_cml=(Q_cml−κ_cm)/s_cm，先用 Fraction 中心化。因 κ 位于该范围，a∈[-1,1] 且 span=1。完整 physical law 给 C_cm/s_cm=Σ_l π_cl a_cml。记对应 occupancy 行 A_j，由原 leaf chance×a 聚合；不改品质、费用或先验。

十进制意图 δ_dec=1/10¹⁰；原 Python binary64 阈值的精确值为
\[
\delta_{64}=7737125245533627/77371252455336267181195264.
\]
差 δ64−δdec=2752739/755578637259143234191360000000000>0。旧保存审阅用 δdec；16 零行结论对 δ64 相同。新矩阵用 δ64 作为实际阈值的精确有理数对应物，并记录 δdec。

代码比较的是计算所得 C_float 与 δ64，不能把 C_exact≥δ64 称为 bit-for-bit 等价。若另有 |C_float−C_exact|≤η_j，则浮点通过只蕴含 C_exact≥δ64−η_j；排除实际浮点门需用该放宽阈值。反向可靠通过需 C_exact≥δ64+η_j。当前 η_j 未认证，保持 null，不新增误差实测或改变原 floor。

## 6. 最大共同归一化 slack 的固定 LP

令 C_κ={u≥0: Eu=b, Fu≥f} 为上述 occupancy 外包，F 保含全部原 κ。对 d_j=0 或 d_j=δ64/s_j，定义
\[
\tau^*(d)=\max_{u\in C_\kappa,\ \tau\in\mathbb R}\tau,
\qquad A_j u-\tau\ge d_j\quad(j=1,…,24). \tag{3}
\]
它有 360 个非负 occupancy 与 1 个自由 τ、232 等式、1,832+24=1,856 个 ≥ 行。τ*(0)≥0 已有 baseline 见证；精确严格余量对应 τ*(d64)≥0。只有负上界才排除此余量外包，非负结果只涉及局部表，不证明共享头。

C_κ 非空紧；τ 上界为 min_j(max_l a_jl−d_j)，baseline 给有限下界 τ_base=min_j(A_j u_base−d_j)。将 τ 限在该下界以上不改最优值，因此 (3) 取到最大值。这里无需运行优化。

当前没有跨输入 feature alias，可按 8 根分解，每根 45+1 变量、29 等式、229+3 个 ≥ 行；全局 τ*=min_c τ*_c，不能平均弱化输入约束。1/8 只用于原目标的根平均，在这个共同余量 min 中不再乘一次。

## 7. 独立可验的对偶上界

取 y 自由、z≥0、λ≥0，满足
\[
\sum_j\lambda_j=1,\qquad w=E^\top y-F^\top z-A^\top\lambda\ge0. \tag{4}
\]
则
\[
\tau^*(d)\le B=b^\top y-f^\top z-d^\top\lambda. \tag{5}
\]
证明：任意可行 (u,τ) 有 B−τ=u·w+z·(Fu−f)+λ·(Au−d−τ1)≥0。B<0 排除对应精确 margin 外包；可行 primal 的 τ=B 才闭合这个 LP 的全局最优。不限制 active 行数、不套训练 cap128。

拟议程序只构造矩阵、重验已知 baseline、检查外部给定 primal/dual/span 证明；不产生 LP 解，不定价、不优化、不调用 exp/log。缺项或违反精确行时拒绝；资源超限 UNKNOWN，不能称不可行。没有证据时 optimum、shared feasibility、actual float margin equivalence 均 null。

## 8. 共享 115 参数的剩余问题

全 mask=1，每 action pre=w_h·h+c r+d，其中 c=W16−W17，d=b+W17+ΣW18:21。原 box4 的准确像为 |w_hi|≤4、|c|≤8、|d|≤24、|c+d|≤24；最多 18 个有效列。既有 gauge 稿证明其必要充分；未计算实际 40×18 rank。不能给这 90 个坐标各自套 box4 或声称 Adam 轨迹不变。

给定正目标表 p_h 的表示条件是存在共同 (w_i,c_i,d_i) 与各 h 的 softmax 平移 t_h，使
\[
w_i\cdot h+c_i r+d_i
=\operatorname{atanh}((\log p_{hi}+t_h)/(3/2)),\qquad
|\log p_{hi}+t_h|<3/2, \tag{6}
\]
并满足上述参数像多面体。这是非线性共享问题，不是 occupancy LP；有限拟合失败不能证明无解。若目标只要求 32κ，p 表本身还应允许变化，不能因 baseline 表拟合失败便否定所有可行策略。

较窄的完全代数必要条件：baseline 39 个 feature 组 p_1=p_2，唯 P08_25 根 p_2=2p_1。softmax 比值和 tanh 单射强制共同 affine 差 θ_1−θ_2 在前 39 个 reduced feature 向量为零，在特殊向量非零。若有精确 a_h 证明 f_special=Σ_h a_h f_h，就排除共享头精确表示这一 baseline 连续表，甚至不需 box；仍不排除另一张满足 32κ 的表。

FEATURE_DATA.json 保存 40 个 18 维 dyadic 向量、39/1 分组与原 feature words；rank、span 系数、共享可行性均 null。拟议 checker 仅验外部 span 系数的 18 个等式，不自行消元。保存的最近另一根距离没有给出 box4 Lipschitz 反例；两根 r 相同。一般跨 budget 必须用 ||Δh||₁+2|Δr|，不可漏掉 1−r。

## 9. 下一项实现与验收

先构造精确矩阵与检查证据，不再求已知 κ 可行见证。未来求解目标须固定为 (3) 的原 κ / δ64 对应层，保全部原 quality/alias。得到外包负上界才排除理想共享类的必要层；外包可行时，剩余工作是共享参数的验证性可行点或全 box 严格排除，不是仅增加训练步数。

incumbent 可作为独立 lookup/episode 控制层可行锚，但这改变表示和随机接口。D16/Hamilton、连续 q、fine-ticket 的 law/概率条件须分别声明；不能借可行锚授予原共享梯度算法可行性。本轮无新控制层、真实随机源或部署。

准备输入固定 ZIP、保存审阅与 feature 数据及可选 certificate。拟单次输入≤6 MiB、输出≤4 MiB，CPU20/21s、wall25s/alarm28s、AS256MiB；分数输入≤512bit、约分中间≤4096bit、临时整数≤8192bit、受控有理运算≤250,000。ROOT 唯一决定执行。本预算不含未来 LP 搜索，搜索须另冻方法与资源，不能借 checker 派发。
