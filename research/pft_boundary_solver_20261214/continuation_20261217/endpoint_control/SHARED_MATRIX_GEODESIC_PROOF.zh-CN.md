# 共享矩阵参数场的最小能量：Euler–Poincaré、有限维射击与低秩 Cell

日期：2026-12-17。本稿限定于无噪声、无限制实矩阵控制模型，补齐已有共享端点可达性与能量上下界之后的全局最优解刻画。矩阵群测地线结构已有正式文献 [1,2]，不作通用新理论或已解任意 LLM 训练的声明。

## 1. 模型、内积与可达性

固定 T>0、d>=1，给定共享样本列矩阵 \(X,Y\in\mathbb R^{d\times n}\)。求
\[
\mathcal E^*(X,Y)=\inf_A\frac12\int_0^T\|A(t)\|_F^2dt,\qquad
\dot F=AF,\quad F(0)=I,\quad F(T)X=Y,
\]
其中 \(A\in L^2([0,T];\mathbb R^{d\times d})\)，内积为
\(\langle B,C\rangle_F=\operatorname{tr}(B^\top C)\)。不预设常数控制、对称控制、entry 范围或指定 rank。

这里的速度 \(A=\dot F F^{-1}\) 对应右不变度量
\[
g_F(H,H)=\|HF^{-1}\|_F^2.
\]
左不变度量使用 \(F^{-1}\dot F\)，相应 Euler 方程符号不同。正交坐标变化保持本稿能量，一般非正交重参数化则未必保持。

对每个 L2 控制，flow 全程可逆且
\[
\det F(t)=\exp\!\int_0^t\operatorname{tr}A(s)\,ds>0.
\]
可达条件沿用已证明结果：\(\ker X=\ker Y\)；若 \(r=\operatorname{rank}X<d\)，可补足正 orientation；若 r=d，唯一的 \(F_*=YX^\dagger\) 必须满足 \(\det F_*>0\)。以下讨论满足条件的情形。不可达时可行集合为空，能量为正无穷。r=0 时可达性要求 X=Y=0，最小能量为零。

## 2. 全局最小值取得：直接法

