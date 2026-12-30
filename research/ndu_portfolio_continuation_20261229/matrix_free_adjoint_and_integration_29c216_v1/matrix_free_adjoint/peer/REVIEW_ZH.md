# 有限 fuel、矩阵无关 NDU 伴随：独立纸面同行审阅

## 1. 原件、读取范围与最终结论

仓库：TrillionniumFoundation/hepta-private-ci。受审题名：《有限 reset fuel 的矩阵无关 NDU 伴随》。

| 版本 | 完整 Git blob | UTF-8 字节 | 本轮读取 |
|---|---|---:|---|
| 原稿 | eefbfa552def9aa039b59751413d20c30f7774d8 | 6774 | 第1—7节全文 |
| 第一次修订 | 344a51f9d1e69866d4925f92cc0740db983b2b2a | 7770 | 第1—7节全文 |
| 作者最终稿 | aa7acb2f35a74c48f6967e1b75e46d6db494c536 | 7864 | 第1—7节全文及两处最终差分 |

三份原件通过 GitHub 只读 blob GET 完整取得。第2—4节及第6—7节原稿到最终稿逐字相同；中间稿到最终稿自第2节起逐字相同。Git 身份来自固定 blob 请求；本轮没有独立重新计算 Git 或 SHA-256 摘要。字节数为返回全文的 UTF-8 元数据计数。

**最终结论：ADMIT_CONDITIONAL_PAPER_THEOREM_AND_ALGORITHM_ONLY。作者最终稿在声明的固定有限图、非负行、严格降 fuel Reset、固定非负初始权重和精确线性化条件下成立，剩余 must-fix 为空。**

两项修订均已闭合：

- MFA-B01：原第5节未给出避免 nN 向量工作的具体实现。最终稿明确稀疏增量、目标坐标集合、空块处理、分层索引，以及 dense oracle 的独立计费。
- MFA-B02：作者补出的空 Flow 边界需要显式 \(0\le\bar\kappa<1\)。独立核验确认这是实质条件：若无 Flow、K=0、只有一个 Stop，而允许 \(\bar\kappa=-1\)，原 C_K 会等于1/2，不能上界实际逆范数1。最终稿明确非负下界，并避免使用空 Flow 集上的最大值，已关闭此问题。

正步长、真实固定点映射 T、参数输出与 AD 空间的范围澄清也已经进入最终稿。以下是独立核验依据；不以作者修改或已有其他理论 peer 代替本轮推导。

工作区离线。本报告和三份原工具响应先保存在会话缓存，未写入本地；后续只按 root 明示授权 create_blob 并完整回读保全，不写 tree/commit/ref/PR。未执行矩阵、Neumann、VJP、梯度、有理检查器、模型、HIA、H 作业或本地命令。本文与 canonical saved-reader 的 COS-B01 审查分开，不转移任何准入状态。

## 2. 存在性及其准确范围

原稿假设已有同一固定图、固定策略、参数基点和精确值 V，且存在完整线性化

\[
dV=A\,dV+b[d\theta],\qquad
J=\nu^\top V,\quad \nu\ge0,\quad\mathbf1^\top\nu=1.
\]

本定理证明线性响应和伴随的唯一性；它没有单独构造非线性 Bellman 值，也不证明全策略或神经参数空间最优解存在。实际导数应用仍需上述线性化确实来自相应可微分支；硬动作切换处不能把选中分支的导数自动称为完整普通导数。

按 fuel 升序排列，Flow 只连同层、Reset 只连严格较低层，所以 A 块下三角。对角块中 Reset 与 Stop 行为零，Flow 行非负且行和不超过 \(\bar\kappa\)。因此

\[
\rho(A_{kk})\le\|A_{kk}\|_\infty\le\bar\kappa<1,\qquad
\rho(A)=\max_k\rho(A_{kk})<1.
\]

由此 \(R=(I-A)^{-1}=\sum_{m\ge0}A^m\) 存在且非负。完整 A 可含行和1的 Reset，不能直接把其无穷范数写为 \(\bar\kappa\)；最终稿正确保留了这个区别。

