# 周期有限状态近似的 NDU 障碍方程收敛：两个条件定理

状态：新条件证明，SOURCE_ONLY。没有新 native/model、采样、矩阵求逆、求根、训练、provider 或有限数值菜单执行。本文补全的是一个明确的周期模型；不将真实预算、reset、first-passage 或多模态语义数据悄悄改成周期状态。

## 1. 固定的目标和前件

令空间为d维平坦环面 T^d，终点T>0固定，动作集合A为非空紧致度量空间（有限动作是特例）。b(t,x,a)、sigma(t,x,a)、r(t,x,a)联合连续且有界，b和sigma对x一致Lipschitz（sigma使用Frobenius范数）；r对x有一致连续模。时间与空间均以实际声明的单位计量。theta固定，本文不对训练参数变化求导。

STOP值G在[0,T]×T^d连续，|G|<=G0，终端g(x)=G(T,x)。|r|<=R0，G0、R0均为非负有限常数。rho>=|lambda|、beta>=0均为固定有限常数。定义
\[
c(u)=\rho u+\lambda\log\cosh u,\quad
h_\Delta(u)=u+\Delta c(u),\quad
\Psi(z)=\beta(\sqrt{1+|z|^2}-1).
\tag{C1}
\]
c非减且全局Lipschitz，h'_Delta>=1、h_Delta(0)=0，逆函数存在并为1-Lipschitz。

目标采用proper粘性算子
\[
\min\{V-G,\ -V_t-H(t,x,V,DV,D^2V)\}=0,\quad V(T,x)=g(x),
\tag{C2}
\]
\[
H(t,x,u,p,X)=\sup_{a\in A}
\{b\cdot p+\tfrac12\operatorname{tr}(\sigma\sigma^\top X)
+r-\Psi(\sigma^\top p)\}-c(u).
\tag{C3}
\]
显示为max(G-V,V_t+H)=0时，必须仍按(C2)的proper子/超解约定解释；不能翻转矩阵符号却沿用同一测试不等式。

时间网格t_n=nDelta，NDelta=T，Delta下降至0时N上升至无穷，每个网格仍有有限步数。固定8层而只缩小Delta会使总时钟趋于0，不是本定理；本文没有修改原8层+setup的实际合同。

### 1.1 正的局部空间插值

空间网格间距h下降至0，I_h是线性、常数保持的正权局部插值，权重和1，使用距评价点至多Ch的节点。对每个光滑周期psi，
\[
\|I_h(\psi|_{\text{grid}})-\psi\|_\infty=o(\Delta).
\tag{C4}
\]
标准周期多线性插值可用h^2=o(Delta)满足。只有“插值误差趋零”不够；这里要求相对于真实一步时钟趋零。

### 1.2 正的有限分支转移

每个(t_n,x_i,a)给有限分支p_l>=0、sum p_l=1和位移eta_l；它们不依赖待求的价值数组。均匀于t,x,a：
\[
\max_l|\eta_l|\longrightarrow0,\quad
E\eta=b\Delta+o(\Delta),\quad
E(\eta\eta^\top)=\sigma\sigma^\top\Delta+o(\Delta),
\tag{C5}
\]
且二阶Taylor余项期望为o(Delta)。一个明确足够构造是
\[
\eta_l=b\Delta+\sigma\sqrt\Delta\,\xi_l,\quad
E\xi=0,\quad E\xi\xi^\top=I,\quad \max_l|\xi_l|<\infty.
\tag{C6}
\]
固定噪声维度m时，可取xi=±sqrt(m)e_j、每支概率1/(2m)。环面加法作周期解释；小步局部坐标唯一。一般Markov核也可用，但必须满足(C5)及余项条件；大跳核不能仅凭形式矩一致替代。

每支先取确定的插值继续值
\[
Y_l=I_h U^{n+1}(x_i+\eta_l).
\tag{C7}
\]
然后在噪声分支l上计算均值和方差。不能把插值节点权重展开为另一随机law，再假称仍有相同的噪声概率下界。

