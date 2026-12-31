# 任意可行 κ 的存储能量子水平集与统一舍入界

状态：条件定理与参考 exact 接口；尚未实例化实际全可行 κ 下界。日期：2026-12-30（America/New_York）。

## 1. 问题、输入与结论范围

固定已绑定的 binary64 向量 $a_0,a_1,v\in\mathbb R^d$、$w\in\mathbb R^m$，所有字按其精确实数值解释。固定选中父 body 行 $B\in\mathbb R^{m\times d}$ 与父 head 子向量 $b\in\mathbb R^m$ 是实际存储的 binary32 字；加父值时精确提升至 binary64。尤其，$w$ 是有效方向，**不等同于父存储 head $b$**。本证明没有假设 $a_0,a_1,v$ 正交。

设固定可行下限

$$h_j(u)=\max\{0,\max_i(6-C_{ij}-uD_{ij})\}.$$

本次将原来的单值选择器 $\kappa=h(u)$ 扩展为所有 $\kappa\ge h(u)$。理想量为

$$a(u)=a_0+ua_1,\quad X(u,\kappa)=a(u)w^\top+v\kappa^\top,$$
$$q(u)=(u^{-1}-1)w,\qquad F(u,\kappa)=\|X(u,\kappa)\|_F^2+\|q(u)\|_2^2.$$

实际存储域 $\mathcal D_{\rm all}$ 只包含 $u\in(0,1]$ 为有限 binary64、$\kappa\ge h(u)$ 且下述固定流水线全部中间量与输出有限的点。$\kappa$ 可以是实数；其进入外积前执行一次 $R_{64}$。不计入 overflow、NaN、预算中止或未完成点。不是所有任意 binary32 权重的最优化问题。

其余 body/head 行与另外八个参数字段按原约定保持。本文的数值能量证明不替代这些字段的逐位身份检查，也不从理想 floor 推出存储图的输出概率。

固定流水线（分别乘加、无 FMA、渐进下溢）是

$$\widehat a=R_{64}(a_0+R_{64}(ua_1)),\quad \widehat\kappa=R_{64}(\kappa),$$
$$P_0=R_{64}(\widehat a w^\top),\quad P_1=R_{64}(v\widehat\kappa^\top),\quad T=R_{64}(P_0+P_1),$$
$$B_{\rm new}=R_{32}(R_{64}(B+T^\top)),$$
$$\widehat s=R_{64}(1/u),\quad\widehat g=R_{64}(\widehat s-1),\quad t=R_{64}(\widehat g w),\quad b_{\rm new}=R_{32}(R_{64}(b+t)).$$

定义实际存储更新 $\Delta_s=(B_{\rm new}-B,b_{\rm new}-b)$ 与 $S=\|\Delta_s\|_2^2$。这里差值是存储字的**精确实数差**，不是再次浮点减法。已实现且被身份绑定的候选 $(u_c,\kappa_c)\in\mathcal D_{\rm all}$ 提供精确能量上界 $U=S(u_c,\kappa_c)$。若候选还有输出/保护集限制，作为该子集上界时必须另有实际通过证据。

本文先仅由 $S\le U$ 得到 $u$ 与 $\|\kappa\|$ 的统一有界区间，再转移独立的全可行理想下界。绝不假设 $\|X\|\le\sqrt U$；存储能量可以小于理想能量。

## 2. 包含次正规数的舍入原语

取精确有理常数

$$\delta=2^{-53},\quad\eta=2^{-1075},\quad\epsilon=2^{-24},\quad\zeta=2^{-150},\quad r=1+\delta,\quad t=1+\epsilon.$$

有限最近偶数舍入满足

$$|R_{64}(x)-x|\le\delta|x|+\eta,\qquad |R_{32}(x)-x|\le\epsilon|x|+\zeta.$$

对 $n$ 个分量，用三角不等式得 $\|R_{64}(z)-z\|\le\delta\|z\|+\eta\sqrt n$，binary32 同理。矩阵用 Frobenius 范数。以下的 $\eta,\zeta$ 全部保留，即使实际输入处于正规区间。

记

$$A_0=\|a_0\|,\ A_1=\|a_1\|,\ A=A_0+A_1,\ V=\|v\|,\ W=\|w\|,$$
$$B_b=\|B\|_F,\ B_h=\|b\|,\ N=\sqrt{dm},\ K=\|\kappa\|.$$

因为 $0<u\le1$，$\|a(u)\|\le A$。两次构造 $a$ 的舍入给出

