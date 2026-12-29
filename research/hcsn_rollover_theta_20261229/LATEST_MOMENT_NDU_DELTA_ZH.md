# 条件矩 NDU 增量：条件、已有结果与随机计数接口

## 1. 固定来源与结论

本次只读固定提交 `33b3ab1aea19b4adbac9698e13c9b2fdc4a4d982` 的 `experiments/multimodal_output_portfolio/moment_ndu_risk_20261229`，未运行实验或修改其源码；此前 `26686…` 桥接审阅保持冻结。已读理论、两个 Python 源、SUMMARY、冻结与运行回执、预先协议及原始 128 案例 JSON；8 个文件的 Git blob 全部重算一致，冻结的 4 个文件 SHA256 及回执绑定的 freeze/qualification SHA256 全部匹配。SUMMARY 的全部 maxima 与原始案例重算汇总完全一致。

未发现所声明有限模型中的实质性数学错误。新增的是**特定完整创新 driver 的条件均值/方差表示、单调域与矩误差包络**。它省去仅为该单步值而构造完整创新坐标及协方差逆的计算；没有把任意 NDU 或全模型学习变成两个矩，也没有新增 critic/allocator 训练或本轮随机 renewal 集成。[理论][theory] [实现][code]

## 2. 精确代换及准入条件

有限事件 `p_i>0,Σp_i=1`，完整中心化创新基有 `N−1` 个方向、正定协方差 Σ。完整性给 `Var(Y)=ZΣZᵀ`；标准化基 `Σ=ΔI` 时 `||Z||²=Var(Y)/Δ`。非正交变基后应保持 `ZΣZᵀ/Δ`。若原创新不完整，则 `Var(Y)=ZΣZᵀ+E[R²]`；直接改为全方差会额外惩罚余项，不能冒称原不完整 Z-driver 的等价加速。

令 `Δ>0,ρ≥λ≥0,β≥0`，`H(u)=(1+Δρ)u+Δλ log cosh u`、`C=[1+Δ(ρ−λ)]⁻¹≤1`，则该单步值为

\[
T(Y)=H^{-1}\!\left[m+\Delta r-\beta\Delta\bigl(\sqrt{1+v/\Delta}-1\bigr)\right],\qquad m=E Y,\quad v=\operatorname{Var}Y.
\]

H 严增、凸且满射，H⁻¹ 递增、凹、C-Lipschitz；T 对固定 law 下的收益向量全局凹。`ρ=λ` 时 C=1，不能据此声称严格收缩。凹性不自动带来逐坐标单调性或动作 max 后的全局凹性。

固定 p、Δ、r 时，`∂T/∂Y_i = p_i[1−β(Y_i−m)/sqrt(1+v/Δ)]/H′(T)`。对所有有限收益向量的必要充分单调条件是 `β sqrt(Δ) max_i sqrt((1−p_i)/p_i)≤1`。在凸域 `osc(Y)≤D` 上，必要充分条件改为

\[
\beta\max_i\frac{(1-p_i)D}{\sqrt{1+p_i(1-p_i)D^2/\Delta}}\le1.
\]

这些条件是 Bellman 单调传播的前提。`evaluate`/`from_moments` 能算一个值，不表示自动通过策略 admission；代码把两种 factor 作为独立函数提供，未强制准入。若参数改变 law、奖励或 Δ，上述收益偏导也不是总参数梯度。

原四过程服务桥接有输出 `[0,1]`、终值 `G∈[−4,0]`、晚期最多支付 `.3`。默认 `Δ=.5,ρ=.4,λ=.15` 下 `H(−4)≤−4.5<−4.3`，故晚期效用与截止终值均在 `[−4,0]`，确实可用 D=4。这个论证只覆盖该两日期模型的后继向量，不能循环声称任意多期后继仍有同一界。

## 3. 矩误差及实际资格

当 `|Y|≤M`，将估计均值、二阶矩投影到 `[−M,M]`、`[0,M²]`，设 `v̂=max(0,q̂−m̂²)`，则 `|v̂−v|≤ε_q+2Mε_m`。奖励误差 ε_r、隐式残差 ε_H 下，值误差满足

\[
|\widehat U-U|\le C\left[(1+\beta M)\varepsilon_m+(\beta/2)\varepsilon_q+\Delta\varepsilon_r+\varepsilon_H\right].
\]

该式传播已知误差预算，仍需独立浮点舍入预算。L 个预先固定 context、各 context 内 n 次独立有界抽样时，Hoeffding 与有限并集给同时概率至少 `1−α` 的 `ε_m=M sqrt(2 log(4L/α)/n)`、`ε_q=M² sqrt(log(4L/α)/(2n))`。不同 context 间无需独立；自适应拟合的神经 critic、无界样本及未见连续状态不在该结论内。

已有实际执行为 **ROG CPU/F64**，Python 3.14.4、NumPy 2.3.5、SciPy 1.16.3；不是 Colab/GPU。种子 29471，128 案例，事件数 3/5/8/13、Δ=.05/.5/1；β 随协议指定的案例 p、Δ 选到全局 factor=.7，并非全用同一个 β。执行体约 `.146316 s`，训练步数 0，128 案例及预定反例均通过。本轮仅核对已有回执。[协议][protocol] [原始资格][qualification] [回执][receipt]

