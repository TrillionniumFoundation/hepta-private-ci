# 共同对偶变量与分块 Gramian：Hepta Cell 的边界构造条件

## 结论

在明确的线性端点或冻结特征编辑问题中，各 Cell 可以只持有自己的参数块，通过汇总低维 Gramian 和共享同一个对偶变量，精确构造全局最小加权范数编辑。这个分解不要求把全部参数广播给所有节点。它需要共同端点、共同快照、已知局部作用矩阵和明确的保护约束。

下文给出完整有限维证明、连续深度线性边界问题的对应，以及 greedy token 约束的适用范围。没有运行新的图、模型或数值实验。本文不声称算法本身新颖；目的是给 PFT、FBSDE、Hepta Cell 和 HIA 一个可以按接口及成本检查的具体连接。

## 1. 分块端点与最小能量构造

把允许编辑的坐标分为 p 个互不重叠的块 v_i∈R^{d_i}。给定已知矩阵 C_i∈R^{m×d_i} 和对称正定局部度量 M_i，要求

\[
\sum_{i=1}^{p}C_i v_i=b,\qquad
\min_v\frac12\sum_{i=1}^{p}v_i^\top M_i v_i.
\]

记 C=(C_1,\ldots,C_p)、M=diag(M_1,\ldots,M_p)，并定义

\[
S_i=C_iM_i^{-1}C_i^\top,\qquad S=\sum_i S_i=CM^{-1}C^\top.
\]

不预设 C 满行秩。因为

\[
a^\top Sa=\|M^{-1/2}C^\top a\|_2^2,
\]

有 ker S=ker C^\top，故 range S=range C。端点可行当且仅当 b∈range S。

### 定理 1：共同对偶变量给出唯一最小能量编辑

在端点可行时，令 λ=S^\dagger b，并设

\[
v_i^*=M_i^{-1}C_i^\top\lambda.
\]

则这些局部块拼接后满足端点，且是唯一的最小能量编辑。最小目标值为 b^\top S^\dagger b/2。

**证明。** Sλ=b，所以 Cv*=b。任意另一个可行解为 v*+w，其中 Cw=0。于是

\[
(v^*)^\top Mw=\lambda^\top Cw=0,
\]

\[
\|v^*+w\|_M^2=\|v^*\|_M^2+\|w\|_M^2.
\]

M 正定，除 w=0 外第二项严格为正。另有

\[
\|v^*\|_M^2=\lambda^\top S\lambda=b^\top S^\dagger b.
\]

因此唯一性和最小值成立。若选择另一 λ+η、η∈ker S，则 C^\topη=0，生成的 v* 不变；对偶变量的非唯一不影响最小范数原变量。证毕。

该结果选择一个满足端点的参数增量，没有识别生成旧输入输出的历史权重。若 b 不在 range S 中，直接使用 S^\dagger b 得到的是投影端点 SS^\dagger b，仍须检查原始残差 b−SS^\dagger b，不能标记为完整端点成功。

### 为什么各 Cell 独立解完整目标再相加会失败

取两个标量块，C_1=C_2=M_1=M_2=1、b=1。每个 Cell 若都独立解决 v_i=1，拼接后得到 v_1+v_2=2。共享 S=2、λ=1/2 才给出 v_1=v_2=1/2。

所以“各自满足同一目标”不等于“组合后满足全局目标”。共同对偶变量或等价的全局一致性条件是必要的协议内容。多个节点重复求一个局部完整目标并不会自动产生去中心化训练。

## 2. 保护约束可以成为同一端点系统的一部分

若保护条件也是精确线性的，例如 Gv=0，可令

\[
\widetilde C=\begin{pmatrix}C\\G\end{pmatrix},\qquad
\widetilde b=\begin{pmatrix}b\\0\end{pmatrix},
\]

并对增广系统应用定理 1。必须再次检查 \widetilde b∈range \widetilde C；增加保护条件可能令原可行编辑不可行。

若允许的范数预算为 R≥0，则增广问题在该预算内可行，当且仅当增广端点可行且

\[
\widetilde b^\top
(\widetilde C M^{-1}\widetilde C^\top)^\dagger
\widetilde b\le R^2.
\]

这给出了精确线性模型中的预算判据。它不会自动成立于把原非线性网络只作一阶展开的情形；后者还需要余项、实际存储误差和原模型复核。