重复 child 必须合并到同一个真实坐标，否则会漏加导数。含负权时净行和不能代替绝对行和；该情形被最终稿明确排除。

## 3. 完整传播常数与 Reset 访问数

原文的吸收核论证正确：Reset 严格降 fuel，每条路径最多访问 K 个 Reset；从一次非 Reset 访问继续到下一次非 Reset 访问的概率至多 \(\bar\kappa\)，Stop 本身计一次访问后立即终止。因此非 Reset 访问期望至多 \(1/(1-\bar\kappa)\)。

为了独立核对 Stop 及初始访问是否漏算，可给出一个不依赖概率路径叙述的有限代数证明。令 k(i) 为节点 i 的 fuel，

\[
c=\frac1{1-\bar\kappa},\qquad
f_i=k(i)+c,\qquad g_i=k(i).
\]

逐行有：

- Flow 行总质量 \(a_i\le\bar\kappa\)，全部 child 同层，故
  \((I-A)f_i=(1-a_i)(k(i)+c)\ge1\)，
  \((I-A)g_i=(1-a_i)k(i)\ge0\)。
- Reset 行只有一个单位 child j，且 \(k(j)\le k(i)-1\)，故
  \((I-A)f_i=k(i)-k(j)\ge1\)，
  \((I-A)g_i=k(i)-k(j)\ge1\)。
- Stop 行为零，故
  \((I-A)f_i=f_i\ge1\)，
  \((I-A)g_i=k(i)\ge0\)。

乘以非负 R 得

\[
R\mathbf1\le f,\qquad R\mathbf1_{\rm Reset}\le g.
\]

于是

\[
\|R\|_{\infty\to\infty}
=\max_i(R\mathbf1)_i
\le K+\frac1{1-\bar\kappa}=C_K.
\]

且对 \(\lambda=R^\top\nu\)，

\[
\sum_{\rm Reset}\lambda_i
=\nu^\top R\mathbf1_{\rm Reset}
\le\nu^\top g\le K.
\]

这独立验证了第4节的 Reset 总质量，不循环使用尚待证明的总入流界。初始 Stop 的完整访问数为1，与本界相容。

C_K 在声明矩阵类上是可达到的：K 个确定 Reset 串接到 fuel0 的一个行和为 \(\bar\kappa\) 的 Flow 自环，最高层起点的总访问质量恰为 \(K+(1-\bar\kappa)^{-1}\)。这里只是纸面构造，没有运行数值例。

## 4. 残差符号、反 fuel 方向与非负下逼近

伴随满足 \((I-A^\top)\lambda=\nu\)。最终稿的残差定义

\[
r=\nu+A^\top\widehat\lambda-\widehat\lambda
\]

给出正确恒等式

\[
\lambda-\widehat\lambda=(I-A^\top)^{-1}r.
\]

A 的行表示当前节点到 child，故 A 下三角、A 转置上三角；按 K 到0求伴随的方向正确。较高层近似值固定后，

\[
u_k=\nu_k+\sum_{\ell>k}A_{\ell k}^\top\widehat\lambda_\ell,\qquad
B_k=A_{kk}^\top.
\]

u 使用实际已经得到的高层近似值，不能换成未知精确值。由处理次序和非负性可归纳 \(u_k\ge0\)。从零迭代 n_k 次得到

\[
\widehat\lambda_k=\sum_{j=0}^{n_k-1}B_k^j u_k.
\]

所以最终全图残差的该块恰为

\[
r_k=u_k+B_k\widehat\lambda_k-\widehat\lambda_k
=B_k^{n_k}u_k\ge0.
\]

高层此后不再修改，低层也不能向高层反馈，因此这不是一个只在中间时刻成立的局部残差。由非负逆，

\[
0\le\widehat\lambda\le\lambda.
\]

同时

\[
\|B_k\|_{1\to1}=\|A_{kk}\|_{\infty\to\infty}\le\bar\kappa,
\quad
\|r_k\|_1\le\bar\kappa^{n_k}\|u_k\|_1.
\]

