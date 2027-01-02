# Hepta Neuron / HeptaTrader Weight-Space Programming — 当前结果 R31

本轮完成了八个固定字段的 5632 次原 C.score 消费者执行与完整保存输出复核，完成 Pocket4 当前进程、模型身份与日志的只读核验，补齐共同 H 逆变换下的 NDU 排序、单位、凹性和成本定理，并实际生成了新的 19 函数 HIA guard Core。两条 HCSN KKT → F32 固定路径产生了可保存的候选，但运行整体在最终运行时一致性检查失败，原 FAILED 完整保留。

消费者结果没有证明统一能力提升：两种表示均为 TRAIN 324→346，IID 原联合流 20→22，高风险原联合流却为 24→22；恢复字段与当前非负残差字段的分类决策完全一致。新 KKT 的两份 F32 payload 尚未进入该消费者实验，不能混同为这组质量结果。

以下逐项区分数学结论、真实执行、保存字节和模型质量。金融全成本与动态 NDU、First-Passage/Reset 的真实状态合同、同域同目标 BP 对照、新确认集和通用原生规划器仍在推进。全部 blocker 和实际持续 20 小时完成状态均未登记为关闭；生产采用与真实交易调用为 0。用户显示日期使用 America/New_York，本报告日期为 2027-01-01。

## 1. 原目标的当前定位

| 原目标 | 已有依据 | 本轮推进与剩余接口 |
|---|---|---|
| 状态表示 | 实际 checkpoint、48-feature / 96-word 字段、原 TRAIN 与暴露流已冻结 | 原保护域与可存储编辑分开检查；价格解码器部分 profile 本身不在可用域，权重编辑不能补齐缺失的输入语义 |
| First-Passage / Reset | 仓内已有相关解析和有限模型研究 | 最新双相程序计算终点符号概率，六路径增量未新增吸收、survival、停止或 reset 算子；需要真实事件、费用和预算后继接线 |
| Call / Put 双通道 | 原消费者能输出两通道；新 Rust pair 保留完整 16 状态相关后验 | ACT / ESCALATE 标签仍不能直接解释为金融 Call / Put；新的 pair 尚未进入混合 Cell variant |
| Belief | 联合 belief 特征与显式后验程序均有实现 | 保留联合相关性，不用各切片独立归一化替代；真实条件律和外部校准仍需证据 |
| Continuation Q | 当前 Q32 能消费线性 negative-Brier utility | 它仍不是完整的动态金融后续策略价值；单节点好分数不能替代完整策略比较 |
| NDU 价值控制 | 原有限算子、误差门、混合律与共同盒数学已推进 | 必须共同绑定 payoff、law、beta、Delta、费用单位、策略类及实际执行 owner |

当前工作不把函数值正确、域内可行、连续最优、F32 可行、固定消费者改善和新任务净收益混成一个验收结论。每一层都保存自己的输入、输出、工作量与失败记录。

## 2. 实际 checkpoint 与 Pocket4 当前状态

纽约时间 **2027-01-01 21:31:50** 的只读核验确认：trainer 服务 active，但 PID 3370 实际运行 historical_training.resident_resource_guard，状态为 sleeping、1 个线程、主线程 children 为空；进程起始身份前后相同。控制器为 **RUNNING=0 / HOLD_NEW_TRAINING_FORWARD_WINDOW**。这次没有收集新训练数据，mature / new-mature 行数仍未知。

配置父模型与最新登记 child 的四份 candidate / adapter 文件均与研究固定原件 SHA256 一致。父模型创建于 **2026-10-06 22:11:42 EDT**，child 创建于 **2026-11-04 17:17:07 EST**，分别约 87 天和 58 天 4 小时 14 分钟以前；旧训练日志的完成标记也在 child 的该完成时刻。服务 active 不能转写为正在产生新模型。保留的 NO_FORWARD_TRIAL 回执 future observations=0，也不能转写为测出了新性能失败。

