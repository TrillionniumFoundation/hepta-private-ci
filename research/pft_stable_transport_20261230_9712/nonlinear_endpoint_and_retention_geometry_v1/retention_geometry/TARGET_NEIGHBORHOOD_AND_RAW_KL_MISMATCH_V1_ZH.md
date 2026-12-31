# 目标编辑的必然影响邻域与 raw-logit / KL 度量差别

## 1. 坐标合同与必要范数

固定 body、特征映射 h、D∈R^{r×d}。J∈R^{V×r} 将编辑行按固定索引零填入词表：其列是互不重复的标准基向量。因此 δz(h)=JDh，且 ||Jv||∞=||v||∞。本线 r=3；D 可以是新旧存储 F32 行的精确实数差，不能先把差重新舍入为 F32。

令 a=Jᵀ(e_t−e_c)，目标增量 aᵀDh_T≥b>0，保护门 ||JDh_P||∞≤ε，ε≥0。b、ε 均先用温度缩放前 raw 单位。若要求新 margin≥γ，则 b=γ−(z_t⁰−z_c⁰)，它是差的增量，不是新 margin 本身。a 在两个 token 均可编辑时有两个非零单位坐标，一个可编辑时有一个，均不可编辑时为零。

J 的合同不可省略。任意 J 只由物理保护门通常可得 |(e_t−e_c)ᵀJDh_P|≤2ε，不能直接用 ||a||₁ε。反例 J=I₂/2、D=(1,−1)ᵀ、h_T=h_P=1、ε=1/2、b=1：目标与保护同时成立，但 ||a||₁ε=1/2<b。下述公式采用零填入合同；一般 J 应代入有依据的物理 contrast 上界。

记 c_ε=||a||₁ε、v=h_T−h_P。保护给出 |aᵀDh_P|≤c_ε，因此
\[
b-c_\varepsilon\le a^\top Dv
 \le |a^\top Dv|\le\|a\|_2\|D\|_F\|v\|_2.
\]
当 a≠0、v≠0，
\[
\boxed{\|D\|_F\ge
\frac{(b-\|a\|_1\varepsilon)_+}{\|a\|_2\|h_T-h_P\|_2}.} \tag{1}
\]
这是必要条件，不是全部编辑约束的充分条件。a=0 与 b>0 不相容；h_T=h_P 时必须 b≤c_ε，否则无解，成立时不给正下界；||D||F≤τ=0 强制 D=0，与目标不相容。不得在这些情形除零。b≤c_ε 只使本式下界为零，不保证可行。

## 2. 完整 SPD 代价

按列展开 x=vec(D)，固定完整 SPD 矩阵 M，定义 ||D||M=√(xᵀMx)，令 f=vec(a vᵀ)。则 fᵀx=aᵀDv，加权 Cauchy–Schwarz 给出 f≠0 时
\[
\boxed{\|D\|_M\ge
 \frac{(b-c_\varepsilon)_+}{\sqrt{f^\top M^{-1}f}}.} \tag{2}
\]
f=0 按零方向分支处理。M 的跨行、跨特征耦合必须保留；能量预算 xᵀMx/2≤E 对应范数半径 √(2E)，不能混用。

## 3. 必然失败的开邻域

设 a≠0、τ>0、g=b−c_ε>0，且目标可行 D 满足 ||D||F≤τ。若
\[
\|h-h_T\|_2<R,\qquad R=\frac{g}{\|a\|_2\tau},
\]
则 aᵀDh≥b−||a||₂τ||h−h_T||₂>c_ε，故 **开球内每个特征均有 ||JDh||∞>ε**。球面只有非严格下界，不能声称整个闭球严格失败。r=d=1、a=1、D=τ、h_T=b/τ、h_P=ε/τ 的球面点恰好保护等号成立。

更一般地，若应全部保护的特征集合的闭包包含 h_T，有限 D 的连续性在 g>0 时就排除了全保护。只删除目标点而保留任意近的保护点不能消除此冲突；此闭包结论不依赖事先给定 τ。

完整 M 的预算 ||D||M≤τ_M>0 对应失败开椭球
\[
v^\top H_av<(g/\tau_M)^2,\quad
H_a=(I_d\otimes a)^\top M^{-1}(I_d\otimes a),\quad v=h-h_T.
\]
a≠0 时 H_a 为 SPD；推导与式 (2) 相同，保留全部跨块代价。

对真实父前缀特征分布 μ，确定性集合包含关系给出
\[
\Pr_\mu\{\|JDh\|_\infty>\varepsilon\}\ge\mu(B(h_T,R)).
\]
这条关系本身不要求 D 与样本独立；但数值概率下界必须有真实 μ 的球质量或合法统计下界。32 个已曝光/拟合前缀不自动提供总体质量。h_T 属于 μ 的拓扑支撑可保证每个正半径球有正质量，仍不提供其数值。多目标只能使用失败球的**并集**质量，不能把重叠球质量直接相加；已知互不相交部分才可相加。

## 4. KL 对稀有编辑行的不同权重