不需要预先假设 \(\widehat\lambda\le\lambda\) 来证明 u 非负，因此没有证明循环。

## 5. 总入流、梯度尾界与范数

所有 u 非负，跨层边都是唯一的单位 Reset，因此
\[
\sum_k\|u_k\|_1
=\mathbf1^\top\nu+\sum_{\rm Reset}\widehat\lambda_i
\le1+\sum_{\rm Reset}\lambda_i\le K+1.
\]
即使 \(\nu\) 分布于多个层，其总质量仍为1，不能逐层重新归一化。非负下逼近此前已经独立建立，故这里没有循环论证。

由转置诱导范数关系，
\[
\|(I-A^\top)^{-1}\|_{1\to1}
=\|R\|_{\infty\to\infty}\le C_K.
\]
对于任意候选——不必非负——真实残差都给
\[
\|\lambda-\widehat\lambda\|_1\le C_K\|r\|_1.
\]
参数空间选定固定范数，\(b_i\) 为其对偶空间中的线性泛函，\(B_b=\max_i\|b_i\|_*\)。于是
\[
\left\|\sum_i(\lambda_i-\widehat\lambda_i)b_i\right\|_*
\le B_b\|\lambda-\widehat\lambda\|_1.
\]
统一 n 时，最终稿的三条尾界全部成立：
\[
\|r\|_1\le(K+1)\bar\kappa^n,\qquad
\|\lambda-\widehat\lambda\|_1\le C_K(K+1)\bar\kappa^n,
\]
\[
\|DJ-\widehat\lambda^\top b\|_*
\le B_bC_K(K+1)\bar\kappa^n.
\]
不同 n_k 时，\(C_KB_b\sum_k\bar\kappa^{n_k}\|u_k\|_1\) 也成立。u 可以依赖高层迭代次数，总入流上界仍对每组这些次数成立。b 的分量可以带符号；逐坐标下界只属于精确非负迭代产生的伴随，不属于参数梯度。

## 6. MFA-B01 的完整关闭：工作量与内存

原稿每轮 \(x=u+Bx\) 若物化完整向量，向量加法、初始化和分配可能产生 nN，不能只按边数计费。最终稿已明确这个问题，修复实现正确。

每层令 \(J_k=\{j:\exists i,(B_k)_{ji}\ne0\}\)，即 Flow 边的目标坐标。合并后的非零边保证 \(|J_k|\le E_{F,k}\)。保留 u 的只读视图，取 \(x_1=u,\delta_1=0,t=B_k u\)，只在 J_k 上维护
\[
\delta_{j+1}=t+B_k\delta_j,\qquad x_j=u+\delta_j.
\]
归纳可见它与原 Neumann 迭代完全相同。J_k 外增量为零；清零、加法只遍历 J_k，乘加只遍历显式非零边，每轮辅助工作也被 \(O(E_{F,k})\) 包住。最后一次物化 \(u+\delta_n\)，再作一次 Reset scatter。

无 Flow 边的块无需进入 n 轮循环。处理预先给定的非空层索引，统一 n 的代数成本因此为
\[
O(nE_F+E_R+N).
\]
若另行取得真实残差，在最终值上多做一次块作用与向量比较仍在同阶上界内。分组/排序索引成本，或扫描全部 0 到 K 的 O(K) 成本，最终稿也已经单列。

最终稿正确限制了另外三点：

- 任意 dense VJP/oracle 必须按实际调用、输入输出和向量管理另计，不能套用显式稀疏边成本。
- O(N) 仅指额外状态工作向量。P 维梯度输出需要 O(P) 或明确流式接口；AD、模型权重、前向激活、图边、decoder 缓存和重计算另计。
- 这里是代数操作复杂度，不是任意精度整数的位复杂度，也不是已经证明的 CPU、墙钟或吞吐保证。

因此原稿复杂度问题已经关闭，没有把任意神经 VJP 的未知成本隐藏为常数。

## 7. 完整参数 VJP 与数值误差