### 1.3 动作逼近

A_Delta为非空有限子集或直接采用A的sup。对每个光滑测试函数，要求离散动作sup与A的sup的**一步值差**为o(Delta)，对相关紧集一致。紧致A、稠密有限网格、b/sigma/r关于a的一致连续性，加上(C5)关于a的一致性，是充分构造。只给固定动作逐点极限不足以交换sup与极限。真值数组上的数值动作求解误差另按§8控制。

## 2. 两种离散算子和结论

对固定分支概率p，令
\[
R_\Delta^p(Y)=\mu-\Delta\beta(\sqrt{1+v/\Delta}-1),
\mu=\sum p_lY_l,\ v=\sum p_l(Y_l-\mu)^2.
\tag{C8}
\]
一阶段继续算子为
\[
T_{\Delta,h}^aU(x_i)=h_\Delta^{-1}
\{R_\Delta^{p(t_n,x_i,a)}(Y)+\Delta r(t_n,x_i,a)\}.
\tag{C9}
\]
从U^N_i=g(x_i)反向定义
\[
U_i^n=\max\{G(t_n,x_i),\sup_{a\in A_\Delta}T_{\Delta,h}^aU^{n+1}(x_i)\}.
\tag{C10}
\]

**定理A：无概率floor的截断扩展。** 令K0=G0+TR0。假定存在K>K0且2beta K<=1。将(C7)替换为Y_l=P_K(I_hU)(x_i+eta_l)，P_K(s)=max(-K,min(K,s))。则(C10)在全体价值数组上单调、非扩张，实际离散值满足|U_i^n|<=G0+(T-t_n)R0<K，截断在实际数组上不活动。其局部正插值、时间分段常值延拓一致收敛到(C2)唯一连续粘性解。

**定理B：统一噪声概率下界。** 不加截断，也不要求2beta K0<1。假定所有非零噪声分支概率在所有网格、状态和动作上均>=p_*>0；beta=0或确定转移单列。足够小Delta满足
\[
\beta^2\Delta(1-p_*)/p_*\le1,
\tag{C11}
\]
则(C10)在全实域单调、非扩张，同样有K0稳定界，并一致收敛到(C2)同一唯一解。概率下界针对先插值后的噪声分支，不针对可任意小的插值权重。

定理是声明条件下的数学结果。下面给出从全局单调、真实轨迹、局部测试到终端和比较原理的全部接合；没有声称已执行该网格或获得实际神经模型的收敛证书。

## 3. 单调性证明

对p_i>0，
\[
\partial_{Y_i}R_\Delta^p
=p_i\left(1-\frac{\beta(Y_i-\mu)}{\sqrt{1+v/\Delta}}\right),
\qquad \sum_i\partial_{Y_i}R_\Delta^p=1.
\tag{C12}
\]
零概率分支的导数为0。对定理A，全部Y在[-K,K]，|Y_i-mu|<=2K。由2beta K<=1，所有偏导非负。共同凸盒中沿线积分给该盒上的单调性和无穷范数1-Lipschitz；P_K与正插值均全局单调且1-Lipschitz，所以扩展后的(C9)在所有数组上有相同性质。h_Delta^{-1}、动作sup及固定G的max保持这些性质。

定理B使用一个更强的全实域估计。对0<p_i<1，把其余原子的条件均值记为m_-、方差记为v_-。全方差分解给
\[
v=p_i(1-p_i)(Y_i-m_-)^2+(1-p_i)v_-
\ge\frac{p_i}{1-p_i}(Y_i-\mu)^2.
\tag{C13}
\]
因此对任意实数向量Y，
\[
\frac{|Y_i-\mu|}{\sqrt{1+v/\Delta}}
\le\sqrt{\frac{1-p_i}{p_i}\frac{v}{1+v/\Delta}}
\le\sqrt{\Delta\frac{1-p_i}{p_i}}.
\tag{C14}
\]
(C11)使(C12)全局非负。其和为1，沿任意实线段积分即得全实域单调和1-Lipschitz。p_i=1时Y_i=mu、v=0，R=Y_i，毫无步长限制；beta=0时R为期望，同样不需要(C11)。所有实际正概率均>=p_*，但p_*不能只在一个访问状态或一个动作验证。

