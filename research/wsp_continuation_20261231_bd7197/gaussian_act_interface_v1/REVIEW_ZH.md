# Gaussian forecast → ACT：固定主线接口独立审查

## 结论与审查范围

本审固定 TrillionniumFoundation/hepta-private-ci 的 da321d218b4bb5444322873aa05080b9a8cb50c5，并只对后继 ff7a0dc462821bdfc168728f29168cc189846fab 的相关增量更新结论。compare 显示后者前进 15 个提交、97 个路径；其中没有 codex-rs/ 或 hia/ 下的生产文件变化。这里的“没有变化”是两固定提交之间的清单结论，不是对任意未来 main 的声明。

三个已经存在、但不能混称为同一资格的层次如下。

| 对象 | 固定版本中的证据 | 本审可确认的范围 |
|---|---|---|
| 因果 Gaussian forecast | 原生资格报告记录 46 次固定调用及独立保存件复核 | 指定模型/状态字节和 ABI 面板；下一观察概率，不推进状态 |
| supplied binary64 probability → Q16 | 新增分阶段报告合计 395584 个固定 ABI 索引；原整门失败保持 | 数值位串转换与固定边界；不认证概率的因果来源、费用 ACT 或 owner |
| 宽域费用 ACT R1 | 完整 HIA 文本、参考、生成器、构造回执 | 概率域已在源码改为 [1/128,127/128]；构造回执明确官方 parse/verify/emit/VM/native 全为 0 |
| Gaussian → typed Cell → 当前 owner → effect | 本次读取的生产 codec、PhasePair、PhaseBelief 与只读 advice 接口 | 尚未看到将该 Gaussian forecast 与宽域 ACT 串接成真实生产采用的闭合路径 |

以上实际调用数来自固定上游公开报告/结果，本审没有再次取得那些私有原执行包，也没有独立重跑其保存件 reader；不能将它们记为本审新增实验。宽域 HIA 的入口、域门、借用释放、函数清单与参考/合同已作接口级文本检查；本审不替代该新内核的完整算术精化或实际工具链资格。

本审目标调用、模型/actor、RNG、C.score、SDK、VM、native、部署和 Git ref 更新均为 0。相关原失败、缺失 reader INTENT 和只读资格边界保持不变。

## 1. 扩域实际覆盖到哪一层

旧费用 ACT 的 [1/8,7/8] 范围确实拒绝已保存 t64 的 forecast 位串 0x3f9f0ff4d35661c3（上游报告十进制约 0.030334306143773093）。这是原域与实际输出的直接不兼容，不是重新采样出的反例。

ff7a 内 tools/hcsn/fee_aware_act_r1/ 已修订：

- 输入仍 32 B、输出 96 B、外部 workspace 0 B、内部单个 4096 B owned buffer。
- magic 改为 FEEINR01/FEEOUTR1；原 R0 字节与历史保留。
- 正常 binary64 位门为 0x3f80000000000000..0x3fefc00000000000，即 [1/128,127/128]。
- E 在 1016..1022，53 位有效数 M 给出 P=M·2^(E−1016)，准确 q=P/2^59。
- 固定五费用 f/10000，f∈{0,1,5,10,50}；相邻 Q16 格点的最大绝对动作是 64512。
- 扩域后的对数包络用十项 Q192 atanh；最终 Q251→Q128 右移 123 位。原 shift119 及低位处理不能沿用。
- 输入拒绝、区间不能定号和内部守卫拒绝分别保留；没有域外 clipping，也没有 uncertain 时回退旧 RNE 动作。

读取的 source/fee_aware_act.hepta 入口确实先查长度、magic/version、费用枚举和概率位域，再申请 scratch；正常返回后执行 loan.end/owner.drop。SOURCE_CONSTRUCTION.json 明确标记 official_parse_verify_emit_vm_native_executions=0、candidate_arithmetic_calls=0。因此源级扩域已经存在；“实际宽域 ACT 已覆盖”仍不成立。

另一个容易混淆之处是旧 fee_aware_action_r0/fee_aware_action.py 的 Fraction 参考本来接受一般 0<q<1。参考函数的较宽定义域不等于原 R0 HIA 在线入口的 [1/8,7/8] 资格，也不能替代 R1 的机器证明。

## 2. 理想概率界、机器位域与来源是三项不同条件

R1 的先验命题在所声明的理想 law 下成立：p 的先验为 uniform [1/2,1]；固定 t 个二元观测的似然在 p 上是非负系数的 p^c(1−p)^(t−c) 混合。对 c 的单调似然比排序给出最大 posterior mean 来自 c=t：

E[p|history] ≤ ((t+1)/(t+2))·(1−2^−(t+2))/(1−2^−(t+1))。

给定 p 的下一观测概率落在 [1−p,p]，保留其与 hazard/潜状态的全部 joint 后再积分，仍有 q∈[1−E p,E p]。t≤64 最宽边界在 t=64，且

(2^66−67)/(132(2^65−1)) > 1/128，

等价于 124·2^65>8444。该严格界是对所列先验、观测 law 和非负混合的推论；它不认证任意通过结构校验的网格状态、任意编辑后模型或任意调用者给出的概率。

