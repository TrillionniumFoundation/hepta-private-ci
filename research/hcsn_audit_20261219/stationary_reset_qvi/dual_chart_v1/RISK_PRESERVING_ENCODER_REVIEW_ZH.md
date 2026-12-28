# 风险保持 encoder、真实路径与闭式编辑的独立静态审核

日期：2026-12-19。范围：实数推导、源码、预执行资格设计。科学调用数为 0；没有调用 forward、VJP、编辑求解或资格 driver，没有分类训练、泛化评估或 BP 时间比较。

## 1. 最终审阅快照

路径 /tmp/hcsn-qvi-risk-encoder-stage-v1：

| 文件 | 字节数 | SHA256 |
|---|---:|---|
| log_chart.py | 6857 | fe063d7de888080de211a63a7e31e001482233b89c6ff52294ce0975450d081a |
| risk_preserving_encoder.py | 6288 | db25ec4593e977777e17abc399e169767ec8bd5d553a55b26985f0241a37fb2a |
| RISK_PRESERVING_ENCODER_THEORY_ZH.md | 6882 | c8b514c9f8c6cded3dfc70015503d4d31c92429c8323656fe4ca8faf66fa6815 |
| qualify_encoder.py | 12842 | 7ba45d7540287fae2a1187e4fa36974bcf6d21681ecbaaa77d6c93dc861c8a6a |
| encoder_protocol_v1.json | 1768 | 575705bc4101cabe13b10d949292c6c2860672f23d1b4f0005075e8630750ebd |

结论：上述版本的实数公式、结构化前向、analytic VJP 与资格控制流通过静态核对，未发现阻止冻结的剩余实质问题。已发现并修正的问题包括：CE 凸性未限定读出坐标；截断 SVD 被混同于原问题精确最小二乘；返回派生 u,v 的数值语义；base/solve 证据未即时保存。后续版本须按新哈希复核。

## 2. h 的曲率与真实权重路径

令 F(z)=z+exp(-z)-1，q=log z，h(q)=log F(exp q)，alpha=z(1-exp(-z))/F。直接微分：

\[
\frac{d\alpha}{dz}=
\frac{z^2e^{-z}-(1-e^{-z})^2}{F(z)^2}.
\]

2sinh(z/2)>z 对 z>0 成立，平方后乘 exp(-z) 可知分子严格为负。故

\[
h''(q)=\frac{z[z^2e^{-z}-(1-e^{-z})^2]}{F(z)^2}<0.
\]

且

\[
-h''=\alpha(\alpha-1)-z^2e^{-z}/F.
\]

由 1<alpha<2 及严格凹性，得到统一但不声称最优的界 0<-h''<2。

固定当前 encoder 的输入，只作权重线性更新时，u(t),v(t),q(t) 均仿射。风险坐标 eta=k(q) 满足 k'=-1/omega<0，逆 q_eta=-omega，0<omega<1。因此 raw risk 和 logit risk 沿实际路径单调、位于端点之间。Call 坐标 xi(t)=h(q(t))-v(t) 凹，二阶插值误差给出

\[
0\le\xi(t)-[(1-t)\xi_0+t\xi_1]
\le t(1-t)(\Delta q)^2
\le t(1-t)(\Delta\eta)^2.
\]

两端 xi>=xi_min 且 max(xi0,xi1)+(Delta eta)^2/4<=xi_max，是整条路径落在指定 log Call 区间的充分门。该界不保证任务 CE/margin 下降，也不移除共享权重可达性条件。若同时改变上游非线性层使输入也改变，q 未必仿射，不能直接套用。

## 3. 全输入域的风险保持及 canonical 状态

若 u=A_u x，v=A_v x，采用 Delta A_u=R、Delta A_v=-R，则对所有 x：

\[
q_{\rm new}=q,\quad P_{\rm new}=P,\quad\eta_{\rm new}=\eta,
\quad\xi_{\rm new}=\xi+Rx,\quad C_{\rm new}=C\exp(Rx).
\]

这是真实全输入域代数恒等式，但只保持风险通道。使用 Call 的旧任务输出不因此保持。

结构参数 B=A_u+A_v、D=A_v 给出 q=BX、v=DX。固定 B，仅 D<-D-R，风险前向直接使用同一个 B@X，避免两个更新矩阵重新相加时的数值抵消。

修订后的源码以 q,v 为 canonical 状态，返回 log_z、log_decay 和 derived_log_margin；明确没有派生 u=q-v 对独立 (u,v) 接口的无损回放承诺。这一限制必要：极大 v 下，(q-v)+v 可丢失 q。直接 B/D 的风险等式不受该诊断坐标问题影响。

全域等式属于实数运算。逐字 risk 一致还要求相同输入、精度与确定性求值。有限 off-training inputs 是实现检查，不是统计泛化实验。

## 4. 保护 ridge 与精确可达性

设 Q^TQ=I，P_Q=I-QQ^T，S=P_QX。对于 gamma>0，

\[
\min_{RQ=0}\|RX-T\|_F^2+\gamma\|R\|_F^2
\]

有唯一全局解

\[
R_\gamma=TS^T(SS^T+\gamma I)^{-1}
=T(S^TS+\gamma I)^{-1}S^T.
\]

证明：RQ=0 等价于 R=RP_Q，故 RX=RS。无约束 ridge 正规方程给出上述唯一解；S^TQ=0、SS^TQ=0 使该解自动满足保护约束。源码 primal/dual 两种线性求解的转置次序一致，无需显式求逆。

