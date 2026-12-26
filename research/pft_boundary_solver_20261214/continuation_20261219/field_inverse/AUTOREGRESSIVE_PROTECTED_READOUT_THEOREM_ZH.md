# 完整序列与保护约束的输出头定理

## 条件与构造

固定 backbone、输入 embedding 和未绑定、无 bias 的输出头 W₀∈R^{V×d}。解码为确定性 greedy，目标 y₁,…,y_T 仅在最后一步为 EOS。令 H 的第 t 行是给定 prefix x‖y₁…y_{t−1} 的隐藏向量；P 堆叠 M 个固定保护 prefix 的隐藏向量。S 为目标中不同 token 的集合，k=|S|；只修改 S 对应的 head 行，转置增量记为 U∈R^{d×k}。

对 Z=HW₀ᵀ 与 γ>0，取 a_t=max_v Z_{tv}+γ−Z_{t,y_t}，并令 C_{t,s}=a_t 当 s=y_t，否则为零。联合条件为 HU=C、PU=0。令 A=[H;P]、B=[C;0]。A 满行秩时，
\[
U_\star=A^\top(AA^\top)^{-1}B
\]
唯一最小化 AU=B 下的 ½‖U‖²_F。证明：任一可行 U=U★+N 满足 AN=0，且〈U★,N〉=tr(Bᵀ(AAᵀ)⁻¹AN)=0，所以能量按正交和分解。

该条件确保完整实际序列：第一步目标 logit 升到父全词表最大值加 γ，其余 token 保持；实际生成 y₁。归纳地，已正确生成的前缀恰是 H 下一行对应的 prefix，因此下一步目标同样胜出，直到实际生成 EOS。PU=0 保持保护上的所有可写 logits，其余 head 行不变，故完整保护 logits 保持。输入 embedding 绑定、backbone 改变或解码语义不同不能直接套用此证明。

## 可行性及识别边界

满行秩是充分条件，要求 T+M≤d；它不是特定右端的必要条件。令 Π 为 ker(P) 上的正交投影，K=HΠHᵀ。一般可行性恰为 K K† C=C，即 C 的每一列属于 range(HΠ)。可行时唯一最小范数解为 ΠHᵀK†C。只有 C 满 T 行秩时，才可将可行性化为 rank(HΠ)=T；长序列可能 k<T，不能错误地使用这个等价式。伪逆在此仅描述数学条件，当前预注册执行方案没有引入伪逆后备分支。

其他可行解仍可加任意 AN=0 的 N；唯一性来自能量选择准则。已知 input/output 不会自动给出 H、P、父 head 或历史权重。固定若干 prefix 的输出构造也没有证明未见输入的语义泛化。

## 有限精度与保护分布

若实际目标 logits 与理想构造逐坐标误差≤η，则真实目标 margin≥γ−2η。若实际保护父／候选完整 logits 满足 ‖z′−z‖∞≤ε，则每个固定 label 的 |ΔNLL|≤2ε：两 log-sum-exp 的差≤ε，label logit 变化再贡献≤ε。父 winner margin>2ε 时 top-1 也保持；缺少该前提时应直接验收实际 argmax。

还可严格控制两个方向的概率 KL。令 p=softmax(z)、q=softmax(z′)、δ=z′−z、ψ(t)=log E_p exp(tδ)。有 ψ″(t)=Var_{p_t}(δ)≤ε²，因为 δ 取值区间长度至多2ε。因此
\[
D_{\mathrm{KL}}(p\|q)=\psi(1)-\psi(0)-\psi'(0)
=\int_0^1(1-t)\psi''(t)\,dt\le\varepsilon^2/2.
\]
交换 p,q 并使用 −δ，同样得到 D_KL(q‖p)≤ε²/2。对 ε=10⁻⁵，数学上逐 label |ΔNLL|≤2×10⁻⁵、双向 KL≤5×10⁻¹¹。这是以完整漂移条件为前提的实数结论；极小浮点 KL 会受消去影响，不能据此预填实际 KL。该推导不改变已注册门限，也不推及未检查上下文。

## 参数列分块与真实成本

若 A=[A₁ … A_p]、Q=diag(Q₁,…,Q_p)且各块正定，最小度量能量的可行解可写为
\[
K=\sum_j A_jQ_j^{-1}A_j^\top,\quad
\Lambda=K^\dagger B,\quad U_j=Q_j^{-1}A_j^\top\Lambda.
\]
这给出 Hepta Neuron 按参数列分工的小核聚合。若按数据行划分，AAᵀ含跨行块乘积，不能简单把局部行 Gram 相加。所有者需要绑定同一父状态、H/P/C、度量、行序及块覆盖。小核仍是数据／表示的函数，不自动提供隐私。

当前两 token＋16保护为 m=18、k=2：F64对称核上三角171数=1368 B，dual36数=288 B；一个本地协调 owner 与一个远端 owner，单次核回传＋dual下发有效载荷为1656 B。它不含特征、协议、排队、网络封装或参数收集。d=128等分时，远端18×64的 A_j 为9216 B（若传原F32再提升则4608 B）；两个head行的整份F32更新为1024 B。

核构造、求解、形成增量分别约为 O(m²d)、O(m³)、O(mdk)，还须产生隐藏表示和进行 O(TdV) 的目标完整词表读出。原两 token 的“F64参考读出＋Gram＋solve”实测约0.013秒；不能仅凭小核就预测跨机器加速。必须用同目标、同保持门比较完整 wall、总CPU、特征／导数、部署、排队、失败与通信。缓存求解成本和首次完整成本分开。

HIA 可承担张量布局、来源与能力约束、块所有权、验收、更新事务和回滚；浮点核需要自己的实际资格。目前已审直接HIA路径与HeptaTorch浮点候选资格不同，本定理不表示已完成HIA原生分布式训练。

## 来源与范围

保护零空间已有发表模型编辑研究，本文不将该思想据为新发明。参见 [AlphaEdit，ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html)。当前真实两 token 结果与保护影响固定于 [cdfd3bf8b612](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/cdfd3bf8b61291d815c364e7afb3e65f24a02c59/research/pft_boundary_solver_20261214/continuation_20261219/two_token_boundary/actual_v1)。新增18行保护方案预注册于 [ccb1837bb6ee](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ccb1837bb6ee4c7f5d25e8b967fd10d3d9db98ac/research/pft_boundary_solver_20261214/continuation_20261219/two_token_protected_boundary/PROPOSED_PROTOCOL.json)。

本文件新增条件推导和通信尺寸分析，没有运行新真实候选、修改原结果或改变任何预注册门。
