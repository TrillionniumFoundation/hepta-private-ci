# 连续 NDU 的多维噪声、坐标语义与单调时间步

## 1. 模型接口与范围

固定生成器参数和反馈信息后，设前向状态在 \(\mathbb R^d\)，Brownian 创新在 \(\mathbb R^m\)。四个输出模态并不自动意味着四个独立 Brownian 因子；\(m\)、\(\sigma\) 的列含义以及各模态之间的相关结构必须另行指定。本文给出每个固定动作下能匹配 \(m\) 维创新协方差的 \(2m\) 点方案，并证明全域单调步长、稳定性和有条件的一阶时间误差。

已冻结连续稿采用
\[
f(t,x,a,y,z)=\ell-\beta y-\kappa y^3-\nu R_{\rm sep}(z),\qquad
R_{\rm sep}(z)=\sum_{j=1}^m\tanh^2 z_j,
\]
其中 \(\beta,\kappa,\nu\ge0\) 是固定外生系数，噪声坐标属于模型。本文保持该定义，并另行分析具有旋转不变性的可选风险函数。两者都适用下述时间步，但不能静默替换旧模型。

本稿是数学推导与有限有理数检查，没有重新生成、评分或读取任何开发目标，没有 encoder、native、训练或 normal START。当前四动作各二点的有限实验仍按自身离散合同判断，没有被改称多维 Brownian 实验。

## 2. 分量风险的坐标语义

