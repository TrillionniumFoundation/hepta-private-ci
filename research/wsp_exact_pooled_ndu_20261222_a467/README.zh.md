# Hepta 有限图上的精确 pooled NDU 参照

日期：2026-12-22（America/New_York）。目标是解释“解析算子正确，但端到端收益不足”的目标与策略容量因素。正式求解没有更改在线模型。

## 实测结论

预先选定原始开发世界 development_000、development_001，使用 learned / independent 两种转移律、跨世界共享的 CVaR 阈值。12 个冻结系数设置全部完成，没有按结果筛选。原任务 `1a29cdc090a-d253-8e46` 的 12 个子进程均 exit 0；合计子进程 CPU 50.72142 秒、wall 50.91964 秒，0 个新世界、0 次模型前向、0 次梯度更新、0 次权重编辑。

完整表由 `SUMMARY.json` 生成，见 `RESULT_TABLE.md`。

- 均值最优自由策略 mean 为 0.33372269 / 0.34893829，高于 E6 的 0.16234034 / 0.17548147；尾部损失 CVaR 却从 1.05 升至 1.17625，调用次数从 5.5 升至 6.5。
- 固定 primary direct 与 matched Adam 在这两个世界上取得相同结果：mean 0.15609034 / 0.16923147、calls 6。本条是局部开发诊断，独立 1024 世界确认实验另有完整结果。
- κ=1/4、c=0.01，或 κ=1、c∈{0,0.01} 时，两种转移律的精确最优策略均为立即 STOP：mean=0、CVaR=0、calls=1、J=−c。标量目标提高可以来自不完成任务；下一步必须加入明确的完成覆盖或能力约束。
- κ=0、c=0.01 的 learned 最优策略 mean=0.31207132、calls=4、J=0.27207132。显式调用价格会改变可取策略，无须改变解析核。

求解器可按世界、基状态和精确累计费用选行动，容量大于共享 147 维 Continuation 权重。本结果是有限策略参照，不是一次已完成的权重修复，也不是泛化结论。

## 定义与推导

本参照显式定义审计效用：

\[
J(\pi)=\mathbb E_\pi[R]-c\mathbb E_\pi[C]-\kappa\operatorname{CVaR}_{\beta}(-R),\quad \beta=1/20,\;c,\kappa\ge0.
\]

R 是扣除路径费用的终端收益；C 包含终端 STOP/SUBMIT 在内的每次决策。两世界权重均为 1/2。该式是明确声明的均值、调用、尾部风险代理，不等同于项目所有 NDU 定义。

由 Rockafellar–Uryasev 的 CVaR 表示，

\[
\max_\pi J(\pi)=\max_\eta\left\{\max_\pi\mathbb E_\pi\left[R-cC-\frac\kappa\beta(-R-\eta)_+\right]-\kappa\eta\right\}.
\]

固定 η，将状态扩展为 `(s,z)`，z 为精确累计费用。STOP 的收益为 −z；SUBMIT 为 ±1−z，概率由原世界后验给出。逆序动态规划对每个行动扣 c，再加终端风险效用或原始转移的后继值。有限 DAG 上确定性的扩展状态 Markov 策略能够达到包含随机与历史依赖策略的固定 η 最优值。

枚举所有合法可达终端损失的跨世界并集即可。固定策略的 η 目标在相邻损失结点间仿射；对可行策略取最大值后区间上凸，最大值可在端点取得。最外侧区间在 κ≥0、0<β≤1 时也不优于邻近端点。κ=0 可直接跳过阈值扫描。最终重新传播完整 PMF，精确核对最终 J 等于 DP 最优值，且获胜 η 确是该 pooled 分布的 CVaR 最小化阈值。

概率、费用、PMF、CVaR 和 Bellman 值使用 `fractions.Fraction`。368/257 个基状态扩展为 396/269 个精确费用状态，损失结点并集为 462。合计 7448 次完整 DP、144 次单世界 PMF 传播。

两个必要修正已有精确反例：先混合分布再算 CVaR，不能平均各世界 CVaR；风险策略需要保留精确费用前缀，不能把相同基状态的不同前缀强行合并。前者的真实 pooled 目标比较 1/8 与 9/100，错误平均则比较 5/8 与 169/100，产生相反决策；后者在费用 0/1 的同一基状态选择 STOP/SUBMIT，固定 η 值为 −9/4。

## 复现与边界

`evidence.private.zip` 保留正式求解的完整冻结输入、算法、资源协议和逐项原始结果。大小 173676 字节，SHA256 `2affe6db44c321722407f9fc45cf1297fb88e12c77944f889570d54764a72ced`。冻结协议 SHA256 `6dd0800b7bdead74534355d72192510a669966ad01b56d719d3fe17541baf5d5`。

原资格记录为 9 个合成 DAG、108 个系数配置、18144 次精确策略比较。`QUALIFICATION_RESULT.json` 保留结果与原资格脚本哈希；运行环境重建后临时资格脚本未包含在冻结归档，不能把其哈希当作已交付源码。正式 12 项计算所需的全部源码和输入均已保留；补充资格将采用明确的新版本，不伪造旧脚本。

这些 CVaR 表示与扩展状态控制有既有数学文献。本轮贡献是与 Hepta 原始二元终端、费用路径、pooled 目标及完整 PMF 的对应、实现与实测。STOP 的标量优势不意味着任务能力提高；自由策略最优不保证受限权重可实现。

## 主要来源

- Rockafellar and Uryasev (2000), *Optimization of Conditional Value-at-Risk*, Journal of Risk 2(3), 21–41. https://doi.org/10.21314/JOR.2000.038 。原文：https://sites.math.washington.edu/~rtr/papers/rtr179-CVaR1.pdf 。
- Bäuerle and Ott (2011), *Markov Decision Processes with Average-Value-at-Risk Criteria*, MMOR 74, 361–379. https://doi.org/10.1007/s00186-011-0367-0 。全文：https://publikationen.bibliothek.kit.edu/1000032887/3310751 。
