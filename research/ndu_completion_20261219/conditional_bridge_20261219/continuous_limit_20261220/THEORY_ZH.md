# 从有限事件递归 NDU 到连续控制：一致性、误差和实际资格检查

## 1. 要建立的联系

有限事件生成器可以直接定义递归效用和预算内最优策略。要使用连续 SDE、BSDE 或 Merton 型 HJB，还必须证明离散事件逼近相应连续状态过程和递归算子。本篇为明确的标量 Bernoulli Euler 族建立联系，并给出经典解条件下的价值误差界。

本篇与相邻 discrete_recursive_20261220 的固定合成候选模型相互独立。后者的 text/image 候选质量不是本篇的 Euler 小步；两个检查器的通过结果不能合成真实媒体连续极限的证明。本篇数值检查采用已知系数、固定策略和正弦终端效用，没有训练神经模型。

check_limit.py 和 PROTOCOL.json 已在运行前发布于提交 **e6a4689d8df88c6508abb5d330bd2a1251f5e84d**。随后一次执行生成新的 RESULTS.json，完整原结果保持不变。

## 2. 网格、状态和递归算子

取终点 T、均匀步长 h=T/N、时间 t_k=kh，空间为整个实数轴。动作集合 A 非空，可以有限，也可以是系数对动作一致受控的紧集。以下采用上确界，最优动作选择器的存在是另外的实现条件。

对每个 (t,x,a)，设 b、sigma 和 p 已知，且

\[
|b|+|\sigma|\le K,\qquad
\varepsilon\le p\le1-\varepsilon,\quad 0<\varepsilon\le\tfrac12.
\tag{C1}
\]

这些量在一次算子计算中固定，不依赖未知续接值。令 q=1-p，定义

\[
\xi_+=\sqrt{q/p},\qquad \xi_-=-\sqrt{p/q},\qquad
x_\pm=x+bh+\sigma\sqrt h\,\xi_\pm.
\tag{C2}
\]

概率为 p、q，因此 E[xi]=0、E[xi^2]=1，第三矩为

\[
m_3=\mathbb E[\xi^3]=\frac{1-2p}{\sqrt{pq}}.
\tag{C3}
\]

条件（C1）使所有有限阶噪声矩一致有界。给定有界函数 v，令

\[
m=pv(x_+)+qv(x_-),\qquad
z=\sqrt{\frac{pq}{h}}\,[v(x_+)-v(x_-)].
\tag{C4}
\]

单动作值 y=T_h^a v(x) 由隐式方程定义：

\[
y=m+h f(t,x,a,y,z).
\tag{C5}
\]

driver 对 y,z 连续可微，在所有相关自变量上满足

\[
|f_y|\le L_y,\qquad |f_z|\le L_z,\qquad
|f(t,x,a,0,0)|\le C_0.
\tag{C6}
\]

控制算子与离散终端问题为

\[
T_hv(x)=\sup_{a\in A}T_h^av(x),\qquad
V_N^h=G,\qquad V_k^h=T_h[V_{k+1}^h].
\tag{C7}
\]

第 k 步时间固定为 t_k。这里没有空间插值、截断边界、随机回归或近似求根误差；这些误差需要另加到第 5 节的递推中。

## 3. 唯一性、单调性和稳定性

若 hL_y<1，映射 y -> m+h f(t,x,a,y,z) 在实数轴上压缩，故有唯一不动点，且 D=1-h f_y>=1-hL_y>0。这只保证值定义明确，动态最大化还需要比较条件。

对两个续接值隐式微分：

\[
\frac{\partial y}{\partial v_+}=\frac{p+f_z\sqrt{hpq}}D,
\qquad
\frac{\partial y}{\partial v_-}=\frac{q-f_z\sqrt{hpq}}D.
\tag{C8}
\]

若

\[
hL_z^2<\min\{p/q,q/p\},
\tag{C9}
\]

则两项在所有相关续接值上为正。统一充分条件为

\[
hL_z^2<\frac{\varepsilon}{1-\varepsilon}.
\tag{C10}
\]

这里使用整个续接值域上的导数界，不是只检查一次求根点。于是单动作算子保持逐点顺序，对动作取上确界也保持顺序，可以做递归比较。

