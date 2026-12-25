# Fixed-C 已保存字段与 Q64 floor 可核性：源码静审

仅读取 stage_science.py、terminal_box.py、stage_format.py、fixed_path.py；未导入模块、未读取真实 305 图/候选值或 independent law，未运行计算。

## 保存字段

构造工件 schema `fixed-c-candidate-v2` 保存 `collection` 与 `solution`。`collection.rows[i]` 含 `key/state_index`、`fee`、`mass`、`correct`、`positive_p`、`can_commit`、`original_action`、`formal_histories`、`owner_fee_word`。因此 μ=`mass`，q=`correct`，f=`fee` 完整。此处 fee 是沿固定 C 正式路径累加的精确费，不自动等于 owner_fee_word；差异另存 terminal_fee_residuals。

`solution.best`（如果非 null）含选中 `eta`、每 cell 的完整 `decisions` 列表、`mean`、`cvar`、`eta_risk`、`budget`、`used_resource`、`lambda_value`、`dual`、`fractional_cells`；全部已完成 eta 的同类原字在 `solution.eta_witnesses`，另存完整 `selected_complete_payoff`。外层保存 `own_risk_cap`、`own_baselines.{e6,r3,C}.{mean,cvar,calls}`、alpha 和原来源 pins。`wire` 将所有 Fraction 写成标准精确字符串；`restore_collection` / `restore_witness` 逐字段还原并要求 canonical Fraction，非近似小数。

向量 d（与 a）没有直接另存字段，但从原 `collection.rows`、选中 eta 和 terminal_box.coefficients 的精确式可唯一恢复，足够做事后保存数据核验，不需要新 Actor、路径展开或 DP：

`a_i=μ_i(2q_i−1)`；`d_i=μ_i[q_i(f_i−1−η)+ +(1−q_i)(f_i+1−η)+ −(f_i−η)+]`；disabled cell 按原程序置 a=d=0。

## 唯一 fractional cell 的条件

solve_eta 只对 d>0 且 a>0 的 eligible 列表进行 remaining/d 的分数分配；d<0 与 d=0,a>0 直接置1，其余初始0。因此此算法产生的 0<x<1 cell（至多1个）必有 d>0、a>0、μ>0、can_commit=true，且 λ=a/d>0。verify_eta 独立检查原始 realized-loss 形式、primal=dual、box/resource complementarity 和 fractional cell 列表，但没有单独写 `d>0` 断言。后续可以直接用已保存 rows/eta/x 检查该性质；不能声称目前已经逐305核过。

## Q64 floor 的 own-law 余量

令 Q=2^64、x'=floor(Qx)/Q、ε=x−x'，则0≤ε<1/Q。仅唯一 fractional cell 改变时：`mean'=mean−a ε`；`eta_risk'=eta_risk−d ε/(1−alpha)`。本合同 alpha=19/20，因此后式减20dε，own 固定 η 风险上界不会增加。真实 own CVaR≤该新 η 上界，但它的精确值若需报告，应从保存完整 PMF/rows另行计算，不能把该上界当CVaR相等。

可对 e6/r3 逐一检查 `(best.mean−baseline.mean)≥aε` 及 `cap−best.eta_risk+20dε≥0`。原 mean gate 恰好零余量时，floor 即使非常小仍可能破坏门；不能仅因双精度看不见变化而认作通过。该证明只在原固定 C、own law、原 fee/cell 轴上成立；independent law 的 q/mass/d 可不同，floor 不保证其 mean/risk 门。finite random-grid 的 actual随机源/native执行资格仍独立。

以上是保存 schema 足够性的静态结论，不改变当前候选、协议或任何原科学结果，不新增实验。