33 点求积的次数 65 覆盖是理想多项式积分层的命题。它不能单独给出实际 F64 的全 64 步误差界。原固定 epsilon

53176125677117479943179517 /
170141183460469231731687303715884105728

在读取的 forecast 合同中只覆盖 short-D5 t=0..4。不得把它直接用于 t64 的所有可达状态。旧 8525 个费用动作在 q±epsilon 下保持最优的保存件结果也有这一条件边界。

连接真实输出时至少需要二者之一：

1. 对当前固定来源建立实际误差界 epsilon_t，并证明理想边界距 1/128 和 127/128 都严格大于 epsilon_t；
2. 保留来源身份后，直接对原 8 B 实际概率执行 R1 位域门。第二种只能保证“本次输入在算术域内”，不证明它准确代表真实金融 law。

域外或来源不完整时保持 HOLD/拒绝，不能裁剪成边界值以取得资格。

## 3. Q16 转换新增资格关闭了什么

新 gaussian_q16_converter_staged_r0 报告分开保留两个执行阶段：

- 原标准 395573 次已返回并保存，正确分类为 393528 成功、2019 UNIT、26 BAD。原 operator/outer/child 均退出 1，因为最终计数漏掉 p=1−2^-53 的 UNIT；原整门没有升级为 PASS。
- 以前未进入的 11 个特殊调用在同一原 ELF 上另执行，0 新编译、0 标准面板重放；6 个 pre-Core ABI 拒绝、5 个 Core 长度拒绝。两个阶段合计 395584 ABI 索引。
- 标准保存件 reader 原 INTENT 在执行器重置后缺失，报告明确不补造；原 RESULT/OUTER/stdout 的字节恢复与新 special 原件分别记录。

本审逐字读取了固定 converter Core 和独立参考。其数值语义为 RNE(2^16(2q−1))，端点动作 |j|=2^16 必须 UNIT 拒绝，不 clip。输入 ABI 为 80/128/64 B。它仍携带原 lambda-Q24 参数、depth≤4、prefix<2^depth 的字段门。

这意味着：接受一个较长历史得到的 binary64 概率数值，不会自动赋予这些 D5 metadata 新的因果含义。不能把 t64 改写成 depth=4 以制造来源一致。若仅需要费用最优动作，R1 本身直接接收完整概率字；先做旧 RNE 再费用修正会丢失本来应使用的在线概率信息。converter 适合保留为独立量化工具，不应暗中成为未知语义的授权桥。

## 4. “一次 hazard”、事件时间与 reset 必须由类型区分

Gaussian 新接口的完整 model 为 1712 B、state 为 17584 B；带头输入 19328 B，结果只有原始 8 B。其语义是：

- t=0 的首观测预测不施加 hazard；
- t>0 从已经消费完 t 个观察的 posterior 只施加一次 hazard，再预测下一次观察；
- 没有未来观察参数；不调用 step 来伪造预测；
- t=64 可以只读预测第65次观察，但不推进到第65个已消费状态。

原 gaussian_pairwise_frame.rs 中 offset136 的 forecast_before_observation_bits 是本帧最后一次观测之前的预测；不能当作上述下一观察值。offset128 是该次条件 normalizer，不是累积 evidence。原 codec 的请求枚举仍只有 Seed/Step，结构通过也不是 owner 授权。

与此同时，PhaseBelief/PhasePair 生产代码使用连续时间 C4 相位过程：elapsed_microseconds 与每秒 rate，首个事件 elapsed=0，后继事件严格推进 clock/frontier；先传播，再以当前观测更新，预测 horizon 只改变读出而不替换 posterior。Gaussian 的 per-observation Bernoulli hazard 与 C4 rate 不是同一单位。即使借助 h(dt) 建模，也必须先证明相应生成元与状态类型的一致，不能直接把 h 数值塞入 rate 或在两个模块各传播一次。

phase_belief_forecast.rs 的 shadow horizon 配置不会执行 projected child 或采用它；其中用于校验的 readout reset 也不是 first-passage reset。phase_pair_gate_value.rs 读取当前 checkpoint，要求真实 now/frontier 一致；它不在 advice 中私自 retime，后续时间必须通过原 silent step 推进。这种 next-use 校验可以复用，但它当前只处理指定 16 态 mask/benefit/cost，不是 Gaussian forecast 的现成消费者。

任何首达/吸收任务还要明确事件“曾经到达”与末时刻符号的区别，保留吸收标志或相应生存质量。reset 的触发必须来自被授权事件，推进 epoch/sequence 并指定新 prior；不能因新的预测请求清空 posterior，或把预测本身作为一次额外 hazard。延续收益和预算是同一 Markov/信息状态的一部分，不能在 forecast→ACT 边界丢弃。

## 5. 新 Python context owner 有用，但未关闭原生接线

ff7a 新增 tools/hcsn/phase_context_owner_20270101/context_owner.py 和 composite_context_owner.py。已全文读取：

