# 独立 exact-real Phase II v2：递归 NDU 与可行更新

状态：READY_FOR_ROOT_REVIEW_NOT_EXECUTED。这是不依赖尚不存在的实际 Torch 三原件的新分支；原 v1 和未知 H stage 原身份保留。作者未运行新科学计算、求解器、模型、AST 或候选导入。原 index3 的实数质量见证与独立复核为 ROOT 已完成的前序结果。

## 固定问题和主目标

保持原677d checkpoint的叶级物理输出、原95899质量下限、8输入等权分布、原公开信息划分及叶终值中已扣除的费用。每个输入73叶，原公开continuation划为7组，不能按内部actor feature另造filtration。

同一个头共享根law r和子law c。每阶段q=(1+11p)/16，P15为max(p)≤15 min(p)。这个两阶段子类已有原115参数box4的精确实数实现：W16=R−C，W17=−(R−C)，b=C，其余W=0。原32质量行仍全部验收，8条常数text行保持精确零。

原局部递归值由
\[
(1+\beta\Delta t)y+c\Delta t\,y^3
=m-\alpha v,\qquad m=\sum_i\pi_i x_i,\quad v=\sum_i\pi_i(x_i-m)^2
\]
确定。全局目标分别为每个profile的 \(J=(1/8)\sum_{\text{context}}R_{\rm root}\)，没有额外数据混合效用层，也不平均三种profile。

| 原profile | α | β | c | Δt | 本次角色 |
|---|---:|---:|---:|---:|---|
| mean | 0 | 0 | 0 | 1/8 | 同起点、同 maxiter/ftol/射线菜单的对照优化 |
| recursive_mean_variance | 1/4 | 0 | 0 | 1/8 | 固定第三评估 |
| implicit_cubic_q8over9 | 1/4 | 1 | 1/8 | 1/8 | 主NDU优化 |

两次搜索各有自己的输出参数，固定顺序 mean 后 implicit，最后在所有候选上分别报告三个profile。逐profile均为 maxiter80、ftol1e−12、13条射线；25 CPU 秒 / 40 wall 秒是整个进程共享总预算，不能说每个profile各获25 CPU秒。相对index3的改进与相对原Hamilton16 incumbent的改进分开判断。

mean−variance对概率通常不是凹函数，双阶段质量可行集也不是一般凸集。因此SLSQP仅产生有限局部提案；“全局NDU”描述目标聚合范围，不声称已经找到全局最优。

## 八自由度和合法提案

每阶段使用 \(z_i=\log(p_i/p_4)\), \(i=0,\dots,3\)，第五logit固定0。softmax先产生p，再给q；所有有限数值提案均有正law与原底票，避免暂时越出q单纯形使递归评价非法。

P15等价于每阶段20条有序差 \(z_i-z_j\le\log15\)，共40条。数值约束使用binary64 log15；最终将五个softmax binary64值转为Fraction后精确归一。若精确P15因舍入略越界，沿uniform到该提案的有理射线作保存可审的修复。最终目标和质量按修复后的q重算。

固定额外实施缓冲 \(\gamma=\tau_{\rm index3}/16\)，24活跃质量行要求
\[
E[Q_{cm}]-\kappa_{cm}\ge\delta_{64}+s_{cm}\gamma,
\]
其中s为原73叶质量范围，δ64为原binary64的1e−10精确值。原κ不变；γ是此次有限搜索预声明的实施缓冲。对每个context分别，未来实际law与候选在固定相同质量support上的叶分布TV≤γ，才可利用已有质量TV界推出原κ保持；仅8输入混合law的TV≤γ不够。搜索此更窄可行集不提供原完整问题的最优性结论。

## 叶分布和完整伴随

根STOP有 \(\mu_0=r_4\)。其它叶i的首动作a、子动作b给出
\[
\mu_i=h_i r_a c_b,\qquad
h_i=1/2\ {\rm(子STOP)},\quad h_i=1/4\ {\rm(子继续终叶)}.
\]
公开组G的总质量为 \(W_G=\sum_{i\in G}\mu_i\)，局部值 \(y_G=R(\phi_i;\mu_i,i\in G)\)，在函数内部按W_G归一。根值为 \(R(\phi_0,y_G;\mu_0,W_G)\)。