固定p中有至少两个正概率时，条件beta^2Delta(1-p_i)/p_i<=1对每个正概率原子成立，是全实域单调的充要条件。必要性取Y_i=M、其余0：
\[
\partial_{Y_i}R
=p_i\left[1-\frac{\beta(1-p_i)M}
{\sqrt{1+p_i(1-p_i)M^2/\Delta}}\right].
\tag{C14a}
\]
若beta^2Delta(1-p_i)>p_i，任何
\[
M^2>\frac{\Delta}
{(1-p_i)[\beta^2\Delta(1-p_i)-p_i]}
\tag{C14b}
\]
即给负偏导。具体p_i=1/4、beta=Delta=1、M=4时，mu=1、v=3、偏导恰为-1/8。反之(C14)证明边界等号也非负；有限M时实际分母还使界更严格。外层h_Delta^{-1}严格递增，不会修复该负偏导。因此(C11)不是任意安全系数，但它的必要性结论针对全实域，不是某个已核有界值盒。

常数floor是简单充分前件；也可用随Delta变化的全局正概率下界p_*(Delta)，只要(C11)对每一网格仍成立。若另有值跨度W，两种偏差界可合并为 beta min(W,sqrt(Delta(1-p_*)/p_*))<=1。不能由学习law的“严格正”推断已获得统一floor。

## 4. 稳定性和实际截断不活动

两条路线都已有相应全局算子的单调性、非扩张；原风险R满足R(c1)=c，路线A的截断扩展也对|c|<=K保持此常值。设下一层所有值位于[-M,M]，其中M=G0+(T-t_{n+1})R0。常值比较给R(Y)介于-M和M之间；加入Delta r后绝对值至多M+Delta R0；h_Delta^{-1}不增大绝对值，STOP也受G0约束。反向归纳得
\[
\|U^n\|_\infty\le G0+(T-t_n)R0.
\tag{C15}
\]
定理A中此界严格小于K；正插值的凸性保证每个(C7)也严格位于(-K,K)，故实际轨迹从未被P_K改变。不能倒过来以“某条轨迹未剪裁”证明全局单调性；全局单调已由§3独立证明。

当beta>0且2beta K0=1时，不能选择本定理A要求的严格K；该路线明确不涵盖该边界。定理B并列提供另一充分条件，而非把边界悄悄视为严格情形。

## 5. 局部一致性：包括插值、常值扰动和截断

对C^{1,2}周期测试phi，(C4)–(C6)和Taylor余项控制给
\[
E Y=\phi+\Delta(\phi_t+\mathcal L^a\phi)+o(\Delta),\quad
\operatorname{Var}Y=\Delta|\sigma^\top D\phi|^2+o(\Delta).
\tag{C16}
\]
这里插值误差要求在固定光滑时间族上一致。第二式可从phi与phi^2的两次展开相减得到，因为
L^a(phi^2)-2phi L^a phi=|sigma^T Dphi|^2。插值扰动为o(Delta)，测试值有界，所以二阶矩的扰动也为o(Delta)。余项对全部动作一致。

由h'_Delta>=1，T^a phi趋向phi。把隐式等式准确移项后除以Delta，而非对一次数值root作假设，得到
\[
\frac{T^a_{\Delta,h}\phi-\phi}{\Delta}
\to \phi_t+\mathcal L^a\phi+r-\Psi(\sigma^\top D\phi)-c(\phi).
\tag{C17}
\]
对任意常数m_Delta趋向0，同样有(C17)以测试phi+m_Delta成立；常数保持插值使均值中的m精确相消，方差不变。不能把m_Delta除以Delta当作必须趋零的额外误差。结合§1.3，动作sup的极限就是phi_t+H。

