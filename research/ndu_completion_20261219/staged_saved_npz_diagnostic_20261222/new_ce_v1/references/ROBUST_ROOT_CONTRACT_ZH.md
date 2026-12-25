# 固定训练 context 的 root NDU 稳健验收：最小后继合同

## 1. 冻结对象与目标

本稿是 SOURCE ONLY 数学合同；没有模型、exp/log 数值、rank、LP 或新资格执行，不改旧 USPS 拒绝结果。候选方向、步长和权重集合只使用原 512 个训练 context；USPS 是已曝光的外部分布复测，不能用它调本合同，也不能改称新 holdout。三个 seed 分别验收，不用 pooled 值掩盖任何单 seed 失败。

固定 N=512、同一顺序的原训练 ID/输入/target/label、完整 baseline 模型身份、一个事前固定 candidate 身份，以及两端实际完整 320 历史叶的整数 q+ 律。记端点 a∈{0,1}，qᵃᵢℓ=nᵃᵢℓ/2²⁰⁸，n≥0 且每行和为 2²⁰⁸。净 reward Rᵃᵢℓ 是原 scorer 实际存储的有限 binary64 字值所表示的精确实数；不从质量均值减费用均值重建 reward。

context 权重 μ 在输入揭示前给定，两端使用同一个 μ，且 μ 不受候选动作改变。风险偏好 η=5 保持原值。目标是
\[
m_i^a=\sum_\ell q^a_{i\ell}e^{-5R^a_{i\ell}}>0,\quad
M^a(\mu)=\sum_i\mu_i m_i^a,\quad
U^a(\mu)=-\tfrac15\log M^a(\mu).
\]
这是 root utility，不是 \(\sum_i\mu_i[-\log m_i^a/5]\)。候选的稳健目标为 \(G=\inf_{\mu\in\mathcal P}[U^1(\mu)-U^0(\mu)]\)；只给出验收证书，不声称参数空间上的凸性、全局最优或一定存在正步。

另设 Qᵃᵢ、Eᵃᵢ、Kᵃᵢ 分别为实际 q+ 下质量、原 target 加权像素误差、selected-path Linear MAC 的期望。Q/E 先把每个保存 F64 转精确 Fraction 再加权；K 使用整叶 MAC。模型枚举、role copy、反向与证书计算开销另记，不能放进 K 冒充单路径费用下降。质量和像素门不因费用节省而重定义。

## 2. 任意固定有限支持集合的必要充分条件

令 \(d_m=m^1-m^0\)，\(\Delta Q=Q^1-Q^0\)、\(\Delta E=E^1-E^0\)、\(\Delta K=K^1-K^0\)，并记 \(h_{\mathcal P}(d)=\sup_{\mu\in\mathcal P}\mu\cdot d\)。对非空 \(\mathcal P\subseteq\Delta_{512}\)，由 log 的单调性，
\[
\forall\mu\in\mathcal P:\ U^1(\mu)\ge U^0(\mu)
\quad\Longleftrightarrow\quad h_{\mathcal P}(d_m)\le0.
\]
质量、像素和 MAC 的严格非劣合同分别为
\[
h_{\mathcal P}(-\Delta Q)\le0,\qquad
h_{\mathcal P}(\Delta E)\le0,\qquad
h_{\mathcal P}(\Delta K)\le0.
\]
它们是在整个集合上成立的各自硬约束，不是把四项折成一个平均分。任意指定增益 g 的 root 条件等价于 \(h_{\mathcal P}(m^1-e^{-5g}m^0)\le0\)。若 \(\mathcal P=\Delta_{512}\)，四条件分别退化为每个 context 的矩差/指标差符号条件；因此全单纯形保证需要逐 context 非劣，单独均值通过不够。

## 3. 最小可直接实现的分布集合

本稿提出仅依赖 N 的固定值 \(\varepsilon=1/512\)，在任何新验收计算前锁定；这不是已执行实验的参数。取 uᵢ=1/512，
\[
\mathcal P_\varepsilon=\{(1-\varepsilon)u+\varepsilon\nu:\nu\in\Delta_{512}\}
=\{\mu:\sum_i\mu_i=1,\ \mu_i\ge511/262144\}.
\]
它有 512 个明确顶点 \(\mu^{(j)}=(1-\varepsilon)u+\varepsilon e_j\)，包含原均匀权重，但不等于全单纯形。该集合对任意向量 d 的支持函数精确为
\[
h_{\mathcal P_\varepsilon}(d)=(1-\varepsilon)\overline d+\varepsilon\max_i d_i.
\]
证明是 \(\nu\cdot d\le\max_i d_i\)，在最大坐标的点质量上取到。等价的最小对偶证书是一个标量 t，核全部 \(t\ge d_i\)，再核 \((1-\varepsilon)\overline d+\varepsilon t\le0\)；取 t=max d 达到等号，不需实际 LP 求解器。三个硬指标可直接消费保存精确差值。

零步对所有非劣门可行，但不能通过 root 严格提升。原 proposal 或 E96 方向可继续只作为训练域候选产生器；此额外验收不使原连续梯度自动成为整数 q+ 梯度，也不提供未证明的余项界。若没有通过者，保留拒绝或未决；不能用已看 USPS 再选 ε/半径/seed。

## 4. Root 严格提升的有限证书与向外舍入

