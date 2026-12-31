# 一般时钟形状下的正 Green 积分、半线尾与状态弱误差

状态：独立纯数学推导。依赖已审 R18 固定参数模型及 b648eab6a6f50d3cd557733480c1595c17cb6bdb 的范围修订。此次新增模型求值、ODE、核求积、参数搜索和科学执行均为 0。本文件不修改 R17/R18 源，不代替后续数值资格。

降阶、Green 比较、正积分和插值本身是经典方法；这里核对它们与同一物理时钟、确定不应期及完整状态接口的组合。

## 1. 参数与常数时钟比较

固定
\[
\beta,D,s,\alpha,q,a,h>0,\quad |\vartheta|<1,\quad
\kappa(x)=s(1+\vartheta e^{-\alpha x}),\quad x\ge0.
\]
记
\[
\kappa_-=s(1-|\vartheta|),\quad\kappa_+=s(1+|\vartheta|),\quad
\gamma_\pm(q)=\sqrt{\beta^2+4Dq\kappa_\pm},\quad
\lambda_\pm(q)=\frac{\gamma_\pm(q)-\beta}{2D}>0,
\]
及 \(r_+(q)=(\beta+\gamma_-(q))/(2D)=\beta/D+\lambda_-(q)\)。
固定 q 时省略其自变量。以下允许正、零、负 \(\vartheta\)。

操作时间扩散为 \(Z_u=x-\beta u+\sqrt{2D}W_u\)，到0杀死。物理时间为 \(\int\kappa(Z_u)du\)。因此
\[
G_q(x,dy)=E_x\int_0^{\tau_0}
e^{-q\int_0^u\kappa(Z_v)dv}1_{\{Z_u\in dy\}}du.
\tag{1}
\]
对正 integrand 逐路径比较得 \(0\le G_q(x,y)\le G_-(x,y)\)，其中 \(G_-\) 的常杀死率为 \(q\kappa_-\)。连续密度使测度比较成为逐点比较。

常数核的稳定形式为
\[
G_-(x,y)=\frac1{\gamma_-}
\begin{cases}
e^{-r_+(y-x)}(1-e^{-\gamma_-x/D}),&y\ge x,\\
e^{-\lambda_-(x-y)}(1-e^{-\gamma_-y/D}),&y\le x.
\end{cases}
\tag{2}
\]
故 \(G_q\le1/\gamma_-\)。物理时间核仍为 \(K_q(x,y)=\kappa(y)G_q(x,y)\)。

## 2. 可计算的活动尾与完整 reset 尾

对 \(L\ge x\)，
\[
\tau_L(x):=\int_L^\infty K_q(x,y)dy
\le\frac{\kappa_+}{\gamma_-r_+}
e^{-r_+(L-x)}(1-e^{-\gamma_-x/D})
=:\overline\tau_L(x).
\tag{3}
\]
它与
\(\kappa_+(e^{r_+x}-e^{-\lambda_-x})e^{-r_+L}/(\gamma_-r_+)\)
完全相等，但不先形成指数增长大数。正指数差需要经审阅的 \(-\operatorname{expm1}\) 或等价严格包围，不能默认宿主浮点误差为0。

另有精确质量界 \(\tau_L(x)\le(1-L_q(x))/q\)。可取合法上界的较小者，不以事后归一化代替尾界。

记 \(d=e^{-qh}, B=1-dL_q(a)\)。当 \(L\ge\max(x,a)\) 时，
\[
\int_L^\infty\mathscr K_q(x,y)dy
\le\overline\tau_L(x)+\frac{L_q(x)d}{B}\overline\tau_L(a).
\tag{4}
\]
从已有年龄 \(z<h\) 出发的尾界为
\[
e^{-q(h-z)}\frac{\overline\tau_L(a)}B.
\tag{5}
\]
式(5)使用 \(\mathscr K_q(a,\cdot)=K_q(a,\cdot)/B\)。讨论 Markov 步 \(T_q=q\mathscr R_q\) 时，这些占据时间尾还须乘 q。

分母的等价表达
\[
B=(1-d)+d(1-L_q(a))
\tag{6}
\]
避免直接相减两个接近1的数；加项正性、实际包围与舍入仍需验证。已有年龄不能换成 fresh 活动初态。

## 3. 对数斜率夹界

