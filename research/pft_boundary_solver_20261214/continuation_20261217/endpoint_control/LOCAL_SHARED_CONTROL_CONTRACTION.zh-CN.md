# 共享端点矩阵控制：显式收缩区域与唯一全局最小能量解

本稿补充 SHARED_MATRIX_GEODESIC_PROOF.zh-CN.md（Git blob 810b170d2b6687aab018d8e48568f00a3bfe1909）。结论仅针对无噪声、无逐元素幅度约束、允许任意实时间变化控制的模型
\[
\dot F(t)=A(t)F(t),\quad F(0)=I,\quad F(T)X=Y,\qquad
\mathcal E(A)=\frac12\int_0^T\|A(t)\|_F^2\,dt,\quad T>0.
\]
它给出一个明确的近恒等区域，在该区域内通过不需要 Jacobian 或训练反向传播的收缩迭代求出唯一全局最小能量场。算法仍是迭代求解，不把这一有限区域称为任意端点的通用闭式解。

全部定理在精确实数运算中成立。本文只实际执行了显示常数的标量计算和一项 BigInt 有理不等式核对，没有实现或运行新的浮点矩阵求解器，没有模型拟合、HIA 部署或硬件性能测量。

## 1. 规范化与已有有限维刻画

设 \(r=\operatorname{rank}X\ge1\)，\(U\in\mathbb R^{d\times r}\) 为 \(\operatorname{col}X\) 的任意正交基，即 \(U^\top U=I_r\)。数据通过共享端点可达性门后，定义 \(V=YX^\dagger U\)，则
\[
FX=Y \quad\Longleftrightarrow\quad FU=V.
\]
\(r=0\) 时，只有 \(X=Y=0\) 的一致约束可行，零场是唯一最小能量场，以下无需迭代。

定义
\[
\Phi(N)=e^{N-N^\top}e^{N^\top},\qquad
G(\Gamma)=\Phi(\Gamma U^\top)U,\quad
\Gamma\in\mathbb R^{d\times r}.
\]
先前已证的精确刻画为
\[
\mathcal E^*=\frac1{2T}\min_{\Gamma:\,G(\Gamma)=V}\|\Gamma\|_F^2. \tag{1}
\]
其依据不是假定任一 shooting 根最优：有界 \(L^2\) 极小序列的流及逆流一致有界、等度连续，弱 \(L^2\)/一致收敛和能量下半连续性给出极小值。最优场满足
\[
\dot A=AA^\top-A^\top A,
\quad A(t)=e^{2tK_0}A_0e^{-2tK_0},
\quad F(t)=e^{2tK_0}e^{tA_0^\top},
\]
其中 \(K_0=(A_0-A_0^\top)/2\)。自由末端变分与守恒量 \(F^\top A F^{-\top}=A_0\) 给出 \(A_0=A_0UU^\top\)，因此 \(N=TA_0=\Gamma U^\top\)。Frobenius 范数沿该流不变，故代价正是 (1)。反过来，每个满足端点方程的 \(\Gamma\) 都生成一条可行流，但一般根不必最优。

本稿用 (1) 证明局部收缩根恰是全局最优，而非只证明某个局部驻点。

## 2. 导数的显式、无维数常数上界

记 Frobenius 范数为 \(\|\cdot\|_F\)，矩阵谱范数为 \(\|\cdot\|_2\)。若 \(\|N\|_F\le\rho\)，则对任意 \(E\)，
\[
\|D\Phi_N[E]-E\|_F
\le 3\bigl(e^{3\rho}-1\bigr)\|E\|_F. \tag{2}
\]

**证明。** 令 \(A=N-N^\top,B=N^\top,D=E-E^\top\)。矩阵指数的 Fréchet 导数积分式给出
\[
D\Phi_N[E]
=\int_0^1 e^{(1-s)A}D e^{sA}e^B\,ds
+\int_0^1 e^A e^{(1-s)B}E^\top e^{sB}\,ds.
\]
因为 \(D+E^\top=E\)，分别从两个积分被积式减去 \(D,E^\top\)。对有序乘积用望远镜分解及
\(\|e^M\|_2\le e^{\|M\|_2}\)、
\(\|e^M-I\|_2\le e^{\|M\|_2}-1\)，每个差分别不超过
\[
(e^{\|A\|_2+\|B\|_2}-1)\|D\|_F,\qquad
(e^{\|A\|_2+\|B\|_2}-1)\|E\|_F.
\]
再用 \(\|D\|_F\le2\|E\|_F\)、\(\|A\|_2\le2\rho\)、\(\|B\|_2\le\rho\)，即得 (2)。这里不需要 \(N\) normal，也不交换不对易矩阵。上界偏保守，但有效。证毕。

