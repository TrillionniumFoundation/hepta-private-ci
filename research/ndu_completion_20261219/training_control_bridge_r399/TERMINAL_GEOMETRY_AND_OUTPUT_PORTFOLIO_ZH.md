# 固定终值法则的几何、真实输出组合与权重编辑桥接

状态：V2 SOURCE_ONLY；原稿完整保留。新增严格超弦与确定费用接合已作独立纸面复核；未执行模型、候选或后处理，不修改已冻结的一轮训练或接受门。
固定源码依据为 PARENT_ADAPTER_SOURCE.original.json（Git blob 4ce2f1fd0f5f3d2c5869f220bd7497bc6570d93d）。
本文首先研究有限法则上的精确实数函数；实际 FP64 执行仍须单独控制舍入误差。

## 1. 固定法则下的 NDU 是终值向量的凹函数

固定 p_i>0、sum p_i=1，beta>=0、delta>0，令
\[
C=\operatorname{diag}(p)-pp^\top,\quad
\mu=p^\top y,\quad v=y^\top Cy,\quad r=\sqrt{\delta+v}.
\]
终值目标写成
\[
J(y)=p^\top y-\beta\sqrt\delta\,[r-\sqrt\delta].
\]
C 是半正定矩阵，C1=0。直接求导得到
\[
\nabla J=p-\frac{\beta\sqrt\delta}{r}Cy,\qquad
\nabla^2J=-\beta\sqrt\delta\left[
\frac C r-\frac{(Cy)(Cy)^\top}{r^3}\right].
\]
对任意方向 h，半正定内积的 Cauchy–Schwarz 不等式给出
\[
(h^\top Cy)^2\le(h^\top Ch)(y^\top Cy).
\]
因此括号中矩阵的 h 二次型至少为
\[
\frac{\delta}{r^3}h^\top Ch\ge0,
\]
同时至多为 h^\top Ch/r。故
\[
0\preceq-\nabla^2J\preceq\beta C.
\]
这证明固定 p 时 J 对全部实数终值向量全局凹，并给出可计算的平滑上界。
beta=0 时 J 为均值；beta>0 时所有非恒定方向具有负曲率。
恒定平移方向保持精确现金可加性 J(y+c1)=J(y)+c。

这个结论不依赖 beta(U-L)<=1；该条件控制终值坐标上的单调性。
也不能把固定 p 的结论用于动作改变抽样概率却仍冻结 p 的问题。

## 2. 等权128法则的可核优化下界

在 n 个等权原子上 C=(I-11^T/n)/n，所以 grad J 的全局 Lipschitz 常数不超过 beta/n。
对于任意终值改变量 d，
\[
J(y+d)-J(y)\ge \nabla J(y)^\top d-\frac{\beta}{2n}\|d\|_2^2.
\]
证明：沿 y+t d 对梯度积分，使用上一节 Hessian 界。
此外
\[
\|\nabla J(y)\|_2^2=
\frac1n\left[1+\frac{\beta^2\delta v}{\delta+v}\right]
\le\frac{1+\beta^2\delta}{n}.
\]
均值方向与中心化方向正交，给出该精确范数式。
因此 J 对 Euclidean 范数全局 Lipschitz，常数
\[
L_J=\sqrt{(1+\beta^2\delta)/n}.
\]

当前代码的 n=128、delta=1，而 beta=.1 的原 binary64 数值是
b=3602879701896397/2^55。本稿可代入该 b；不把它替换为精确十进制1/10。
这些界针对 training_law.moments 的 rhs，也就是后续 dyadic gate 检查的显式 J；
隐式标量 U 的梯度还含原 denominator，不能把两种梯度直接混同。

## 3. 同模态重建输出组合比终值标量组合多一个可观测项

对固定样本、固定目标 t 和固定掩码/有效长度，令
\[
y_i(r_i)=-a_i-\frac{c_i}{d_i}\|M_i(r_i-t_i)\|^2.
\]
这里 d_i 为正的固定归一化维数。现有 image 用 a=1/4、c=1、d=784；
speech 用 a=1/4、c=1/2、d=该样本有效长度，M 去掉长度之外的坐标。

两个已实际生成、属于同一模态且对应同一个样本的输出 r_i^0、r_i^1 可作
r_i(w)=(1-w)r_i^0+w r_i^1，0<=w<=1。展开平方得到
\[
y_i(w)=(1-w)y_i^0+w y_i^1+A_iw(1-w),\qquad
A_i=\frac{c_i}{d_i}\|M_i(r_i^1-r_i^0)\|^2\ge0.
\]
所以三个逐样本量 y_i^0、y_i^1、A_i 足以定义这一族精确重建分数。
只混合两个 scalar 分数会丢失 A_i 项；A_i 来自真实输出差异，不是额外假设的收益。
该式不允许把文字 token、波形和像素直接相加；混合必须发生在同一输出空间。

