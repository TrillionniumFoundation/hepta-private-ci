# 指数语义场：全有理区间候选与有限一阶停止

## 0. 范围与固定来源

本稿独立补全 semantic-exponential-grid-training 的区间算法层。
已逐字读旧稿 SEMANTIC_EXPONENTIAL_GRID_TRAINING_ZH.md，
447行，SHA256：
580cacb063b0345f03bdf5b32f35175673768830813c0f9cb3163f033ee06f75。
旧稿不被修改。本稿没有科学执行、代码测试、新数据或Git ref更新。

结论是：对下面有限有理输入，存在显式有限精度、网格和步数上界的算法，
每步生成并验收真实保存候选，最后给出可信的一阶停止上界。
不再假设可以取得精确超越数梯度、真实argmin或真实半网格判定。
它不证明非凸目标全局最优，也不保证现有128-bit/192-bit profile容纳这些上界。
用xi表示梯度半宽容限，用 \(U_\delta\) 表示输出概率上界。

## 1. 输入、目标与统一常数

固定有限整数 \(K,d\ge1,V\ge2,n_{\rm data}\ge1\)，\(H\in\mathbb Q^{d\times V}\)。
\(H,T,\sigma,\nu,\delta,c,r,\varepsilon,x_i,w_i,\beta^0,B^0,R_a\) 均给定精确有理表示；
\(T,\sigma,\nu,\varepsilon>0,\ 0<\delta<1/V,\ 0<r<c<1,\ w_i,R_a\ge0\)。
标签 \(y_i\in\{1,\ldots,V\}\)，\(W=\sum_iw_i>0,\ \omega_i=w_i/W\)。
encoder固定，x就是此次输入的精确向量；此定理不认证其外部来源。
delta与初始B要求为dyadic；每行 \(B^0_j\ge\delta\)、精确和为1。
beta初值可为一般有理数。非dyadic delta不满足本文二进制网格前提。

令
\[
\lambda=\sigma^2/\nu,\quad \alpha=1-V\delta,\quad
U_\delta=1-(V-1)\delta,\quad z_i=H^\top x_i/\lambda .
\]
模型与目标是
\[
q_j(t,x)=\beta_j-(HB_j)^\top x/\lambda-\sigma^2t\|HB_j\|^2/(2\lambda^2),
\quad p_j=e^{q_j}/\sum_ke^{q_k},\quad R_v=\sum_jp_jB_{jv},
\]
\[
\mathcal L(\beta,B)=-\sum_i\omega_i\log R_{y_i}(0,x_i).
\]
每次改变beta/B后，\(\log a_j=\beta_j-\sigma^2T\|HB_j\|^2/(2\lambda^2)\)
按同一公式重绑定；保存参数仍属于同一零driver解析FBSDE族。

固定保留盒 \(|x_a|\le R_a,\ 0\le t\le T\)，定义
\[
Z_{\max}=\max_{i,v}|z_{iv}|,\quad M_H=\max_{a,v}|H_{av}|,\quad R_\Sigma=\sum_aR_a,
\]
\[
L_*=\tfrac12(1+\sum_i\omega_i\|z_i\|^2)+\delta^{-2},\
G_\infty=1+Z_{\max}+\delta^{-1},\quad M=3K,
\]
\[
C_\Omega=2+4M_HR_\Sigma/\lambda+4\sigma^2TdM_H^2/\lambda^2,\quad
\rho=(c-r)/(2c)\in(0,1/2).
\]
这些常数均有理、不随parent改变。训练x不必位于保留盒内。
因为 \(\delta\le R_v\le U_\delta\)，有
\[
-\log U_\delta\le\mathcal L\le-\log\delta,\qquad
\log(U_\delta/\delta)\le U_\delta/\delta-1=\alpha/\delta=:J.
\tag{1}
\]
后面的步数界只用有理数J，不计算真实初始NLL或任何log。


## 2. 同parent梯度与原始验收

