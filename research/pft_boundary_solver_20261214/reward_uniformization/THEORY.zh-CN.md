# 非保守累计 reward 的 uniformization 与方向导数尾界

日期：2026-12-14。状态：独立研究核的推导与数值核验；没有替换 HCSN 生产实现，没有完成全网络训练或全参数反演。

## 1. 要闭合的具体缺口

`hepta-private-ci` 的 [ANALYTIC_TANGENT_ROUTE.zh-CN.md §4](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b6cb63eeefb81cce3a7f1e1be4f62664fca62d3/qualification/pft-single-input-20261213/ANALYTIC_TANGENT_ROUTE.zh-CN.md) 已给出保守 Markov 状态及其方向导数的 Poisson 截断尾界，也明确指出：实际 `_flow` 把累计 reward 拼入增广矩阵；该矩阵不是保守生成元，不能直接套用那个 Markov 界。

本报告推导这个增广结构的累计 reward 界、其方向导数界以及重复子步的误差传播式。默认实现复现原 `_action` 的重复整块增广截断语义；另提供明确选择的累计量保持变体。这里的新增边界是数值算子尾界，既不是原 Parameter Field Theory 中 FBSDE 的终端边界条件，也不是从单个输入输出求全部模型权重的定理。

实际来源固定为 `hepta-private-ci@97239878a7f239161a3e7ce0846456b9a621ef0e` 的 [runtime_capsule.tar.gz](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/97239878a7f239161a3e7ce0846456b9a621ef0e/qualification/pft_six_experiments_20261125/actual_hcsn/runtime_capsule.tar.gz)。包内 `model.py` 的 `_generator` 在 206–222 行，`_action` 在 224–244 行，`_flow` 在 246–275 行：后者使用两列 reward，分别为事件强度和 active occupancy，并把它们置于增广矩阵右上块。模型文件 SHA256 为 `aabc7a29ebfdaed592ebd4a16d7e4db927a6a88cb7247d4b334fd7299eab8576`；有限体积生成元文件 SHA256 为 `a41e840088282586545b4f84cccbbf0fe22471dd158b45283cda8002fc25d876`。

