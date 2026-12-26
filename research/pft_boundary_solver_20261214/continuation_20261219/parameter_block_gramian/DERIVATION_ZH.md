# Hepta 参数块 owners 的低维逆问题与残差合成界

日期：2026-12-19。状态：完整推导与六项本地合成检查；没有真实模型、远端 owner 或速度比较。

本节把标准的带度量最小范数问题写成可由参数块 owners 协作计算的形式。基础结构属于约束最小二范数、KKT 与 Gramian 消元，参见 Boyd 与 Vandenberghe 的 [Convex Optimization §6.2、§10.1](https://web.stanford.edu/~boyd/cvxbook/bv_cvxbook.pdf)。以下给出本任务所需的完整推导、误差界和独立数值核验，不把它命名为新的全局 PFT 定理。

## 1. 问题、分块与可行性

固定可微边界映射 \(F:\mathbb R^n\to\mathbb R^m\)、当前参数 \(\theta\)，以及期望输出增量 \(r\)。例如 \(F\) 可以是预先固定的训练观测统计量；\(m\) 指实际约束坐标总数，不自动等于样本数，更不自动覆盖全词表输出。此处先解当前点的线性化。

owner \(j\) 持有一个互不重叠的参数坐标块，大小 \(n_j\)，\(\sum_jn_j=n\)。令

\[
J=DF(\theta)=[J_1\ \cdots\ J_p],\quad
Q=\operatorname{diag}(Q_1,\ldots,Q_p),\quad Q_j\succ0.
\]

各 owner 的 \(J_j\in\mathbb R^{m\times n_j}\) 必须使用相同、有序的 \(m\) 个输出约束、同一参数快照和同一单位。

本推导限于有限维、固定 \(Q\)。如果推广到无限维参数场，逐块正定不足以保证有界逆，还需统一 coercivity、适当的有界算子与收敛条件；此处不声称已建立该推广。考虑如下问题：

\[
\min_\delta\ \frac12\delta^\top Q\delta
=\frac12\sum_j\delta_j^\top Q_j\delta_j,
\qquad \sum_jJ_j\delta_j=r. \tag{1}
\]

**精确等式可解的必要且充分条件是 \(r\in\operatorname{Range}(J)\)。** 这一条件不能由目标输出已知自动获得。\(Q_j\succ0\) 和互不重叠的参数分区是本式的实质假设；非对角块耦合的 \(Q\)、共享或重复参数坐标都不能未经处理套用该可加公式。

## 2. 参数 owners 可加的低维 Gramian

取拉格朗日函数 \(\mathcal L=\frac12\delta^\top Q\delta-\nu^\top(J\delta-r)\)。驻点条件给出

\[
Q_j\delta_j=J_j^\top\nu,\qquad
K\nu=r,\qquad
K=\sum_jJ_jQ_j^{-1}J_j^\top=JQ^{-1}J^\top. \tag{2}
\]

令 \(A=JQ^{-1/2}\)，则 \(K=AA^\top\succeq0\)，并且 \(\operatorname{Range}(K)=\operatorname{Range}(J)\)。可行时可选

\[
\nu=K^\dagger r,\qquad
\delta_j^\star=Q_j^{-1}J_j^\top\nu. \tag{3}
\]

乘子可以不唯一：加入 \(\ker K\) 中的向量不会改变 \(J^\top\nu\)。但最优参数增量唯一。证明：任意其他可行增量为 \(\delta^\star+z\)，其中 \(Jz=0\)，于是

\[
\frac12\|\delta^\star+z\|_Q^2
=\frac12\|\delta^\star\|_Q^2+\frac12\|z\|_Q^2,
\quad
\langle\delta^\star,z\rangle_Q=\nu^\top Jz=0.
\]

因此 \(z\ne0\) 时目标严格增大。这证明的是指定度量下选定的最小改变量，不能据此认定它等于生成观测的原始权重。

若 \(r\notin\operatorname{Range}(J)\)，(3) 只给出 \(J\delta=P_{\operatorname{Range}(J)}r\)。它是在最小输出欧氏残差的解中选 \(Q\) 范数最小者；不能声称已满足原等式。把 \(K^\dagger\) 换成 \((K+\mu I)^{-1}\) 也改变了问题：通常保留非零残差。数值截断阈值、可行性残差与被丢弃的谱必须报告。

可行且 \(K\) 有正特征值时，

\[
\|\delta^\star\|_Q^2=r^\top K^\dagger r,\qquad
\|\delta^\star\|_Q
\le\frac{\|r\|_2}{\sqrt{\lambda_{\min}^{+}(K)}}. \tag{4}
\]

小正奇异值会放大步长；仅有很小的 Jacobian 误差并不保证逆问题稳定。

## 3. 数据行分块没有同样的可加核

若 owner 持有不同数据约束，则通常

\[
J=\begin{bmatrix}J^{(1)}\\ \vdots\\J^{(s)}\end{bmatrix},
\qquad
K_{ab}=J^{(a)}Q^{-1}(J^{(b)})^\top. \tag{5}
\]

本地行 Gramian 只给出对角块；跨数据块项一般非零。若各行块输出数不同，本地矩阵甚至不能直接相加；即使尺寸碰巧相同，相加也不等于原问题的 \(m\times m\) 核。

最小可行反例：\(Q=1,\ J=[1;1],\ r=[1;1]\)。真正的 \(K\) 是全一矩阵，\(\nu=[1/2;1/2]\)，\(\delta=1\)，两条约束都成立。误把两个本地 \(1\times1\) Gramian 放成 \(\operatorname{diag}(1,1)\)，则得到 \(\nu=[1;1]\)、\(\delta=2\)，输出残差 \(\sqrt2\)。将两个局部核相加成标量 \(2\) 则已经丢掉了两个独立输出坐标，并不是同一系统。

数据分片的 CE 目标和导数可以按样本数正确聚合；那是另一种合法分解，不能被重新标注为本节的参数列分块逆核。

## 4. 局部 Jacobian 误差如何合成

固定当前点，令 \(E_j=J_j-\widetilde J_j\)，且 \(\|E_j\|_2\le\varepsilon_j\)。对任意分块向量 \(v\)，

\[
\|Ev\|_2
=\left\|\sum_jE_jv_j\right\|_2
\le\sum_j\varepsilon_j\|v_j\|_2
\le\sqrt{\sum_j\varepsilon_j^2}\,\|v\|_2.
\]

因此

\[
\|J-\widetilde J\|_2
\le\varepsilon:=\sqrt{\sum_j\varepsilon_j^2}. \tag{6}
\]

该界可以取等：\(E=[0.03\ 0.04]\) 的算子范数是 \(0.05\)，大于局部误差最大值 \(0.04\)。不能简单取 \(\max_j\varepsilon_j\)。

度量版本更适合 (1)：若 \(\|E_jQ_j^{-1/2}\|_2\le\eta_j\)，则

\[
\|Ev\|_2\le\eta\|v\|_Q,\qquad
\eta=\sqrt{\sum_j\eta_j^2}. \tag{7}
\]

这里的误差上界需要成立于实际当前点；少量数值差分抽样或不同 dtype 的偶然接近，不能自动提供严格的 \(\varepsilon_j\) 或段上的曲率常数。

## 5. 线性求解、局部求逆、核误差的统一记账

用 \(\widetilde J\) 计算的精确核记为 \(\widetilde K=\sum_j\widetilde J_jQ_j^{-1}\widetilde J_j^\top\)。实际求解器使用 \(\widehat K=\widetilde K+\Delta K\)，返回 \(\widehat\nu\) 和参数块 \(\delta_j\)。定义真实、可量测的残差

\[
s=\widehat K\widehat\nu-r,\qquad
b_j=Q_j\delta_j-\widetilde J_j^\top\widehat\nu.
\]

直接代入得到恒等式

\[
\widetilde J\delta-r
=s-\Delta K\widehat\nu
+\sum_j\widetilde J_jQ_j^{-1}b_j. \tag{8}
\]

因而

\[
\rho_{\rm lin}:=\|\widetilde J\delta-r\|_2
\le
\underbrace{\|s\|_2+\|\Delta K\|_2\|\widehat\nu\|_2
+\sum_j\|\widetilde J_jQ_j^{-1}\|_2\|b_j\|_2}_{B_{\rm lin}}. \tag{9}
\]

若能直接聚合实际 \(\widetilde J_j\delta_j\)，可用测得的 \(\rho_{\rm lin}\) 替代较松的 \(B_{\rm lin}\)。不能只报告 dual solve residual \(\|s\|\)，同时省略不精确局部求逆或核组装误差。

(8)–(9) 对任意 \(\widehat\nu,\delta\) 成立，不要求此近似线性等式可行。不可达目标会留在残差中，不会被符号推导消除。

它们是输出残差界，不是近似更新的最小能量证书：核空间中的任意额外分量可以保持输出不变却增加参数能量。最小范数结论需要第 2 节的可行性和驻点条件。

## 6. 非线性与实际安装的合成界

安装后读回参数记为 \(\theta_{\rm inst}\)。定义有效步长 \(u=\theta_{\rm inst}-\theta=\delta+e\)，其中 \(e\) 是实际安装误差。要求 \(F\) 在连接 \(\theta\) 和 \(\theta+u\) 的段及所需邻域可微，Jacobian 在该段满足

\[
\|DF(\theta+tu)-DF(\theta)\|_2\le Lt\|u\|_2,\quad 0\le t\le1.
\]

积分形式的 Taylor 余项给出 \(F(\theta+u)-F(\theta)=Ju+R\)，\(\|R\|_2\le L\|u\|_2^2/2\)。结合 (8)，得到精确分解

\[
F(\theta_{\rm inst})-F(\theta)-r
=s-\Delta K\widehat\nu+\sum_j\widetilde J_jQ_j^{-1}b_j
+\widetilde Je+(J-\widetilde J)u+R. \tag{10}
\]

最终充分上界为

\[
\boxed{
\|F(\theta_{\rm inst})-F(\theta)-r\|_2
\le B_{\rm lin}+\|\widetilde Je\|_2
+\varepsilon\|u\|_2+\frac L2\|u\|_2^2
}. \tag{11}
\]

可用 \(\rho_{\rm lin}\) 替换 \(B_{\rm lin}\)，或用 \(\eta\|u\|_Q\) 替换 Jacobian 误差项。未知的 \(\|\widetilde Je\|\) 可上界为 \(\sum_j\|\widetilde J_j\|\|e_j\|\)，但直接从逐字读回的参数聚合通常更明确。

完整白化形式取 \(\widetilde A=\widetilde JQ^{-1/2}\)、\(w=Q^{1/2}u\)、\(z=Q^{1/2}e\)、\(\beta_j=Q_j^{-1/2}b_j\)。则 (10) 中三项分别为 \(\widetilde A\beta,\widetilde Az,(A-\widetilde A)w\)。若白化映射的 Jacobian Lipschitz 常数为 \(L_Q\)，相应上界是

\[
\|s\|+\|\Delta K\|\|\widehat\nu\|
+\sum_j\|\widetilde A_j\|\|\beta_j\|
+\|\widetilde Az\|+\eta\|w\|+\frac{L_Q}{2}\|w\|^2.
\]

仅有欧氏常数时，\(L/\lambda_{\min}(Q)\) 是可用的白化 Lipschitz 常数，可取为 \(L_Q\)；另有 \(\eta\le\sqrt{\sum_j\varepsilon_j^2/\lambda_{\min}(Q_j)}\)。也可先归约实际的 \(m\) 维 \(\widetilde A\beta\) 再取范数，减少三角界的松弛。实现时用 Cholesky \(Q_j=L_jL_j^\top\)，取 \(A_j=J_jL_j^{-\top},w_j=L_j^\top u_j,\beta_j=L_j^{-1}b_j\)，无需形成对称平方根。

F32 安装误差必须相对同一父参数定义：先在约定精度中相加，再按实际存储格式写入和读回。仅检查 proposal 文件或假设舍入可忽略不够；溢出、非有限值和不同加法顺序也不能包含在未经验证的舍入模型里。此处合成检查执行了真实 binary32 字节 round-trip，但不是模型安装。

若实际有限精度前向为 \(\widehat F\)，且两端相对上述可微参考映射的误差分别有界于 \(\tau_0,\tau_1\)，则对实际前向差再加 \(\tau_0+\tau_1\)。未给出这些界或有效的段上 \(L\) 时，只能报告实际观测的分解与残差，不能把抽样近似写成严格的真实模型保证。

小误差仍可能不稳定：实际 \(J=0\)，近似 \(\widetilde J=10^{-6}\)，目标 \(r=1\)，线性求解给出 \(\delta=10^6\)、近似残差零，真实残差却为 \(1\)。项 \(\varepsilon\|\delta\|=1\) 正好暴露问题。不能由“小 Jacobian 误差”单独推出“精确全局逆解”。

## 7. 合成结果与验证边界

协议在运行前固定为 PROTOCOL.json，seed=20261219。脚本只用 NumPy 和标准库，不读任何真实缓存、模型或 final/test 数据；没有远端调用。Python 3.12.16、NumPy 2.3.5 的最终实跑六项通过，0.352332 秒。这是本地检查耗时，不是训练速度基准。

核的相对特征值截断为 \(10^{-12}\)，白化 SVD 对照按 \(\lambda=\sigma^2\) 对齐为相对奇异值截断 \(10^{-6}\)。独立审阅提出了这一数值口径改进；首轮样例的谱已分离，原结论不因此失效，最终结果由对齐后的源码重新实跑。

| 检查 | 实际结果 |
| --- | --- |
| 三参数块、4 输出、15 参数；对照独立的集中式白化 SVD | 更新差 \(1.3449\times10^{-16}\)，原始线性残差 \(4.1564\times10^{-16}\) |
| 秩 3、4 输出的可行与不可行目标 | 可行残差 \(1.5126\times10^{-15}\)；不可达分量 0.2 原样保留为残差 0.20000000000000018 |
| 数据行分块反例 | 正确更新 1，错误更新 2，残差 \(\sqrt2\) |
| Jacobian 块误差聚合 | \(0.03,0.04\to0.05\)，达到平方和开根界 |
| 秩变化反例 | \(\varepsilon=10^{-6}\)，步长 \(10^6\)，真实残差 1 |
| 3 输出、8 参数的二次非线性映射与 F32 读回 | 实际残差 \(4.4500151\times10^{-4}\le2.9081489\times10^{-3}\)；恒等分解误差 \(1.8318\times10^{-16}\) |

二次映射 \(F_k(x)=a_k^\top x+\frac12x^\top H_kx\) 采用解析 Jacobian，\(L=\sqrt{\sum_k\|H_k\|_2^2}=0.11224972\) 可直接证明。复合界显式包含 dual residual \(2.6416\times10^{-6}\)、核组装误差 \(10^{-7}\)、两个局部求解残差约 \(2\times10^{-6},4\times10^{-6}\)、F32 参数误差 \(1.1931\times10^{-8}\) 和非线性余项。结果与源码 SHA 存于 RESULTS.json，完整值优先于本表舍入值。

## 8. 对真正去中心化训练的具体要求

参数 owner 可以各自形成 \(K_j\)，归约 \(K=\sum_jK_j\)，解低维系统后广播 \(\nu\)，再在各自块中生成并安装更新。每份稠密对称核的上三角为 \(m(m+1)/2\) 个标量，F64 纯数值 payload 为其 8 倍；广播乘子是 \(m\) 个标量。传输 framing、身份记录、模型/激活传输和失败尝试另计。

当 \(m\) 很大时，可使用标准矩阵向量形式 \(K_jv=J_jQ_j^{-1}(J_j^\top v)\) 做迭代归约，但每轮需真实通信，轮数与谱和容差有关。该形式没有免除 Jacobian/VJP/JVP、局部求逆、前向及激活/伴随量交换的成本。各 owner 若重复完整反向计算，核很小也可能更慢。

工程闭合至少需要：固定同一参数快照和有序边界；规范化且去重的参数坐标所有权；明确块度量和精度；原身份可追踪的核或 matvec 归约；数值秩与残差记录；实际参数字节读回；真实非线性前向和适用数据面的检验。保护约束若要进入等式系统，应显式增加对应输出行，不能由小训练残差推断自动保持。

这些合成结果关闭了公式与局部实现的一致性问题，没有关闭实际 Jacobian 质量、真实参数 owner 部署、全链计算/通信收益或全局可识别性。已知 input/output 提供的是约束；本方法还需要当前模型、Jacobian、度量及适用的局部误差控制，选择一个最小范数更新，不恢复由单一端点观测唯一决定的全权重。