映射 \(\Gamma\mapsto\Gamma U^\top\) 保持 Frobenius 范数，右乘 \(U\) 不增此范数，且 \(D\Phi_0[E]=E\)，所以
\[
G(0)=U,\quad DG_0[H]=H,\quad
\|DG_\Gamma-I\|_{F\to F}\le q_\rho:=3(e^{3\rho}-1)
\quad(\|\Gamma\|_F\le\rho). \tag{3}
\]
令 \(R(\Gamma)=G(\Gamma)-U-\Gamma\)。闭球是凸集，沿线段积分 (3) 可得
\[
\|R(\Gamma)-R(\widetilde\Gamma)\|_F
\le q_\rho\|\Gamma-\widetilde\Gamma\|_F,\qquad
\|R(\Gamma)\|_F\le q_\rho\|\Gamma\|_F. \tag{4}
\]

## 3. 明确可用的收缩区域

取 \(\rho=1/32\)，则 \(q:=3(e^{3/32}-1)<3/10\)。这个严格比较可以用有理数证明，无需信任浮点指数。对 \(0<x<3\)，由 \(k!\ge2\cdot3^{k-2}\;(k\ge2)\) 得
\[
e^x-1\le x+\frac{x^2}{2(1-x/3)}.
\]
代入 \(x=3/32\)：
\[
q\le\frac{585}{1984}<\frac3{10}. \tag{5}
\]

若 \(\delta:=\|V-U\|_F<(1-q)\rho\)，则
\[
\mathcal T(\Gamma)=\Gamma+V-G(\Gamma)
=(V-U)-R(\Gamma) \tag{6}
\]
将闭 \(\rho\) 球映入自身，而且是系数为 \(q<1\) 的收缩。Banach 定理给出球内唯一固定点 \(\Gamma_*\)，且 \(G(\Gamma_*)=V\)。

一个更容易精确检查、略保守的充分条件为
\[
\boxed{\|V-U\|_F\le\frac7{320}=0.021875.} \tag{7}
\]
由 (5)，(7) 严格蕴含 \(\delta<(1-q)\rho\)。因此即使 (7) 取等号，固定点仍严格在球内部。较大的理论半径 \((1-q)/32\) 约为 0.0220357680961413；该小数只用于阅读，严格门使用 (7)。

从 \(\Gamma_0=0\) 出发执行
\[
\boxed{\Gamma_{k+1}=\Gamma_k+V-
e^{\Gamma_kU^\top-U\Gamma_k^\top}
e^{U\Gamma_k^\top}U.} \tag{8}
\]
则所有迭代保持在闭球内，并且
\[
\|\Gamma_k-\Gamma_*\|_F
\le \frac{q^k}{1-q}\delta
<\frac1{32}\left(\frac3{10}\right)^k. \tag{9}
\]
例如精确算术下 13 次迭代后，参数误差小于
\(4.982259375\times10^{-9}\)。这不是对未经误差核验的 FP32/FP64 或 Q24 实现所作的精度承诺。

另外，对任意球内候选，
\[
(1-q)\|\Gamma-\Gamma_*\|_F
\le\|G(\Gamma)-V\|_F
\le(1+q)\|\Gamma-\Gamma_*\|_F. \tag{10}
\]
因此精确端点残差给出后验参数误差上界；无需知道真正的 \(\Gamma_*\)。

## 4. 为什么此根是唯一的全局最优场

收缩定理本身只保证球内唯一。全局最优性还必须使用 (1)。

\(\Gamma_*\) 生成可行流，故全局最小值存在且不大于其能量。设任意全局极小场的初始参数为 \(\Gamma_{\min}\)。由 (1)，
\[
\|\Gamma_{\min}\|_F^2/(2T)
\le\|\Gamma_*\|_F^2/(2T),
\]
所以 \(\|\Gamma_{\min}\|_F\le\|\Gamma_*\|_F<\rho\)。它又满足 \(G(\Gamma_{\min})=V\)。球内唯一性迫使 \(\Gamma_{\min}=\Gamma_*\)。