定理A仅需(C17)在|phi(t0,x0)|<K的接触处成立。由严格margin，选一个邻域使phi及phi+m_Delta都在(-K,K)内。核最大位移趋零且插值节点距分支位置至多Ch，故对足够细网格，接触点的**每个动作、每个分支、全部插值节点**都在该邻域内。P_K在该一步测试上完全不活动。phi在远处可被修改为超过K的值，并不影响这个局部结论。

这一步不能由“实际离散解没被截断”代替。它使用的是严格K-K0、所有分支的局部性、插值节点局部性，以及测试函数自身连续性。若允许未控制的大跳，局部inactive论证不成立，须另证远处截断影响为o(Delta)。

## 6. proper障碍的半松弛上下极限

对网格值定义上半松弛极限bar U与下半松弛极限under U；(C15)使两者有限，且under U<=bar U、均不小于G。下面先在0<t<T证明，t=0的端点由§7的辅助时间延拓处理。

令bar U-phi在(t0,x0)有严格局部最大0。把phi在邻域外平滑抬高到大于全体离散值的统一界，便可选全网格最大点(t_k,x_k)，以及m_k=U_k-phi趋向0。于是所有下一层节点满足
\[
U^{n_k+1}\le\phi(t_{n_k+1},\cdot)+m_k.
\tag{C18}
\]
定理A用扩展算子的全局单调性，定理B直接用原算子的全局单调性。若bar U(t0,x0)>G(t0,x0)，对应离散点最终处于严格继续区，因而
\[
0\le
\frac{\sup_a T_k^a(\phi+m_k)-[\phi(t_k,x_k)+m_k]}{\Delta_k}.
\tag{C19}
\]
由§5取极限，phi_t+H>=0，即proper继续残差-phi_t-H<=0。若bar U=G，则(C2)的第一个分量已经为0。因此bar U是(C2)的粘性子解。

令under U-phi有严格局部最小0。把phi在远处平滑降低，取得全网格最小点及m_k，下一层节点满足反向的(C18)。无论STOP是否活动，离散递推总有U^n>=sup_a T^a U^{n+1}。单调性给
\[
0\ge
\frac{\sup_a T_k^a(\phi+m_k)-[\phi(t_k,x_k)+m_k]}{\Delta_k}.
\tag{C20}
\]
所以phi_t+H<=0；同时under U>=G。两个proper分量均非负，under U是粘性超解。特别在STOP点，不能把继续不等式丢掉或误写成相反方向。

选择全局接触点所用的远处平滑修改只改变测试函数，不改变离散数据或实际值。定理A仍由§5保证局部所有分支不触发截断；定理B不需要截断。这里已经分别验证子解、超解和障碍，不是以“满足Barles条件”一句代替它们。

## 7. 终端条件与唯一性比较原理

### 7.1 终端屏障

不能只用“把终端数组设成g”来证明临近T的极限。取光滑周期g_epsilon使||g_epsilon-g||<=epsilon。G连续且G(T)=g，所以在充分短的终端时间条带内，G(t,x)<=g_epsilon(x)+2epsilon。

选择与epsilon有关的有限C_epsilon，使对所有动作、该条带和一个固定有界u区间，
|L^a g_epsilon+r-Psi(sigma^T Dg_epsilon)-c(u)|<C_epsilon-1。
可先选区间，再缩短条带使下述屏障落在其中；定理A选区间严格包含[-G0,G0]但仍在(-K,K)，并先取epsilon足够小，使g_epsilon±2epsilon仍严格留在此区间。定义
\[
\Phi^\pm(t,x)=g_\epsilon(x)\pm2\epsilon
\pm C_\epsilon(T-t).
\tag{C21}
\]
终端Phi^-<=g<=Phi^+，且G<=Phi^+。Phi^+的时间导数为-C_epsilon、Phi^-为+C_epsilon；§5一致性均匀给足够小Delta时
\[
\sup_aT^a\Phi^+\le\Phi^+-\Delta/2,\qquad
\sup_aT^a\Phi^-\ge\Phi^-+\Delta/2.
\tag{C22}
\]
正单调算子的反向比较得Phi^-<=U<=Phi^+。固定epsilon后令网格细化且t趋向T，再令epsilon趋向0，给两个半松弛极限在T都等于g，且该结论在空间上一致。定理A的屏障在条带内也严格不触发截断。

