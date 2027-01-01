# 输出组合语义、有限 HCSN 控制与 NDU 极限

状态：V2 根据独立数学审阅补齐路由条件、共同值域、完整策略误差和执行规则；没有新增数值实验，待独立差分审阅。本文区分随机路由与共同实现的输出组合，并对有限可观察 CTMC 给出存在、比较、反馈取得和离散误差证明。

## 1. 文献与原实现

Merton (1969)研究财富预算和连续时间多资产选择；Duffie–Epstein (1992)研究递归效用及 Bellman 刻画。[R1,R2] 这些结构可作为参照，但不自动赋予文本、声音、图像、视频以财富自融资或资产可加性。

本文使用仓库 moment_ndu.rs 的实际方程：
\[
 H_\Delta(u)=(1+\rho\Delta)u+\lambda\Delta\log\cosh u
 =\mu-\beta\Delta(\sqrt{1+V/\Delta}-1)+\Delta r.
 \tag{1}
\]
它是非线性方差率聚合器。R2 的经典 Brownian SDU 条件不是此具体公式和一般跳跃模型的现成证明；R2 §7.1 也没有闭合任意混合跳跃模型。以下有限状态结果直接证明。

## 2. 随机路由的顶点最优性

固定当前可用历史，取 beta>=0、Delta>0 且 H 严格递增。动作 i 对应 continuation Y_i，均值 mu_i、二阶矩 s_i；先抽 I~a，然后仅实现 Y_I。要求选中分支的条件律 Law(Y|I=i,当前可用历史) 就是声明的固定分支律；路由不能借用未观察的共同场景来改变该律。a 在单纯形上，r(a)=sum a_i r_i，则
\[
 \mu(a)=\sum_i a_i\mu_i,\quad
 V(a)=\sum_i a_i s_i-\left(\sum_i a_i\mu_i\right)^2.
 \tag{2}
\]
V凹。g(v)=beta*Delta*(sqrt(1+v/Delta)-1)在v>=0上递增且凹，g∘V也凹。因此 S(a)=mu(a)-g(V(a))+Delta*r(a)凸，并有
\[
 S(a)\le\sum_i a_i S(e_i)\le\max_i S(e_i).
 \tag{3}
\]
H逆严格递增，所以至少一个单一动作最优。无需各 Y_i 独立。强制份额约束会改变可行顶点。

这允许随时间与状态切换模态，也允许一个任务最终生成多模态；它排除的是在上述条件下把随机路由概率本身解释为产生内部多元化收益的权重。

## 3. 共同实现的组合是另一个问题

若同一次共同随机环境产生向量 X，组合 continuation 真的是 Y(a)=a^T X，r(a)为仿射费率，令 mu=E[X]、Sigma=Cov(X)，则
\[
 S(a)=a^T\mu+\Delta r(a)
 -\beta\Delta\big(\sqrt{1+a^T\Sigma a/\Delta}-1\big).
 \tag{4}
\]
Sigma>=0，sqrt(Delta+a^T Sigma a)是附加一个固定坐标的欧氏范数，故风险罚项凸，S凹。若Sigma在单纯形切空间正定且beta>0，则严格凹并至多有一个最优组合；它可以处于内部。

记 z=sqrt(1+a^T Sigma a/Delta)，风险 Hessian 为
\[
 \beta\left(\frac{\Sigma}{z}
 -\frac{(\Sigma a)(\Sigma a)^T}{\Delta z^3}\right)\succeq0,\qquad
 \|\nabla^2g\|\le\beta\|\Sigma\|.
 \tag{5}
\]
后一界没有多余的1/Delta。对任意切向d，Cauchy–Schwarz给
(d^T Sigma a)^2<=(d^T Sigma d)(a^T Sigma a)，所以正定时严格性来自 z^2-a^T Sigma a/Delta=1。H逆的单调性足以保持argmax，无须声称H逆复合后仍凹。

现有 exact allocation core 的均值、协方差与根式KKT属于式(4)的有限代理；history adapter中的离散动作选择属于式(3)的控制菜单。一个菜单动作可以代表完整的多模态资源分配向量，不能把菜单概率与向量分量混为一谈。

X_i 必须是在同一任务、同一信息与同一随机情景下可组合的贡献。把多个独立分类精度随便加权，或分别采样后伪造协方差，不满足这个语义。跨模态互补、竞争、解码同步若导致非线性终止效用或非线性生成元，需按真实模型重新求解。

