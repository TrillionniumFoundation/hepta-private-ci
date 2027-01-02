# 固定 gate 的中心化 logits 场：目标、可加统计和实际成本

本目录把已观察到的同 gate softmax 基线落实为一套可核对的凸求解及消息实现。它使用显式梯度和 Hessian，不是“无梯度训练”，也没有把标准多项 logistic regression 宣称为新损失函数。科学目标是核对：原来固定的 8 维 gate 特征，在改变读出模型后，能否由透明的分片 Newton 实现达到已保存 sklearn 基线的质量。

## 1. 与原概率混合不同的函数族

设每个输入对应固定非负 gate 行 \(\phi\)，\(\sum_j\phi_j=1\)。原概率混合为

\[
p_v(\phi)=\sum_{j=1}^K\phi_j A_{jv},\qquad A_j\in\Delta_V.
\]

新模型为 \(q(\phi)=\operatorname{softmax}(\phi B)\)，\(B\in\mathbb R^{K\times V}\)。令 \(A_j=\operatorname{softmax}(B_j)\)，则

\[
q_v(\phi)=\frac{\prod_j A_{jv}^{\phi_j}}
                  {\sum_u\prod_j A_{ju}^{\phi_j}}.
\]

因此它对应归一化的加权几何平均。组件正规化常数在分子分母中抵消，而原模型使用算术平均。两者不能仅通过改名互换。在 K=V=2 的连续 gate 线段 \(\phi=(t,1-t)\) 上，原模型的第一个概率是 t 的仿射函数，新模型是 \(\operatorname{sigmoid}(a+bt)\)。后者二阶导数为 \(b^2q(1-q)(1-2q)\)，在整个非空开区间恒为零时只能是常数；一般非恒定模型不能跨族精确表示。这里讨论整个函数族，不声称任一有限数据集上两者一定无法巧合一致。

旧树 floor、旧 Q53 条件概率保存约束、旧概率域的 gap，与新 logits/L2 目标不是同一合同。实验即使达到 347/450，也只证明当前特征可通过这个读出取得相应质量，不能说明旧概率域的证明错误，也不保证新模型在任何任务都优于概率混合。

当前 K=8、V=10：中心化 logits 有 8×9=72 个有效自由度，保存 80 个系数。旧二叉树每组件 9 个二元条件行，同样有 8×9=72 个自由度，但保存 144 个条件概率标量。函数族及约束的差异没有因自由度数相同而消失；读出的改进也不能简单解释为添加了更多独立参数。

## 2. 唯一的正则目标

数据 \((\phi_i,y_i,w_i)\) 固定，\(w_i\ge0\)，\(W=\sum_iw_i>0\)。本次权重全为 1，W=1347。目标为

\[
F(B)=\frac1W\sum_iw_i\left[\log\sum_v e^{\phi_iB_v}-(\phi_iB)_{y_i}\right]
       +\frac\lambda2\|B\|_F^2,\qquad\lambda=\frac1{CW},\quad C=1.
\]

这个正则尺度经过本地安装的 scikit-learn 1.8.0 `_logistic.py` 与 `_linear_loss.py` 直接核对。读取版本、源码哈希及关系记录在 [REFERENCE_OBJECTIVE_SOURCE_RECEIPT.json](REFERENCE_OBJECTIVE_SOURCE_RECEIPT.json)。其中 `_logistic.py` SHA-256 与原基线首跑记录完全相同。对照文件恢复自 GitHub 固定提交，来源见 [reference/GITHUB_RECEIPTS.json](reference/GITHUB_RECEIPTS.json)；旧协议和已保存系数均保留，当前实验不再拟合 sklearn。

每个样本的 log-sum-exp 是凸函数，二阶型为分类协方差的拉回。L2 给整个参数空间 \(\nabla^2F\succeq\lambda I\)。因此 F 强凸且强制趋于无穷，存在唯一全局极小值，即使 \(\Phi\) 不满列秩也成立。这是加入先验后的唯一最优解，不是从数据唯一恢复历史权重的结论。

对任意 a，\(B+a\mathbf1^T\) 只给每条样本所有 logits 增加共同标量，概率不变。令 \(\bar B_j=V^{-1}\sum_v B_{jv}\)，则

\[
\|B\|_F^2=\|B-\bar B\mathbf1^T\|_F^2+V\|\bar B\|_2^2.
\]