对任一局部节点，令
\[
D=1+\beta\Delta t+3c\Delta t\,y^2,\quad
A_i=x_i-\alpha x_i^2+2\alpha mx_i,\quad
\bar A=\sum_i\pi_i A_i,\quad S=\sum_i w_i.
\]
则
\[
\frac{\partial y}{\partial x_i}=
\frac{\pi_i[1-2\alpha(x_i-m)]}{D},\qquad
\frac{\partial y}{\partial w_i}=\frac{A_i-\bar A}{S D}.
\]
叶i∈G的敏感度为
\[
\eta_i=
\frac{\partial R_{\rm root}}{\partial W_G}
+\frac{\partial R_{\rm root}}{\partial y_G}
 \frac{\partial y_G}{\partial\mu_i}.
\]
第一项来自进入公开分支的总概率，第二项来自组内条件law，必须同时保留。根STOP仅取根weight导数。这与已验证的recursive_ndu_adjoint原定义一致。

softmax链式为
\[
\partial_{z_j}q_a=(11/16)p_a(\mathbf1_{a=j}-p_j),
\]
从而
\[
\partial_{z^R_j}\mu_i=h_i c_b\,\partial_{z^R_j}r_a,\qquad
\partial_{z^C_j}\mu_i=h_i r_a\,\partial_{z^C_j}c_b.
\]
最终 \(\nabla J=(1/8)\sum_c\sum_i\eta_i\nabla\mu_i\)。质量梯度以同一叶质量导数乘原中心化质量 \((Q-\kappa)/s\)。代码预声明两profile×两方向×两步长的有限差分检查；它验证新坐标链实现，不替代数学推导。

## 精确整段可行回退

每次搜索只取一个返回端点，经exact P15修复后，预声明考察
\[
q(t)=(1-t)q_0+tq_1,\qquad
\lambda\in\{1,1/2,\ldots,1/4096\}.
\]
P15在q中是线性条件 \(240q_j-16q_i-14\ge0\)，故整个线段保持。质量条件为精确二次式 \(g(t)=At^2+Bt+C\)。对整个前缀 \([0,\lambda]\) 必须检查：

1. \(g(0)\)；
2. \(g(\lambda)\)；
3. 当A>0且 \(0<-B/(2A)<\lambda\) 时的内部顶点值。

仅两个端点非负不足以保证中途可行。所有32原质量行及24实施缓冲行均按上述最小值判断，不能跳过内部点。

严格可行初值保证存在正步长：因 \(g(t)\ge C-t(|B|+|A|)\) 对0≤t≤1成立，取足够小的有理t可保留任意严格余量。此存在性不保证有限13点菜单中必有非零改进。若菜单未得到合格进展，就保留index3并报告负结果，不自动加大迭代或换起点。

数值选择在index3及整段合格候选中，取该profile的最大binary64目标；选定后做精确递归区间比较。区间不分离则不能宣布严格改进，亦不再换次选候选重试。

## 精确递归区间和原R复用

所有最终leaf law、quality与φ=reward_q32_raw/2^32均为Fraction。固定精确权重下，α≤1/2且x∈[0,1]保证
\[
\partial_{x_i}(m-\alpha v)=\pi_i[1-2\alpha(x_i-m)]\ge0.
\]
隐式左侧严格递增，因而逐个子效用单调。取子区间全部下端/全部上端后分别评价，构成有效外包。

复用原recursive_event_ndu的hvalue、inverse_interval、aggregate与80-bit二分，不降低精度。mean、mean−variance直接精确有理递归；implicit原a=9/8、b=1/64，逆函数斜率≤8/9。区间按原7组、根节点、8输入平均逐层传播。R.START只一次设本driver的START（stdlib imports后），原100秒合作守卫保留，外层预算更短。

