# 固定 C 终点风险控制：40 例合成资格结果

唯一一次冻结合成执行完成，40/40 检查通过。20 个终点问题中，15 个得到精确最优解、5 个被精确判为不可行；所有结论和最低 CVaR 都与独立完整枚举一致。这里没有运行实际 305 世界、Actor、Bellman maxDP 或云请求，也没有更新任何模型权重。

## 所解决的子问题

固定 joint-C 已选的信息收集动作、停止时刻和提交方向，终点仅允许保留原提交或 STOP。原 STOP 固定；own 零概率终点预先固定 STOP，不能用另一 law 的结果重选。给定风险预算后，有限 eta 枚举把问题化为单约束 box LP；每个 LP 有精确原始/对偶等值核验，最终最优表至多包含一个分数控制。

这是新增终点控制容量，不能等同于原 196 个 head 权重编辑，也不是全 DAG 风险规划。下一真实阶段拟用 min(E6,R3) 的 own-law canonical CVaR95 预算，但本报告的例子是独立手工构造的合成输入；没有据实际测试结果调节它们。

## 完整独立参考与实际计数

参考实现不调用主求解器的系数、排序或对偶代码。它枚举所有小型确定终点表、任意两张表的根混合以及有限损失 eta，从真实 STOP/二元支付直接算出可行区间和均值。主端最优值、不可行性与全族最低 CVaR 全部相同。

| 项目 | 请求/完成或数量 |
|---|---:|
| 主求解器 | 28 / 28 |
| 主端 eta | 108 / 108 |
| 独立完整枚举 | 26 / 26 |
| 枚举的确定终点表 | 85 |
| 两策略混合 × eta 检查 | 2066 |
| 主路径前向 | 7 请求、6 完成；1 个故意拒绝 |
| 独立历史前向 | 14 / 14 |
| 明确拒绝检查 | 12 / 12 |

## 20 个终点问题

均值越高越好；CVaR 指损失的上尾，越低越好。不可行项保留空最优均值，不用基线或近似值代填。

| 合成案例 | 结论 | 最优任务均值 | 该固定族最低 CVaR |
|---|---|---:|---:|
| one_fractional | OPTIMAL | 1/20 | 0 |
| negative_d_negative_budget | OPTIMAL | -1 | 1 |
| signed_resource_mixture | OPTIMAL | -1/2 | 1 |
| positive_risk_floor_infeasible | INFEASIBLE | — | 1 |
| all_stop_feasible | OPTIMAL | -17/100 | 1/5 |
| all_stop_infeasible | INFEASIBLE | — | 1/5 |
| own_zero_default | OPTIMAL | 1/20 | 0 |
| mixed_fixed_stop | OPTIMAL | 1/50 | 0 |
| ratio_tie | OPTIMAL | 1/20 | 0 |
| negative_cap_feasible | OPTIMAL | 1 | -1 |
| negative_cap_infeasible | INFEASIBLE | — | 0 |
| alpha_zero | OPTIMAL | 0 | 0 |
| zero_gain_tie | OPTIMAL | 0 | 0 |
| certain_success | OPTIMAL | 1 | -1 |
| four_nonuniform_cells | OPTIMAL | 1/200 | 1/4 |
| loose_cap | OPTIMAL | 5/12 | 1/4 |
| small_tail | INFEASIBLE | — | 0 |
| overlapping_loss_atoms | INFEASIBLE | — | 2 |
| only_fixed_stop_zero_fee | OPTIMAL | 0 | 0 |
| zero_mass_zero_gain | OPTIMAL | 3/8 | 0 |

负 d、负 budget 但可行、全 STOP、无变量、负风险预算、alpha=0、小尾概率、比例平局和不同费用均在这些例子中覆盖。不可行例子不是数值失败，它们由独立枚举和精确最低 CVaR 共同支持。

## 路径、费用与拒绝边界

六个路径例子分别验证 own 零质量但另一 law 正质量、相反方向的零质量、三条历史合并同 cell、同 state 不同 canonical fee、完整 121 前缀/27 终点、以及 Owner 浮点费用与 canonical 累计费用差 1 的明确例子。最大图保留全部 26 条 own 零质量终点；没有删掉零分支以降低规模。

这些是对收集器合同的抽象图验证，不能声称所有合并例子都由原任务的完整 history producer 生成。两 law 结构不同、遗漏零分支、短/长或非 Fraction witness、错误参考类型、超过 Fraction 位数帽，以及平局下两个分数控制的最优 witness 都被拒绝。最后一项把“数学最优”和“至多一个随机控制的实现容量”分开核对。

两个预算例保持 INCOMPLETE。零 eta 例只有上界 1/2；只完成两个 eta 的例子有可行下界 1/20、上界 1/2，保留 gap=9/20，没有冒称全部最优或全族不可行。

## 实际成本与资源

Python 在最终结果写入前记录 CPU 0.118474354 秒、wall 0.176528730 秒、峰值 RSS 14208 KiB。Bash time 对完整外部命令记录 real=0.243 秒、user=0.148 秒、sys=0.038 秒，合计 CPU=0.186 秒；两种测量边界分别保留，不用内部短计时冒充全部成本。

科学进程固定 CPU soft/hard=30/31 秒、AS=256 MiB、单 CPU、nice=15；内部40秒保留收尾余量，外层45秒 KILL。最终三个输出共99374 B，逐文件身份和总字节核对成功。只执行一次，未改协议、未扩大帽、未重跑。

准备阶段另有源/输入装配与容器元数据 I/O：初始305元数据 CPU 0.311090439 秒；gzip 容器体积读取 CPU 0.371489561 秒。它们没有解码真实科学载荷，也不计作真实支持规模测量或模型效果。归档/上传/提交是后续工程成本，另存回执。

## 冻结身份与完整留存

- 资格协议 SHA：`450265aa808a061c38338f2d6a38e823eec3910dd742c72cf9a442b78a3e5a1b`。
- 输入 SHA：`5505b67f9a7e09cc11fa7cef91e5f9ca0447b48749d693788c1892f90b85fe66`。
- RESULT SHA：`af684c36c71993bb27241c848358b7f4a3e9fc42f17ad91418723a82a036f970`。
- CASES SHA：`d059fba6b7db809044038f2b9a37dad86b7859611729d973171f0ef1bc559cba`。

完整 source、40例原字输入、全部主端/参考日志、授权、外部进程回执和先前 source_review_v1/v2 均进入本阶段归档。Git 留有可审源码、协议、输入生成器和结果；完整数据入口见同目录 Library 回执。

## 尚未完成的真实闭环

本结果仅关闭新 fixed-C 算子的合成正确性检查。实际305的候选构造、完整动作/参数封存、独立评价释放、每批输入和输出硬帽、全局305封存及正式资源所有权仍须完成并审阅后执行。拟议40个云阶段不是已运行或可用预算。

旧 Colab job `952a45d1-418c-466a-a8ae-fbf79072039e` 仍是独立 UNKNOWN 事件；本研究没有重试、释放或改写它。本报告不证明新方法的真实收益、跨世界泛化、all-state 门、生产 NDU 或 Pocket4 活跃模型已经改善。