## 4. 有限受控 HCSN 的实数方程

设可观察状态数有限且非零，动作集合非空有限，每个动作有行约定生成元 Q^a，退出率<=Lambda；r_i^a∈[-R,0]。固定rho>lambda>=0、beta>=0、M>0，满足
\[
 \beta M\le1,\qquad R\le\rho M-\lambda\log\cosh M.
 \tag{6}
\]
定义
\[
 \Gamma_i^a(v)=\sum_{j\ne i}q_{ij}^a(v_j-v_i)^2,
\quad F_i(v)=\max_a\{(Q^av)_i+r_i^a
 -\beta(\sqrt{1+\Gamma_i^a(v)}-1)\}
 -\rho v_i-\lambda\log\cosh v_i.
 \tag{7}
\]
终止条件g∈[-M,0]^N的价值方程为 u_t+F(u)=0，u(T)=g。这里的状态必须属于策略可见信息；潜在物理状态不能未经滤波就作为可选择动作的索引。

## 5. 存在、比较与反馈取得

记k=rho-lambda>0。对固定动作，非对角偏导为
\[
 \partial_{v_j}F_i^a
 =q_{ij}^a\left(1-\frac{\beta(v_j-v_i)}
 {\sqrt{1+\Gamma_i^a(v)}}\right)\ge0,\quad j\ne i.
 \tag{8}
\]
各偏导的行和为 -rho-lambda*tanh(v_i)<=-k。盒内统一 Lipschitz 常数可取
\[
 L_F=2\Lambda(1+\beta M)+\rho+\lambda.
 \tag{9}
\]
有限动作的逐坐标最大值保持局部 Lipschitz 和非对角单调性。

以逆时间s=T-t写v'=F(v)。在上边界v_i=0，漂移、费率及负风险项均<=0。在下边界v_i=-M，令D_i=(Q^av)_i>=0，则Gamma_i<=M D_i且
sqrt(1+Gamma_i)-1<=Gamma_i/2，所以漂移减风险>=D_i(1-beta*M/2)>=0。结合式(6)，F_i>=0。盒[-M,0]^N不变，Lipschitz ODE因此有唯一全局解。

对两个解v,w，取达到正最大差d=v_i-w_i的坐标，并选在v处取得max的动作a。由于F_i(w)>=F_i^a(w)，沿w到v的线段积分，利用非对角导数非负、每个差<=d及行和<=-k，可得上右导数D^+d<=-k d。交换v,w处理负差，得到
\[
 \|v(s)-w(s)\|_\infty\le e^{-ks}\|v(0)-w(0)\|_\infty.
 \tag{10}
\]
同样的首次接触比较给出序保持性。

每个确定的可测 Markov 反馈pi(t,i)固定相应动作行，产生统一Lipschitz的Caratheodory ODE，也满足同一不变域。最大Hamiltonian解是每个固定反馈方程的上解，比较得u^pi<=u。按有限动作的固定索引处理ties，a*(t,i)可测且逐点达到式(7)的max；u也满足此反馈方程，唯一性给u^a*=u。故最优反馈在声明的有限可观察 Markov 控制类中精确取得。

这不是一般部分观测博弈的策略取得证明；扩展到该问题须把可用信息、条件律与历史状态构造另行闭合。若各动作只以Q和r的凸混合随机化，Gamma也对混合线性，控制项是凸函数，因此该放宽仍有原动作顶点最优解。

在时间齐次情形，盒上任一正时间流映射按式(10)严格压缩。Banach不动点及流的交换律给出唯一平衡v_infty，F(v_infty)=0；有限期终止影响按e^(-kT)衰减。因此无限期有限状态问题也有唯一有界平衡及达到最大值的静态反馈。

## 6. 时间一致性与显式误差常数

先用精确转移P_Delta^a=exp(Delta Q^a)，不包括count或浮点误差。式(1)对continuation单调，其均值减风险偏导和为1；H'_Delta>=1+k*Delta，故一步压缩C_Delta=(1+k*Delta)^(-1)。式(6)保证常数边界-M、0不变。