## 3. 只编辑独立输出头时，哪些约束是精确的

设 backbone 和输入 token 序列固定，隐藏特征为 h(x)∈R^d，logits 为

\[
\ell(x)=Wh(x).
\]

允许编辑部分输出行，且输出参数与输入 embedding 或 backbone **没有共享存储或参数绑定**。则

\[
\ell'(x)-\ell(x)=\Delta W\,h(x)
\]

在实数数学模型中是精确线性关系，不是对这些输出头坐标的一阶近似。若存在 tied embeddings、编辑影响特征、量化状态改变或其他参数联动，需要另外建模，不能直接沿用此式。

在保护前缀 x_j 上要求编辑行的 \Delta W h(x_j)=0，而未编辑行保持原字节，则该前缀的整个理想 logit 向量不变。实际浮点载入、矩阵乘法和存储仍须验证；“理想相等”不自动推出逐位相同。

### 固定 greedy 路径的充分条件

对指定目标 token 序列 y_1,\ldots,y_T，在每个固定 teacher-forced 前缀 x,y_{<t} 上计算 h_t。若所有竞争 token a≠y_t 都满足

\[
\ell'_{y_t}(h_t)-\ell'_a(h_t)\ge\gamma_t>0,
\]

还必须满足完整的解码前提：长度预算至少为 T；实际执行成功完成这 T 次决策；任意 t<T 不因 EOS、停止字符串、自定义停止规则、资源耗尽或取消而提前终止；实际 cache 与输入构造对应同一声明特征。每步使用建立上述间隔时的确定性 argmax 规则。若启用 logit processor 或 token mask，必须核实它们在这些前缀上的允许 token 集合与实际选择分数；原始 logits 的间隔不能直接代替处理后的分数条件，后者也未必仍是这些线性不等式。

在这些前提下，若实际实现误差不足以吃掉间隔，则从同一初始前缀出发的前 T 个 greedy token 依次为指定序列。要让完整最终输出恰为该序列，还须声明并满足第 T 步的终止条件，例如目标末端 EOS 或精确的长度终止。

**证明。** 第一步的严格间隔使 greedy 选择 y_1。假设前 t−1 个选择与目标相同，且执行尚未终止，则当前输入就是用于构造 h_t 的前缀；冻结 backbone 与已核实的输入/cache 语义给出相同特征。第 t 步的严格间隔使实际选择规则选出 y_t。预算和停止前提允许这一步实际发生，归纳覆盖全部 T 步；指定的末端终止条件进一步给出完整输出。若目标含 EOS，应检查其所在步的间隔及终止语义，不能在目标序列中间已终止后继续使用归纳。该论证限于声明的确定性 greedy 规则，不涵盖随机采样的必然结果。只有 teacher-forced 间隔、但 max_new_tokens<T 的情形不满足本命题。

当仅编辑 K 行输出时：

- 在 y_t 属于编辑行集合时，未编辑竞争行的最大 logit 可一次扫描获得，形成一条对该目标行的下界；其余编辑行仍各自形成线性差约束。
- 在 y_t 不属于编辑行集合时，未编辑行之间原有排序必须先满足要求；每个被编辑竞争行分别受到上界约束。
- 原最大值扫描、完整 vocab logits、特征提取及后续原生复核都要计入成本。不能只报告小型约束系统的求解时间。

所以固定输出头的 greedy 目标通常是一个带保护等式的凸二次规划：

\[
\min_v \tfrac12v^\top Mv,\qquad Cv\ge b,\quad Gv=0.
\]

若可行，正定 M 给出唯一最小范数原变量。不能把第一节的等式伪逆公式直接当成这些不等式的解。

### 消去精确线性保护

定义

\[
P=M^{-1}-M^{-1}G^\top(GM^{-1}G^\top)^\dagger GM^{-1}.
\]

令 H=GM^{-1/2}。则

\[
P=M^{-1/2}\left[I-H^\top(HH^\top)^\dagger H\right]M^{-1/2},
\]

中间矩阵是到 ker H 的欧氏正交投影。因此 P 半正定且 GP=0。对任意给定 λ≥0，在 Gv=0 上最小化

\[
\tfrac12v^\top Mv+\lambda^\top(b-Cv)
\]

的唯一解为 v=P C^\topλ，得到对偶目标