在精确实数 gamma=0 情形，最小范数最小二乘编辑是 R0=TS†，精确匹配的充要条件为 T=TS†S。单 cell 的可逆性不保证这一共享权重条件。

对于真正的最优解和任意 EQ=0 的扰动，

\[
f(R_*+E)-f(R_*)=\|EX\|_F^2+\gamma\|E\|_F^2.
\]

资格草案检查三个固定扰动的这一恒等式，比仅验证有限数或函数完成更有意义。

### 截断 SVD 的必要边界

旧版本以 rcond=1e-12 调用 pinv，但称为原问题最小范数解；此表述不普遍成立。令 Q 为空、S=diag(1,1e-14)、T=(0,1)，原问题可精确达到，R=(0,1e14) 给出零残差。相对截断会丢弃第二奇异值，返回零且残差为 1。

最终版本显式计算 U,s,Vh，使用 T@(Vh.T*inverse_values)@U.T，矩阵次序正确；保存全部奇异值、实际 cutoff 与 retained rank，方法名为 truncated_svd。文档明确它解决保留奇异模型，不能无条件称为原问题最优解。exact-fit=False 可以来自数值截断，不能独立推出数学不可行。

新协议固定此反例，并保存已知 exact R、原目标值与返回目标值，三个门要求保留 rank=1、fit=False 同时已知解达标、返回目标严格较差。这是揭示算法范围的负控制，不是隐藏失败。

浮点 Q 只有正交性容差，P_Q 不一定是精确投影；因此保护残差 R@Q 和正规方程残差仍须保存并验收。

## 5. Analytic VJP

结构化前向：

\[
\xi=h(BX)-DX,\qquad\eta=k(BX),\qquad
J_{(q,v)}=\begin{pmatrix}\alpha&-1\\-1/\omega&0\end{pmatrix}.
\]

对输出 cotangent，令

\[
\bar q=\alpha\odot\bar\xi-\bar\eta/\omega,\qquad
\bar v=-\bar\xi.
\]

于是

\[
\bar B=\bar qX^T,\qquad
\bar D=\bar vX^T,\qquad
\bar X=B^T\bar q+D^T\bar v.
\]

源码 einsum("mnab,mna->mnb",jac,cotangent) 收缩 output 轴并保留 input 轴，符号与三个矩阵乘法正确。该接口为解析 BP 提供局部导数；不构成全部学习免 BP 的证明。

资格预案为七 case、每 B/D/X 一个方向、两个步长，共 42 个方向比较；不是整个参数 Jacobian 的逐元素穷尽检查。原输入、cotangent、方向、步长、正负输出及 VJP 都保存供只读复核。

## 6. CE 必须限定到 log head

固定 B 时，xi 关于 D 仿射，eta 固定。若固定线性 head 使用 (xi,eta)，logits 关于 D 仿射，所以 CE 凸，但一般仍需数值优化。ridge 解的是指定 log Call 增量目标的平方误差，不能与任意任务目标混成一次闭式求解。

若 head 使用 raw Call，CE 未必凸。固定风险、C=exp(r)、logits=(C,0)、真类为第一类，则

\[
\mathrm{CE}(r)=\log(1+e^{-e^r}),\quad
\mathrm{CE}''(0)=-1/(1+e)^2<0.
\]

最终理论稿已明确限定 readout 作用于 log 坐标，并排除 raw Call 或其他非线性 head。此修订消除了原有过度外推。

## 7. 资格控制流的静态结论

固定设计包含：full-rank exact、protected exact、primal/dual ridge、重复输入冲突、保护输入冲突、all-protected，共七例；另有独立 TSVD 反例；每例九个 off-training algebra inputs、九个实际路径点、八个域拒绝、两个 FD 步长、不自动重试。

维度、保护目标、primal/dual 分支、general path 曲率与端点数组、域异常类型、失败 exit 1 和 exception trace 均逻辑一致。reachable 两例有足够列数；实际 rank 与误差仍以正式运行数组为准，不把随机设计的几乎必然性写成已测结果。

修订后的 driver 在得到 train base、off-input base、solve 原数组/元数据后立即分别落盘；后续 apply/forward 失败不再抹掉这些已完成证据。失败时保留已有检查和 traceback，拒绝覆盖已有输出目录。源码与 manifest 身份在执行前后检查，环境与 publication 参数也有明确门。

计数范围是 wrapper calls；每次 VJP 内部重新 forward，域控制也另列。外部墙钟包括启动与协议检查，不能把 wrapper 次数当作全部底层操作或完整训练费用。正式结果须另报完整失败与成本。

## 8. 结论范围

本结构给出：归一化主动区 family 内全输入域的风险保持编辑方向；log Call 的精确线性更新；有共享权重和保护条件的 ridge/最小二乘子问题；显式 analytic VJP；真实 latent 路径的风险端点界和 Call 曲率界。

它没有解决 B 的表示学习、多层中间目标、时变 reset 密度、未知标签或全模态预训练，不证明泛化改善，也没有提供对 Transformer/SNN 的训练时间优势。成本比较必须包括目标构造、特征、投影、分解、数值门和真实任务验收。

审核状态：最终指定源码可冻结进入预注册资格执行；本审核没有执行科学调用，未给出未发生的数值通过率。全部原始失败须保留。