最终稿已明确同一映射 \(V=T(V,\theta)\)、\(A=D_VT\)、\(b=D_\theta T|_{V\ fixed}\)。因此固定 V 和 \(\widehat\lambda\) 时，
\[
D_\theta\left[\sum_i\widehat\lambda_iT_i(V,\theta)\right]
=\widehat\lambda^\top b.
\]
隐式例的 T 含 \(H_i^{-1}\)，不能用未除 \(H_i'(V_i)\) 的 raw aggregator 代替。若 h、\(\rho\)、\(\eta\) 是参数，b 还须包括 H 的参数导数。

新增正步长条件给
\[
H_i'(V_i)=1+h_i\rho_i+h_i\eta_i\tanh V_i
\ge1+h_i(\rho_i-\eta_i)>1.
\]
结合 \(q_i\ge0,\sum q_i=1\) 及每个 Flow 行的共同上界，确实满足本定理的行条件。

第6节
\[
\|DJ-\widehat\lambda^\top\widehat b\|_*
\le C_KB_b\epsilon_\lambda+\|\widehat\lambda\|_1\epsilon_b
\]
由 \((\lambda-\widehat\lambda)^\top b+\widehat\lambda^\top(b-\widehat b)\) 的三角不等式得到，不要求浮点候选保持逐坐标下界。

但真实残差必须针对同一真实 A 与精确基点。近似值处 \(\widehat A\) 自己的小残差不能自动替代该前提，基点误差另计。固定 \(\nu\) 不能省略；额外初始风险或参数化权重须加入直接导数。对有限迭代器整体反传也不能自动等同这里固定 \(\widehat\lambda\) 的 VJP。

## 8. 退化边界与必要限制

- 全 Stop：A=0、R=I、\(\lambda=\nu\)，n≥1 时精确，残差0，总入流1。最终共同条件保证 C_K≥1。
- 无 Flow、含严格降 fuel Reset：A 严格块下三角，\(A^{K+1}=0\)。每个 B_k=0，各层一次即精确，但跨层 scatter 仍须执行。可取 \(\bar\kappa=0\)，界为 K+1。
- K=0：无合法 Reset，回到单层收缩伴随。
- \(\bar\kappa=0\)：非负对角块必为零，n=1 即精确，包括含 Reset 的图。
- n_k=1：输出 u_k，残差 \(B_k u_k\)，幂次正确。
- \(B_b=0\)：同一精确 b 的梯度为零；使用近似 \(\widehat b\) 时仍保留 \(\epsilon_b\) 项。
- 一般非零块的有限 n 选择用于 \(\epsilon_g>0\)。原文“选满足不等式的 n”是条件陈述，不能扩大为有限步一般可达零误差。
- 空 fuel 层可跳过；扫描全部层须计 O(K)。

同层或升 fuel Reset、总质量大于1的 Reset 多边、负 Flow 权、\(\bar\kappa=1\)、带符号初始向量，或迭代中修改图与高层值，均超出结论。单位同层 Reset 自环即可使 I−A 奇异。

## 9. 最终准入与未执行状态

最终稿 aa7acb2f35a74c48f6967e1b75e46d6db494c536 的存在性、非负逆、传播常数、Reset 质量、反 fuel 残差、下逼近、总入流、尾界、修订复杂度、完整参数 VJP 与数值误差拆分，均通过本次独立纸面核验。remaining must-fix=[]。

原 eefbfa 与中间 344a 保留；本结论不抹去旧遗漏。没有执行矩阵/Neumann/梯度检查器、H、模型或本地程序，没有机器精度资格、训练、计时/速度、状态充分性、law 校准、泛化或神经参数全局最优结论。第7节提到的其他全局伴随稿不计为本轮全文阅读。

三份原 Git 返回与 peer 文字先完整缓存；随后仅按 root 明示授权 create_blob 保全并全 GET 回读，不写 tree/commit/ref/PR。Git 字节同一性是文稿保全，不是算法数值验证。工作区未落盘，也不宣称本地已存在完整 ZIP。