对0<Delta<=1，令
\[
 B=\Lambda M+R+\rho M+\lambda\log\cosh M+
 \beta(\sqrt{1+\Lambda M^2}-1).
\]
||u_t||∞<=B，u_t的Lipschitz常数<=L_F B。Markov半群收缩和||Q||∞<=2Lambda给
\[
 P_\Delta^a u(t+\Delta)=u+\Delta(u_t+Q^a u)+R_E,\quad
 \|R_E\|_\infty\le A\Delta^2,\quad
 A=\tfrac12L_FB+2\Lambda B+2\Lambda^2M.
 \tag{11}
\]
固定f=u(t)，Var_P(f)=P[(f-f_i)^2]-(P[f-f_i])^2，半群二阶余项给
|Var_P(f)-Delta*Gamma_i(f)|<=3Lambda^2 M^2 Delta^2。
P(X_Delta≠i)<=Lambda*Delta；沿f到u(t+Delta)的线段，
d Var(f_s)/ds=2E[(f_s-Ef_s)(u(t+Delta)-f)]，其绝对值<=4Lambda*M*B*Delta^2。
因此
\[
 |\mathrm{Var}_{P_\Delta^a}(u(t+\Delta))/\Delta-\Gamma_i^a(u(t))|
 \le K_V\Delta,\quad K_V=3\Lambda^2M^2+4\Lambda MB.
 \tag{12}
\]

sqrt(1+x)的导数<=1/2。令K=A+beta*K_V/2。精确u代入隐式一步方程的残差<=K*Delta^2；H逆给局部值误差<=C_Delta*K*Delta^2。n=T/Delta个完整时间步、相同终止条件时，
\[
 e_n\le \frac{K\Delta}{k}(1-C_\Delta^n).
 \tag{13}
\]
这是一阶时间近似证明，不含模型、count或F64误差。

若每步还有统一观测律TV误差delta、费率误差epsilon_r及完整数值误差epsilon_num，令L=M+beta*M^2/2。两端递推在每一层及每一可行动作处的 continuation 必须处于同一盒[-M,0]；近似模型也须满足相应单调性和容量条件。若采用盒投影，投影后的实际数值误差由epsilon_num覆盖；精确盒投影对盒内真值不扩大已有误差。于是
\[
 e_n\le C_\Delta^n e_{\rm terminal}
 +(1-C_\Delta^n)\frac{C_\Delta(K\Delta^2+L\delta+\Delta\epsilon_r)
 +\epsilon_{\rm num}}{1-C_\Delta}.
 \tag{14}
\]
所有局部误差必须覆盖同一历史下全部可行动作；未知项不取零。最优值误差本身不足以给出已选策略的性能差；完整策略需要以下同一执行语义的比较。

### 6.1 完整策略与实际保持控制

对固定动作a和任意终止向量f∈[-M,0]^N，记Psi_Delta^a(f)为在整个长度Delta区间保持动作a、用式(7)固定动作方程计算的精确递归值。记T_Delta^a(f)为式(1)及P_Delta^a的离散备份。固定动作流也具有相同B、L_F和不变盒；把式(11)–(12)用于此流，得到统一于f、a的局部误差
\[
 \|\Psi_\Delta^a(f)-T_\Delta^a(f)\|_\infty
 \le C_\Delta K\Delta^2.
 \tag{14a}
\]

完整网格策略pi在时刻t_k观察状态i后选a=pi(k,i)，在[t_k,t_(k+1))内保持该a。区间内状态跳变时仍保持已选a；必要时将保持中的a加入可见记忆。这明确了网格策略在连续过程中的执行方式，并未将区间内每次跳变后的重新最优化混入其评价。

记U^pi为该完整保持策略的精确连续时间递归值，Uhat^pi为同一策略在近似网格上的评价。每一步按初始状态选择Psi_Delta^a或T_Delta^a的一行，统一压缩和式(14a)仍成立；模型、费率和数值误差逐层加入，因此式(14)同样给出||U^pi-Uhat^pi||∞<=e_n。上一部分则给出连续时间最优值U*与近似网格最优值Uhat*的误差<=e_n。

如果所选完整策略满足已核验的网格规划差Uhat*-Uhat^pi<=epsilon_plan，则
\[
 0\le U^*-U^\pi
 \le |U^*-\widehat U^*|
 +(\widehat U^*-\widehat U^\pi)
 +|\widehat U^\pi-U^\pi|
 \le2e_n+\epsilon_{\rm plan}.
 \tag{14b}
\]

这同时要求最优递推与所选完整策略递推的统一误差，而不是只核一个根节点的最优值。若实际执行改用不同的控制保持、观测时钟或费用规则，应对那个执行模型重新建立相应误差项。

