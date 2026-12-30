# 四通道 LoRA 与共享评分头的有限观测降维和非线性下降界

本稿延续共享一行评分器的必要半径研究。固定捕获特征上的 10% head 球不能同时满足全部历史目标的零间隔条件；这里扩大允许编辑的集合，加入 head 前四个 GELU 通道。扩大集合不代表已经找到可行解、通过 native 执行门或获得未见输入收益。

以下为实数算术结论；存储、F32 执行和捕获绑定须独立检验。使用的链式求导、正交投影、Taylor 余项与 Gauss–Newton 模型是标准数学工具，本稿把它们连接到实际可编辑图、物理预算、七候选组规范及已有分布式误差摘要。

## 1. 图、基线和必须固定的对象

LayerNorm 后输入为 \(h_i\in\mathbb R^d\)，本次 \(d=768\)。仅后一线性层前 \(p=4\) 行可变，其 LoRA 固定 \(B\in\mathbb R^{p\times k}\)、编辑 \(A\in\mathbb R^{k\times d}\)，本次 \(k=2\)。假设 B 满列秩，LayerNorm、前序模块、base 权重和 bias、B、其余 764 行均固定。

用 \(A_0\) 表示基线，\(z_i\in\mathbb R^p\) 表示基线四行 pre-GELU，\(u_i\in\mathbb R^d\) 表示基线 GELU 后完整特征。E 将 p 维向量嵌入前四坐标。在一致实数图上，\(E^Tu_i=\phi(z_i)\)，且
\[
u_i(\Delta A)=u_i+E[\phi(z_i+B\Delta A h_i)-\phi(z_i)],\qquad
f_i(\Delta A,\Delta w)=(w_0+\Delta w)^Tu_i(\Delta A)+b_0.\tag{1}
\]
共享标量 bias 固定，在组内居中后消失。这里没有未声明的 LoRA scale；若实际存在，应吸收进 B 并同步物理预算。

不能仅凭 GELU 后值全局恢复 z。精确 GELU \(\phi(x)=x\Phi(x)\) 在负半轴不单调；某些负输出有两个 preimage。必须绑定实际 pre-GELU 或由完整原图重算并验证。

若捕获 F32 的 \(E^Tu_i\) 与 \(\phi(z_i)\) 只有容差匹配，式 (1) 定义的是以捕获值为锚的实数模型。设 \(e_i=E^Tu_i-\phi(z_i)\)，它与一致实数图的分数差为 \((E^T(w_0+\Delta w))^Te_i\)，绝对值不超过 \(\|E^T(w_0+\Delta w)\|\|e_i\|\)。该绑定误差须单独记录，不能计入导数余项后悄然忽略。

## 2. 精确 GELU 的常数和固定 head 的导数

以 \(\varphi\)、\(\Phi\) 表示标准正态密度及分布函数：
\[
\phi'(x)=\Phi(x)+x\varphi(x),\quad
\phi''(x)=(2-x^2)\varphi(x),\quad
\kappa:=\sup|\phi''|=\sqrt{2/\pi},\quad
g:=\sup|\phi'|=\Phi(\sqrt2)+\sqrt2\varphi(\sqrt2).\tag{2}
\]
\(\kappa\approx0.7978845608\)，\(g\approx1.1289041452\)。证明：\((\phi'')'(x)=x(x^2-4)\varphi(x)\)，只需比较 0、±2 和无穷远的绝对值，最大在 0。\(\phi'\) 驻点为 ±√2，且 \(\phi'(-x)=1-\phi'(x)\)，端点极限为 0、1，所以其最大绝对值在 √2。

对任意实数 x,t：
\[
|\phi(x+t)-\phi(x)-\phi'(x)t|\le\kappa t^2/2,\qquad
|\phi(x+t)-\phi(x)|\le g|t|.\tag{3}
\]
无须假定激活保持某个模式；GELU 不是分段仿射函数。

