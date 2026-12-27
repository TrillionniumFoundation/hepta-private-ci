# 冻结表示、硬 anchor 与带标签的单步输出头更新

日期：2026-12-27。本文只作源码查重和解析推导；没有选择数值半径、构造候选、计算新的 logits/softmax/梯度/谱分解，也没有读取新的 validation。R 始终是执行前声明的符号参数，不在本文指定数值。

**结论。** 冻结 backbone、训练前缀及其标签后，完整 softmax 交叉熵在输出头上是凸且光滑的。在 anchor 零空间中取一次负梯度步，并同时限制光滑性步长与参数半径，可以证明真实训练交叉熵下降、指定 anchor 的实数 logits 精确保留。F32 写入和真实 greedy 序列另需误差与 margin 条件。这是一轮解析梯度优化，不是零优化、未知原权重恢复或一般大模型闭式训练。

§11 进一步给出无需另选数值 R 的版本：由实际 AQ、Parent 和同一 anchor 的正交分解确定可动球，保留 AQ anchors，并保证相对 Parent 的总改动范数不增加；同一次球投影梯度步仍有定量 CE 下降。

## 1. 已有工作与本稿范围

只读检索了已物化的 Dec22 理论、当前 continuation 理论，以及固定提交 `9c6a95edc220021af828db888ba555263b9cc29f` 的相关 theory/Markdown。以下五份 Dec22 文件还逐字与该提交核对一致；没有据此宣称全 GitHub 从未出现相同公式。

| 已有来源 | 已完成内容 | 本稿的关系 |
|---|---|---|
| [协方差保护头][S1] | 固定端点、保护零空间、加权最小头、标签一阶项、softmax Hessian≤1/2；平方 logit 风险下降不保证 CE 下降 | 沿用曲率事实，直接使用已知训练标签的 CE 梯度 |
| [直接序列保护头][S2] | 硬投影、端点可达性、greedy 归纳、F32 与 hidden 重算误差 | 沿用保护和部署条件，不重报为新发现 |
| [词表 owner 固定步协议][S3] | 完整 softmax、精确坐标梯度、全局 norm 和有限精度边界 | 用于本次硬约束单步；旧 CE+软保护+ridge 目标不是本目标 |
| [共享 softmax 稳定性][S4] | 凸性、曲率、固定标签/前缀、求解误差和表示漂移 | 限定训练平均 CE 的范围 |
| [协方差稳健与硬保留][S5] | 硬保留多个 hidden 的可解条件及风险与 CE 的区别 | 解释全部 anchors 会缩小可动空间 |

当前 [OUTPUT_RISK_AND_NLL_ZH.md](OUTPUT_RISK_AND_NLL_ZH.md) §6 已提出标签 CE、保护与尾部目标。Dec20 [匹配读出比较][S6] 已登记保护子空间内 SVD 与共享预条件强 L-BFGS，解同一个读出平方误差问题。本文不把经典投影梯度、光滑下降引理、零空间或词表并行宣称为新算法。补齐的是可冻结实施的组合：**同一已知头、同一硬 anchor、事前 R、一次完整标签梯度、训练 CE 定量下降，以及部署和通信条件。**

另外直接只读了旧 [tail_field.py][S7] 的完整标签 CE/任务尾部、Parent KL、ridge 梯度，以及 [run_fit.py][S8] 的 L-BFGS-B 调用。已有工作确实包含带标签优化，不能将其描述成只做无标签二次风险。旧 tail 使用不同特征族和软保护，未施加本稿“实际 AQ 的40个硬 anchor+相对 Parent 总 Frobenius 球”的同一约束。若后续比较质量/成本，强参考应享有相同数据、起点、保护子空间与球约束，直接优化这个凸 CE；不能用不同约束的旧 tail 或平方误差结果冒充匹配基线。

## 2. 固定对象与符号

令词表大小为 V、hidden 维数为 d、训练行数 n≥1，固定