### 7.2 比较原理的结构估计

本节直接核本方程，而非将“比较原理”留作未核标签。将时间反向为tau=T-t，写H0为(C3)中去掉-c(u)的部分。方程为
min(u-G,u_tau-H0+c(u))=0。c非减；Psi在z上全局beta-Lipschitz。空间为环面，无空间边界。

设u为有界上半连续子解，v为有界下半连续超解，初始反向时钟满足u<=g<=v，且超解满足点态障碍v>=G（亦可由粘性超解定义用局部二次接触逼近和G连续性推出）。假设某个tau<S处有正差距，先选足够小eta使该处严格化后仍有正差距。采用u_eta=u-eta/(S-tau)，S取所考察反向时间区间的右端；在继续区其残差至多-eta/S^2，靠右端趋向负无穷。最后eta下降至0。

为合法使用抛物型最大值引理而不假定G光滑，先以光滑G_epsilon>=G且一致误差<=epsilon替代**辅助比较函数**的低值部分，令w=max(u_eta,G_epsilon)。epsilon取小于假定正差距的1/4。在同点正最大差距处，w不可能来自G_epsilon分支，因为v>=G；对下述doubling序列，若来自该分支，其差至多epsilon+omega_G(|x-y|)，也最终不足该固定正差距。因此接触处仍是u_eta的严格继续区。闭包jet的逼近序列同时收敛函数值，故在该严格间隔下也最终位于同一继续分支。G_epsilon分支的时间superjet由其光滑导数控制，其他分支由继续子解不等式控制，因此满足抛物型jet引理的局部时间jet有界前件。这是比较证明中的辅助函数，不改变离散scheme或目标障碍。

在同一tau最大化
w(tau,x)-v(tau,y)-|x-y|^2/(2a)，令a下降至0。终端数据与严格化排除超过该固定正差距的时间边缘最大值：边缘至多为epsilon加上随|x-y|消失的G或g连续模。环面上取周期距离的平方，细网格接触距离趋零时可在单一平滑局部坐标使用它。有|x-y|趋向0、|x-y|^2/a趋向0。抛物型theorem of sums给时间jet之差0、共同p=(x-y)/a，以及
\[
\begin{pmatrix}X&0\\0&-Y\end{pmatrix}
\le\frac3a\begin{pmatrix}I&-I\\-I&I\end{pmatrix}.
\tag{C23}
\]
对同一动作，用(C23)、b/sigma的一致Lipschitz常数L_b、L_sigma和r的模omega_r，
\[
H_0(t,x,p,X)-H_0(t,y,p,Y)
\le\left(L_b+\tfrac32L_\sigma^2+\beta L_\sigma\right)
\frac{|x-y|^2}{a}+\omega_r(|x-y|).
\tag{C24}
\]
其中扩散项来自(3/2a)||sigma(x)-sigma(y)||_F^2，风险项来自
|Psi(sigma(x)^Tp)-Psi(sigma(y)^Tp)|<=beta L_sigma |x-y|^2/a。
共同A保证sup之差不超过同一动作差的sup。

在正差距处c(w)-c(v)>=0。相减严格子解与超解不等式，得到正数eta/S^2至多为(C24)的右边，令a趋向0矛盾。再令eta趋向0，得到u<=v。用到的标准分析工具只是抛物型theorem of sums及相应doubling极限；其具体矩阵前件与本方程的结构估计已列出。参考Crandall–Ishii–Lions《User's guide》§8、定理8.3：https://arxiv.org/pdf/math/9207212 。已实际打开原文相应章节。

### 7.3 原时钟t=0的端点