固定 head w，记 \(w_4=E^Tw\)。以矩阵 A 为参数的解析 Jacobian 是
\[
\nabla_A f_i=\{B^T[w_4\odot\phi'(z_i+B\Delta A h_i)]\}h_i^T.\tag{4}
\]
对方向 D，Hessian 二次型是
\[
D^2f_i[A](D,D)=\sum_jw_{4,j}\phi''(z_{i,j}(A))(b_j^TDh_i)^2,
\]
所以 Hessian 算子范数至多
\[
L_i^A=\kappa\|w_4\|_\infty\|B\|_2^2\|h_i\|_2^2.\tag{5}
\]
证明：取绝对值后应用 (2) 与 \(\|BDh_i\|\le\|B\|_2\|D\|_F\|h_i\|\)；两个不同方向的双线性界相同。因此 Jacobian 全局 Lipschitz，输出一阶余项至多 \(L_i^A\|D\|_F^2/2\)。这是解析求导，不能称为无需任何导数，也不能据此推断损失凸。

## 3. 物理正交坐标和有限观测降维

令 H 的行为 \(h_i^T\)。先作精确数学假设：V 的列是 H 行空间的正交基，维数 r；\(B=Q_bR_b\)、\(Q_b^TQ_b=I_k\)、Rb 可逆。对任意编辑定义
\[
C=R_b\Delta A V,\qquad
\Delta A_*=R_b^{-1}CV^T,\qquad
\Delta W_{4,*}=Q_bCV^T.\tag{6}
\]
所有样本满足 \(\Delta A_*h_i=\Delta A h_i\)，而
\[
\|B\Delta A\|_F^2=\|C\|_F^2+
\|R_b\Delta A(I-VV^T)\|_F^2,\qquad
\|\Delta W_{4,*}\|_F=\|C\|_F.\tag{7}
\]
证明：按右侧正交空间分解，Frobenius 内积交叉项为零；左乘 Qb 保持范数。由于 H 在 V 中秩为 r，固定全部样本 pre-GELU 改变量就固定 C；去掉正交补得到唯一最小物理范数代表。这里的等价类按 pre-GELU 改变量定义，不声称最终非线性分数唯一确定 C。

如果 V 只是更大的正交包含空间，(6) 保持样本变化且不增范数，(7) 仍成立；但 C 可能仍含不可观测方向，不能声称最小维或每个观测等价类的唯一最小范数表示。完整 reduced QR 可以采用这种明确的包含空间契约，避免以阈值截断偷换问题。

对于 head，令 \(S_h=\operatorname{span}\{u_i,E_{:,1},\ldots,E_{:,p}\}\)，Vh 为正交基。任意允许 body 编辑后的 \(u_i(\Delta A)\) 都在 Sh 中。因此 \(c=V_h^T\Delta w\)、\(\Delta w_*=V_hc\) 在所有这些样本及任意允许 body 编辑下保持评分，同时
\[
\|\Delta w\|^2=\|c\|^2+\|(I-V_hV_h^T)\Delta w\|^2.\tag{8}
\]
若只用较大的包含空间，须保留与 V 相同的非最小性限定。

本次 N=42，故可取 \(r\le42\)、\(\dim S_h\le46\)，联合坐标至多 \(2\times42+46=130\) 维。该上界不依赖把数值 rank=42 报告升格为精确秩证明。六组七候选居中后，任一点的 Jacobian 秩仍至多 36；130 维没有因此变成可辨识的 130 个参数。

### 因子规范与预算

精确变换 \(B'=BS^{-1},A'=SA\) 保持物理层。若 \(Q'_b=Q_bO\)，O 正交，同一编辑的新坐标为 \(C'=O^TC\)；若另换 \(V'=VT\)，T 正交，则 \(C'=O^TCT\)。Frobenius 范数保持。直接用 \(\|\Delta A\|_F\) 则可被一般 S 任意改变。

\(\sqrt{\|C\|_F^2+\|c\|^2}\) 是两个指定物理层的 Frobenius 平方和预算，不是全部 LoRA 参数的欧氏预算。也可预先声明 \(\|C\|_F^2/s_b^2+\|c\|^2/s_h^2\)，再用白化坐标及相应缩放的 Jacobian/余项；不能求解后临时更换度量。

## 4. 联合 Jacobian、交叉项和区域常数

令 \(a_i=V^Th_i\)、\(z_i(C)=z_i+Q_bCa_i\)、\(u_i(C)=u_i+E[\phi(z_i(C))-\phi(z_i)]\)、\(w(c)=w_0+V_hc\)。C 按固定顺序展平。原始评分的两个梯度块为
\[
\nabla_C f_i=Q_b^T[E^Tw(c)\odot\phi'(z_i(C))]a_i^T,\qquad
\nabla_c f_i=V_h^Tu_i(C).\tag{9}
\]
在当前点 (C,c) 取联合步长 (D,d)，记 \(v_i=Q_bDa_i\)、\(e=E^TV_hd\)、\(w_4=E^Tw(c)\)。任意有限步长都有
\[
|f_i(C+D,c+d)-f_i(C,c)-Df_i(C,c)[D,d]|
\le\epsilon_i(D,d),
\]
\[
\epsilon_i(D,d)=\tfrac12\kappa\|w_4\|_\infty\|v_i\|^2
+g\|e\|\|v_i\|.\tag{10}
\]
正交条件下 \(\|v_i\|=\|Da_i\|\)。证明：精确变化拆成
\[
w_4^T[\phi(z+v_i)-\phi(z)]
+(V_hd)^Tu_i(C)+e^T[\phi(z+v_i)-\phi(z)].
\]
减去 (9) 的一阶项，第一项留下 GELU Taylor 余项，第二项抵消，第三项是 body/head 交叉变化；分别应用 (3) 得 (10)。这不需要更新后 head 的额外界。即使当前 \(w_4=0\)，交叉项也可能非零；漏掉它会产生错误的零余项结论。D=0 时余项恰为零，退回固定表示的线性读出。

为接已有 Lipschitz 摘要接口，若凸占据区域内 \(\|E^Tw(c)\|_\infty\le W\)，令
\[
A_i=\kappa W\|a_i\|^2,\quad B_i=g\|E^TV_h\|_2\|a_i\|,\quad
L_i=(A_i+\sqrt{A_i^2+4B_i^2})/2.\tag{11}
\]
这是联合 Jacobian 的有效 Lipschitz 常数。证明：联合 Hessian 二次型为
\[
\sum_j w_{4,j}\phi''(z_j)v_{i,j}^2
+2(E^TV_hd)^T\operatorname{diag}(\phi'(z))v_i,
\]
其绝对值至多 \(A_i\|D\|_F^2+2B_i\|D\|_F\|d\|\)。右侧由 2×2 对称矩阵 \(\left[\begin{smallmatrix}A_i&B_i\\B_i&0\end{smallmatrix}\right]\) 的最大特征值控制，即 (11)。沿线段积分即得 Jacobian 变化界。

若全区域满足 \(\|c\|\le R_h\)，可取 \(W=\|E^Tw_0\|_\infty+R_h\)。陈旧 source→current 及 current→candidate 两段都必须被该区域覆盖；当前 head 范数不能直接充当整个区域上界。逐步余项 (10) 与区域常数 (11) 用途不同。

## 5. 七候选居中、质量与下降门

每组用 \(P_g=I-\mathbf1\mathbf1^T/7\)，必须同时作用于输出、目标和 Jacobian。令 \(q_g=a_g/7\) 为每候选质量，目标为
\[
\mathcal L(\theta)=\tfrac12\sum_gq_g\|P_gt_g-P_gf_g(\theta)\|^2,\quad
\theta=(\operatorname{vec}C,c).\tag{12}
\]
将 \(\sqrt{q_g}\) 吸收进堆叠 F,Y,J，r=Y−F。由 \(\|P_g\|_2=1\)，完整输出余项范数至多
\[
E(s)=\sqrt{\sum_gq_g\sum_{i\in g}\epsilon_i(s)^2}.\tag{13}
\]
定义本步正则化模型下降
\[
D_{\rm quad}=r^TJs-\tfrac12\|Js\|^2-\tfrac\lambda2\|s\|^2.
\]
对任意候选步长，而不要求二次模型精确最优，有
\[
\mathcal L(\theta)-\mathcal L(\theta+s)-\tfrac\lambda2\|s\|^2
\ge D_{\rm quad}-\|r-Js\|E(s)-E(s)^2/2.\tag{14}
\]
证明：新残差为 r−Js−e，展开平方并用 Cauchy–Schwarz。不等式右侧严格为正提供有限目标下降的充分条件；为负只表示本界未能判定，不能据此断言真实损失上升。

### bounded_quadratic 接口

每组可传入居中 Jg、source 处居中目标残差、current−source 位移，`mass=q_g`，`lipschitz=sqrt(sum_i L_i**2)`。后一个常数来自逐行 Jacobian 变化的 Frobenius 界以及组投影收缩性。也可先把 sqrt(qg) 乘入 residual/Jacobian/Lipschitz，再用 mass=1；不能重复加权。

已有摘要的 rebase、Jacobian 漂移、量化、近似求解和非线性误差项可继续使用，前提是同一固定 h1、B、基线 z/u、坐标映射、组身份、目标、质量和占据区域契约。不同 B/基底的摘要须先作有效坐标传输；更新 h1 的前序 backbone 会改变本问题。不同节点对相同观测重复计数不会增加独立样本量。

接口中 ridge 是本步 \(\lambda\|s\|^2/2\)。若实际使用朝固定参考点的全局惩罚 \(\lambda\|\theta-\theta_{ref}\|^2/2\)，增量还有 \(\lambda(\theta-\theta_{ref})^Ts\)，rhs 必须相应减去 \(\lambda(\theta-\theta_{ref})\)。步长球也不等于累计预算球：最终须检查 \(\theta+s\) 或实际物理分层预算。径向截短无约束步长只是一个候选，不是精确受限最优解；(14) 对该候选仍有效。

## 6. QR、因子恢复和实际存储

计算出的正交基不能代替实际范数复验。若 \(\|\widehat Q_b^T\widehat Q_b-I\|_2\le\eta_Q\)、\(\|\widehat V^T\widehat V-I\|_2\le\eta_V\)，则
\[
\|\widehat Q_bC\widehat V^T\|_F
\le\sqrt{(1+\eta_Q)(1+\eta_V)}\|C\|_F.\tag{15}
\]
两残差小于 1 时，下界系数相应为 \(\sqrt{(1-\eta_Q)(1-\eta_V)}\)。证明来自向量化的 Kronecker Gram 特征值乘积。普通浮点残差仍只是诊断值，除非另作区间包围。

恢复 \(\Delta A=R_b^{-1}CV^T\) 时，\(\|\Delta A\|_F\le\|R_b^{-1}\|_2\|C\|_F\)。B 病态时物理小步仍可能需要很大 A 变化，或与旧 A 的大分量相消。应记录 Rb 条件性与实际重建残差。

存储后必须按实际旧、新 A 的存储值计算
\[
\Delta W_{4,store}=B_{store}\,[\operatorname{real}(A_{new,store})-
\operatorname{real}(A_{0,store})],
\]
重新验 body/head 物理范数、累计预算和固定特征输出。A 的 F32 舍入可能吞掉更新，也可能产生原正交空间外的变化；仅验未写入的 C 不足以准入。

设 \(R_W=\Delta W_{4,store}-Q_bCV^T\)、head 存储误差 ew。比较两套实数有效参数时，pre-GELU 误差为 \(R_Wh_i\)，特征误差至多 \(g\|R_Wh_i\|\)，分数误差至多
\[
\|E^Tw_{planned}\|g\|R_Wh_i\|
+\|e_w\|\|u_i(C)\|+\|E^Te_w\|g\|R_Wh_i\|.\tag{16}
\]
native base linear、两次 LoRA linear、GELU 与 head 还存在执行舍入；(16) 不能验证 native F32。必须另回放或给出有效运算误差界。零预算时，任何无法精确保持物理 prior 的强制转存都不应被“零步”名义掩盖。

SVD 阈值丢弃小非零方向可能缩小可编辑集合；完整 reduced QR 保留包含空间则可能不是最小维。必须说明采用哪一种。用捕获值作为精确 dyadic 输入证明的条件命题，也不能外推到重新计算特征或改变 encoder。

## 7. 非凸性、退化点与未见输入

标量反例 \(\ell(a)=\tfrac12(\phi(a)-1)^2\) 在 a=0 的二阶导为
\(\ell''(0)=1/4-\sqrt{2/\pi}<0\)。加小于 \(\sqrt{2/\pi}-1/4\) 的正 ridge 仍不能让该点局部凸。固定 B 不意味着平方损失在 A 上凸。

联合反例取 z=0、h=B=1、当前 head w=0。\(f(a,w)=w\phi(a)\) 在 (0,0) 的所有一阶导数为零，但联合步 (t,t) 产生 \(t\phi(t)>0\)。固定 head 的余项界为零却不足以解释此变化；交叉项不可删除。Gauss–Newton 在该退化点的零梯度也不证明全局最优或目标不可达。

降维只相对于固定有限样本的图成立。未见输入的 h 可以含 V 之外分量、u 可以含 Vh 之外分量；与本稿观测等价的不同全参数编辑可在未见输入上不同。若额外已知整个适用域上 \(\|h\|\le H\)、\(\|u\|\le U\)，物理 body/head 范数分别受 \(\rho_b,\rho_h\) 约束，则对未见输入可给出保守变化界
\[
|\Delta f|\le g\|E^Tw_0\|\rho_bH+\rho_h U+g\rho_h\rho_bH.\tag{17}
\]
这是变化幅度界，不保证目标改善、校准、尾部质量或市场收益；H、U 也不能由有限样本最大值自动代表。未见质量仍需事先指定独立验证。

## 8. 独立核验状态

独立无模型检查使用固定小矩阵、解析值和有限差分对照；不调用生产模块，不载入模型权重，不重跑上一轮实验。检查结果、源码摘要与实际运行环境记录在同目录的 `gelu_theory_independent_results.json`。真实 pre-GELU 绑定与原图数值匹配未完成前，不把合成核验视作真实图执行资格。

工作区在本稿撰写期间重连并清空 /tmp；本文件从会话中的已推导内容重建。文件恢复不计作新实验，也不覆盖此前共享头结果的真实运行摘要。