\[
W\in\mathbb R^{V\times d},\qquad
H=[h_1,\ldots,h_n]^\top\in\mathbb R^{n\times d},\qquad
y_i\in\{1,\ldots,V\}.
\]

W 是本步的**实际起点头**，可以是已安装 AQ F32 权重按精确存储值解释的实数矩阵。固定 bias 可以包含于已知 logit 偏移；若要编辑 bias，应事先增加恒定 hidden 坐标，同时扩展 W 与全部 anchors。

backbone、tokenizer、位置/attention 语义、前缀和 labels 固定，输出头与输入 embedding 解耦。若共享 embedding 随头一起变化，“只改头而 H 不变”便不成立。teacher-forced 的固定 H 损失也不能换成参数依赖的自由生成轨迹损失。

必须保留的 anchor hidden 作为行组成 A，定义

\[
A\in\mathbb R^{a\times d},\qquad
\Pi=I_d-A^\dagger A,
\qquad\mathcal T=\{\Delta:\Delta A^\top=0\}.
\tag{1}
\]

Moore–Penrose 逆给出 \(\Pi=\Pi^\top=\Pi^2\)、\(A\Pi=0\)，因此
\(\mathcal T=\{\Delta:\Delta=\Delta\Pi\}\)。A 可以秩亏；无 anchor 时 Π=I，rank(A)=d 时 Π=0。数值截断或 ridge 近似不是这个精确零空间。

**从 AQ 出发且要保留其目标序列时，A 必须同时包含旧保护 hidden 与所有需要保留的目标正确前缀 hidden。** 只放旧保护矩阵会允许更新改变原目标端点。硬约束保留的是实际起点的 logits，不是重新估计理想端点。

设 \(z_i(W)=Wh_i+b_i\)，其中 b_i 为固定已知偏移，定义完整词表训练平均 CE

\[
F(W)=\frac1n\sum_i\left[\log\sum_v e^{z_{iv}(W)}-z_{i,y_i}(W)\right].
\tag{2}
\]

P 的第 i 行是完整 softmax 概率，Y 是标签 one-hot 矩阵，则

\[
G=\nabla_WF(W)=\frac1n(P-Y)^\top H,
\qquad S=G\Pi=\frac1n(P-Y)^\top H\Pi,
\qquad g=\|S\|_F.
\tag{3}
\]

若 W 是 AQ，P 必须对应 AQ 起点 logits。未经修正的 Parent 概率不能代替它后仍称为 AQ 处梯度；复用 Parent logits 时须绑定修正、算术误差及头身份。

这里默认的物理输出头目标使用 Wh_i 加实际固定 bias。另一种可定义的缓存目标是 \(z_{\rm Parent,F32,i}+(W-W_p)h_i\)，即在物理目标上额外加固定偏移 \(z_{\rm Parent,F32,i}-W_ph_i\)。两者有相同 Hessian 上界，但起点概率、梯度和损失不同；缓存的 native F32 分数不能无误差替换成 F64 Wp h。若采用缓存目标，须明确登记为该目标，再依据 §5 说明它与真实部署的偏差，不能在两种口径间换用下降结论。

## 3. 全局受限曲率与一次更新

**命题 1。** 在空间 \(\mathcal T\) 内，F 的全局光滑上界可以取为

\[
L=\frac{\|H\Pi\|_{op}^2}{2n}.
\tag{4}
\]

**证明。** 每行 logit Hessian 为 \(C_i=\operatorname{diag}(p_i)-p_ip_i^\top\succeq0\)。任意 v 有

\[
v^\top C_iv=\operatorname{Var}_{p_i}(v_j)
\le(\max_jv_j-\min_jv_j)^2/4\le\|v\|_2^2/2.
\]

所以任意 \(D\in\mathcal T\) 在任意 W 处满足

\[
D^2F(W)[D,D]
\le\frac1{2n}\sum_i\|Dh_i\|_2^2
=\frac{\|HD^\top\|_F^2}{2n}
\le L\|D\|_F^2.
\tag{5}
\]

