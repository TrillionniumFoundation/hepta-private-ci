# 默认分支增量核查

基线为 [3aad0fc](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3aad0fc3a06a4e0f0343222cd96aeb9a45036d21)。沿用 [上次清册](main_36.json)。按目录树对象逐层比较，逐个核对所列内容的 Git 对象、长度与 SHA256。各记录为旧对象或空值、新对象、字节数、SHA256。相邻批次更改同一路径会重新记录，不能把相加的数量理解为不同路径总数。覆盖的是冻结树的净变化。中间提交出现后又撤销的文件、LFS 指针所指外部数据及逐项实验复跑均不由此清册保证。

| 批次 | 净变更项 | 新增 | 替换 | HCSN 路径 | 总字节 |
|---|---:|---:|---:|---:|---:|
| [6d655c5](main_37.json) | 371 | 368 | 3 | 100 | 4,879,662 |
| [63013c4](main_38.json) | 36 | 33 | 3 | 26 | 843,242 |

## 对直接编辑的影响

- [四状态周期](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6d655c59abf22c4e3a5839761ba52b3a870ff529/tools/hcsn/phase_orbit_20261230_r2) 的 14 个坐标及 56 个扰动周期通过局部浮点检验。三周期伴随检验通过预定门。三个小幅响应编辑各自从同一父本出发，不能计为连续三次改进，也没有全域收敛保证。
- [七观测目标反演](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6d655c59abf22c4e3a5839761ba52b3a870ff529/tools/hcsn/feature_target_inverse_20261230_r2) 的五个正例三次更新达标，另两例分别未认证和排除。新批 [快速路径](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/63013c416ce53a464de2d071e6891b1d03b87e1d/tools/hcsn/feature_fast_inverse_20261230_r2) 记录 25 次严格请求和 15 次快速请求。候选生成可以近似，最终误差仍须在实际写入后复验。这个原则可用于 HCSN 输出编辑，金融特征的局部逆定理则依赖给定观察和参数盒。
- [固定精度 HIA Gaussian](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6d655c59abf22c4e3a5839761ba52b3a870ff529/tools/hcsn/hia_gaussian_fixed_20261230_r2) 在限定输入域给出整数语义下的绝对误差界。密度近似理想导数，不能以此代替量化程序的实际差分。Q62 常数必须保留原始字节。这里的 [HIA 状态编译](direct24/NATIVE_ZH.md) 走软件二进制浮点，独立验收。
- [新首达核](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/63013c416ce53a464de2d071e6891b1d03b87e1d/tools/hcsn/first_passage_reset_20261230_r2) 证明同初始距离与重置距离、独立平稳增量条件下的期望放电级数及导数。统一尾界与逐次区间求值分开，13 个资格点通过。参数同倍缩放产生精确零方向，逆编辑需要固定尺度。
- [条件性诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/63013c416ce53a464de2d071e6891b1d03b87e1d/tools/hcsn/task_margin_edit_20261230_r3) 发现总信念分数打破旧对偶论证，但单独打分仍违反 16 条约束。原结果没有求解 25 维问题。这里已把参数场线性不可行验证用于 [四对全分类](direct24/budget/BUDGET_ZH.md)。两种表示选出的低成本见证均在 [新数据上被拒绝](direct24/budget/BUDGET_FAILURE_ZH.md)。另一路 [顺序摘要](direct24/order/R4_ZH.md) 明示额外状态、受限生成机制和最窄收益，不能归入原有 24 维权重编辑。

以上区分原仓报告与本分支新跑的检验。后续默认分支仍会变化。