当前收益快照中的 2 条 PnL 是 5 条 execution 的子集；五条均非 Laya on-policy，均不允许 policy gradient，behavior ID 均不对应本次固定父或 child。整体费用闭包尚未完成。feed 为 16 次失败、0 条报价、CAPTURE_UNAVAILABLE。没有解除训练 hold、改动生产模型或执行交易。

只读任务实际打开 11 个文件、读取 322675 B；保存完整 stdout 92979 B，以及原 327716 B 日志中的最后 65536 B，未冒称完整日志。完整原件与此前 16 次 purpose-tool 返回已合并保管。

原 Pocket r5 小对照仍保留：parent Brier 0.7949825836913207，direct 0.7949743680855335，BP 0.7949813768438904；命中数同为 9，40 条 ACT 全部 ESCALATE。更完整的已暴露消费者曾出现 child Brier 0.79900158、差于 parent 0.7989988。这些历史诊断没有关闭端到端收益问题。

证据：[当前身份与完整只读复核](pocket_current_identity_v12/actual_complete/)；[原只读源码](pocket_current_identity_v12/readonly_source/)。

## 3. 最新公开 Weight-Space Programming 方法与复现范围

公开方法检索与原源码复现接续上一轮固定资料：

- [Weight-Space Compiler](https://arxiv.org/abs/2612.46094)：固定 2026-12-29 公开版本及其源码身份。当前-source 机制复现已执行 24 次 compile、28 次 Torch、12 次 NumPy、4 次 splice，保存 90 条记录。它验证特定编译与编辑机制。
- [ALTER 官方项目](https://lzrbit.github.io/ALTER/)：已经在正常 Colab 上实际运行原作者的公开低秩 ridge 示例及同一目标的两组 256 步 GD 基线。本轮补上独立的保存算术复核。
- [SELFWRITE](https://arxiv.org/abs/2611.29513)、[WeightCode](https://arxiv.org/abs/2611.25476) 与 [Weight-Space Weather](https://arxiv.org/abs/2612.11187)：公开材料、接口和可获得源码用于方法对照；各自的完整 agent 会话、隐藏 checkpoint 和作者私有评测没有被自动视为已复现。

公开工具和有限示例支持“Agent 提出有结构的参数修改，由独立程序验收”这条路线。它们没有证明 GPT 能从任意原始权重中直接、可靠地读取完整神经电路，也没有赋予当前 Hepta checkpoint 未经验证的质量优势。

### ALTER 的实际直接编辑与训练对照

原作者公开实例为 seed=0、输入维 24、输出维 16、rank=4、40 个新样本和 200 个保护样本。四个相同目标的保存值如下：

| 状态 | 同一目标值，越低越好 |
|---|---:|
| 初始 | 411.5628648754296 |
| 直接解析编辑 | 0.7052909052168512 |
| Dense GD，256 步 | 0.8231131985746583 |
| 固定 B 的 A-GD，256 步 | 0.9989170019114042 |

本轮独立复核读取 19 个数组、3917 个 binary64 字，执行 3 个精确矩阵乘积、8 个二次目标、4360 个 dot、84480 个乘积和 100 个比较，保留 211 条记录。四个终点目标均满足原先冻结的绝对加相对 1e-9 容差。CPU 0.22422003 秒、记录壁钟前缀 0.408110609 秒，显式计账有理数分量峰值 329 bit。

这次是对保存数值的独立核验，没有再运行原 512 次训练更新，也没有重建每一步中间权重。它给出这个公开目标上的可靠直接编辑对照，不是 HeptaTrader 同信息、同总算力、同金融净收益的胜出证明。完整 80 个原成员与新增 21 个审计成员共同保全。

证据：[保存审计](alter_public_reproduction_v1/saved_audit_actual/)；[独立源码复核](alter_public_reproduction_v1/saved_audit_independent_review/)。

## 4. 两个真实 HCSN 连续解的精确独立验收

原 private12 运行曾在 journal cap 处失败，保留了两个 HCSN 规划点。原失败状态保持不变。本轮对这些保存点执行了一个新身份、独立边界和完整原件归档的 saved-only 验证。

固定域为 12 维、379 行：12 个非负条件、1 个原 zero-posterior parent 加权 L1 预算、354 个原 TRAIN 保护行，以及 12 个有限字 hull 上界。它不是任意神经网络参数的全域，也不是依据新标签重建的域。

独立验收实际完成：

| 检查 | 数量 |
|---|---:|
| 有理输入 | 5017 |
| 原锚可行性行 | 379 |
| 两个点的 slack | 758 |
| Complementarity | 23 |
| Stationarity | 24 |
| Primal-dual 相等 | 2 |
| 完整数学记录 | 1186 |

CPU 为 2.272154 秒，最终 fsync 后壁钟为 3.304477316 秒；39 个源码绑定、314 个运行时键均按冻结合同检查。返回有理分量的实际峰值为 5883 bit。

对约束 \(c_i+g_i^\top a\ge0\)，保存乘子非负，stationarity、可行性与互补同时成立。凸目标的这些条件足以证明保存域内最优，无须把 Slater 或 LICQ 当作本次充分性证明的额外前提。L1 点是该域内全局最优；正定对角二次目标严格凸，因此 L2 点在该域内唯一。

L1 的物理值还要加原 old-field 常数。L2 的保存目标是 posterior 加权平方值的一半，物理 posterior 值为两倍；没有由此补出未知的 old48 L2 常数。审计也没有重新调用 proposer、domain builder、solver 或模型。

证据：[实际公共记录](primary12_private_colab_v1/saved_hcsn_kkt_local_v2/actual_public/)；[冻结源码](primary12_private_colab_v1/saved_hcsn_kkt_local_v2/source_owner/)。

## 5. 连续最优到 F32：明确能保证什么

新理论固定插值起点为原 current \(a^0\)，预算参照仍是原 zero-posterior parent。对每个固定目标 \(a^\ast\)，连续线段

\[
a(\tau)=(1-\tau)a^0+\tau a^\ast
\]

保持原凸域。实际存储却是

\[
\widehat a_h(\tau)=2\,\mathrm{RN32}_{\mathrm{even}}
\left(\frac{a_h(\tau)}2\right).
\]

舍入误差会改变保护行的 slack，连续可行无法直接替代字节验收。

已给出两个严格反例：一例整条线段位于活跃可行面，所有发生改变的量化点均越界；另一例在线段上保持严格正保护 slack，但离散格点间隔仍使全部改变后的量化结果不可行。由此，“原锚的保护 slack 严格为正”也不足以证明存在有效的正 tau 编辑。

可以保证的是原字舍入平台：每个原可表示半字周围存在一个保持原字的邻域。固定的 63 个正 dyadic tau 不一定已经进入该邻域，因此协议最后显式使用 tau=0 原字回退。

新有限协议逐目标固定尝试 \(1,1/2,\ldots,2^{-62}\)，再原字回退；选各自第一个完整通过者，不根据消费者质量选择目标或步长。原 old24 两行共 48 个 F32 字保持不变；最终物理 payload 重新独立解码，重验全部 379 行和原预算 4。半字未变时保留原四字，包括 ±0。有限探测耗尽不等于全 F32 域无解。

该协议现已实际运行 r2 一次。两目标均在 τ=1 未通过、τ=1/2 首次通过；L1 / L2 分别改变 28 / 32 个物理 F32 字、对应 7 / 8 个有效系数，原 48 个旧字保持不变。两保存 payload 在内部最终检查均通过全部 379 行。实际完成 4 次候选探测、48 次 RNE、1488 次 RNE 搜索比较、3411 次行检查，观测有理数最大位数为 2965。直接子进程已收回，外层完成耗时 2.605474 秒，worker CPU 2.065610 秒。

**整体结果仍是 FAILED，权威外部退出码 1，失败门为 RUNTIME_AFTER_UNCHANGED。** 原进程未保存 after-runtime 对象。后续隔离的元数据诊断只读取固定 ZIP 的中央目录，观察到延迟加载 encodings.cp437，说明预加载缺漏可重现；它不能还原原失败进程的完整差分，也不覆盖原失败。

两份 payload 与完整失败前缀已经保管。下一步独立检查保存物理字、原 379 约束、原预算和预先指定的线性 L1 / 二次 L2 成本 readout，不重放路径、RNE 或 solver。原目标是权重成本；L2 目标等于物理后验加权平方范数的一半。此运行没有计算新成本值，没有模型质量消费者，没有 F32 离散全局最优或 NDU 改善结论。

证据：[完整证明与固定计划](primary12_private_colab_v1/hcsn_kkt_f32_path_plan_v1/)；[实际失败与完整保管](primary12_private_colab_v1/hcsn_kkt_f32_path_owner_v1/first_actual_failure/)；[r2 源与独审](primary12_private_colab_v1/hcsn_kkt_f32_path_owner_v1/source_r2/)。

## 6. NDU 混合律、尖锐共同盒与有限候选结构

采用

\[
J_p(g)=E_p g-\beta\Delta
\left(\sqrt{1+\operatorname{Var}_p(g)/\Delta}-1\right),
\qquad \beta\ge0,\;\Delta>0.
\]

### 6.1 逐 law 共同盒的尖锐条件

对共同盒 \([a,b]\)，令 \(R=b-a\)。当 \(0<p<1\) 时定义

\[
L(p)=\frac{R(1-p)}
{\sqrt{1+R^2p(1-p)/\Delta}}.
\]

整个盒上的逐坐标单调，当且仅当每个有正质量的非退化坐标满足 \(\beta L(p_i)\le1\)。它可通过有理条件

\[
1+\frac{R^2p(1-p)}{\Delta}
-\beta^2R^2(1-p)^2\ge0
\]

检查。p=0、p=1、R=0 分别处理。\(L\) 严格递减，但不能据此宣称上述多项式余量也在所有参数下单调。

跨 law 的条件使用正支持概率的下确界。投影包含 0 且同时包含任意小正概率时，才需要相应 \(\beta R\le1\) 的极限条件；非凸集合 \(\{0,1/2\}\) 的正支持下确界是 1/2，不能错用 0。

本轮 fixed22 实际一次运行 22 次 analyze，16 个返回、6 个预定 ValueError，保存 22 条记录；CPU 0.361080285 秒，外层已回收子进程的壁钟 0.441693451 秒。没有调用模型或原生 SDK。

### 6.2 混合 law 不能普遍只验顶点

固定 law 下的有界序条件，不能推出 ambiguity polytope 上的 NDU 最差值只在顶点出现。本轮 fixed18 保留一个“两个端点为正、内点为负”的配对差反例，以及一个“分别取下界很差、实际配对差恒为正”的例子。

fixed18 实际有 13 个返回与 5 个预定拒绝，共 18 条完整记录；CPU 0.793454985 秒，外层壁钟 0.882868810 秒。之后的独立保存检查按原字记录和冻结手推 oracle 核对，没有再运行 Fraction 或 isqrt。

### 6.3 两律固定配对差的驻点上界

对两个固定 law 的线性混合 \(\theta\in[0,1]\)，两组固定 payoff 的均值为 affine，方差为 quadratic。写

\[
G(\theta)=J_\theta(g_1)-J_\theta(g_0)
=A+B\theta+k(\sqrt{P_0(\theta)}-\sqrt{P_1(\theta)}),
\]

其中 \(k=\beta\sqrt{\Delta}\)、\(P_j>0\)。定义
\(\kappa_j=d_j^2+4b_j^2(\Delta+c_j)\)，则

\[
G''=\frac{k}{4}
\left(\frac{\kappa_1}{P_1^{3/2}}-
\frac{\kappa_0}{P_0^{3/2}}\right).
\]

当两项非退化时，曲率零点等价于两个二次多项式成固定比例，至多有两个；恒等退化需单独处理。Rolle 定理给出非 affine \(G\) 至多三个不同驻点。全区间最小值由两个端点及这些候选驻点取得。

这是一条减少精确搜索范围的结构定理。当前实现只输出固定点曲率符号、形式多项式系数和退化分类；16 个手推例仍为 source-only。没有执行根隔离，也没有把“五个位置”替换成五次普通浮点评估。曲率零点与驻点不同，\(J(g_1)-J(g_0)\) 也不能换成 \(J(g_1-g_0)\)。

### 6.4 单位协变

对共同 \(\alpha>0,c\)，若 \(g'=\alpha g+c\)、\(\Delta'=\alpha^2\Delta\)、\(\beta'=\beta/\alpha\)，则 \(J'=\alpha J+c\)，共同盒门也保持。这要求所有状态和候选使用相同平移与缩放；不适用于任意 nonlinear log/PnL 变换或策略相关的平移。

证据：[共同盒](ndu_common_box_order_v1/source/)；[fixed22 实际](ndu_common_box_order_v1/fixed22_actual/)；[fixed18 实际](ndu_mixture_log_bridge_v2/reference_component/fixed18_actual_owner/)；[配对曲率](ndu_paired_mixture_critical_points_v1/)；[单位协变](ndu_common_box_order_v1/unit_covariance/)。

### 6.5 共同 H 逆变换、控制目标和费用

对 \(H_h(u)=u+h[\rho u+\lambda\log\cosh u]\)，假设 \(\rho>\lambda\ge0,h\ge0\)，记 \(K=H_h^{-1}\)、\(d_\pm=1+h(\rho\pm\lambda)\)。固定同一个 K 时，单一目标的 argmax 保持，且单调连续逆变换与 inf 交换。若同一对结果的 F 差有下界 L，则 U 差的下界在 L≥0 时为 \(L/d_+\)，L<0 时为 \(L/d_-\)。

这不意味着配对差的驻点保持。完整证明给出了原差最大点在 0、逆变换后最大点严格移入 (-1,0) 的解析反例；前节固定两律差的驻点上界不能直接移植到逆变换后的差。

单位变换 \(g'=\alpha g+c,\beta'=\beta/\alpha,\Delta'=\alpha^2\Delta\) 必须同时使用完整共轭 \(\widetilde H(v)=\alpha H((v-c)/\alpha)+c\)。标准 log-cosh 参数族通常不对平移或非平凡缩放封闭。只改 payoff 和 β/Δ 并不足以保持整个 NDU 方程。

固定 law、仿射 payoff 和凸控制域时，F 凹、K 单调且凹，因此 U 凹；固定 ambiguity set 的逐 law inf 保持凹性，动作 max 一般不保持。若成本在 U 之后扣除，最大化 \(K(F)-C\) 的驻点条件是 \(\nabla F-H'(U)\nabla C\) 配合相应约束，而不是直接优化 F-C。证明包含 F=w、C=w/2、H'=3+tanh 的反例，两个最优端点相反。

上述定理及逆变换残差误差界已经完成全文独立复核。实际金融 payoff / law、First-Passage、reset、联合 mark 与费用、续接策略和执行成本仍需原消费者绑定；不能仅凭抽象定理宣告全局 NDU 已接通。

证据：[完整证明](ndu_common_h_bridge_v1/source/)；[独立证明复核](ndu_common_h_bridge_v1/independent_review/)。

## 7. 八字段原消费者：实际结果与公平对照约束

一次固定执行已完成，权威外部 exit 0、输出完整且持久、直接子进程收回。外层耗时 2.602348 秒；24 份原输出合计 2032198 B 已完整保存。八字段为 HCSN 与 EWMA 各自的 parent、mixed-sign control、nonnegative residual / current、fixed recovered。这里的 recovered 是上一轮原 τ=1/2 恢复字段，**不是第 5 节新 KKT 的 L1/L2 payload**。

| 实际工作 | 完成数量 |
|---|---:|
| TRAIN 原 C.score | 3072 = 8 × 384 |
| 暴露流原 C.score | 2560 = 8 × 64 × 5 |
| C.score 总调用（进入=返回） | 5632 |
| F64 行点积 | 11264 |
| 原保存输出逐位比较 | 1920，全通过 |
| TRAIN 原保护动作一致性 | 708，全通过 |
| 语义标签 | 448，预测密封后才解码 |

原始 C.score 没有再运行。独立复核仅从保存输出重新计数 5632 个 payoff、8 个 TRAIN 总计、80 个 family × method 总计及 32 对镜像，全部匹配。

两种表示的以下命中数相同：

| 固定字段 | TRAIN /384 | 高风险 ORIGINAL_JOINT /32 | IID ORIGINAL_JOINT /32 |
|---|---:|---:|---:|
| parent | 324 | 24 | 20 |
| mixed-sign control | 348 | 24 | 22 |
| nonnegative residual / current | 346 | 22 | 22 |
| fixed recovered | 346 | 22 | 22 |

recovered 相对 current 的分类动作改变、修复、退化均为 0。相对 parent，高风险为 0 修复 / 2 退化，IID 为 2 修复 / 0 退化。保护的 354 行以 current 为动作锚，recovered 命中 332；其余 30 行命中 14。预算参照则是 zero-q parent，两个参照不能混用。

64 条暴露流为 32 对依赖镜像、每个 family 16 对，仍不是未暴露确认集。raw score 不是概率；本结果是终端 Z 分类，不是 ACT / ESCALATE 决策、完整金融 payoff 或全局动态 NDU，未报告 Brier / NLL 校准或统一净收益改善。

**同域同目标 direct / BP 设计继续推进。** 原物理 head 为 2×48；固定旧 48 个物理字并保持四字反对称模板后，只有 12 个自由系数。放松 q 对的等幅条件而保留符号与两行中心化可得到 24 个物理系数；全 48 自由维度需要释放旧列，属于另一任务。原 q(h,z) 是联合质量，每对和为随历史变化的 P(h)，不能误写为 1。若保存输入、保护约束和权重成本严格镜像对称，凸目标的 24 域最优点可能落回 12 子域；先做保存输入对称性核验，再封存最终对照。两组 KKT 的权重成本最优不等于监督任务最优。

证据：[完整实际摘要与独立保存输出复核](fixed_field_consumer_v1/actual_complete_v1/)；[源码](fixed_field_consumer_v1/source_owner/)；[科学复核](fixed_field_consumer_v1/independent_scientific_review/)。

## 8. 最新 main 的研究进展如何改变诊断

固定新 main 为 a6131f1d00a6821f4faf4bdaf6f4c6ea9832a3a4，较先前 pin 增加 17 个提交、233 个 changed files。HeptaRuntime 与 HeptaTrader 的已观察 main 仍分别为 837d0b1b78c1230b6953dcc6a35a738799961df7 和 a8711309425905e30945e14aac20390e74455d89。

六路径独立源码审查确认：

- 新 pair 保留完整 16 状态 posterior 与持久 goal；它是显式 Rust P32 程序。cell_mixed 仍无 pair variant，generic typed journal 测试源码也不等于真实 Pocket 采用。
- phase_belief 主要开放 propagate 可见性；native stem 改动为等义固定 8 字节提取，ABI 不变。
- Gaussian transport decoder 新增完整 seed/step 重构与字节比较，但身份绑定不自动提供模型真实性、历史或 owner 权限；offset136 仍是最近观察前预测。
- 这些增量没有新建立 First-Passage/Reset，也没有新增“当前 checkpoint 已改善”的实际调用。

Root 另读了固定 main 的费用、NDU 训练目标和全模态进展报告。已报告的四臂真实训练各完成 6 次更新，NDU 臂在相同结构下的 validation/test 共同 U 略低于 mean 臂；全部终态 speech MSE 差于静音与 train-mean speech。原训练只按整体 F 增量接受，允许图像改善抵消语音退化。这给出了明确的目标层机制，尚不能据最终点的小权重扰动认定唯一因果原因。

费用感知动作报告保存 8525 个固定决定，其中 6600 个在各自声明模型律下取得严格条件效用改善；四个正费率下的 220 套策略均有正的同模型 episode 下界。但完整风险域比较仍没有严格正下界。修复费用目标没有自动消除模型错设。

新费用理论还要求保存“事件标记、后继与费用”的联合 law：抵达相同后继但费用不同的事件不能先平均，否则 NDU 二阶矩会变化。连续模型的 \(\beta M\le1\) 条件，也不能直接替代有限步净后继盒 \(\beta(M+K)\le1\) 或对应的尖锐门。

这些是仓内已有实际结果和新有限模型定理的来源审计，未在本轮重跑那些训练或全部仓库测试。代码增量的独立依据见 [a613 六路径审查](upstream_main_a613_source_review_v1/)；相关主线资料位于 research/ndu_portfolio_continuation_20261229/marked_event_cost_closure_20270101 和 research/cell_system_review_20261231。

## 9. 原生 HIA WSP：已实际生成新 guard Core

此前保存候选的 587 install / restore 事务路径、582 个范数条目与 591104 个独立配对检查仍有效，其范围是该保存候选的原生事务与范数子域。

新的 raw48 dyadic / u512 方案把 96 个 F32 与 48 个 F64 的解码、整性、量级和 RMS 门留在 HIA 内，host 仅搬运原始字。有限资格源码和全文独审已完成；48 个固定例包含 28 个行检查、20 个原 parent 预算检查，其中 26 个完整算术例、6 个格式拒绝例、16 个 unsupported/discard 例，另有 8 个 host 包格式拒绝。预定两次目标编译、96 次 VM、96 次 native；这些仍是资格计划，尚未计为实际执行。

原源码预置启动曾返回 UNKNOWN，随后通过正式 retirement 管理接口封闭该原身份的未来启动。历史结果仍未知，未证明旧进程当前静止，也未把未知历史改写为无效果。新审查的有界字节传输用独占目录完成 31 份源码物化并逐字核对，外部 exit 0。

实际 Node 身份为 /usr/bin/node、v22.23.3，原文件前后哈希相等。原 author 随后只调用一次，外部 exit 0，生成 **331253 B、19 函数**的 Core，SHA256 **2991c75c0234b3c5d4e07e2784ffd680b61f834beac018225b8e893632aae26d**；生成器确认原 9 helper 值一致、无 exports。尚未调用 SDK、编译器、VM 或 native。派生 Core 独审、当前 SDK 元数据及实际有限资格正在按依赖顺序推进。

完整子系统沿同一冻结对象连接：参数与输入身份 → 解析域 / 电路映射 → 固定目标规划 → 存储字验收 → 原消费者与完整成本比较 → 原 owner 安装和回滚。Agent 提出编辑方案，采用必须通过已绑定的数值、语义和事务条件。

证据：[有限源码](native_guard48_v1/finite_source_owner/)；[独立源码复核](native_guard48_v1/finite_independent_review/)；[实际物化与一次生成](native_guard48_v1/source_generation_actual/)。

## 10. 原 EWMA Colab 失败已经定位到准备阶段

原任务 wsp-bd719729-primary12-ewma-private-colab-v1 的 26 条阶段原记录已完整恢复并核对文件 SHA、每条 canonical hash、前后链接和 12 对 ENTER/终结配对。

实际顺序是 prepare_execute ENTER → builtins.RuntimeError RAISE → refresh FileNotFoundError → 正常 disconnect。结合同 SHA 的 adapter 控制流，可以确认本地 science_wrapper_execute 没有到达。远端 prepare 是否产生了目录/claim 等副作用、远端是否已停止，仍缺终态证明。

Root 只对原账号、原 provision key、原 adapter job 发出一次正常 cancel。取消意图已持久化，但实际结果仍为 unknown、submit_attempts=1、stopped=false、cloud_receipt=null，最新 refresh_error 为 IntegrityError。之后原 normal inspect 仍为 RECONCILIATION_REQUIRED。CLI exit0 不等于远端停止，也不等于资源已释放。

该原身份继续保留；没有强制释放、改 profile、换 key 重跑或把未知填成成功。完整阶段原件与本轮控制观察均已保存。

证据：[原阶段与源码控制流](primary12_ewma_private_colab_v1/original_phase_capture/)；[正常操作观察](primary12_ewma_private_colab_v1/root_normal_observations/)。

## 11. 继续推进的 blocker 与已关闭子项

| Blocker | 当前状态 | 下一项实际闭合条件 |
|---|---|---|
| 八字段原 C.score 执行与保管 | 完成；5632 返回、1920 逐位复现、708 保护通过 | 质量出现跨分布取舍，不能关闭能力提升 |
| primary12 可存储编辑 | 两保存 F32 候选内部通过；整体运行 FAILED | 保存物理字独立核验、原成本 readout、随后原 F64 消费者 |
| 同域同目标 direct / BP | 域与镜像退化风险已明确 | 保存输入对称性核验、相同目标约束与总成本的实际对照 |
| 原金融 NDU 合同 | 共同 H / 单位 / 凹性 / 后扣成本证明完成 | 同一实际 payoff/law/费用/偏好/续接策略的可用消费者 |
| 新 Pocket 数据 | 当前 controller RUNNING=0、hold、feed 0 报价 | 可用未暴露确认集和完整行为/费用记录 |
| 原生通用 WSP | 新 Core 实际生成；保存候选事务此前通过 | 派生 Core 独审、SDK 元数据、VM/native 与实际 708 行及 owner 联合验收 |
| EWMA 原云任务 | 原本地准备异常已定位，原远端状态仍未知 | 原身份终态或停止依据；不以新任务覆盖未知历史 |
| REA 完整作者复现 | 公开机制、ALTER 实际对照及算术复核已推进 | 可获得的完整 agent 会话 / checkpoint / 同任务评测 |
| 真实跨任务净收益 | 未闭合 | 校准条件律、全成本、保持约束与长期独立任务结果 |

源审通过、有限例通过、失败原因定位均按具体范围记录。原失败数据、已暴露样本属性和金融任务边界不因后续工程通过而改变。

## 12. 完整原件与交付索引

| 原件 | 字节 / 成员 | Library 当前版本 |
|---|---:|---|
| Fixed_Field_Consumer_Complete_Actual_v1.private.zip | 904624 / 156 | 8eb95f70…，v0 |
| HCSN_F32_Path_First_Actual_Failure_Complete_v1.private.zip | 2173145 / 83 | 1d3c2f29…，v0 |
| Pocket4 当前身份与完整只读复核私包 | 137330 / 36 | 18a0149b…，v1 |
| 共同 H 完整证明独审包 | 38492 | 14687172…，v0 |
| PRIMARY12_HCSN_Saved_KKT_Actual_Complete_v2.private.zip | 2125431 / 65 | 433cd642…，v0 |
| NDU_Mixed_Law_Fixed18_Complete_v2.private.zip | 71807 / 41 | 4a8ce441…，v1 |
| NDU_Common_Box_Fixed22_Complete_v1.private.zip | 70154 / 44 | 4b7b7891…，v0 |
| ALTER_Normal_Public_Complete_v2.zip | 313460 / 101 | f7e3fb92…，v1 |
| EWMA_Original_Job_Observation_Custody_v1.private.zip | 58265 / 44 | c16cecfe…，v0 |

完整 Library ID、SHA256、版本以及原请求 / 终态保存在各组件 custody receipt 和 CURRENT_EVIDENCE_STATUS.json。消费者完整包包含全部 24 个实际原输出及传输前缀；F32 完整包保留失败与两个已保存字段，不把归档完成视为科学成功。

持久工作区曾反复 ENOSPC，临时内存盘也曾因重连丢失；只从已保存原件恢复控制与字节缓存，未重跑已完成科学。原源码预置 UNKNOWN、本地传输失败及先前实验失败均保留。R30 及更早历史可从父提交 **9cb107bf87d1f0c6de85a3c67825f225feb25a26** 读取；当前状态保留历史字段并新增 R31 结果。ARTIFACT_MANIFEST.json 绑定本研究目录的完整叶节点。