最后使用 D=DΠ。沿直线积分，得

\[
F(W+D)\le F(W)+\langle G,D\rangle_F+\frac L2\|D\|_F^2.
\tag{6}
\]

H 固定且曲率界对所有 logits 成立，无需未知局部有效域。证毕。

事先固定有限 R≥0。若 R=0 或 g=0，取 Δ=0，不计算 1/L 或 R/g。若 L=0，则 HΠ=0，由式 (3) 得 g=0，仍取零步。精确对象中出现 L=0、g>0 是输入/计算不一致，不能用任意小常数掩盖。其余情形 R>0、g>0、L>0，定义

\[
\eta=\min\{1/L,R/g\},\qquad
\boxed{\Delta=-\eta G\Pi.}
\tag{7}
\]

**命题 2。** 此步满足硬约束、半径以及真实训练下降：

\[
\Delta A^\top=0,\qquad\|\Delta\|_F\le R,
\]

\[
\boxed{F(W+\Delta)\le F(W)-\eta(1-L\eta/2)g^2
\le F(W)-\eta g^2/2.}
\tag{8}
\]

**证明。** ΠAᵀ=0 给出硬保护，ηg≤R 给出半径。正交投影给出 \(\langle G,G\Pi\rangle_F=\|G\Pi\|_F^2\)。代入式 (6)，再用 Lη≤1 即得式 (8)。R>0 且 g>0 时严格下降；零分支保持不变。证毕。

此步还恰好极小化一次二次上界问题

\[
\min_{D\in\mathcal T,\ \|D\|_F\le R}
\{\langle G,D\rangle_F+(L/2)\|D\|_F^2\}.
\tag{9}
\]

投影后的线性项为 \(\langle S,D\rangle_F\)，固定范数的最优方向为 −S，再对半径作一维最小化就得到式 (7)。这是该上界问题的闭式解，不是原 CE 一般全局最小点的闭式解。

因为本节 CE 凸，g=0 说明 W 在仿射集合 \(W+\mathcal T\) 上是全局最小点之一；不说明 CE 为零或指定答案已命中。若 row(H)⊆row(A)，则 HΠ=0，所有硬保护增量都不改变训练 logits，更新只能为零。不能同时要求这些训练输出完全不变又严格降低它们的 CE。

定理只保证均匀训练平均，不保证每个 token、每项任务、尾部或未见任务改善。预定非均匀权重 w_i≥0、Σw_i=1 时，可用 \(G=(P-Y)^\top\operatorname{diag}(w)H\)、\(L=\|\operatorname{diag}(\sqrt w)H\Pi\|_{op}^2/2\) 重写；不能把不同分片的局部均值直接等权相加。

## 4. 从解析步到有限实现

式 (8) 假定真实梯度、真实保护投影和足够保守的 L。普通浮点 SVD 的最大奇异值读数不是自动向上的谱界；无误差控制的 power iteration 通常给下估计，可能使步长过大。实现可事先改用已建立的上界 \(\overline L\ge L\)，例如从 \(\|H\Pi\|_F^2/(2n)\) 得到的保守界，并使用 1/\(\overline L\)。这是另一个须明确冻结的数值口径，不能根据新验证效果选择。

不必存 d×d 的 Π。若 Q_A 的正交列张成 row(A)，则 \(H\Pi=H-(HQ_A)Q_A^\top\)。也可令 N 的正交列张成 ker(A)，使用 \(S=[(P-Y)^\top HN/n]N^\top\)，括号中矩阵的 Frobenius 范数就是 g。两种形式都需要正确的共同子空间；近秩亏 A 还需尺度、分解误差及原矩阵上的保护残差。将 A† 改成 ridge 近似后通常不再有 ΠAᵀ=0。

若近似方向 \(\widetilde S=S+E_S\) 仍严格属于 \(\mathcal T\)，η≤1/L 时

\[
F(W-\eta\widetilde S)-F(W)
\le-\eta(1-L\eta/2)\|\widetilde S\|_F^2
+\eta\|E_S\|_F\|\widetilde S\|_F.
\tag{10}
\]