| 原始案例汇总 | 观测值 |
|---|---:|
| 矩表示与独立非正交协方差/Brent 根最大差 | `5.7732e−15` |
| 方差恒等式 / 完整重构最大差 | `1.7764e−14` / `1.4433e−15` |
| 坐标梯度最大差 / 隐式残差最大值 | `7.0430e−11` / `8.8818e−16` |
| 预设矩扰动最大值误差 / 最小预算剩余 | `.00190430` / `.000766692` |

保留的 β=.45、δ=.35 反例：全局 factor `1.027566>1`，D=4 factor `.871135<1`。范围 20 的收益中，提高稀有高收益事件 `1e−4`，效用反降约 `1.5257e−7`，坐标导数约 `−.00152570`；它在 D=4 域外。原桥接 β=.3 与准入门没有改动，不能追认为旧桥接已用 β=.45。[汇总][summary]

## 4. 本轮随机 renewal 计数的适用范围

**可计算声明的矩风险值，但不能继承有限支持、单调控制与有界抽样结论。** 外生输入二态 renewal 有路径支配 `N_T≤P_T`、`P_T∼Poisson(T)`，所以有限 T 时一、二阶矩有限。常 h 的解析式及 6×6 阶乘矩系统已有，可向 `from_moments` 提供 m、v。这是在计算所声明的全方差单步效用；未证明现存有限维、不完整创新 driver 与之等价，也未实现该连接。[随机 lift](STOCHASTIC_RENEWAL_LIFT_ZH.md)

常 h>0、恢复率 ρ_r>0、T>0 时，任意有限次数都可能落在 T 内，故 N_T 支持无界。`E N_T≤T` 不能改写成 `N_T≤T`，不能取 M=T 或套用桥接 D=4。原有界 Hoeffding/矩投影公式不能原样用于未经处理的计数样本；有限矩不等于确定性幅度界。

还有实质单调性限制。对 `Y=N_T`、固定 law、β>0，沿有界增量 δY 的 L2 方向导数为

\[
DT(Y)[\delta Y]=\frac{E\{[1-\beta(Y-m)/\sqrt{1+v/\Delta}]\,\delta Y\}}{H'(T(Y))}.
\]

取 δY 为足够高计数尾事件的指示函数，括号严格为负且事件概率正，得到“提高尾部收益却降低效用”。因此正计数收益上的该全方差映射，β>0 时不能作为全域单调 Bellman 算子直接继承。β=0、零计数退化情形例外；负计数或其他变换须按真实收益域另核条件，不能照搬正计数反例的符号。

可审查的后续接口是先定义有界读出，或固定 `N_T∧K` 并完整合并尾部概率；相对原无截断目标的偏差须另计，可由 Poisson 支配建立尾误差预算。不能删去尾部再重归一化并称目标不变。随机 B、R 的有界读出可另给 M/D，但非线性读出的均值不能从 `E B,E R,E N` 自动闭合。当前包没有完成上述 renewal 资格、计数尾界或神经 critic 训练。

## 5. 固定文件身份

| 已读文件 | Git blob |
|---|---|
| THEORY_ZH.md | `2cac504c16371fdadb0aa456d72baf44b17c5d3c` |
| moment_risk.py | `eb373c5b6d36abbc1455fe8d3166cdabf33b6acc` |
| qualify.py | `49b456079671f87cc1a71967d8486d23702bf3b7` |
| SUMMARY.json | `af24be2e25cd68f8b84764b04879d0f2369c536d` |
| SOURCE_FREEZE.json | `d643c9bbf4dc247d85f3e06ea5db3de0e7a15519` |
| RUN_RECEIPT.json | `52375512b6bf7054890700d8bdfb8b264a3fb9aa` |
| PRE_RUN_PROTOCOL.json | `5e52abf00b8c2f6ba46b241b80a939aa33661024` |
| results_rog_v1/QUALIFICATION.json | `eb404c02402ee376d06ca1ea99a9440738742c74` |

freeze SHA256 `b4503061f475587c5c19057987142d9d60636822cf8745eb7f48f418fe231cb0`、资格 SHA256 `f4dd6967b874b4a370f780314aaa37bbf3bcc94570c59de12578e78f26630884` 均匹配回执。freeze 的 `qualification_executed=false` 属执行前快照；当前完成状态由 exit_code=0、succeeded 的 RUN_RECEIPT 与完整资格给出。

[theory]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3ab1aea19b4adbac9698e13c9b2fdc4a4d982/experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/THEORY_ZH.md
[code]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3ab1aea19b4adbac9698e13c9b2fdc4a4d982/experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/moment_risk.py
[protocol]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3ab1aea19b4adbac9698e13c9b2fdc4a4d982/experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/PRE_RUN_PROTOCOL.json
[qualification]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3ab1aea19b4adbac9698e13c9b2fdc4a4d982/experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/results_rog_v1/QUALIFICATION.json
[receipt]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3ab1aea19b4adbac9698e13c9b2fdc4a4d982/experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/RUN_RECEIPT.json
[summary]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3ab1aea19b4adbac9698e13c9b2fdc4a4d982/experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/SUMMARY.json
