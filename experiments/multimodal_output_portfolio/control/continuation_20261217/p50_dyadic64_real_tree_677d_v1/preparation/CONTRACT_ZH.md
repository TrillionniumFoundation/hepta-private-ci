# 固定 677d 的真实树整数列接线：准备合同
状态：PREPARED_COMPONENTS。未 import、AST、执行本包、模型、codec、采样或新科学；ROOT 唯一执行者与 ref 写入者。
1. 核心固定 677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8，原 κ 中心 95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2。55 新 checkpoint 即使接受亦不在本包内。
2. 只消费实际 dyadic64 CONTROLLER 5134783afdd839794434024af0771bb0d59fca6b（1,576,511 B，SHA e120d48f…91ab）；它的 22 个正支持完整列、原两域、p64 与错误前置→A 不改变。原科学 T 的 474 行前缀原字保留，旧入口/default 不修改。
3. 新 adapter、T 追加函数、caller 均为实际可调用组件。caller 明确调用新 T→adapter begin/counts/原 act/observe/observe_terminal。没有仅定义而无人使用的 counts hook。当前没有 CLI、normal PROCESS 或进程载体；执行载体与文件出版须另由 ROOT 冻结，不能把组件预算当已装的限额。
4. 固定完整列 J 只在 root begin 选一次。不可变 EpisodeState 沿父状态分别复制到每个动作/chance 分支；整个 canonical 枚举不得共享一个变动的全局 episode。控制器不调用熵源；source_result 是已完成的外给结果，缺形或错误在动作前依原接口选 A。
5. root policy lookup 仍使用原 h0/mask 完整字节。新的公开事件 root 额外绑定实际已生成的初始四 payload、valid/status/complete、remaining=2；既有八根已可区别，当前表只允许这八根。未知根不是源错误，必须 UNKNOWN，不能按 context/target 找最近表项。
6. counts 入口直接验证五个正整数、总数16、n≤10 与所有 2n_i+n_j≤22；绝不将 counts/16 再送 Hamilton。原 model.policy→integer_policy 仍真实调用9次，只保存为 reference_* 字段，既不决定操作 counts，也不伪装已实现共享115参数。
7. 原 act 通过 bucket 对给定 4-bit ticket 选动作。完整树分支使用每个 action 桶的首票，只为穷举原 act 的状态转移，不是随机抽样；实际每片叶的概率仍由完整整数 counts 和原两机会各1/2构造，不由枚举频率估计。
8. 每次 counts 查询同时核已知完整 public successor 与实际 actor-feature words。feature 域只按 feature 取操作 counts，完整 public 匹配是固定保存 kernel 的准入；相同合法 feature 的表值须一致。promise 不从 feature 首行取得，也不参与 counts。
9. act 后分别 WAIT_OBSERVE 或 WAIT_TERMINAL。第一步真实 head→emit→decode→feedback→advance 完成后才 observe；第二步 emission 后或 STOP 后才 observe_terminal。UNKNOWN/无效观察不改选 J，不重抽直到命中。
10. root STOP、第一步后 STOP、第二步 BUDGET_EXHAUSTED 分别有不同完整观察帧；STOP 没有新增 emission。帧只含类型/长度框定的公开 h0、mask、动作、实际 raw/status 与当前四媒体；没有 sigma、target、隐藏 context ID 或审计 node/leaf ordinal。J、源结果标签仅在明确 private 元数据。
11. 原 text head 继续读持久 c=h0，其他 head/advance 读当前 h；每次仍实际 forward/codec，不复制缓存 payload 作模型输出。T 保持 c 原字断言、76 head/decode、9 reference-policy、8 advance、73叶与原 fee/Q32。新记录覆写旧 h-only markov_state 标签，明确真实策略为公开/feature+J。
12. 每个条件列新 T 完整调用45次 act 分支、8次 observe、73次 terminal，共127事件；输出显式45 decision edges、81 physical edges及73终端链接。BEGIN/动作/observe phase 仅做同步，不自动增加经济时点、正 Δ 或递归聚合。实际 duration 未测。
13. 完整事件 key 的数学对象是可从 descriptor 与 raw payloads 还原的 typed framed bytes；SHA只是索引。canonical event序号及原叶 path中的sigma只作存储引用，不是部署可观察量。公开别名需要按完整帧合并，不能按事件编号分辨隐藏 chance。
14. 新 record 含原 net reward、gross joint quality、total fee及Q32，另列 startup-left10/64、first-right5/64、second-right4/64。消费者只能明确选一种费用语义，不重复扣费。最后一步实际 FAIL可记录原net=-1；观察/解码异常没有自动发明 payoff。
15. caller 先核模块/实际plan/原failed59 archive、408保存区间与两矩阵身份，再复用原 W.load_bank(train)；不读 eval payload。目标只在完整 T 返回后交原 evaluate_tree。目标/packet标签不传 adapter 或 T。
16. 对每根先用word0构造 A；只有实际 root 的冻结表含 B 时再以最大64位word构造 B。两域各11列，共22完整树。这是全支持条件枚举，不是两次真实源调用或经验混合。source成功条件均匀、给定整个源结果及后续历史的原动作票/physical核条件分布仍是未由功能验证证明的接口假设。
17. 每个完整列生成并评分后，caller 逐原字核76 raw、head SHA、decode/status/feedback、h words、真实reference p与原Hamilton结果、73 fee/reward/Q32和原分支结构；任何不匹配停止，不继承旧缓存。旧保存 raw 只作后验比较，不是 head输入或输出。
18. 原checkpoint由完整3,308,492字节从原archive读出，用M.from_checkpoint正常加载；前后 checkpoint/layout全相等。不调用initializer/propose/inverse/optimizer/BP。新源身份须与plan、M/T/codec/D/W、bank及外层runtime一起绑定，不能用单个checkpoint哈希声称跨环境F32同字。
19. 完成真实全字核后，逐列核原 E/F的非质量域，使用 fresh leaf count/1024、fresh四quality与同一reward Q32对应的408已审区间。再对 success p64与全错误A两端重构所有45 occupancy、每根四个原κ、两侧scaled cost；全局根权重只乘一次1/8。
20. 单个列允许低于κ，不能误加seed条件质量门；只有原 per-input混合条件期望门。原 κ 不重置为677d自身均值。任意根依赖错误率的两端凸组合结论只在原完整源结果/动作票/机会核假设下适用。
21. 当前输出只可称 COMPLETE_FIXED_COLUMN_FORWARD_LAWS（在以后真正运行且所有门通过时）；无新exp/log、LP/DP、一般R或adopt。缓存CE界只有完整同law后可引用；额外运行费用和源质量仍unknown，不能由0entropy枚举声称部署成本已支付。
22. Promise数值表尚未安装，字段明确None/false；真实begin/action/observe/terminal事件已被T消费并记录。runtime的a006完整public+J设计负责后续有理承诺表，ROOT独立general R evaluator负责披露/聚合时点。本包不冒称已验证promise tower或一般NDU。
23. 入参bytes在函数内不可变；原bank文件和六模块前后重读核身份，模型权重前后逐字同。文件系统载体的source自身/输入路径防替换、正常资源限制及完整manifest/terminal发布仍属于未来ROOT载体责任。
24. 部分decoder/资源/未知观察失败可能只留载体前缀。本组件不返回完整成功对象，不删去失败root再重归一化，也不把中途失败扩成动作前错误→A。若后继定义UNKNOWN结算，必须重新核完整law；text κ=1不允许把正失败质量忽略。
25. 资源与产物：见 COMPONENT_BUDGET.json。固定22树对应1672生成head/decode、198reference-policy、176advance、990act、1606terminal；数据比对不是额外模型运行。最大单图4MiB、22图合88MiB，组件仅返回对象不写文件；未来载体应逐图出版且不得无声明扩大原600s/1GiB/单CPU门。
26. 本包的静态检查只核文本/字节/接口和固定输入元数据，没有候选import、AST或模型实测。最初自行metadata reader误把domains值当含roots字段而KeyError已保留；修正为实际schema后只重读元数据，不是新科学失败。