这是式 (6) 的直接变形；\(\|E_S\|_F<\|\widetilde S\|_F/2\) 是严格下降的充分条件之一。方向不在 \(\mathcal T\) 时，不能继续用受限 L 而丢弃法向误差；应与理想步比较整体误差，或改用完整空间曲率界。本文没有声称已有实现已经满足这些上界。

## 5. F32 写入与训练 CE 的剩余误差

将实际已存储起点 W 的条目视为精确实数。理想头为 W+Δ，真正写入的头记为

\[
\widehat W^+=W+\Delta+E.
\tag{11}
\]

E 可包含候选计算和最终写入的总误差。单独分析一次正确舍入到 binary32、无溢出且支持渐进下溢的操作时，可用逐元素界

\[
|E_{vj}|\le u_{32}|(W+\Delta)_{vj}|+2^{-150},
\qquad u_{32}=2^{-24}.
\tag{12}
\]

前置求和误差、flush-to-zero、TF32、混合精度或特殊 GEMM 内核需另计；式 (12) 不是整条推理路径的误差界。舍入一般不保持零空间：ΔAᵀ=0 不能自动推出 EAᵀ=0。

CE 对 logit 的梯度范数不超过 √2。对固定训练 hidden 逐行用 Lipschitz 界，再用 Cauchy–Schwarz，得

\[
F(\widehat W^+)-F(W)
\le-\mathcal D+\sqrt{\frac2n}\|HE^\top\|_F,
\qquad\mathcal D=\eta(1-L\eta/2)g^2.
\tag{13}
\]

量化后非增的一个充分条件是误差项不大于 \(\mathcal D\)；不能只凭“F32 很精细”得到它。若两次实际推理与相应理想固定-H logits 的差分别为 \(R^+,R^-\)，实际 logits 上的数学 CE 差还满足

\[
\widehat F^+-\widehat F^-
\le-\mathcal D+\sqrt{\frac2n}
\bigl(\|R^+\|_F+\|R^-\|_F\bigr).
\tag{14}
\]

该式包含两侧 hidden/运算差，最终 log/exp/求和的计算误差仍需另计。量化后的半径只自动满足 \(\|\widehat W^+-W\|_F\le R+\|E\|_F\)。部署合同严格要求 R 时，须预先保留有依据的舍入余量或独立检查实际增量；不能把 R+误差当作原 R。

## 6. Anchor 输出与 greedy 序列

实数固定-H 模型中，ΔAᵀ=0 保留每个 anchor 的全部 V 个 logits，因此保留完整 softmax；范围限于这些 anchors。

为单独暴露投影误差，记写入前提议为 D、其后写入误差为 \(E_{\rm store}\)，即 \(\widehat W^+=W+D+E_{\rm store}\)。精确提议时 D=Δ；§5 的总误差是 \(E=D-\Delta+E_{\rm store}\)，不得重复累计。对 anchor a，两次实际推理使用 \(a+\delta h^-\)、\(a+\delta h^+\)，head 运算误差为 \(e^-_{fp},e^+_{fp}\)。固定 bias 相同时，精确分解为

\[
\widehat z^+-\widehat z^-
=Da+E_{\rm store}a+\widehat W^+\delta h^+-W\delta h^-
+e^+_{fp}-e^-_{fp}.
\tag{15}
\]

理想提议时 Da=Δa=0；近似投影须保留其真实残差。逐点充分上界为

\[
\begin{aligned}
\varepsilon(a)={}&\|Da\|_\infty+\|E_{\rm store}\|_{\max}\|a\|_1\\
&+\max_v\|\widehat W^+_{v:}\|_2\|\delta h^+\|_2
+\max_v\|W_{v:}\|_2\|\delta h^-\|_2\\
&+\|e^+_{fp}\|_\infty+\|e^-_{fp}\|_\infty.
\end{aligned}
\tag{16}
\]

