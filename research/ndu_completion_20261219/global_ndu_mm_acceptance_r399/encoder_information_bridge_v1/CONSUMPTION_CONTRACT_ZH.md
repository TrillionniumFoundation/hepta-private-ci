# 全 Π 模型误差桥的最小消费合同

状态：接口规格，未实现新 validator、未执行 oracle 或物理任务。保留原模块和原结果的全部身份与状态；本稿不添加 verified=true 或虚构的费用所有者。

## 1. 接收对象与权限分层

消费端接收三个彼此独立的原件集合：
1. 声明问题与完整 oracle 原结果：同一有限树、信息分区、Π、beta/delta/support、选择规则及完整 journal。
2. 物理桥证据：实际 actor 信息、模型/encoder/动作版本、初始 law、条件 kernel 误差、terminal/费用误差、支持与合法性来源。
3. 执行绑定：要交付的程序确实实施 oracle 所选完整 assignment；实际副作用和计费由原 owner 处理。

集合1的有限算术通过不生成集合2；集合3的机器码正确性不生成环境 law。只拥有集合1时仍可返回原声明 gap，但 physical 同 Π gap 应保持未解决，而非填 0。

## 2. 必须固定的共同语义

| 字段组 | 要绑定的内容 | 缺失或不匹配时 |
|---|---|---|
| objective | global_terminal_ndu；beta>=0、delta>0；同一终值单位和转换 | 拒绝跨目标计算 |
| population | 初始 input/context law 及条件化层级 | εinit 未知；不默认同分布 |
| horizon | 有限 T、STOP 补吸收态、reset/重试推进规则 | 不套固定乘积 |
| support | 实际和声明全部净终值位于共同 [L,U]；D=U-L | K 与单调门不能准入 |
| model epoch | encoder、decoder、模型、normalization、工具与在线更新规则的身份 | 不沿用另一版本校准 |
| observation | actor 可见输入与历史；隐藏 verifier 字段明确分开 | 不允许信息泄露式 lift |
| actions | 实际可行 label、完整执行语义、预算转移、失败和费用合同 | 不能仅按同名动作比较 |
| projected event | 完整声明路径、信息标签读出、评分/费用/停止等联合标记 | 边际 TV 不当联合 TV |
| strategy class | 完整 Π 的标签笛卡尔集及约束；所选 policy 的完整 assignment | 不以访问过的路径代替全 Π |
| terminal source | 实际 Y、声明 bar r、同路径差界的原始来源 | 不能仅信 payoff_scope |
| cost | 已发生/预留/释放/未决的区分、计价单位、episode/action/operation 映射 | None 不能记为 paid 0 |

所谓同一终值，包括会改变风险的随机计算成本，而不仅是同一质量均值。多模态输出应先由同一冻结评分合同映成一个 terminal scalar；不得把不同单位输出直接相加。

## 3. 原模块的可复用接点

被审源码保持原字：
- information_partition.admit_information(problem, arithmetic, trace, max_policies=...)；
- information_oracle.InformationOracle(..., max_root_calls=...)；
- 同一实例的 global_ndu()；
- 原 finite_terminal_control.induced_law 与 objective_band。

原信息分区准入实际检查：
- 真实输入类型与原树准入；
- 每节点一个 information entry，terminal 为 None；
- 信息 label 非空有界、同一路径不重访；
- 组内 action label 集相同，按 label 映射而非数组下标；
- 完整 past_information_actions 一致，即声明的 perfect recall；
- 完整笛卡尔策略数在 cap 内。

这些检查只准入声明结构。原 source 明确保留 physical_information_admitted=False、physical_law_admitted=False、action_completeness_admitted=False。消费端不得修改这些原件字段来制造新的物理结论。

原 global_ndu 返回完整 assignment、choices、law_return、每策略 J_band/root_band、global_lower/global_upper、selected_global_gap_upper、objective_family、beta/delta/support、payoff_scope 和原状态。paid_cost_admitted/statistical_error_admitted 仍 False。一个新物理桥应另存其证据和结论，不覆写原 oracle receipt。

## 4. 对原完整枚举结果的消费义务

