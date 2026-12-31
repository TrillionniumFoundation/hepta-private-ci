# 从有限权重编辑到真实条件核：greedy 前缀保持条件与 NDU 桥接 V2

状态：SOURCE_ONLY_DRAFT_REVIEW_REQUIRED。作者：/root/greedy_and_frontier。
固定主线：c472d736030e74df2e29a779d1ae96b0287d25e3。
本稿为条件性数学推导；没有运行候选、读取模型权重、得到自然总体覆盖率或完成校准。
V2 针对独立审阅 R1/R2 补生成上限、提前停止与模型自身状态重建；同时澄清 C1/C2/C3。V1 与审阅原件均保留。

## 1. 问题和对象

设两代模型采用同一 tokenizer、输入协议、确定性推理模式、词表、EOS 和停止上限。记实际 logits 为 z_g(s)，g∈{0,1}，greedy 使用相同的确定 tie rule。s 以共同输入和 token-prefix 为索引；z_g(s) 必须由模型 g 从其自身冻结初态，按真实执行所用的同一状态更新规则消费该 prefix 后计算。teacher forcing 只提供共同 token，不得改变状态更新规则，也不能把旧模型缓存移植给新版后所得结果替代新版实际 z_1(s)。

若共同 token-prefix 和各自冻结初态不能重建全部状态，例如存在持续context、异步资源或环境事件，则须将需要的共同历史纳入索引，或另给状态对关系 R_s：初态对满足 R_x；关系内下一 token、停止和合法性决策相同；共同 token/环境事件后的更新保持后继关系。仅 token 一样不能推出内部状态关系保持。

停止判据若只是共同 prefix、生成计数和固定外部状态的同一函数，决策自然一致；若读取模型分数、内部状态、费用或资源，必须另外证明路径上决策一致。以下完整路径推论也要求所需计算完成，没有未纳入共同合同的中断或失败。

固定 head-only 情形中，理想实数计算有 z_g(s)=W_g h(s)，且隐藏特征 h 不随 head 变化。实际浮点实现另外需要证实 untied storage、其他参数不变、固定完整推理设置，并处理矩阵乘舍入。以下涉及实际 z 的命题直接适用于已观测的有限 float32 数值；涉及 W h 的推广不是未观测 prefix 的浮点误差界。

需要区分四个结论：

1. 一个指定 prefix 的下一 token 相同。
2. 一个输入的整条 greedy 序列及停止相同。
3. 同一 history-action 行的完整联合物理条件核接近。
4. 同一任务和策略类下，真实净 NDU 接近或严格改善。

它们不能通过改动指标名称互相替代。下面给出逐级的充分条件及必要的额外证据。

## 2. 命题一：单个 prefix 的稳定 margin

令 i 为旧 logits 的唯一最大项，m_0(s)=z_0(s)_i-max_{j≠i}z_0(s)_j>0，且

\[
 \|z_1(s)-z_0(s)\|_\infty\le\epsilon(s).
\]

若 m_0(s)>2 epsilon(s)，则新旧 argmax 相同。

证明：对每个 j≠i，
\[
 z_1(s)_i-z_1(s)_j
 \ge z_0(s)_i-z_0(s)_j-2\epsilon(s)>0.
\]
因此 i 仍是唯一最大项。严格不等式不能普遍换成等号：旧二分类 logits=(2ε,0)，扰动=(-ε,+ε) 会产生平局；tie rule 可以选另一项。

更精确的充分条件是对每个 j≠i，m_{0,j}(s)>Δz_j(s)-Δz_i(s)。若已直接核对两个实际 argmax 相等，可以不使用严格 margin 推理；该核对仍只覆盖这个 prefix。

## 3. 命题二：有限 prefix 闭包给出完整序列保持

对一个给定输入 x，旧模型在固定停止合同下产生有限序列 y_0(x)，含实际 EOS 或明示达到上限的状态。令 S_0(x) 为旧生成实际到访的全部非终端 prefix。

