# 在线追加输出边界：保持旧条件的最小能量参数场更新

## 1. 问题与固定对象

本节把一次联合边界求解扩展为在线加入新轨迹条件。固定父输出头、backbone、隐藏表示版本、可写参数坐标以及正定度量 \(Q\in\mathbb R^{d\times d}\)。输出头转置增量 \(U\in\mathbb R^{d\times k}\) 的能量为
\[
\mathcal E(U)=\tfrac12\operatorname{tr}(U^\top Q U).
\]
已有目标与保护条件共同写成 \(AU=B\)，其中 \(A\in\mathbb R^{m\times d}\) 满行秩，\(B\in\mathbb R^{m\times k}\)。保护行对应 \(B\) 的零行；目标行可采用完整自回归边界中的跨可写 token 零干扰构造。令
\[
K=AQ^{-1}A^\top,\qquad U_0=Q^{-1}A^\top K^{-1}B.
\]
现在增加一条条件 \(aU=b\)，\(a\in\mathbb R^{1\times d}\)、\(b\in\mathbb R^{1\times k}\)。

这里的输入、终点和保护面板共同指定观测；\(Q\) 与父模型指定选择准则。算法求解这一明确定义的逆问题。可写空间之外的历史参数仍不能由这些观测唯一识别。

## 2. 单行增量定理

定义
\[
g=AQ^{-1}a^\top,\quad h=aQ^{-1}a^\top,\quad
\nu=K^{-1}g,\quad
q=Q^{-1}(a^\top-A^\top\nu),\quad
s=h-g^\top\nu,\quad e=b-aU_0.
\]

则 \(Aq=0\)，且
\[
s=aq=q^\top Qq\ge0.
\]

**若 \(s>0\)，增加新行后的唯一最小能量解为**
\[
\boxed{U_1=U_0+q\,e/s.}
\]
它保持全部旧条件并达到新条件：
\[
AU_1=B,\qquad aU_1=b.
\]
新增能量有精确表达式：
\[
\boxed{\mathcal E(U_1)-\mathcal E(U_0)
      =\frac{\|e\|_2^2}{2s}.}
\]

**证明。** 由 \(K\nu=g\) 得 \(Aq=0\)。展开 \(q^\top Qq\) 并使用 \(K\nu=g\)，得到 \(q^\top Qq=h-g^\top K^{-1}g=aq=s\)。因此给出的 \(U_1\) 可行。

对任意保持旧条件的变化 \(V\)，有 \(AV=0\)，而 \(QU_0=A^\top K^{-1}B\)，故 \(\operatorname{tr}(U_0^\top QV)=0\)。若同时要求 \(aV=e\)，令 \(V=qe/s+R\)，则 \(AR=0\)、\(aR=0\)。又因 \(q^\top QR=(a-\nu^\top A)R=0\)，
\[
\mathcal E(U_0+V)
=\mathcal E(U_0)+\frac{\|e\|_2^2}{2s}
+\tfrac12\operatorname{tr}(R^\top QR).
\]
正定性使最后一项只在 \(R=0\) 时为零，因此解唯一。证毕。

**若 \(s=0\)，则 \(q=0\)，新行属于已有行空间。** 此时 \(a=\nu^\top A\)，所有旧可行解在新行上的输出都固定为 \(\nu^\top B=aU_0\)。因此：

- \(e=0\)：新条件冗余，最小能量解保持 \(U_0\)。
- \(e\ne0\)：新旧条件在当前固定可写空间内不相容。

这两个分支区分“无需更新”和“当前空间无法同时满足”，不通过丢弃旧保护行消除冲突。

## 3. 可扩展计算与秩容量

若缓存 \(K=LL^\top\) 的 Cholesky 分解，计算 \(\nu\) 使用两次三角求解；新 Gram 为
\[
K_+=\begin{pmatrix}K&g\\g^\top&h\end{pmatrix}.
\]
令 \(w=L^{-1}g\)，则 \(s=h-w^\top w\)，且在精确算术下
\[
L_+=\begin{pmatrix}L&0\\w^\top&\sqrt{s}\end{pmatrix}.
\]
因此协调端可用 \(O(m^2)\) 工作追加一行，避免每次重新进行 \(O(m^3)\) 的全分解。这个成本以原 \(L\)、旧参数动作和相同度量已经可用为前提；产生新隐藏向量、构造 \(g,h,e\)、实际模型前向与通信仍须计入。

公式也给出在线学习的容量与稳定性边界：

- 每条 \(s>0\) 的新条件使行秩增加一；当前 \(d\) 维可写空间最多容纳 \(d\) 条独立等式。已有保护条件占用同一行空间容量。
- 当 \(s\) 接近零而 \(e\) 不同时接近零时，新增能量 \(\|e\|^2/(2s)\) 变大。小型协调核不自动意味着小幅、稳定的参数改动。
- 对实 Hilbert 空间上的连续权重场，设度量算子 \(Q\) 有界、自伴，且存在 \(0<q_-\le q_+<\infty\) 使 \(q_-I\le Q\le q_+I\)，观测为有限个有界线性泛函，则以上推导可用 Riesz 表示逐项替换矩阵列而保持成立。若改用无界算子，必须另行规定完整的二次型定义域；缺少这些条件或改变观测拓扑时，不能直接继承此结论。