比较和局部接触证明先给0<t<=T。为严谨包括原起点t=0，可把系数与G按t=0的值连续延拓到一个很短的负时间区间[-epsilon0,0]；动作集仍为同一A。定理A取epsilon0足够小，使G0+(T+epsilon0)R0<K，细网格取整留下的O(Delta)余量也吸收于此严格margin；R0=0时任意足够小区间均可。定理B无此小风险限制。

只在证明中定义附加负时间网格：对每个既有网格，把t=0时的实际概率、位移和插值规则冻结延拓到负时刻，系数和STOP也按t=0冻结。因此原概率floor、正性、局部性和(C5)的一致矩条件全部保留。细网格最左负节点可随Delta作取整，选在固定负条带内并使t=0保持严格内部即可。反向递推的全部非负时间节点与原递推逐字相同，因为只依赖未来层。此时t=0是延拓问题的内部点，§5–§7.2适用，给包含原起点的比较及半松弛结论。这个辅助延拓不增加实际执行、预算或训练层数，不具有负时间生成的物理含义。

### 7.4 收敛与存在

终端屏障、§6的子/超解与比较给bar U<=under U，而半松弛定义总给反向不等式，故二者相等为连续函数V。它满足(C2)，比较给唯一性，也由此构造出存在性。若全序列不一致收敛，紧致时间空间上可选误差有正下界的节点子列，违反相应半松弛极限与V连续性。局部正插值和时间分段常值延拓的接点距离趋零，遂与网格值有相同一致极限。

本节没有给收敛速度或有限网格的可计算bias界；不能把定性收敛自动用作有限S23/critic的误差常数。

## 8. 数值近似的残差与累计

### 8.1 一个统一、可检查的残差合同

记B_n为(C10)的精确反向一步算子；动作集合已经固定为A_Delta。两条路线均已证明B_n在全数组上为无穷范数1-Lipschitz。设实际近似数组满足
\[
\|\widetilde U^N-g\|_\infty\le e_T,\qquad
\|\widetilde U^n-B_n\widetilde U^{n+1}\|_\infty
\le\varepsilon_n .
\tag{C25}
\]
这里最大值覆盖该层全部网格节点和采用的动作求解合同，不是若干访问节点的经验残差。令E_n=||widetilde U^n-U^n||_infty，则
\[
E_n\le\varepsilon_n+E_{n+1}
\le e_T+\sum_{k=n}^{N-1}\varepsilon_k .
\tag{C26}
\]
只要e_T趋零、sum epsilon_k趋零，近似数组与精确scheme具有同一个一致极限。均匀每步epsilon_n=o(Delta)是充分条件，因为NDelta=T。无需另假定一个黑箱近似实现本身单调，但必须证明它相对精确单调算子的(C25)。

定理A中(C26)还给|widetilde U|<=K0+o(1)<K，所以充分细网格的近似数组也不触发截断。没有误差预算时，不能把这个渐近结论预填成某次有限机器运行的事实。

### 8.2 求根与矩的误差必须在真实单位中计入

对于一次标量隐式求解，若报告的实数候选z具有**可靠的**方程残差
|h_Delta(z)-b|<=eta_h，则h'_Delta>=1给
\[
|z-h_\Delta^{-1}(b)|\le\eta_h .
\tag{C27}
\]
这要求真实函数的包围误差或其他可核实残差；打印的浮点残差不自动等于真实残差。求根容差固定、每步至多一个容差，并不推出随N增大仍可忽略。

若继续值和概率已经固定，真实均值mu、方差v>=0的近似量满足
|muhat-mu|<=eta_mu、|vhat-v|<=eta_v，且vhat>=0，则
\[
|R_\Delta(\widehat\mu,\widehat v)-R_\Delta(\mu,v)|
\le\eta_\mu+\frac{\beta}{2}\eta_v .
\tag{C28}
\]
因为对v>=0，绝对偏导为beta/[2 sqrt(1+v/Delta)]<=beta/2。负方差不能未经声明截成零后称原公式已获资格；应拒绝、证明所用修正的误差，或以可靠区间保证其非负。r的绝对误差eta_r贡献Delta eta_r。

