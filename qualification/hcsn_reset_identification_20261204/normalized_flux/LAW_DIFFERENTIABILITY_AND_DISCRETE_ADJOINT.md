# 固定复位动力学的概率导数与离散伴随：独立数学补充

## 结论与审查边界

固定噪声、空间边界、漂移形状、复位支撑、不应期和完整初态后，**有界观测的概率期望可对确定性输入信号作 Fréchet 微分**。这个结论可由高斯平移密度直接证明，不要求每条路径的首达时刻可微。在有界观测反馈下，适当的时间加权范数使反馈算子成为压缩映射；由此可以证明固定有限时域内，解对有限反馈权重和外驱参数局部可微。形式 PDE 伴随的经典解与积分分部仍需另外的正则性条件；本证明不把两者混同。

另一方面，父任务目前提出的有限维、正概率、确定性队列递推，本身就是由可逆矩阵与光滑函数组成的有限步映射。其手写伴随可以精确覆盖反馈、吸收率和参数化初态。这是该离散算法的 BP，不能称为免 BP 训练方法。

本笔记没有执行 producer。数学初稿和下述源码审查完成后，父代理告知该新实验已通过 7 个门，最大 FD 梯度差为 3.793309e-13；最终封存版本因此已知这一总体开发结果。作者未读取原始结果文件或数组，没有依据它更改模型、数值门或另开实验。只读核验的源文件为：

| 文件 | SHA256 |
|---|---|
| dynamic_flux_qualification/PROTOCOL.md | 1cc9e6e6d19f31a902c24565f90763f96b1e0dcc4dbf89f65df50fdb8dc6b5a1 |
| dynamic_flux_qualification/study.py | 35d722c1729cd5e4e44229004b1e2f023651331dce846684e8ad2d8e72343e3f |

## 1. 适用的连续模型

对有限个单元 \(i\)，固定 \(D_i,M_i,h_i>0\)，固定有界 Lipschitz 力 \(H_i:[0,M_i]\to\mathbb R\)，固定内部复位分布 \(\kappa_i\)。输入 \(I_i(t)\) 是确定性时间函数。活跃段满足
\[
dX_i=(I_i(t)-H_i(X_i))dt+\sqrt{2D_i}\,dW_i,
\]
在 \(M_i\) 反射，首次到达 0 后进入不应期，等待恰好 \(h_i\) 再从 \(\kappa_i\) 抽样复位。初态必须包括活跃状态或剩余不应期，且暂时与待微分参数独立。

把所有复位随机标记预先抽取，并令它们与初态和 Brownian 噪声独立。有限时域内，不应期的正下界保证只需有限个标记。单个反射活跃段可用一维 Skorokhod 映射构造；固定 \(H_i\) 的 Lipschitz 条件支持逐段强解。之后按首达、固定等待、再抽样复位连接。因此存在不依赖输入参数的可测路径构造规则。这里不需要对这条路径构造规则逐路径求导。

取固定有界观测 \(f_{ic}\in[0,1]\)，允许它包含“不应期中”的指示函数；令
\[
m_{ic}(t)=\mathbb E[f_{ic}(Z_i(t))].
\]
\(Z_i\) 包含活跃或不应期状态。当前三路接口为不应期质量、活跃权益奖励和活跃债损奖励。即使这些状态观测在释放时刻不连续，下述概率导数也适用。

## 2. 从高斯平移得到 Fréchet 导数

先考虑一个单元和一个固定基准输入 \(I\)。对确定性扰动 \(v\in L^2[0,T]\)，定义
\[
S_t(v)=\int_0^t\frac{v(s)}{\sqrt{2D}}\,dW_s,\qquad
a_t^2(v)=\int_0^t\frac{v(s)^2}{2D}\,ds,
\]
以及高斯平移密度
\[
L_t(v)=\exp\{S_t(v)-a_t^2(v)/2\}.
\]
在该密度下，\(W_t-\int_0^t v(s)/\sqrt{2D}\,ds\) 是 Brownian 运动。因此同一个固定路径构造规则具有输入 \(I+v\) 的概率律。复位标记的分布不变，因为密度仅依赖 Brownian 路径。这里使用全时间 Brownian 平移；不应期里未用于状态演化的 Brownian 增量只会增加表示中的冗余，不会改变状态律。