式（C8）的边权之和为 1/D，通常不等于 1，不能当作估算实际资源的物理概率。单调性成立时，对两组续接值间的线段积分给出

\[
\|T_h^a v-T_h^a w\|_\infty\le r_h\|v-w\|_\infty,
\qquad r_h=(1-hL_y)^{-1}.
\tag{C11}
\]

上确界的差不超过对应动作差的上确界，所以同一界适用于 T_h。将 v=0 代入隐式方程，得到

\[
\|T_h0\|_\infty\le hC_0r_h.
\tag{C12}
\]

若 hL_y<=1/2，则 r_h^N<=exp(2L_yT)。递推得到

\[
\max_k\|V_k^h\|_\infty
\le e^{2L_yT}(\|G\|_\infty+C_0T).
\tag{C13}
\]

这给出不随网格细化发散的价值界。没有单调性时，绝对边权之和可能更大，不能沿用此证明。直接用 z 的粗 Lipschitz 界得到 1+O(sqrt(h)) 再连乘，也不能代替（C11）。

## 4. 局部一致性与偏斜噪声

设 phi(t,x) 具有一致有界的二阶时间导数、四阶空间导数及所需混合导数。以下余项常数对 t,x,a 一致。将 v(x')=phi(t+h,x') 代入（C4）。Taylor 展开及噪声矩给出

\[
m=\phi+h\left(\phi_t+b\phi_x+\tfrac12\sigma^2\phi_{xx}\right)
+O(h^{3/2}),
\tag{C14}
\]

以及

\[
z=\sigma\phi_x+\tfrac12\sigma^2m_3\phi_{xx}\sqrt h+O(h).
\tag{C15}
\]

隐式方程、driver 的 Lipschitz 界及 phi 的有界性给出 y-phi=O(h)。因此

\[
\frac{T_h^a[\phi(t+h,\cdot)](x)-\phi(t,x)}h
=\phi_t+b\phi_x+\tfrac12\sigma^2\phi_{xx}
+f(t,x,a,\phi,\sigma\phi_x)+O(\sqrt h).
\tag{C16}
\]

当所有网格、状态和动作均取 p=1/2 时，m_3=0。式（C14）的余项提升为 O(h^2)，式（C15）的误差为 O(h)，所以式（C16）的余项提升为 O(h)。p 只是接近 1/2 时，阶数还取决于其随 h 接近的速率。

对动作取上确界保留一致余项，对应连续终端方程为

\[
u_t+\sup_{a\in A}\left[
b(t,x,a)u_x+\tfrac12\sigma(t,x,a)^2u_{xx}
+f(t,x,a,u,\sigma(t,x,a)u_x)
\right]=0,\qquad u(T,x)=G(x).
\tag{C17}
\]

z=sigma*u_x 是递归效用对连续噪声的系数，不是 encoder latent，也不是可随意改变而不受动力学约束的输出权重。

### 概率参数的具体后果

保持 b、sigma、f 不变且 p 统一远离 0、1，只改变标准化 Bernoulli 噪声形状，不改变（C17）的主阶生成元。p 仍改变有限步价值和第三矩误差。仅优化这个 p，不能据此宣布连续极限下得到了不同的漂移、方差或 Merton 资产收益。

如果实际模型的 p 同时改变 b、sigma、driver、状态或动作可行域，必须一起分析这些依赖。价值收敛也不自动给出参数梯度收敛；交换导数和极限需要独立条件。

## 5. 经典解条件下的全局价值误差

**命题。** 假设（C1）、（C6）、（C9）统一成立，hL_y<=1/2，G 有界，且（C17）存在具有第 4 节一致有界导数的有界经典解 u。采用完整实数空间上的精确算子（C7），则存在与 h 无关的 C，使

\[
\max_k\|V_k^h-u(t_k,\cdot)\|_\infty
\le CT e^{2L_yT}\sqrt h.
\tag{C18}
\]

当 p 恒为 1/2 时，右侧的 sqrt(h) 可替换为 h。

**证明。** 将 u 代入一致性公式并使用（C17），局部缺陷满足

\[
\|T_h[u(t_{k+1},\cdot)]-u(t_k,\cdot)\|_\infty\le Ch^{3/2}.
\]

令 e_k=||V_k^h-u(t_k)||_infty。精确终端条件给 e_N=0，稳定性给

