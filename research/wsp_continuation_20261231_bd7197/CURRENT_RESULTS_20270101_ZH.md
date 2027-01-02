# Hepta Neuron / HeptaTrader Weight-Space Programming — 当前结果 R30

本轮已经完成四项实际执行与保存结果的独立复核：两个 HCSN 连续解的精确 KKT 验收、18 个混合律反例与正例、22 个尖锐共同盒边界例，以及公开 ALTER 复现的保存算术复核。原 checkpoint 的八组固定权重已完成远端逐字节预置、create-only staging 和当前运行环境元数据检查；5632 次原 C.score 消费者实验尚未派发。

这些进展关闭了明确的数学和执行子问题。完整金融收益、First-Passage/Reset 的实际状态与费用合同、动态 NDU 消费者、匹配的 48 维 BP 对照、新确认集和通用原生规划器仍在推进。全部项目 blocker 及实际持续 20 小时完成状态均未登记为关闭。生产采用和真实交易调用为 0。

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

## 2. 实际 checkpoint 与 Pocket4 的观察范围

本轮连续解验证使用原 Stage-A 保存数据及原保护多面体，保持 checkpoint 与域身份。两个表示原来的固定 tau=1/2 恢复结果已经在上一轮复现原六个 payload / NPY / NPZ 内容身份，通过 708 条完整保护行和两个原 parent 预算；该结果没有因工作区重连而重跑。

最近保留的 Pocket4 训练状态是 2027-01-01 20:29:07 UTC：114 个 completed、2 个 failed、0 个 running，处于前向窗口日历等待，成熟样本字段未提供。最近保留的服务检查是同日 21:18:58 UTC：58 个 catchup-invalid、8 个 gateway readiness timeout，数据流仍未提供可用的新 cohort。这些是有时间戳的历史现场观察，不能写成当前时刻又取得了新训练或新权重。

原 Pocket r5 小对照仍完整保留：parent Brier 0.7949825836913207，direct 0.7949743680855335，BP 0.7949813768438904；三者命中数同为 9，40 条 ACT 仍全部 ESCALATE。更完整的已暴露消费者检查也曾出现 child Brier 0.79900158、差于 parent 0.7989988。单一小幅指标改善没有关闭端到端收益问题。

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

当前这是完整数学与固定协议，科学 owner 正在实现，尚无新的候选生成或通过结果。最高预定工作量为 128 次候选探测、1512 次 RNE、46872 次二分比较、50407 次行检查；这些是源义上界，不是实际已用时间或已完成次数。

证据：[完整证明与固定计划](primary12_private_colab_v1/hcsn_kkt_f32_path_plan_v1/)。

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

## 7. 真实消费者对照已经准备到哪一步

八个固定字段是 HCSN 与 EWMA 各自的 parent、mixed-sign control、nonnegative residual 和 fixed recovered。原协议拟执行：

| 工作 | 固定数量 |
|---|---:|
| TRAIN 原 C.score | 3072 = 8 × 384 |
| 暴露流原 C.score | 2560 = 8 × 64 × 5 |
| 总原消费者调用 | 5632 |
| 原保存输出逐位比较 | 1920 |
| TRAIN 原保护动作一致性 | 708 |
| 语义标签 | 448，在分数表密封后才解码 |

原 Python 3.12.3 / NumPy 2.3.5 环境必须精确匹配，当前元数据检查已经返回成功；完整 ENVIRONMENT 原件为 774192 B，SHA256 3068326edcd278d733e3dbe65245553f52542f6ac25d96afda5f19b66364478a。该检查只核运行时字节、路径、版本与 AST，没有数值库导入、模型或标签解码。

八个远端输入/源码叶经 7 次 binary write、40 次 chunk、1 次 commit 与 8 次最终 file_info 核对，总 3443517 B；没有重试或 UNKNOWN。staging exit0，科学调用为 0；输入冻结 SHA 为 fbdc977f1ae464f1d535f7e2997687eb54f4f90950613d0c560e499ec921a75f。

当前尚未科学派发。64 条暴露流来自 32 对依赖镜像，不是未暴露确认集；mixed-sign control 不是 BP；raw score 不是概率，不能未经声明计算 Brier/NLL。48 维同预算 BP 与金融 NDU 价值比较仍待完成。

证据：[源码](fixed_field_consumer_v1/source_owner/)；[科学复核](fixed_field_consumer_v1/independent_scientific_review/)；[控制复核](fixed_field_consumer_v1/independent_control_review/)；[实际字节预置](fixed_field_consumer_v1/byte_preposition_actual/)。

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

## 9. 原生 HIA WSP 的实现边界

已经完成的保存候选 install / restore 与 full-norm 工作仍有效：587 事务路径、582 个范数条目及独立的 591104 配对检查具有原始证据。它们关闭的是那个保存候选的原生事务与范数子域。

新的 raw48 dyadic / u512 方案把 96 个 F32 与 48 个 F64 的解码、整性、量级和 RMS 门留在 HIA 内，host 只搬运原始字。有限资格 owner 源已形成，预定两次编译、96 次 VM 与 96 次 native，对应 48 个固定例及 8 个 host 拒绝。生成器、派生 Core 审查、当前 SDK 元数据和实际资格仍需按序执行，不能从已有整数核或源审查转授。