- registry 绑定显式 context、原工件 SHA、模型 identity、runtime、epoch；每条流保存 revision 与 checkpoint digest。
- 相同 operation_id 的相同请求只返回旧 receipt，不重复更新；旧 token 不能授权另一新动作。
- forecast 在锁内只读；epoch 增加丢弃相应旧流。没有公开 checkpoint 导入。
- composite bridge 明确 model_id 表示 two-cell gate_id，不冒作一个 25-F32 模型的权重身份。
- 实现自己声明是进程内 Python owner，宿主仍负责权限；没有持久 journal、跨进程恢复或 Rust HeptaCell 接入。

其同历史机械重放可以证明该窄适配器的一致性，不能当作独立任务质量、新模型采用或 Gaussian→费用 ACT 的完整链。本次 97 路径增量不修改 Rust codec/Cell 枚举，因而不会自行关闭原 Gaussian frame→CellCheckpoint/Mixed 缺口。这里不是否认 Mixed 已有 PhasePairProgram；后者已在原生产版本存在，应与 Gaussian 新数值帧分开。

## 6. ACT、NDU 与费用单位不能替换

宽域 R1 优化的是固定 Bernoulli q 下

q log(1+z−kappa|z|)+(1−q) log(1−z−kappa|z|)，

它与一般 J_beta,Delta(G)=E G−beta Delta(sqrt(1+Var(G)/Delta)−1) 不是同一个目标。前者在给定 law 和费用下的离散最优，不等于全局 NDU 最优、现实 PnL 改善或未知参数整个域的改善。

marked_event_cost_closure 的已读理论进一步区分：一次 Euler 步只容许一个带费用的事件；event payoff 为 v_j−k，no-event 为 v_i，running cost 以 h c 扣除，再经共同 H_h 的逆。它不是任意有限时间内多次跳变的精确 law。费用既改变均值也进入方差和协方差；不能先用平均费替代随机事件费。若预算作为状态，支付费用后的目标 state 也必须更新预算，不能假设原 budget 自环不变。

共同 H_h 只有在相同 h、rho、lambda、单位和费用位置下才保持 F 与 H_h^-1(F) 的 argmax。对不同候选给不同费用位置、用 after-U 扣费却以 F−c 的 KKT 代替，均不成立。单位变换还需要 H 的完整共轭，不能只改 beta/Delta 就声称递归 NDU 数值单位不变。

当前生产源中的 ndu_digest 是身份绑定字段；它本身不计算这个 NDU。phase_pair_gate_value 的声明 benefit/cost 与 action_margin 也不是已校准的真实全收益/费用模型。推理、搜索、失败、评价、迁移、部署、维护、存储和恢复成本未知仍是未知，不能当作 0。上游保留的 480 行 HOLD 不由本次源审解除。

## 7. 最小可证明接线方案（提案，未实现/未执行）

最小工程改动应只新增一个窄的 advice 适配器，而不让数学入口承担权限：

1. 在 gaussian_pairwise_frame.rs 增加明确的 ReadOnlyNextObservationForecast 请求/结果类型；不复用 Seed/Step，不改写旧 offset136 含义。请求冻结完整模型/状态原字及 recipe、shrink 参数、program selector、cursor、epoch、sequence、time/clock、目标 horizon/purpose。
2. 由现有正式 HIA worker/borrowed-buffer 路径消费这些原字并保存完整8 B输出、实际编译工件及环境回执。边界核 before/after state 相等，t0/t>0 hazard 分支只在 forecast 内执行一次。
3. 对明确为 next-observation 的 q 原字，构造 FEEINR01 的32 B请求，绑定固定费用 numerator。原值域外、数值 uncertain、输出/身份不符全部保留拒绝；不通过 clip、假 depth 或 fallback 变成成功。
4. 独立资格 R1 全部正常/拒绝/别名/长度/生命周期路径后，才允许写入新 typed advice。该 advice 只建议动作，不授予生产 effect 权限。
5. effect owner 在真正 next-use 前核同一 model、checkpoint、selection、epoch/sequence、clock/frontier、期限、任务 payoff law、预算/费用和原 native artifact。变化即重新取得有界资格或拒绝，不使用 stale advice。
6. 若目标为 first-passage/continuation NDU，另绑定吸收/reset/预算状态和带事件费用的完整转移；不能把下一二元观察概率或一次 expected-log 最优冒作该完整 Bellman 接口。

可证明的边界是：相同原字、合法来源、固定 profile 和已资格内核组成一个只读预测及受限建议函数；因果状态更新仍由原 owner 执行。端到端质量、净收益和自主改进需要另行真实任务证据。本报告没有对现 main 修改任何文件，也没有授予上述新链执行许可。

## 原件定位

全部确切路径、Git blob、字节数和 SHA256 见 READSET.json；新增最小接口要求见 MINIMAL_ADAPTER_CONTRACT.json。COMPARE_SCOPE.json 保留两 pin 间97路径清单与15个提交，不包含私有工具能力值。SOURCE_REVIEW.json 中 review_pass 仅指本份定域接口审查完成；native_admission、production_adoption 和 end_to_end_closed 均为 false。