因此得到唯一最小初始矩阵 \(N_*=\Gamma_*U^\top\) 和唯一最优控制（作为 \(L^2\) 等价类）：
\[
F_*(t)=e^{(t/T)(N_*-N_*^\top)}e^{(t/T)N_*^\top},
\]
\[
A_*(t)=\frac1T
e^{(t/T)(N_*-N_*^\top)}N_*
e^{-(t/T)(N_*-N_*^\top)},\qquad
\mathcal E^*=\frac{\|\Gamma_*\|_F^2}{2T}. \tag{11}
\]
这不是把任一 shooting 根当作全局最优。全局低能量极小场必落入已证明唯一的球，是关键额外一步。球外仍可能存在高能量根。

## 5. 固定在 \(\operatorname{span}(U,V)\) 的至多 \(2r\) 维计算

令 \(\mathcal L_0=\operatorname{span}(\operatorname{col}U,\operatorname{col}V)\)，维数 \(m\le\min(d,2r)\)。本局部定理还可加强为：整个迭代及唯一最优场都支持在同一个固定子空间 \(\mathcal L_0\)。

若 \(\operatorname{col}\Gamma\subseteq\mathcal L_0\)，则 \(N=\Gamma U^\top\) 及 \(N^\top\) 均保持 \(\mathcal L_0\)，并在其正交补上为零。故 \(\operatorname{col}G(\Gamma)\subseteq\mathcal L_0\)。由于 \(\Gamma_0=0\)，(8) 归纳给出所有 \(\Gamma_k\) 的列均在 \(\mathcal L_0\)；极限也如此。

取精确正交基 \(W\in\mathbb R^{d\times m}\)，置
\(\widehat U=W^\top U,\widehat V=W^\top V,\widehat\Gamma=W^\top\Gamma\)。可完全在 \(m\) 维内执行：
\[
\widehat N_k=\widehat\Gamma_k\widehat U^\top,\qquad
\widehat\Gamma_{k+1}
=\widehat\Gamma_k+\widehat V
-e^{\widehat N_k-\widehat N_k^\top}
 e^{\widehat N_k^\top}\widehat U. \tag{12}
\]
每步只需两个至多 \(2r\) 维矩阵指数、矩阵乘加，不需求 Jacobian 或模型反向传播。原空间的流为
\(I+W(\widehat F(t)-I)W^\top\)，正交补上的流严格为恒等。

这比一般端点的“存在 \(\operatorname{span}(U,\Gamma_*)\) 的至多 \(2r\) 维支撑”更强，但只在本收缩区域内成立。一般端点不能预先把支撑限制为 \(\operatorname{span}(X,Y)\)：单样本反向端点仍需额外转向平面，而这种端点不满足 (7)。较大端点分成多个小步能构造可行路径，不自动给出整体全局最小能量。

## 6. 用聚合矩精确检查局部门，无需先数值正交化

对真实、对齐、处于同一特征坐标系的成对数据，已有统计
\[
S=XX^\top,\qquad B_{\rm m}=YX^\top,\qquad e=\|Y\|_F^2.
\]
先前已执行的参考实现用
\(\epsilon=e-\operatorname{tr}(B_{\rm m}S^\dagger B_{\rm m}^\top)=0\)、
秩保持及满秩时的正取向门判断共享可达性。通过这些门之后，
\[
M=B_{\rm m}S^\dagger,\qquad P=SS^\dagger=UU^\top,\qquad V=MU.
\]
因为 \(MP=M\)，有
\[
\boxed{\|V-U\|_F^2=\|M-P\|_F^2.} \tag{13}
\]
证明为
\(\|(M-I)U\|_F=\|(M-I)UU^\top\|_F=\|M-P\|_F\)，其中右乘 \(U^\top\) 对这类矩阵保持 Frobenius 范数。

因此下式是 (7) 的完全等价平方形式：
\[
\boxed{\|B_{\rm m}S^\dagger-SS^\dagger\|_F^2
\le\frac{49}{102400}.} \tag{14}
\]
若原矩及 \(S^\dagger\) 用已有 Fraction 算法精确表示，(14) 可以只用有理数算术判断，不必先对 \(S\) 做浮点特征分解或 QR，也不必重新收集 raw rows。另一等价表达为
\[
\operatorname{tr}(B_{\rm m}(S^\dagger)^2B_{\rm m}^\top)
-2\operatorname{tr}(B_{\rm m}S^\dagger)+r.
\]
这里出现 \((S^\dagger)^2\)；不能把它误换成残差可行性门里的单次 \(S^\dagger\)。

