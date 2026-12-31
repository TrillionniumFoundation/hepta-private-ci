# FBSDE 硬终点、噪声退火与最小控制能量

日期：2026-12-31（America/New_York）。本文给出完全指定的线性随机控制问题在整个平方可积适应控制类中的硬终点判定、精确能量、有限误差前沿与离散对应。未知LLM权重的辨识仍需状态、动力学、读出、参数化和选择准则。

## 1. 已有来源与新增命题

已完整读取 hepta-papers 固定提交 faa3ed00f56c7610ef92caa813c501c04c24722f 的 [LQ_FBSDE_PROOF_ZH.md](https://github.com/TrillionniumFoundation/hepta-papers/blob/faa3ed00f56c7610ef92caa813c501c04c24722f/research_platforms/pft_feature_transport_20261230_f19daf54/theory/scalar_lq_fbsde_v1/LQ_FBSDE_PROOF_ZH.md)，blob 752bdcf0a5681b30665ac20de97911296a0b850a。该文证明了有限惩罚验证恒等式及固定噪声下惩罚族能量发散，第4节保留全控制类硬终点判定。下面在明确的确定性加性噪声积分器假设下闭合此点。原12项100位数值控制不重跑。

## 2. 连续时间：必要且充分条件

固定T>0，x,y∈R^d，r维标准Brownian motion W，确定性可测Σ:[0,T]→R^{d×r}满足∫₀ᵀ||Σ(t)||²_Fdt<∞。在同一滤过概率空间上，控制u渐进可测，E∫₀ᵀ||u_t||²dt<∞，状态为

\[
X_t=x+\int_0^tu_sds+\int_0^t\Sigma(s)dW_s.
\]

费用C(u)=½E∫₀ᵀ||u_t||²dt，硬终点为X_T=y几乎处处。u是该已知动力学的适应漂移，不是静态权重张量或自动恢复的原训练轨迹。

### 定理1

令

\[
I_\Sigma=\int_0^T\frac{\|\Sigma(t)\|_F^2}{T-t}dt\in[0,\infty].
\]

硬终点在上述控制类中可达当且仅当I_Σ<∞。可达时，

\[
\boxed{C_{\rm hard}^*=\frac{\|x-y\|^2}{2T}+\frac12I_\Sigma,}
\]

唯一最优控制（按L²(dt×P)等价类计）是

\[
\boxed{u_t^*=-\frac{X_t^*-y}{T-t}
=-\frac{x-y}{T}-\int_0^t\frac{\Sigma(s)}{T-s}dW_s,\quad t<T.}
\]

### 证明：全控制类下界

对任意有限κ≥0，设

\[
J_\kappa(u)=C(u)+\frac{\kappa}{2}\mathbb E\|X_T-y\|^2,\quad
P_\kappa(t)=\frac{\kappa}{1+\kappa(T-t)},
\]

\[
V_\kappa(t,z)=\frac12P_\kappa(t)\|z-y\|^2+
\frac12\int_t^TP_\kappa(s)\|\Sigma(s)\|_F^2ds.
\]

P_κ有界，后一个积分有限。允许控制的状态二阶矩在[0,T]有界，因此Itô随机积分期望为零。Σ只需可测，V时间部分绝对连续，使用几乎处处时间导数。由P'_κ=P_κ²配方得

\[
\boxed{J_\kappa(u)=V_\kappa(0,x)+
\frac12\mathbb E\int_0^T
\|u_t+P_\kappa(t)(X_t-y)\|^2dt.}
\tag{1}
\]

任何硬终点允许控制都满足C(u)≥V_κ(0,x)。κ单调趋于无穷，单调收敛给出

\[
C(u)\ge\frac{\|x-y\|^2}{2T}+
\frac12\int_0^T\frac{\|\Sigma(s)\|_F^2}{T-s}ds.
\tag{2}
\]

I_Σ=∞时，整个平方可积适应控制类中无硬终点解。此论证不只展示特定反馈族发散，也不需要κ极限下的Girsanov密度。

### 证明：达到性与唯一性

若I_Σ<∞，上述u*对t<T有定义。Itô等距及Tonelli给出

\[
\mathbb E\int_0^T\|u_t^*\|^2dt
=\frac{\|x-y\|^2}{T}+
\int_0^T\int_0^t\frac{\|\Sigma(s)\|_F^2}{(T-s)^2}ds\,dt
=\frac{\|x-y\|^2}{T}+I_\Sigma.
\tag{3}
\]

它属于允许类，且

\[
X_t^*-y=\frac{T-t}{T}(x-y)+
(T-t)\int_0^t\frac{\Sigma(s)}{T-s}dW_s,\quad t<T.
\tag{4}
\]

随机项二阶矩≤(T−t)I_Σ→0，故X_t*→y于L²。按状态积分式定义的X在[0,T]有连续版本，控制时间积分和噪声积分都在T存在，因此X_T*=y几乎处处。(3)达到(2)。硬终点约束在控制Hilbert空间中是仿射的，平方范数严格凸，故最优控制唯一。

### 已知常数物理度量

费用若为½E∫u_t^TRu_tdt，R为已知常数正定矩阵，则经R^{1/2}变换，

\[
C_{\rm hard,R}^*=\frac{(x-y)^TR(x-y)}{2T}
+\frac12\int_0^T
\frac{\operatorname{tr}(R\Sigma(t)\Sigma(t)^T)}{T-t}dt.
\]

反馈仍为−(X−y)/(T−t)。这是完整状态积分器的给定度量，不允许把缩减权重问题的B^TB替换为I。

## 3. 噪声设计推论

固定Σ(t)=Σ₀≠0时，I_Σ=∞，不存在有限能量适应漂移硬终点解。E X_T=y和X_T=y几乎处处必须区分。

若Σ(t)=(T−t)^αS，S≠0为常矩阵，α>−½以满足原L²假设，则硬终点有限能量可达恰好要求α>0，并有

\[
C_{\rm hard}^*=\frac{\|x-y\|^2}{2T}
+\frac{\|S\|_F^2T^{2\alpha}}{4\alpha}.
\]

只改变Σ(T)一个零测集点不改变积分条件。

若Σ(t)=Σ₀在0≤t<T−τ，末段[T−τ,T]为零，0<τ≤T，则

\[
C_{\rm hard}^*=\frac{\|x-y\|^2}{2T}
+\frac{\|\Sigma_0\|_F^2}{2}\log\frac{T}{\tau}.
\]

正长度无噪声末段允许根据已观测状态确定性修正；τ→0则固定噪声障碍重新出现。重置、跳跃、改变扩散或非适应控制属于另一动力学，需另定义信息与成本。


## 4. 固定噪声的精确误差—能量前沿

设Σ(t)=Σ₀，a=||x−y||²，b=T||Σ₀||_F²，E_min(v)=inf{C(u): E||X_T−y||²≤v}。v≥a+b时零控制可行，费用为零。0<v<a+b时定义

\[
D_v=\frac{b+\sqrt{b^2+4av}}{2v},\quad\kappa_v=\frac{D_v-1}{T}.
\]

则

\[
\boxed{E_{\min}(v)=\frac{a(D_v-1)^2}{2TD_v^2}
+\frac{\|\Sigma_0\|_F^2}{2}\left(\log D_v-1+\frac1{D_v}\right).}
\tag{5}
\]

证明：由(1)，对任何终端MSE≤v的允许控制，

\[
C(u)\ge V_\kappa(0,x)-\kappa v/2.
\tag{6}
\]

软最优反馈u_κ=−P_κ(X−y)的终端MSE为a/(1+κT)²+b/(1+κT)。令此值等于v，正根为D_v>1。该反馈恰好达到误差预算且使(1)平方项为零，所以(6)在κ_v取等号，证明全控制类最优性；积分反馈二阶矩得(5)。

v=0时，Σ₀≠0则可行集为空；Σ₀=0则最小费用a/(2T)，由常控制达到。Σ₀=0、0≤v<a时E_min(v)=(√a−√v)²/(2T)。a=b=0时，所有v≥0均由零控制达到。v须预先定义，不能实验失败后改预算却称原验收通过。


## 5. 离散时间的末步噪声与精确费用

固定0=t₀<t₁<⋯<t_N=T、h_k=t_{k+1}−t_k>0。已知确定性Σ_k，ξ_{k+1}相对F_k独立且标准Gaussian，u_k在F_k可测。控制先决定，随后发生本步噪声：

\[
X_{k+1}=X_k+h_ku_k+\sqrt{h_k}\Sigma_k\xi_{k+1},\qquad
C_N(u)=\frac12\mathbb E\sum_{k=0}^{N-1}h_k\|u_k\|^2.
\]

**定理2。** 若Σ_{N−1}≠0，则没有这种适应控制使X_N=y几乎处处，因为条件协方差为h_{N−1}Σ_{N−1}Σ_{N−1}ᵀ≠0。若Σ_{N−1}=0，则可达且

\[
\boxed{C_N^*=\frac{\|x-y\|^2}{2T}
+\frac12\sum_{k=0}^{N-2}\frac{h_k\|\Sigma_k\|_F^2}{T-t_{k+1}}.}
\tag{7}
\]

最优反馈u_k*=−(X_k*−y)/(T−t_k)，末步恰好送到y；N=1时和为空。

证明：无噪声末步必须取u_{N−1}=(y−X_{N−1})/h_{N−1}，条件值为||X_{N−1}−y||²/(2h_{N−1})。往前Bellman归纳，下一点系数P_{k+1}=1/(T−t_{k+1})时，最小化

\[
\frac{h_k}{2}\|u\|^2+\frac{P_{k+1}}2
\mathbb E[\|X_k-y+h_ku+\sqrt{h_k}\Sigma_k\xi_{k+1}\|^2\mid F_k]+c_{k+1}
\]

得u*=−P_{k+1}(X_k−y)/(1+h_kP_{k+1})，P_k=P_{k+1}/(1+h_kP_{k+1})=1/(T−t_k)，c_k=c_{k+1}+h_kP_{k+1}||Σ_k||²_F/2。累加即(7)。有限步矩阵有限、步长为正，反馈具有有限二阶能量。

等距N步、前N−1步均用Σ₀、最后一步无噪声时，

\[
C_N^*=\frac{\|x-y\|^2}{2T}
+\frac{\|\Sigma_0\|_F^2}{2}H_{N-1},
\quad H_n=\sum_{j=1}^n1/j,\ H_0=0.
\]

每个有限N可达，但N→∞时H_{N−1}发散。趋于零长度的最后确定性步不构成固定非零噪声连续模型的有限能量硬边界解；正长度无噪声末段或定理1的退火可消除这一混淆。


## 6. PFT和Hepta权重编辑的接口

PFT初态含参数、优化器记忆和采样上下文，终值为已定义成本或效用；见[源文核验](../../audit/pft_source_audit.md)。prompt不直接等于X₀，答案文本不直接等于伴随终值。

1. 已知动力学、有限误差：先固定v，以(5)核对参考问题的最低漂移能量；控制求解不识别未知动力学。
2. 已知动力学、硬终点：连续模型检查I_Σ；有限步检查噪声发生在控制前还是后，以及末步噪声是否存在。
3. Hepta cell reset/first-passage：跳跃或重置的状态、信息和成本进入独立合同；本连续漂移定理不裁决该合同。
4. 真实权重编辑：仍需父权重、共享评分头、原保护约束、物理度量、量化/native误差和独立消费者收益。控制最优不等于未知参数唯一或通信成本更低。

PFT已有fully coupled族的扩散受状态/伴随影响；若反馈可改变或消除终端扩散，就不属于固定加性噪声的否定情形。实际模型满足相应假设后才用这里的公式。

本文“能量”是漂移二范数控制费用，不是CPU时间、GPU能耗或训练FLOPs。若d个状态坐标有独立同强度噪声，噪声项随d线性增长；低维观测上的费用下降仍须同时检查被省略状态和投影残差。

## 7. 证据范围

本文完整证明全控制类必要性、达到性、有限误差预算和离散Bellman公式。新增模型加载、forward、训练、Gram和数值积分均为0。指定线性模型内的理论判定与真实LLM/Hepta消费者验收分别登记。


## 8. 已有随机桥文献定位

本补充是仓内证明闭合，不主张首次发现随机桥的终端奇异性。Chen与Georgiou的 *Stochastic Bridges of Linear Systems*，IEEE Transactions on Automatic Control 61(2), 526–531 (2016)，[DOI](https://doi.org/10.1109/TAC.2015.2440567)，研究已知线性系统的随机桥与控制表示。Ciccone、Chen、Georgiou和Pavon的 *Regularized Transport Between Singular Covariance Matrices*，IEEE Transactions on Automatic Control (2021)，[DOI](https://doi.org/10.1109/TAC.2020.3017714)，明确讨论奇异终端协方差与非有限能量桥。书目信息和摘要已由作者机构页面及NSF收录摘要核实；本文件的具体积分条件、证明和离散公式由上文独立给出。

来源：[University of Minnesota作者记录](https://experts.umn.edu/en/publications/stochastic-bridges-of-linear-systems/)、[University of California作者存档](https://escholarship.org/uc/item/5cx116w6)、[NSF收录稿](https://par.nsf.gov/servlets/purl/10213292)。





