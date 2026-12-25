# 源级费用支持与 tail v2：独立审阅

## 已完成结论

固定原始生成器域和任务源码下，`repairs <= failures <= reads <=3` 及费用上界 `3p+3c+6ld` 成立。原 `2^-40` 留量足以覆盖六条 F64 图边费用的累计局部舍入误差。v2 正确使用这些总体支持常数、两个正部、pooled 最大域上界和向上转换的宽度；没有借用 pilot observed range。

v2 的独立结果为 full-effect **68550总样本、每域34275**，旧15-label流水线线性外推 **12.9436936871 CPU小时**。相对 v1 的312230减少约78.045%。这只是暴露 pilot 条件下的数值资源规划，没有总体准入或 power 保证。没有启动新世界、Actor、PMF、拟合或熵调用。

## 逐转移归纳

原 `joint_task.py` 第51、58、67、79行定义的初态、合法性、due 和 successor 给出：初始 budget=3、broken=False、pending=None；READ 独占预算递减，且仅在未 broken、无 pending 时合法。请求完成时先清 pending，failure 才置 broken；REPAIR 仅在 broken 时合法，并先清 broken。

沿任意合法 continuation 路径，READ数、失败完成数、REPAIR数依次记为 read_count、failure_count、repair_count，则：

```
0 <= repair_count <= failure_count <= read_count <= 3
failure_count - repair_count == int(broken)
budget == 3 - read_count
broken implies pending is None
```

REPAIR 当步不可能再完成旧 pending，因为 broken 状态没有 pending。成功完成不改变 broken；WAIT 可以完成至多一个既有请求。终止动作取消 pending，不收取新费用、不推进 tick。每个 continuation 推进一个 tick，最多6次。故每条路径的实数费用不大于 `3*max_read_price + 3*repair_price + 6*latency_price*max_duration`。最大参数、delay=1、三轮 READ失败→REPAIR 构成费用实数界的合法达到例。这里的“达到”仅指费用界，不声称最坏损失与所有概率条件同时达到。

这项上界针对**固定生成器的域支持**。`validate_public` 第39行只检查费用非负且有限，并没有最大费用限制，因而不能将本界扩展到任意通过 schema 验证的外部 public 输入。

## 为什么图边差分也被覆盖

原 `run_audit.py` 第180行调用 successor，第181行计算 binary64 的 after.charge−before.charge，再保存该字。`value_core.py` 第37、90行把保存的数值字转成精确 Fraction；`risk_graph.py` 第42行精确累加边费用，第131、134、135行形成精确 payoff 原子。

记当前已存储的 charge 字为 C、特殊费用精确输入为 s、latency 的精确输入乘积为 q。READ/REPAIR 当步有

```
intermediate = fl(C+s)
product = fl(q)
after = fl(intermediate+product)
edge = fl(after-C)
edge - (s+q) = error_special_add + error_product + error_latency_add + error_subtract
```

WAIT 没有特殊费用加法，其对应误差为0。**输入 C 本身在局部差分里代数抵消**，所以不能在每条边再次累加完整历史 charge 的误差。

先用最多18个乘积/加法误差归纳出全部费用前缀和中间数小于2。在 binary64 round-to-nearest 条件下，每个相关操作的绝对误差保守取 `2^-52`。每条边最多4项，六条边合计至多 `24*2^-52 < 2^-40`。精确 Fraction 路径求和不增加浮点误差。该证明覆盖所有允许的价格、duration 和控制路径，有限案例只是补充。

独立定向检查中，**37/72条轨迹的精确边费用和不等于最终 charge 字**。因此只检查最终 charge 不能替代上述局部差分证明。所有这些轨迹仍满足24项误差界。

## 独立检查及原资格记录的边界

`TAIL_RISK_REVIEW_support.py` 不重跑作者的128个 delay-control 枚举，只运行不同目的的局部算术和定向控制检查：

| 项目 | 完成量 |
|---|---:|
| 局部 product/add/subtract 精确 Fraction 残差 | 436例 |
| 原始五函数的定向控制轨迹 | 72 |
| continuation 边及不变量 | 432 |
| 三种终止动作无新增费用 | 1512 |
| 风险坐标支持端点 | 288 |
| 两阈值超上界且非零常数 | 48 |

CPU **0.147303011秒**。这些72条轨迹与原128个抽象枚举不可相加成独立覆盖数量；没有科学世界抽样。

原资格器 `domain_support_audit/qualify.py` 第62行计算精确费用，第64行检查 charge 误差，但没有直接计算和检查图边浮点差分。原 freeze 绑定三份任务/域/生成器源与五函数 AST，没有绑定图费用提取、proposal adapter 和精确 PMF 路径。本次独立审阅补充17份当前源/记录绑定，核对了 fresh2协议→source identity→原函数/adapter/graph 及精确费用语义。这是**后续审阅证据**，没有补写或替换 run1 历史。

