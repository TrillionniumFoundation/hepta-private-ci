# 128 世界正式确认的独立审阅

本轮确认了一个有条件成立的修复：保持停止路径，并对 Call/Put 符号加入整个 posterior 区间的方向约束后，joint、joint_gradient 和 analytic_joint 在 learned law 的全部 128 个世界均获得相对父模型的一阶随机占优。去掉符号约束，真实确认数据中出现 2 个失败世界。与此同时，两套新共享 49 参数候选都没有通过开发集的权重合同，LP 代理目标更好没有转化成相对 Adam 的明确模型质量优势。独立 law 的 posterior 完全不在本轮数值包络内，理论保证不能移用。

## 证据与信息隔离

输入为原始 E6 checkpoint 和唯一正式 Colab 作业的已核归档。科学协议 SHA256 为 f91d69794557cf03fefc9e21ecf1289c5221ca29ed18e612e687a97ca57d74b8；quality_summary SHA256 为 57b2630aca9856f1549f065bbf5bc0c02a733d312781728454208583e7302c75。

独立脚本在 ROG 只读取已完成的原始归档，后处理 job 为 1a2a09a33ad-d253-e36e，exit 0。新增模型前向、优化步骤、候选修改和科学实验重跑均为零。完整原归档由 Runtime 核对 3,735 个成员；本审阅的小型交付包额外逐块、逐文件核对 SHA256。数值图的最终本地版本只补充了失败合同与逐世界退化说明，没有改变数据。

独立核查了历史 6,032 个语义签名、64 个开发世界、128 个确认世界以及候选和动作封存记录。确认世界与历史、与开发的语义交集均为零，确认集自身有 128 个不同语义签名。旧 Fresh512 已明确属于被排除的已见历史，没有重新冒充未见确认数据。OOD 指相对原 E6 训练域；当前编辑器的开发集已经含该域，不能称为编辑器的零样本 OOD。

2,816 条实际 paired outcome 按 law、IID/OOD 和候选身份连接，形成 48 项比较，每项 64 个独立抽样世界。每世界一行且等权，长轨迹不会取得更高权重。有效性表示完整 root PMF 的合法评价，所有父记录均有效；没有虚构格式错误组。固定父有效组因此与全组相同。计算的标量是完整路径费用后的期望 payoff 分量，不能代替非线性的 pooled CVaR 或生产 NDU。

配对均值与另一路有向混合计算的最大浮点差为 1.73×10⁻¹⁸。可选区间采用 2,000 次世界单位 bootstrap，固定 checkpoint/editor，未做多重比较校正，只作诊断；它们不包含训练随机性，也不作选择或自动发布门槛。

## 直接编辑、训练与在线守卫的实际质量

下表是 64 IID 与 64 OOD 等权混合的变化，均相对 parent。收益越高越好，loss-CVaR95 越低越好。它们是有向数值界的显示中点，不是统计置信区间。CVaR 从混合 PMF 计算，没有平均单世界 CVaR。

| 候选 | learned Δmean | learned ΔCVaR95 | independent Δmean | independent ΔCVaR95 |
|---|---:|---:|---:|---:|
| parent | 0 | 0 | 0 | 0 |
| old49 | +0.002814650 | −0.001143763 | +0.004771515 | −0.001881903 |
| old_gradient49 | +0.002926700 | −0.001143763 | +0.004993915 | −0.001881903 |
| lp49 | +0.000768041 | −0.004664197 | +0.000774799 | −0.004763904 |
| adam49 | +0.000788179 | −0.004598209 | +0.000788262 | −0.004682564 |
| brier_only | +0.001262969 | −0.000135307 | +0.003098764 | −0.000916670 |
| stopping_only | +0.005704338 | −0.000529521 | +0.007144172 | −0.000735130 |
| joint_no_sign | +0.005709624 | −0.000533023 | +0.007153895 | −0.000741571 |
| joint | +0.005732196 | −0.000533023 | +0.007186776 | −0.000741571 |
| joint_gradient | +0.005886677 | −0.000533023 | +0.007451565 | −0.000741571 |
| unknown_joint | 0 | 0 | 0 | 0 |
| analytic_joint | +0.011950857 | −0.002299072 | +0.016034329 | −0.002947997 |

全部非 identity 臂的混合均值为正，并不表示每个世界改善，也不表示开发合同通过。四个纯参数候选与七个在线 controller 必须分开：guard 需要父参考、原 Q/mask 与运行时投影，不能把其收益记为纯权重编辑能力。Root Brier 单独列在图与原始 CSV，没有加入收益。

LP 与 Adam 使用同一 466 行开发特征、923 条编译约束、49 参数 box、teacher 和目标。LP 实际代理目标为 0.05450680237，Adam 为 0.06025184576；LP 用时约 0.353 CPU 秒，Adam 8,192 步约 0.650 CPU 秒。共同开发准备另需 12.228 CPU 秒，完整科学管线 188.771 CPU 秒、203.272 秒墙钟。此比较没有匹配计算预算，Adam 只有一个冻结配置，不代表完整网络反向传播的最优能力。

更关键的是实际 Actor 复验失败：LP 有 47 行 interval、44 行 Brier、3 行 action 违约；Adam 分别为 71、68、3。两者均不可视作已接受的合同修复。固定 teacher 分支的仿射系统不可行结论，也不能外推为全部允许分支或全部权重空间不可行。

