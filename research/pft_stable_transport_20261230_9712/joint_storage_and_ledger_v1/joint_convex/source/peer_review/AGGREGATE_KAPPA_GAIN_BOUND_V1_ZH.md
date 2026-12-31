# 由全域 slack 聚合量修正旧 selector 的理想下界

本记录独立核对 root 提出的修正公式。只推导固定数学对象上的结论，不读取数组、不执行 solver，不把违反支配的旧下界原样标成完整 κ 族下界。

## 命题与证明

固定同一 a₀/a₁/v/w、c=‖w‖²>0、完整精确 Gram、hⱼ(u)=max(0,仿射 floor)，域 D=(0,1]。记 g=‖v‖²>0、ℓⱼ=−wⱼ⟨a₀+ua₁,v⟩/g，旧 selector 目标 F_h(u)=G(u,h(u))，完整 κ 族值函数 φ(u)=minκ≥h(u)G(u,κ)。

假设已有同一对象的全域下界 L_old≤F_h(u)，并通过精确全域审计知道：只有集合 J 中的列可能违反 hⱼ≥ℓⱼ，V=|J|；所有列、所有 u∈[0,1] 的 slack 均不小于 s。s 可以是精确全域最小值，也可以是更保守但已证明的共同下界。令 S=max(0,−s)，则

\[
0\le F_h(u)-\varphi(u)
=g\sum_j(\ell_j(u)-h_j(u))_+^2
\le gVS^2=: \overline\Delta,
\qquad L_{all}=\max(0,L_{old}-\overline\Delta)\le\inf_{u\in D,\kappa\ge h(u)}G(u,\kappa).
\]

证明：第 j 列配方为 g(κⱼ−ℓⱼ)² 加 κ 无关项。hⱼ≥ℓⱼ 时旧值已最优，收益为 0；hⱼ<ℓⱼ 时最优 κⱼ=ℓⱼ，收益恰为 g(hⱼ−ℓⱼ)²。对列求和得到等式，head 完全抵消。J 以外已证全域支配，收益恒为 0；J 内各列 (ℓⱼ−hⱼ)₊≤S，分别上界再相加给 gVS²，不要求它们在同一个 u 达到最差值。最后 φ≥F_h−Δbar≥L_old−Δbar，再用目标非负即可。

[0,1] 的 slack 检查可用于正域 D，因为 h 和 ℓ 在 0 连续；目标在 0 仍无定义。若只审计 [umin,1]，修正也仅在该域有效，必须另有 head 截断证明才能成为全正域下界。

## 退化、绑定与范围

g=0 时 PSD 使 cross=0、F_h=φ，直接取 Δbar=0，不计算 ℓ 的除零式。V=0 或 s≥0 时同样取 0。实际 s<0 时 g·V·s² 与通式一致。

g 必须来自同一 coefficient archive 的 exact ‖v‖²。公开 uniform 结果中的这个数可以复用，但须核对 source/parent/coefficients 身份、完成状态及输入绑定。L_old 必须是同一 gauge、C/D/w 和完整 Gram 的旧理想 selector 下界，不能是实际 F32 更新能量。V 必须覆盖所有可能违反的列，不能用抽样数量。

原 `old_ideal_lower_transferred_to_all_feasible_kappa` 仍保持 false。本命题给出带明确扣减项的另一条新下界。它可以只对已绑定精确标量做聚合计算，不增加 NPZ/solver；仍须给实际聚合记录冻结输入 SHA、精确比值、公式、成本与范围。本文不冒充该次实际记录。

## 不需要新求解的附带位置界

若同一对象有正域可行点 x 及精确旧值 B=F_h(x)，完整值函数 2c 强凸且 φ(x)≤B，故唯一极小点 u* 满足

\[
|x-u_*|^2\le(B-L_{all})/c.
\]

B 必须与 x 对应：旧 solver 的上界对应其原有理点；存储 u 的 ideal proxy energy 对应该 F64 u 的确切实数。不能把实际 F32 更新范数替代 B，也不能把一个点的上界配给另一个点。此界只定位理想标量最优点，不扩张为实际存储权重的最优性。
