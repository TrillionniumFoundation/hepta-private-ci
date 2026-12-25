# 保存 moment 区间到有限完整策略组合：显式新接口

## 目标及适用范围

本块接通 complete-policy exporter v3 与单物理预算有限策略 LP。现有 exact_budget.py 的128位点值合同和 exact_solver_tuple 的 interval 拒绝保持不变；新文件 interval_column_lp.py 只复制原有限 primal/dual 算法并声明独立资源 profile，interval_policy_columns.py 实现双包围问题。未运行新源码前，状态为 SOURCE_ONLY。

每一列必须是同一冻结模型、source、任务、目标、效用、可见信息、输入目录、联合概率律、成本注册和逐路径预算下的完整策略。solve_requests 从原 policy/law bytes 与各自 SHA 重新调用 exporter；不信任调用方直接构造的 column。仍要求 v3 跨枝公共历史下动作适应、所有正概率支持完成、物理路径成本和完整原始 leaf moment。decoder/数值 verifier 的外部真实性仍须独立认证；所有输出 authority=deny_all。

组合是 rollout 前对完整策略的根抽签，抽签独立于尚未观察的输入/噪声。它不是网络权重、encoder latent 或不同模型 epoch 的平均。外部抽签器尚未实现，其开销没有从预算中扣除；只有把它接入并按原单位计费后才可实际部署。当前有限列结论不等于连续控制全局最优、外层训练参数最优或全模态模型完成。

## 双问题与保证

设每列真实根 moment m_j∈[l_j,u_j]、真实期望物理成本 c_j∈[a_j,b_j]；l_j>0、0≤a_j≤b_j。固定预算 B≥0、η>0，x 属概率单纯形。定义

L = min l·x subject to a·x≤B；
U = min u·x subject to b·x≤B。

两者是至多8列的一预算 LP，枚举可行单列以及跨预算的两列顶点，且独立用同一物理成本的 λ≥0 弱对偶下界校验精确相等。根最优支持至多2；这仅是该一预算有限问题的性质，不扩张到多个预算或512个鲁棒硬约束。

若保守问题可行，取其解 xU。由于 a≤c≤b，真实可行域夹在两域之间；l≤m≤u，故
L ≤ M* ≤ m·xU ≤ U，
其中 M* 是给定有限完整策略类的真实 moment 最小值。xU 的实际成本落在 [a·xU,b·xU]，后者≤B；实际 moment 落在 [l·xU,U]。

熵 CE=-log(moment)/η，因此所选策略相对该有限类真实最优的损失不超过 log(U/L)/η ≤ (U/L−1)/η。代码精确计算最后一个有理上界，不新增 exp/log，不将 moment 区间压成中点。点值区间时，两问题回到原精确 LP，误差界为零。

若 min a_j>B，则所有真实成本实现均不可行。若下问题可行、上问题不可行，只能说当前区间没有给出统一可行组合，实际可行性未决；不能误报真实不可行。预算/位数/时间/算术失败则中断，不把不完整计算记成数学拒绝或零误差。

solve_requests 的实际 adapter 使用 exporter 给出的精确 expected_physical_mac，所以 a=b。一般成本区间只由 solve_bounds 的数学 primitive 接受；primitive 的输出不是来源认证。真实原始矩区间使用 exporter.unrounded_root_bounds：它们是全叶160位原区间按真实联合概率的精确折叠。保留原所有叶证据与展示投影，不再次投影或丢弃160位尾数。

## 数值和成本合同

新 LP profile：8列，输入分子/分母各≤4096位（接 exporter 原返回上限），每个已返回 Fraction≤16384位，最多50000个 Fraction 返回，20秒工作期。4096/16384 是显式新 profile；原128/4096 profile没有修改或冒用。中间 Python 整数和 Fraction 构造仍消耗真实CPU；返回检查不声称统计了全部指令。即便输入满足上限，派生分母或预算仍可能超帽，保持 incomplete。

原 policy/law 每件继续受 exporter 8MiB限制；新的全部请求字节累计≤32MiB，最多8对。exporter 原每列250000 Fraction、4096返回位帽保持；其计数逐列附在结果，不混成 LP 50000帽。deadline 在列导出前后检查，单次导出内部的 wall 上限由独立有界父入口/H控制；本核心不宣称每个内部指令都有时钟检查。

η 由原正有限 F64 字精确解码为有理数，包括 subnormal；不调用 float.fromhex 或做浮点转换。budget 是规范非负有理数字符串。列名新 profile 限64字符。重复列、跨模型/输入/目标/律/路径预算组合、反向或非正区间、浮点系数、非规范分数、source SHA不匹配、预构造column绕过均拒绝。

## 资格计划

interval_policy_fixtures.py 固定22个有意义用例：10返回、12指定拒绝。包括保守成本边界混合、乐观/保守夹逼、点区间与旧核精确一致、2^-160一位差改变选择、上下成本不一致时的未决语义、零预算/零成本、η subnormal、真实 exporter 保留全部原区间与旧 adapter 仍拒绝、不同 epoch、源字节篡改和数值帽。

这些是合成有限策略/包围输入，不执行模型或 decoder，也不证明外部叶矩 bounds 的真实性。入口仍须另行冻结完整源与 interpreter、source before/after、预算、结果与错误记录；必须独立审阅并实际 H 成功后才能标成资格通过。旧40项 exporter 测试只覆盖未改模块，不能代替新22项。

## 代码来源和审阅

新 kernel 与原 exact_budget.py 的差别只有首行说明以及 input_bits=4096、fraction_bits=16384 两项新profile数值；原算法、有限枚举、弱对偶检查不变。原文件完整 SHA 与全部 exporter 依赖见 SOURCE_BINDINGS.json。本包不改研究主分支生产代码、不修改原fixture、不调用模型、不改原fixed ε或五门。

后续实验应在来源相同、具有真实完整多策略证据时比较有限组合与各原策略的同预算效果；当前单条 observed owner path 仍不满足完整反事实列前提。此接口闭合的是保存区间的消费和有限误差界，不能绕过真实producer缺口。