如果每个 s∈S_0(x) 在各模型自身实现的状态下的新旧下一 token 都相同，全部旧路径位置（含终端检查位置）的停止/合法性决策相同，且共同路径所需计算完成，则新模型产生完全相同的序列和停止状态。上限和状态语义均采用第1节的冻结合同。

证明：两代从共同初始 prefix 及各自冻结初态出发。假设前 t 步相同，第 t 步到达共同 s 所对应的各自实际状态；由定义它们分别是计算 z_0(s)、z_1(s) 的状态，或满足已给的归纳状态关系。单步相同及关系保持使下一步仍满足该条件。相同停止决策保证不会一方提前结束；有限归纳直至共同 EOS、上限或其他共同终止即得结论。无需检查从未到访的分支，但须覆盖旧路径全部实际生成 prefix 和停止检查位置。

对应目标编辑：设指定目标 y=(y_1,…,y_K) 末项为 EOS、此前无 EOS，K 不超过冻结的生成上限；每个 x+y_{<t} 都可合法执行、尚未触发其他停止/资源/失败条件，且这 K 次计算能够完成。若新模型从自身冻结初态按上述执行语义实现各 prefix 时，实际唯一 argmax 都是 y_t，则 greedy 完整输出 y 并在第 K 步按 EOS 停止。有限归纳从 t=1 开始，前一步输出提供下一步实际输入，且没有提前停止。实际自由生成回放进一步核对完整实现；不能把输入目标 token 的 teacher-forced 调用计成自由生成。

反例：两个模型在输入 x 的首步都输出 A，但在 prefix xA 分别输出 B 和 C；保护 x 的单个 next-token 不能保护整条回答。只验证 teacher-forced 第一步也不能推出多 token 目标完成。

长度条件也不可省：目标为 (A,EOS)，两步 teacher-forced argmax 都正确，但生成上限为1时只会生成 A。状态条件亦不可省：旧状态更新保持 b=0，新版首步后令 b=1；两代在旧状态 (xA,0) 都输出 B，而新版实际状态 (xA,1) 输出 C。检查旧缓存上的 token 并不检查新版实际 prefix。

### 对当前冻结 runner 的精确映射

已全文读取 greedy_core.py、run_greedy_replay.py 和 greedy_io.py。当前 runner：
- 对 4 条目标序列的每个目标 prefix 检查实际全词表 margin≥1，并执行把实际生成 token 反馈回输入的自由 greedy，检查完整序列含 EOS。
- 对 32 个拟合保护 prefix 检查全词表实际 logits 差≤1/5000，以及各自的单步 argmax 不变。
- 没有对这 32 个保护项执行完整 continuation；未证明它们构成任何旧回答的生成 prefix 闭包。
- 这些保护项参与补丁拟合，independent_holdout_reads=0。不得把它们重新归为 holdout。
- 参数场检查仅允许冻结输入声明的目标 head token 行变化，随后检查原参数逐位恢复；代码动态使用声明的 token 集合，不把数量硬编码为三。这些都是尚未执行的门，不是已获结果。

故未来即使该冻结实验通过，其有限范围仍是“4 条完整目标序列 + 32 个拟合 prefix 的单步保护”。

## 4. 命题三：保护子空间给出条件性的外延界

在理想实数 head-only 解释中，P 的行是声明的实际存储保护特征，Π 是其行空间的精确正交投影。令 D=real(W_1,stored)-real(W_0,stored)，即两个实际存储字段的精确实数差，不是 nominal update 或再次舍入的差。若使用数值投影近似 Π，必须另包围投影计算误差；不能把近似矩阵当作本定理的精确 Π。定义行二范数最大值
\[
 \|A\|_{2\to\infty}=\max_j\|A_{j,:}\|_2,\quad
 a=\|D\Pi\|_{2\to\infty},\quad r=\|D(I-\Pi)\|_{2\to\infty}.
\]
则任意 h 有
\[
 \|D h\|_\infty
 \le a\|\Pi h\|_2+r\|(I-\Pi)h\|_2.                 \tag{1}
\]
证明：分解 h=Πh+(I-Π)h，对每一行应用 Cauchy–Schwarz，再取最大值。若 DP^T=0，则 DΠ=0，第一项消失。

