# 从 Belief 不变性到全局 NDU 约束的直接编辑

## 1. 已有真实结果排除了哪条路线

来源为 Runtime `c6e41dde28bf828823ee10dca7d09a13af836209` 的
`belief_projection_t6_actual_v1` 源码和 HeptaTrader
`2b5d7ee927d9c2a08498dd2b9aca091ac9fa8f07` 的完整保留结果。
模型是独立的 85→48→4 F64 Belief 分支；原 Q/STOP 网络保留。将预定的
20 个 nuisance 输入列置零，确实消除了 4986 个 CB 信息类内的输出差异。
这是表征不变性修复，不是价值最优性条件。

本次对四臂、每臂 64 根共 256 条原记录作有理数重算。三个投影臂的完整
根结果对象相同；它们代表一个 outcome family。PROJECTED_BELIEF 的
四组 primary 均值增量是：

| 组 | 原记录的精确分数显示值 |
|---|---:|
| IID / learned | −0.004009870865973 |
| IID / independent | −0.003836419339964 |
| OOD / learned | +0.009943259099499 |
| OOD / independent | +0.013545870482732 |

整体均值增加约 0.003910709844073；9 根下降，5 根上升，50 根相等。
6 根 lower-CVaR5 下降，9 根负收益概率上升。原合同要求四组 primary
不下降且至少一组严格增加、全部 64 根 CVaR 不下降、全部 64 根负收益
概率不上升。ES0 是原报告项，不能事后改称原准入条件。

这些数值来自已暴露的发展世界和两个固定 law。本次只重算保留字段，
没有再运行 Actor、价值 DP、风险 DP 或模型训练。

## 2. 统一缩小“采用概率”无法挽救这次投影

令 A 为原策略，B 为三个 outcome-identical 投影策略中的任一个。两者在
T6 前具有同一完整前缀，故到达占用和费用相同。考虑在终端以同一个
$\lambda\in[0,1]$ 采用 B、否则采用 A 的随机策略。每个根的收益 law 为

$$P_\lambda=(1-\lambda)P_A+\lambda P_B,$$

primary 满足 $J_\lambda-J_A=\lambda(J_B-J_A)$。因此两个 IID 组的
严格负增量独立地迫使 $\lambda=0$ 才能满足原组均值门。

负收益概率也对 law 混合线性。任意一个原来增加负收益概率的根都给出
$p_\lambda^- -p_A^-=\lambda(p_B^- -p_A^-)>0$，对每个正 $\lambda$ 违反
原门。

下尾 CVaR 还给出第三条独立排除。对固定 $\alpha=1/20$，

$$C_\alpha(P)=\sup_\tau\left\{\tau-\alpha^{-1}
\mathbb E_P[(\tau-R)_+]\right\}.$$

它是关于 **概率 law** 的仿射函数的上确界，因此关于 law 混合为凸函数：

$$C_\alpha(P_\lambda)\le(1-\lambda)C_\alpha(P_A)
+\lambda C_\alpha(P_B).$$

对六个原 CVaR 下降的根，右侧在 $\lambda>0$ 时严格小于原值。故统一
随机混合不能满足原 CVaR 门。$\lambda=0$ 虽保持原策略，却不满足严格
primary 改善要求。这不依赖重新选阈值或更多评估。

**该结论针对策略随机混合。** 参数插值、logit 插值、状态相关采用率或
新的可观测读出并不等同于这个族，未被上述证明排除。尤其不能把这个
结论写成“所有小步权重修改都无效”。

## 3. 下一步应解的权重问题

让 $s$ 是保持前缀不变后的终端信息状态，$d_i(s)$ 是原策略在根/law
$i$ 下的到达概率。对两个合法终端动作，定义原有的 stored primary
奖励 $r_i(s,a)$ 和包含终端 charges 的风险 law $P_i^{s,a}$。
两种量由原系统分别定义；不得把 stored reward 与 posterior Bernoulli
风险均值默认为同一个随机对象。

令 $a_0(s)$ 为原终端动作，$a_1(s)$ 为另一个合法终端动作；下标 0、1
在此表示原动作与替代动作，不表示固定的 SUBMIT0、SUBMIT1 类别。
设 $z_s\in\{0,1\}$ 表示切换该终端决策。则

$$\Delta J_i=\sum_s d_i(s)\,[r_i(s,a_1)-r_i(s,a_0)]z_s.$$