$$E_a=\delta A_0+(2\delta+\delta^2)A_1+(2+\delta)\eta\sqrt d,$$

从而 $\|\widehat a-a(u)\|\le E_a$。同时 $E_k:=\delta K+\eta\sqrt m$ 满足 $\|\widehat\kappa-\kappa\|\le E_k$。不需要 $h$ 的端点值或凸性。

## 3. 精确提取 body 误差对 K 的斜率

分别形成两个外积后，误差满足

$$E_P=E_aW+VE_k+\delta[(A+E_a)W+V(K+E_k)]+2\eta N.$$

理想 body 范数可用 $M=AW+VK$ 上界。三次后续舍入依次满足

$$E_T=rE_P+\delta M+\eta N,$$
$$E_R=rE_T+\delta(B_b+M)+\eta N,$$
$$E_B=tE_R+\epsilon(B_b+M)+\zeta N.$$

定义与 $K$ 无关的非负常数

$$p_0=rE_aW+\delta AW+rV\eta\sqrt m+2\eta N,$$
$$t_0=rp_0+\delta AW+\eta N,$$
$$r_0=rt_0+\delta(B_b+AW)+\eta N,$$
$$\beta=tr_0+\epsilon(B_b+AW)+\zeta N.$$

逐步收集 $VK$ 的系数：$E_P$ 中为 $2\delta+\delta^2=r^2-1$；$E_T$ 中为 $r^3-1$；$E_R$ 中为 $r^4-1$；最后 $E_B$ 中为

$$\rho=tr^4-1=(1+2^{-24})(1+2^{-53})^4-1.$$

所以每个有限存储点均满足

$$\boxed{\|(B_{\rm new}-B)-X^\top\|_F\le\beta+\rho VK.}$$

四个 $r$ 因子分别对应 κ 入存 binary64、对应外积 binary64、两外积相加 binary64、加父 body binary64；最后 $t$ 对应 binary32。$a$ 的两次舍入已完整进入 $\beta$，没有遗漏。

可用下面的展开式作独立代数核对：

$$\beta=tr^3E_aW+(tr^3-1)AW+tr^3V\eta\sqrt m$$
$$\qquad+[t(2r^2+r+1)\eta+\zeta]N+[t\delta+\epsilon]B_b.$$

精确有理比较给出 $0<\rho<1/2$。这一步不采用小误差近似或删除高阶项。

## 4. 由真实存储能量推出 κ 范数界

在 $S(u,\kappa)\le U$ 内，$\|B_{\rm new}-B\|_F\le R$，其中 $R\ge\sqrt U$。由三角不等式

$$VK=\|v\kappa^\top\|_F\le\|X\|_F+\|a(u)w^\top\|_F$$
$$\le\|B_{\rm new}-B\|_F+\beta+\rho VK+AW\le R+\beta+\rho VK+AW.$$

于是

$$\boxed{(1-\rho)VK\le R+AW+\beta.}$$

若 $V>0$，题目所需的正分母是

$$V-\operatorname{error\_slope}=V-\rho V=(1-\rho)V>0.$$

这保留了共同因子 $V$，避免将 $V$ 的下界与独立放大的斜率上界相减后产生不必要的失败。用向外端点，定义

$$Y_+=\frac{R_++A_+W_++\beta_+}{1-\rho},\qquad K_+=\frac{Y_+}{V_-}.$$

则 $VK\le Y_+$、$K\le K_+$，并可直接采用

$$\boxed{E_{B,+}=\beta_++\rho Y_+.}$$

无需进一步放大为 $\beta_++\rho V_+K_+$。参考接口另行检查字面区间分母 $V_- -\rho V_+>0$；第 8 节的范数区间保证此检查不会因非零 subnormal 的下界被舍成零而失败。

本步骤不依赖 κ 的正号、下限形式或 $a,v$ 正交性，故也覆盖所需 $\kappa\ge h(u)$ 的子集。正负交叉项可以强烈抵消；三角不等式没有假设它们不存在。

## 5. head 截断与统一 head 误差

这一部分与单值选择器无关。假设 $W>0$，定义

$$A_h=(1-\epsilon)(1-\delta)^2,\quad G_0=(1-\delta)+(2-\delta)\eta,$$
$$P=(1-\epsilon)(1-\delta)^4W,$$
$$Q=A_hG_0W+[(1-\epsilon)\delta+\epsilon]B_h+[(1-\epsilon)(2-\delta)\eta+\zeta]\sqrt m.$$

因为 $u\le1$，舍入单调性给出 $\widehat s\ge1,\widehat g\ge0$，且

