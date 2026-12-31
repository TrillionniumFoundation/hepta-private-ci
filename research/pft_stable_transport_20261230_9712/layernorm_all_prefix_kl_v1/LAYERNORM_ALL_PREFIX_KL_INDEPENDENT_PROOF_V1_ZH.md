# 仿射 LayerNorm 的全前缀 KL 包络：独立证明

**条件。** 以下 wᵢ 是相对同一 baseline 的读出行增量；w₀=0 代表至少一个真实未编辑词表行，其他未编辑行可合并为它。令 Γ=diag(γ)、β 为固定有限实参数，P=I−11ᵀ/d，d≥2；两个模型 body 相同，使用相同温度 τ>0、相同合法前缀和精确 softmax。只讨论 KL 风险，不把它改称任务错误率。

## 1. LayerNorm 几何与精确振幅 supremum

精确 LayerNorm 令 μ=mean(x)、s²=‖x−μ1‖²/d，
\[
z=(x-\mu1)/\sqrt{s^2+\epsilon},\quad h=\Gamma z+\beta,\quad\epsilon>0.
\]
故 1ᵀz=0，‖z‖²=ds²/(s²+ε)<d。反过来，任意 1ᵀz=0、‖z‖²<d，取 x=c1+√[ε/(1−‖z‖²/d)]z 即能得到该 z。因此 LayerNorm 本身在无约束有限 x 上的像是这个相对开球；**固定 body 的前缀可达集合只是其子集**。

写增量 δᵢ(z)=wᵢᵀh，vᵢⱼ=wᵢ−wⱼ，cᵢⱼ=vᵢⱼᵀβ，aᵢⱼ=PΓvᵢⱼ。由于 z=Pz，
\[
\operatorname{osc}\delta(z)
=\max_{i<j}|c_{ij}+a_{ij}^{T}z|.
\]
在闭球上，Cauchy–Schwarz 给 |c+aᵀz|≤|c|+√d‖a‖；a≠0 时沿 ±a 的边界方向取等号。开球可沿该方向趋近，因此
\[
\boxed{\ \sup_z(\operatorname{osc}\delta(z))^2
=\max_{i<j}\left(|v_{ij}^{T}\beta|+\sqrt d\,\|P\Gamma v_{ij}\|_2\right)^2
=:M^2.\ }
\]
有限个 pair 的 max 与 sup 可交换，且 oscillation 非负，故平方步骤合法。开球上的 supremum 不一定由有限输入达到；若控制最大值的项 a=0，也可能达到。固定 body 未必能趋近 extremizer，所以等式只对上述完整几何集合声称 sharp。若 Γ 不是对角矩阵，公式必须改为 PΓᵀv；即使 Γ 对角，也不能一般把 PΓ 换成 ΓP。β 项不能丢弃。

## 2. 无 iid 的 KL 与前缀分布界

在任意合法前缀 c 上令 p=softmax(ℓ/τ)、q=softmax((ℓ+δ)/τ)。直接恒等式和 Hoeffding 引理给
\[
D_{\rm KL}(p\|q)
=\log E_p e^{\delta/\tau}-E_p(\delta/\tau)
\le\frac{(\operatorname{osc}\delta)^2}{8\tau^2}
\le\frac{M^2}{8\tau^2}.
\]
该 1/8 可直接证明：ψ(t)=log Eₚ exp(tδ/τ) 的二阶导是倾斜分布下的方差，至多 (osc δ)²/(4τ²)（以区间中点作中心）；积分 ψ(1)−ψ(0)−ψ′(0)=∫₀¹(1−t)ψ″(t)dt 即得上式。对 q 与 −δ 同理得到反向 KL 的同一上界。任何前缀分布 μ（包括相关、自适应或对抗选择）均满足 E_μ KL≤M²/(8τ²)，不需要 iid。固定 T、相同初始提示分布的自回归过程，还可由 KL 链式法则得到序列 KL≤T M²/(8τ²)；这不是无需条件的任意停止时间结论。

**tightness 仅指振幅包络。** 原 p 的概率质量会影响 KL；振幅 sharp 不意味着该模型的 KL 达到 M²/8。例如 τ=1、两点等概率且增量为 ±r/2 时，KL=log cosh(r/2)，不能仅凭振幅等于 r 就断言 KL=r²/8。τ=1 才是题述的 /8。

## 3. 应用于 Pythia 前须核的参数与原生边界

须绑定实际 d、最终 LayerNorm 的 γ/β 原字节、ε>0、沿全部 hidden 维按 d 取方差的定义，以及特征确实是该 LayerNorm 之后、线性 head 之前；确认实际行增量、词表 row ID 与未编辑行。若编辑 head bias，cᵢⱼ还要加 Δbᵢ−Δbⱼ。还须确认非 head 参数、输入/输出 embedding 的实际共享关系、eval/dropout、tokenizer/位置规则与温度一致；配置名称本身不足以证明 fixed body。

这些条件本轮未对 checkpoint/数组核验。普通 FP32 LayerNorm 输出不能直接当作精确满足本几何的 h。若原生两模型温度缩放前的有效 logit 增量为 δ+e，且对所有合法前缀严格证明 osc(e)≤η，则精确 softmax 作用于这些原生 logits 的 KL 至多 (M+η)²/(8τ²)；若只知 ‖e‖∞≤εe，可取 η=2εe。e 必须包含 LayerNorm、body 差异（如有）、head 与存储造成的实际增量误差。若还把原生 softmax/log 的数值输出当作分布或 KL，需另包围其误差，不能令它自动为零。样本最大残差不能代替上述全前缀界。

未来计算 M 的严格上界需要 γ/β/w 身份及有向范数/平方根包围；无需依赖 iid 样本，但本页没有读取这些参数或计算任何实际 M。空编辑集取 M=0。