原实际 logits 的唯一最大词为 y，margin 为 \(m(a)=\widehat z^-_y-\max_{v\ne y}\widehat z^-_v\)。新 margin 至少为 m(a)−2ε(a)，所以

\[
\boxed{m(a)>2\varepsilon(a)}
\tag{17}
\]

保证唯一 argmax 不变。实数 logits 完全相同且 tie-breaking 相同时，原来有平局也保持输出；有限误差下不能用零 margin 得出稳健保留。

若既有 greedy 序列的**每一个正确前缀**都在 anchor 列表内，且每步满足式 (17)，则逐 token 归纳保证完整序列保持：第一步相同；已生成前缀相同且 backbone 固定，使下一步对应已登记 anchor；margin 再保证下一词相同。须同时固定 tokenizer、解码、EOS/停止语义。只保末端 hidden、少数前缀或 teacher-forced 标签，不能使用这个归纳。

因果语义相同不意味着不同 batch/输入长度/内核逐位产生相同 F32 hidden；差异属于式 (16)。普通 F64 观测的最大误差是数值诊断，只有有依据的上界才可直接用于严格保证。后续真实 greedy 仍应报告，不能以实数零空间等式替代部署行为。

对于本仓库 AQ 的输入接口，应以原 `CONSTRUCTION_INPUTS` 中的 protection_hidden 和 target_hidden 绑定 A。仅因另一缓存的标签/形状相同就替换其 hidden，不能保留原数学对象身份。本文没有计算这些矩阵的秩或差异大小，也不把字节差异归因为特定数值来源。

## 7. 词表参数分片：完整 softmax 与共同步长

K 个 owner 持有互不重叠且覆盖词表的行集 \(I_1,\ldots,I_K\)。owner k 常驻 \(W_k=W[I_k,:]\)，共同持有或按同一规则取得 H、A、labels、偏移和版本。所有梯度必须来自同一个起点 W；共同 Π 或 \(H\Pi\) 可在准备阶段建立。

完整批的一次更新为：

1. 各 owner 计算本地 logits 与逐行局部最大值；一次全局 MAX 得到 \(m_i=\max_{k,v\in I_k}z_{iv}\)。
2. 各 owner 计算 \(s_i^{(k)}=\sum_{v\in I_k}\exp(z_{iv}-m_i)\)；一次全局 SUM 得到 \(s_i=\sum_ks_i^{(k)}\)。本地完整概率坐标为 \(p_{iv}=\exp(z_{iv}-m_i)/s_i\)。缺片、过期版本或不同 normalizer 须拒绝，不能将缺项置零。
3. 计算本地投影梯度

\[
S_k=\frac1n(P_k-Y_k)^\top(H\Pi).
\tag{18}
\]

4. 全局 SUM 归约一个标量 \(q_k=\|S_k\|_F^2\)，得到 \(g^2=\sum_kq_k\)。所有 owner 使用相同 L、R 和 η，再提交 \(\Delta_k=-\eta S_k\)。不是平均局部范数，也不是每片独立剪裁。

精确算术与共同状态下，各 \(S_k\) 拼接后就是式 (3)，平方范数可加是因为参数坐标不重叠。各块还满足 \(\Delta_kA^\top=0\)，因此恰好得到中央单步的 Δ。**每片独立 softmax 不满足此恒等式。**

平均训练 CE 只需各 owner 另给 \(t_k=\sum_{i:y_i\in I_k}z_{i,y_i}\)。一并归约该标量后，

\[
F(W)=\frac1n\left[\sum_i(m_i+\log s_i)-\sum_kt_k\right].
\tag{19}
\]

逐行/逐任务风险需相应目标 logit 行信息；单个总和不能恢复尾部。更新后 CE 验收需要新的完整 forward/normalizer 归约，不得把更新前损失当作更新后结果。

## 8. 计算、存储与通信账目

以下是同步实现的代数成本模型，不是实测。完整批在内存，K 节点树形 reduce+broadcast、每数 b 字节时，一次含 ℓ 个标量的 all-reduce 总传输 \(2(K-1)\ell\) 个标量负载；不计报头、身份、确认、重传和拓扑差异。