$$\widehat g\ge(1-\delta)^2/u-G_0.$$

分别对 head 乘法、加父值和 binary32 舍入应用反三角不等式：

$$\|t\|\ge(1-\delta)\widehat gW-\eta\sqrt m,$$
$$\|R_{64}(b+t)-b\|\ge(1-\delta)\|t\|-\delta B_h-\eta\sqrt m,$$
$$\|b_{\rm new}-b\|\ge(1-\epsilon)\|R_{64}(b+t)-b\|-\epsilon B_h-\zeta\sqrt m.$$

代入得 $\|b_{\rm new}-b\|\ge P/u-Q$。因此在真实子水平集 $S\le U$ 中，令

$$u_0=\min\{1,P_-/(R_++Q_+)\}>0,\qquad S_0=1/u_0,$$

即有 $u\ge u_0$。实际已实现候选必须满足 $u_c\ge u_0$，否则拒绝矛盾输入。$R_++Q_+$ 严格正。

在此域内定义

$$E_g=(2\delta+\delta^2)S_0+(2+\delta)\eta,$$
$$E_t=E_gW+\delta(S_0-1+E_g)W+\eta\sqrt m,$$
$$E_r=rE_t+\delta[B_h+(S_0-1)W]+\eta\sqrt m,$$
$$E_H=tE_r+\epsilon[B_h+(S_0-1)W]+\zeta\sqrt m.$$

依次界定倒数/减一、乘 $w$、加父值、转 binary32，得到 $\|(b_{\rm new}-b)-q(u)\|\le E_H$。取

$$E_+\ge\sqrt{E_{B,+}^2+E_{H,+}^2}$$

便有整个真实子水平集上 $\|\Delta_s-(X^\top,q)\|\le E_+$。

## 6. 转移全可行理想下界：必须使用正确的域

额外要求一个独立证明且身份绑定的非负 $L_{\rm all}$，满足

$$F(u,\kappa)\ge L_{\rm all}\quad\text{对所有实数 }0<u\le1,\ \kappa\ge h(u).$$

则

$$L_s=\min\{U,[\max(0,\sqrt{L_{\rm all}}-E_+)]^2\}$$

满足

$$L_s\le\inf_{(u,\kappa)\in\mathcal D_{\rm all}}S(u,\kappa)\le U.$$

证明分两种：$S>U$ 自动不低于 $L_s$；$S\le U$ 则用第 4、5 节与反三角不等式。上界由固定候选属于该域提供。若输出/保护限制定义其子集，且该候选通过这些限制，同样的上下界仍适用。不能把该结论说成所有可能 F32 权重或整个 LLM 的最优性。

**旧选择器下界不能自动沿用。** 取 $d=m=1,a_0=-1,a_1=0,v=w=1,h(u)=0,B=b=0$。选择器 $\kappa=0$ 的最小理想能量为 $1$；取 $u=1,\kappa=1$ 则理想和存储能量都为 $0$。所以任何扩大下界范围都必须额外证明 κ 的 domination 条件或另求全域下界。

参考接口在未提供 $L_{\rm all}$ 时仅输出 coercivity/误差，不输出非平凡家族下界。传入字符串 `all_feasible_kappa` 只是调用方声明该前提；接口不会把字符串当成数学证明。实际执行必须绑定独立证明、控制和实际通过记录。若所算未截断下界大于已实现 $U$，接口拒绝不一致前提，而不是用 `min` 隐藏冲突。

## 7. 退化方向的精确范围

若 $v=0$，则理想 body $a(u)w^\top$ 与 κ 无关；在 κ 舍入有限的已定义流水线内，$R_{64}(v\widehat\kappa^\top)$ 数值为零，因此存储 body 的数值也与 κ 无关。存储能量不提供有意义的 κ 范数控制，但不需要这种控制：取 $V=0$ 后 $E_B=\beta$，接续 head 截断与有效理想下界即可。signed zero 的逐位规则仍归原身份验证；本证明讨论精确数值能量。

有限 κ 入口本身存在 binary64 可表示范围限制，故不把有限存储域中的 κ 称为数学上无界。这里说的是能量 coercivity 不再提供约束。

当前参考接口明确拒绝 $V=0$；该限制是实现范围，不是数学阻断。接口也要求 $W>0$ 以使用 head 截断，未实现 $W=0$ 的另行简化情形。

## 8. 精确计算接口及新的正范数区间

`all_kappa_bounds.py` 仅使用 `Fraction`/整数，接口为