若新旧实际 hidden 均等于同一 h，而各实际 native logits 与 W_g h 的误差分别≤e_g(s)，则
\[
 \|z_1(s)-z_0(s)\|_\infty
 \le a\|\Pi h\|_2+r\|(I-\Pi)h\|_2+e_0(s)+e_1(s).   \tag{2}
\]
若 hidden 不同，可写 W_1h_1-W_0h_0=D h_0+W_1(h_1-h_0)，再加 \|W_1\|_{2\to\infty}\|h_1-h_0\|_2；未控制该项时不能沿用 head-only 结论。

将(2)代入命题一，可得到某个新 prefix 的条件稳定界。当前实际存储补丁为 float32，理想 nullspace 不自动在存储后精确成立。例如 W_0=(1,0)、理想 D*=(2^-25,-2^-25)、P=(1,1)，有 D*P^T=0；F32最近舍入后的 W_1=(1,-2^-25)，实际 D=(0,-2^-25)，所以 DP^T=-2^-25。若 D=D*+E 且 D*Π=0，则 a≤||EΠ||_{2→∞}，r≤||D*(I-Π)||_{2→∞}+||E(I-Π)||_{2→∞}。

当前拟合方案没有预声明更新范数半径，r 可能很大；有限点保护门不直接给宽阔的保护区域。任何未测 native 舍入界、存储误差 E、投影误差、hidden 范围或 margin 下界仍须另证。

## 5. 命题四：完整共同原语下的物理核 TV

固定一行完整可见历史 h 和合法动作 a。假设两代的完整联合下一观测（包括停止、失败、输出类别及纳入风险的随机费用）可写成
\[
 Y_g=F_g(Z),\qquad Z\sim R_{h,a},
\]
其中同一实际条件原语律 R_{h,a} 对两代都有效。所有未进入 Y 的父级确定费用另外记录。令 E_{h,a} 为一个可测事件，使 E 上 F_0(Z)=F_1(Z)，且
\[
 R_{h,a}(E_{h,a}^{c})\le\eta_{h,a}.
\]
则
\[
 {\rm TV}(P^1_{h,a},P^0_{h,a})\le\eta_{h,a}.       \tag{3}
\]

证明：使用同一个 Z 耦合两代。对任何结果事件 A，
\[
 |P(Y_1\in A)-P(Y_0\in A)|
 \le E|1_A(Y_1)-1_A(Y_0)|
 \le P(Y_1\ne Y_0)
 \le P(E^c).
\]
对 A 取上确界即得。E 可由命题二的 prefix 路径闭包、共同环境响应和共同费用/停止协议共同给出。

注意：
- 只有输出 token 相同，不一定使完整 Y 相同。时间、失败、资源状态或随机成本改变时，E 必须同时涵盖那些结果，或采用已证明的另一完整核传输界。
- 在非交互输入总体上证明共同原语，不自动保证经过模型相关历史条件化后的 R_{h,a} 仍相同。每条实际条件行必须有正确的共同条件信息。
- 对确定输入的一次 deterministic greedy，两个不同输出的条件律是不同 Dirac，TV=1；任意小 logit 扰动都可能在接近平局时改变 argmax。实际 softmax 采样器的平滑 TV 界不能移植到 greedy。
- 证明所有策略的结论需要对全部相关共同历史和动作成立；只验证一条固定策略时，只能声称该策略的范围。

## 6. 有限拟合证据为什么不提供 η

令 X 具有任务输入律 μ，C 是能够逐项证明完整 greedy 路径保持的输入集合。在共同原语和完整结果合同下，(3)可用 η=μ(C^c)。只有掌握 μ 或有效的覆盖证据，才有非平凡上界。