对任意有界状态观测，
\[
m_{I+v}(t)=\mathbb E_I[f(Z_t)L_t(v)],
\quad
D m_I[v](t)=\mathbb E_I[f(Z_t)S_t(v)].
\]
这不仅是方向导数。由于 \(S_t(v)\) 是方差 \(a_t^2\) 的高斯变量，精确计算给出
\[
\mathbb E_I[(L_t(v)-1-S_t(v))^2]
=e^{a_t^2}-1-a_t^2.
\]
故
\[
\sup_{t\le T}
|m_{I+v}(t)-m_I(t)-D m_I[v](t)|
\le\sqrt{e^{a_T^2}-1-a_T^2}=O(\|v\|_2^2).
\]
这是均匀于观测时刻的余项界，并证明 \(L^2\) 输入到有界观测轨迹的 Fréchet 可微性。导数的算子范数连续性也可在同一基准 Brownian 空间中直接检查：
\[
D m_{I+v}[h](t)=
\mathbb E_I\!\left[f(Z_t)L_t(v)
\left\{S_t(h)-\frac1{2D}\int_0^t v(s)h(s)\,ds\right\}\right].
\]
所以
\[
\sup_{t\le T}|D m_{I+v}[h](t)-D m_I[h](t)|
\le \sqrt{e^{a_T^2(v)}-1}\,
\frac{\|h\|_2}{\sqrt{2D}}
+\frac{\|v\|_2\|h\|_2}{2D}.
\]
右侧在 \(\|v\|_2\to0\) 时为 \(O(\|v\|_2)\|h\|_2\)。这证明所需 \(C^1\) 性，而不是仅逐方向可导，且没有对首达路径求导。

由于 \(\mathbb E S_t=0\) 和 \(\operatorname{Var}(f)\le1/4\)，有
\[
|D m_I[v](t)|
\le\frac{\|v\|_{L^2(0,t)}}{\sqrt{8D}}.
\]
同一个界也由路径律的相对熵与 Pinsker 不等式给出有限差分版本：
\[
|m_{I+v}(t)-m_I(t)|
\le\frac{\|v\|_{L^2(0,t)}}{\sqrt{8D}}.
\]

这些导数是概率律或期望的导数。它们没有给出逐条事件时刻的路径导数，更不意味着用 Monte Carlo 估计上述 score 的方差小或训练更快。

## 3. 反馈权重的局部可微依赖

取固定 \(\beta_i>0\)，反馈接口为
\[
I_i(t)=I_{0,i}-\beta_i\left[b_i(t)+\sum_{j,c}W_{i,jc}m_{jc}(t)\right].
\]
这里的 \(m\) 是概率期望，因而闭合后的 \(I_i(t)\) 仍是确定性函数；本节不把它替换为某一条随机路径上的瞬时脉冲反馈。

使用有界可测实际函数的 Banach 空间，范数为
\[
\|m\|_\lambda
=\sup_{0\le t\le T}e^{-\lambda t}\max_{i,c}|m_{ic}(t)|.
\]
采用实际函数而非按几乎处处等价的类，可直接保留终点观测 \(m(T)\) 和固定时刻的观测。该空间在加权 sup 范数下完备；有限 \(T\) 时它与通常 sup 范数等价。完整初态固定时，输入响应算子记为 \(\Phi(I)\)，闭环映射为 \(\mathcal T_\theta(m)=\Phi(I_\theta[m])\)。

**IFT 的定义域是整个 Banach 空间，不是闭盒 \([0,1]\)。** 对任何实值有界可测候选轨迹 \(m\)，即使它暂时不满足概率观测的范围，公式 \(I_\theta[m]\) 仍是合法的有界确定性输入，因而对应的强迫随机过程仍然具有概率律。其输出 \(\Phi(I_\theta[m])\) 才自动落入 \([0,1]\)。因此概率盒仅为映射的像；映射本身自然定义在开域 \(\mathcal B_T\) 的全部元素上。无需给“负概率状态”赋予含义，也不会在闭集边界上错误应用 Banach 隐函数定理。

定义
\[
K=\max_i\frac{\beta_i\|W_{i,:}\|_1}{\sqrt{8D_i}}.
\]
第 2 节的有限差分界给出
\[
\|\mathcal T_\theta(m)-\mathcal T_\theta(\tilde m)\|_\lambda
\le K\sqrt{\frac{1-e^{-2\lambda T}}{2\lambda}}\,
\|m-\tilde m\|_\lambda.
\]
对任意有限 \(W\)，可选择有限的 \(\lambda>K^2/2\)，使右侧系数小于 1。该映射将有界输入轨迹映射到 \([0,1]\) 内的观测。因此在固定有限时域和完整初态下，概率观测反馈存在唯一解。它与短时间窗逐段拼接的证明相容，不排除无限时间的不同稳态、亚稳态或不同初态的不同长期行为。