```python
bound_all_kappa(d, m, squared_norms, candidate_energy, candidate_u,
               ideal_lower=None, ideal_lower_scope=None, trace=None)
```

`squared_norms` 恰有 `a0,a1,v,w,parent_body,parent_head` 六个精确非负平方范数。维度要求 $1\le m\le d\le768$；$V,W>0$；`candidate_u` 是 $(0,1]$ 内精确 binary64 值；$U\ge0$。接口不读取数组、不构造候选、不重播模型、不运行优化器，也不能自行验证输入记录的文件来源或候选可行性。

通常的 128 位绝对 dyadic 平方根区间对非常小的正数可能有零下界。新原语先计算该区间，再求精确整数 $e=\lfloor\log_2 q\rfloor$ 与 $p=2^{\lfloor e/2\rfloor}$。由 $p^2\le q<4p^2$，将原区间与 $[p,2p]$ 相交。对所有 $q>0$，所得区间满足

$$0<\ell\le\sqrt q\le h\le2\ell.$$

指数由整数 bit length 加一次精确比较取得；不调用浮点 log/sqrt。两端再检查平方方向。$q=0$ 返回 $[0,0]$。这不保证微小数有 128 位相对精度，但保证外包络与正下界；由于 $\rho<1/2$，还保证 $V_- -\rho V_+>0$。

每个规范化 Fraction 的分子/分母位数上限为 16384。平方根移位整数允许输入位数再加 256 位并单独记录。超限失败且保留已发生的操作计数；此预算不是科学不等式。调用方空普通 `dict` 接收 trace，输入验证失败也保留 attempted/completed；非空 trace 被拒绝，不覆盖旧记录。

所有上界使用范数上端点，下界使用下端点；$\rho$ 保持精确。β 的计算完全非负，所以逐项向上替换合法。输出同时保留分母结构、κ 上界、$V\|\kappa\|$ 上界、每块误差与接线所需全部精确数。实现不使用 floor 端点、Gram 正交或任何“理想范数 ≤ 存储范数”的前提。

## 9. 无需重新读取 NPZ 的后续实例化接线

已核对公开 `UNIFORM_STORAGE_PUBLIC_RESULTS.json` 的实际格式：`file_audit.output` 含六个平方范数、`candidate_energy`、`candidate_u`，均提供规范十六进制整数分子/分母；`file_audit` 还含父身份、原 input/coefficients/strict/global 文档 SHA、有限流水线候选证据及父存储范数语义。此文件的 SHA 与字段路径记录在 `AGGREGATE_INPUT_REUSE.json`。

因此下一实际过程可以只读该公开 JSON 的原字节及新全域理想下界证据：验证固定 SHA/schema/status/source bindings，解析 exact 记录，再调用本接口；不必重新读取私有 NPZ。原 JSON 中旧 `ideal_global_lower` 属于单值选择器，不作为扩展后的 $L_{\rm all}$。仍须核对新全域下界与同一 $a_0,a_1,v,w,C,D$、父和候选 U 的证据链一致。

此文与参考接口本身没有执行该实际过程。独立合成控制、源码 SHA、进程资源和失败历史另存；实际实例化需待独立全可行下界与审阅通过。旧 domination 已失败，不作迁移；若另有证明有效的全域加性修正或联合族 solver 下界，均可作为接口前提，须分别绑定证明与输入。

## 10. 已读基础来源

- `uniform_storage_root_v1/THEORY_ZH.md`，全文 132 行，SHA `82235778c709f75b8c4032b838340bc32d3cdbd1d9a419ac22ed29ad5097c406`。
- `uniform_storage_root_v1/uniform_bounds.py`，全文 218 行，SHA `9bcc4428b6159c719c839bbdaabd5bf8d284f434f2fee6149aba0c92e34694dd`。
- 同目录 `BINDING_PROTOCOL_V1_ZH.md`，已全文读取；负责 actual parent/F64 effective head 与 provenance 的区分。
- `rank2_storage_gap_v1/THEORY_ZH.md`，全文 165 行，SHA `3810ae65eda855a7efb5a37783fff8e5b5f37b9fc1b5dd216119c0b2c86799eb`。
- `rank2_piecewise_global_v1/THEORY_ZH.md`，全文已读；原全域结论明确限于 κ 单值选择器。

本次新推导是第 3、4 节的 affine 舍入斜率与子水平集因子化界、第 8 节的保正区间。head 部分继承并完整复述原固定流水线推导。没有把文献、目录存在、旧测试或仅一次候选通过当成新的全域结论。