取得同一已完成调用的完整原件后，核：
- 返回 kind 为 global_ndu，状态为 COMPLETE_BOUNDED_DECLARED_INFORMATION_NDU；原调用和整个生产者没有被失败/截断提升为成功。
- Π 身份与 policy_count 一致，每个完整 assignment 恰覆盖原全部信息类；选择规则与原首个最大 lower 一致。
- 每个策略均有完整 law、J_band、root_band 与原算术 witness；没有忽略被工作门拒绝的剩余策略。
- L=max lower，U=max upper，B=U-L>=0；选定策略 lower 恰为 L。
- 原 objective/support/beta/delta 与物理桥参数完全一致。
- 调用、策略及根预算跨入口继续累计；budget refusal 后保留的早先结果可引用，但拒绝调用不能新产生完整 Π 上界。

原数值 B 已包含这次 root enclosure 的数值 gap。直接采用原 B 时，不再追加同一 beta*delta*2^-64。若另有不同 solver/近似优化器误差，必须说明它尚未含于 B，并绑定实际选择策略；不能重用本 oracle 名称掩盖它。

以上是消费原件的校验要求，不是本包已运行的验证器，也不是把 saved-data hash 接合称为物理 law 准入。

## 5. 物理桥证据的准确量词

一个可消费的 kernel 声明至少含：
- 真实分析历史域、可达域和每个合法 action 的量词；
- 物理历史到声明完整路径的前缀一致投影，以及 actor encoder 与 information history 的一致性；
- epsilon_init 和每步 epsilon_t，均在 [0,1]；
- 对同一联合事件空间的条件 TV 断言；
- 来源版本、证明/校准方法、有效时间和失败概率范围。

可以在所有拟比较 Π 可达的历史并集上成立，不必覆盖无关的宇宙全部历史；但不能只覆盖最终所选策略的已观察样本，还据此比较全部 Π 最优。

模型外的实际结果、失败或未决事件不能从样本或路径中删除。必须有共同事件空间、原评分与合法政策补全使投影和 terminal 对它们仍有定义；否则本合同缺少 lift/支持前件，保持未解决。不能只报告已匹配分支的条件 TV。

每个 epsilon 的来源必须是完整可检查前件或明确的统计同时事件。以下对象单独都不够：
- 训练集平均 encoder loss 或重建 MSE；
- 一步均值/方差预测相同；
- latent 欧氏距离小；
- 已完成回执子样本；
- 单个 frozen candidate 的非同时置信区间；
- 树的 payoff_scope、policy digest 或签名本身。

若只掌握指定 payoff 家族的联合矩误差，可以从那一独立定理得到对应 E_pi；不能改名为本合同的全条件 kernel TV。未知项保存 None，并阻止物理界升级。

## 6. Terminal、费用与预算

需要同一真实路径上的
|Y(h_T)-bar r(Phi_T(h_T))|<=epsilon_Y，
以及两边共同支持。终值函数可以读完整投影路径，不一定只读当前 encoder 向量；若消费端希望 Markov 当前状态形式，必须另证所有所需累计量已入 state。

费用可以按两种准确方式处理：
1. 直接将实际净终值及其声明近似共同作为 terminal，证明 epsilon_Y。
2. 使用 score 误差和逐路径同事件费用差界，保守相加得到 epsilon_Y。

费用的币种/时间/配额单位须先用同一冻结规则转换为 payoff 单位。已预留额度不等于已消耗额度；操作完成 ACK 不等于费用结算；未知 token usage 或现金价格不等于 0。相同均值费用也不保证风险项相同。

若有有来源的费用区间，可保留该区间，并从它证明最坏终值差与动作可行性。区间 anchor 是计算中的参考点，不是实际支付金额。若连有限区间也没有，就不能生成本净目标的有限 physical bound。

硬预算可行性是另一条门。费用在 payoff 上接近并不保证剩余预算下 action mask 一致；若采用保守子菜单，须明确比较类改变或另给删去动作的类损失。不能靠一个较大的 E 授权实际不可行动作。

## 7. 最小有理数计算与返回内容

在所有已声明条件成立的前提下，可以用精确有理计算：
D=support_high-support_low；
L_oracle=oracle.global_lower；U_oracle=oracle.global_upper；
B=U_oracle-L_oracle=oracle.selected_global_gap_upper；
K=D+beta*D*D/2；
q=1-(1-epsilon_init)*product(1-epsilon_t)；
C=1 if beta*D<=1 else 一个已证明的终值 L-infinity Lipschitz 系数；
E=C*epsilon_Y+K*q；
physical_selected_lower=L_oracle-E；
physical_class_upper=U_oracle+E；
physical_same_class_regret_upper=B+2E。

