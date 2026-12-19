# 局部连续内层到递归 NDU 组合界：独立数学静审

结论：在正文明确的共同模型、可行策略类、标量 BSDE 比较与覆盖假设下，未见本轮数学静态阻断。此结论不表示真实神经 critic 已取得统一误差数据，也不表示全局 NDU 已实测通过。

## 冻结原件与阅读范围

- 正文：ede6eb63fba6fe03c3bdd53f271d8b64962bb329，209 行，17513 B，SHA256 0cfcb3772d2d35c7caed46aff0edc93e82a5909e5e1b20fc11dcac54fb022beb；本轮全文逐式阅读。
- 接口：e4f5f1b5e9f8a70fe171cd6c45f3faa9a4843894，83 行，9001 B，SHA256 9a2f9e448872f50fad7937356c34e73b87666ad1ec27cf80c107328306f45044；本轮全文阅读。
- 两件均从正常 Git blob 读取，以完整 UTF-8 原字独算 Git identity / SHA256；未改作者源。
- 本轮未重新读取接口声称的 core、Colab runner 与旧实际日志。因此本 peer 核接口的范围与公式对应，不另认证其每一个原 worker 字段映射。

## 独立核查

1. 命题一的 α± 非负 L²、β± 有限非负，保证 E±≥0，且 E′=−LyE−α。上 barrier 的残差≤0、下 barrier 的残差≥0，与 dY=−gdt+ZᵀdW 的符号一致。
2. 把 barrier 沿固定策略路径写成 driver g−r 后，比较方向正确。正文已保留 r 的可积性、S²/H²、Brownian PRP、全局 y/z Lipschitz 与闭环适定条件，不把二次 entropic 自动纳入。
3. 上界覆盖全部比较策略的停止/强制终止支付；下界只覆盖实际所选策略的终止支付。两策略可有不同有界停止时刻，不要求共同 τ。求解器耗尽不被冒认为任务合法 STOP。
4. 模型差 (3) 分别保留 drift、σσᵀ、一般 g_z 下 σ 的创新坐标及直接 driver 差。Frobenius/op 范数不等式成立；A 相同不能抹掉 σ 的一般 driver 项。
5. (4) 的 R·eh + √R·ed 使用同一个 simplex，Cauchy–Schwarz 所需 Σq=R 已声明；更换预算或离散模式需另建可行域/上界。
6. 局部 (L,U,q̂) 同时提供实际可行点的下界与最优值上界后，(5) 的 α+、α− 符号和域正确。(6) 两侧各加半个 interval gap，合计 εsolve；critic 与模型/求导误差各计两侧，没有漏项。
7. 所需 uniform bound 不能由当前访问点均值或 report.passed 推出。a0、常数项、求导、exp/积分的实际向上误差、同 checkpoint 与排队后状态变化均已明确。
8. reset 的 (7) 为保守界：每项误差至多经历 J 个 K，取 K̄=max(1,K)，总连续时间≤T−t；ζ、终端及连续误差均非负。单调 continuation、有限 J、域闭合与不重置真实时钟是必要前提。
9. 有限树递推 (8) 的 lower 侧含选择误差 η，upper 侧不必含 η；展开的前缀乘积 Pk 与 (9) 一致。只需在固定 critic 截面上的一致性，未冒称对全部 continuation 或新目标充分。
10. 合法历史拼接、实际策略提升与 Δclass 单独保留，能够区分树内最优与连续可行类最优。硬 STOP 反例中端点转移相同而漏 hit，κ 或类差至少一项非零，结论正确。
11. 统计覆盖限定初始可测事件且条件化后 law/比较仍成立；不以后见删坏轨迹代替费用/残差尾项。

## 接口边界

- numeric_observation、query_binding、uniform_error_bounds、boundary_contract、conclusion 的拆分与证明义务一致。局部原值有效可与 global available=false 并存。
- 真实状态值、噪声配对、单位、模型/critic 和菜单必须可重建；仅摘要、维度、small gap 或训练 value loss 都不能替代这些事实。
- owner 权限、真实执行、pending/readback、失败费用和自动重派均独立；本文未发明批准或把未知量填零。
- 未提出必须修改的数学公式。本 peer 不批准任何 solver/HIA/模型或训练执行。

## 本次活动

仅正常 Git 读取、完整原字身份检查、文本与数学推导；0 AST / import / 候选运行 / H / process / tree / commit / ref。
原有来源文献和旧实际实验不在本轮重新验收范围；没有将本 peer 变为实际 producer 或全域误差的证据。