## 7. 固定 count 精度不能无限细分时间

选定的 native count 投影使用每行T_c=2^29的固定最大余数网格，Y个观测给delta_count<Y/(2T_c)。这是该投影的选择；原生moment算子一般只要求正总数<=10^9，并不强制每个调用使用2^29。式(14)中的稳态count误差项可能达到
\[
 \frac{LY}{2kT_c\Delta}.
 \tag{15}
\]
Delta缩小时它会增大。要保持一阶时间总误差，需delta_count=O(Delta^2)，或T_c按足够速度增长；当前总计数上限不允许任意增长。对K*Delta/k与式(15)的上界平衡，可得候选尺度sqrt(LY/(2KT_c))，仅是此误差上界的平衡，不是实测最优步长。

反例：两状态链0以正速率ell跳到吸收态1。一步真实概率p=1-exp(-ell*Delta)。若p<1/(2T_c)，最大余数投影把该跳转count舍为0。于是固定总时长、不断细分Delta时，近似链最终永远不跳，真实链仍有正跳转概率。固定count精度本身不会继承连续极限。

这个Delta趋零的论证检验的是固定网格机制。现有原生profile实际将Delta限制在[10^-8,10^6]，没有实现任意小时间步。损失小概率事件在其有限允许范围内也会出现：ell=1/16、Delta=2^-26时，p<ell*Delta=2^-30=1/(2T_c)，而2^-26>10^-8。这里只给解析反例，没有执行海量时间步实验。

uniformization误差、发射律/观测频率、NDU的Delta与物理时钟也必须一起控制。每个极小Delta都重新给一次固定信息量的独立观测，并非自动具有有限创新方差率；这种信息时钟需另行建模。

## 8. 现有物理核与工程解释

joint_feedback模型用列约定。eta=0时，状态(0,0),(1,0),(0,1),(1,1)转为行约定：
\[
 Q=\begin{pmatrix}
 -1&1/2&1/2&0\\
 h_{00}&-h_{00}-1/2&0&1/2\\
 h_{10}&0&-h_{10}-1/2&1/2\\
 0&h_{11}&h_{01}&-h_{01}-h_{11}
 \end{pmatrix}.
 \tag{16}
\]
h∈[0,1]给退出率Lambda<=2。eta非零是计数倾斜矩阵，不能当概率生成元。这是现有两细胞模块；更大细胞网络、连续相位、first-passage/reset边界、部分观测须另有状态和边界合同。

整体状态包括encoder初值/信念、HCSN/cell记忆、模态生成进度、资源余额和已观察反馈。动作表示同一次生成的资源/联合输出方案。任务模态要求、跨模态一致性、费用进入可行集合及终止效用；策略仅用可观察信息。

critic须受终止任务结果与真实递归目标约束。WSP可用连续参数方向和误差界，再经有界动作/count投影得到计划；离散投影不能当作精确可微权重。训练方向到真实策略改善还须连接式(14)及规划误差。

各源码分别承担joint-mass/critic方向、uniformization、dyadic端点、native count和两轮策略。串联必须共享语义、时间、成本合同，以及真实条件律、数值误差和独立任务评价。

HIA适合整数投影、cell ABI、工作预算与布局路径；实际u128乘加、F64 NDU能力须按opcode/verifier/机器结果核验，语言选择不替代训练证据。

## 9. 原始参考与范围

[R1] Robert C. Merton (1969), “Lifetime Portfolio Selection under Uncertainty: The Continuous-Time Case”, The Review of Economics and Statistics 51(3), 247–257. DOI: https://doi.org/10.2307/1926560 。原文读取：https://r.jordan.im/download/investing/merton1969.pdf 。

[R2] Darrell Duffie and Larry G. Epstein (1992), “Stochastic Differential Utility”, Econometrica 60(2), 353–394, Appendix C with Costis Skiadas. DOI: https://doi.org/10.2307/2951600 。作者公开原文：https://people.bu.edu/lepstein/files-research/SDU1992.pdf ，已核§6与§7.1。

新增公式是针对当前仓库NDU的本轮推导，不把文献引用当成新增命题已通过独审的替代。PDF不复制入交付包；源码依据由SOURCE_BASIS_V2绑定。V1正文与独立审阅保留在history_v1；本稿待独立差分审阅，没有新增科学执行或一般全模态网络训练收敛声明。
