# 多目标初态固定资源上界（源码推导，未实测）

所有计数来自源码循环、显式帽和预声明菜单，不含任何 candidate/oracle 数值执行。480 秒是停止门，不是下面极端上界一定可在 480 秒内完成的性能承诺。

## 1. 候选

12 次新 solve：4 主 profile，加 M0 四初态坐标各正负两次。每次最多

`1 + 256 × (40 + 2) = 10753`

个 reduced 求值。另有 4 个主 profile 完整内点求值和 7 个晚期边界 reduced 求值，所以候选总求值上界为

`12 × 10753 + 11 = 129047`。

每个求值最多 5 次 H 逆，每次最多 64 更新和 65 residual 检查：645235 个 H 逆、41295040 个更新、41940275 个 residual 检查。实际 attempt/completion 和首个未完成调用分开保存。

用所有候选求值都需要四行水位的更保守上界：516188 行；每行最多零端、固定高端、48 个二分点，共 50 个 demand；因此 demand 不超过 25809400，闭式 scalar threshold 不超过 103237600。4 个完整内点实际没有水位，这个报价有意保守。它没有把 Fraction、JSON、数学库调用或 I/O 当成零工作；这些全受同一个科学 wall 与内存/输出帽，不能把上述次数换算为已测 CPU 时间。

每个 Work 在操作前计 attempt，保留 current_query/current_water，截止不刷新。每个 solve 保留 outer、FW/away/drop、line、water、threshold、H 更新和 wall；即使 candidate 文件保存失败，其摘要计数仍留在 evidence 状态。

## 2. 独立参考

每个主 profile 的正常最大完整值调用：两个 SLSQP 各 384，加 candidate 最终 1、FD 内点 1、20 坐标各正负 40，共 810。四主 profile 共 3240。

8 个初态扰动各最多 2 次完整值（同一固定策略、扰动后的 candidate 最终），共 16；晚期边界共 7。因此按固定 schedule 得完整独立值上界 3263。每个主 Oracle 自有帽 900；扰动 Oracle 帽各 2；边界为 6 和 1。较宽对象帽不增加实际菜单。

每次完整值最多 5 次独立 H 逆：16315 次。H root 逐个最多 100 次 residual 实际求值，合计 1631500；若请求第 101 次，原计数会先保留这个被拒请求，但在实际 residual 求值之前抛错。零 rhs 或零曲率直接分支仍计 root attempt，不伪称调用了 Brent。

64 主 profile 阈值和 4 标量边界共 68 次 `Oracle.threshold` 方法尝试；名称 `threshold_brent_attempts` 沿旧接口，包含不进入 Brent 的解析端点分支。每方法最多 100 次 marginal 实际求值，即 6800；同样计入被拒的第 101 请求后停止，不能把请求量混称实际求值量。

完整 20 维中央 FD 坐标 80 个，固定控制初态 FD 和优化初态 FD 各 4 个。8 次 SLSQP，每次至多 384 目标尝试、100 iterations，不额外重启。629 顶点枚举最多 20 调：4 主候选、8 SLSQP、8 初态扰动候选，共 12580 顶点分数。每次 vertex/SLSQP 调用在入口前另计数和核固定帽。

独立 reference root 与 SLSQP 的完整工作计数、已完成 Oracle rows、正在进行的 query、失败 diagnostics、单次 wall 均持久化。阈值与 root 的内部帽不被“参考”身份豁免。

## 3. 输出与环境

正常输出 29 文件：INTENT/PROFILES/RESULT 三件，4 主 profile 各 candidate/oracle/qualification 三件，8 个初态扰动 candidate，4 个初态坐标 qualification，WATER_BOUNDARIES 与 THRESHOLD_BOUNDARIES 两件。实际失败可能使后继缺失；allowlist 不把这些缺失补写为成功。

每件 16 MiB、累计实际写量 96 MiB，非最终保存另预留 1 MiB。请求字节与真正短写完成字节分开计。内层 source-before/after 各读 11 件加 freeze；future owner 还应有自己的一次部署读回与前后身份账，不能把源内两次读取称为外层所有 I/O。

建议固定已资格 ROG Python3.14.4 / NumPy2.3.5 / SciPy1.16.3，一次 `-I -B` child，H600 秒/CPU100%/2GiB，main 科学480秒。11 源无额外依赖；NumPy/SciPy只用于独立参考。所有 source、预算和输出允许列表冻结后由 Root 审核 actual owner。本包作者阶段只有 AST 和保存字节/差分检查，模型 F/B、科学入口和 H 均为 0。
