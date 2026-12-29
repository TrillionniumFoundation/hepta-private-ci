# 连续份额到 u32 预算：实际量化资格

冻结的 60 条解析策略与 32 条一般可行 dyadic 策略在 8 个网格上完成 **736 个计划**。12 个准入检查通过；全部整数 carry 非负，每条互斥 late 轨迹均在可用整数预算内。生成的 100 个 HIA 调用是后续输入，本阶段没有运行 HIA，也没有声称 host 已传递原生返回余额。

数学增量是用精确有理数计算实际向下取整误差，再以全有理的服务导数上界形成量化项，与连续策略的完整 Γ 合并。量化项适用于声明的实数流模型；Γ/NDU 求值仍是 F64 观测，没有完整机器舍入界。canonical Fraction 转 F64 再评 Γ 的微小误差同样未被量化项覆盖。

| 检查 | 结果 |
|---|---:|
| 计划 / 策略 | 736 / 92 |
| 最大显式晚期表示修复 | 5.55112e−17 |
| 最小观测 floor 界余量 | 3.33223e−11 |
| 原 largest-remainder 对照最小观测界余量 | 2.95093e−11 |
| 最大观测根残差 | 9.68253e−14 |
| 数值门失败 | 0 |

原 largest-remainder 方法未改写，并使用它自己的实际绝对坐标误差界，没有套用 floor 的 4/K 性质。**floor 有 400 个计划更差、217 个更好、119 个在声明容差内**。向下取整给出可行性与易审计误差，不给出普遍性能优越性。每条原分配、baseline 分配、有理误差、正负价值差均保留。

网格为 1、2、3、12、24、255、65535、4294967295，最后一个覆盖 u32 最大值。early 与四个 late 余额均用任意精度整数表示，不填满新出现的 idle 余额。100 个 HIA 输入来自预声明的 5 条策略×4 个 K，每计划一个 early 和四个互斥 late 调用；后续须另行实际调用 native early，并把其真正返回值作为 late budget，不能只回放预计 carry。

科学源 freeze `fe2bb3586a7dba7ef6c502536f8b21ff96d9da74d59b659e28efc3cc46e0df3a`。实际 ROG job `1a2c142f4c1-49c7-14614`，exit 0、无超时；1 CPU、BLAS 单线程、512 MiB RLIMIT_AS、30 s 上限。科学 .400634760 s、child .564916317 s，峰值 RSS 57,032 KiB；Python 3.14.4、NumPy 2.3.5、SciPy 1.16.3。没有训练、新动作枚举或冻结源修改。

ROG 原根 `execution/ndu_budget_rounding_actual_rog_v1`。QUALIFICATION 原件 2,315,720 B/SHA `827d67f6322568f2e2db8eb708a8007ed63cabcfd75291f193e87088e7f82fcc`；HIA_WORKLOAD 23,634 B/SHA `cb65e264efd4717793acb4ffb0cdc3cc0f7f55d7e7ab10280e0fd951d27938b3`；HIA_CASE_MAP SHA `e53f6e40909f68326c1d9c6926ec0391fa09564c5881ab75030ff3bb6ae754d3`；RUN_RECEIPT SHA `1fab9bbc88a05c072d52a36462ba79fb0cc24002c83580117e63183bebd2a2e5`。完整原件和输出数组继续保留，小摘要不替代原件。实际 native/host 接线是下一独立冻结阶段。