\[
\max_{\lambda\ge0}\ 
b^\top\lambda-\tfrac12\lambda^\top C P C^\top\lambda.
\]

可行的有限维凸二次规划在这里具有最优原变量和相应 KKT 乘子；原约束、对偶非负和互补松弛必须共同核对。P 的形成一般耦合不同参数块，不应在没有进一步结构证明时，把它误写成每个 Cell 完全独立的局部投影。使用增广等式或处理共同乘子可以保持这种耦合显式可见。

这些保护保证只覆盖声明的有限前缀。它们不是独立持出表现、长序列任务收益或整个输入分布上不退化的证明。

## 4. 汇总 Gramian 的误差怎样传回端点

先考虑 S 对称正定，λ_min(S)≥α>0。若各块汇总和传输后得到对称 \widehat S=S+E，且 ||E||_2≤η<α，则 \widehat S 仍可逆，并有 ||\widehat S^{-1}||_2≤1/(α−η)。

取 \widehat λ=\widehat S^{-1}b，并仍使用真实的局部 C_i、M_i 构造

\[
\widehat v_i=M_i^{-1}C_i^\top\widehat\lambda.
\]

原始端点残差为

\[
r=C\widehat v-b
=S\widehat\lambda-\widehat S\widehat\lambda
=-E\widehat\lambda,
\]

从而

\[
\|r\|_2\le\frac{\eta}{\alpha-\eta}\|b\|_2.
\]

由于 \widehat v−v*=M^{-1}C^\top(\widehat λ−λ) 且 S(\widehat λ−λ)=r，

\[
\|\widehat v-v^*\|_M^2=r^\top S^{-1}r
\le \frac{\|r\|_2^2}{\alpha},
\]

\[
\|\widehat v-v^*\|_M
\le\frac{\eta}{\sqrt\alpha(\alpha-\eta)}\|b\|_2.
\]

该结论要求正的谱下界。奇异 S 下，不能简单令 α=0 或把伪逆误差视为同一结论；需要固定秩、非零谱间隙、像空间及目标一致性等额外条件。

对非精确线性求解，设保存的对偶向量为 \(\widetilde\lambda\)，其相对于同一 \(\widehat S\) 和 b 的求解残差为

\[
s=\widehat S\widetilde\lambda-b.
\]

仍用真实局部矩阵构造 \(\widetilde v=M^{-1}C^\top\widetilde\lambda\)。于是

\[
r=C\widetilde v-b=s-E\widetilde\lambda,\qquad
\|\widetilde\lambda\|_2\le
\frac{\|b\|_2+\|s\|_2}{\alpha-\eta},
\]

\[
\|r\|_2\le\frac{\alpha\|s\|_2+\eta\|b\|_2}{\alpha-\eta},
\qquad
\|\widetilde v-v^*\|_M\le\frac{\|r\|_2}{\sqrt\alpha}.
\]

第一式由 \(S=\widehat S-E\) 直接得到，第二个界使用 \(\widehat S^{-1}\) 的范数；参数误差仍由 \(r^\top S^{-1}r\) 的恒等式控制。求解残差本身也须按声明的数值精度可靠核验，不能把求解器返回的成功标志当作 s=0。

若实际写入另增加 \(e_v\)，则实际端点残差变成 \(r+Ce_v\)，参数距离再增加至多 \(\|e_v\|_M\)。局部算子或 b 也有误差时，必须另外加入相应项。只有 Gramian 传输误差 η 的界，不覆盖它们。用于得到 α、η 的特征、矩阵计算、范数界及审核同样有成本。

## 5. 连续深度边界问题中的同一结构

给定已知、确定性的线性化动力学

\[
\dot{\delta h}(t)=A(t)\delta h(t)+B(t)u(t),\qquad
\delta h(0)=0,\qquad C\delta h(T)=r.
\]

取正定 M(t)，设系数具有使状态转移矩阵 Φ(T,t)、相关积分和加权 L² 控制空间良好定义的有界性、可测性与统一正定条件。目标为最小化

\[
\tfrac12\int_0^T u(t)^\top M(t)u(t)\,dt.
\]

定义 K(t)=CΦ(T,t)B(t) 及

\[
\mathcal G=\int_0^T K(t)M(t)^{-1}K(t)^\top\,dt.
\]

