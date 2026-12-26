# Tail v1：独立数学与实现审阅完成

## 结论与审阅范围

对冻结的 `tail_risk_admission/run1`，未发现阻断当前**暴露 pilot 数值资源规划**的数学或实现错误。独立检查确认全 family 的 full-effect 最小规划总量为 **312230**，每域156115；旧15-label流水线的线性 CPU 外推为 **58.9556452215小时**。这不是实际总体准入结果、保证 power 或新科学运行授权。

本审阅只读取源码、冻结记录、聚合矩 NPZ、固定阈值及规划结果；没有读取或重算科学 PMF，没有生成世界、Actor forward、拟合、熵调用或 Git 操作。保留初版数学/参考检查记录，另用冻结 run1 源码完成实现检查，不把后续源绑定倒写进历史。

## 数学方向

Maurer–Pontil 原始 [arXiv:0907.3740v1](https://arxiv.org/html/0907.3740v1) Theorem11 与证明，明确允许独立但不必同分布的有界观测。固定 balanced IID/OOD 的 pooled 平均期望可直接使用该定理；pooled 样本方差须包含域间均值差，不能只平均域内去均值方差。跨候选、law、cohort 的依赖不妨碍 union bound。独立性仍须由未来固定采样协议成立。

对尾概率1/20，令 `F_pi(eta)=E_W[eta+20 E[(loss_pi-eta)+|W]]`。其向右增量位于 `[-19t,t]`，因此含完整支持端点、最大间距 h 的父网格满足：

```
C_parent <= min_grid F_parent <= C_parent+h
C_candidate <= F_candidate(frozen_eta_candidate)
C_parent-C_candidate >= min_grid E[f_parent-f_candidate]-h
```

所以“逐坐标 LCB → parent grid min → 减 h”方向正确。同一联合事件上，两预声明网格所得下界取 max 也正确。不能以单个父阈值替代网格 min；原独立数学文件保留 parent loss=0、candidate loss=1/2 的符号反例。pooled CVaR 也不能替换成域 CVaR 或世界 CVaR 的平均。

`[-1,3]` 全支持给出 risk 坐标宽度 `20(6-eta-eta_c)`、paired mean/calls 宽度8/12。两个网格嵌套，共4097个不同父阈值，联合 family 为 `24*(4097+2)=98376`。`delta=1/1967520`，`log_upper=76/5` 的正项指数级数验证成立。两网格共用同一冻结候选阈值，未遗漏额外搜索族。

下界采用 n−1 样本方差及 `sqrt(2*variance*log/n)+7*width*log/(3*(n-1))`；pooled n=N，域内 n=N/2。`DeltaJ >= Lmean+Lrisk/4+Lcalls/100` 只组合已有联合下界，不新增置信族。代码要求三分量严格正值，强于“各项非负且 J 严格正”的充分准入条件。

## 独立实现检查

`TAIL_RISK_REVIEW_implementation.py` 使用冻结聚合矩，以独立显式平方根半径和精确有理数检查原整数搜索的结果，不调用原科学流水线。

| 检查 | 完成量 |
|---|---:|
| 源 freeze、源码快照及现有源码逐字一致 | 4个源文件 |
| 规划行 | 144 |
| risk/mean/calls 最小偶数 N 及 N−2 | 432分量 |
| risk 瓶颈当前点及前驱的 Fraction 检查 | 288 |
| 两网格、三效应及组合汇总 | 9个 scenario |
| 精确 CDF 阈值边界例 | 5，含4次精确 fallback |
| sufficient helper 与精确不等式对照 | 216 |

最小正 risk 数值余量约 `9.58705e-11`。Fraction 检查把保存的 binary64 聚合矩当作精确输入，**不等于重新证明所有真实 pilot 矩的数值包络**。原作者的10个完整 cohort 精确矩检查已读，但本审阅未重新读取原 PMF 执行它们。

三个独立脚本各运行一次并成功：math `0.069154402`、reference `0.014014438`、implementation `0.068535645` CPU秒，合计 **0.151704485 CPU秒**。reference 检查绑定初版源码；implementation 重新绑定 run1 冻结版。最终报告依据后者确认当前实现。

| 效应假设 | 选用预声明细网格后的总 N | 每域 N | 旧流水线线性 CPU小时 |
|---|---:|---:|---:|
| pilot effect | 312230 | 156115 | 58.955645 |
| half effect | 679212 | 339606 | 128.249629 |
| quarter effect | 1607316 | 803658 | 303.495346 |

这三项均由 group13 限制：IID cohort、independent law、teacher_occupancy_direct__budget_bias 相对 zero159。full-effect 粗网格需要375110，单独 mean/calls 联合规划为79078。效应缩小保留候选固定阈值 slack、网格惩罚并固定 pilot 方差，属于明确的情景假设。

## 已发现、但不影响本次 run1 的实现边界

1. `reference.py` 第41行 `risk_lower` 未自行校验网格完整覆盖支持及 spacing。若外部直接传入单点[3]和 spacing=0，可产生错误下界。本次 `plan.py` 第136、167行构造了正确完整嵌套网格，故没有触发。可复用准入 API 应验证此前置条件。
2. `plan.py` 第71行 `planning_count` 的倍增上界对非2幂 cap 有遗漏：cap14时，某个 n12已可行的简单例仍返回 cap。当前协议 cap=`2^40`，不受影响。该反例保存在独立实现结果中。
3. 浮点聚合和 integer search 是数值 planning。选点 exact checks 不构成全部98376坐标的向外舍入包络；未来实际置信输出需要保守处理均值、方差、支持宽度与根号，不能直接把本规划输出改名为 achieved bound。
4. 历史排除集、阈值、候选、最终样本量必须在未来观测前固定。新批内自适应去重、按结果追加或停止不能沿用这里的固定 N 论证。

## 冻结绑定及定位

以下均相对 `tail_risk_admission/`；完整本地定位在审阅交付位置的同级目录。

| 文件 | SHA256 |
|---|---|
| PROTOCOL.json | a0b09ddfa79f0ba1fe900d888336a306464127d60f1e5530b6538d83602e8642 |
| DESIGN.md | 424483ba5815ad4e4bdd9db0af9a82bf28b17b895a470226b2cd7750a96dc53f |
| reference.py | 466a287fed313c03c6e5a8701957653b65bc60717d35eab0ac71f07e0704c124 |
| plan.py | 093b01abbb5ae295b18d84c78d0d83d1d105b1ec7e90d34d55780ddf19e923b4 |
| run1/RESULT.public.json | 5e0f63b2b8652afd7102bedc2dfde83b63b10c951628611987026109d1f48087 |
| run1/PILOT_MOMENTS.public.npz | d3ea359db4395c660a7da94b53a3d6240aba25a9bee2cf88409dbf38956ca012 |

关键代码：`reference.py` 第22、29、36、41行；`plan.py` 第38、66、71、93、136、144、153、167、170、185、207、249行。源级费用支持收紧应属于后续明确版本，保留本 v1 历史及 primary96 family，不从 pilot observed range 反推总体支持。本审阅不启动后续科学运行。