有限拟合点本身不能限制 μ(C^c)：构造两个确定生成器在所有已拟合输入及其全部已检验 prefix 上完全相同，在一个未检验输入 x* 上输出不同；取 μ=δ_{x*}，则拟合结果全部通过而真实输出 TV=1。即使固定非退化 μ，若未检验区域有质量 α，该结构可给总体 TV=α。

可补足的证据有：整个明确有限 census 的逐项核验；覆盖全部相关 hidden/margin 的结构性界；或候选冻结后、适用于实际完整条件律且选择有效的独立数据事件。32 个拟合保护 prefix 不属于这些补足项。后选多个候选不能反复使用一个未经共同覆盖的单候选 η。

## 7. 命题五：进入已有 NDU 核迁移递推

沿用主线 Part II 的共同有限历史树、合法动作、真实时钟、评分、费用和终端语义。取
\[
 \Phi_p(v)=E_pv-\beta(\sqrt{1+\operatorname{Var}_p v}-1),\quad
 B(p,v,c)=\Pi_{[-M,0]}H^{-1}(\Phi_p(v)-c),
\]
\[
 H(u)=(1+\rho)u+\lambda\log\cosh u,\quad
 M>0,\ \rho>\lambda\ge0,\ \beta\ge0,\ \beta M\le1,
\]
并令 C=(1+ρ-λ)^{-1}，L=M+βM²/2。假设共同有效事件上(3)对所需行成立，父级确定费用差≤κ_{h,a}，同叶端评分差≤d_G(h)。实际叶置 E(h)=min(M,d_G(h))，非叶置
\[
 E(h)=\min\{M,\ C\max_{a\in A(h)}
 [\max_y E(hay)+L\eta_{h,a}+\kappa_{h,a}]\}.        \tag{4}
\]
则对同一完整可行确定反馈 π，
\[
 |V_1^\pi(h)-V_0^\pi(h)|\le E(h),\qquad
 |V_1^*(h)-V_0^*(h)|\le E(h).
\]

证明：盒内 Φ 对 continuation 的偏导非负且和为1，给 sup 范数1-Lipschitz；均值差≤M TV，方差差≤M² TV，sqrt(1+x) 在 x≥0 上为1/2-Lipschitz；H^{-1} 为 C-Lipschitz，投影非扩张。得到
\[
 |B(p,v,c)-B(q,w,d)|
 \le C[\|v-w\|_\infty+L{\rm TV}(p,q)+|c-d|].
\]
代入(3)，在真实叶停止，逐层倒推即得(4)。对最优值，使用共同有限动作集上 max 的差不超过最大逐动作差。只比较固定 π 时可去掉 max_a。

随机费用必须按原风险对象进入净 continuation。若联合 Y 已包含实际费用数值，且两代在同一 y 上以相同 k(y) 扣费，则同 y 的费用相消，(4)可沿用。若同一标签 y 下费用是不同函数 k_g(y)，需有效界 d_{k,h,a}=max_y|k_1(y)-k_0(y)|，把(4)方括号改为
\[
 \max_y E(hay)+d_{k,h,a}+L\eta_{h,a}+\kappa_{h,a};       \tag{4r}
\]
费用误差的实际系数为 C d_k。另一条路是把实际费用值并入联合 Y 并重建共同树；两条路不能重复计费。两代净 continuation 都必须在原[-M,0]域，不能在 c 再扣相同随机费用。费用改变合法动作或截止时，先重建共同问题，不能只加误差项掩盖可行性变化。未知完整成本不赋值0。

(4)是误差界，不是改善证据。严格接受仍需同一个选择有效事件上 L_new>U_old；如果点模型区间尚未包含两侧迁移误差，则需要 l_new-u_old>e_new+e_old。

## 8. 与 PFT、FBSDE、Hepta Neuron 和 HIA 的接口

