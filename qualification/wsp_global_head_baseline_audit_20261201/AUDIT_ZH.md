# 全局 frozen-head GD 基线：只读证据审计

状态：**只读源码与既有公开结果审计；没有新训练、模型加载、头部读出、DP、求解、采样或控制执行。** 本文不修改 Fresh5 的冻结方法、候选或统计协议。

## 1. 结论

**已有真实完成的全局 GD 基线，Fresh5 正在复用其冻结字节。** “每个 world 单独训练 GD128”不是被审源码的行为，应撤销该说法。旧程序先收集同一 fit 的全部 32 个历史世界，再把 H、合法动作掩码、RAW/ALIGNED 目标分别 concatenate，形成一个共同问题；每个目标只训练一个 147 维 Q 头。Fresh5 的 `GD128_FULL` 就是其中 fit53 的 `RAW_GD`，八分之一臂是该同一头的固定 dyadic 位移构造，没有第二次训练。来源：[fit_parent 原源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4eb5cc2b74d47df9406f93382dcf80b8dd81fe9b/qualification/wsp_renewal_fixed_b_calibration_actual_20261130/historical_trial.py)、[四头 COHORT_SEAL](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f29b2463dcc98e81a1b7229ec45d7ee15cf570d6/qualification/wsp_fit53_four_head_cohort_20261130/COHORT_SEAL.json)、[Fresh5 运行源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5a8bf9407e71f3ecdc1ef988a584c953d989203/qualification/wsp_fixed48_fresh5_20261201/source/run.py)。

**已有基线与 FIXED48 适合做冻结策略的描述性比较；它们不能隔离“解析算法相对 GD”这一单一因素。** 两者共享原父模型、历史 32 图、H49、Q147 可编辑坐标和 B49/非头部保护，但训练目标、使用的中间证据、初始化/锚点、半径和历史计算预算不同。被审 Fresh5 已明确 `matched_radius_or_training_budget_superiority=false`；应保留这项限定。来源：[Fresh5 方法协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5a8bf9407e71f3ecdc1ef988a584c953d989203/qualification/wsp_fixed48_fresh5_20261201/METHOD_PROTOCOL.DRAFT.json)。

在本次审阅的候选链中，没有找到同时复用 **A657/S48/c、原 p 锚、B0 最终域**的已完成 GD 候选。这是对列明证据链的结论，不是对所有仓库历史作穷尽的不存在证明。

## 2. 已完成 GD 的具体定义与字节身份

旧目标为所有 32 图合法 continuation 行的共同平方损失：

\[
L_y(q)=\frac{1}{2M}\sum_{s,a\in\mathrm{legal}}(H_s q_a-y_{s,a})^2.
\]

fit53 的 M=10638，三个动作行数为 6706、2502、1430。RAW 目标为 fixed-B Bellman Q 的单次 F64 舍入；ALIGNED 目标为 exact Q 加上 exact 的固定终端分数与真实终端奖励之差后单次舍入。它们没有 occupancy 权重，也没有每个世界独立归一化。三个 Gram/eigensystem 对两个目标和两种算法共享。GD 从原父头开始，固定 128 次 full-batch 二次目标梯度，步长 0.2969404558864549，每步投影到原共同 Q147 球，保留最后一步，不选择最佳迭代；不是 encoder 的神经网络完整反向传播。来源：[目标构造](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4eb5cc2b74d47df9406f93382dcf80b8dd81fe9b/qualification/wsp_renewal_fixed_b_calibration_actual_20261130/calibration.py)、[prepare / projected_gd / losses](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4eb5cc2b74d47df9406f93382dcf80b8dd81fe9b/qualification/wsp_renewal_fixed_b_calibration_actual_20261130/ball_quadratic.py)。

| 冻结头 | 完整 196×F64 头 SHA256 | 完整模型 gzip SHA256 | 构造 |
|---|---|---|---|
| RAW_GD / GD128_FULL | `52b8a0b12ef4f68280dcb6411780b9fb30d6e899ac6ab16ec7c6799bb88cd3fd` | `133b5cdbdda6e80e3bbad2e9c5533e6ce013b4184a971dfcf1f8509d3bc6a557` | 原全局 128 步训练结果，完整原字节恢复 |
| GD128_EIGHTH | `7d0e2c9cf911b8e2c94f67561ceda18e977611ab15f4a06a5e7f293c03e68bbe` | `4ba9c686575ed7c8298b608df0f2274e158c0b0e3411ed56af882d7c3ebb139a` | 每个 Q 字由原父与 RAW_GD 差值 exact dyadic/RN 构造 α=1/8；0 训练 |
| ALIGNED_GD | `697dba8083a988db1f505cb3e90dc459a6a2ec7fcc7e3f82a5334e62057aab4d` | `407671fe887f5ac0dedbc12c2051e1b250a1e97bca472ab5a026cdc92e7d2613` | 原全局 128 步 ALIGNED 目标结果；不是当前 Fresh5 的 GD_FULL |

原 `RAW_GD` frame 是 `FIT_53.frames` 的 SAVED_CANDIDATE，offset 1068181，payload 165284 B，SHA256 `e21df997c24fdd4b8a4263469366f4746bab324a8932ff5c80ce44df2d4be8c9`。四头归档为 699470 B / `cde2657e07e0d816ab509b719bfc1a7dd29e52e4b3446f06fded27ea14c0b86c`。被审 Fresh5 验证此整包并复制原四头；不重新编码旧模型。来源：[完整旧结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db34f49060ff7553106bfb6a3e309857d9f31a01/qualification/wsp_renewal_fixed_b_calibration_results_20261130/ACTUAL_SUMMARY.json)、[恢复程序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f29b2463dcc98e81a1b7229ec45d7ee15cf570d6/qualification/wsp_fit53_four_head_cohort_20261130/recover_cohort.py)、[Fresh5 cohort_prepare](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5a8bf9407e71f3ecdc1ef988a584c953d989203/qualification/wsp_fixed48_fresh5_20261201/source/cohort_prepare.py)。