换基 \(U\mapsto UQ,V\mapsto VQ\)（\(Q\) 正交）不改变门、最优能量或原空间矩阵 \(N_*\)；对应 \(\Gamma\mapsto\Gamma Q\)。

这些统计在同坐标系的数据分片之间按加法精确合并，因而局部门和唯一控制问题均由合并统计决定。定理仍以真实配对、样本对齐、无重复覆盖且统计可信为条件；PSD 或某个矩摘要本身不能证明这些来源事实。此结果没有修改冻结的 native 验证器或现有 Fraction 参考实现。

## 7. 误差传播与可以检查的残差

在球内，(2) 还给出
\[
\|\Phi(N)-\Phi(\widetilde N)\|_F
\le(1+q)\|N-\widetilde N\|_F.
\]
因此由近似 \(\Gamma_k\) 构造的终态算子误差不超过
\((1+q)\|\Gamma_k-\Gamma_*\|_F\)。对 \(s=t/T\in[0,1]\)，同样有
\[
\|\Phi(sN_k)-\Phi(sN_*)\|_F
\le s(1+q)\|\Gamma_k-\Gamma_*\|_F. \tag{15}
\]
候选的常范数 geodesic 能量与最优能量之差满足绝对误差界
\[
\left|\frac{\|\Gamma_k\|_F^2-\|\Gamma_*\|_F^2}{2T}\right|
\le \frac{\rho}{T}\|\Gamma_k-\Gamma_*\|_F. \tag{16}
\]
未达到端点的候选能量不必高于约束最优值，所以 (16) 使用绝对值，不能把它误写成所有未收敛迭代都是可行上界。

若实际执行
\[
\widetilde\Gamma_{k+1}
=\mathcal T(\widetilde\Gamma_k)+\eta_k,\qquad
\|\eta_k\|_F\le\varepsilon_k,
\]
并已保证迭代保持在闭球内，则
\[
\|\widetilde\Gamma_k-\Gamma_*\|_F
\le q^k\|\widetilde\Gamma_0-\Gamma_*\|_F+
\sum_{j=0}^{k-1}q^{k-1-j}\varepsilon_j. \tag{17}
\]
若 \(\varepsilon_j\le\varepsilon\)，足够的球不变条件为
\(\delta+q\rho+\varepsilon\le\rho\)，误差项上界为
\(\varepsilon(1-q^k)/(1-q)\)。步数增加不能消除固定量化误差平台。

若计算出的端点残差为 \(\widetilde r\)，且对该点的 \(G\) 求值有经过证明的误差上界 \(\varepsilon_G\)，则
\[
\|\Gamma-\Gamma_*\|_F
\le \frac{\|\widetilde r\|_F+\varepsilon_G}{1-q}. \tag{18}
\]
这才是浮点/区间实现可使用的后验接口。未经验证的残差小数不自动成为严格证书。

既有 HIA Q24 head 的有符号除法向零截断，不能默认每坐标只有半个量化格误差。仅在“所有其他运算精确、最后一次向零量化”这个限定假设下，\(m\times r\) 更新的量化误差小于 \(\sqrt{mr}\,2^{-24}\)；实际乘加、矩阵指数、输入基的正交性误差必须另计。参数幅度、原生维数限制与 \(A=N/T\) 的时间缩放仍要独立验收。

## 8. 小范数矩阵指数的有限次多项式求值接口

本区域中
\(\|N-N^\top\|_2\le1/16\)、\(\|N^\top\|_2\le1/32\)。因此可以给出有明确截断误差的求值方案。

令 \(P_8(Z)=\sum_{j=0}^8 Z^j/j!\)。一般 Taylor 尾界为
\[
\|e^Z-P_8(Z)\|_2
\le e^{\|Z\|_2}\frac{\|Z\|_2^9}{9!}.
\]
用 \(e^x\le(1-x)^{-1}\;(0\le x<1)\)，分别得到
\[
\tau_A=\frac1{15\cdot2^{32}\cdot9!},\qquad
\tau_B=\frac1{31\cdot2^{40}\cdot9!}.
\]
这里 \(A=N-N^\top\) 是反对称矩阵，故 \(\|e^A\|_2=1\)，
\(\|P_8(A)\|_2\le1+\tau_A\)。于是
\[
\|e^Ae^{N^\top}-P_8(A)P_8(N^\top)\|_2
\le \frac{32}{31}\tau_A+(1+\tau_A)\tau_B
<2^{-54}. \tag{19}
\]
最后的严格比较可以清分母用整数验证。实际 BigInt 核对使用
\[
D_A=23378365985587200,\quad
D_B=12368714164108001280
\]
及
\[
(32D_B+31D_A+31)\,2^{54}<31D_AD_B,
\]
结果为 True。对应分子为
396523582597009244191，分母为
8963970121488626532383433053700096000。