若各坐标终值始终位于[L,U]，有
\[
\partial_iJ=p_i\left[1-\frac{\beta(y_i-\mu)}
 {\sqrt{1+v/\delta}}\right]\ge p_i[1-\beta(U-L)].
\]
因此 beta(U-L)<=1 足以保证 J 对终值逐坐标非减。
当前重建分数的共同支持[-9/4,-1/4]宽度2，原 b 满足2b<1。
这时 J 的凹性与坐标单调性共同给出
\[
J(y(w))\ge J((1-w)y^0+w y^1)
\ge(1-w)J(y^0)+wJ(y^1).
\]
证明第一步用 A_iw(1-w)>=0；第二步用固定法则凹性。
当前的 bounded image/speech decoder 输出盒是凸的，输出凸混合仍在对应盒内，
故原重建分数支持保持成立。这里说的是精确混合向量与精确平方评价。

## 3.1 可由保存输出核验的严格超弦下界

仍要求固定同一个 p、beta、delta，且所有端点、逐坐标连接段及实际组合终值
都在同一 [L,U]^n 中。记 D=U-L、DeltaY=y^1-y^0、
Abar=sum_i p_i A_i。沿从标量插值 ybar(w) 到真实输出分数 y(w) 的非负方向积分，
由上一节的坐标导数下界，
\[
J(y(w))-J(\bar y(w))
\ge (1-\beta D)w(1-w)\bar A.
\]
这要求 beta D<=1；两个终值向量均在同一盒内，连接线段也在盒内。

还能量化标量插值本身的凹性余量。由第1节二阶式和
v<=D^2/4，
\[
-\nabla^2J(y)\succeq\kappa C,\qquad
\kappa=\frac{\beta\delta^{3/2}}
 {(\delta+D^2/4)^{3/2}}.
\]
对 y^0 到 y^1 的线段使用这个二阶下界，得到
\[
J(\bar y(w))-[(1-w)J(y^0)+wJ(y^1)]
\ge\frac{\kappa}{2}w(1-w)\operatorname{Var}_p(\Delta Y).
\]
该式也可由 J(y)+(kappa/2)y^T C y 的凹性直接展开证明。
两项相加，令
\[
B=(1-\beta D)\bar A+\frac{\kappa}{2}
       \operatorname{Var}_p(\Delta Y),
\]
则
\[
J(y(w))\ge(1-w)J(y^0)+wJ(y^1)+w(1-w)B.             \tag{P}
\]
B>=0。beta=0 或 DeltaY 为常数时，相应曲率项为零，不另声称严格。
w=1/2 时相对较佳纯质量端点有
\[
J(y(1/2))-\max\{J(y^0),J(y^1)\}
\ge B/4-|J(y^1)-J(y^0)|/2.                         \tag{Q}
\]
故右侧为正是超过最佳端点的充分条件；超端点平均不等于超最佳端点。

当前质量盒 D=2、delta=1 给 kappa=b/(2sqrt(2))>=b/3。
因此可用完全有理的较保守量
\[
B_{\rm rat}=(1-2b)\bar A+(b/6)\operatorname{Var}_p(\Delta Y)
\le B
\]
替代式(P)(Q)中的 B，无需为 kappa 新开根。这里 b 仍是原 binary64
的精确值，而不是 1/10。若 Abar、方差或端点 J 只有外包区间，
必须取共同有效的下界/上界后再检验；不能用浮点近似符号代替。

## 4. 一个真实可解的输出 portfolio 子问题

固定同样本、同模态的 K 个已生成输出，令 W 是概率单纯形的闭凸子集。
每个样本的组合输出 r_i(w)=sum_k w_k r_i^k 对 w 为仿射。
若计入的费用 k_i(w) 是凸函数，定义
\[
\widetilde y_i(w)=-a_i-\frac{c_i}{d_i}\|M_i(r_i(w)-t_i)\|^2-k_i(w).
\]
每个 tilde y_i 对 w 为凹函数。
若整个 W 上有共同支持[L,U]且 beta(U-L)<=1，则 J(tilde y(w)) 为凹函数。
证明：对 w,z 及 alpha，逐样本凹性给出 tilde y(alpha w+(1-alpha)z)
>=alpha tilde y(w)+(1-alpha)tilde y(z)；依次应用 J 的单调性与凹性即可。
W 紧且目标连续时最优组合存在；可用凸优化中的一阶最优性条件求解这个子问题。

这比仅把“多模态”写进效用函数更具体：输出必须真正生成，配对样本、mask、目标和费用须已固定。
它仍只证明这个固定输出字典中的组合最优性。
共享 decoder 权重、语言语义质量、encoder 充分性和动态策略不因此获得全局最优证明。

## 5. 实际费用和调用集合必须进入定义