## 3. 信息与预算匹配矩阵

| 项目 | 旧 RAW/ALIGNED DIRECT vs 对应 GD128 | 旧 GD128 vs FIXED48 |
|---|---|---|
| 父模型与可编辑维度 | 相同原父、Q147；B49/非头部保护 | 相同原父、Q147；B49/非头部保护 |
| 历史来源 | 相同 32 图和缓存 H | 同一历史 32 图体系；不能据此宣称目标/中间证据相同 |
| 目标输入 | 同一 RAW 或 ALIGNED 数值目标、同合法掩码与 M | GD 用全部合法 Bellman 值回归；FIXED48 用 A657 内侧动作约束、固定 S48、旧 λ 支持及旧 p |
| 初始化/锚点 | 原父头、位移 0 | GD 位移 0；FIXED48 最接近已保存 p |
| 优化目标 | 相同球约束最小二乘；数值 direct 与 128PGD | 不同：Bellman 数值拟合 vs 固定等式投影及全 657 行验收 |
| 球/最终域 | 同一原 R0，约 0.6715563592406009 | GD 仍 R0；FIXED48 超出 R0，只在预声明 B0 域内通过 |
| 选择规则 | 固定最后 128 步；无 best-step 选择 | 固定旧头 vs 固定支持精确投影；没有新增同目标 GD |
| 成本 | 共享准备与各算法成本分列 | 历史 A、λ、p、teacher 与各方法成本不同；不能只比较末次调用宣称完整成本优势 |
| 可支持结论 | 该共同代理目标下的数值算法/质量比较 | 已冻结策略之间的质量和成本描述；不是匹配目标/半径的优化方法优越性 |

FIXED48 实际解为
\[
G=A_SA_S^T,\quad Gy=c-A_Sp,\quad \delta_*=p+A_S^Ty,
\]
其中 c 是内侧 RHS 加原预声明舍入保护项。它是固定 S48 等式集合中离 p 最近的点，不是全 657 个不等式上的全局最小范数解；随后一次 RN 得到实际 Q，再逐 657 行与域检查。原实际 rank=48，全 657 行通过，但 R0 未通过。来源：[固定支持理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9d9d1e6f3561bd6a3e20fc2e594826c44cd8b935/qualification/wsp_fixed_support_projection_actual_20261201/THEORY.md)、[方法冻结](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9d9d1e6f3561bd6a3e20fc2e594826c44cd8b935/qualification/wsp_fixed_support_projection_actual_20261201/METHOD_FREEZE.json)、[实际投影结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a0ce418f4fee69f8a78b9167ac45ac718b90dfaa/qualification/wsp_fixed_support_projection_actual_20261201/evidence/actual_20261201/RESULT.original.json)。

## 4. 必须保留的历史负结果

下表直接摘录已经发布的 fit53 历史 32 图汇总，没有重新计算策略或品质。NDU 是原 F64 结果词的既有均值，不是新世界或交易收益。

| 臂 | 对应拟合损失 | 历史 32 图平均 NDU | 相对 KEEP 平均变化 | 劣化世界数 |
|---|---:|---:|---:|---:|
| KEEP | RAW 0.009316079141437339 | 0.22440267868036937 | 0 | 0 |
| RAW_DIRECT | 0.005704671641925918 | 0.15752153741365904 | −0.06688114126671033 | 20/32 |
| RAW_GD | 0.006886972985495213 | 0.17884859455466393 | −0.045554084125705455 | 17/32 |
| ALIGNED_DIRECT | 0.006015483710270272 | 0.1659174512354507 | −0.058485227444918665 | 17/32 |
| ALIGNED_GD | 0.007263499750508246 | 0.1706818809558024 | −0.053720797724566983 | 18/32 |

fit53 上两种 DIRECT 的同目标损失都小于 GD，实际 NDU 却都小于 GD；四个编辑头都低于 KEEP。全五父旧汇总也明确四种编辑臂各自平均值均低于对应 KEEP。数值 KKT 通过不等于 exact 最优证明，也不等于 NDU 提升。来源：[ACTUAL_SUMMARY](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db34f49060ff7553106bfb6a3e309857d9f31a01/qualification/wsp_renewal_fixed_b_calibration_results_20261130/ACTUAL_SUMMARY.json)。

旧 fit53 shared setup CPU 为 0.007753982 s；RAW_DIRECT solver 为 0.002460252 s，RAW_GD solver 为 0.081257920 s。这些只是旧原记录中的局部阶段，不含全部输入恢复、teacher、序列化、读出、DP、证书与 owner；不能把局部比例写成端到端训练速度比较。整个旧五父研究的外层 inclusive CPU 为 25.629846 s / wall 30.639147018 s，不能再与嵌套阶段重复相加。来源同上。

## 5. 后续选择

目前最小且无需新增训练的正确处理，是保留 Fresh5 的既有五头，把其结果解释为固定策略的对照，明确目标与半径不匹配。无需为了纠正“逐 world GD”的错误叙述重训一个已经存在的全局候选。

若科学问题改为“同一 A/S/c/p 信息下解析投影相对有限步梯度的差异”，可另立候选构造研究。具体待审方案见本目录 `MATCHED_ITERATIVE_DRAFT.md`。该草案没有执行授权、没有新增候选、没有选择新的超参数或采样；不加入或修改既有 Fresh5，旧 8192 不完整状态及已披露前缀结果均保持。