权重参数取通常的有限维实开域，外驱参数以 \(C^1\) 方式映射到有界确定性信号。在任意固定参数的足够小开邻域内，权重行范数有统一上界，可统一选取上述 \(\lambda\)。高斯指数密度在 \(L^2\) 输入球上的局部 \(C^1\) 性以及线性嵌入 \(L^\infty\hookrightarrow L^2\)，使 \((\theta,m)\mapsto\mathcal T_\theta(m)\) 在该开域上为 Banach \(C^1\) 映射。定义 \(F(\theta,m)=m-\mathcal T_\theta(m)\) 后，\(D_mF=\operatorname{Id}-D_m\mathcal T_\theta\) 具有 Neumann 逆，故可合法应用隐函数定理。令
\[
\mathcal L=D_I\Phi(I),\qquad
(B\,\delta m)_i=-\beta_i\sum_{j,c}W_{i,jc}\delta m_{jc},
\]
并对权重和外驱扰动定义
\[
a_i(t)=-\beta_i\left[\delta b_i(t)+
\sum_{j,c}\delta W_{i,jc}m_{jc}(t)\right].
\]
则精确的局部敏感度满足
\[
\delta m=\mathcal L(a+B\,\delta m),
\qquad
\delta m=(\operatorname{Id}-\mathcal L B)^{-1}\mathcal L a.
\]
逆算子由收敛的 Neumann 级数给出，范数上界为 \(1/(1-\gamma)\)，其中 \(\gamma<1\) 是所选时间加权范数下的压缩系数。删去 \(B\,\delta m\) 就是在删去反馈信用；它通常不是原闭环系统的梯度。加权范数用于全时域存在性和局部微分证明，不意味着物理 sup 范数下的反馈衰减：换回原范数会出现 \(e^{\lambda T}\) 的因子。因此该证明不排除大梯度、梯度消失或长期敏感性。

### 完整初态的参数依赖不能遗漏

若初始完整概率律 \(\nu_0(\theta)\) 在有限有符号测度的总变差范数中为 \(C^1\)，应将响应写成 \(\Phi(I,\nu_0)\)。在固定输入下它对初态是线性的，导数为
\[
(C\,\delta\nu_0)_{ic}(t)
=\int \mathbb E_{I,z}[f_{ic}(Z_i(t))]\,\delta\nu_{0,i}(dz).
\]
该导数一致有界；高斯密度余项与初态扰动之间的交叉项也由同一高斯矩界控制。因此联合映射仍为 \(C^1\)，正确的全时域公式是
\[
\delta m=(\operatorname{Id}-\mathcal L B)^{-1}
[\mathcal L a+C\,\delta\nu_0].
\]
本证明直接在整个 \([0,T]\) 上使用初始完整律，没有把中间 \(m\) 误当作可重新启动过程的充分状态，也没有在分段拼接时丢弃初态导数。