在精确矩阵算术下，以两个八次多项式替代两个指数，对 \(G\) 的单次求值误差小于 \(\sqrt r\,2^{-54}\)。可将这一截断项放入 (17)。若矩阵乘加使用浮点、定点或区间表示，还需加入各次运算的舍入、溢出与输入表示误差；(19) 只证明截断误差，不是整个浮点实现的误差上界。

为避免直接从接近恒等的指数乘积中相减造成有效数字损失，可求
\(E_A=e^A-I,E_B=e^{N^\top}-I\)，用
\[
\Phi(N)-I=E_A+E_B+E_AE_B.
\]
Taylor 从一次项开始就能计算这两个小量。此恒等式改善实现方式，但不能替代完整舍入误差分析。

这是有界次数的求值方案，不是本审阅代理已经实现、计时或原生部署的代码。真正部署可选择带可靠误差包络的矩阵指数，或按此多项式建立逐步误差账；现有 HIA 的编译/执行成本仍须实测。

## 9. 可手核特例和结论边界

标量 \(d=r=1,U=1,V=1.01\) 满足 (7)。此时
\(G(\gamma)=e^\gamma\)，迭代为
\(\gamma_{k+1}=\gamma_k+1.01-e^{\gamma_k}\)，唯一根为
\(\gamma_*=\log1.01\)，全局最小控制为常数
\(A=\log1.01/T\)。这里是解析核对，没有把该例写成已执行的收敛回执。

单样本二维小转向取 \(U=e_1\)、\(V=(\cos\theta,\sin\theta)^\top\)，
\(\|V-U\|=2|\sin(\theta/2)|\)。满足 (7) 时，先前 rank-one 闭式给
\(\Gamma_*=\theta e_2\)（取主小角）。它与 (11) 一致。反向端点的距离为 2，明确不在本区域内。

本稿闭合的是：限定共享齐次线性控制模型里，一个明确可检查区域的可达、唯一全局最小性、收敛率、固定低维计算和误差接口。它不从一对 prompt/answer 唯一恢复历史 LLM 权重，不指定文本到同维状态的映射，不证明非线性模型任务收益，不解决跨节点数据来源认证，也不证明任何训练或部署速度提升。

同样，近恒等门可由真实同坐标聚合统计精确判断，并不代表任意 PSD 声明已经拥有真实数据实现。端点可达性、数值求解误差、离散 Cell/HIA 合同、模型实际 forward 的任务质量，仍是四个不同的验收对象。

## 10. 依据与执行披露

矩阵控制的全局存在、Euler–Poincaré 方程、低秩变分和有限维 shooting 主证明见本仓库
SHARED_MATRIX_GEODESIC_PROOF.zh-CN.md，blob 810b170d2b6687aab018d8e48568f00a3bfe1909。
本稿直接给出导数界、Banach 构造和全局唯一性的证明，不把它们假托为外部论文对本 HIA 实现的形式化认证。

右/左不变矩阵群几何的背景原始文献：
Martin 与 Neff，Journal of Geometric Mechanics 8(3), 323–357 (2016)，
https://www.aimsciences.org/article/doi/10.3934/jgm.2016010 。
其约定需经转置映射与本右不变控制模型对应；本稿不使用“任意 normal GL+ 矩阵都有实对数”这一不正确的无条件表述。

本审阅代理实际工具执行仅包括：

1. binary64 计算 \(q\approx0.29485542092347755\)、显示半径和 13 次理论误差小数。
2. BigInt 精确验证 (19) 清分母后的整数不等式。

本稿没有新的矩阵求解实际运行、区间矩阵证书、独立执行审计、模型训练或硬件测量。根代理正在另行实现的数值原型应以独立源码和真实回执报告。这些执行事实的限制不削弱精确算术定理，但限制了任何关于当前工程实现和性能的声明。