固定正温度 ϑ，令 p=softmax(z/ϑ)、q=softmax((z+δz)/ϑ)，s=δz/ϑ。有限 logits 保证 p_i>0。直接代入 q_i=p_i e^{s_i}/Z 得
\[
\mathrm{KL}(p\|q)=\log Z-\sum_i p_i s_i,\qquad
Z=\sum_i p_i e^{s_i}.
\]
用 log Z≤Z−1，若仅编辑集合 I 上 s_i 可非零，则
\[
\mathrm{KL}(p\|q)
 \le\sum_{i\in I}p_i(e^{s_i}-1-s_i).
\]
若 |s_i|≤L、L≥0，凸函数 e^s−1−s 在 [−L,L] 的最大值位于端点；正端更大，因为端点差为 2(sinh L−L)≥0。因此
\[
\boxed{\mathrm{KL}(p\|q)\le
 m(e^L-1-L),\qquad m=\sum_{i\in I}p_i.} \tag{3}
\]
L=0 给零。此为父到新分布的 KL 方向；没有借此声称同一 m 控制反向 KL。稀有质量 m 必须来自该前缀的父分布，不能用一批前缀的平均 m 代替未经控制的总体界。native 版本应用本式还须确认 outside 的实际位移为零，否则额外坐标的项不能删去。

### 两 token 的确切区分例

固定 ϑ>0、ε≥0，取 L>ε/ϑ。令 p=(1−r,r)，0<r<1/(1+e^L)，只给第二个 token 的 raw logit 增加 Δ=ϑL。可取父 logits 为 (0,ϑ log(r/(1−r)))，每个 r>0 都是有限值。

raw 门恒失败，因为 Δ>ε；argmax 仍是第一个 token，因为 r e^L<1−r；而
\[
0\le\mathrm{KL}(p\|q)
=\log(1+r(e^L-1))-rL
\le r(e^L-1-L)\longrightarrow0
\quad(r\downarrow0).
\]
因而任意小 KL 与 argmax 保持可以同时出现，并不推出逐坐标 raw 门通过。这个例子用于区分保持度量，不声称同时实现了另一项指定目标，也不是当前实际失败的归因。固定 L 是归一化位移；若 L 改用 raw 单位，所有指数必须相应除以 ϑ。

## 5. 带有已验证 native 误差的必要条件

用 c=e_t−e_c 表示物理对比，δz_nat 表示新旧 native 输出作为实数读取后的差。假设已验证
\[
c^\top\delta z_{\rm nat}(h_T)\ge b_{\rm nat},\qquad
|c^\top(\delta z_{\rm nat}(h_T)-JDh_T)|\le\eta_T.
\]
则理想目标增量至少为 b_nat−η_T。对保护点，只需明确每个编辑坐标的误差
\[
r_j(h_P)=(J^\top\delta z_{\rm nat}(h_P))_j-(Dh_P)_j,\quad
|r_j(h_P)|\le\eta_{Pj},
\]
以及实际保护门 ||δz_nat(h_P)||∞≤ε。于是
\[
a^\top Dh_P\le\|a\|_1\varepsilon+\sum_j|a_j|\eta_{Pj}.
\]
因此式 (1)、(2) 的正部分分子可替换为
\[
\boxed{g_{\rm nat}=
b_{\rm nat}-\eta_T-\|a\|_1\varepsilon-\sum_j|a_j|\eta_{Pj}.} \tag{4}
\]
分母与零方向分支不变。η_T 必须包含物理目标/竞争对的完整误差；若其中有 outside 坐标，不能遗漏其误差。式 (4) 的保护推导只用编辑坐标误差，和式 (3) 删除 outside 项所需的 outside 实际不变，是不同条件。

要把式 (4) 变成整邻域失败结论，η_Pj 必须在该邻域有统一有效上界；单点残差只支持单点必要条件。32 条实测误差不能升级为总体或全前缀 η。本稿没有假定 torch 存在已知的统一 γ_d 误差常数。ϑ≠1 时，式 (4) 仍按 raw 单位使用；转入 KL 时再统一除以 ϑ。

## 6. 下一轮预筛的用途与当前证据边界

固定并公开父模型/特征版本、编辑行 J、目标与竞争、raw 目标增量 b、保护 ε、信赖域 τ 或 M 后，可以在求解前使用式 (1)/(2) 排除不相容的目标—保护—范数组合。严格小于失败半径的候选保护特征可直接标记为必然风险；球面、零分子、未知 native 误差不得误判为已证明失败。此预筛不承诺给出可行解、最小范数解或全模型编辑方法，也不把观察过的测试点重新命名为新留出。

真实背景来自固定提交 a595a8cf93ef0ee04e141a52bad09b6bea21b979 的新数组独立审计：两候选新32严格门均为 0/32，argmax 均保持 31/32；教师 margin 12/12 通过。这里仅只读其 README 和 ROOT_ACTUAL_REVIEW 原文，不重解码数组、不重复审计。这些负结果与“raw 门、argmax、KL 不是同一指标”相容，但本稿**没有**计算实际目标—保护特征距离、球质量或统一 native 误差，故不能宣称它们已经解释了该实际失败。

固定来源：
- https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a595a8cf93ef0ee04e141a52bad09b6bea21b979/research/pft_stable_transport_20261230_9712/kl_raw_array_audit_v1/README_ZH.md
- https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a595a8cf93ef0ee04e141a52bad09b6bea21b979/research/pft_stable_transport_20261230_9712/kl_raw_array_audit_v1/ROOT_ACTUAL_REVIEW_V1.json

保留原 1/5000 raw 接受门及其失败结论；不能事后以 KL 或 argmax 摘要替换该门。本稿是固定线性几何、Cauchy–Schwarz 与 log 上界的专门化，不主张新的基础数学发现。完成的是纯推导、公开记录读取与字节身份工作；没有数组、模型、求解器、进程、云、资格或新候选执行。