完整子系统应以真实冻结对象为中心：参数/输入身份 → 解析域与可识别电路映射 → 固定目标规划 → 精确存储验收 → 原消费者和完整成本比较 → 原 owner 原子安装/回滚。Agent 负责提出与规划，实际采用由已绑定的独立数值、语义和事务条件决定。

## 10. 原 EWMA Colab 失败已经定位到准备阶段

原任务 wsp-bd719729-primary12-ewma-private-colab-v1 的 26 条阶段原记录已完整恢复并核对文件 SHA、每条 canonical hash、前后链接和 12 对 ENTER/终结配对。

实际顺序是 prepare_execute ENTER → builtins.RuntimeError RAISE → refresh FileNotFoundError → 正常 disconnect。结合同 SHA 的 adapter 控制流，可以确认本地 science_wrapper_execute 没有到达。远端 prepare 是否产生了目录/claim 等副作用、远端是否已停止，仍缺终态证明。

Root 只对原账号、原 provision key、原 adapter job 发出一次正常 cancel。取消意图已持久化，但实际结果仍为 unknown、submit_attempts=1、stopped=false、cloud_receipt=null，最新 refresh_error 为 IntegrityError。之后原 normal inspect 仍为 RECONCILIATION_REQUIRED。CLI exit0 不等于远端停止，也不等于资源已释放。

该原身份继续保留；没有强制释放、改 profile、换 key 重跑或把未知填成成功。完整阶段原件与本轮控制观察均已保存。

证据：[原阶段与源码控制流](primary12_ewma_private_colab_v1/original_phase_capture/)；[正常操作观察](primary12_ewma_private_colab_v1/root_normal_observations/)。

## 11. 仍需推进的明确 blocker

| Blocker | 当前状态 | 下一项实际闭合条件 |
|---|---|---|
| 原 C.score 消费者质量 | staging / metadata 通过 | 八字段一次固定执行、旧输出复现、全部质量结果及失败前缀 |
| primary12 可存储编辑 | 两个连续 HCSN 点独立精确通过 | 新源独审后，固定 dyadic 协议与最终物理字验收 |
| EWMA 原云任务 | 本地准备异常已定位，远端状态未知 | 原身份终态/停止依据；后续研究不能覆盖历史未知 |
| 原金融 NDU 合同 | 有限数学与错误边界已推进 | 同一实际 payoff/law/费用/偏好/后续策略的可用消费者 |
| 新数据与 BP 对照 | 未闭合 | 未暴露确认集、48 维匹配目标和完整物理费用比较 |
| 原生通用 WSP | 保存候选事务已过，新增 guard 源待资格 | 新 Core、VM/native、实际域及 owner 共同验收 |
| REA 完整作者复现 | 公开机制与 ALTER 实际对照已推进 | 可获得的完整 agent 会话/checkpoint/同任务评测 |
| 真实跨任务净收益 | 未闭合 | 校准条件律、全成本、保持约束和长期独立任务结果 |

源审查通过、toy 例通过与失败原因定位都按具体范围入账，不修改原先失败数据或暴露确认集的性质。

## 12. 完整原件与交付索引

| 原件 | 字节 / 成员 | 当前保存身份 |
|---|---|---|
| PRIMARY12_HCSN_Saved_KKT_Actual_Complete_v2.private.zip | 2125431 / 65 | Library 433cd642…，v0 |
| NDU_Mixed_Law_Fixed18_Complete_v2.private.zip | 71807 / 41 | Library 4a8ce441…，v1 |
| NDU_Common_Box_Fixed22_Complete_v1.private.zip | 70154 / 44 | Library 4b7b7891…，v0 |
| ALTER_Normal_Public_Complete_v2.zip | 313460 / 101 | Library f7e3fb92…，v1 |
| Consumer_Byte_Preposition_Complete_v2.private.zip | 3944366 / 178 | Library 86059b33…，v0 |
| EWMA_Original_Job_Observation_Custody_v1.private.zip | 58265 / 44 | Library c16cecfe…，v0 |

完整 Library ID、SHA256 与版本保存在各目录的 custody receipt 和 CURRENT_EVIDENCE_STATUS.json 中。原科学失败包、fixed tau 恢复包和之前的原生验收包保持原身份。

控制运行时与临时内存盘曾在重连时丢失；上述实际原件此前已完成保存，Git 不可变对象仍在。恢复只重建控制与字节缓存，没有重新派发已经完成的科学实验。旧临时绝对路径不被继续声明为当前存在。持久工作区因空间不足，只在逐成员核对 80 个原件均已包含在 101 成员新包之后，删除了一个冗余本地旧 ALTER 压缩包；保留的新包与 Library 原件均未改变。

R29 及更早完整历史可从父提交 7a5f7128c6f027b55ae0295c2c1da1fcd116f963 读取。当前结构化状态保留历史字段，并新增 R30 分项结果；ARTIFACT_MANIFEST.json 绑定本研究目录中的完整叶节点身份。