若 r∈range \mathcal G，则

\[
\lambda=\mathcal G^\dagger r,\qquad
u^*(t)=M(t)^{-1}K(t)^\top\lambda
\]

是唯一的最小能量控制（按几乎处处等价理解）。

**证明。** 从变分常数公式得到 Cδh(T)=∫K(t)u(t)dt。对加权 L² 空间的线性算子 L:u↦∫Ku，其伴随是 L^*λ=M^{-1}K^\topλ，且 LL^*=\mathcal G。输出空间有限维；ker \mathcal G=ker L^*，所以 range \mathcal G=range L。可行时，Lu*=r。任一其他可行 u=u*+w 满足 Lw=0，故在加权内积中 ⟨u*,w⟩=λ^\top Lw=0，能量按平方和分解，得唯一性和最小值 r^\top \mathcal G^\dagger r/2。证毕。

定义

\[
p(t)=\Phi(T,t)^\top C^\top\lambda.
\]

则

\[
-\dot p(t)=A(t)^\top p(t),\qquad p(T)=C^\top\lambda,
\qquad u^*(t)=M(t)^{-1}B(t)^\top p(t).
\]

这形成明确的前向状态、后向伴随和端点约束。它是确定性的线性两点边界问题，可以看成零扩散情形下前后向系统的特例；没有由此自动求出一般随机 FBSDE 中未知的扩散、漂移、终端函数或整个非线性权重场。

这里 λ 由可达性和能量目标共同决定。仅提供一个最终输出并没有直接给出 p(T)。如果 A、B、Φ 本身来自当前神经网络的线性化，它们的获取与刷新可能涉及前向、伴随或其他导数计算。这些工作必须显式计入，不能在改名为边界求解后消失。

## 6. 分块控制与 Hepta Cell 的可执行协议

若各 Cell 分担互不重叠的控制坐标，B=(B_1,\ldots,B_p)、M=diag(M_1,\ldots,M_p)，则连续 Gramian 也满足 \mathcal G=∑\mathcal G_i。它对应第一节的同一共享对偶结构；各节点仍必须使用同一基准轨迹、状态转移和终端读出。

一个具体提交过程包括：

1. 固定共同 parent、允许编辑坐标、模型/特征版本、端点、保护集合、度量、范数预算和数值精度。
2. 各 Cell 提交本地 Gramian 或受约束求解所需的充分统计量，附来源与误差界；聚合时检查上下文和完整分片覆盖。
3. 对共同系统检查可达性、秩/谱条件、原始残差及预算，得到同一个对偶变量或已验证的共同最优状态。
4. 各 Cell 生成本地参数增量；实际参数写入后重新核对全局编辑和保护门。
5. 仅对同一 parent 原子提交完整增量。部分块写入、混合 parent 或未经验证的本地完整目标不能被视为最终模型。

对于等式系统，每个对称 S_i 有 m(m+1)/2 个标量，广播 λ 有 m 个标量；这给出了特定表示下的消息规模，而不是实际网络测量。局部矩阵形成、矩阵求解及验证仍有成本。m 很大时，Gramian 表示可能比传输参数更昂贵；不等式的活动约束搜索也可能多次交换信息。故 m≪d 是一个有利结构条件，不是普遍前提。

HIA 可以实现有界矩阵核、定点/区间消息、版本检查与参数写入；其有效性要通过相同问题和精度下的原生产物来衡量。语言和分布式调度都不会自动提供缺失的特征、可达性、保护信息或可信观测。

## 当前证据与下一实验的连接

本稿是理论与协议说明，尚无这一具体 Gramian 协议的物理多主机执行结果。它与已发布的两个条件相接：

- [端点与保护兼容性、分片输入一致性](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5b62ef98451d809948b9cb8844b3e9df99b565a4/research/pft_stable_transport_20261230_9712/boundary_and_cells_theory_v1)；
- [Pythia 实际环境与固定 token 输入预检](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/28004097f06c0914a2fc12a5ca17bb153a1dd967/research/pft_stable_transport_20261230_9712/pythia_colab_preflight_actual_v3)。

下一次输出头实验应分别记录特征提取、公开模型取得、构造、原生 greedy 复核、保护、存储误差和完整生命周期费用。已预检的 token 兼容不等于本协议已经运行，模型损失改善也不等于恢复了历史权重。