| 项目 | 必需工作或负载 |
|---|---|
| Anchor 子空间 | 分解 A 或等价矩阵，建立共同秩/坐标，检查原约束残差，均属准备成本 |
| 投影特征 | row-space 基有 q=rank(A) 列时，\(H-(HQ_A)Q_A^\top\) 约需 O(ndq) 算术；不需存 d×d Π |
| 光滑上界 | 取得 \(\|H\Pi\|_{op}\) 或事先选定的可靠上界；分解和误差核对不能免费省略 |
| 本地 logits 与梯度 | dense 实现分别 O(nV_kd)，仍处理全部本地词表坐标和训练行 |
| 全词表 exp | 总共 nV 个指数，分片不消除目标所需词表工作 |
| 更新所需通信 | MAX(n)、SUM(n)、梯度平方范数 SUM(1)：总 payload \(2b(K-1)(2n+1)\) 字节 |
| 同时取得起点平均 CE | 标签 logit 总和并入 SUM，多 1 个数；总 payload \(2b(K-1)(2n+2)\) |
| 更新后平均 CE | 另算 logits/exp，MAX(n)、SUM(n+1)，增加 \(2b(K-1)(2n+1)\) payload，不含独立复核 |
| Full-batch 内存 | 每 owner 参数/梯度 O(V_kd)、logits/probability 工作块 O(nV_k)，另加共同特征/anchors/子空间 |
| 实际部署 | F32 materialization、完整 anchor 残差、greedy、源/数据身份、进程生命周期另计 |

按 b_row 行流式处理可减少 O(nV_k) 工作内存，但 softmax 每批需两次同步，最后另作全局 norm；总标量量级不变而延迟次数增加。所有批必须在相同 W 上累积梯度，不能中途更新仍称一次完整梯度。

H、A、labels、共同基、模型块和身份的分发，以及最初 hidden 提取，都是准备成本。起点 logits 未缓存时还须计算。分片 GEMM 形状、exp 和归约顺序可能改变舍入；中央等价是实数关系，不承诺异构硬件逐位相同。参数 owner 协同不独立建立 WAN 加速、异步正确性、隐私或恶意参与者容错。

## 9. 数据行分片的不同归并

若每个 worker 持有不同行 \(H_j,Y_j\) 及完整 W，本地 full-V softmax 不需要跨词表归一化。共同投影下

\[
S=\frac1n\sum_j(P_j-Y_j)^\top H_j\Pi.
\tag{20}
\]

这些贡献作用在同一批 V×d 参数坐标上，必须先求和；\(\|\sum_jS_j\|_F^2\) 含交叉项，不能以 \(\sum_j\|S_j\|_F^2\) 替代。直接实现通常需要归约 Vd 梯度标量，再取得全局范数。低秩/二维切分可另设计，但不能凭局部范数恢复同一步。

这里 \(S_j=(P_j-Y_j)^\top H_j\Pi/n\)，各分片使用共同的总 n。不是先把每个分片除以自身行数，再不加权求和。

另一方面，曲率上界的 feature Gram 确实可以按行相加：

\[
(H\Pi)^\top(H\Pi)=\sum_j\Pi H_j^\top H_j\Pi.
\tag{21}
\]

共同 Π 下归约这些 d×d 矩阵可获得全局 L；不能把词表/数据两种范数规则的区别误说成所有数据行统计都不可汇总。当前 CE 概率依赖 W，式 (21) 不消去每步标签梯度。若 anchors 自身分片，须建立联合行空间；分别使用本地保护投影或将投影简单相加，不等于式 (1)。

## 10. 结论范围与实施缺项

本文给出明确目标、方向、步长和退化分支的一次优化公式。在所声明的实数条件下，它使用真实训练标签，严格保持指定输出，并使平均训练 CE 的改变量具有有利符号。