每轮从当前parent重新计算真实责任及同一个全局W下的计数：
\[
r_{ij}=p_{ij}B_{j,y_i}/R_{i,y_i},\quad
C_{jv}=\sum_i\omega_i r_{ij}\mathbf1_{y_i=v},
\]
\[
g_{\beta,j}=\sum_i\omega_i(p_{ij}-r_{ij}),\quad
g_{B,jv}=-\sum_i\omega_i(p_{ij}-r_{ij})z_{iv}-C_{jv}/B_{jv}.
\tag{2}
\]
有 \(|g_{\beta,j}|\le1,\ \|g\|_\infty\le G_\infty\)。
固定当前真实责任后的完整EM surrogate为
\[
Q(\beta',B')=\sum_i\omega_i[\mathrm{LSE}(\beta'-B'z_i)
-r_i^\top(\beta'-B'z_i)]-\sum_{jv}C_{jv}\log B'_{jv}.
\]
softmax Hessian不超过I/2，发射项Hessian对角为
\(C_{jv}/(B'_{jv})^2\le\delta^{-2}\)。
结合EM恒等式，任何实际可行增量均满足
\[
\mathcal L(\theta+\Delta)-\mathcal L(\theta)
\le g^\top\Delta+\tfrac12L_*\|\Delta\|^2.
\tag{3}
\]
Q的凸性没有被移植为原目标的联合凸性。

设原始可信梯度区间为 \([\ell,\upsilon]\)，原中点和半宽为 \(\bar m,\bar e\)。
未裁剪beta区间的实际保存验收量
\[
D_{\rm raw}(\Delta)=-\bar m^\top\Delta-\sum_a\bar e_a|\Delta_a|
-\tfrac12L_*\|\Delta\|^2
\tag{4}
\]
不超过真实NLL下降。本稿保持这个原始验收公式。

## 3. 有限半宽、停止包围和中点方向

固定
\[
\xi=\min\{1,\varepsilon/(64K)\}>0.
\tag{5}
\]
后文构造有限有理程序，使每个原始梯度区间半宽不超过xi。
beta区间与[-1,1]相交后重新计算中点/半宽；
交集非空，因为原区间包含真实梯度。记候选使用的中点为m。
其余分量沿用原始区间，因此 \(|m_\beta|\le1,\ |m-g|\le\xi\)。

每行按最小固定索引选 \(k_j\in\arg\min_v m_{B,jv}\)，令
\[
V^m_j=\delta\mathbf1+\alpha e_{k_j},\quad
D_m=(-m_\beta,V^m-B),\quad
A_m=\|m_\beta\|^2+\Gamma_B(m),
\]
\[
\Gamma_B(g)=\sum_j\max_v g_{B,j}^\top(B_j-V^{(v)}),\quad
A=\|g_\beta\|^2+\Gamma_B(g).
\tag{6}
\]
这是有理中点的精确比较，不要求判断真实梯度的并列。

每个 \(B_j-V^{(v)}\) 的L1范数至多2alpha，平方范数至多 \(2\alpha^2\)，故
\[
\|D_m\|^2\le K+2K\alpha^2\le M,\qquad
\|D_m\|_1\le K+2K\alpha\le M,\quad M=3K.
\tag{7}
\]
beta平方和误差至多2Kxi，gap误差至多2Kalpha xi，所以
\[
|A_m-A|\le4K\xi,\quad -m^\top D_m=A_m,\quad
-g^\top D_m\ge A-7K\xi .
\tag{8}
\]
最后一步只用了 \(|(g-m)^\top D_m|\le\xi\|D_m\|_1\)。

停止区间按旧稿逐顶点的有向线性端点、非负gap和beta平方端点构造。
beta平方在[-1,1]上是2-Lipschitz，故每个平方区间宽至多4xi。
每个顶点线性式区间宽至多4alpha xi；取最大值和非负截取不会增大此宽界。
因此
\[
0\le A_{\rm lo}\le A\le A_{\rm hi},\qquad
A_{\rm hi}-A_{\rm lo}\le8K\xi\le\varepsilon/8 .
\tag{9}
\]
若 \(A_{\rm hi}\le\varepsilon\) 就可信停止。
否则 \(A\ge A_{\rm lo}>7\varepsilon/8\)，无需判定真A是否恰等于epsilon。

## 4. 裁剪候选与未裁剪verifier之间的13Kxi费用

原始区间仍满足 \(|\bar m-g|\le\xi,\ \bar e\le\xi\)。
即使候选方向使用了裁剪后的m，仍有
\[
-\bar m^\top D_m-\sum_a\bar e_a|D_{m,a}|
\ge-g^\top D_m-2\xi\|D_m\|_1
\ge A-13K\xi .
\tag{10}
\]
所以非停止轮的原始线性安全项严格大于
\[
7\varepsilon/8-13\varepsilon/64=43\varepsilon/64>\varepsilon/2.
\tag{11}
\]
这13Kxi完整支付了候选近似方向和原始验收中点/半宽之间的误差；
不能只沿用裁剪验收时的7Kxi。无需修改旧verifier的beta裁剪逻辑。


## 5. 预先固定的有理步长与保存网格

置
\[
\eta=\min\{1-c,\rho/(2C_\Omega),\varepsilon/(4L_*M)\}>0.
\tag{12}
\]
选择 \(Q_B=2^{p_B},Q_\beta=2^{p_\beta}\)，并使delta与初始B的分母整除 \(Q_B\)。
当前 \(n_{jv}=Q_BB_{jv}\)、\(f=Q_B\delta\) 均为整数。
对每行已选坐标 \(k_j\)，定义
\[
s_{jv}=\lfloor\eta(n_{jv}-f)\rfloor\ (v\ne k_j),\quad
n'_{jv}=n_{jv}-s_{jv},\quad
n'_{jk_j}=n_{jk_j}+\sum_{v\ne k_j}s_{jv},\quad \widehat B=n'/Q_B .
\tag{13}
\]
移出量非负且不超过floor以上质量，行和精确保留。
非选中坐标满足 \(\widehat B_{jv}\ge(1-\eta)B_{jv}+\eta\delta\ge cB_{jv}\)；
选中坐标只增加。因此保存B精确可行且 \(\widehat B\ge cB\)。

令 \(B^c=B+\eta(V^m-B)\)。
非选中误差 \(\widehat B_{jv}-B^c_{jv}\in[0,Q_B^{-1})\)，选中误差为其负和，
故每行L1误差小于 \(2(V-1)/Q_B\)。
将有理数 \(\beta^c_j=\beta_j-\eta m_{\beta,j}\)
舍入到最近 \(Q_\beta^{-1}\) 网格点，恰居中取偶数整数分子。
整数除法和余数比较可精确执行，包括负数，无须判断超越数半网格。
合并量化误差 \(e=\widehat\theta-(\theta+\eta D_m)\) 满足
\[
\|e\|_2\le\|e\|_1\le E:=K/(2Q_\beta)+2K(V-1)/Q_B.
\tag{14}
\]

用 \(\Omega\) 表示声明盒内、全物理时间上实际logit增量的分量振幅。
因 \(|m_\beta|\le1\)，旧稿的连续步界仍给 \(\Omega_c\le C_\Omega\eta\)。
量化前后B都是simplex；逐坐标 \(|HB|\le M_H\)，所以
\[
\widehat\Omega\le C_\Omega\eta+E_\Omega,\quad
E_\Omega=Q_\beta^{-1}+
\frac{4M_H(V-1)R_\Sigma}{\lambda Q_B}
+\frac{4\sigma^2TdM_H^2(V-1)}{\lambda^2Q_B}.
\tag{15}
\]
具体地，量化的HB误差不超过 \(2M_H(V-1)/Q_B\)，
平方范数误差不超过 \(4dM_H^2(V-1)/Q_B\)；
再对两个component取差即得(15)，没有漏掉额外自由二次项。
若 \(E_\Omega\le\rho/2\)，则 \(\widehat\Omega\le\rho\)，
\[
\widehat R_v(t,x)\ge c e^{-\widehat\Omega}R_v(t,x)
\ge c(1-\rho)R_v(t,x)=(c+r)R_v(t,x)/2>rR_v(t,x).
\tag{16}
\]
它仅对声明盒成立；起点在盒内不保证Brownian全路径留盒。

## 6. 网格误差完整计入原始verifier

原始中点满足 \(\|\bar m\|_\infty\le G_\infty+\xi,\ \bar e\le\xi\)。
将实际保存增量 \(\widehat\Delta=\eta D_m+e\) 代入(4)，有
\[
D_{\rm raw}(\widehat\Delta)\ge
\eta[-\bar m^\top D_m-\sum_a\bar e_a|D_{m,a}|]
-\tfrac12L_*\eta^2M-E_Q^{\rm raw},
\]
\[
E_Q^{\rm raw}=(G_\infty+2\xi+L_*M)E+\tfrac12L_*E^2.
\tag{17}
\]
证明：中点线性误差至多 \((G_\infty+\xi)E\)，
半宽绝对值项的新增误差至多xi E；二次交叉项至多
\(L_*\eta\|D_m\|_2\|e\|_2\le L_*ME\)，剩余平方项至多 \(L_*E^2/2\)。
这里使用的是实际增量的二次验收，未把中点预测进展当成真实下降。

由(12)，曲率项至多 \(\eta\varepsilon/8\)。
只要 \(E_Q^{\rm raw}\le\eta\varepsilon/8\)，
每个未通过停止门的parent都产生
\[
\mathcal L(\theta)-\mathcal L(\widehat\theta)
\ge D_{\rm raw}(\widehat\Delta)\ge\eta\varepsilon/4=:d_0>0.
\tag{18}
\]
(11)实际留有更大余量，此处采用统一保守常数。

上述网格不是一个“最终会成功”的额外假设，而可显式预先选定。
令
\[
C_Q=G_\infty+2\xi+L_*M,\quad
E_*=\min\{1,\eta\varepsilon/[8(C_Q+L_*/2)]\}>0,
\]
\[
C_B=\frac{4M_H(V-1)R_\Sigma}{\lambda}
+\frac{4\sigma^2TdM_H^2(V-1)}{\lambda^2}.
\]
取对齐delta/B初值分母的二进制整数 \(Q_{\rm align}\)，并选择二进制幂满足
\[
Q_\beta\ge\max\{1,K/E_*,4/\rho\},\quad
Q_B\ge\max\{Q_{\rm align},4K(V-1)/E_*,4C_B/\rho,1\}.
\tag{19}
\]
通过整数倍增和有理比较即可有限找到。
此时 \(E\le E_*\le1\)，所以 \(E_Q^{\rm raw}\le\eta\varepsilon/8\)；
且 \(E_\Omega=Q_\beta^{-1}+C_B/Q_B\le\rho/2\)。
若 \(C_B=0\)，其对应条件自动满足。

## 7. 有理停止次数与可达参数界

每个未停止轮下降至少d0，而总可下降量不超过(1)的有理J。
因此至多
\[
N_{\max}=\left\lfloor J/d_0\right\rfloor
=\left\lfloor4\alpha/(\delta\eta\varepsilon)\right\rfloor
\tag{20}
\]
次更新、\(N_{\max}+1\) 次当前parent检查后必有 \(A_{\rm hi}\le\varepsilon\)。
若第0至第 \(N_{\max}\) 次检查均失败，
(18)会允许 \(N_{\max}+1\) 次更新，总下降严格大于J，矛盾。
这是有限一阶停止，不是非凸全局误差界或参数序列收敛结论。

在所有这些parent上
\[
|\beta_j|\le B_{\max}:=\max_j|\beta^0_j|
+N_{\max}(\eta+1/(2Q_\beta)).
\tag{21}
\]
由于B行是simplex，\(|B_j^\top z_i|\le Z_{\max}\)。
故训练时间0的全部logit跨度满足
\[
\max_jq_{ij}-\min_jq_{ij}\le A_{\max}:=2B_{\max}+2Z_{\max}.
\tag{22}
\]
不得在未声明训练x位于保留盒时用盒半径替换 \(Z_{\max}\)。
依赖顺序是：固定数据常数→xi/eta→网格→次数/参数界→指数精度。
这里没有通过未知训练轨迹反向确定预算的循环。

## 8. 有限有理指数包围，不依赖真实超越数判定

对每个训练行，全部 \(q_{ij}(0,x_i)\) 为有理数。
精确取 \(m_i=\max_jq_{ij}\)，置 \(a_{ij}=m_i-q_{ij}\in[0,A_{\max}]\)。
至少一个a恰为0；该指数直接返回精确区间[1,1]。

给定有理 \(\zeta>0\)，预先取整数
\[
n\ge\max\{1,\lceil6A_{\max}\rceil,n_\zeta\},\quad
n_\zeta=\min\{s\ge1:2^{1-s}\le\zeta\}.
\tag{23}
\]
找到 \(n_\zeta\) 只需整数倍增和比较。
若约分后的 \(\zeta=P/Q>0\)，则 \(1+\operatorname{bitlen}(Q)\) 是其有限上界。
对 \(a>0\)，精确有理计算
\[
S_n(a)=\sum_{j=0}^{n-1}a^j/j!,\quad T_n(a)=2a^n/n!.
\]
从第n项起的相邻项比至多 \(a/(n+1)\le1/6\)，故
\[
0<e^a-S_n(a)\le T_n(a).
\]
又 \(n!\ge(n/e)^n\ge(n/3)^n\)，而 \(n\ge6a\)，因此
\[
T_n(a)\le2^{1-n}\le\zeta,\qquad
e^{-a}\in[1/(S_n+T_n),1/S_n].
\tag{24}
\]
该区间宽 \(T_n/[S_n(S_n+T_n)]\le\zeta\)，因为 \(S_n\ge1\)。
将区间交[0,1]仍保真。阶乘界可由
\(\log(n!)\ge\int_1^n\log x\,dx\) 与 \(e<3\) 证明；
这些log仅用于证明，不进入算法。a=0的精确分支保留一项确定的1。

## 9. 从指数宽度到原始梯度半宽

写每个指数包围为 \([l_j,u_j]\subset[0,1]\)，宽至多zeta。
因至少一项为[1,1]，分母下端 \(L_e=\sum_jl_j\ge1\)，
分母宽至多 \(K\zeta\)。
用普通有向比值 \([l_j/U_e,u_j/L_e]\) 并交[0,1]计算gate；
其宽至多
\[
\zeta+K\zeta=:C_p\zeta,\quad C_p=K+1.
\tag{25}
\]
例如 \(u_j/L_e-l_j/U_e=(u_j-l_j)/L_e+
l_j(U_e-L_e)/(L_eU_e)\)，直接给出此界。

责任应直接从 \(e_jB_{j,y_i}/\sum_ke_kB_{k,y_i}\) 包围，
不把已放宽的p区间再无谓重复归一。
其分子宽至多zeta，分母下端至少delta、宽至多 \(K\zeta\)，
而分子不超过1，因此责任区间宽至多
\[
C_r\zeta,\quad C_r=\delta^{-1}+K\delta^{-2}.
\tag{26}
\]
正权重归一后和为1，逐项有理区间求和不会额外扩大这些宽度因子。
于是(2)给beta梯度宽至多 \((C_p+C_r)\zeta\)，
B梯度宽至多 \([Z_{\max}(C_p+C_r)+C_r/\delta]\zeta\)。
取
\[
D_*=\max\{C_p+C_r,Z_{\max}(C_p+C_r)+C_r/\delta\}>0,\quad
\zeta=2\xi/D_* .
\tag{27}
\]
则每个未经裁剪的梯度区间半宽都至多xi。
所有有理运算精确；若另作定点舍入，新增误差必须另外收费。
这给出了所需误差的构造证明，不是生产者自报“可信半宽”。

独立reader可重新构造不同端点的区间，只要绑定同一parent/数据/全局W，
且包含同一真梯度并满足上述半宽，13Kxi证明仍成立。
接受新parent后必须刷新责任和梯度；首轮aggregate不能永久复用。
零权重行不影响统计，可在身份核验后跳过；无需正的最小样本权重或p下界。

## 10. 统一有限位数与算术工作上界

下面给一种明确但极保守的任意精度实现上界，并非现有运行预算。
令 \(\mathcal D_*\) 为 \(Q_\beta\)、全部 \(\operatorname{den}(\beta^0_j)\)
和 \(Q_B\operatorname{den}(z_{iv})\) 的最小公倍数。
所有可达训练logit和a的分母整除 \(\mathcal D_*\)。
写 \(a=A/\mathcal D_*\)，令 \(P_*=\max\{1,\mathcal D_*,\lceil A_{\max}\mathcal D_*\rceil\}\)。
采用共同分母 \(\mathcal D_*^n n!\) 可写
\[
S_{\rm num}=\sum_{j=0}^{n-1}A^j\mathcal D_*^{\,n-j}n!/j!,\quad
T_{\rm num}=2A^n.
\]
分子与分母均不超过 \(2(n+1)(P_*n)^n\)。
指数端点的分子/分母位数因而至多
\[
b_{\exp}=4+\operatorname{bitlen}(n+1)
+n[\operatorname{bitlen}(P_*)+\operatorname{bitlen}(n)].
\tag{28}
\]
顺序预计算幂、阶乘和各项，每个指数只需 \(O(n)\) 次整数算术。

令b0覆盖已算出的固定有理常数、输入、整数索引、(28)的端点，
以及可达parent的整数分子：B不超过 \(Q_B\)，beta不超过
\(\lceil Q_\beta B_{\max}\rceil+1\)（另保留beta初值分母）。
这些界都在迭代前显式可算。
若两个有理操作数的分子/分母各至多b位，四则运算结果及交叉乘积至多 \(2b+2\) 位。
floor、比较和选取也可由有限整数运算实现；需要除的分母已证明严格正。

采用本稿直接标量循环、逐顶点gap、逐对component盒支持函数，
可取一个宽松的每轮算术槽上界
\[
P_{\rm op}=1000[1+n_{\rm data}K(n+V+1)+n_{\rm data}dV+
KV^2+K^2d+KdV+K+V+d].
\tag{29}
\]
这里一次槽指整数或有理的四则、比较、floor，不把任意大整数乘法当成固定CPU成本。
指数使用上面的线性循环；其余统计为 \(O(n_{\rm data}KV)\)，
naive停止区间为 \(O(KV^2)\)，实际盒振幅为 \(O(K^2d)\)。
该界还容纳同一parent的独立重算；不是任何既有源码的实测操作计数。
可取全部中间量位数上界
\[
b_{\rm work}=2^{P_{\rm op}}(b_0+2)-2.
\tag{30}
\]
它来自递推 \(b\mapsto2b+2\)，极不紧但有限。
按固定循环枚举指令也可得到小得多的前置界，不影响存在性结论。
任意精度整数四则、除法及约分都有有限的位算法；
例如普通算法给每个有理槽至多一个固定常数乘 \(b_{\rm work}^3\) 的位操作上界。
加上一次有限预处理，总槽数至多 \((N_{\max}+1)P_{\rm op}\)；
原始输入、输出和有限回执也可据此预分配有限字节预算。

## 11. 无超越数分支的完整调用顺序

1. 验证输入身份、有理表示、共同W、dyadic floor/parent与固定声明域。
2. 从固定数据计算常数，按(5)、(12)、(19)定半宽、步长和两个固定网格。
3. 按(20)–(30)预定检查次数、可达参数、指数阶数和位数/算术上界。
4. 每次检查由当前parent重新取得(24)–(27)的原始区间；
   仅在候选/停止计算中裁剪beta，计算 \(A_{\rm lo},A_{\rm hi}\)。
5. 若 \(A_{\rm hi}\le\varepsilon\)，输出该一阶上界及当前实际保存对象。
6. 否则按有理中点选顶点、(13)转移质量、精确最近舍入beta；
   序列化并严格读回同一有理值，核对floor、simplex、\(cB\)、盒保留和(4)。
7. 独立reader从同父同数据重算原始区间；按(18)验收后才推进parent。

每个分支只比较整数或有理数。真梯度argmin、超越数舍入与log值都不是输入oracle。
保存只需要可无损读回任意有限有理数的格式；不假定beta可精确装入binary64。
理论证明了每个非停止轮的候选可验收与统一进展，故有限停止并非额外假设。
若工程reader额外限制预算，算法应明确返回拒绝/inconclusive，不篡改这项条件。

## 12. 数学闭环与现有有限profile的边界

本结论以精确给定的x、共同模型、当前parent和真实原始权重为条件。
它不由摘要绑定推出数据来源真实；独立reader须核对实际输入及计算过程。
\(W=0\) 时mean目标未定义，应零权重no-op，不套用上述次数界。
\(V=1\) 时唯一语义输出为1、目标与一阶量均为0，直接平凡停止。
其余零权重行、相同样本或相同component允许存在。

原始验收代数与冻结verify_candidate一致，尤其保留未裁剪beta区间。
但旧固定192-bit指数reader未必达到任意给定xi，
producer提供更窄区间不能使旧reader自己的误差自动缩小。
要继承这里的有限算法定理，producer和独立reader都须在明确的新profile内
实现所需任意精度上界，或逐项证明既有固定预算已经覆盖它。
本稿不增加现有128-bit输入、256-bit指数参数、固定精度或记录预算。
(19)可能要求 \(p_B>53\)，此时B不能按原binary64精确保存合同冒充已通过；
beta即使分母位数小，其分子也可能超出浮点有效位数/范围。

每步保留只在声明域成立；连续s版本只自动给 \(r^s\)，
固定encoder且所有前缀都落域的长度L序列只给 \(r^{sL}\)。
这不认证Brownian全路径留域，也不推出任务质量改善或语言能力。
每个候选仍属于自己的解析FBSDE终端条件，不是任意外部FBSDE的通解。
停止量A是联合一阶条件，不是非凸全局次优性gap。
这是解析梯度驱动、任意精度有理计算的有限算法存在定理，
不是零梯度、有限常数成本、全参数LLM训练或自动PoN结算结论。
本稿没有新的科学执行；实现与性能仍须另行冻结、运行和独立记录。