当 \(m\ge2\)，\(R_{\rm sep}\) 一般不只由 \(\|z\|_2\) 决定。令 \(r>0\)，\(z=(r,0)\)、\(z'=(3r/5,4r/5)\)，则范数相同而
\[
R_{\rm sep}(z')>R_{\rm sep}(z).\tag{2.1}
\]
证明：\((\tanh r/r)'=(r\operatorname{sech}^2r-\tanh r)/r^2<0\)。分子乘以 \(\cosh^2r\) 后是 \(r-\sinh r\cosh r\)，在零处为零，导数 \(1-\cosh2r<0\)。所以 \(0<c<1\) 时 \(\tanh(cr)>c\tanh r\)。分别取 \(c=3/5,4/5\)，平方求和即得 (2.1)。

因此，将一行 diffusion 从 \((s,0)\) 旋转成 \((3s/5,4s/5)\) 虽保持 \(\sigma\sigma^\top=s^2\)，当价值梯度非零时仍改变分量风险。相同前向协方差不足以完整指定该 NDU。若创新通道具有固定语义，这种依赖可以是有意的；模型与实验必须保留坐标约定。

### 2.1 可选旋转不变版本

另定义
\[
R_{\rm rad}(z)=\tanh^2\|z\|_2.\tag{2.2}
\]
它在 \(m=1\) 时与标量风险相同；对任何正交 \(Q\)，\(R_{\rm rad}(Qz)=R_{\rm rad}(z)\)，且 \(0\le R_{\rm rad}<1\)。在 \(z\ne0\)、\(r=\|z\|\) 时，
\[
\nabla R_{\rm rad}(z)=2\tanh r\operatorname{sech}^2r\,z/r.
\]
因为 \(R_{\rm rad}(z)/\|z\|\to0\)，原点可微且梯度为零，上式也连续趋零。置 \(u=\tanh r\in[0,1)\)，梯度范数为 \(2u(1-u^2)\)，最大值在 \(u=1/\sqrt3\) 取得：
\[
C_*:=\sup_z\|\nabla R_{\rm rad}(z)\|_2=4/(3\sqrt3).\tag{2.3}
\]
故径向风险全局 Lipschitz，常数与 \(m\) 无关。分量风险的 Euclidean 常数可取 \(C_*\sqrt m\)。两者都满足
\[
\sup_z|\partial_jR(z)|=C_*,\qquad R(0)=0.\tag{2.4}
\]
已有有界 BSDE 的截断、比较、确定性障碍与 BMO 证明只依赖风险全局 Lipschitz、有界、非负且在零处为零，所以明确采用 (2.2) 的新模型也满足这些证明条件，\(z\)-Lipschitz 常数改为 \(\bar\nu C_*\)。不能仍将它称为分量和。已运行实验的 driver 和冻结源码不作修改。

## 3. 每个动作下的全维创新

取 \(h>0\)，在固定 \((t,x,a)\) 处冻结所有系数，以 \(\sigma_j\) 表示 \(\sigma\) 第 \(j\) 列。使用 \(2m\) 个等概率创新
\[
\Delta W_{j,\pm}=\pm\sqrt{mh}\,e_j,\qquad p_{j,\pm}=1/(2m).\tag{3.1}
\]
于是严格有
\[
\mathbb E\Delta W=0,\qquad \mathbb E[\Delta W\Delta W^\top]=hI_m.\tag{3.2}
\]
“全维”指创新协方差；若 \(\sigma\) 退化，状态协方差仍可退化。对下一时刻有界函数 \(v\)，令
\[
x_{j,\pm}=x+bh\pm\sigma_j\sqrt{mh},\quad
v_{j,\pm}=v(x_{j,\pm}),\quad
z_j=(v_{j,+}-v_{j,-})/(2\sqrt{mh}).\tag{3.3}
\]
这个 \(z\) 同时等于 \(\mathbb E[v(X_{t+h})\Delta W]/h\)，分母中的 \(m\) 不能遗漏。定义 \(S_h^av=y\) 为实根
\[
F_h(y):=(1+\beta h)y+\kappa h y^3
=\frac1{2m}\sum_{j=1}^m(v_{j,+}+v_{j,-})+h\ell-\nu hR(z).\tag{3.4}
\]
因为 \(F_h'\ge1+\beta h>0\)，且在实轴两端分别趋向两端无穷，所以实根唯一。\(R\) 可为明确声明的分量或径向版本。有限动作控制步为
\[
S_hv=\max_{a\in A_\delta}S_h^av.\tag{3.5}
\]
它与对固定随机策略的动作分布再取条件期望不同。无限紧动作集还需相应连续性保证取到最大值；数值近似最大化误差必须单列。

### 3.1 两点创新的秩限制

任意仅取 \(w_+,w_-\)、概率 \(p,1-p\) 的向量，其协方差为
\[
p(1-p)(w_+-w_-)(w_+-w_-)^\top,
\]
秩至多一。因此 \(m>1\) 时，固定动作下二点创新不能匹配非退化 \(hI_m\)。混合不同动作可能改变无条件协方差，但没有补上每个动作的指定生成元；若采用 relaxed control，须明确另建模型。

## 4. 全域单调的充要步长

将 (3.4) 看作全部 \(2m\) 个任意实子值的映射，系数在本节点固定。右侧对一对子值的偏导为
\[
\frac1{2m}\mp\frac{\nu\sqrt h}{2\sqrt m}\partial_jR(z).\tag{4.1}
\]
由 (2.4) 与 \(F_h'>0\)，该映射对每个子值在全域单调，当且仅当
\[
\nu\sqrt{mh}\,C_*\le1,
\qquad\boxed{\nu^2mh\le27/16.}\tag{4.2}
\]
充分性由全部导数非负得到。必要性：若违反 (4.2)，取某一坐标 \(z_j=r_*\)、其余为零，\(\tanh r_*=1/\sqrt3\)。两种风险的该坐标偏导都达到 \(C_*\)。任意有限 \(z_j\) 可由一对子值之差实现，于是 (4.1) 一项严格负；逆函数正导数不改变该负号。

“当且仅当”针对任意实子值向量；某个退化 stencil 若强制子值相等，可能有更弱的受限条件，不能据此宣称全域单调。\(\nu=0\) 时没有该风险步长限制。变化系数可用 \(\bar\nu^2mh\le27/16\) 作统一充分条件。径向风险降低 Euclidean Lipschitz 常数的维数依赖，却没有消除这个等概率 stencil 的 \(m\) 倍步长限制。

### 4.1 稳定性与有界性

在 (4.2) 下，右侧全部偏导非负且和为一，每对风险导数相消。因此沿两组子值之间的线段积分 Jacobian 得
\[
|S_h^a(v)-S_h^a(w)|\le(1+\beta h)^{-1}\max_{j,\pm}|v_{j,\pm}-w_{j,\pm}|.\tag{4.3}
\]
对空间函数取 sup 后，有限动作 max 保持估计；若 \(\beta\ge\beta_0\)，共同常数为 \((1+\beta_0h)^{-1}\)。

若终值 \(|g|\le M\)、\(|\ell|\le L\)，终点前第 \(n\) 步取常数障碍 \(\pm(M+Lnh)\)。常数子值给 \(z=0,R=0\)；对非负 \(K\)，\(F_h(K)\ge K\)、\(F_h(-K)\le-K\)。逐步比较于是给时间网格点上
\[
|U_h(t,x)|\le M+L(T-t).
\]
无需额外累加 \(\nu mT\)，因为这里使用零风险的常数障碍，而非将风险逐项绝对值放大。

## 5. 有条件的一阶时间误差

另假设有界经典函数 \(u\) 精确满足同一有限动作模型的 HJB 和终值。要求足够统一光滑性，例如有界空间四阶、时间二阶及相应混合导数，使以下 centered Taylor 余项一致为 \(O(h^2)\)；所有系数与动作范围界也统一。本文不证明一般硬 codec 终值或有限动作 HJB 存在这种解。

取子值 \(u(t+h,x_{j,\pm})\)。由成对对称与 (3.2)，
\[
\frac1{2m}\sum_{j,\pm}u(t+h,x_{j,\pm})
=u+h\left(u_t+b\cdot Du+\tfrac12\operatorname{tr}(\sigma\sigma^\top D^2u)\right)+O(h^2),\tag{5.1}
\]
\[
z_j=\sigma_j^\top Du+O(h),\qquad R(z)=R(\sigma^\top Du)+O(h).\tag{5.2}
\]
在固定有限 \(m\) 下，风险的全局 Lipschitz 性足够推出最后一步。令 \(D_a=u_t+H_u(a)\)，代入 (3.4)，并用有界障碍上 \(F_h'(u)=1+O(h)\)，得到
\[
S_h^a[u(t+h,\cdot)]-u(t,\cdot)=hD_a+O(h^2).\tag{5.3}
\]
由于 \(\max_aD_a=0\)、余项对动作统一，有限动作 max 给
\[
\|S_h[u(t+h,\cdot)]-u(t,\cdot)\|_\infty\le Ch^2.\tag{5.4}
\]
结合 (4.3)，终端误差为零时，\(e_k\le(1+\beta_0h)^{-1}e_{k+1}+Ch^2\)，直接得 \(e_k\le C(T-t_k)h\)。若 \(\beta_0>0\)，几何和另给 \(Ch(1+\beta_0h)/\beta_0\) 上界。故在全部附加条件和步长条件下，时间误差为 \(O(h)\)。

该算子仍在连续状态空间评价 \(v(x_{j,\pm})\)。实际有限空间网格、插值、神经函数近似、浮点舍入、近似根和动作求解误差都须另外计入。负权重插值可能破坏单调性；不能将此时间结果称为完整多维实现的精度证明。

若动作网格稿的全部条件也满足，可在适用范围内叠加时间误差与 \(L_H\delta\Phi_{\beta_0}\)。联合缩小 \(h,\delta\) 仍需要光滑性和常数关于网格的一致控制。此结论不提供网络权重训练的全局最优性，也不证明实际多模态净收益为正。

## 6. 有限检查与承接身份

`exact_checks.py` 仅用整数与 `Fraction` 检查有限实例：正交旋转协方差、\(m=1,2,4,8\) 的二阶矩、步长边界内外点及梯度最大值的有理多项式恒等式。不调用 tanh、exp、log、模型或目标；连续范围证明在正文。

承接冻结原稿（均保持不变）：

- `repo_audit_continuous_ndu_bsde_verification_v1/THEORY_ZH.md`，SHA256 `8e743fb18f95dc1768ddbc9480bdfa8b6adaa5049134de2568ed0fd879312400`。
- `root_ndu_time_scaling_v1/TIME_SCALING_AND_MONOTONICITY_ZH.md`，SHA256 `d3329c12e4a971596c9d502e5fffec4e037d31cb2a1f9c4f078826eb33a4a58a`。
- `repo_audit_global_control_grid_error_v1/THEORY_ZH.md`，SHA256 `9ee6e1bc95e4d42e20c4292cada2b15fe943175b56db6fc9b38ce05a6a51cf29`。

没有新增外源检索；已有 BSDE 主文献按连续稿引用继承。这里的具体 stencil、步长和范围须按独立推导审阅。