仍需另外解决训练/保护几何导致的零空间不足、数值投影与梯度误差、F32 严格输出等式、全部原序列的 anchor 覆盖、训练尾部、未知标签、未见任务、backbone 扩展和网络效率。没有用已曝光验证失败挑选新的 R 或候选。实施前须固定输入身份、实际起点、所有 anchors、数值 R/精度/预算与评估规则，实施后保留真实误差、失败和完整成本。

从训练时间语义看，这是已知参数状态上的一次 \(W_{k+1}=W_k+\Delta\)。表达式解析可算不等于不用优化；完整梯度、谱/投影准备及部署也不是零成本。它没有由文本 input/output 识别未知 FBSDE 系数或全部权重。

## 11. 匹配原 AQ 改动预算：无需另选数值 R 的标准 PG 合同

本节改变约束中心：不另给“本次增量”选择半径，而要求相对 Parent 的总改动不超过已有 AQ。它是标准投影梯度的一次合同应用，不是新优化算法，尚未计算候选。

固定实际 AQ F32 头转为 F64 后的 W₀，以及同坐标 Parent 头 Wp；转换不改变原 F32 条目的精确实数值。A 使用原 AQ/direct 的8个目标轨迹 hidden 与32个保护 hidden，按原始字节绑定，不能用另一缓存替换。定义

\[
E_0=W_0-W_p,\quad Q=I-\Pi,\quad
W_c=W_p+E_0Q,\quad N_0=E_0\Pi,\quad R=\|N_0\|_F.
\tag{22}
\]

R 由已固定头与保护空间决定，没有新选超参数，数值尚未计算。W₀=Wc+N₀，E₀Q 与任意 N=NΠ Frobenius 正交。令

\[
\mathcal C=\{N:N=N\Pi,\ \|N\|_F\le R\}.
\]

在 W₀ 计算 G，S=GΠ，非退化时使用同一 L 和 η=1/L，取

\[
Y_{\rm step}=N_0-\eta S,\quad
N_1=\operatorname{Proj}_{\mathcal C}(Y_{\rm step}),\quad
W_1=W_c+N_1.
\tag{23}
\]

Y_step 已在保护空间，所以 Y_step≠0 时

\[
N_1=Y_{\rm step}\min\{1,R/\|Y_{\rm step}\|_F\}.
\tag{24}
\]

Y_step=0 时定义 N₁=0，避免除零；若 N₀≠0，此分支仍可能是合法非零更新，不应一概登记为无更新。

L=0、R=0 或 S=0 时直接返回 W₁=W₀：L=0 时训练目标在可动空间恒定；R=0 时可行 N 只有0；S=0 时 N₀投影保持自身。非有限输入/计算应拒绝而非换半径。即使 S≠0，球投影也可能返回 N₁=N₀，只有最终步非零才有严格下降。

**命题 3：相同 anchors、匹配原总预算及下降。** 精确模型中

\[
\boxed{W_1A^\top=W_0A^\top,\qquad
\|W_1-W_p\|_F\le\|W_0-W_p\|_F.}
\tag{25}
\]

令 dW=W₁−W₀=N₁−N₀，则

\[
\boxed{F(W_1)\le F(W_0)
-\left(1/\eta-L/2\right)\|dW\|_F^2
=F(W_0)-\frac L2\|dW\|_F^2.}
\tag{26}
\]

**证明。** N₁、N₀ 均满足 NAᵀ=0，所以 anchor logits 相同。正交分解给

\[
\|W_1-W_p\|_F^2
=\|E_0Q\|_F^2+\|N_1\|_F^2
\le\|E_0Q\|_F^2+\|N_0\|_F^2
=\|E_0\|_F^2.
\]

球投影最优性与 N₀∈C 给
\(\langle Y_{\rm step}-N_1,N_0-N_1\rangle_F\le0\)，即
\(\langle S,dW\rangle_F\le-\|dW\|_F^2/\eta\)。dW 属于保护空间，所以 \(\langle G,dW\rangle_F=\langle S,dW\rangle_F\)。代入受限光滑界 (6) 得 (26)。证毕。