机器插值或分支位置近似若已经保证全部分支值的误差<=eta_I，单调非扩张风险算子给至多eta_I的一步影响。此处必须对实际继续数组成立；(C4)的光滑测试函数插值误差不能替代实际可能非光滑的价值数组之机器误差合同。

若概率近似p_hat仍非负、和为1，两套值都使用同一个|Y_l|<=M，则令d_p=||p_hat-p||_1，有
\[
|\widehat\mu-\mu|\le M d_p,\quad
|\widehat v-v|\le3M^2d_p,\quad
|\widehat R-R|\le(M+\tfrac32\beta M^2)d_p .
\tag{C29}
\]
第二式由v=E Y^2-mu^2及|mu|、|muhat|<=M得到。它不覆盖未对齐的原子支持，也不自动验证新的概率law仍满足路线B的floor。对于仅作误差比较的p_hat，(C29)本身不需要其全实域单调；实际迭代仍通过(C25)比较到精确B_n。

动作数值求解若在真实该层数组上距sup至多eta_a，STOP评估误差至多eta_G，其他标量运算/输出误差均显式计为eta_o，则一个保守的每步预算为
\[
\varepsilon_n\le
\eta_G+\eta_a+\eta_h+\eta_I+\eta_\mu
+\tfrac{\beta}{2}\eta_v+\Delta\eta_r+\eta_o .
\tag{C30}
\]
概率误差可以纳入eta_mu/eta_v，或单独使用(C29)，不得无意重复或省略。非精确max、写回和浮点溢出也必须被预算覆盖或明确拒绝。e_T另含终端输入误差。需要的是各类实际预算之和在整个固定时域趋零；例如均匀eta_h、eta_I、eta_mu、eta_v、eta_a、eta_G、eta_o=o(Delta)，eta_r=o(1)即可。

§1.3对光滑测试的动作离散一致性与这里对实际数组的数值优化残差是不同合同。稠密动作网格可以保证前者，不能单凭该事实预填后者。

### 8.3 为什么不能略去时钟因子

取beta=rho=lambda=0、无状态运动、g=G=0。精确scheme给U=0；若每步人为加入c Delta（c>0），该残差为O(Delta)，但反向累计得到U^n=c(T-t_n)，并不趋于原问题的零解。固定绝对误差更无统一保证。

对于采样、随机求根或自适应网格，若只在某事件上有(C25)，结论也只在该事件上成立；必须提供全轮次、全网格、全动作的共同有效事件及失败概率。逐点置信区间或事后筛掉失败样本不能替代这一前件。本定理本身不产生这些统计证书。

## 9. 适用范围、明确反例和实现边界

### 9.1 噪声维数与128样本合同

若噪声维数为m，使用(C6)中的2m个等权轴向分支，则p_*=1/(2m)，(C11)变为
\[
\beta^2\Delta(2m-1)\le1 .
\tag{C31}
\]
若噪声维数也记为d，即为2d分支公式。它展示真实的维数与步长代价；空间维数与噪声维数不同的模型不能混用两个符号。

例如128个等权分支、beta=1/10时，全实域单调当且仅当
Delta<=100/127。Delta=1不满足。不能由当前有限样本训练中已核的值域条件推断其全实域单调，也不能由这个失败反推实际有界轨迹必然不单调；有限值域与全空间是两个不同结论。

p可以依赖state、action、冻结的theta和当前时刻；本证明不要求各状态有同一个p。但p、位移和动作可行集必须在应用一步算子时独立于待求的continuation value。若p改为函数p(U)，对价值偏导还会有law导数，(C12)及其monotonicity不再自动成立。精确反例：beta=0、Y=(u,0)、u在[0,1]，取p_1=3/4-u/2、p_2=1-p_1。两概率始终在[1/4,3/4]，而期望3u/4-u^2/2从u=3/4时9/32降到u=1时8/32。即使有统一floor也不能消除这一缺口。

