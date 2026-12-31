# 最终存储输出范数控制 F32 舍入：完整可行 κ 族的改进统一界

版本：V2 条件定理与独立 exact 参考实现；本文件不包含实际实例化结果。这里“输出”指最终存储的参数字，不是 LLM 的文本或 logits。日期：2026-12-30（America/New_York）。

## 1. 固定对象与存储域

固定 binary64 向量 $a_0,a_1,v\in\mathbb R^d,w\in\mathbb R^m$，全部浮点字解释为精确实数。选中父 body $B\in\mathbb R^{m\times d}$ 和父 head $b\in\mathbb R^m$ 为实际 binary32 存储字；加父值时精确提升至 binary64。$w$ 是有效 F64 方向，不替代实际父 head $b$。

固定 $h_j(u)=\max(0,\max_i(6-C_{ij}-uD_{ij}))$，考虑所有 $\kappa\ge h(u)$。令

$$a(u)=a_0+ua_1,\quad X=a(u)w^\top+v\kappa^\top,\quad q=(u^{-1}-1)w,$$
$$F(u,\kappa)=\|X\|_F^2+\|q\|_2^2.$$

实际 $u\in(0,1]$ 限于有限 binary64。固定最近偶数、渐进下溢、分别乘加的流水线为

$$\widehat a=R_{64}(a_0+R_{64}(ua_1)),\quad\widehat\kappa=R_{64}(\kappa),$$
$$P_0=R_{64}(\widehat a w^\top),\quad P_1=R_{64}(v\widehat\kappa^\top),\quad T=R_{64}(P_0+P_1),$$
$$Z_B=R_{64}(B+T^\top),\qquad B_{new}=R_{32}(Z_B),$$
$$\widehat s=R_{64}(1/u),\quad\widehat g=R_{64}(\widehat s-1),\quad t=R_{64}(\widehat g w),$$
$$Z_H=R_{64}(b+t),\qquad b_{new}=R_{32}(Z_H).$$

所有中间值与最终字均有限的点构成存储域 $\mathcal D_{all}$；overflow/NaN/预算中止点没有目标函数值。其余参数字段和未选行的逐位不变要求沿原协议，不由范数界替代。

以最终存储字的精确实数差定义

$$\Delta_s=(B_{new}-B,b_{new}-b),\qquad S=\|\Delta_s\|_2^2.$$

给定同域中已实现、身份绑定的候选 $(u_c,\kappa_c)$ 与精确存储能量 $U=S(u_c,\kappa_c)$。以下只在真实存储子水平集 $S\le U$ 内先推统一误差，再扩到全域下界。不会假设理想范数不超过 $\sqrt U$。

## 2. 反向最终 R32 舍入界

定义精确常数

$$\delta=2^{-53},\quad\eta=2^{-1075},\quad\epsilon=2^{-24},\quad\zeta=2^{-150},\quad r=1+\delta.$$

有限最近偶数舍入满足 $|R_{64}(x)-x|\le\delta|x|+\eta$、$|R_{32}(x)-x|\le\epsilon|x|+\zeta$。这些界保留半个最小次正规间距。

**引理 1（按存储输出反向界误差）。** 若 $s=R_{32}(z)$ 有限，令 $e=|s-z|$，则

$$\boxed{e\le\frac{\epsilon|s|+\zeta}{1-\epsilon}.}$$

证明：$e\le\epsilon|z|+\zeta\le\epsilon(|s|+e)+\zeta$，移项即可；$1-\epsilon>0$。不使用正规数相对误差近似。零输出、次正规、normal/subnormal 边界、强抵消后的输入以及最大有限输出都满足同一推导，只要求原 R32 输出有限。溢出到无穷的点被排除，不能将无穷带入此公式。signed zero 在精确数值能量中为零；逐位身份仍单独检查。

对 $n$ 个分量向量，逐分量界与欧氏三角不等式给出

$$\|R_{32}(z)-z\|_2\le\frac{\epsilon\|R_{32}(z)\|_2+\zeta\sqrt n}{1-\epsilon}.$$

将 body/head 最终存储字拼接为 $s=(B_{new},b_{new})$，父向量为 $p=(B,b)$。记

$$B_b=\|B\|_F,\quad B_h=\|b\|_2,\quad P_{par}=\sqrt{B_b^2+B_h^2},\quad n_T=dm+m.$$

在 $S\le U$ 内取 $R\ge\sqrt U$。因 $s=p+\Delta_s$，$\|s\|\le P_{par}+R$，故

$$\boxed{\|(B_{new},b_{new})-(Z_B,Z_H)\|\le E_{32}:=\frac{\epsilon(P_{par}+R)+\zeta\sqrt{n_T}}{1-\epsilon}.}$$

