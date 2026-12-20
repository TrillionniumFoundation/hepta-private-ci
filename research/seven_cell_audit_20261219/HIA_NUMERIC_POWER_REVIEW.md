# HIA 数值裕量与主 gate 功效：独立审查

日期：2026-12-19。本文是新增的条件性推导，不改冻结 HIA v1 或任何确认实验，没有重跑 native 检查。基础是[数值转移界](hia_gate_numeric_derivation.md)、[fresh gate 条件](FRESH_GATE_DERIVATION.md)、[多轮功效与成本](FRESH_GATE_MULTIROUND_COST.md)及[整数分配界](FRESH_GATE_ALLOCATION.md)。

**结论：** 当 `g` 是连续参考目标的真实改善、`E` 已是两个端点合计的配对误差预算时，`rα+rβ+2E≤g−m` 正确。实际门若使用认证均值上界，还须限制该上界的额外宽度；只有“它是有效上界”不足以保证功效。

## 1. 定义和条件

条件于历史、训练资料和封存内容生成的信息集 \(\mathcal H\)。源模型、一个预指定候选、两个执行 profile、损失与 clip、分层权重、误差证书、样本分配及成本定义，均在 fresh panel 的输入、标签及派生信息可见前固定。它们可依赖以前的历史。样本单位须条件独立；有状态依赖时，应把完整 episode 当作单位。候选之间、source 与 candidate 之间不要求独立。

定义每单位参考差、native 差及其条件总体均值：

\[
D^*=\ell_c^*-\ell_s^*,\quad D^q=\ell_c^q-\ell_s^q,\qquad
\Delta_* =\mathbb E[D^*\mid\mathcal H],\quad \Delta_q=\mathbb E[D^q\mid\mathcal H].
\]

\(\widehat\Delta_q\) 专指 native **数学损失的精确样本均值**。它不同时表示总体均值或有限精度输出。假设整个声明输入/标签域满足

\[
|\ell_c^q-\ell_c^*|\le\varepsilon_c,\quad |\ell_s^q-\ell_s^*|\le\varepsilon_s,
\quad |D^q-D^*|\le E:=\varepsilon_c+\varepsilon_s.
\]

于是 \(|\Delta_q-\Delta_*|\le E\)。这要求统一证书，不接受用同一 fresh panel 上的平均误差代替总体界。`E` 已含两个端点，`2E` 并不表示四个模型。

目标成本差 \(c\) 已包含权重和单位换算，例如 \(c=\lambda(c_c-c_s)\)。先要求它条件于 \(\mathcal H\) 确定，允许负值。定义真实参考目标改善

\[
g=-(\Delta_*+c)>m,\qquad m\ge0.
\]

`g` 是真实效应或预先声明的设计下界，不能从当前评价面板估出后再宣称预设功效。结论以该效应条件成立为前提，不对所有训练所得候选作无条件承诺。

## 2. 两个方向的概率事件

设 \(0<\alpha,\beta<1\)，有限比较数为正整数 \(M\)。评分损失满足原来的有界合同，半径保证

\[
\Pr(\forall j:\Delta_{q,j}\le\widehat\Delta_{q,j}+r_\alpha\mid\mathcal H)\ge1-\alpha,
\qquad \Pr(\widehat\Delta_q\le\Delta_q+r_\beta\mid\mathcal H)\ge1-\beta.
\]

第一项用于冻结候选族的安全性；第二项用于预指定候选的主 gate 功效。两事件无需独立。采用条件为

\[
\widehat\Delta_q+r_\alpha+E+c\le-m. \tag{1}
\]

**安全性：** 在第一事件内，\(\Delta_*+c\le\Delta_q+E+c\le\widehat\Delta_q+r_\alpha+E+c\le-m\)。

**功效：** 在第二事件内，

\[
\widehat\Delta_q+r_\alpha+E+c
\le\Delta_q+r_\beta+r_\alpha+E+c
\le\Delta_*+c+r_\alpha+r_\beta+2E
=-g+r_\alpha+r_\beta+2E.
\]

故充分条件是

\[
\boxed{r_\alpha+r_\beta+2E\le g-m.} \tag{2}
\]