这里的秩结论针对这些等式，不是所有 greedy 不等式问题的容量上界。冗余边界也可以在不增加秩的情况下被同时满足。

## 4. Hepta Neuron 参数块协作

设参数列分属 \(p\) 个 owner，\(A=[A_1,\ldots,A_p]\)、\(a=[a_1,\ldots,a_p]\)，且 \(Q=\operatorname{diag}(Q_1,\ldots,Q_p)\)。各 owner 已持有自己的旧增量 \(U_{0,j}\)、观测块及度量。新条件到达后，owner \(j\) 计算
\[
g_j=A_jQ_j^{-1}a_j^\top,\qquad
h_j=a_jQ_j^{-1}a_j^\top,\qquad z_j=a_jU_{0,j}.
\]
协调端只需求和
\[
g=\sum_jg_j,\quad h=\sum_jh_j,\quad
e=b-\sum_jz_j,
\]
用旧 \(L\) 求解 \(\nu\)，并在验收 \(s>0\) 后下发 \(\nu\) 与 \(\rho=e/s\)。每个 owner 本地形成
\[
q_j=Q_j^{-1}(a_j^\top-A_j^\top\nu),\qquad
U_{1,j}=U_{0,j}+q_j\rho.
\]
这些块共同实现第2节同一个全局最小能量解；它们不是各自独立编辑后再平均。

假设协调端本身拥有一个参数块，并向其余 \(p-1\) 个 owner 逐一收发 F64 数值，则每个远端 owner 上传 \(m+1+k\) 个数、下载 \(m+k\) 个数，应用层数值净载荷为
\[
8(2m+2k+1)(p-1)\ {\rm bytes}.
\]
例如旧条件 \(m=18\)、可写 token 数 \(k=2\) 时，每个远端 owner 是 **328 字节**。这是追加一行时的数值字段尺寸；它不包含新 \(a_j\) 的生产或分发、初始状态同步、参数安装、身份与协议头、序列化、网络往返、错误处理及隐私机制。若协调端不拥有本地参数块，远端 owner 数是 \(p\)，不能写成 \(p-1\)。

当 \(Q_j\) 为对角矩阵时，局部主要工作约为 \(O(md_j+kd_j)\)；稠密度量还需计其本地求解成本。这是参数列分块。按数据行划分样本并不能直接套用上述可加 Gram 公式。

## 5. 接入实际在线训练时的执行条件

固定参考 \(W_0\) 下的累计理想解应保存为 \(U_t\)。每次候选安装从该参考重新形成 \(\operatorname{RN32}(\operatorname{RN64}(W_0+U_t))\)，同时记录有效动作；不能把反复加入已舍入增量的浮点状态当作上述精确递推。实际 full-vocabulary 保护、greedy 路径、状态身份和恢复检查仍在每次候选上执行。

若 backbone、embedding、normalizer、可写坐标或 \(Q\) 改变，已有 \(A,B,K,L\) 的版本必须重新建立。对于新增可写 token 列，可把旧 \(B,U\) 补零到共同的列集合，再应用同一个定理；这些零值意味着新列也必须保持旧边界，不能省略旧 prefix 的交叉条件。多条新行可顺序追加，但各步的准入和总实际成本都应记录。

Hepta Neuron 可以在这个结构中承担参数块所有者、局部观测与数值汇总、版本协商和候选安装。相同来源、相同父状态和全局条件是协作成立的前提。一个 owner 的响应缺失时，没有形成上述全局和，不能把已收到的部分和当成完整更新。该代数结构不自行提供抗恶意节点或数据隐私。

HIA 可承载版本检查、报文处理、状态机与经资格化的数值核。当前 direct HIA 与 HeptaTorch 的 F64 候选具有不同资格；需要实际绑定可用浮点运算、三角求解和安装前向之后，才能将这条执行路径称为 HIA 原生。语言选择不改变 \(s=0\) 的可行性结论。

## 6. 与已有理论、实测及文献的关系

这是加权最小范数与 Schur 补的在线展开，不作为新的普适逆问题定理或“免训练”结论。广义逆基础可参见 [Ben-Israel 与 Greville，Generalized Inverses，2003](https://link.springer.com/book/10.1007/b97366)；保护零空间模型编辑已有发表研究，如 [AlphaEdit，ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html)。

完整自回归目标及保护条件的共同定义见 [AUTOREGRESSIVE_PROTECTED_READOUT_THEOREM_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d961fdb96e262318530607b87b567946a347d460/research/pft_boundary_solver_20261214/continuation_20261219/field_inverse/AUTOREGRESSIVE_PROTECTED_READOUT_THEOREM_ZH.md)。18 行真实保护方案的运行源码在实际执行前已固定于 [fcf60065d9c9](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fcf60065d9c931c8482c90c3bc28c62d630b9237/research/pft_boundary_solver_20261214/continuation_20261219/two_token_protected_boundary)。

本文件给出推导及部署条件，没有执行新的模型候选、在线追加序列或物理参数分块任务。真实18行联合解的成功属于其一次批量协议；本节的在线增量与328字节字段尺寸仍需分别实施和实测，不能继承该批量实验的执行资格。