可达性提供有限能量路径，例如正行列式扩展的 polar 路径。取最小化序列 A_j，使 \(\|A_j\|_{L^2}\le M\)。Gronwall 与 Cauchy–Schwarz 给出
\[
\sup_{j,t}\|F_j(t)\|_2,\quad
\sup_{j,t}\|F_j(t)^{-1}\|_2\le e^{\sqrt T M}.
\]
逆矩阵满足 \((F_j^{-1})'=-F_j^{-1}A_j\)。同时
\[
\|F_j(t)-F_j(s)\|_2
\le e^{\sqrt T M}M|t-s|^{1/2},
\]
逆矩阵具有同类模连续性。

L2 弱紧性和 Arzelà–Ascoli 给出子列
\[
A_j\rightharpoonup A\text{ in }L^2,\qquad
F_j\to F,\quad F_j^{-1}\to G,
\]
后一对在时间上一致收敛。由 \(F_jF_j^{-1}=I\) 得 FG=GF=I，极限不会坠入奇异边界，且 det F>0。在积分方程中
\[
\int_0^t(A_jF_j-AF)
=\int_0^t A_j(F_j-F)+\int_0^t(A_j-A)F\to0.
\]
第一项由一致收敛及 L2 有界性消失，第二项以有界连续的 F 为 L2 测试函数、由弱收敛消失。因此 \(\dot F=AF,F(0)=I\)，端点也满足 F(T)X=Y。L2 范数弱下半连续性给出最小值取得。

该证明覆盖固定完整 F(T) 和共享样本的自由终点集合。也可用完备右不变 Riemannian 度量与 Hopf–Rinow 得到相关结论；此处已直接证明所需紧性。

## 3. Euler–Poincaré 方程与全时初值解

### 3.1 变分符号

令 \(F_\varepsilon=e^{\varepsilon\eta}F\)，先取光滑且端点为零的 eta。则
\[
\delta A=\dot\eta+\eta A-A\eta=\dot\eta+[\eta,A].
\]
从而
\[
\delta\mathcal E
=\int_0^T\langle A,\dot\eta+[\eta,A]\rangle_Fdt
=\int_0^T\langle-\dot A+AA^\top-A^\top A,\eta\rangle_Fdt.
\]
正确的右速度方程是
\[
\boxed{\dot A=AA^\top-A^\top A.}
\]

对第二节得到的 L2 极小控制，上式先在分布意义成立。右侧属于 L1，故 A 有绝对连续代表；连续性使右侧连续，再 bootstrap 得到光滑性。这里不预先假设极小控制光滑。

### 3.2 对称与反对称部分

写 \(A(0)=S_0+K_0\)，\(S_0^\top=S_0,\ K_0^\top=-K_0\)。右侧对称，故 K(t)=K0，且
\[
\dot S=2(K_0S-SK_0).
\]
令 \(Q(t)=e^{2tK_0}\in SO(d)\)，则
\[
\boxed{A(t)=Q(t)S_0Q(t)^\top+K_0
=Q(t)A(0)Q(t)^\top.}
\]
所以 A 的 Frobenius 范数、全部奇异值、rank 和 trace 保持不变；解对所有实时间存在。

完整 flow 为
\[
\boxed{F(t)=e^{2tK_0}e^{t(S_0-K_0)}.}
\]
直接求导验证：
\[
\dot F F^{-1}
=2K_0+Q(t)(S_0-K_0)Q(t)^\top
=Q(t)S_0Q(t)^\top+K_0.
\]
因此
\[
\mathcal E=\frac T2(\|S_0\|_F^2+\|K_0\|_F^2)
=\frac T2\|A(0)\|_F^2.
\]
这是初值问题的闭式解，尚未给出由任意终点反演 A(0) 的通用闭式公式。

## 4. 精确的有限维全局最优化

令无量纲矩阵 \(N=TA(0)\)，定义
\[
\boxed{\Phi(N)=e^{N-N^\top}e^{N^\top}.}
\]
相应 flow 是
\[
F_N(t)=e^{(t/T)(N-N^\top)}e^{(t/T)N^\top},
\]
能量为 \(\|N\|_F^2/(2T)\)。最小值存在，且每个最优场均为第三节的初值解，故
\[
\boxed{\mathcal E^*(X,Y)=
\frac1{2T}\min_{N\in\mathbb R^{d\times d}}
\{\|N\|_F^2:\Phi(N)X=Y\}.}
\]
每个可行 N 给出一条可行控制；每个最优控制给出同能量的可行 N，因而两边完全等价。特别地，每个 \(F_*\in GL^+(d)\) 都存在 \(\Phi(N)=F_*\) 的解。这不要求 F* 有单一实矩阵 logarithm。

### 紧搜索域与求根的限度

任取可行正行列式扩展 \(F_{\rm ref}=Q_{\rm p}P\)，取 skew 矩阵 Omega 使 \(e^\Omega=Q_{\rm p}\)，令 L=log P 为对称实 logarithm。可行 polar 路径
\[
F_{\rm pol}(t)=e^{(t/T)\Omega}e^{(t/T)L}
\]
具有能量
\[
\mathcal E_{\rm ref}=(\|\Omega\|_F^2+\|L\|_F^2)/(2T).
\]
因此全局搜索可限制为闭球
\[
\|N\|_F^2\le\|\Omega\|_F^2+\|L\|_F^2.
\]
连续端点约束在此球中的可行集合是紧集。polar 路径仅提供上界，不保证其本身为 geodesic。

这个有限维问题仍非凸。单个 shooting 根只给出可行 geodesic 与能量上界。例如二维 \(N=2\pi J\)，
\(J=\begin{pmatrix}0&-1\\1&0\end{pmatrix}\)，满足 \(\Phi(N)=I\)，却消耗 \(4\pi^2/T\)；同端点的 N=0 给出零最优能量。

## 5. 自由终点、守恒量与 d*r 变量约化

取 \(U\in\mathbb R^{d\times r}\) 为 col(X) 的正交基，令
\[
V=YX^\dagger U.
\]
可达性成立时 X=U(U^T X)、Y=V(U^T X)，且 U^T X 满行秩，故
\[
F(T)X=Y\quad\Longleftrightarrow\quad F(T)U=V.
\]

### 5.1 末端横截条件

允许 \(\eta(0)=0\)、\(\eta(T)Y=0\)。此时
\(e^{\varepsilon\eta(T)}Y=Y\)，所以变分精确保持共享端点。内点 Euler 方程消去积分项，边界项给出
\[
\langle A(T),\eta(T)\rangle_F=0
\quad\text{对所有 }\eta(T)Y=0.
\]
线性映射 eta -> eta Y 的伴随是 Lambda -> Lambda Y^T，因此
\[
\boxed{A(T)=\Lambda Y^\top}
\]
对某个 d×n 的 Lambda 成立，特别地 rank A(T)<=r。这是自由终点极值的必要条件；任意可行 polar 路径不自动满足它。

### 5.2 独立核验守恒量

对满足 Euler 方程的 flow，直接求导得
\[
\frac d{dt}(F^\top A F^{-\top})
=
F^\top(A^\top A+\dot A-AA^\top)F^{-\top}=0.
\]
所以
\[
\boxed{F(t)^\top A(t)F(t)^{-\top}=A(0).}
\]
结合 \(Y=F(T)X\) 与末端横截条件，
\[
A(0)=F(T)^\top\Lambda Y^\top F(T)^{-\top}
=F(T)^\top\Lambda X^\top.
\]
于是
\[
\boxed{A(0)(I-UU^\top)=0.}
\]
其 rank<=r，再由正交共轭公式，整个最优场始终 rank<=r。

还有一个不依赖末端转置计算的检查：给定同一帧轨迹 W(t)=F(t)U，只需 A W=dot W。把 A 换成 A P_W，其中 \(P_W=WW^\dagger\)，不改变这条帧轨迹，却有正交分解
\[
\|A\|_F^2=\|AP_W\|_F^2+\|A(I-P_W)\|_F^2.
\]
最优场必满足 A=A P_W；取 t=0 再得 A(0)=A(0)UU^T。连续性使几乎处处条件延伸到端点。

### 5.3 无量纲有限参数

为避免与 cross-moment B 混名，令
\[
\Gamma=TA(0)U\in\mathbb R^{d\times r},\qquad N=\Gamma U^\top.
\]
因为 U^T U=I，有 ||N||_F=||Gamma||_F。因此全局问题进一步精确缩成
\[
\boxed{
\mathcal E^*(X,Y)=
\frac1{2T}
\min_{\Gamma\in\mathbb R^{d\times r}}
\left\{\|\Gamma\|_F^2:
\Phi(\Gamma U^\top)U=V\right\}.
}
\]
其 d*r 个未知与 d*r 个端点方程并不保证根唯一或求根容易；但所有全局最优场都在这个族内，可行根直接生成可执行连续矩阵场。第四节的范数球同样适用于 Gamma。r=0 时空矩阵问题的值为零。

### 5.4 至多 2r 维的活动子空间

令 \(\mathcal L=\operatorname{span}(U,\Gamma)\)，则 dim L<=2r。N=Gamma U^T 与 N^T=U Gamma^T 均保持 L，并在 L 的正交补上为零，所以
\[
F_N(t)|_{\mathcal L^\perp}=I,\qquad
A_N(t)|_{\mathcal L^\perp}=0.
\]
实际的 A_N(t) 还保持 rank<=r。取 L 的正交基后，两个矩阵指数可以限制到不超过 2r 的方阵；回到完整状态空间通过正交嵌入实现。

不能把 L 无条件替换成 span(X,Y)：单样本 y=-x 时，span(x,y) 只有一维，但有限能量实齐次 flow 需要额外旋转方向。此前 rank-1 反向端点例子正好说明这一点。

## 6. 与已执行 S/B/e 共享统计判据连接

假设统计来自真实、同坐标、正确配对的行/列数据，令
\[
S=XX^\top,\qquad B_{\rm m}=YX^\top,\qquad e=\|Y\|_F^2.
\]
已执行的 shared moment reference 先核验
\[
\epsilon=e-\operatorname{tr}(B_{\rm m}S^\dagger B_{\rm m}^\top)=0,
\qquad \operatorname{rank}B_{\rm m}=\operatorname{rank}S=r,
\]
以及 r=d 时 \(\det(B_{\rm m}S^{-1})>0\)。这些条件在 genuine paired rows 假设下正好给出共享可达性。

通过该门之后，取 U 为 range(S) 的正交基，即可构造
\[
\boxed{V=(B_{\rm m}S^\dagger)U.}
\]
这是因为 \(X^\dagger=X^\top S^\dagger\)。因此第五节全部 shooting 输入 U,V 均可由聚合 S、B_m、e 计算，不需重新收集 raw rows。e 用来核验关系残差，不能在可达门之前省略。

同一坐标、同一任务语义的数据分片可精确相加：
\[
S=\sum_j S_j,\quad B_{\rm m}=\sum_j B_{{\rm m},j},\quad e=\sum_j e_j.
\]
这提供了从已验证充分统计量到共享连续场候选的明确桥接。独立节点各自最小化本地端点并不替代全局 Gamma 约束；共享权重必须同时满足合并后的线性关系。

本结论继续保留真实配对、来源、样本覆盖和重复计数等假设。一般 tampered moment 声明不会因为通过 PSD 或部分必要条件就自动成为真实数据。此前 Fraction reference 的部分 assumption 检查也不是任意联合矩声明的完整 realizability 认证。这里不修改其 scope 或冻结代码。

这是硬约束问题：重复同一一致样本不改变可行映射，因而不改变最小能量；带噪 loss、样本权重和软目标是不同问题，需要重新写目标，不能把本结论直接替代 ridge 的 n/lambda 归一化。

## 7. 可供实现的导数和局部唯一性

矩阵指数的 Fréchet 导数记为
\[
L_{\exp}(M)[E]
=\int_0^1e^{(1-s)M}E e^{sM}ds.
\]
则
\[
D\Phi_N[H]
=L_{\exp}(N-N^\top)[H-H^\top]e^{N^\top}
+e^{N-N^\top}L_{\exp}(N^\top)[H^\top].
\]
对约化系统代入 H=deltaGamma U^T，并在右侧乘 U 即得端点 Jacobian。也可用标准块指数的右上块计算 L_exp。该式没有假定所有矩阵可交换。

在零点，
\[
D\Phi_0[H]=H,\qquad
D\{\Phi(\Gamma U^\top)U\}_{\Gamma=0}[\delta\Gamma]
=\delta\Gamma.
\]
逆函数定理因此保证：对固定 U，V 在 U 的充分小邻域内有唯一小 shooting 解 Gamma(V)，并且 Gamma(V)->0。它实际上也是唯一全局最优解：任一全局最优 Gamma 的范数不超过该小可行解的范数；V 足够近时，所有最优解都落在同一个局部单射邻域，故只能与 Gamma(V) 相等。

这里证明的是存在一个局部邻域，没有给出对任意 d 的可直接执行数值半径。实现不可只凭“看起来接近”就将普通 Newton 根标成已获全局证书。更一般的终点需要比较多个分支、使用严格下界，或者保留仅有可行上界的状态。

## 8. 有严格全局结论的特例

### 8.1 正定对称完整终点：任意 d

令固定终点 \(F_*=P=P^\top\succ0\)。则
\[
\boxed{A_*(t)=T^{-1}\log P,\qquad
\mathcal E^*=\|\log P\|_F^2/(2T).}
\]
这也是唯一最优场。

证明所需的下界可以直接给出。令 \(\ell_i(t)=\log\sigma_i(F(t))\)。在几乎处处可微的时刻，可在重复奇异值子空间中选择适当瞬时基，使
\[
\dot\ell_i=u_i^\top\operatorname{sym}(A)u_i.
\]
这些 rank-1 投影在 Frobenius 内积下正交，因此
\[
\sum_i\dot\ell_i^2\le\|\operatorname{sym}A\|_F^2.
\]
积分与 Cauchy–Schwarz 得
\[
\mathcal E\ge
\frac1{2T}\sum_i\log^2\sigma_i(F_*)
+\frac12\int_0^T\|\operatorname{skew}A\|_F^2dt.
\]
P 的对称 logarithm 路径达到此下界。任何其他最优场必须 skew A=0；再由 Euler 方程得 A 为常数对称矩阵，指数的对称实逆唯一，故只能是 log P/T。

### 8.2 共享子空间内的正定变换

若第五节的帧终点为 V=U P_r，\(P_r=P_r^\top\succ0\)，则
\[
A_*(t)=T^{-1}U(\log P_r)U^\top,
\]
\[
F_*(t)=I+U(P_r^{\,t/T}-I_r)U^\top,\qquad
\mathcal E^*=\|\log P_r\|_F^2/(2T).
\]
对矩形满列秩帧 W=FU 使用同一奇异值导数论证即给出下界，以上路径取等。唯一性也成立：等号要求 skew A=0，Euler 方程使其为常数；exp(TA) 是 SPD 并保持 col(U)，其 symmetric logarithm 在该子空间的限制固定为 log P_r，正交补的任何非零分量都会增加能量。

### 8.3 Normal：常控制 geodesic 与全局最优必须分开

实初始矩阵 N 是 normal，当且仅当
\[
NN^\top=N^\top N
\quad\Longleftrightarrow\quad
[\operatorname{sym}N,\operatorname{skew}N]=0.
\]
此时 \(\Phi(N)=e^N\)，A(t)=N/T 为常控制 geodesic。反向也成立：常控制若满足 Euler 方程，其初始矩阵必 normal。

若一个 normal 终点 M 具有实 normal logarithm N，则上述路径是可行 geodesic，能量 ||N||_F^2/(2T) 是上界。仅此不能断言它全局最优，非主分支的绕圈反例已在第四节给出。对 M 在 I 的充分小邻域内，principal log M 实且 normal；第七节的局部唯一性与范数比较才证明该小 logarithm 是唯一全局最优初值。这里没有提供一般大范围 normal 终点的全局闭式公式。

### 实 normal logarithm 的额外条件

Normal 且 det M>0 本身仍不足以推出存在实 logarithm。例如 M=diag(-1,-2) 实、normal、正行列式。若 e^N=M，则 N 与 e^N=M 交换；M 的两个特征值不同，任何与其交换的实 2×2 矩阵 N 都为对角矩阵，而实对角矩阵的指数为正对角，矛盾。

对实可逆 normal M，存在实 normal logarithm 的充要条件是：每一个不同的负实特征值的重数分别为偶数。证明如下。任何实 logarithm 与 M 交换，故保持每个负实特征空间；若某个这样的实空间维数为奇数，限制矩阵有实特征值，其指数为正数，不可能等于该空间上的负标量。反之，用实 normal 矩阵的正交块分解：正实特征值取实 log；非实共轭对 rho*R(theta) 取 log(rho)I+theta J；相同负实特征值两两配成 -rho I2，再取 log(rho)I+pi J，即构成实 normal logarithm。

因此已核读 arXiv:1409.7849v2 的 Lemma 5.2(iii) 那种仅由 normal GL+ 推出实 normal logarithm 的宽泛表述，不能不加条件用于本项目。上述反例与条件在本文自行证明；其 geodesic 公式和全局存在性另由第二至四节独立推导，不依赖该 logarithm 表述。

### 8.4 二维缩放旋转：全局闭式特例

令 d=2，完整终点为
\[
F_*=\rho R_\theta,\qquad \rho>0,\quad |\theta|\le\pi,
\quad R_\theta=e^{\theta J}.
\]
则
\[
\boxed{
A_*(t)=T^{-1}\bigl((\log\rho)I+\theta J\bigr),\qquad
\mathcal E^*=\frac{(\log\rho)^2+\theta^2}{T}.
}
\]
这是在整个实 2×2 控制类中的全局最优，并非只在常控制或 normal 控制子类中最优。

证明：全局极小 geodesic 已存在。对其无量纲初值写
\[
N=aI+H+kJ,\qquad H^\top=H,\quad\operatorname{tr}H=0.
\]
由 det Phi(N)=exp(tr N)=rho^2 得 a=log rho。令 \(H^2=b^2I\)，b>=0；二维 traceless symmetric 矩阵满足 HJ=-JH。因此
\[
(H-kJ)^2=(b^2-k^2)I,\qquad
\Phi(N)=\rho R_{2k}e^{H-kJ}.
\]
终点要求 \(e^{H-kJ}=R_{\theta-2k}\) 是旋转。

若 H=0，则 Phi(N)=rho R_k，可行 k=theta+2pi*m；最小成本由绝对值最小的 theta 分支取得。

若 H 不为零，写
\[
e^{H-kJ}=cI+s(H-kJ).
\]
旋转的对称无迹部分为零，因此 sH=0，必须 s=0。当 b^2-k^2>=0 时，
\(s=\sinh(\sqrt{b^2-k^2})/\sqrt{b^2-k^2}>0\)，在零处按极限取 1，不可能。故
\[
\omega=\sqrt{k^2-b^2}>0,\quad
s=\sin\omega/\omega=0,\quad \omega=m\pi,\ m\ge1.
\]
这种非 normal geodesic 的成本为
\[
\frac{a^2+b^2+k^2}{T}
=\frac{a^2+m^2\pi^2+2b^2}{T}
>
\frac{a^2+\pi^2}{T}
\ge\frac{a^2+\theta^2}{T}.
\]
所以它不可能优于上述常 normal 路径。证毕。|theta|<pi 时唯一最优；theta=pi 的两个方向 ±pi 均最优。所有唯一性均按 L2 几乎处处相同理解。

本特例不自动扩展成任意高维 normal 矩阵的全局最小 logarithm 公式。若人为要求高维控制保持指定的独立二维块，可以相加这些块的能量；取消块限制后不能仅靠该分块计算宣称全局最优。

### 8.5 精确回收已有单样本 rank-1 结果

对 d>=2 的非零 x,y，令 u0=x/||x||，rho=||y||/||x||，取端点夹角 theta∈[0,pi] 及一个合适的单位 v0 垂直于 u0。令
\[
a=\log\rho,\qquad
N=(a u_0+\theta v_0)u_0^\top.
\]
这是第五节 Gamma=a u0+theta v0 的 r=1 情形。在 (u0,v0) 平面上，
\[
N^\top=\begin{pmatrix}a&\theta\\0&0\end{pmatrix},
\qquad
N-N^\top=\begin{pmatrix}0&-\theta\\\theta&0\end{pmatrix}.
\]
令 tau=t/T，则
\[
F_N(t)=R_{\theta\tau}
\begin{pmatrix}
e^{a\tau}&\theta\tau\,\operatorname{exprel}(a\tau)\\
0&1
\end{pmatrix}
\]
在其余方向为恒等，exprel(0)=1。对 u0 的作用为
\(e^{a\tau}(\cos(\theta\tau)u0+\sin(\theta\tau)v0)\)，故 F(T)x=y，能量为
\[
((\log\rho)^2+\theta^2)/(2T).
\]
这恰好匹配已有单向量全局下界；不是额外假定 shooting 根最优。反向端点时 v0 不唯一；d=1 的异号情况仍不可达，同号时取标量 N=log(y/x)。

## 9. 可实现部分与尚未完成的工作

通过 genuine shared moment 可达门后，可构造 U,V 与一个可行扩展，再用 polar 能量给出 Gamma 的搜索半径。普通 Newton、局部最优化或多起点求根所得是候选上界。全局最优声明需要严格下界一致、已证明特例，或另外的完整全局优化证据。

正交基选择不影响问题：若 U'=U R，R 正交，则 V'=V R、Gamma'=Gamma R，Gamma' U'^T=Gamma U^T，能量相同。分片坐标、版本与来源应先核验。

连续 Cell 候选有明确形式：
\[
A_N(t)=T^{-1}Q_N(t)\Gamma U^\top Q_N(t)^\top,\qquad
Q_N(t)=e^{(t/T)(N-N^\top)}.
\]
A 可通过 rank<=r 的因子应用，F 在至多 2r 的活动子空间之外恒等。N 已知时可直接执行端点 Phi(N)；需要中间轨迹时可用精确
\(F_N(t_{j+1})F_N(t_j)^{-1}\)，再分别计矩阵指数、量化和执行误差。

已有 midpoint 冻结误差界可代入
\[
\sup_t\|A_N(t)\|_2=\|N\|_2/T,\qquad
\sup_t\|\dot A_N(t)\|_2
=\|NN^\top-N^\top N\|_2/T^2.
\]
精确 grid transition 没有该冻结误差，但仍有指数数值误差与固定点误差。

本稿没有新增原生/HIA shooting 实现，也不证明 Q24 幅度或字宽合同覆盖整个连续轨迹。r 接近 d 时，d*r 仍接近 d^2。此线性状态 flow 与真实 Transformer 全 backbone 参数动力学需要额外映射，不能从结构约化直接推出训练收益。

这里闭合的是限定模型的极小存在、正确 EP、所有极小路径的有限维表示、rank/活动子空间约束与所列特例的全局最优。任意终点的一般高效全局求解、真实 LLM 收益、硬件采用和去中心化总成本仍需对应证据。

## 10. 原始文献与归属

1. Robert J. Martin and Patrizio Neff (2016), **Minimal geodesics on GL(n) for left-invariant, right-O(n)-invariant Riemannian metrics**, Journal of Geometric Mechanics 8(3), 323–357. DOI 10.3934/jgm.2016010. [正式出版页](https://www.aimsciences.org/article/doi/10.3934/jgm.2016010)；[作者 arXiv:1409.7849v2](https://arxiv.org/pdf/1409.7849)。核读 geodesic 方程、Theorem 3.1、Theorem 4.7 与第 5 节。文献使用左速度，本稿由 F -> F^T 的等距对应并独立变分核对右速度符号。实 logarithm 条件按第八节单独核验。

2. Esteban Andruchow, Gabriel Larotonda, Lázaro Recht and Alejandro Varela (2014), **The left invariant metric in the general linear group**, Journal of Geometry and Physics 86, 241–257. DOI 10.1016/j.geomphys.2014.08.009. [正式出版页](https://www.sciencedirect.com/science/article/pii/S0393044014001879)；[作者 arXiv:1109.0520](https://arxiv.org/pdf/1109.0520)。核读 Euler 变分、normal 初始速度与双指数结构。该文包含复矩阵和 normalized trace；本稿固定实矩阵及未归一化 Frobenius 内积，不直接照搬其全部常数和适用范围。

3. 项目既有成果：SHARED_ENDPOINT_CONTROL_PROOF.zh-CN.md，blob c0ce012c83ddbd27aef0726d128a7c23458c447a；shared_moment_reachability.py，blob a4459b4f3486a35af1c57f0d6e6c1396a4a5d1c3；CELL_HIA_DISCRETE_BRIDGE_PROOF.zh-CN.md，blob a516f627507a9565fc4d4f06d67eae416835d3d4。充分统计可达门与实际测试归属保持不变，本稿未重跑这些测试。

本文以新增 Git blob 交付，不修改分支引用。全文为解析推导与原始文献核验，没有把引用当作本程序形式化证明，也没有把单个可行 geodesic 当作全局训练优化完成。
