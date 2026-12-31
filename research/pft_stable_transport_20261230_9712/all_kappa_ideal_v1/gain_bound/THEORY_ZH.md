# 支配失败后的完整 κ 族全局加性修正界

日期：2026-12-30，America/New_York。固定 a0、a1、v、w、所有 floor 线及 parent，采用联合 κ 理论的同一目标 F(u,κ)，0<u≤1。记旧 selector 目标 F_h(u)=F(u,h(u))，完整可行族值函数 φ(u)=min_{κ≥h(u)}F(u,κ)。

## 1. 精确逐点收益

若 g=‖v‖²>0，令 ℓ_j(u)=−w_j⟨a0+ua1,v⟩/g。逐列配方和 κ*_j=max(h_j,ℓ_j) 给出

$$F_h(u)-\varphi(u)=g\sum_j\bigl(\ell_j(u)-h_j(u)\bigr)_+^2.$$

这是两个目标在同一个 u 的精确差；head 项完全抵消。若 ℓ≤h，该列收益0；若 ℓ>h，收益恰是 g(ℓ−h)²。若 g=0，PSD 使对应交叉项为0，两目标完全相同。

## 2. 全域上界与下界迁移

精确支配审计已在 [0,1] 的全部真包络折点及端点求得每列

$$s_j=\min_{u\in[0,1]}\{h_j(u)-\ell_j(u)\}.$$

令 s=min_j s_j，V=#{j:s_j<0}。对所有0<u≤1，只有这 V 列可能产生收益，每列正收益因子不超过 max(0,−s)，所以

$$0\le F_h(u)-\varphi(u)\le\overline\Delta=gV\max(0,-s)^2.$$

这不要求所有列的最坏点出现在同一个 u；独立取最大值只会放松收益上界。若保留逐列数据，还可用更紧的 gΣ max(0,−s_j)²。本轮只采用已公开的聚合 s 和 V，避免额外解码或公开逐列向量。

若此前已严格证明 L_h≤inf F_h，则

$$L_{\rm all}=\max(0,L_h-\overline\Delta)\le\inf_{0<u\le1}\varphi(u).$$

旧 selector 中的任一可行点仍是更大族的可行点，因而它的既有理想目标值上界仍可作为完整 κ 族的上界。这里没有宣称旧 selector 处处最优，也没有把已失败的全域支配标志改成通过。

## 3. 来源和计算范围

本实例的 κ 审计结果为 domination_violated，V=201；另563列在全域支配。其 min slack 是精确有理数。g 从已通过 uniform 审计的 exact squared_norms.v 读取；该审计独立从同一 F64 v 重算平方和。两份结果须有相同完整 parent、十项 artifact identity、c、旧 L、来源身份与全正域覆盖；任一不一致即停止。

新记录将原 min slack、V、g、旧 L、修正量和 L_all 保存为完整有理数及向外十进制。全域修正仅为几次有理运算，不能冒称新模型训练、优化器运行、NPZ 解码或新权重。两份原结果的字节和旧 false/null 标志保持不变。

该 L_all 覆盖固定 basis 的全部理想可行 κ。若要推到浮点存储族，必须另接允许任意 κ 的统一存储误差证明；旧 minimal-floor 存储误差界不能直接扩域。控制能量、参数平方范数和实际运行成本仍分别记录。