有限 known-feature 编辑可写 D A^T=B，其中 A 收集目标和保护特征。若 D_0 是一个解、Π_A 是 A 行空间投影，则任意 Z 给
\[
 D=D_0+Z(I-\Pi_A)
\]
仍满足该线性等式。若另有编辑行、范数或结构约束，还须要求所选 Z 产生的方向留在允许参数类内。只要有这样的非零未约束方向，就不能从这些有限约束唯一辨识原全模型权重；输出字符串约束还比完整 logits 等式更弱。FBSDE 的端点表述不会自动增加缺失的辨识信息，也不会免除耦合方程的存在性、唯一性、适定性和条件律证明。

Hepta Neuron 的状态/控制压缩只有在主线受控 lumpability 或统一近似率/费用/终值误差条件成立时，才可接到全策略值界；head 侧有限编辑本身没有建立这些条件。去中心化因子传输是否精确重建同一 D、合并后是否维持保护约束，是另一个可核查工程问题，不在本稿冒充已经完成。

HIA 可显式表示版本、完整状态、prefix 保护条件、native 浮点语义、原语/核证据、费用时点和回滚合同，减少实现把单步保护误标成全局保持的空间。语言类型和 ABI 不会自动产生 η、真实条件核或严格净收益。

## 9. 对当前实验的可执行结论边界

本稿无需改变原 frozen greedy 协议，也不授权重发结果未知的模型 fetch。原实验若实际完成并通过，只关闭有限真实生成和拟合单步保护门。下一阶段如果要关闭自然任务的完整输出保持或净 NDU 门，须新增一个冻结且独立的具体协议，取得 prefix 闭包、行条件覆盖和完整费用证据。没有这些证据时，η 与净 NDU 改善保持未知。

引用源（固定 ref；全部主文已逐段读取）：

- [Physical Kernel Transfer Part I](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/physical_kernel_transfer_theory_v1/PHYSICAL_KERNEL_TRANSFER_V1_ZH.md)，blob 7ad8e96ce2f2f139869147ad2cbf735a488c1dd5。
- [Encoder/HCSN Value Transfer Part II](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/physical_kernel_transfer_theory_v1/ENCODER_HCSN_VALUE_TRANSFER_V1_ZH.md)，blob 0d6f41ee0610d68493c59c4934fa2ee7cd4ccd78。
- [Law-constrained NDU V2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/theory_drafts_v1/law_constrained_ndu_training_v2/LAW_CONSTRAINED_NDU_TRAINING_V2_ZH.md)，blob ae2c7420ad67ad4a83b8a425f5cb4f118e1e786e。
- [Encoder Control Reduction](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/encoder_control_reduction_v1/ENCODER_CONTROL_REDUCTION_V1_ZH.md)，blob a45be7411455780ae493d983eb1302aff3813947。
- 当前 frozen greedy source ZIP blob 79146b34eaa9035741d35a7080070d3904caa4c4，SHA256 1cf55e1c710af5dff712dd315a06e20bfd47ad6f38524b1773e5db9e88a9c424；源清单 SHA256 bb711a240f566be78cd19f60131685a208a5cd0b2b762124ae22916892da1542。

## 10. V2 修订记录

- R1：目标长度 K≤冻结生成上限；每步合法、无其他提前停止/资源/失败，所需计算完成。
- R2：每代从自身冻结初态实现共同 prefix；禁止旧缓存移植替代新版状态；额外状态需归纳关系，停止决策同样要对应。
- C1：D 为实际存储字段的精确实数差，Π为实际保护特征的精确投影；保留存储/投影/native误差范围。
- C2：随机费用使用同一实际费用坐标，或显式增加 C d_k；不重复计费。
- C3：源码范围表述为冻结输入声明的目标 token 行，不从动态代码单独推断行数。
- 用户术语偏好：本V2统一使用保护条件、误差界和核验表述。
- V1 SHA256：1ab3c962cd7c403fe384ce8532273f8b86c7b0dbb1de052d35f9dd70274665f0。
- 独立审阅原件SHA256：c74d9c1c88120a07eb4e4825b962a95727fbf9fa6092ed37dc2250a73c39f0e0。
- 本修订没有改 frozen runner、实际结果或原 fetch；模型读取、forward和candidate运行均为0。