对 LP−Adam 的直接配对比较，IID 在两个 law 下均为 −0.00009765625，诊断 95% 区间为 [−0.00029296875, 0]；OOD 分别为 +0.00005738038 与 +0.00007073122，区间为 [0, 0.00017214115] 与 [0, 0.00021219366]。均值、尾部风险、Brier 并不一致偏向同一方法，不能用代理目标排名声称已替代传统训练。joint 在 IID 的本次 payoff 与父模型相同，增益来自 OOD；经验区间 [0,0] 不是对未来世界零差异的保证。

## 精确分布审查与真实负例

独立实现以 Fraction 重新计算每个相关 PMF 的均值和含分数原子的 CVaR，并在候选与父本支持集的所有联合断点检查 CDF。共完成 128×2×5＝1,280 个比较，同时从封存 forward 与 law graph 复核后验覆盖、停止动作、occupancy、调用/费用/完成率和可达状态 Brier。精确 CDF 核验额外耗用约 0.867 CPU 秒，没有模型前向。

| 守卫 | learned FOSD /128 | learned 严格改善世界 | independent FOSD /128 | independent 严格改善世界 |
|---|---:|---:|---:|---:|
| joint | 128 | 8 | 128 | 8 |
| joint_gradient | 128 | 9 | 128 | 9 |
| analytic_joint | 128 | 24 | 126 | 22 |
| unknown_joint | 128 | 0 | 128 | 0 |
| joint_no_sign | 126 | 8 | 126 | 8 |

learned law 的 57,579 个状态和 961 个父结构可达状态全部被包络覆盖，最大 bank/posterior 差约 4.44×10⁻¹⁶。independent law 的覆盖数分别为 0/57,579 与 0/961，最大差约 0.05372；每个世界都有正占用的漏覆盖状态。joint 在 independent 下的 128/128 是本次有限经验结果，不是满足了覆盖前提的证明。其可达状态 Brier 不退化的世界仅 101/128；joint_gradient 为 100/128，analytic_joint 为 81/128。

**去掉符号测试的真实反例。** confirmation/b1/iid/10、learned law、state 423：父概率 0.4813586493，候选 0.5046309910，真实 q＝bank＝0.4929948203，posterior 确实在包络内，Put(4) 却切为 Call(5)。Brier 不退化和停止路径不变仍无法阻止 payoff 退化。该世界 Δmean＝−0.002241657512，ΔCVaR95＝+0.000672497254。在 payoff 断点约 −1.11 处，

\[
F_{\mathrm{candidate}}-F_{\mathrm{parent}}
=\frac{90932431718632595819797602295}
{81129638414607810973395568295936}
>0.
\]

这使“必须加入安全符号约束”得到未见确认世界中的消融证据，不只依赖人工反例。

**law 覆盖失效的真实反例。** confirmation/b1/iid/2、independent law、state 424：bank＝0.4979586210，实际 posterior＝0.5087860261，父概率 0.5147376037。analytic_joint 按自己的 bank 将 Call(5) 改成 Put(4)，但该 bank±10⁻¹⁰ 并未覆盖评估 posterior。该世界 Δmean＝−0.035144104293；约 −1.05 的 payoff 断点上，

\[
F_{\mathrm{candidate}}-F_{\mathrm{parent}}
=\frac{39568743749789}{2251799813685248}
\approx0.017572052147>0.
\]

这个失败没有推翻有覆盖前提的定理；它说明把 learned-law 数值 margin 当作真实环境的 posterior 置信带会失效。未知 law 的 [0,1] 区间返回 identity，本次完全保持父 PMF；这对应信息不足时不能保证非零改进的边界。

## 已闭合和仍未闭合

已闭合的是：实际 checkpoint 与新数据的身份核验、旧历史排除、固定有效组对接、强制符号约束的必要性消融、learned-law 条件保证的逐世界验证，以及 LP/Adam 在相同代理问题上的真实比较。没有闭合的是：纯共享权重实现完整守卫、未知或错设 law 下的收益保证、全网络训练优势、六模块联合编辑以及绑定风险和物理计算价格的生产 NDU。此次 E6 结果也不构成 Pocket4 交易收益证据。

下一步结构研究只能重新声明探索阶段：保留开发数据中的全部允许动作分支，检查当前不可行性是否来自过早固定 teacher 分支；不能用已经看过的 128 个确认世界调参后再次把它们叫作未见确认。

## 可追溯文件

- results/actual_confirmation/actual_confirmation_cohorts.json 与 CSV：48 项固定组比较。
- results/actual_confirmation/exact_fosd_independent_review.json.gz：1,280 项精确 CDF 及前提核验。
- results/actual_confirmation/NEGATIVE_WITNESSES.json：六条负例的精确分数、覆盖状态与终端符号证据。
- results/actual_confirmation/KEY_RESULTS.json：聚合质量、开发合同与采样摘要。
- results/actual_confirmation/ANALYSIS_EXECUTION.json、COLLECTION_RECEIPT.json：执行与小包收集身份。
- analysis/visuals/e6_confirm128_quality.png、SVG、display_values.csv、figure_provenance.json：全部 12 臂、两 law、三指标的科学图及精确来源。