一般分支可选 C=1+beta*D（纯有理）或 C=1+beta*s_delta，s_delta²>=delta；若两者均有来源取 min。没有新增 sqrt 的必要。beta D<=1 的判断用原 exact rational，不用近似 float 猜分支。

support_low/support_high 是真实与声明终值的共同支持端点。L_oracle/U_oracle 是求解器值包围；两组字段不得互换，D 不得由 B 计算。

所有加减乘及输出序列化须保持有向包围。若实现另设 bit/op/内存/输出门，门是该新实现合同，不能偷用既有 256-bit/8192 等不同模块的预算。超门保留已得输入、当前操作数、完整前缀和首错，不能截断数值后继续接受。

输出应同时保留：
- 原 oracle RESULT/input/source pins、完整 policy 身份与 L/U/B；
- 每项物理桥的具体来源、量词和未解决项；
- 选择的 C、K、q、E 与全部有理计算原值；
- 比较类为 lift(Π)，而非笼统 global optimal；
- 真实全历史/其他策略类的 A_class，未知则 None；
- 对实际部署执行映射的独立状态。

数值条件界可以与未解决项一起保存。只要物理前件仍未知，不能以一个算出的正 lower 宣称实际改进已成立。负下界不证明真实变差，跨零也不证明相等；完整保留正/负/未决。

## 8. 训练时的使用边界

推荐合同顺序是固定目标/初始 law/epoch/信息域，再生成声明模型与校准证据；求解器只在已声明完整 Π 上选择；最后以独立执行映射实施其 assignment。

训练数据自适应选择了 encoder 或 latent dimension 时，原 epsilon 必须同时覆盖这些候选，或使用另一个已声明的有效选择机制。在线更新 encoder、decoder、预算预测器或风险参数后，应更换绑定或证明原统一事件仍覆盖；只更新 digest 不会延续旧统计结论。

若使用共享参数网络去拟合所选策略，应另证它对全部相关信息历史实施同一 label，或给适当政策差界。平均 imitation accuracy 不能替代该保证。网络对局部 Bellman targets 训练收敛，也不自动证明同一 Π 的 B 或全部物理类的最优性。

本合同允许保留先前完整的候选、拒绝、失败与 UNKNOWN 样本。不得从 calibration 中删除未结算、超时或未回执的尝试，再把条件于成功样本的 law 充作全部物理 law。

## 9. 推理、HIA 与 state codec

推理前检查当前 objective/epoch/input domain/动作合同和预算身份仍在原范围；actor 只读合法信息历史。时间、随机费用累计、未决效果、reset 余量、动态模型版本、belief 或必要观测记忆，可以影响 kernel、终值或 action mask，必须被状态/投影合同覆盖。

HIA 或另一机器后端可以实现 codec、精确有理上界、动作表和严格数值门。但它证明的是所绑定程序在所绑定输入语义下的数值/执行行为，不证明 (5.1)、(6.1) 的物理条件。当前五 u64 接受核也不能直接接入这里任意 signed 值或不同单位，必须沿其既有 host binder 的实际前件。

可逆 codec 保证的是已声明字段的表示一致。它不会恢复 encoder 丢掉的观测，不会使隐藏 target 可见，也不会证明剩余状态 Markov。若相同字节在不同模型/价格/clock epoch 下有不同含义，必须区分这些身份。

如果一个 actor 无法计算 chi_t(Phi_t(h)) 而需要 verifier 的隐藏变量，这条 lift 不可执行，应在科学/效果启动前拒绝，不用原模型最优数值为它背书。

## 10. 未覆盖范围

本稿不把声明问题转换成物理准入程序；没有新的 calibration、环境探测或科学执行。当前 finite oracle 完整枚举仅证明其声明 Π。它不自带任意真实 encoder 的充分性、训练总体泛化、现金成本结算、共享 NN 全局优化、跨输入总体 law 或嵌套 NDU 的改进结论。

任何后继实现应将条件数值输出与具体物理证据分别保存；不得通过新增一个无来源的布尔字段缩短上述证据链。