\[
e_k\le r_he_{k+1}+Ch^{3/2}.
\]

展开至终端，使用最多 N 项和 r_h^N<=exp(2L_yT)，即得（C18）。对称情形的局部缺陷为 Ch^2，同样得到 O(h)。证毕。

命题假设经典解及其正则性已经存在，没有证明一般控制模型都具备这些条件。一般黏性解的数值收敛需要比较原理、单调性、稳定性、一致性及适当边界处理。Barles–Souganidis（1991）给出了相应通用框架。Bouchard–Touzi（2004）讨论前向—后向 SDE 的离散近似及条件期望近似误差；本篇特定 Bernoulli 公式及光滑误差推导是另行写出的有限模型分析。[1,2]

### 近似 critic、求根误差与量化

若每一步实现相对精确 T_h 的 sup 范数误差至多 eta_h，则相同递推额外带来

\[
\max_ke_k\le e^{2L_yT}\left(CT h^\gamma+\frac{T\eta_h}{h}\right),
\qquad\gamma=\tfrac12\ \text{或}\ 1.
\tag{C19}
\]

所以 eta_h=o(h) 是在此最坏情况界下使额外误差消失的充分条件。保持原 O(h^gamma) 阶，一个充分要求是 eta_h=O(h^(1+gamma))。该界没有利用误差抵消或特殊收缩，不能解释为所有实现的必要条件。

固定 Q16.16 精度或固定误差 critic 不自动满足网格细化条件。HIA 对机器码核的功能正确性验证，也不会自动验证模型逼近、数值精度、外部价值标定或动作间隔。每个动作值误差至多 e 时，选择正确唯一动作的充分间隔为大于 2e；动作间隔随 h 缩小时，精度也需要相应提高。

## 6. 可独立求值的 Fourier 检查

实际检查采用固定策略的标量模型

\[
dX_t=b\,dt+\sigma\,dW_t,\qquad
f(y,z)=\alpha y+\beta z,\qquad G(x)=\sin(kx).
\tag{C20}
\]

将正弦复指数形式代入线性方程，得到 t=0 的连续精确解

\[
u(0,x)=\operatorname{Im}\left[
e^{ikx}\exp\left(T[\alpha-\tfrac12k^2\sigma^2
+ik(b+\beta\sigma)]\right)\right].
\tag{C21}
\]

单步离散权重和 Fourier 乘子是

\[
A_+=\frac{p+\beta\sqrt{hpq}}{1-\alpha h},\quad
A_-=\frac{q-\beta\sqrt{hpq}}{1-\alpha h},\qquad
g_h=e^{ikbh}\left[A_+e^{ik\sigma\sqrt h\xi_+}
+A_-e^{ik\sigma\sqrt h\xi_-}\right].
\tag{C22}
\]

N 步离散值为 Im[e^(ikx) g_h^N]。k=1 或 2 非零，x 在实数轴上遍历全部相位，故全空间 sup 范数误差正好是

\[
\left|g_h^N-e^{T[\alpha-k^2\sigma^2/2+ik(b+\beta\sigma)]}\right|.
\tag{C23}
\]

这里不需要用稀疏空间采样估计最大误差。对 h 趋于 0，选择 g_h 近于 1 的连续对数分支，可展开为

\[
\log g_h=h\Lambda+c_3h^{3/2}+O(h^2),\qquad
\Lambda=\alpha-\tfrac12k^2\sigma^2+ik(b+\beta\sigma),
\tag{C24}
\]

其中

\[
c_3=m_3\left(-\tfrac12\beta k^2\sigma^2-\frac{i k^3\sigma^3}{6}\right).
\tag{C25}
\]

因此 c3 是 log(g_h)/h 中 sqrt(h) 项的系数；在未除 h 的 log(g_h) 中它乘 h^(3/2)。一般偏斜 p 给出非零 c3，累计主误差为 O(sqrt(h))，对称 p 消除此项。

独立核对还按终端正事件个数 j=0,...,N 计算

\[
\sum_{j=0}^{N}\binom Nj A_+^jA_-^{N-j}
\sin\left(k[x+bT+\sigma\sqrt h(j\xi_++(N-j)\xi_-)]\right).
\tag{C26}
\]

它独立于 Fourier 幂运算，但仍共享相同的已声明单步权重；这是对组合求值的独立核对，不是独立验证所有建模假设。