这是最后一次 F32 转换的**联合**误差，仅计算一次。它独立于 $AW+V\|\kappa\|$，但并不假设最终存储参数小于父范数；使用的是合法三角上界 $P_{par}+R$。该式对每个真实子水平集点成立，尚未用任何 κ 范数界，不构成循环推导。

## 3. 只到加父值 R64 的 body 误差

记

$$A_0=\|a_0\|,\ A_1=\|a_1\|,\ A=A_0+A_1,\ V=\|v\|,\ W=\|w\|,\ K=\|\kappa\|,\ N=\sqrt{dm}.$$

不假设 $a_0,a_1,v$ 正交；所有交叉项在理想量中保留。$0<u\le1$ 给 $\|a(u)\|\le A$。两步 a 构造误差及 κ 入口误差为

$$E_a=\delta A_0+(2\delta+\delta^2)A_1+(2+\delta)\eta\sqrt d,$$
$$E_k=\delta K+\eta\sqrt m.$$

分别形成两个外积的误差满足

$$E_P=E_aW+VE_k+\delta[(A+E_a)W+V(K+E_k)]+2\eta N.$$

定义

$$p_0=rE_aW+\delta AW+rV\eta\sqrt m+2\eta N,$$
$$t_0=rp_0+\delta AW+\eta N,$$
$$\beta_{64}=rt_0+\delta(B_b+AW)+\eta N.$$

逐步收集 $VK$ 的系数：外积后为 $r^2-1$，两外积相加后为 $r^3-1$，加父 body 后为

$$\rho_{64}=r^4-1.$$

于是

$$\boxed{\|(Z_B-B)-X^\top\|_F\le\beta_{64}+\rho_{64}VK.}$$

这里没有最后的 $(1+\epsilon)$ 因子，也没有第二个最终 F32 误差项。四个 $r$ 分别来自 κ 的 R64 入口、相关外积、两项相加和加父值。a 的额外舍入完整进入 $\beta_{64}$。可独立展开核对

$$\beta_{64}=r^3E_aW+(r^3-1)AW+r^3V\eta\sqrt m+(2r^2+r+1)\eta N+\delta B_b.$$

全部高阶项保留。精确有理比较有 $0<\rho_{64}<1/2$。

## 4. 从真实存储子水平集控制 κ

body 子块的最终转换误差不超过联合 $E_{32}$。在 $S\le U$ 内

$$VK=\|v\kappa^\top\|_F\le\|X\|_F+AW$$
$$\le\|B_{new}-B\|_F+\|B_{new}-Z_B\|_F+\|(Z_B-B)-X^\top\|_F+AW$$
$$\le R+E_{32}+\beta_{64}+\rho_{64}VK+AW.$$

所以

$$\boxed{(1-\rho_{64})VK\le R+AW+E_{32}+\beta_{64}.}$$

对 $V>0$，正分母是 $(1-\rho_{64})V$。用所有上端点定义

$$Y_+=\frac{R_++A_+W_++E_{32,+}+\beta_{64,+}}{1-\rho_{64}},\quad K_+=Y_+/V_-,$$

则 $VK\le Y_+$、$K\le K_+$。取

$$E_{64,B}=\beta_{64,+}+\rho_{64}Y_+.$$

直接保留 $VK$ 共同因子，不膨胀成 $V_+K_+$。这里没有以理想能量替代存储能量。

若 $V=0$，则有限入口的 κ 对理想 body 和存储 body 数值均无影响，$VK=0$。本 V2 接口实际实现该分支：$Y=0$、$E_{64,B}=\beta_{64}$，κ 范数上界及分母返回 null，不作无意义的除零。仍保留 a 和父值的舍入项。有限入口可表示范围与 signed-zero 身份约束另属固定流水线，不伪称其所有数学 κ 无界。

## 5. head 截断与 pre-F32 head 误差

要求 $W>0$。沿已经证明、与 κ 无关的完整存储 head 截断。令

$$A_h=(1-\epsilon)(1-\delta)^2,\quad G_0=(1-\delta)+(2-\delta)\eta,$$
$$P_h=(1-\epsilon)(1-\delta)^4W,$$
$$Q_h=A_hG_0W+[(1-\epsilon)\delta+\epsilon]B_h+[(1-\epsilon)(2-\delta)\eta+\zeta]\sqrt m.$$

由于 $\widehat s\ge1,\widehat g\ge0$，逆向范数界依次给