矩阵指数积分的块表达和 Fréchet 导数是既有方法。[Van Loan, 1978](https://doi.org/10.1109/TAC.1978.1101743)、[Al-Mohy and Higham, 2009](https://doi.org/10.1137/080716426) 以及 [Rupp et al., 2024](https://doi.org/10.1007/s00180-024-01454-9) 分别提供矩阵指数积分、矩阵指数方向导数和 differentiated uniformization 的正式发表背景。本报告不把这些通用方法当作新发明。

## 2. 定义、方向与范数

令有限实矩阵 $Q\in\mathbb R^{n\times n}$，reward 矩阵 $R\in\mathbb R^{n\times s}$，行初态 $p\in\mathbb R^{1\times n}$。允许 $p$ 带符号，以覆盖 HCSN 中带符号的 mark。允许 $Q$ 非保守，因而也包括 killed generator 和一般有限增长矩阵。

定义

\[
 S(h)=e^{hQ},\qquad V(h)=\int_0^h e^{uQ}R\,du,
 \qquad x(h)=pS(h),\quad C(h)=pV(h).
\]

固定方向 $E=\dot Q$、$D=\dot R$、$v=\dot p$。本文所有点导数均保持 $h$、uniformization rate $\lambda>0$、阶数 $N\in\mathbb Z_{\ge0}$ 和子步数不变。没有对离散选择器求导。

对方阵取 $\|A\|_\infty=\max_i\sum_j|A_{ij}|$，行向量取 $\|p\|_1$，reward 矩阵取逐元素最大值 $|R|_{\max}=\max_{ij}|R_{ij}|$，reward 输出取 $\ell_\infty$ 范数。于是

\[
 \|pA\|_1\le\|p\|_1\|A\|_\infty,
 \qquad |pR|_\infty\le\|p\|_1|R|_{\max}.
\]

设

\[
 P=I+Q/\lambda,\quad c=\max(1,\|P\|_\infty),
 \quad z=\lambda h,\quad a=e^{(c-1)z}.
\]

对 $K\sim\operatorname{Pois}(cz)$，记 $\tau_j=\Pr(K\ge j)$，并约定 $\tau_j=1$ 当 $j\le0$。以下均是精确实数算术中的不等式。

若 $Q$ 为保守或次保守生成元且 $\lambda\ge\max_i(-Q_{ii})$，则 $P\ge0$ 且行和不超过一，故 $c=1$。一般矩阵无需满足这个条件，只是所得界可能显著放大。

## 3. 单子步定理

令

\[
 A=\begin{pmatrix}Q&R\\0&0\end{pmatrix},
 \qquad B=I+A/\lambda=
 \begin{pmatrix}P&R/\lambda\\0&I_s\end{pmatrix}.
\]

因为 $A$ 的 reward 列增加行和，$B$ 通常不是随机矩阵。直接利用其三角结构可得

\[
 B^k=\begin{pmatrix}
 P^k&\lambda^{-1}\sum_{j=0}^{k-1}P^jR\\0&I_s
 \end{pmatrix}.
\]

令 $w_k=e^{-z}z^k/k!$，将 $e^{hA}=\sum_{k\ge0}w_kB^k$ 截断至 $k=N$。右上块和左上块分别记为 $V_N,S_N$。对初态为 $[p,0]$ 的作用，单步截断误差满足：

\[
 \boxed{\|p(S-S_N)\|_1\le \|p\|_1 a\tau_{N+1}.}
 \tag{1}
\]

\[
 \boxed{|p(V-V_N)|_\infty\le \|p\|_1 a h|R|_{\max}\tau_N.}
 \tag{2}
\]

方向导数满足

\[
 \boxed{
 \|v(S-S_N)+p(\dot S-\dot S_N)\|_1
 \le a\{\|v\|_1\tau_{N+1}
       +\|p\|_1h\|E\|_\infty\tau_N\}.}
 \tag{3}
\]

\[
 \boxed{
 \begin{aligned}
 |v(V-V_N)+p(\dot V-\dot V_N)|_\infty
 \le a\big\{&h(\|v\|_1|R|_{\max}+\|p\|_1|D|_{\max})\tau_N\\
 &+\tfrac12\|p\|_1 h^2\|E\|_\infty|R|_{\max}\tau_{N-1}\big\}.
 \end{aligned}}
 \tag{4}
\]

### 证明

幂级数绝对收敛，并且在有限矩阵的有界扰动邻域一致收敛，因而可以逐项求方向导数。首先

\[
 \dot P^k=\sum_{i=0}^{k-1}P^i(E/\lambda)P^{k-1-i},
 \qquad
 \|\dot P^k\|_\infty\le k c^{k-1}\|E\|_\infty/\lambda.
\]

右上块的范数至多为 $k c^{k-1}|R|_{\max}/\lambda$；其中由 $Q$ 引起的导数范数至多为

\[
 \lambda^{-2}\sum_{j=1}^{k-1}j c^{j-1}\|E\|_\infty|R|_{\max}
 \le \frac{k(k-1)}{2\lambda^2}c^{k-2}\|E\|_\infty|R|_{\max}.
\]

当 $k<2$ 时最后一项为零，不使用负阶幂的形式。$R$ 方向的界为 $k c^{k-1}|D|_{\max}/\lambda$。由 $c\ge1$ 上述比较均成立。

将遗漏的项 $k>N$ 求和，使用三个精确恒等式：

\[
 \begin{aligned}
 \sum_{k>N}w_kc^k &= a\tau_{N+1},\\
 \sum_{k>N}w_k\frac{k c^{k-1}}\lambda &= ah\tau_N,\\
 \sum_{k>N}w_k\frac{k(k-1)c^{k-2}}{\lambda^2}&=ah^2\tau_{N-1}.
 \end{aligned}
\]

三者分别由 Poisson 零阶、一阶、二阶下降阶乘矩得到。对 $p,v$ 乘范数并相加即得 (1)–(4)。$h=0$ 时作用为恒等、累计量为零，所有误差都为零。证毕。

### 为什么尾指标不能少一阶

取标量 $Q=0$、$p=R=1$，$E=1$，$v=D=0$。此时 $S=1$，$C=h$，$\dot C=h^2/2$，且 $c=1$。直接算出

\[
 C-C_N=h\Pr(\operatorname{Pois}(z)\ge N),
 \qquad
 \dot C-\dot C_N=\tfrac12h^2\Pr(\operatorname{Pois}(z)\ge N-1).
\]

因此状态尾 $\Pr(K>N)$ 不能无修改地给累计 reward 做上界。这里 $E=1$ 是一般有限矩阵的方向；它不是在 $Q=0$ 处保持保守 Markov 约束的双侧可行方向，本报告没有把二者混淆。

另一个等式解释高精度核验记录中的末位误差。若 $p\ge0$、$\|p\|_1=1$ 且 $P$ 是随机矩阵，则所有遗漏向量非负、每项总质量为 $w_k$，故

\[
 \|p(S-S_N)\|_1=\sum_{k>N}w_k=\Pr(\operatorname{Pois}(z)>N).
\]

这是符号层面的精确等式。两个独立的 70 位数值算法计算其两边时，最后一位可以相差约 $10^{-71}$；裸浮点 `<=` 不能判断这条等式的真伪。

## 4. 多子步与原始增广语义

把总时长分为 $m$ 个固定子步 $h=t/m$。令当前近似量为 $\widehat p,\widehat v,\widehat C,\widehat W$，其中 $W=\dot C$。令 $e_p,e_v,e_C,e_W$ 是当前精确算术截断误差上界，开始时均为零。

用单子步的算子界

\[
 b_S=a\tau_{N+1},\quad b_{\dot S}=ah\|E\|_\infty\tau_N,
 \quad b_V=ah|R|_{\max}\tau_N,
\]

\[
 b_{\dot V}=a\{h|D|_{\max}\tau_N
              +\tfrac12h^2\|E\|_\infty|R|_{\max}\tau_{N-1}\}.
\]

还需要完整子步算子界

\[
 \|S\|_\infty\le a,\quad
 \|\dot S\|_\infty\le ah\|E\|_\infty,
 \quad |V|_{\max}\le ah|R|_{\max},
\]

\[
 |\dot V|_{\max}\le a\{h|D|_{\max}
                    +\tfrac12h^2\|E\|_\infty|R|_{\max}\}.
\]

它们从幂级数或 Duhamel 积分以及 $e^{(c-1)\lambda u}\le a$ 得到。

### 默认 raw augmented 版本

原 `_action` 对整个增广量每子步重新截断。因此近似右下块为

\[
 q_N I_s,\qquad q_N=\sum_{k=0}^N e^{-z}z^k/k!,
\]

已有累计量也被乘以 $q_N$。这是有限阶算法的真实行为；不能在分析中悄悄把右下块当作恒等。

令 $\epsilon_N=1-q_N=\Pr(\operatorname{Pois}(z)\ge N+1)$。使用所有右侧的旧值，下列更新给出新误差界：

\[
 \begin{aligned}
 e_p^+={}&ae_p+\|\widehat p\|_1b_S,\\
 e_v^+={}&ae_v+\|\widehat v\|_1b_S
       +ah\|E\|_\infty e_p+\|\widehat p\|_1b_{\dot S},\\
 e_C^+={}&e_C+\epsilon_N|\widehat C|_\infty
       +ah|R|_{\max}e_p+\|\widehat p\|_1b_V,\\
 e_W^+={}&e_W+\epsilon_N|\widehat W|_\infty
       +ah|R|_{\max}e_v+\|\widehat v\|_1b_V\\
       &+a(h|D|_{\max}+\tfrac12h^2\|E\|_\infty|R|_{\max})e_p
       +\|\widehat p\|_1b_{\dot V}.
 \end{aligned}
 \tag{5}
\]

证明只需逐子步相减。例如

\[
 C^+-\widehat C^+
 =(C-\widehat C)+(1-q_N)\widehat C
 +(p-\widehat p)V+\widehat p(V-V_N).
\]

对 $W^+=W+vV+p\dot V$ 作同样分解即得最后一行。归纳得到任意固定有限子步数的界。

### 显式 preserve 变体

若选择 `preserve_accumulated_rewards=True`，每子步把旧累计量原样保留，只对新产生的 reward 增量求截断和。此时 (5) 中两个 $\epsilon_N$ 项删除。它与默认算法具有相同的无限阶目标，但有限阶结果不同。该变体没有安装到原模型，也没有被用来冒充原 `_action` 的核验。

## 5. 核的实现与冻结语义

`reward_uniformization.py` 的方向递推如下。记当前第 $k-1$ 个幂作用为 $u,\dot u$，其累计 reward 为 $b,\dot b$。先算

\[
 b\leftarrow b+uR/\lambda,
 \qquad \dot b\leftarrow\dot b+(\dot uR+uD)/\lambda,
\]

再同时算

\[
 \dot u_{\rm new}=\dot uP+uE/\lambda,
 \qquad u_{\rm new}=uP.
\]

用固定 Poisson 权重累加各项。该过程不使用 autograd 或有限差分；验证程序中的有限差分只用于独立对照。

实现用 Chernoff 上界代替精确 Poisson 尾：当阈值 $j>\mu$ 时

\[
 \Pr(\operatorname{Pois}(\mu)\ge j)
 \le \exp[-\mu+j(1+\log(\mu/j))],
\]

否则使用一；非正阈值的约定也为一。这来自指数 Markov 不等式，并在 $s=\log(j/\mu)$ 处优化。精确算术中用较大尾界替换 (1)–(5) 保持有效。

`FrozenPlan` 要求 rate 为正有限数、时长非负有限数、阶数为非负整数、子步数为正整数；单步 $\lambda h\le32$ 使从 $w_0$ 出发的简单权重递推适用于本实验范围。该约束是实现策略，不是定理的限制。

## 6. 浮点与数值域的实际限制

上述定理只约束精确算术的级数截断。当前代码使用 binary64，返回的是界公式的浮点评估，不是对实际机器误差的向外舍入包围。

- `exp(log_bound)` 可在极小尾部下溢为零；这不意味着真实尾概率为零。实际 action 也有矩阵乘法、求和和 Poisson 权重的舍入误差。
- 很大的 $c$ 或时长可使增长因子或 action 溢出。接受有限输入不代表所有有限输入都有可用的 binary64 输出；实验仅覆盖冻结的数值域。
- 精确算术 (5) 使用精确递推产生的近似态范数。代码以机器态代入计算，还缺少对此差异及所有算术步骤的舍入界。
- 不能将报告中的 binary64 比较余量或高精度比较余量称作已证明的浮点误差界。
- 以参数选择 rate、阶数、子步数时，若要对该自适应程序本身求导，需要另行定义并分析离散选择行为。本文保持整个计划固定。

## 7. 数值证据与失败留痕

冻结协议在 `protocol.json`，源码哈希在 `source_manifest.json`。开发时已经看过本地结果，所以只把之后使用该冻结源的云端重算称作前瞻冻结核验，不把本地开发误称为预注册。

当前本地结果 `results.local.json` 包含 86 个 binary64 问题、18 个 70 位精度有理输入问题、4 个标量尖锐等式和 5 个非法计划拒绝项。86 个问题由 24 个随机有限生成元、54 个 HCSN 生成元单步转写、8 个多子步 operator-only 问题组成；后者覆盖原始增广与 preserve 两种模式，以及故意较低的阶数。

HCSN 转写使用源配置的 bins=6、stages=3、extent=2、sigma=0.55 及标量 nominal reset=1.2。原模型构造器还会给不同 neuron 的 reset 加入固定偏移；本实验没有重放这些 neuron 逐个偏移，也没有加载其实际状态或训练权重。因此这些输入是基于源公式的指定算子问题，不能叫作原生模型轨迹重放。解析界本身允许任意给定矩阵，适用范围与这组采样输入分别陈述。

两种独立指数参考分别使用 doubled-block `expm` 和 `expm_frechet`；方向另外与两种步长的中心差分比对；原始增广递推另外与独立构造的整块矩阵幂多项式比对。18 个高精度问题使用有理输入和精确 Poisson 尾表达式。

首次探索性结果保存在 `exploratory/results_before_precision_comparison_fix.json`。其中两条保守状态界恰为上节所证等式，70 位不同算法在末位产生微小正偏差，裸 `<=` 导致失败。修订后显式记录原始超出量，并分别报告高精度 `1e-60 * scale` 和 binary64 `5e-11 * scale` 比较余量。没有改变数学界以制造通过，也没有删去不利输入；这个比较修订发生在云冻结之前。

本地细阶集合（阶数至少 32）的最大误差为：state $2.435\times10^{-11}$、state direction $3.018\times10^{-12}$、累计 reward $2.394\times10^{-10}$、reward direction $1.406\times10^{-11}$；两种有限差分步长中最大的方向差为 $6.703\times10^{-10}$。这些是给定版本与给定问题的观测值，不是全域精度结论或性能比较。

## 8. 对原目标的作用与尚未闭合的条件

本报告补上了来源明确承认的非保守累计 reward 尾界缺口，包括原始多子步算法对旧累计量的衰减项，给出了可独立运行的方向核和参考对照。它可作为完整 HCSN 显式敏感度链的一段。

完整链还需要把 QVI 根的隐式导数、deposit/remap 在结点处的方向约定、recurrent message、encoder/readout、resolvent 与每个状态项统一接起来，并在原生模型中对照完整 Jacobian 与候选目标。当前 HCSN 数值输入是包内公式的 NumPy 转写，不是 PyTorch 原生执行；`_flow` 的其他 reward/risk/continuation 路径没有因此自动全部核验。

这个局部导数核不增加单个输入输出的可识别信息。它不证明全部权重可从端点直接求得，不证明代替反向传播更快，不证明多机共同训练有效，也不证明 HIA 已执行本核。端到端同质量成本、跨宿主协议与语言数值语义仍需各自的证据。

## 正式一手文献

1. Charles F. Van Loan. *Computing integrals involving the matrix exponential*. IEEE Transactions on Automatic Control 23(3), 395–404, 1978. [正式 DOI](https://doi.org/10.1109/TAC.1978.1101743)。
2. Awad H. Al-Mohy and Nicholas J. Higham. *Computing the Fréchet Derivative of the Matrix Exponential, with an Application to Condition Number Estimation*. SIAM Journal on Matrix Analysis and Applications 30(4), 1639–1657, 2009. [正式论文](https://epubs.siam.org/doi/10.1137/080716426)。
3. Kevin Rupp et al. *Differentiated uniformization: a new method for inferring Markov chains on combinatorial state spaces including stochastic epidemic models*. Computational Statistics 39, 3643–3663, 2024. [正式论文](https://link.springer.com/article/10.1007/s00180-024-01454-9)。

上述来源给方法背景；(1)–(5) 的特定 reward 结构推导在本文完整给出。文献没有被用来代替本核的实际源码、适用假设或运行证据。
