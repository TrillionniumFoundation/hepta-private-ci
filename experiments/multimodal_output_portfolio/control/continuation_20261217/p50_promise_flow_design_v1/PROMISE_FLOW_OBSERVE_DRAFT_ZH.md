# 固定 677d 的条件质量承诺流与真实 observe 接口：接线草稿
版本：p50_promise_flow_design_v1；状态：DESIGN_ONLY，未修改或执行控制器、生成器、优化器。
本文把有限树 promise 命题接到现有 P50 回合列接口；原模型、原 κ、原费用和完整失败法律均不改。
## 1. 固定对象与已经存在的真实调用点
当前生成器 checkpoint SHA256 为 677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8；原质量底线中心为 95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2。
不可与另一个 55 候选的 checkpoint、输出目录或 kernel 混用。新增 promise 表必须绑定本模型、原始质量定义与列目录。
实际源码：EpisodeController / verify_and_compile / synthetic_checks 位于 de75c9f9e154cbeb5fd8e97ad76beeebe0d4df6e（666 行）；真实 text-initial-memory 树位于 ae8ae423f7811f6b896e9da2039fe07a426b9b0f（474 行）。
模型源为 281650ab9c84f747bf87d44b771c5837e12ae51b，codec 源为 1e6ede5207f0a41ab642e5d551460e025e1b5f97。
现有 begin 选一次持久列 J；act 根据公开 root、first_action、observation_key 和外给动作票选择 action，并立即递增 stage。
现有实际 caller 是 synthetic_checks(plan) 的保存事件功能验证。真实 build_tree_text_memory 内的 node 仍直接调用 model.policy 和 integer_policy，没有调用 EpisodeController。
本稿分两层：先增补现有 compiler / begin / act / synthetic_checks；随后给真实树/episode 显式新 adapter 接点。两层均未在本轮实现，不宣称已经控制真实媒体输出。
## 2. 本轮保存数据结论及精确范围
只读对象：public mapping 65a2eaf2c33de1966550cf7c0e3637001e1339d6、实际 CONTROLLER 703268c42b2cae528abc9b04e54d344ea3ff3476、列目录 ef1c745680997e0a0c9cd32179e5259553114438、实际 AUDIT 774065ddba5940e3f8d9421e685e135869d20758。
实际 controller_id 为 50eaeda0e4f1a717c60f8af383ae672f5a188a5f15a6fa33e6625a7d907d42e8；本稿不重标旧身份。
独立 reader cfb3b644ffe91541ec43524e62da6c77407b0a2c 只读固定 JSON，以 Fraction 对保存 law 求条件均值，未 import 控制器、模型、codec 或优化源。
报告 74b5ec285043fa18e956a4ea13214a79e041daf6：258 项通过，16 个 domain/root、22 个正权列、198 个 canonical 决策节点承诺；原 κ 与每根混合质量逐项吻合。
22 个列形成 176 个完整 public-history 分组、110 个 actor-feature 分组。完整 public 别名组内 canonical 承诺均相同；feature 分组有 66 组不同，每域 33 组。
actor_feature 域的这 33 组，动作 counts 全部相同。“同 actor 输入／同 counts”不足以把质量 promise 合并成同一 canonical 值。
具体例：actor_feature 域、审计 context 0、首 image 动作的两分支，其 image 条件质量分别为 1228332509/1278443520 与 1228352603/1278443520；共同 feature 的后验均值为 307085639/319610880。分支号只用于审计，不进入 runtime。
这些均值仅针对保存 law；不证明单个 feature 快照是充分状态，也不能把随时间遗忘信息当成嵌套 filtration。
本轮没有重核完整终端公开 key/alias、没有 target 重评分、没有重算 exp/log/CE、抽样、控制器或模型调用。258 项不是整个未来接口的验证通过。
## 3. 从保存叶 law 构造承诺：测度、别名与零概率
固定公开根 r、域 D 和持久列 j。Ω_r 包含完整 73 个 canonical 终端事件，包括 STOP、FAIL 和零质量事件；Q_l∈[0,1]^4 为保存的真实有理质量。
令 w_j(l) 为该列自己的完整 physical 叶概率：原 D16 action counts、原 chance 核及完整路径相乘。每根条件质量总质量为 1；全局根混合只乘一次 1/8。
对部署可观察的完整历史 h，令 L(h)={l:该叶公开前缀等于 h}，不可按隐藏 σ、target 或审计序号切分。
只在 z_j(h)=Σ_{l∈L(h)}w_j(l)>0 时定义 β_j(h)=Σ_{l∈L(h)}w_j(l)Q_l/z_j(h)=E[Q|H=h,J=j]。
多个 canonical 前缀同公开 h 时，先合并分子与 reach 再除；一般不能等权平均或直接取第一条。本目录部分 ± chance 恰为 1/2，不推广此特例。
本次 fixed-column 决策节点均有正 reach；通用接口仍须保留零概率分支且不作 0/0。实际到达原目录零概率事件属于输入/kernel 不匹配，不默默赋默认承诺。
预算按完整公开历史建立，即使 action 使用粗 actor_feature key。较细公开信息仅作 promise bookkeeping，不送 actor、不改变 counts。
若后继决策开始咨询 b，则它成为新策略类，不能冒称仍是原共享 115 参数 actor。即使不咨询 b，回合列本身也是显式控制器实现，不宣称其一定由共享 NN 表示。
若坚持粗信息承诺，须针对完整保留的粗历史重做条件期望和 posterior，证明其信息序列适应；当前 feature 分组平均不是这个证明。
动作层可定义 β_j(h,a)=E[Q|h,j,a]。则 β_j(h)=Σ_a p_j(a|h)β_j(h,a)，β_j(h,a)=Σ_o P_j(o|h,a)β_j(hao)。
以上均使用 physical 概率，不用 entropic tilt。本轮只数值核了决策节点及初抽签均值，完整 action/terminal flow 表仍待显式编译。
## 4. 初抽签、隐藏 J 与原 κ
draw 前 B_pre=κ_r；取列 J=j 后，在控制器私有信息下设 B_post=β_j(root)。原理想权重 ρ 满足 Σ_jρ_rjβ_j(root)≥κ_r；单个 β_j(root) 可以低于 κ_r。
若评价者不观察 J，其公开承诺 B_public(h)=Σ_jα_j(h)β_j(h)，α_j(h)=ρ_rj z_j(h)/Σ_kρ_rk z_k(h)。到达某历史后不能仍用先验 ρ。
控制器知道 J 与评价者是否知道 J 是两份信息契约；quality tower 可分别写，一般递归价值不能在未声明时互换。
根通过完整绑定的公开 root bytes 识别，不以隐藏 context ID 查表。当前八根可区分；后继根别名须合并 posterior 或用 signed-context 扩展，不可按 target 身份拆组。
dyadic64 profile 可沿相同列条件表，单独绑定 p64 与错误前置→A。success 与 A 两端满足原 κ，故任意前置错误混合也满足初态约束。
这仍要求给定整个预动作源结果及随后公开历史，原 4-bit 动作票保持条件均匀，physical chance 核也保持原条件 law；两个 u32 边际均匀不足以推出。
旧有限 rejection→UNKNOWN 与新错误→A 不是同一 profile。丢弃 UNKNOWN 后的条件成功 law 不等于完整无条件 law；新 profile 保留错误率和费用口径。
## 5. 最小状态与事件接口：先 act，再真实 observe
拟议状态新增 promise_plan_id、budget_profile_id、public_history_key、private_column_id、promise4、phase、pending_action；原 plan/domain/root/column/stage/first_action 保留。
promise4 是四个约分有理数，范围 [0,1]；与浮点模型状态 h 分开。runtime 不能通过传入任意 b 覆盖已核表值。
phase 取 READY、WAIT_OBSERVE、WAIT_TERMINAL、DONE、UNKNOWN。这是观察同步状态；不把每个 phase 自动变成一次递归效用聚合。
| 入口 | 必需的真实输入 | promise 转移 | 决策语义 |
|---|---|---|---|
| begin(root, 已完成的原抽签结果) | 原 root bytes 与所选 profile 的完整源状态 | κ→β_J(root)，记录抽签前后两种值 | 只选一次 J；不得重抽以修 floor |
| act(state, actor_key, action_ticket) | 当前 READY，原合法动作票 | 先记录 β_J(h,a)，phase 等待观察或终止 | 原 counts/bucket 选择不咨询 b |
| observe(state, observation_event) | pending action 对应的真实公开原字 | β_J(h,a)→β_J(hao) | 完整公开 key 命中后 READY；不重新选 J |
| observe_terminal(state, terminal_event) | STOP 当前输出或第二次真实 emission 的完整公开事件 | 设 q̄_T=E[Q|终端部署信息,J]，核表与承诺关系 | DONE；不存在下一次 act |
| status/error | 明确 source、decoder、输入不匹配等状态 | 保留最后有效承诺及事件，不伪造成功更新 | UNKNOWN 或另行冻结的失败 settlement |
旧 act 在选择 first action 后立即把 stage 变为 1，但这不证明 h1/payload 已产生。新 phase 必须阻止在 observe 前再 act；第二次 act 即使旧 stage 已为 2，也须等待最终 emission 后才 DONE。
STOP 不调用额外 decoder；它把当前已产生媒体作为终端事件交给 observe_terminal。初始 4 模态与当前费用仍使用原版本，不把 STOP 当零费用或空质量。
真实 observation_event 只含部署实际可见的公开字节、动作与状态；隐藏 σ、审计 leaf/node ordinal、target 及 target-derived “正确分支”均不在 API。
第一步可完全复用现有 public_key(h0,mask,action,payload) 的长度框定原字；完整 actor_key 另外按原 feature_key 计算。feature 域的 promise 观察仍传 full public key。
完整 terminal key 尚无旧字段可直接沿用。最小新版本需明确事件标签、动作序列、公开 payload/status 与长度框定方式，并按真实部署可见信息生成；不能仅借 SHA 摘要声称完整等价。
表应存规范公开 key 或可完整回读的字节；hash 用于身份，不作为未知碰撞/隐藏分支的数学替代。已审第一步完整 key 可保持原字，新终端 framing 必须单独版本化。
相同公开事件若对应多个隐藏 canonical 叶，终端返回其条件均值 q̄_T；不能在部署接口读取 target 来选某个叶的 Q。若另加无后续动作的评价扩展，可在该扩展核真实 Q，且它不向早期 actor 泄露信息。
## 6. 必须一起修改的现有调用点
第一层最小 postimage 应包含四个实际消费点；只新增未调用的 Promise 类不算接线。
1. verify_and_compile 在已有 73 叶 law、counts、routes 和 quality 身份核后，生成按列/完整公开 key 的节点、action、terminal 条件表与转移质量；复用原 row/κ/c± 验收，不改变其求解结果。
2. EpisodeController.begin 保留原列选择，读对应根/列 β；act 保留原 bucket 和持久 J，新增 pending；observe 消费真实公开事件并唯一更新状态。
3. synthetic_checks 原先用 root act 返回状态直接调用 child act，必须改为插入相应保存公开事件的 observe，再调用 child act；所有 STOP/第二步须调用 observe_terminal。这个 caller 才能检验新接口确实被使用。
4. 保存 trace 加 begin/action/observe/terminal 的前后 promise、公开 key、profile、状态及有理流残差；不得把人工保存事件功能验证称为真实 decoder 执行。
第二层真实 T 接点须另立新版本：build_tree_text_memory 的 node 获得显式可选 counts_provider；默认 None 继续原 model.policy→integer_policy，原路径原字保留。
列模式固定 J 后，provider 只按真实公开 observation_key 与列表给合法 counts；它不能按枚举器内部 σ/node index 查 counts，也不把 promise 送入 action 选择。
第一步 emission→decode→feedback→advance 完成后，以真实 first raw 和 h1 构造 public/feature keys，再调用 observe；第二步 emission 或 STOP 后调用 terminal observer。
完整树枚举不能一边遍历分支一边共享一个可变 episode 状态。各 branch 从父状态复制并保存独立 pending/observe 轨迹；固定 J 的 73 叶先独立成树，再按原初始 ρ 混合。
旧真实 T 没有 EpisodeController，也没有上述 provider 参数；这一差额须以新的 T/adapter/source 身份出版，不能将旧 source hash 标为已具备新功能。
实际单回合 driver 才调用 act(action_ticket)；完整树枚举使用同一列的完整 counts 分支，不靠抽样遗漏任何叶。两者共用列解析/公开 key/合法菜单核，不假装相同执行方式。
## 7. 结果身份、验收与失败法律
新列模式不是原 NN actor 的概率输出：不得把 count/16 伪填成原 policy_f32_hex，也不得将 count/16 再送原 Hamilton 取整后冒称原 counts 未变。真实 T 必须有显式合法整数 counts 入口。
新 tree schema 记录 policy_source=episode_column、column/controller/promise IDs、exact_counts；原模型概率字段只有真实调用产生时才可记录，且不替代当前列 law。
真实接线还需 worker 的 fresh_batch / tree_record 消费新 schema；原 reward、费用、完整 chance、CE 严格门及原 32 floor 算式保持，或给出精确等价对照。
身份至少联合绑定 checkpoint、M/T/codec/adapter、列目录、概率 profile、κ、quality 定义、公开事件 framing、随机源条件和评价 filtration。数值环境仍由独立 runtime 契约绑定。
已 accepted 身份不因增加审计表自动改变；真正部署新列策略才产生新功能模型。HOLD 保留此前完整身份与输出，不改旧失败。
Promise 编译门：各列全 73 叶概率和为 1、quality∈[0,1]、public aliases 正确合并、节点/动作条件均值及 edge mass 有理一致、draw 后均值≥原 κ。
真实模型验收另需固定 677d 的完整输出/状态/费用/chance 绑定、实际新列完整 law、原 32 floor 和 CE 门；promise 等式不替代真实门。
本轮 258 项不包含 terminal alias/所有 action edge 校验；两项均是未来编译器必要门，不能预填通过。
UNKNOWN 须保留在完整法律中。未知 observation 时保存最后有效数据并停止该次解释，不能重抽动作/列直到命中，也不能在聚合时丢掉 episode。
若另有 protocol 定义 UNKNOWN→FAIL 且 Q=0，须把该正概率质量放回原条件 law；当前 text κ=1 时正失败质量通常破坏此底线，正常路径保证不等于整体保证。
错误→A 只适用于已证明的动作前 dyadic profile，不自动适用于 decoder、观察不匹配或超时。没有结算 payoff 的 UNKNOWN，其 NDU 值未定义。
## 8. 一般递归 NDU 的真实 caller 路线
质量承诺按 physical law 求条件期望；一般价值另由冻结的递归聚合接口计算，不从 promise4 推导 reward，也不把 entropic 公式充当任意 g。
最小 evaluator 合同须显式提供以下对象，而非仅有名称 R：
- observation_filtration：评价者何时见到根、J、action、输出、失败；与控制器私有状态分开。
- decision_edges：实际决策/观察时点的合法边、完整 physical 概率与费用时点；包含 STOP/FAIL/UNKNOWN 的定义。
- terminal_value：终端已定义效用结算，不把隐藏 target 输入早期 policy；质量终端条件使用可观测条件均值或末端评价扩展。
- aggregate(h,p,child_values,costs)：在声明的闭合不变值域单调连续，零概率处理明确；节点顺序与披露时点固定。
真实 caller 在 fresh tree 返回已核完整 event graph 后调用 evaluator；同一 graph 分别校验 promise 的 physical tower 与价值的 recursive aggregate，不能只新增无人调用的 helper。
当前 entropic strict_batch 继续沿完整 terminal law 求原 CE。general evaluator 另设目标/版本/验收，不静默替换原 CE 或 floor。
begin/action/observe 微步骤可能只是同一经济时点的计算分解。对每个微步骤都调用非线性 R 会改变模型；聚合节点必须独立声明。
J 若对评价者隐藏，不能先按 J 算非线性价值再按 ρ 混合，并称为隐藏 J 的递归值；需要公开 belief/posterior 状态或显式揭示 J 的新信息模型。
同终端 law 不保证一般 NDU 同值：已证有限例 R0=E、R1=E−Var/4，早揭示 Bernoulli(1/2) 得 1/2，晚揭示得 7/16；二者均可满足同质量约束。
一般 g 后继须保留 event graph 和信息顺序，不能仅凭 73 叶 reward/count 表宣称完整递归偏好相等。本稿未选择或执行新的 g。
## 9. 后继最小实施顺序与当前交付边界
先实现 compiler 的 action/terminal 公开条件表，以及实际 synthetic caller 对 observe 的消费；有限保存事件功能核须明确没有媒体生成或真实随机源。
再准备显式新 T counts-provider/episode wrapper 与新 schema reader，冻结 677d、原 κ、同费用、同物理 kernel 与完整列；经 ROOT 审阅后才可执行真实媒体验收。
control_theory 当前独占真实 T/wrapper 的新 profile；本文只给接口差额，不并写其源。新 counts 入口直接验证五个合法正整数及总数 16，不二次 Hamilton。
若后继策略利用 b 优化 action，须声明新策略类和目标；有限 promise DP 的可拼接上界不等于单一共享 NN 可实现性。
55 candidate 的新权重/kernel 不继承这些表；若使用该模型，须另冻结并重建公开事件、质量、费用 law。
本稿是连接现有 caller 的设计，不含新可执行 wrapper、不申请新资源，也无 acceptance/部署。一般 R 数值实现与随机源真实概率保证仍未完成。
理论依据为有限树自证稿 d1078c32e8c511cdf62fc4807628fad6fcc26297；独立 peer 0e03377b72cdd0ab69e66eb82f3792c132ed236a。不宣称该一般状态思想为新首创。
## 10. 可直接审阅的原件
NODE_PROMISE_REVIEW.json：74b5ec285043fa18e956a4ea13214a79e041daf6，138934 B，SHA256 7b14ecde5aa03c211e06f2aea036f7c279e5013a9a13b6deed984e64f6b29f95。
read_saved_node_promises.py：cfb3b644ffe91541ec43524e62da6c77407b0a2c，5095 B；一次纯 saved-data 读取，258 项，exit 0。
四份输入均为已正常取回的完整 immutable Git 对象；没有将仅计算的 ZIP 成员 Git 身份冒称已发布对象。
未来 terminal key、action-flow 表、wrapper 源、真实 forward、随机源验证与一般递归评价尚未执行／产出。“拟议”“应”“需”不代表现有能力。