$$\widehat g\ge(1-\delta)^2/u-G_0,$$
$$\|t\|\ge(1-\delta)\widehat gW-\eta\sqrt m,$$
$$\|Z_H-b\|\ge(1-\delta)\|t\|-\delta B_h-\eta\sqrt m,$$
$$\|b_{new}-b\|\ge(1-\epsilon)\|Z_H-b\|-\epsilon B_h-\zeta\sqrt m,$$

从而 $\|b_{new}-b\|\ge P_h/u-Q_h$。在 $S\le U$ 上

$$u\ge u_0:=\min\{1,P_{h,-}/(R_++Q_{h,+})\}>0,\quad S_0=1/u_0.$$

接口检查已实现 $u_c\ge u_0$。这一截断证明包含最终 F32，是在限定域，并非再次加入最终误差，所以与第 2 节不重复计数。

仅界到 $Z_H=R_{64}(b+t)$，定义

$$E_g=(2\delta+\delta^2)S_0+(2+\delta)\eta,$$
$$E_t=E_gW+\delta(S_0-1+E_g)W+\eta\sqrt m,$$
$$E_{64,H}=rE_t+\delta[B_h+(S_0-1)W]+\eta\sqrt m.$$

倒数与减一、乘 $w$、加父值逐步应用 R64 基本界，得 $\|(Z_H-b)-q\|\le E_{64,H}$。这里不添加最后 F32 项。

## 6. 联合统一误差与全域存储下界

拼接两块 pre-F32 误差后，最后用三角不等式

$$\boxed{\|\Delta_s-(X^\top,q)\|\le E:=E_{32,+}+\sqrt{E_{64,B}^2+E_{64,H}^2}.}$$

最后 F32 是联合 $E_{32}$，不能再在 body/head 各放一个同样的项后声称仍为这个公式。

额外提供独立有效且同源的 $L_{all}\ge0$，满足所有实数 $0<u\le1,\kappa\ge h(u)$ 上 $F\ge L_{all}$。设 $E_+$ 为上述统一上界，$L_-^{1/2}\le\sqrt{L_{all}}$，则

$$L_s=[\max(0,L_-^{1/2}-E_+)]^2.$$

在 $S\le U$ 上由反三角不等式得 $S\ge L_s$；由已实现候选可知 $L_s\le U$，而 $S>U$ 的点也满足下界。于是

$$L_s\le\inf_{\mathcal D_{all}}S\le U,\qquad U-L_s\text{ 是候选在该家族内的次优性上界。}$$

接口若算出 $L_s>U$ 则拒绝矛盾前提，不用截断掩盖。实际输出/保护限制定义子集时，需要该候选仍在子集中才能同时沿用上界。

当前工程中的有效 $L_{all}$ 可由已通过的全域收益修正提供；旧 selector 原值不能直接扩域。scope 字符串只是调用前提，真实执行仍须外层核对证明、来源、完整几何、U 与 u。此 V2 不重算旧实际审计。

## 7. 实现、预算和审计范围

`output_rounding_bounds.py` 是纯 stdlib/Fraction 接口：

```python
bound_output_rounding(d, m, squared_norms, candidate_energy, candidate_u,
                      ideal_lower=None, ideal_lower_scope=None, trace=None)
```

六个平方范数恰为 a0/a1/v/w/parent_body/parent_head，均为精确非负 Fraction；$1\le m\le d\le768$，W>0，V 可为零；候选 u 必须是精确有限 binary64 值。无数组、文件 I/O、模型、优化器或候选构造。无 L 时只给误差/coercivity；有 L 时要求 all_feasible_kappa 前提。W=0 的另一退化问题未实现。

Fraction 规范分子/分母上限 16384 bit。平方根采用继承的 128 位绝对 dyadic 外包络，并与 $[2^{\lfloor\lfloor\log_2q\rfloor/2\rfloor},2^{1+\lfloor\lfloor\log_2q\rfloor/2\rfloor}]$ 相交，保证每个正范数 $0<lo\le\sqrt q\le hi\le2lo$。该原语未改变；因此极小非零 v 的正分母不会丢失。位数超限失败，保留 attempted/completed。caller trace 在输入验证前挂载；非空 trace 拒绝且不覆盖。

独立 exact RNE 控制检查 scalar 的 normal/subnormal/zero/cancellation/最大有限边界，并在小完整流水线中分别核对最终转换、pre-F32 body/head、共同因子 coercivity 和联合误差。它不读取真实 NPZ、不重跑旧 22/23/6 资格，也不执行新的实际 bound。资格结果和真实资源另存。

旧理论/核心及已成功实际记录保持不变。本次新理论将主导最终 F32 项从理想中间外积范数转为真实存储输出子水平集范数；能否以及提高多少实际下界，需要此版本审阅后单独实例化，本文没有提前给出数值结论。