唯一最优 B 必须逐 gate 在类别维度中心化。代码从零开始，并在每个候选步后减去行均值。它没有增加一个额外的不受罚截距；由于 gate 行和为 1，常量类别偏置仍可由共同 gate 系数表示，但需要支付对应 L2 成本。

## 3. 梯度、Hessian 与向量积

记 \(q_i=\operatorname{softmax}(\phi_iB)\)、\(S_i=\operatorname{diag}(q_i)-q_iq_i^T\)，按 feature-major 顺序展开 B。则

\[
\nabla F=\frac1W\sum_iw_i\phi_i^T(q_i-e_{y_i})+\lambda B,
\]

\[
\nabla^2F=\frac1W\sum_iw_i(\phi_i^T\phi_i)\otimes S_i+\lambda I.
\]

给定 D，令 \(u_i=\phi_iD\)。Hessian 向量积为

\[
\mathcal H_B[D]=\frac1W\sum_iw_i\phi_i^T
  \{q_i\odot[u_i-\langle q_i,u_i\rangle\mathbf1]\}+\lambda D.
\]

`core.py` 的全 Hessian 用矩阵乘法形成负项，再逐类别加对角块；HVP 用上式独立计算。`independent.py` 则逐样本用 Python 标量 softmax、`math.fsum` 和 Kronecker 外积构造参考。tiny 测试还用独立目标的中心有限差分核对梯度和 HVP，并用一维二分根核对一个二元最优解。两条实现都属于普通浮点计算，交叉吻合不能替代超越函数的区间证明。

真实梯度满足

\[
F(B)-F(B_*)\le\frac{\|\nabla F(B)\|_F^2}{2\lambda},\qquad
\|B-B_*\|_F\le\frac{\|\nabla F(B)\|_F}{\lambda}.
\]

结果中的 `numerical_*_proxy` 将数值梯度代入这些公式，明确标记不是严格区间证书。只报告二进制浮点梯度很小，不能把推导中的真实梯度误当成已完成有向舍入验证。

## 4. 确定性 Newton 与有限停止

每一步解 \(Hd=-g\)，从步长 1 开始，按 1/2 折半，检查 Armijo 条件，c=1e-4。原理上，\(\|\phi_i\|_2\le1\)，而分类协方差的谱范数不超过 1/2，因此

\[
\lambda I\preceq H\preceq(\lambda+1/2)I.
\]

由光滑性，精确算术中任何
\(\alpha\le2(1-c)\lambda/(\lambda+1/2)\)
都足以满足 Armijo。对本次 W=1347、C=1，1/512 已满足这个充分条件，远未用尽协议允许的 31 个候选步长。实际程序使用浮点比较，仍保留失败出口，绝不在失败后修改容差重跑。

协议只允许最多 40 次更新，以 Frobenius 梯度范数不超过 1e-9 为成功停止。强凸性不等于“任何数据都在 40 步内达到容差”；是否达到由首次执行记录决定。每步显式调用一次 Cholesky、两次 `numpy.linalg.solve`。结果的 `factorizations` 计数对应显式 Cholesky 次数；它不是 LAPACK 内部全部分解次数或硬件操作计数。

## 5. 哪些统计可以分片

一个 worker 在共同 B 上发送原始 \(W_s,L_s,G_s,H_s\) 或 \(W_s,L_s,G_s,H_s[D]\)。协调端求和后统一除以 \(W=\sum_sW_s\)，并加一次全局 L2 项。不同分片大小下直接平均局部平均梯度或损失通常错误；本次 tiny 测试含不同权重和不同分片长度的反例。

这些统计依赖当前 B。下一步需要重新计算概率和曲率；只凭一次初始 Gram 矩阵不能一般地替代所有后续 logistic 目标。标签线性项 \(\sum_iw_i\phi_i^Te_{y_i}\) 可缓存，但当前参考实现保留原始行并每轮直接重算，不把尚未实现的缓存优化写成已有收益。

消息绑定完整数据身份、原始样本 ID、分片编号、协议、当前 B 的实际字节、统计模式和 HVP 方向。协调端验证精确覆盖及原始 W。输入和输出确实编码成 JSON 头加 F64LE 数组，并保存原始消息字节。hash 是消息一致性标识，不证明不受信任 worker 真的做过计算；本次只是同一进程内的两个逻辑 worker，也没有隐私或对抗性证明。

## 6. 成本与扩展边界