固定 \(D,M,h,H,\kappa\) 的强迫稳态初始律满足上述条件。以有限固定复位支撑为例，令 \(G'=H\)，未归一化活跃占据密度为
\[
q_I(y)=\frac1D\sum_k w_k\int_0^{\min(r_k,y)}
e^{[I(y-x)-G(y)+G(x)]/D}\,dx .
\]
设 \(\rho_I=(h+\int_0^M q_I(y)\,dy)^{-1}\)。完整初始律的活跃密度是 \(\rho_I q_I(y)\)，剩余不应期在 \((0,h)\) 的密度是 \(\rho_I\)。在有限 \(I\) 邻域，紧积分域允许以统一可积界对指数核微分，分母严格为正；因此这份完整稳态律对 \(I\) 在总变差范数中为 \(C^1\)，实际上具有更高阶导数。只保留活跃密度的导数会漏掉不应期质量变化。

相反，移动的初始 Dirac 位置一般不在总变差范数中可微；取位置阈值指示观测，在 \(t=0\) 已可产生不连续。固定完整初态或上述总变差 \(C^1\) 初态是实质条件。

## 4. 一个成立的抽象伴随，及形式 PDE 伴随的剩余边界

设损失对观测轨迹 Fréchet 可微，记其局部导数为有界线性泛函 \(\ell\)。积分损失以及有限个固定时刻的光滑终端损失都属于此类。定义
\[
\Lambda=(\operatorname{Id}-(\mathcal L B)^*)^{-1}\ell.
\]
因为 \(\mathcal L:L^2\to\mathcal B_T\) 有界，\(\mathcal L^*\Lambda\) 可由 Hilbert 空间 Riesz 表示为一个 \(L^2\) 输入梯度，记作 \(s_i(t)\)。于是，对第 3 节允许的参数化完整初态，一般的配对公式为
\[
\delta J
=\langle\Lambda,\mathcal L a+C\,\delta\nu_0\rangle
+\delta_\theta J_{\rm direct}
=\sum_i\int_0^T s_i(t)a_i(t)\,dt
+\langle C^*\Lambda,\delta\nu_0\rangle
+\delta_\theta J_{\rm direct}.
\]
初态项是前向概率律对参数的依赖，不是损失的显式参数导数，二者不能合并遗漏。因而
\[
\frac{\partial J}{\partial W_{i,jc}}
=-\beta_i\int_0^T s_i(t)m_{jc}(t)\,dt
+\left\langle C^*\Lambda,
\frac{\partial\nu_0}{\partial W_{i,jc}}\right\rangle
+\frac{\partial J_{\rm direct}}{\partial W_{i,jc}}.
\]
仅在初态与该权重无关且损失无直接权重依赖时，才退化为单个时间积分。当前父任务把独立初始激励列为另外两个参数，因此它们必须通过初态项求导；第 7 节的离散初态伴随正是其有限维版本。

这是一个合法的局部伴随结论，不要求先写出经典密度 PDE 或对首达时刻求导。

将此 \(s_i(t)\) 进一步识别为
\[
\int p_i(t,x)\,\partial_x\phi_i(t,x)\,dx
\]
需要证明适当的前向密度、后向解、迹与边界耦合，以及合法的积分分部。一般的粗糙初始概率、原子复位、终端可测损失不能不加条件地套用经典解推导。父任务附录给出的 PDE 伴随因此仍应注明形式或弱解正则条件；本节的抽象导数不是该经典解等同关系的替代证明。

## 5. 固定有限支撑复位权重的额外限定

固定 \(h>0\) 时，有限时域只需预抽取至多 \(K_T=\lceil T/h\rceil+2\) 个复位标记，这里使用保守上界以覆盖初始不应期释放。若每个标记从固定有限支撑以权重 \(w\) 抽取，给定输入下的路径律是有限乘积标记律的推前，因此对 \(w\) 是有限次数的多项式测度。

所以在固定支撑、固定完整初态下，对权重的局部微分可以直接通过有限乘积律处理。内点可使用标记 likelihood score；权重为 0 的边界不能直接写 \(\delta w_j/w_j\)，但仍可讨论多项式延拓或合法单边 simplex 方向。若初态本身按 \(w\) 抽样，还必须包含该额外依赖。

这个有限时域光滑性既不证明隐藏再生轨迹 likelihood 的凸性，也不提供任务标签、最优编辑或训练加速。移动复位位置、改变 \(D,M,h\) 或改变阈值的位置涉及不同的概率支撑或路径结构，本笔记不作同样的总变差可微性断言。

## 6. 父任务有限维递推的精确切向与伴随

令 \(K(u)=Q(u)^T\) 为列生成元，非对角元非负，\(-\mathbf1^T K(u)=k(u)^T\ge0\)。固定 \(\Delta t>0,h=L\Delta t\)，\(\kappa\) 是概率复位列向量。一次端点更新为
\[
R=(\operatorname{Id}-\Delta tK)^{-1},\quad
v=Rp,\quad e=\Delta t\,k^Tv,
\]
\[
p^+=v+\kappa q_1,\quad
q_\ell^+=q_{\ell+1}\ (\ell<L),\quad q_L^+=e.
\]
旧 \(q_1\) 在步末释放，本步新吸收的 \(e\) 进入队列尾部。于是离散最小事件间隔是 \((L+1)\Delta t\)，而不是连续时间的最小间隔 \(h\)。

\(\operatorname{Id}-\Delta tK\) 是可逆 M 矩阵，\(R\ge0\)。此外
\[
\mathbf1^Tv+e=\mathbf1^Tp,
\]
与队列移位一起保证总质量。只要 \(K(u)\) 光滑，任意固定有限步数的算法对其有限参数光滑；无须依赖连续 PDE 的经典伴随存在性。

固定 \(\kappa\) 时的切向为
\[
\delta v=R[\delta p+\Delta t\,K_u v\,\delta u],\quad
\delta e=\Delta t[k_u^Tv\,\delta u+k^T\delta v],
\]
再通过释放与队列移位传播。若 \(\kappa\) 可编辑，还要加 \(q_1\delta\kappa\)。

令下一步伴随为 \((\bar p^+,\bar q^+)\)，记 \(\eta=\bar q_L^+\)。使用生产代码中的 \(e=\Delta t\,k^Tv\) 表达式，
\[
z=(\operatorname{Id}-\Delta tK)^{-T}
[\bar p^++\Delta t\,k\eta],
\]
\[
\bar p=z,\quad
\bar q_1=\kappa^T\bar p^+,\quad
\bar q_\ell=\bar q_{\ell-1}^+\ (\ell\ge2),
\]
\[
\bar u=\Delta t[z^TK_u v+\eta\,k_u^Tv].
\]
最后一项是吸收率对输入的直接导数，不能遗漏。

独立的等价写法使用 \(e=\mathbf1^Tp-\mathbf1^Tv\)：
\[
\tilde z=(\operatorname{Id}-\Delta tK)^{-T}
[\bar p^+-\eta\mathbf1],\quad
\bar p=\tilde z+\eta\mathbf1,\quad
\bar u=\Delta t\,\tilde z^TK_u v.
\]
两种写法由 \(\mathbf1^TK_u=-k_u^T\) 严格等价。它们给出了不依赖数值结果的符号核对。

若 \(u=b+Wm\)，则在旧状态伴随上加
\[
C^TW^T\bar u,\qquad m=C(p,q),
\]
权重梯度加 \(\bar u\,m^T\)，偏置梯度加 \(\bar u\)。父源码已经把物理 \(I=I_0-\beta u\) 的负号包含在 \(K_u,k_u\) 内，因此这一步不应再重复乘 \(-\beta\)。

## 7. 端点算法的稳态初值及其导数

令
\[
a=(-K)^{-1}\kappa,\quad \tau=\mathbf1^Ta,\quad
\lambda=(\tau+h+\Delta t)^{-1}.
\]
精确的离散稳态为
\[
p_0=\lambda(a+\Delta t\,\kappa),\qquad
q_{0,\ell}=\Delta t\,\lambda.
\]
验证：\(Rp_0=\lambda a\)、\(\Delta t\,k^T\lambda a=\Delta t\,\lambda\)，释放项恰好补回 \(\Delta t\,\lambda\kappa\)；总质量为
\(\lambda(\tau+\Delta t+h)=1\)。额外的 \(\Delta t\) 来自既定端点算法，不能在其梯度中删除。

对独立初始激励 \(u_{\rm initial}\)，有
\[
a_u=(-K)^{-1}K_u a,\quad
\lambda_u=-\lambda^2\mathbf1^Ta_u,
\]
\[
(p_0)_u=\lambda_u(a+\Delta t\,\kappa)+\lambda a_u,\quad
(q_0)_u=\Delta t\,\lambda_u\mathbf1.
\]
最终应将 \(\bar p_0^T(p_0)_u+\bar q_0^T(q_0)_u\) 加入初始激励参数的梯度。初始观测的运行损失也属于传回到 \((p_0,q_0)\) 的伴随。本次父源码具备这些项。

## 8. 已完成的源码核验与未作的结论

只读审核确认：三对角 bands 的正向和 transpose 布局正确；Bernoulli fitted rates 的 \(u\to Pe\) 导数符号正确；上端反射率及其导数同时置零；吸收率直接导数存在；反馈 einsum 的索引与权重排布相符；18 参数包含 2 个独立初始激励的完整导数；运行损失、终端损失和共同 0.01 时间点的三组对照一致。

这里的独立初始稳态是各单元在指定强迫 \(u_{\rm initial}\) 下的稳态，不是随后带正弦、阶跃及反馈网络的整体稳态。104 个空间节点固定，时间细化还同时改变各自的精确离散初态。协议已将这些差异列为诊断，而不是连续解误差证书。

本证明的反馈观测必须有界；原始瞬时首达通量 \(\lambda(t)=D p_x(t,0)\) 不是这里的有界状态观测，不能直接套用相同的压缩或导数界。改变噪声为零、移动边界、改变不应期或采用随机路径的瞬时反馈，也不在当前定理内。

上述结论支持数学上可用的局部信用传播接口。是否存在足够的任务信息、损失是否合适、梯度是否容易估计、深层训练是否稳定、直接编辑是否可替代整体训练，仍是另外的问题；不能由概率可微性或一次离散伴随核验自动推出。

修订记录：初稿 immutable Git blob 5b98940adab80856c2eb418dc661a4bbcbeef055 保留为 draft。经父代理审查，本版在第 4 节明确补入参数化完整初态的伴随配对项及权重导数项；未新增或重跑实验。