此时该候选通过数值主 gate 的条件概率至少 \(1-\beta\)。一个 `E` 来自 native 总体差相对参考差的最坏偏移，另一个来自门自身的安全校正。

代数反例：参考 source/candidate 损失为 \(1/2,7/20\)，native 为 \(9/20,2/5\)。两端各误差 \(1/20\)，因此 \(E=1/10\)、\(g=3/20\)、\(\Delta_q=-1/20\)。取 \(c=m=0\)，即使样本均值无随机误差、统计半径趋于零，门左侧仍为 \(1/20>0\)，必然 HOLD。`g>E` 不够；所有损失均在 `[0,1]`。这是代数例子，没有新实验数据。

若同时声称安全证书成立且该候选通过，可用并集界给至少 \(1-\alpha-\beta\)，不能无依据相乘。旧任务 guard、资源、版本、权限或选择策略仍可阻止最终采用。全候选或跨轮同时功效须另分 \(\beta\) 预算。

## 3. 认证计算还需要宽度合同

冻结 v1 的安全门允许认证上界 \(U\ge\widehat\Delta_q\)。单有这一条件不能证明功效：极大的常量 `U` 仍可有效，却永远 HOLD。实现还应认证

\[
\widehat\Delta_q\le U\le\widehat\Delta_q+\eta_{\rm eval},\qquad \eta_{\rm eval}\ge0.
\]

若实际门使用向上取界的 \(R_\alpha\ge r_\alpha\)，充分条件变为

\[
\boxed{R_\alpha+r_\beta+2E+\eta_{\rm eval}\le g-m.} \tag{3}
\]

\(\eta_{\rm eval}\) 覆盖 NLL、差值和 reduction 的上界宽度，与推理相对参考的 `E` 分开。规划功效须用封存前已知的统一宽度上限，或为其失败另分概率预算。若 `U=可能有正负偏差的估计+安全误差`，应核整个 `U−精确均值`，不能只算最后加的安全项。实际半径若采用有理 logarithm 上界，预算公式也必须代入该较大半径。

## 4. 分层预算的正确形式

设 \(w_h\ge0,\sum_hw_h=1\)，层内及层间 fresh 单位条件独立，\(n_h\ge1\)。每层 native 配对差的支持宽度不超过 \(2B_h\)，例如 \(D_h^q\in[-B_h,B_h]\)；`B_h` 不是整个宽度。各层统一配对误差为 \(E_h\)。定义

\[
\bar E=\sum_hw_hE_h,\quad V=\sum_h\frac{w_h^2B_h^2}{n_h},\quad
L_\alpha=\log(M/\alpha),\quad L_\beta=\log(1/\beta).
\]

于是 \(r_\alpha=\sqrt{2VL_\alpha}\)、\(r_\beta=\sqrt{2VL_\beta}\)，式 (2) 中 `E` 换为 \(\bar E\)。取 \(E_h=\varepsilon_{c,h}+\varepsilon_{s,h}\) 时，\(\bar E\le\max_h\varepsilon_{c,h}+\max_h\varepsilon_{s,h}\)，可能严格更紧。误差按目标权重聚合，不随行数按 \(1/\sqrt{n_h}\) 缩小；仅增加评价量不能消除它。证书须覆盖整层分布支持，不能只覆盖已见样本范围。跨层复用相关 episode 时，不能直接用此独立分层 `V`。

用 \(\kappa_h>0\) 表示评价一个独立单位的确定成本或确定上界，避免与目标成本差 `c` 混淆。对活动且有评分不确定性的层，令

\[
C=\sum_h\kappa_hn_h,\qquad S=\sum_hw_hB_h\sqrt{\kappa_h}>0.
\]

Cauchy–Schwarz 给 \(VC\ge S^2\)。正数连续松弛的最优分配为 \(n_h=Cw_hB_h/(S\sqrt{\kappa_h})\)，达到 \(V=S^2/C\)。当 \(G=g-m-2\bar E>0\) 时，理想半径的连续设计条件为

\[
\boxed{C\ge\frac{2S^2(\sqrt{L_\alpha}+\sqrt{L_\beta})^2}{(g-m-2\bar E)^2}.} \tag{4}
\]