正插值须先产生每个Y_l。将插值节点展开成随机原子通常改变方差，故改变目标；新增的小节点概率也没有继承原噪声floor。负权插值更不能套用：I(u)=2u_1-u_2在beta=0时已经对u_2递减。

### 9.2 必须保留的时间和边界前件

终端兼容不可略去。若g=0、G恒1，且beta=rho=lambda=r=0，则终端数组为0而每个先前时刻至少为1；即使内部scheme稳定，也没有本文所称连续终端一致收敛。要求g=G(T)正是排除这类不兼容。

真实物理时钟是NDelta=T固定而N趋于无穷。固定8层、固定400维native状态或固定40格空间，不因重命名Delta就自动成为本定理的细化序列。这里的Delta r是已声明连续运行成本的时间缩放；真实每次调用的固定开销、setup、内存、输出预算，仍须按原合同单列或重新建立连续极限，不能借缩放假装计算免费。

周期状态排除了空间边界。真实budget耗尽、HCSN reset、first-passage、状态约束、吸收/反射、跳跃和边界STOP均须另给对应边界条件、核一致性和比较证明。本文不声称这些已闭合。辅助负时间延拓只是证明原t=0端点的工具，不具有额外生成步骤的物理含义。

### 9.3 目标、梯度与有限实验不能混同

本证明采用delta=Delta的风险时钟，极限为Psi(z)=beta(sqrt(1+|z|^2)-1)。固定delta=D>0给二次风险驱动beta|z|^2/2；本节比较估计使用Psi的全局beta-Lipschitz性，不能原样搬到二次驱动。对固定D需要另建结构、数据和解空间前件。

它证明固定theta下的价值一致收敛，没有有限网格误差速率，没有真实critic e0/e1，没有encoder或参数梯度一致性。一个一般反例是f_n(theta)=sin(n theta)/n一致趋零，但导数cos(n theta)不一致趋零。不能把价值收敛当作critic自动微分已成为真实credit的证据。

条件NDU按context取均值与跨context混合law的单一NDU不是同一目标；本文必须先固定state、动作、完整联合law、费用、终止和初态分布合同。现有8个边缘law也不能唯一确定多output联合law。本文没有自动生成多模态decoder、共同latent、语义质量或encoder二阶前件。

定性网格极限不能替代有限S23中的可计算policy gap、solver residual、机器端点误差和全路径导数界。已证明的retained-policy比较仍可独立接入，但那些有限误差必须由相应完整合同提供。

### 9.4 可审实现所需证书

一个后续实现应保存：模型系数/费用/STOP/终端身份；固定时钟T与每个N、Delta；正插值全部规则；分支概率、支持和全动作矩余项合同；采用A或B的明确选择及K、p_*、步长判断；动作离散一致性说明；每层完整Bellman残差预算和端点误差；全输出及失败原件。若用经验law，还须保存共同统计事件而非仅成功路径。

HIA可以承载这些有限类型、算序、概率归一和可追溯残差的实现合同；语言本身不提供缺失的联合模型、粘性比较原理、有限误差常数或语义质量保证。本文未执行任何新网格或语言后端，不将数学可实现性写成运行资格。

## 10. 外部分析工具与本稿的结论范围

使用的外部分析工具是Crandall–Ishii–Lions抛物型theorem of sums（§8，特别是8.3）；本稿逐项核对时间jet有界前件、矩阵结构、风险梯度项和障碍接触，随后自己完成本算子的比较及半松弛收敛接合。原文：https://arxiv.org/pdf/math/9207212 。

Barles–Souganidis提供单调、稳定、一致框架的经典背景，本稿没有用框架名称替代局部截断、终端或比较的证明。原文已读：https://benjaminmoll.com/wp-content/uploads/2021/04/barles-souganidis.pdf 。

两个定理的结论均为其明列条件下的周期模型一致收敛；所有未被这些条件覆盖的真实边界、learned law、连续动作数值误差、机器残差和参数训练问题，仍作为独立待接合合同保留。