对每个顶点定义 \(M_j^a=(1-\varepsilon)\overline{m^a}+\varepsilon m_j^a\)。任意 μ 的比值 M¹/M⁰ 是各顶点比值 \(r_j=M_j^1/M_j^0\) 的正分母加权平均，故
\[
G=-\tfrac15\log\max_j r_j.
\]
若保存的向外区间 \(m_i^a\in[\ell_i^a,u_i^a]\) 满足所有 \(\ell_i^0>0\)，以精确有理数计算
\[
r_U=\max_j\frac{(1-\varepsilon)\overline{u^1}+\varepsilon u_j^1}
{(1-\varepsilon)\overline{\ell^0}+\varepsilon\ell_j^0}.
\]
则 \(r_U<1\) 给出整个集合上的严格证书
\[
G\ge-\tfrac15\log r_U\ge\tfrac15(1-r_U)>0.
\]
最后一步来自 log x≤x−1。因此最小主门可以只用保存 moment 区间、Fraction 加乘除与比较，不新增 exp/log；如另报告更紧 log 区间，必须保持原向外舍入和实际费用。r_U≥1 仅表示该包络未证严格通过，不自动证明真实退步。

硬指标如有区间，分别使用 \(d_Q=-\Delta Q_{\rm lo}\)、\(d_E=\Delta E_{\rm hi}\)、\(d_K=\Delta K_{\rm hi}\) 作上述支持函数的上界；精确 Fraction 记录可作零宽区间。禁止先用 F64 相减再当精确差。moment 和 r 无量纲；root 下界是 reward 单位，η 是其逆单位；Q/E 沿原指标量纲，K 是每次所选路径的期望 Linear MAC，不能相加混门。

每 seed 最多枚举 512 个 ratio 顶点和 3 个硬指标支持函数即可验本合同，三 seed 全部独立要求 root 严格和三硬门。原来源/完整闭包/实际 Armijo 等其他门仍保留；本稿没有实际运算次数或墙钟结果。

## 5. 与已存原件的最薄接口

固定父 source/staged_root.py 的 _ce_row 已在完整 CE_TRACE 行保存 seed/input_index/identifier，以及 endpoints.baseline/candidate.root_mixture_row_moment 的 lo/hi/denominator_power；同项含 reward/numerator payload 身份。source/staged_metrics.py 的 metrics.expected 与 paired expected_deltas 保存 Q/E/K 的精确分数，完整原 input/endpoint/array 身份仍须对应。

故仅对实际保存了两端全部 512 完整 CE 行的候选，可直接读原 moment 区间，不重算模型或指数。只保存 per-context CE 区间时，可用 \(m_i\in[\exp(-5\,CE_{i,\rm hi}),\exp(-5\,CE_{i,\rm lo})]\) 向外转换，但这是新增有界计算，应另预声明费用；绝不能用“平均条件 CE”反推 root moment。

若 cheap 硬门已失败、原 staged 入口根本未计算 CE，则 root 记录仍是 unknown/null；可以据硬门拒绝，不得补造完整 root 通过。若之后确要从保存 reward/law 求缺失矩，需新的明确保存值任务；本稿没有执行它。原 interval_math 的 160 bit dyadic、exp 参数域及正下界规则不变，缺行/宽区间/缺身份均不伪装成功。

## 6. 更一般多面体与可复核上界

若未来另行预先固定非空多面体 \(\mathcal P=\{\mu\ge0:1^\top\mu=1,A\mu\le b,C\mu=c\}\)，任意有理数 \(y\ge0,z,t\) 满足 \(A^\top y+C^\top z+t1\ge d\)，就有 \(h_{\mathcal P}(d)\le b^\top y+c^\top z+t\)。完整保存这些等式/不等式给出弱对偶证书；在可行且有限的线性问题上通常的 LP 强对偶给最优值相等。须另有可行 μ，不能把空集合当保证。此段不授权新 LP 或用 USPS 决定 A/b/C/c。

若只知 \(TV(\mu,u)=\tfrac12\|\mu-u\|_1\le\tau\)，则
\[
\mu\cdot d\le u\cdot d+\tau(\max d-\min d).
\]
这是通用上界，不声称任意有限 simplex 的 TV 球都恰好取到；不再乘一个 512。若每个端点在全部已声明支持上都有共同 reward 区间 [a,b]，则单端 root 变化至多 \(\log(1+\tau(e^{5(b-a)}-1))/5\)，两端 gain 与均匀参照的差至多其两倍。该范围前提不能由少数已访问叶或新输入的猜测代替。

## 7. 三个手算反例与可证边界

反例 A（条件均值替代失败）：两个等权 context，baseline moments=(1,1)，candidate=(5/4,19/25)。平均条件 CE 的 gain 为 \(\log(20/19)/10>0\)，但 root gain 为 \(-\log(201/200)/5<0\)。每种复制 256 次即有 512-context 版本。这是符号反例，没有运行 exp/模型。

反例 B（均匀改善不等于本集合稳健改善）：baseline 所有 moments=1；candidate 一个 context 的矩差 a=300b，另 511 个为 −b，b=1/10000。均匀矩差是 −211b/512<0，因此均匀 root 严格提高；本集合最坏顶点矩差分子为 \(1023\cdot300-511^2=45779>0\)，分母 512²，故权重扰动后 root 反而下降。该例说明 proposed ε 的门具有新增内容，不是原均值门换名。

反例 C（新域不受有限支持保护）：仅由这 512 个 context 的表格出发，可以构造两套条件对象，在表内律和 reward 完全相同，在支持外某 x* 上却严格有优劣，即使都限制在共同有界 reward 范围内。有限支持证书不能区分它们，集中在 x* 的新分布仍可退步。这里不声称固定 scorer 的损失幅度无界，也未构造或运行实际神经网络反例。即使证明整个 \(\Delta_{512}\) 上逐 context 非劣，也不能推出新 USPS 输入域非劣；仍需额外、尚未给出的跨输入覆盖/正则性/分布关系假设。

因此此后继合同能严格解决“同一有限训练支持、context 权重改变”的验收问题；它不把旧 USPS 失败变为成功，也不声称泛化、真实全模态生成或生产接线已经完成。
