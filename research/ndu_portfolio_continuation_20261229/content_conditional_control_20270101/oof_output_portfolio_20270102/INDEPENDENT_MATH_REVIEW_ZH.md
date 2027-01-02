# 固定 OOF 输出组合定理的独立数学审阅

审阅对象：OUTPUT_PORTFOLIO_CONCAVITY_ZH.md，Git blob 3738585691d84ec36c4125c10189bed3b888d1da。仓库 TrillionniumFoundation/hepta-private-ci；目录 content_conditional_control_20270101/oof_output_portfolio_20270102。本记录为静态数学及接口审阅，0模型、0逆根、0优化、0新方向数值计算。

## 结论

在文中固定概率 law、有效坐标范围、掩码、原参数身份及共同质量定义下，全文主要结论成立。一般盒域单调/凸编辑的基础不作为新增定理；本次增量是保存的四组 OOF 输出、原 exact F64 系数和可核步长的具体绑定。

初稿范数表达漏掉概率权，已在绑定版本改成
\(\|(1,\operatorname{diag}(\sqrt p)(Y-E_pY))\|_2\)；H逆比较也已补明 \(F\le0\Rightarrow U\le0\)。这两处修订已读回，不再是阻断。

## 已核关键推导

1. \(w\ge0,\sum w\le1\) 与每个有效预测/目标位于[-1,1]，保证混合输出仍位于[-1,1]、speech质量位于[-9/4,-1/4]。与固定image支持[-4,0]合并后，整条可行路径留在共同盒内。零输出对应未分配的权重。

2. \(\beta=\mathrm{exactF64}(0.1)=3602879701896397/2^{55}\) 保持原值；\(\beta\le1/4\)只是充分条件。F是线性项减去仿射向量范数，因此凹。盒内偏导下界 \(p_i(1-4\beta)\ge0\) 给坐标单调。先使用此单调性，再使用F的凹性，才可推出负平方损失向量复合后的G在整个单纯形上凹。

3. 凹函数支撑超平面 \(G(w)\le G(0)+\sum w_kg_k\) 给四个原点方向的完整凸包排除。四个严格包围的上端均≤0即可证明零输出最优；四者均<0才给唯一权重w=0。上端为正或跨零本身不是正方向证据。image仅知支持时，包围须同时覆盖所有准入的固定image law，不能随w换一个有利law。

4. 输出路径是保存的 post-tanh 输出乘α。其质量恰为
\(Y=-1/4-c/2+\alpha a-\alpha^2q/2\)，故 \(Y'=a-\alpha q,\ Y''=-q\)。文中的G二阶式包含完整概率方差及协方差项。利用第一项系数≤1+4β和 \((Y')^2\le4q\)，确得
\[
G''(\alpha)\ge-(1+8\beta)E_pq=-L .
\]
因此 \(g_->0,L>0,\ 0<\alpha\le\min(1,g_-/L)\) 保证增益≥αg_-/2。Q=E_pq=0时所有有效输出为零，方向也为零，不存在正方向分支。

5. 原H严格递增且H(0)=0，F≤0使U≤0。λ≥0时 \(H'(U)=a_H+\lambda\tanh U\le a_H\)，故同域内NDU增益≥F增益/a_H。这里a_H须绑定原literal F64(1.02)，不是1+exact F64(0.02)。

## 可选的均MSE保留门

这是后续可选约束，不扩当前冻结四方向任务。设A=E_p[a]、Q=E_p[q]；speech质量总权重为1/2，image导数为零。speech逐行均MSE的变化精确为
\[
\Delta\overline{\mathrm{MSE}}=-4A\alpha+2Q\alpha^2 .
\]
若A>0、Q>0，再要求 \(\alpha\le A/Q\)，则均MSE下降至少 \(2A\alpha\)。可与NDU及可行步长上界取最小值。Q=0时A=0；A≤0时不由本式给出严格下降的正步。

增加此门会缩小允许采用的步长/候选可行域。NDU正方向不会自动满足A>0，也不保证validation、独立样本或实际浮点回放改善。以上只是精确保存word所定义的实数函数结论，费用与部署误差仍须另行核实。

## 原语静态接线

另外完整阅读 exact_output_rays.py 的92行版本，Git blob 27fb9a6f566768f5e589a4599281cc54e20cdb09。其固定2^1074分母的binary64解码、masked C/A/Q、y0和dy0一致。normal值的整数为mantissa×2^(exponent−1)，subnormal值为fraction；±0、±1及非有限/越界拒绝符合合同。最大有效行长度4096给输出整数1075bit、PCM乘积累加1102bit、平方累加2161bit的局部界。

核本身只遍历有效mask坐标。全数组、padding、来源、dtype、NPY/PCM/META身份由外层binder负责；这些局部bit界不覆盖所有Fraction临时量。本记录没有运行原语或认领外层binder的执行资格。