此可行集合恰好对应同时满足 \(W'A^\top=W_0A^\top\) 与 \(\|W'-W_p\|_F\le\|W_0-W_p\|_F\) 的全部头：前一条件固定 Q 分量，后一条件由正交分解转为 N 的球约束，没有额外缩成任意小方向集合。投影步为零是该凸约束问题的一阶最优性，不表示 CE 为零、原权重已恢复或未见任务改善。

### 分片与 F32 的相应变化

词表 owner 可各自形成 E₀kQ、N₀k。在准备阶段用全局 SUM 得到 \(R^2=\sum_k\|N_{0k}\|_F^2\)；可同时归约原总预算平方。得到完整 softmax 和 S_k 后，各自形成 Y_step,k，再归约 \(\sum_k\|Y_{\rm step,k}\|_F^2\) 取得**共同球投影系数**，不是逐片投影到各自半径。S 的全局平方范数可与这一次标量归约同包，用于零方向判断。相较 §8，要另计初始化 R 的归约；若同时报告 g 和 Y_step 的范数，每次更新的最后归约含2个标量。所有状态仍必须来自同一 W₀/Parent/anchor 身份。

部署后的 \(\widehat W_1=W_1+E\) 只自动满足

\[
\|\widehat W_1-W_p\|_F\le\|W_0-W_p\|_F+\|E\|_F.
\]

所以精确的匹配预算并不会因 F32 写入而无条件继续成立。应按预先声明口径检查实际 F32 头相对 Parent 的范数及全部 anchor 分数；若门失败，保留失败，不能事后调半径。训练 CE 的量化界可在式 (13)/(14) 中将下降量替换为 \((1/\eta-L/2)\|dW\|_F^2\)。greedy 条件仍需 §6 每步 margin 与真实输入语义。

## 来源与查重身份

下列 Dec22 来源固定于 `9c6a95edc220021af828db888ba555263b9cc29f`，本轮所读本地副本逐字相同：

| 来源 | SHA-256 |
|---|---|
| S1 协方差保护头 | `3d063ef3d6cfbceb71b4a941665b2b9adb5cf6149425fddccf43bf943af2bbbf` |
| S2 直接序列保护头 | `09f18ff20999819ad7402d04570baac6d1d3116598b221a43345c07ecf617971` |
| S3 词表 owner 固定步 | `31f3059f3d92e2048cbd36fc8b8231644b2504a448163b0f280079668731bea4` |
| S4 共享 softmax 稳定性 | `5d44c42ad1c6a0d8d286be587bb208ed00af9f2931cbe3d491779849f0429530` |
| S5 协方差稳健与硬保留 | `6849a22087fa0c05da0701b6f7da9ea4322af1b11c1c0157953078462354fbf9` |

[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c6a95edc220021af828db888ba555263b9cc29f/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/theory/COVARIANCE_WEIGHTED_PROTECTED_HEAD_ZH.md
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c6a95edc220021af828db888ba555263b9cc29f/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/theory/DIRECT_SEQUENCE_PROTECTED_HEAD_ZH.md
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c6a95edc220021af828db888ba555263b9cc29f/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/theory/PEER_OWNED_VOCABULARY_FIXED_STEP_ZH.md
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c6a95edc220021af828db888ba555263b9cc29f/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/theory/SHARED_SOFTMAX_STABILITY_ZH.md
[S5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c6a95edc220021af828db888ba555263b9cc29f/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/theory/COVARIANCE_ROBUSTNESS_AND_HARD_RETENTION_ZH.md
[S6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c6a95edc220021af828db888ba555263b9cc29f/research/pft_boundary_solver_20261214/continuation_20261220/matched_readout_training/README_ZH.md
[S7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c6a95edc220021af828db888ba555263b9cc29f/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/task_tail_fit_v1/tail_field.py
[S8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c6a95edc220021af828db888ba555263b9cc29f/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/task_tail_fit_v1/run_fit.py
