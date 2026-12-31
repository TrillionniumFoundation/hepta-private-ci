# 有残差余量的持有费用 V2

**120 个预声明案例全部通过**，覆盖旧三档图中全部 **4628 个**合法相邻 WAIT–action 交换。最小初值改善下界约 **1.2598734964050589×10^-8 CU**，严格超过原 binary64 `1e-8` 控制损失门；判定使用精确 Fraction。

本次没有调用模型、native 或训练，没有求新目标的非线性最优策略。九政策乘三预算的新目标实际对照属于另一阶段。不能把本结果写成已经消除实际推迟、降低物理延迟或改善自然输出质量。

## 数学与范围

原目标折减未来负费用，可能奖励延后计算。V1 的最小阶段改善不足以跨过原控制损失门；七个原文件保留于 `source_history/holding_exchange_v1/`，**V1 未运行**，原144例计划不是结果。

V2 固定 S=10^10、H=36、原实际 binary64 参数。增量资源价格 c_j 为整数，设置 w_j=ceil(delta*rho*c_j)+256，h(p) 为全部声明剩余阶段权重之和。每个生成 slot 开始收 dispatch+h(p)+动作增量；WAIT也收h。包含当前无法完成的阶段是明确偏好，不是物理消耗。setup和cleanup不重复收h。

负域隐式逆g=H^-1满足g'>=1/A，A=1+delta*rho。共同成功模型、合法交换、相同后继/continuation/核、无新信息、开始状态收费下，WAIT-A改为A-WAIT的初值改善至少(D-delta*rho*c)/(S*A^(k+2))，D和c以ticks计。V2分子至少256，且256>S*epsilon*A^36；因此该新生成目标的epsilon最优策略不能含合法逆序。完整证明与quota交换见 `THEORY_ZH.md`。

初始h=5856052 ticks，最坏fee=119113652 ticks=.0119113652 CU，仍在原R=.02内。完整setup费用仍可能让native输给基线。本结论不决定服务之间次序，不保证完成全部任务，也不适用于异常、随机耗时、未来信息或不可交换依赖。

## 实际资格

| 组别 | 记录数 |
|---|---:|
| λ=0独立Fraction两步值差对照 | 96 |
| 七阶段ceil权重 | 7 |
| 固定profile | 1 |
| 三档完整图 | 3 |
| 边界/拒绝 | 13 |
| **合计** | **120** |

| MAC预算 | states/edges | 合法pair |
|---|---:|---:|
| 1000000 | 248/521 | 272 |
| 1300000 | 971/2000 | 1026 |
| 1610000 | 2187/5584 | 3330 |

4628个唯一pair引用240个精确gain-table项。唯一科学job `1a2c27a1215-49c7-17ac5` exit0，无超时。科学 .18019383900536923s，supervisor .2681984650043887s；子进程实际affinity=[0]/RLIMIT_AS128MiB/10s，外层1CPU/256MiB/20s。十个运行输入前后逐字相同。

## 原件和限制

Source freeze `1900c12bb6b4a0bac626fd3af6afafae91e7563814e1a08ca31d01873219f54b`。`actual/results/QUALIFICATION.json` 含全部120原记录，SHA `d2090a6e0484af682b679c8755e0a386875b7fd25bbbeb05a6f9b891ee8a5bfe`；原receipt、日志、资源读回、独立聚合和根复核一并保留。`ROOT_ACTUAL_REVIEW.json`仅holding_actual段属于本阶段，其中joint transport段不是本实验科学证据。

全部EXCHANGES JSONL与GAIN_TABLE留在 `/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/holding_exchange_actual_rog_v2/results/`；`ORIGINAL_ARTIFACTS.json`列每件路径/bytes/SHA。`RESULT_SUMMARY.json`是只读复核，不是重跑。发布没有代造原始结果。

范围限有限成功模型的交换证明、精确资格和费用域。共同语境encoder、随机联合状态、视频、自然质量、连续高维NDU和生产执行policy未由本阶段闭合。