它只保证存在相应连续分配，不保证任意花费同样预算的分配有效。最少一行和整数限制须另实现并检验实际 `V`。例如令 \(C_0=\sum_h\kappa_h,T=C-C_0>0\)，取

\[
n_h=\left\lceil\frac{T w_hB_h}{S\sqrt{\kappa_h}}\right\rceil
\]

可得成本严格小于 `C` 且 \(V\le S^2/T\)。把式 (4) 的右侧加 \(C_0\)，即为一个保守整数预算充分条件；精确实现仍需平方根包围，不能以不受控浮点取整代替证书。零权重层可去掉；`S=0` 的已知常量评分直接计算，不套含 `1/S` 的公式。

若使用式 (3)，且 \(R_\alpha=\sqrt{2VU_\alpha}\)，应将分母余量改为 \(g-m-2\bar E-\eta_{\rm eval}>0\)，并用 \(U_\alpha\) 替代 \(L_\alpha\)；功效半径的保守上界同理。当 \(g-m\le2\bar E\) 时，不能把非正余量平方后继续套式 (4)。这只说明这组证书不能保证此功效，不证明实际改善不可能。

## 5. 相关误差与更紧的有向证书

两端误差可完全相关，三角界仍成立。不能无证明改为平方和开根号或假设抵消。若共同误差点对点相等，配对误差会抵消，但需要同输入、标签、完整 profile 的联合证书。

若全域有向界为 \(a_h\le D_h^q-D_h^*\le b_h\)，令 \(A=\sum_hw_ha_h,B_e=\sum_hw_hb_h\)。因 \(\Delta_*\le\Delta_q-A\)，安全校正可取 \(-A\)。对门 \(\widehat\Delta_q+r_\alpha-A+c\le-m\)，同一证明给

\[
\boxed{r_\alpha+r_\beta+(B_e-A)\le g-m.} \tag{5}
\]

对称界恢复 \(2\bar E\)。已知常量偏移可以精确扣除；此校正门功效损耗是区间宽度。若保留原门 `+E`，则必须按原校正计入功效，不能只在预算表中换式 (5)。

若分别有 \(l_c\le\ell_c^q-\ell_c^*\le u_c\)、\(l_s\le\ell_s^q-\ell_s^*\le u_s\)，可取 \(a=l_c-u_s,b=u_c-l_s\)；直接配对证书还可能更紧。half-up 舍入并不自动给 NLL 误差单侧性，权重、非线性与标签都可能改变方向。

## 6. 随机成本和范围

`c` 可以依赖已封存的训练历史，只须条件固定。若用估计 wall、能耗或随机未来成本代替，须另行处理：可将有界单位成本差并入配对随机变量并重算范围/半径，允许单位内损失与成本相关；也可为目标期望成本 \(c_*\) 建立有效上下证书。门使用上界 \(c^U\) 保证安全，功效还须限制 \(c^U-c_*\) 的宽度并加入式 (3)。证书若有失败概率，应计入对应安全/漏检预算，无需假定事件独立。

评价预算中的 \(\kappa_h\) 若只是随机耗时的期望，也不能保证硬资源上限。式 (4) 不自动包括训练、失败搜索、编译、导出、事务或完整系统成本。

若目标就是 native 风险，评价完整 profile 与目标相同，则跨实现 `E=0`。若 `g_q=−(Δ_q+c)` 仅描述 native 改善，但门仍要保证参考目标，则条件是 \(r_\alpha+r_\beta+E\le g_q-m\)，与式 (2) 的 `g` 含义不同。旧 raw NLL 描述性实验、旧面板复用、最终采用概率、下游状态误差、NDU 和 RSI 均不因此获得保证。

## 7. 审查身份

本文只作推导，基本 `2E`、有向区间及连续成本常数经另一研究 agent 交叉复核。冻结 v1 正文 SHA-256 `188c41d7026027029853732248b811635513c6fabbe0883be601d93f90db8f8b`、检查器 `ada9dd83d1cf43d18b83b55f9b09188951c5be63d379a81f812219aa267adcbe` 均未改。结果 `28a0732a93351c0aca6f3c7bf3e75e0ddfe54a9036200de018d373fa8ae3b949` 已只读核对；其中 7,601 次原 `.so` phase 调用属于此前数值检查，不是本文新增的真实任务功效实验。
