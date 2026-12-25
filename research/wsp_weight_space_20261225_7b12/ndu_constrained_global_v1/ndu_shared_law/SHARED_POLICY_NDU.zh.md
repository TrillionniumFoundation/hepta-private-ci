# 两套 law 共用同一策略的 NDU 规划

单独在每套 law 上找最优策略，会赋予策略一个部署时未必可观测的 law 标签。这里把同一个公共 history 策略同时置于两套 law 下，直接约束两边的均值、尾部风险和调用数，再优化最坏一边的 NDU。阈值与三预算的基础推导见 [CONSTRAINED_GLOBAL_NDU.zh.md](../ndu_constraints/CONSTRAINED_GLOBAL_NDU.zh.md)。

## 1. 共同策略的有限表示

设合法 horizon 有限，公共观察、动作及 terminal outcome 都是有限集。枚举所有基于公共可观测 history 的确定性策略树 \(\pi_1,\ldots,\pi_K\)。混合向量 \(w\ge0,\ \mathbf1^Tw=1\) 在初始时独立抽取策略树。两套 law 使用同一个 \(w\)，实际 law 标签不提供给策略。

完整 history 保留 agent 的过去动作和观察，因此任意具有 perfect recall 的随机策略都可表示为这种混合：预先为所有可能 history 抽取其动作随机数，得到一个确定性策略树；将这些随机数积分掉就恢复原策略。在本次一步 continuation 例子中，完整集合有15棵树：3种直接 terminal 动作、9种 READ 后分别响应正负观察的规则、3种 RESET 后的 terminal 规则。树的编号及其动作在两套 law 下始终一致。

固定各套 law 的风险阈值 \(\eta_\ell\)。对同一棵树，分别计算

\[
\mu_{\ell i},\quad n_{\ell i},\quad
h_{\ell i}(\eta_\ell)=\mathbb E_{\ell,\pi_i}(-R-\eta_\ell)_+,
\]

以及

\[
f_{\ell i}=\mu_{\ell i}-\lambda h_{\ell i}-cn_{\ell i}-\gamma\eta_\ell.
\]

每个 law 都有自己的父策略预算。固定阈值向量后的共同策略规划为

\[
\begin{aligned}
\max_{w,t}\quad&t\\
\text{s.t.}\quad&w\ge0,\ \mathbf1^Tw=1,\\
&\mu_\ell^Tw\ge\underline\mu_\ell,\quad
n_\ell^Tw\le\overline n_\ell,\\
&h_\ell^Tw\le(1-\alpha)(\overline v_\ell-\eta_\ell),\\
&t\le f_\ell^Tw\qquad\text{对所有 }\ell.
\end{aligned}\tag{1}
\]

这是 LP。混合系数、策略树和决策历史是共同的；仅 outcome coefficients 随 law 改变。

令 \(\mathcal Z_\ell\) 为第 \(\ell\) 套 law 的所有合法 terminal loss atoms。对 \(\prod_\ell\mathcal Z_\ell\) 枚举阈值向量，(1) 最优值的最大值等于三预算约束下的 \(\max_\pi\min_\ell J_\ell(\pi)\)。证明分两边：对任意真实可行的共同策略，分别选择它在各 law 下的 VaR，所有风险见证和 \(F_{\eta_\ell}=J_\ell\) 同时取等；反过来，任意 (1) 可行解都满足各 law 的真实风险预算，且 \(J_\ell\ge F_{\eta_\ell}\ge t\)。有限支持与紧致性保证可行时最大值存在。

该结果依赖公共 history 的正确建模。若 fee、mask 或工具响应可观察，它们必须进入 history；若 law 标签不可观察，就不能进入策略输入。实际应用可使用 sequence-form 缩小表示，但有限全局性不保证在长 horizon 下便宜。

## 2. 每个阈值对都有可复核的数值结论

固定阈值后，用 HiGHS 提议数值解，再在原始有理数矩阵上核验。

**可行情形。** 程序从数值正支持和 active set 重建精确线性系统，检查 \(w\ge0\)、质量为一和全部八个不等式。随后用同一 \(w\) 在两套 law 下重放完整 PMF，独立计算真实 CVaR。

写 (1) 为 \(B_ww+B_tt\le b\)，其对偶不等式乘子为 \(z\ge0\)。因为 \(t\) 没有上下界，必须精确满足 \(B_t^Tz=1\)。实现将两个目标约束乘子的和精确归一化到一，再取

\[
y=\max_i[-(B_w^Tz)_i],\qquad U=y+b^Tz.
\]

这使每个 \(w_i\) 的对偶约束精确成立，因此 \(U\) 是有效上界。不能把 free \(t\) 的对偶残差套入有界 occupancy 的残差公式。

**不可行情形。** 去掉目标约束后，六个硬预算写为 \(Gw\le b\)。对任何 \(z\ge0\)，若可行，必有

\[
\min_i(G^Tz)_i\le z^TGw\le z^Tb.
\]

程序计算一个非负分离向量，并用精确分数证明反向严格不等式。每一个被排除的阈值对都具有这份原始矩阵上的不可行性证据，未仅采信数值 solver 的 infeasible 状态。

## 3. 已完成的243个阈值对

源码 SHA256 为 `95b51b438839ca4031487e19a5e3b17d3bb54f295ad89ddb15f13cc94a9c240c`，完整结果 SHA256 为 `f7b422ba557758c7cf0e32984c8da868ba74fc81bb618bc7aaa8ed021eead35a`。三组固定构造各覆盖81个阈值对，共43个可行、200个精确排除；所有可行解都重放通过各自六项预算。

| 合成情形 | 共同策略最坏 J 的精确可达下界 | 上下界差 | 若允许按隐藏 law 换策略 |
| --- | ---: | ---: | --- |
| 相反信号准确率 | -0.010 | 小于 \(1.5\times10^{-17}\) | 两边分别可到0.4675，但动作映射相反 |
| 同方向、不同信号准确率 | -0.040 | 小于 \(3.6\times10^{-17}\) | 每边均无满足其三个预算的纯策略 |
| 隐藏的相反先验、完美观察 | 0.285 | 小于 \(5.2\times10^{-17}\) | 每边均无满足其三个预算的纯策略 |

第一组严格展示 law 切换造成的虚假收益：各自挑策略会报告正收益，但共同策略的全局最优值被夹在 \(-0.01\) 附近。后两组的可行最优解使用相同的半数 STOP、半数 READ 后依观察提交的混合规则。

全局最大上下界差为 \(5.1071\times10^{-17}\)，self CPU 为1.3035秒。所有系数来自明示构造的单步任务，没有真实 checkpoint、Hepta 新样本、梯度更新或生产决策。完整枚举保留在 [SHARED_LAW_QUALIFICATION.json](SHARED_LAW_QUALIFICATION.json)。

## 4. 与实际权重修改的连接

这提供全局控制目标和可比较上界。实际 Hepta 的策略类还受固定特征、参数半径、terminal decoder 和 action mask 限制。当前159参数的直接拟合虽已求到其冻结二次目标的近乎精确最优，真实策略仍失败，因此下一步审计 teacher 动作能否由该参数域实现，并将动作约束与实际占用分布连接。共同 law 规划不赋予参数编辑器额外观察，也不代替旧开发集之外的验证。