这是原来 T6 substitution 的全局价值公式。它会自动把不可到达状态的
贡献置零，避免用 1354 个变化的 state×law occurrence 冒充 1354 个
独立有效样本；原投影中只有 14 个变化 occurrence 具有正占用。

相同可观测信息类必须共用决策；目标 law、未来 label、world ID 或
事后 posterior 不能成为部署网络的新输入。原记录中的 posterior 可以
用于声明 law 下的离线目标和风险系数，不能作为线上 teacher gate。

### 固定原分位点的线性风险内近似

对每个被保护的根取原 law 的一个最优下尾阈值 $\tau_i$。定义

$$c_{is}=d_i(s)\left[
\mathbb E_{P_i^{s,a_1}}(\tau_i-R)_+
-\mathbb E_{P_i^{s,a_0}}(\tau_i-R)_+\right].$$

只要 $\sum_s c_{is}z_s\le0$，就有

$$C_\alpha(P_i^{\rm new})\ge
\tau_i-\alpha^{-1}\mathbb E_{P_i^{\rm new}}(\tau_i-R)_+
\ge C_\alpha(P_i^A).$$

负收益概率和 ES0 同样具有线性的 terminal-switch 系数。原组 primary
非下降门也是线性的。于是可以同时最大化全局加权 $\sum_i w_i\Delta J_i$，
保护原合同的风险，并显式计入编辑稀疏度/范数预算。

这里固定阈值给出的是充分条件，可能保守。资格中的精确例子为：原 law
在 −1 上概率 1/40、在 +1 上概率 39/40，CVaR5=0，原阈值为1；新 law
恒等于1/4，真实 CVaR5=1/4，但在原阈值处的表达式为 −14。因此该内近似
拒绝了一项真实风险改善。不能把求得的解声称为所有可行策略的全局最优。

有限支持下可通过枚举/离散选择各根的候选分位点扩展为精确风险条件，
但组合规模会增大。应在冻结搜索空间与计算预算后决定是否值得扩大，
并保留求解器的 gap、全部被比较候选和失败情况。

### 把状态决策约束落到共享权重

单独优化 $z_s$ 仍可能得到神经头无法实现的策略。先令
$b_s^0\in\{0,1\}$ 为原动作的实际二分类标签，$b_s$ 为候选最终标签。
切换量与分类标签之间必须使用

$$b_s=b_s^0+(1-2b_s^0)z_s.$$

当原标签为 0，切换产生 1；当原标签为 1，切换产生 0。只有全部原标签
为 0 的特例才有 $b_s=z_s$。相同可观测信息类必须共用**最终标签**；
如果类内原动作不同，不能额外要求其切换 bit 相同。

对于冻结的合法表征 $\phi_s$ 和线性读出差 $u^T\phi_s+c$，必须同时
加入共享参数的分类约束。例如在声明的正 margin $m$ 与充分的有限
上界 $M_s$ 下：

$$u^T\phi_s+c\ge m-M_s(1-b_s),$$
$$u^T\phi_s+c\le -m+M_s b_s.$$

配合有界参数、稀疏选择和上述全局风险条件，可形成混合整数线性或
二阶锥问题。若实际 tie 规则、STOP 或多动作结构不同，必须直接建模
该规则，不能把二分类约束冒充完整 actor。$M_s$ 应由冻结特征和参数
域推导；任意选大的常数会导致数值松弛和错误判定。

该标签转换修正了本推导首次提交中直接在这两条分类约束使用 $z_s$ 的
写法。终端价值/风险系数仍以原动作到替代动作的切换量 $z_s$ 相乘；
原 256 条记录重算、统一随机混合排除及其结果未改变。修正是数学接口
审查，没有重新运行模型或修改既有实验。

若存在同一 $\phi_s$ 对应相互冲突的必需标签，则固定表征中的精确编辑
无解。此时应通过可观测状态增广或独立 Belief 分支消除信息碰撞，并
重新验证共同信息约束。只在原读出上重复训练不能移除这个结构障碍。

本目录的 `finite_risk.py` 实现精确 law/CVaR/锚点系数算术，并没有声称
完成这个全局混合整数求解器、观测等价检查或神经权重编译器。
`anchor_delta_coefficients` 要求调用方已绑定原 occupancy、互斥终端分量
和 before-law 与原完整根分布的分解关系；它不替调用方验证这些来源。