输出混合部署通常需要运行两个生成器；这与一次权重插值的 forward 是不同执行。
若多出的真实费用是共同确定常数 c，现金可加性使净提升恰等于质量提升减 c。
若费用随机且与样本或质量相关，必须在每个终值内扣除费用后重新计算均值与方差，
不能只扣平均费用而丢弃协方差。

如果 w=0/1 只调用一个生成器、内部点调用两个，费用在端点有跳变，
不能直接套用上一节的连续凸费用假设。可将调用集合视为独立离散动作：
分别求解单生成器动作与固定双生成器动作内的连续组合，再比较各自实际净目标。
在双生成器动作内，即使 w=0 也按已执行的两次调用计费，不能事后免去费用。

现有 training_meter 是工作量旁账，terminal 未扣该账；本稿不把 MAC 或 wall time 直接当作 MSE 效用单位。
只有建立明确、统一的成本换算和实际执行合同后，才可把这些费用纳入原目标。
扣费后的支持可能扩大，beta(U-L)<=1 必须按新的共同支持重新验证。

## 5.1 严格超弦界的确定费用版本

若三个动作分别具有与样本无关的确定总费 c0、c1、cmix，
令 N0=J(y0)-c0、N1=J(y1)-c1，
并定义 e(w)=cmix-[(1-w)c0+w c1]。现金可加性与式(P)给出
\[
N_{\rm mix}\ge(1-w)N_0+wN_1+w(1-w)B-e(w).
\]
特别 w=1/2 时，
\[
N_{\rm mix}-\max(N_0,N_1)
\ge B/4-|N_1-N_0|/2-e(1/2).
\]
所以“再减新增费用 c”的简写，仅在 c 确为这里的 e，或已经证明了
一个覆盖 e 的上界时才成立。两个纯动作费用相同是一个特例；
不能从相同网络结构推断真实墙钟、失败工作或外部费用相等。

若费用随机或与样本相关，上式的确定平移前件不成立。
必须将费用放入逐原子净终值，重新验证共同盒、beta D 门以及
输出组合净函数所需的凹性。这里没有把 Meter 旁账当作已准入价格。

## 6. 从终值几何到权重编辑的条件桥接

令 f(theta) 是同一个固定128原子问题上的终值向量，A=Df(theta)。
对一个权重改变量 Delta，假定可证明
\[
\|f(\theta+\Delta)-f(\theta)-A\Delta\|_2\le R(\Delta).
\]
由第二节的平滑下界与全局 Lipschitz 性，
\[
J(f(\theta+\Delta))-J(f(\theta))
\ge g^\top A\Delta-\frac{\beta}{256}\|A\Delta\|_2^2
-L_JR(\Delta),\quad g=\nabla J(f(\theta)).
\]
证明：先在终值空间评价 f(theta)+A Delta，再用实际余项与 Lipschitz 界。
若 R<=L_f||Delta||^2/2，可进一步得到参数空间的保守二次改进门。
这个条件允许来自启发式或无梯度编辑器的提案；提案的来源不改变验证要求。
A 或 R 尚未建立时，有限差分点上的一致性不能代替全区域余项界。
当前 dyadic 实际终值接受门直接比较已执行的 old/new 法则，避免凭空假设此余项界。

## 7. 下一次真实数据验证接口

一轮原更新不改。使用同次初始/最终 validation/test forward 已产生的输出、
原目标、mask/length、样本顺序、输入身份和参数 generation，构造三个逐样本系数。
保存的 FP64 输出与目标可解释成精确 dyadic 数，再用明确精度的算术建立系数区间；
实际浮点混合和评分与精确多项式之间的舍入误差单独计入。
禁止为补齐初始输出而重训练同一次运行，也禁止根据留出集挑选新的权重后仍称其独立测试。

组合权重如在 validation 上选择，test 仅用于事先声明的一次评价；
两者均已反复用于开发时，称为开发留出集，不能宣称独立总体泛化。
同一128原子训练改善也不自动意味着自然输入总体改善。

HIA可以执行该接口中的逐样本内积、Gram系数、joint-moment归约、区间计算和调用预算。
这些算子有明确输入输出和规模，适合与当前 Python 数学原件逐项核对。
HIA 的执行速度、语义质量及完整训练后端覆盖率仍需各自实测，不能由凹性证明代替。

## 固定源码身份

training_models.py：8586 B，SHA256 815c5c6cbb34422069b2c81c035b26d57b80ba40ae96cebd6a987dac181b85a8。
training_passes.py：5611 B，SHA256 230a6336dbb26fe6f57ab97108d7c2b5c53cc77ea8815de5ec22b6374b6738de。
training_law.py：5339 B，SHA256 ee7afe662a652da78a572a2f752867a5b3e1c7cf82e86c9a978aa596baefe45f。
本稿结论按上文直接推导；它不把既有有限法则源码称为全模态 foundation model。