存在一次本审阅的 metadata-only preflight 路径计算失败：辅助命令把 materials 父目录索引写成5而非4，在 verifier 或原始控制函数执行前失败。完整失败留在私有 preflight failure 文件；该辅助命令未单独测 CPU，不能虚报为0。更正元数据定位后，source verifier 首次实际执行即成功。核心科学输入与代码没有改动。

## v2 的精确宽度和原统计论证

精确域上界是：

| cohort | loss 上界 U 的精确值 | 展示近似 | paired mean 宽度近似 |
|---|---|---:|---:|
| IID | 219775661815811275/144115188075855872 | 1.5250000000009094 | 5.050000000001819 |
| OOD | 295436135555635609/144115188075855872 | 2.0500000000009093 | 6.100000000001819 |
| pooled | max(U_IID,U_OOD) | 2.0500000000009093 | 6.100000000001819 |

对同一 world 的配对风险坐标：

```
lower = eta-eta_c-20*max(U-eta_c,0)
upper = eta-eta_c+20*max(U-eta,0)
width = 20*(max(U-eta,0)+max(U-eta_c,0))
```

只把旧式中的3替换为U而不加正部会产生错误宽度。只有两个阈值都不小于U时，整个坐标才确定为 `eta-eta_c`；仅父阈值超上界不足以把方差置0，该确定常数也不必为0。

v2 `numerics.py` 第12行保留两个正部，第18行从精确 Fraction 转成最小不低估的 binary64 宽度。`plan.py` 第75行重新核对原始域参数，第88行取 pooled 最大上界，第144行使用精确候选阈值和网格点。网格仍是原[-1,3]两网格，h、M=98376、alpha、log、candidate words/thresholds、24组 pilot 矩及 primary96 均保留。域支持变小只改变本版宽度，不擅自降低 M。

MP Theorem11 的独立非同分布假设、parent grid min−h、冻结候选阈值方向及 J 正权重闭合继续适用；详见本目录 v1 独立报告。支持宽度的向上转换并不把所有 pilot 矩或后续根号运算自动变成区间认证。

## v2 输出的独立验算

`TAIL_RISK_REVIEW_v2.py` 完成一次，CPU **0.941697513秒**：

- 检查98,328个 risk 宽度及24个 mean 宽度，每个均不低于精确值，且前一 binary64 字严格小于精确值。
- 独立核对144条规划、432个最小偶数 N 及 N−2、864个 Fraction 当前/前驱不等式、全部 J 下界闭合及9个 scenario 汇总。
- 检查774个独立有限 cap 案例、5种无效输入、严格等号边界；cap14与cap13均找到12。没有调用作者的 finite_tests 或主规划流水线。
- 验证v2四源文件与冻结快照一致，v1 seal中的13文件逐字未变。

cap 修复见 `numerics.py` 第39、45、54行：最后的可用偶数上界确实测试后再二分，修复非2幂 cap 漏检。搜索的总样本量合同是 balanced family 的偶数 N≥4；不是声称对单一 pooled 坐标搜索所有 n≥2。

| 效应假设 | 细网格/两网格组合总 N | 每域 N | 旧15-label线性 CPU小时 | 限制组 |
|---|---:|---:|---:|---|
| full | 68550 | 34275 | 12.943694 | pooled、independent、teacher_occupancy_direct__budget_bias 对 zero159 |
| half | 150264 | 75132 | 28.373030 | 同上 |
| quarter | 371956 | 185978 | 70.233181 | OOD、independent、同候选对 zero159 |

full-effect 的粗网格总N=80054；mean/calls单独 family 下限为63384。最小正 risk 数值余量约 `2.48898e-10`。这里的精确不等式把保存的 binary64 pilot 矩及效应位移当作精确输入，不是实际总体矩的包络。新的科学运行没有在本任务中启动。

## 绑定与公共范围

v2结果 SHA `8356d39685061e7aaa1ad63d879ce954c954d22a4bf9b13f5472094fd76230e2`；宽度 NPZ SHA `876a708870f8955fd1940d29aa40fa5e8d89e2b25b8c72c50ae5a9d0a0d4f660`；源 `plan.py` SHA `5b79469482dd6f89c835d27880e2ea76f2e15e85e8f8945b332cadb0c59e0042`；`numerics.py` SHA `7811306d6533611082cb1699ecf7c8dd7de695a9c8b9ac87a1cb425dd3822c60`。其余完整绑定在独立结果和 receipt 中。

公共交付仅包括独立审阅源码、中文证明/报告、输入哈希与聚合验算结果。原始私有源码、world/PMF、checkpoint、控制路径原始数据及含绝对输入路径的失败日志不列入 public allowlist。后续版本另留独立证据；不修改 v1/v2 封存源与结果。