候选J下界大于index3的J上界，才称固定子类中的严格改进。对固定原Hamilton16 incumbent另作law参考比较。未运行的实际Torch同law比较留在原v1，不在本分支预填。区间未分离表示严格差异未知，不由binary64符号代替。

## 独立 exact-real 前门

程序复用原8999 B伴随源作为原字前缀；原ZIP、index3、POLYNOMIALS、独立核验与原R固定身份。源、INPUT与PROCESS均为具体可审件，无实际Torch结果、F32参数片或ROOT_NORMAL依赖。保存catalog reader只调用原unpack_bundle、admit_catalog、masses，不调用其main、Torch导入或forward。

每个profile的候选与 index3 精确实数law、固定原Hamilton16 incumbent分别比较。总4策略×3profile×8context，使用原R共768次aggregate。输入中的baseline leaf law由固定原整数counts精确重建；它是比较参考，不由这一身份宣称其属于连续box4类。

这里的策略类是原固定生成核和固定公开filtration下、参数box4的精确实数连续头：
\[
q=(1+11\,\operatorname{softmax}(1.5\tanh(Wx+b)))/16.
\]
两阶段P15构造是该类的可实现子类。更大的原连续类上界也包含此子类。原Hamilton16执行类、实际F32连续law、fine64 law均不能由名称自动纳入此理论类。若未来对具体同stage law逐项验出P16，可另据实现引理桥接；此处没有相应实际新law。

所有trace、提案修复、13点整段质量最小值、精确最终区间和normal terminal必须保留。这不是encoder/decoder联合训练、真实随机源成本、泛化或全模型最优性的证明。原Torch stage超时与SSH中断的未知状态不因本分支执行而改变。

## 全局松弛上界与可报告的最优性间距

局部NDU满足 \(a y+b y^3=m-\alpha v\)，其中 \(a=1+\beta\Delta t\ge1\)、\(b,\alpha,v\ge0\)。因此 \(0\le R\le m/a\)。在原两层公开图上，逐组乘回各组的到达概率再应用根层不等式得到
\[
U_c\le \frac{\mu_{c0}\phi_{c0}}a+
       \frac1{a^2}\sum_{i>0}\mu_{ci}\phi_{ci}.
\]
对mean和MV，a=1；对implicit，a=9/8。这保留同一个原公开图、原终值和费用，不能用于改变encoder/decoder后产生的新叶价值。

原leaf law已写成每个叶的chance乘一个occupancy变量。因此上式的8输入平均是原360维occupancy u上的线性函数 \(c^\top u\)。把它放到已有原质量约束与共享根必要条件的LP松弛中，就得到本固定生成核上原box4精确连续共同神经策略类的有效上界；本Phase II的P15/实施缓冲子类被该松弛包含。它可以与候选的精确NDU区间下端组成可核的gap，但风险项被丢弃，所以上界可能不紧。

无需把floating dual当作精确可行。对 \(Eu=e,\ Fu\ge f,\ u\ge0\)，取任意有理y与非负有理z，定义
\[
d=E^\top y-F^\top z-c,\qquad
\epsilon_c=\max_{j\in\text{context }c}(-d_j)_+.
\]
原每个context的占用总量满足
\[
\sum_{j\in c}u_j=1+(1-u_{\rm root,STOP})\le2.
\]
故对所有可行策略都有
\[
c^\top u\le e^\top y-f^\top z+2\sum_c\epsilon_c.
\]
这里c向量已经含1/8全局权重，修复项不再另乘1/8。此式来自直接弱对偶和原流守恒，可在有理算术中检查；不需要相信求解器的success标志。独立upper-LP准备仅取已核coupled矩阵的E、F及u≥0，不取A、tau、δ64或γ加强行；所以包含原κ可行类。后继应冻结目标系数和对偶符号、保留独立新求解器预算及全部原件，再报告上界减同profile候选下界。当前只完成推导，没有新增LP调用或数值上界。