## 7. 实际结果与证据身份

固定参数 alpha=0.15、beta=0.25、b=0.1、sigma=0.7、T=1。取 p=0.2、0.5、0.8 和 k=1、2，共六例。每例 N=16、32、64、128、256、512、1024、2048、4096，共 54 个完整误差记录。终端二项和在 N=16、32、64 和 x=-1.1、0、0.7 核对，共 54 次比较。参数、步数和检查点都在执行前封存。

| p | k | N=16 的 sup 误差 | N=4096 的 sup 误差 | 最后一次倍增阶数 |
|---:|---:|---:|---:|---:|
| 0.2 | 1 | 0.02743546058 | 0.001780307314 | 0.49821738 |
| 0.2 | 2 | 0.08322526423 | 0.005284885317 | 0.49814464 |
| 0.5 | 1 | 0.001683195977 | 0.000006510867310 | 1.00005530 |
| 0.5 | 2 | 0.009419979989 | 0.00003588618303 | 1.00013953 |
| 0.8 | 1 | 0.03021444518 | 0.001791222393 | 0.50186934 |
| 0.8 | 2 | 0.09271917248 | 0.005321283516 | 0.50224544 |

所有检查步的隐式分母为正，两个边权非负。所有最终误差小于对应初始误差。终端二项和对 Fourier 求值的最大绝对差为 **7.993605777301127e-15**。

passed 的实际断言是：分母和边权准入、二项和/Fourier 差小于 2e-12，以及末层误差低于首层误差。阶数是完整表中的观测，没有另设通过阈值，也没有事后修改阈值。六例有限检查支持上述预测，不能代替第 5 节的条件证明。

执行环境记录 Python 3.12.16，实际局部 CPU 检查耗时 0.0050687379989540204 秒。此解析资格检查耗时不代表模型训练、GPU 推理或 HIA 加速。

| 文件 | 字节数 | SHA256 |
|---|---:|---|
| check_limit.py | 4840 | de8693089f54006a37d1888954b0248a7de2ea966d0fc4f8582a3f3d6781827f |
| PROTOCOL.json | 1450 | c10423db380790b40751f19f983fba057e49292d305f10b20ac5cbe215802e82 |
| RESULTS.json | 17243 | dfb3ec5b28d1d1d027598362db39fba1a1e561b71cd28a9a1a7d3bda51a777f5 |

结果中的源 SHA 与预先发布的两份输入完全一致。复核者须选新的输出文件名；检查器拒绝覆盖现有结果。

## 8. 对 Hepta 训练和推理的含义

真实 token、候选图像、语音片段或视频片段可以直接作为离散事件建模，不需要先连续化。只有当某一 latent dynamics 具备声明的漂移、协方差和小步尺度时，才采用连续 HJB 或 BSDE 近似，并把近似误差与真实生成实验一起报告。

本篇提供可核对的离散—连续接口：概率空间、时间尺度、噪声归一化、driver、比较条件和数值精度必须共同固定。单独学习 encoder 初值无法补足这些对象。全局 NDU 训练还需要把 decoder 实际事件律、encoder 的闭环状态依赖、续接价值估计和外部评价目标绑定到同一问题。

HIA 可以承载符合契约的概率/价值计算、确定性资源检查和动作选择核，让实现、输入身份、机器码与执行结果可核验。它不能替代生成模型学习、转移模型校准、外部效用验证或资源成本测量。本篇没有新增 HIA 编译或自然多模态实验。

## 参考来源

1. G. Barles and P. E. Souganidis (1991). Convergence of approximation schemes for fully nonlinear second order equations. Asymptotic Analysis 4(3), 271–283. [官方出版页](https://journals.sagepub.com/doi/10.3233/ASY-1991-4305)。引用其单调、稳定、一致和比较原理框架；本篇特定算子公式与误差递推已完整展开。
2. B. Bouchard and N. Touzi (2004). Discrete-time approximation and Monte-Carlo simulation of backward stochastic differential equations. Stochastic Processes and their Applications 111(2), 175–206. [官方出版页](https://www.sciencedirect.com/science/article/pii/S0304414904000031)。引用其 BSDE 离散化与条件期望近似背景，没有将该文一般结果直接套到实际 token 生成器。