令 \(v>0\) 为 R18 衰减解，\(L_q(x)=v(x)/v(0)\)，
\(\rho(x)=-v'(x)/v(x)\)。
对 \(x\ge t\)，强 Markov 性及操作时间首达比较给
\[
\frac{v(x)}{v(t)}=E_xe^{-qT_t},\qquad
e^{-\lambda_+(x-t)}
\le\frac{v(x)}{v(t)}
\le e^{-\lambda_-(x-t)}.
\tag{7}
\]
取右导数得
\[
0<\lambda_-\le\rho(x)\le\lambda_+.
\tag{8}
\]
由原齐次方程，
\[
\rho'=\rho^2+\frac\beta D\rho-\frac qD\kappa.
\]
利用 \(D\lambda_\pm^2+\beta\lambda_\pm=q\kappa_\pm\)，
\[
|\rho'|\le q(\kappa_+-\kappa_-)/D=:R_1.
\tag{9}
\]
这里没有从 Green 值比较推出导数比较；斜率界来自独立的首达比较和微分方程。

## 4. 不形成增长解的正积分

降阶表达可重写为
\[
G_q(x,y)=\frac1D\int_0^m
\frac{v(x)}{v(t)}\frac{v(y)}{v(t)}
e^{-\beta(y-t)/D}dt,\qquad m=\min(x,y).
\tag{10}
\]
所有比值和指数因子均在 (0,1]。被积函数 w 满足
\[
0\le w\le1/D,\quad
w_t=(2\rho+\beta/D)w,\quad
|w_{tt}|\le C_2/D,\quad
C_2=2R_1+(2\lambda_++\beta/D)^2.
\tag{11}
\]
于是等长子格 \(\eta=m/J\) 的复合中点法有
\[
|G_q-\text{midpoint sum}|
\le m\eta^2C_2/(24D).
\tag{12}
\]
m=0 时积分精确为0。节点若用严格区间求值，先做正权区间和，再加积分余项，最后与已证非负区间及(2)相交。单调左右矩形也直接给正上下和，但阶较低；后续预算须事前选择。

(10)避免先算巨大 u 和极小 v 再相乘。若用 R17 级数计算比值，仍要验证实际 b、A、x、分母正性和截断域。R17 固定65项（j=0..64；余项从第65阶起）的资格不能扩为任意 \(q=n/t\)。

### 4.1 正对角递推

设 \(J(x)=D G_q(x,x)\)。则
\[
J'=1-(2\rho+\beta/D)J,\quad J(0)=0.
\]
相邻坐标间有精确递推
\[
J(x_{j+1})=A_jJ(x_j)+B_j,
\tag{13}
\]
\[
A_j=\left[\frac{v(x_{j+1})}{v(x_j)}\right]^2
e^{-\beta\Delta_j/D}\in(0,1],\qquad
B_j=\int_{x_j}^{x_{j+1}}
\left[\frac{v(x_{j+1})}{v(t)}\right]^2
e^{-\beta(x_{j+1}-t)/D}dt\ge0.
\]
这是线性方程的精确积分，不要求另跑 ODE。对
\(c_\pm=2\lambda_\pm+\beta/D=\gamma_\pm/D\)，
\[
e^{-c_+\Delta_j}\le A_j\le e^{-c_-\Delta_j},\quad
\frac{1-e^{-c_+\Delta_j}}{c_+}\le B_j
\le\frac{1-e^{-c_-\Delta_j}}{c_-}.
\]
已有 J 误差不被真 A 放大；A/B 求值和存储误差另计。非对角核为
\[
G_q(x,y)=
\begin{cases}
(J(x)/D)[v(y)/v(x)]e^{-\beta(y-x)/D},&x\le y,\\
(J(y)/D)[v(x)/v(y)],&x\ge y.
\end{cases}
\tag{14}
\]
可与 R19 的分离核 prefix/suffix 结构组合；本文没有实现或测量该结构。

## 5. 完整核对有界读出的平滑界

令完整状态读出 \(f=(f_A,f_R)\) 有界，
\(M=\|f\|_\infty\)，\(F=T_qf=q\mathscr R_qf\)。

对 y>x，起点导数为
\[
\partial_xG_q=-\rho(x)G_q+
D^{-1}[v(y)/v(x)]e^{-\beta(y-x)/D};
\]
对 y<x 只有第一项。再对 reset 项求导，得
\[
F_A'(x)=-\rho(x)F_A(x)
+\frac qD\int_x^\infty\kappa(y)\frac{v(y)}{v(x)}
e^{-\beta(y-x)/D}f_A(y)dy.
\tag{15}
\]
积分因子恒等式
\((e^{-\beta y/D}v')'=(q/D)\kappa e^{-\beta y/D}v\)
给出
\[
\frac qD\int_x^\infty\kappa(y)\frac{v(y)}{v(x)}
e^{-\beta(y-x)/D}dy=\rho(x).
\tag{16}
\]
无穷端项由(7)–(8)消失。因此(15)是质量均为 \(\rho(x)\) 的两个有界读出之差：
\[
|F_A'|\le2\lambda_+M.
\tag{17}
\]
已有年龄公式直接给
\[
F_R'(z)=q(F_R(z)-f_R(z)),\qquad |F_R'|\le2qM.
\tag{18}
\]
有界可测输入时，年龄导数按几乎处处理解；积分式给 Lipschitz 代表。输出两端按图粘合。

收缩性遂给所有 k≥1 的共同界
\[
\operatorname{Lip}_A(T_q^kf)\le2\lambda_+M,\qquad
\operatorname{Lip}_R(T_q^kf)\le2qM.
\tag{19}
\]
常数不随 k 累乘，但 q=n/t 增大时仍可能很大。

活动方程还给二阶弱导数界
\[
|F_A''|\le2M(\beta\lambda_++q\kappa_+)/D.
\tag{20}
\]
年龄二阶界需要输入的年龄导数：
\[
|F_R''|\le q(2qM+\operatorname{Lip}_R f).
\tag{21}
\]
对 \(T_q^kf,\ k\ge2\)，可用 \(4q^2M\)。这些逐边界可用于正线性插值，但不自动覆盖原终端读出的不光滑点，也不是已证全局二阶收敛。

## 6. 固定同一生成元的 q0 改进

事前定义
\[
f=T_{q_0}^2g=(q_0\mathscr R_{q_0})^2g,\qquad
q_0>0,\quad g\in C_0(E),\quad M=\|g\|_\infty.
\tag{22}
\]
同一生成元的 resolvent 相互交换，故
\(T_q^kf=T_{q_0}[T_q^kT_{q_0}g]\)。
中括号范数≤M。对所有 k≥0，
\[
\operatorname{Lip}_A(T_q^kf)\le2\lambda_+(q_0)M,\qquad
\operatorname{Lip}_R(T_q^kf)\le2q_0M.
\tag{23}
\]
时间随机化误差仍是
\[
\|T_{n/t}^nf-P_tf\|_\infty\le2q_0^2t^2M/n.
\tag{24}
\]
这避免以 q=n/t 的增长常数控制每个未来读出。两次预平滑是额外工作，且 f 与原 g 是不同目标。

交换性仅适用于同一固定生成元、同一坐标和 reset/refractory 规则。不同参数段一般不交换，实际近似矩阵也不能自动当作可交换。

## 7. 正有限体积与非尾弱误差

对保留区间建立活动 cell 与年龄 cell，代表点最大距离为 \(\delta_A,\delta_R\)。图上粘合点必须使用同一语义：A0=R0，Rh=Aa。不能把活动0当成额外 fresh 状态，或把年龄h当成仍处于不应期的独立节点。

真 Markov cell 概率非负、总和1。活动 x 初态的年龄 cell [l,r] 概率为
\[
\frac{L_q(x)}B(e^{-ql}-e^{-qr}).
\tag{25}
\]
已有年龄 z 的第一段与 [z,h] 取交集，再加以 \(e^{-q(h-z)}\) 加权的活动 a 完整行，不能清空年龄。

对两边 Lipschitz 常数 \(L_A,L_R\) 的读出 g，真 cell 行及代表点读出的非尾一步缺陷≤
\[
\epsilon(g)=\max(L_A\delta_A,L_R\delta_R).
\tag{26}
\]
因此任意有界终端 f，所有 k≥1 的真实未来读出共享
\(\epsilon_*=2\|f\|_\infty\max(\lambda_+(q)\delta_A,q\delta_R)\)。
n 步从保留节点出发的非尾误差≤
\(\epsilon(f)+(n-1)\epsilon_*\)，其中终端 f 的 Lipschitz 常数须已知。证明是有限行链误差递推和近似前缀/精确后缀望远镜，不使用全 C0 原子投影范数收敛。

对于(22)，k=0 也受(23)控制，n 步非尾误差≤
\[
2nM\max(\lambda_+(q_0)\delta_A,q_0\delta_R).
\tag{27}
\]
均匀 midpoint cell 宽为 \(\Delta_A,\Delta_R\)，且锚点细分后仍有 \(\delta_A\le\Delta_A/2,\delta_R\le\Delta_R/2\) 时，变为
\[
nM\max(\lambda_+(q_0)\Delta_A,q_0\Delta_R).
\tag{28}
\]
整格宽和代表半径不可混用；跨越图粘合点的 cell 须先按边拆分。

初始分布若也量化，另计其作用于 \(T_q^nf\) 的误差及初始尾；初态已在合法节点则没有此项。两次预平滑若数值实现，其误差和成本另计；\(Q_{q_0}^2g\) 不是自动等于精确 f。

若实际存储行非负、行和精确为1，且相对真 cell 行的 L1 误差逐行≤\(\epsilon_P\)，则 n 步另加 \(n\|f\|_\infty\epsilon_P\)。读出编码、矩阵运算和最终舍入另列。可从严格 cell 包围中寻找非负、行和1的实际存储见证并核对 L1 误差；“中点再归一化”不自动证明正确。固定格式未找到见证时应拒绝。

## 8. 两种尾处理必须分别计费

(3)是给定起点的尾质量；靠近截断顶端的行可以有显著尾概率，不能把小起点尾界当作所有行的统一小数。

### 8.1 尾返回 L：记录投影链的每次访问

令活动 y≥L 全部投影到合法活动节点 L，保留其后继续演化。记投影为 \(\Pi\)、\(Q_q=T_q\Pi\)，并定义
\[
w_L=T_q1_{\{A,y\ge L\}},\qquad
U_0=0,\quad U_{j+1}=w_L+Q_qU_j.
\tag{29}
\]
从初始律 μ 出发，\(\mu U_n\) 是投影链 n 次转移的期望尾访问次数，可大于1，至多 n。它不是首次逃逸概率。

对(22)的平滑目标，不要求 g 紧支撑，尾读出差总是≤2M。于是状态误差≤
\[
2nM\max(\lambda_+(q_0)\delta_A,q_0\delta_R)+2M\,\mu U_n.
\tag{30}
\]
这由同一望远镜逐步保留 \(Q_q^jw_L\) 得出。实际数值 U 需要自己的行权和累计舍入包围，不能拿近似点值当严格上界。

若原 g 活动部分在 x>R0 为0、R0≥a，且 L>R0，则可显著收紧未来尾读出。对 \(0<q_*<\min(q,q_0)\)，
\[
|T_q^kf(x)|\le
M\min\!\left\{1,
\left(\frac{q_0}{q_0-q_*}\right)^2
\left(\frac q{q-q_*}\right)^k
e^{-\lambda_-(q_*)(x-R_0)}\right\}.
\tag{31}
\]
证明：观察时刻是两次 rate-q0 指数等待及 k 次 rate-q 等待之和，独立于真实路径；要看到 g 的支撑，必须先从 x 命中 R0。指数 Markov 不等式和(7)给(31)。

固定 \(q=n/t,\ n\ge1\)，选择
\[
q_*=\min(q_0/2,1/(2t)).
\]
两次 q0 的 mgf 因子≤4；对 k≤n，Bernoulli 不等式
\((1-1/(2n))^n\ge1/2\) 给另一个因子≤2。因此所有 k≤n、x≥L 共享
\[
|T_q^kf(x)|\le M\rho_L,\qquad
\rho_L=\min\{1,8e^{-\lambda_-(q_*)(L-R_0)}\}.
\tag{32}
\]
尾原坐标和代表 L 都受此界，故(30)的尾项可换为
\[
2M\rho_L\,\mu U_n\le2Mn\rho_L.
\tag{33}
\]
预平滑 f 通常不紧支撑；紧支撑假设必须施于原 g，并保留(31)中的两次 q0 因子。

### 8.2 吸收记账态：一次未来值费

另一种近似把 y>L 放入吸收态 †、规定其读出为0。若
\(B_{L,n}\ge\sup_{0\le k\le n,x>L}|T_q^kf(x)|\)，
沿此近似链的首次入尾事件互斥，总概率≤1，故全部尾缺陷（含初始尾）≤一次 \(B_{L,n}\)。对(22)及上述支撑条件，可用 \(B_{L,n}=M\rho_L\)。

这是不同的近似过程：真实状态空间的概率流入额外记账态，并非真实负漂移过程远端永久死亡。不能同时使用“返回 L”的动力学和“首次吸收一次”的费用。R19 若使用返回节点，应使用(29)–(33)，不能套吸收态预算。

对未预平滑、但自身活动部分在 R0 后为0的有界 f，同理有
\(B_{L,n}\le\|f\|_\infty\min(1,2e^{-\lambda_-(1/(2t))(L-R_0)})\)。
一般非紧支撑目标需要自己的远尾读出余量。

## 9. 组合与开放的实施条件

若用(22)固定平滑目标，可将时间项(24)、状态项(27)/(28)、相应尾项、初始量化、真实行权 L1 误差和实际舍入相加。两次预平滑的计算/编码误差必须另计。

正性与质量守恒不消除状态误差。固定 q0 的改进控制了未来读出斜率，但 n 次累积及时间误差仍有实际权衡。分离核 prefix/suffix 可以减少一次应用的运算阶，不能代替严格求积、存储及误差预算。

下次实现须冻结：允许 q/参数与原 0F1 域的关系；正比值、对角 cell 积分的严格包围；真实非负行和见证；初始/终端读出、q0 和尾策略；固定 n、网格、误差门和拒绝条件；全部原语、求积、行权及算术调用上限。本文未选择或运行新面板，也未声称数值全空间误差已经闭合。