令 M=KV。本实现构造完整 Hessian 的主要代价为 O(NM²)，保存 Hessian 需 O(M²)，协调端直接解需要 O(M³)。HVP 接口每次只需 O(NKV) 工作和 O(KV) 返回，但当前 Newton 使用完整 Hessian；Newton-CG 等大规模方法没有在本次偷偷替换或宣称完成。

K=8、V=10 时 M=80：一个 worker 的全 Hessian 回复包含 2+80+6400 个 F64，数值部分恰为 51,856 bytes；HVP 回复为 2+80+80 个 F64，恰为 1,296 bytes。普通参数请求 640 bytes，HVP 参数加方向 1,280 bytes，均还须加实际身份/ID 头。每次 loss-only 回复数值部分 16 bytes。首次分发还包含各自完整 gate 行、标签、权重和 ID。

日志分别记录实际序列化请求/回复、一次性输入、数值 payload、计算/序列化时间和文件大小。它们是实打实产生的进程内字节，不是 TCP/TLS/MCP 网络流量。两个逻辑 worker 顺序执行；这个实验不能证明多机吞吐或去中心化加速。80 维 Hessian 的可行性也不能推广到现代 LLM 的全部权重。

端到端科学窗口包括输入校验、两条预先声明的求解路径、消息落盘、模型保存读回、独立核验及旧系数比较；云端包装另计进程启动、派发和回收。旧 PFT 的有理/区间合同与本次普通浮点合同不同，不能用其历史 9.98 秒与某个 fit-only 数值直接计算公平速度比。

## 7. 与解析热场和 FBSDE 的关系

对连续 Gaussian heat gates p(t,x)，令 \(h=\sum_jh_j>0\)、\(b_0=\sigma^2\nabla\log h\)，中心化 logits 场 \(\ell_B=p^TB\) 仍满足

\[
(\partial_t+\tfrac{\sigma^2}2\Delta+b_0\cdot\nabla)\ell_B=0.
\]

softmax 后的概率 q 不再自动满足这条线性商 PDE。一个明确的兼容选择是把后向值定义为 logits，另用 q=softmax(Y) 部署概率。设前向耦合矩阵为 A，取

\[
dX=A\operatorname{softmax}(Y)dt+\sigma dW,\qquad
dY=(Z/\sigma)(A\operatorname{softmax}(Y)-b_0)dt+ZdW,
\]
\[
Y_T=\ell_B(T,X_T),\qquad Y=\ell_B(t,X),\quad Z=\sigma D_x\ell_B.
\]

Itô 公式直接核对这组显式关系。这里后向值的语义和前向耦合已被明确改变；不是把旧概率值的方程原封不动继承过来。若坚持 Y=q，则第 i 个后向漂移还必须包含

\[
\frac12\left(\frac{\|Z_i\|^2}{Y_i}-Y_i\sum_j\frac{\|Z_j\|^2}{Y_j}\right),
\]

它来自 softmax 的二阶 Itô 项，不能遗漏。以上是连续理想热核的数学关系；本次 digits 实验使用旧 Q24 gate 表，既没有重算理想 Gaussian gates，也没有模拟 FBSDE 轨迹，不能把量化表上的质量指标当作连续 PDE 误差证明。

如果已知的是完整且严格正的输出分布 q，而不是一个标签，那么中心化 log-probability \(r_v=\log q_v-V^{-1}\sum_u\log q_u\) 恰好等于中心化 logits。已知固定特征时，精确观测于是给出线性方程 \(\Phi B=r\)，仍需检查可达性、秩和条件数。一个实际类别标签不能提供这整个向量，one-hot 的 log 零值也不能充当有限 logits。本目录对标签使用正则交叉熵和 Newton 迭代，不能把这次训练说成仅凭首尾字符串直接求出任意模型全部权重。

## 8. 证据入口

预先目标和门限：[PROTOCOL.json](PROTOCOL.json)。冻结源码及输入：[FROZEN_MANIFEST.json](FROZEN_MANIFEST.json)。11 项首次 tiny 核验：[tiny_test_receipt.json](tiny_test_receipt.json)。源码/输入/单线程预检：[preflight_receipt.json](preflight_receipt.json)。独立一次云任务入口及收集约定：[CLOUD_BUNDLE.json](CLOUD_BUNDLE.json)。这些文件在 digits 首跑前准备，任何后续结果均另记，不重写旧 PFT 或 sklearn 科学原件。