## 4. 为什么原解析算子正确仍可能缺少端到端收益

解析核正确只约束了转移局部。端到端价值同时取决于信息状态、边界
语义、共享读出和策略占用。各组件应按实际图分别诊断：

| 组件 | 需要定位的对象 | 适合直接编辑/求解的量 | 端到端必须检查 |
|---|---|---|---|
| 状态表示 | 同一表示是否混合不同 pending、观测完成时点或历史信息 | 结构掩码、typed feature、独立支路 | 可观测信息一致性及可达占用 |
| First-Passage / Reset | 吸收、幸存质量与 reset 后重新进入的质量 | 生成元、边界/重置映射的合法参数 | 质量守恒、停止时间、费用与策略时钟 |
| Call / Put | 正反终端事件及共同 strike/horizon 定义 | 联合约束的双读出与反对称/一致性关系 | 两通道联合收益和风险；不能借用 ACT/ESCALATE 标签 |
| Belief | 充分信息、校准、law 偏差、共享隐层干扰 | 保护子空间读出、可观测分支、解析统计量 | 占用加权校准、根价值、原风险门 |
| Continuation Q | 费用、到达时点、终端值与继续值的差 | 共享特征上的 Bellman 条件或有限动作切换 | 完整策略的 occupancy 变化与全局 root value |
| NDU 控制 | 局部 loss 与最终目标不一致 | 全局目标和风险约束下的可实现权重候选 | 原口径、原分组、完整样本与独立保留集 |

对一般有限时域策略，不再保持前缀时，正确的价值差使用**候选策略的**
occupancy：

$$J(\pi')-J(\pi)=\sum_s d_{\pi'}(s)
\left[Q^\pi(s,\pi'(s))-V^\pi(s)\right].$$

直接沿用旧 $d_\pi$ 只对相应固定前缀/终端替换族精确。对 reset 形成的
循环，还需验证有限期展开、折扣或瞬态条件；不能把有限 DAG 推导原封
不动用于可能无限复位的网络。静态根 CVaR 通常也不能用逐状态贪心 CVaR
替换，必须保存原全局风险口径或使用经过推导的增广状态。

## 5. 与 HIA 执行及 Agent 的接口

Agent 的任务是选择可解释的电路假设、提出有限候选族并组织求解。
解析结构提供可验证的状态和权重约束；HIA 执行器负责已批准字节修改、
实际输出检查和逆向恢复。三者的接口应携带：父本/表征/数值 profile
哈希、候选字节、目标/风险定义、编辑掩码、预算、验证集身份及原回滚映像。

当前已实现的八维 HIA dyadic guard 只覆盖其整数范围内的小型精确线性
约束；原 NDU 记录含很大的有理数分母，不能未经缩放误差分析便填入
该 guard。大范围约束需要多精度实现或带方向误差界的定点编译，再对
实际落盘候选进行完整验证。

这条路线能够避免已证明无解的局部搜索，也能把“保持算子正确”提升
为“在声明 law 和模型族内满足全局价值/风险目标”。泛化、真实价格
数据收益和部署数值行为仍必须用各自匹配的实验回答。

## 来源

- [原四臂源码](https://github.com/TrillionniumFoundation/hepta-runtime/tree/c6e41dde28bf828823ee10dca7d09a13af836209/examples/wsp_observable_head_realization_v1/belief_projection_t6_actual_v1/source_v1)：投影、T6 路由、terminal substitution 和原目标合同。
- [原完整结果](https://github.com/TrillionniumFoundation/heptatrader/tree/2b5d7ee927d9c2a08498dd2b9aca091ac9fa8f07/research/wsp_live_audit_20261213_5177/belief_projection_t6_actual_v1)：本次 256 条字段的唯一数据来源。
- [BANK7 原评价](https://github.com/TrillionniumFoundation/hepta-runtime/blob/c6e41dde28bf828823ee10dca7d09a13af836209/examples/wsp_observable_head_realization_v1/terminal_belief_routing_v1/bank7_two_arm_v1/actual_v1/REPORT.zh-CN.md)：直接取解析 bank7 虽修复信息类不变性，T6 臂仍在一个 independent-law 根增加损失概率，说明合法表示与未知 law 下最优并非同义。
- [REA 原项目](https://github.com/morluto/rea)：可借鉴有来源的电路定位和 agent 工具接口；它本身不提供神经权重修改的全局 NDU 最优性证明。
