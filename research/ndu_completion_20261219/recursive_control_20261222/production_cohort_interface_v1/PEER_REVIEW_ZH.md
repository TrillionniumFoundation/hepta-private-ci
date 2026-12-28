# 同源 cohort：数学到 Rust 的独立边界审阅

状态：只读源码与符号审阅。未修改当前 38/47 源，未调用 H、Rust、参考入口、模型、采样或拟合。本文的测试清单均待新门执行。

## 1. 结论与需要补齐的接口条件

可以先实现独立的 immutable event/cohort 模块，第一步只完成来源准入、同源条件分组、公开键和可追溯 partition receipt。暂不接 owner，不把新来源硬装进旧 JointWorldModelV1 或 RiccatiGraphActionV1。

fe90 契约的两个生产阻断有源码依据：旧模型没有 duration/mark/cost/status；旧图与 joint request 对同一行只允许一个 duration、一个 fee。“独立 V2、旧 V1 原字、DENY_ALL、同账户预费”的方向可行。冻结实现前还需将四项写成构造器约束：

1. D∈1..=声明 horizon。原数学参考已经拒绝 D=0，fe90 生产短契约没有明写这个下界。未来若支持零时完成，应另立 age0 Done 分割，不能使其在 N0=count(D>0) 中消失。
2. Done key 的 next state、cost 必须在该完成时刻公开。旧 next_state_id 只是一般 join key，类型不证明可见性；隐藏字段不能因改名为 public 而得到权限。
3. 同源守恒需要具体 source membership 的互斥并集和跨 age 延续；仅核整数 count 相加正确不够。
4. WorkMeter 在 NDU 是 pub(crate)。把新 model 放到 Bellman crate 并不自动接到同一私有 episode counter；不能另造 LocalWorkMeter 冒充已付账户。

以上是实现需闭合的明确事项，不否定原声明的有限数学 profile，也不要求重跑已有 cohort 参考或旧 HIA 数值资格。

## 2. 本轮实际读过的来源

| 标记 | 固定来源 | Whole 身份 |
|---|---|---|
| S1 | fe90dc50398db79475a0c62cd0238d59ab33324d，生产契约全文 | 7721 B / 204476b05397fcc7c7760a96b1b9a96e884d401dbbd9b2c5306c3a32728eb99e |
| S2 | 8ad3a27a3ad61cc05d9273ba74bd1a3dbffa8fdd，数学来源包 | 148332 B / 9420057df369469e9597c619d6bc15de6484facf7229fe447226f56fad200551 |
| S2a | S2/CONTRACT_AND_PROOF_ZH.md，全文 | 10407 B / fc31208a4c3665a699738ea948b3a94133f2a985711f7b11ac10062b654cfcbd |
| S2b | S2/COHORT_REFERENCE.js，全文 205 行 | 12271 B / cb5427b969253ced2c5958ab7654a187a5b399bf72817df4cf61fdb4ed7f665b |
| S3 | 13f41e4cb34078bc373e8e57a2a03cf0a6569438，固定父件容器 | 470668 B / 4bd023d9fed51ffeb146941fb21965959911c3ae0c4a2e24405d8f5224170ba1 |
| S3a | base/.../hepta-bellman-operator/src/joint_world_model.rs，全文 | 10425 B / 880360613c7cd3400f8cdb7747b0d55f0ffad828d03157dafb7a6e62967a34b0 |
| S3b | readonly/.../hepta-ndu/src/riccati_graph_validate.rs，全文 | 9204 B / 8c3dcd2af9c626097fe859d028214e5647e97849314f3bb5985aa2e61a635fa7 |
| S3c | base/.../hepta-ndu/src/episode_work_meter.rs，全文 | 3192 B / 3de1fb1df0c3f55050c881c1a8091f22b6700ad69cb443b9f403b8ca72a7a887 |
| S4 | 20b8050f8443783ff90bb7ef98b629932c41736d，已有 host 源包缓存 | 1582817 B / 20d56f3fedc260327975bf4b0e4c24964f5f6d2ad824b8475605b3681dd2a8cc |
| S4a | candidate/.../riccati_joint_model.rs，全文 | 10187 B / 37ea5f838901272131176c287247d61dde30dfb5e415fd1d0fdf4666aaee7acc |
| S4b | candidate/.../riccati_graph.rs，类型/费用/时长声明 | 9127 B / 6241538f1ff37ea671e066cb70bb1e06a6f7b49942935a7de32f9d15bba0e827 |
| S4c | candidate/.../riccati_graph_solve.rs，计费及内部求值入口 | 10508 B / 8642b12b4d4ddf6b431156f5447e0cf9345f316969d8d8b4f3f11216114fa442 |
| S4d | candidate/.../riccati_graph_episode.rs，全文 | 6534 B / 87d30e32ec6474f2aa48819d5bce8b303b1d07cbc4b2c875413948b8b7dd31cd |

S3 仅抽上述 base/readonly 成员，未把 shape candidate 当父源。S4 是已冻结组合的 pre-fmt 接合事实，不代表新 cohort 或未来47已通过；实现最终须绑定实际 post-format 父字节。

## 3. 旧模型与费用门的确切边界

S3a 的 private Estimate 只有 sample_count、atoms、digest。atom 以 (next_state_id, exact outcome) 合并。fit 对全数据集拒绝重复 sample_id/evidence_digest，outcome 域为 [-Q,Q]；predict 返回复制的 inspection prediction，并固定 synthetic=true、AuthorityPosture::DENY_ALL。

所以旧模型不能恢复 duration、public mark、completion fee 或 censor status。不能逐 age 重命名 sample/evidence 后 refit。augmented source 应单次准入原记录；若接 sidecar，须按全 source 的 (sample_id,evidence_digest) 双射核旧 state/action/private-next-state/outcome 原值。缺元数据拒绝或 unresolved，不填猜测默认值。[S3a]

S3b 对每 action 计算共同 clock=parent.clock+duration、cost=parent.C+terminal_fee，逐 child 要求精确相等。S4a 构造的 CountedRiccatiServiceV1 同样只有共同 duration/fee；S4c 内部硬调用 immutable JointWorldModelV1 metered evaluator，detached prediction/receipt 不作输入准入。[S3b,S4a,S4c]

随机 Done fee 因而需要独立 V2 validator/receipt，先核各 branch 的真实 C/time，再用原纯数值层。首版只做 source/cohort 而不求值是可行边界；若先求值仅支持共同确定 fee，必须明示未覆盖随机费用。不得修改 V1 共费校验来“兼容”它。

## 4. 公开过滤与来源字段分型

应分开四种对象：原始 source/sample/evidence 与旧 join 字段；冻结披露规则；当前公共历史；隐藏 outcome/terminal label/private next state。

PublicDoneKey 由构造器仅按披露规则从公共字段规范生成，包括 initial query、committed action、实际观察历史、完成 time、公开 mark/已付 fee/public next state、clock/C/held P 与固定 model/profile version。hidden outcome、终端标签、evidence ID 不进入动作 key。caller 更换 query label 或摘要不能拆一个本来相同的公共 tuple。

旧 graph 的 PublicPointAlias 只核收到的公共字段，不能认证任意 caller 摘要的真实可见性。若旧 next_state_id 是潜状态，保留它作旧模型 join，另设 public_next_state；不能强行视为同一个 ID。若费用尚未公开，首版应拒绝，而不是把隐藏 C 直接给公开策略。隐藏累计费用的过滤状态是另一个问题。[S3b]

完整 source/evidence receipt 是审计材料，不自动进入 actor 输入。来源构造器只能验证声明一致性；字段名、digest、bool 都不证明真实系统按此披露，故 declared/synthetic、DENY_ALL 保留。

## 5. 同源分割与零质量

同一初始公共历史和 committed action 的来源集 I，D_i∈1..H。定义
I_k={i:D_i>k}，
D_(k,b)={i:D_i=k+1且公开完成键=b}，
I_(k+1)={i:D_i>k+1}。

构造器应给出集合级互斥并集
I_k=I_(k+1) ⊔ (⊔_b D_(k,b))，
再导出 N_k=N_(k+1)+Σ_b n_(k,b)。只核 counts 可漏掉“交换成员但保持数量”的错误，后者会改变 duration/outcome 相关性。

CohortView 借用同一不可变 owner，绑定来源/profile、initial history/action、start clock/C/P、age。内部成员是原记录索引/借用；不接 caller 自填 counts、成员、预测或中间 value。

N_k=0 返回不可达/空分割，不除法，不创建可选动作，不把 null当成功0价值。D>H、unknown/right-censored保持unresolved，不裁尾。跨age再引用同一evidence是条件化，不是新观测；扫描/复制/保留引用仍按真实工作收费。最小实现宜逐source一条原记录，不用单evidence加count伪造原全局唯一性。

## 6. 隐藏标签造成非法控制的反例

两条等质量 source 的 Done 公共 history/time/cost/mark/public-next-state/菜单完全相同，隐藏状态为h0/h1。a0在h0终值0、h1终值−1；a1相反。

合法公共策略必须共同选一个动作，条件均值−1/2。若按 hidden outcome、evidence ID 或 private next state 拆两个可选节点，逐节点都能选终值0，成为非法信息oracle。任何同一单调 Riccati运输保留虚高。这里是符号反例，没有运行新数值入口。

组内隐藏数据可用于条件均值；max只能在公共组层发生，不能先逐hidden atom取max再平均。即使同key共同行动，不同公共键仍可能受同一神经θ耦合；不能据此宣称逐节点Bellman最优必有共同θ实现。首版应限定固定策略估值或声明的有限公共表策略类。S2 hidden_atoms已含同类固定案例，本轮未重跑。

## 7. 随机完成费与非线性次序

Done分支状态为C_child=C_parent+c_b；StillPending费用增量须按明确profile，首版可固定0。先将完整累计费用接到各continuation，再按同一联合law取条件mean，最后应用一tick F_E。

例如完成即终止、gross=0、两个等质量费用0/1，合法child为0/−1，等待前值F_E(−1/2)。flow外扣均费得到F_E(0)−1/2；逐hidden branch先flow再均值又是另一对象。E>1时通常不同。费用与gross的边际不足以替代联合law，尤其Done后还有公开控制/post段时。[S2a]

零时settlement只能是内部不可控结算边界。已真实付费状态不能以旧C给owner；不能因为E=1就多出可选节点。新CohortRowReceipt独立命名并绑定source/partition/branch cost/time，不能伪装旧JointCountedReceipt授权token。

## 8. Q48 与 profile

复用已有40项exp与负端点outward核；新provider只决定合法分割、整数counts、真实clock/C continuation与held-P身份。保留原所有数值域、overflow/denominator guard、区间和失败语义。S2固定每tick E=2是声明数学profile，不是生产canonical P=(0,0)的一tick参数，不能直接注入生产核。[S2a]

旧模型Q32 largest-remainder probability不等于精确count/sample_count；counted路径保留整数counts、原均值外包络与额外rounding记录。[S3a] 本轮没有重读/重跑整个Q48核；新source→counts→原核接缝须独立组合gate，不能继承旧V1来源语义资格。

## 9. 最小独立模块与计费入口

首版建议位于现有hepta-ndu crate，不新建Cargo crate或倒置Bellman→NDU依赖。WorkMeter/EpisodeCounter属于NDU私有链；Bellman新model不会自动得到它们。[S3c,S4d]

可先分event_source、cohort_view、source_tests小模块。ImmutableJointEventSource字段私有；CohortView<'source>借用来源、内部构造，不接受可改counts/member/age的外部实例。初始profile可只覆盖一个冻结initial public context/committed action，后续多query不靠重新解释旧source实现。

prepare_event_source_metered与cohort_at_age_metered均借同一&mut dyn WorkMeter/report；受信任attempt把来源构造、partition及未来估值留在同一private counter。不要给付费handle自动Default/Deserialize/Clone或从公开累计数字恢复counter。inspection与可估值view分型；仍无owner入口和自然law资格。

S3c用offset+report精确绑定counter.spent()，charge计入原counter；S4d对graph unwind拒绝原账户。新模块不能每age造LocalWorkMeter、以caller数字重置、或做完copy/hash再补费。先用O(1)长度字段查cap，再checked计算收费界，付款成功后才做覆盖的扫描、唯一性、复制、排序、hash、分组及receipt保留。checkpoint失败保留已发生工作与前缀，禁止success、不退款。[S3c,S4d]

若有外部callback，调用前设in-flight/poison，panic后保留部分写入。首版尽量不增加外部callback。原graph帽不自动支付caller先前构造Vec的工作；输入解析/源材料化若发生在决策中，外层必须另有真实费用/时钟合同。本模块不声称上游成本已经计入。

N、最大age、公共group数明确有帽；ΣN_k和Done/post保留引用按实际计量，不以唯一证据只有N为由抹去重复扫描。不得自动抬旧1024atoms、4096nodes/rows、16384edges、262144retained-source帽；本轮不推断200m一定足够，也不把结构费当业务fee/物理秒。

## 10. 必须测试清单（全部待执行）

| 类别 | 有意义的构造与预期 |
|---|---|
| 来源缺失/双射 | 缺D/mark/fee/status，sidecar缺行、多行、重复sample/evidence：拒绝，不能半成功来源 |
| 时间边界 | D=0、D>horizon、clock+age溢出：拒绝或另profile，不漏初始质量 |
| 集合守恒 | 不同D来源逐age成员/互斥并集/count/末端空suffix；同counts却换成员的伪view不可构造 |
| 不增观测 | 同evidence跨age仅引用原记录；重命名后重复fit不能提升来源资格 |
| 零质量 | N=0不除、不造可选节点、不将null改成value0 |
| 隐藏outcome | §6同公共键两隐藏标签只有一个共同选择；隐藏值可改均值，不可拆key |
| 隐藏next-state | 旧私有join状态不同但公共tuple相同：同组；真实公开next-state不同时才分组 |
| 公共history | 同age但已公开history/mark/C/P不同不合并；只换caller标签也不能拆相同tuple |
| 隐藏fee | profile要求公开Done费用而字段仍隐藏：拒绝；不将隐藏C传公开actor |
| 费用次序 | §7随机费只减一次，branch C真实，mean-before-flow；V1仍拒不同fee |
| Censor/unknown | unresolved与完整已核前缀；不补0尾值、不退款、不伪造取消 |
| Outcome角色 | [-Q,Q]仅join；不直接变gross/净reward，terminal assessor身份单独绑定 |
| 数值边界 | 原区间/clock/P/均值额外rounding/Q48profile全保留，不用数学E=2替生产参数 |
| 预费/首错 | 额度不足时覆盖的scan/copy/hash未开始；取消/首错后不可另造meter继续 |
| Unwind | 若引入callback，部分写后panic保前缀并拒再入；普通Err不被重标为panic |
| 组合帽 | N合格但公开分组/node/edge/reference超界仍拒，不扩大旧帽 |
| 旧资格 | V1旧拒绝、synthetic/DENY_ALL不变；detached receipt不能变准入token |
| Owner隔离 | 新pending/Done估值receipt不执行ACK/取消/退款/P adoption/owner setter |

这是待实现测试类别，不是冻结的执行次数或真实通过结果。实际实现确定后再封最小固定fixture与正常gate；当前38/47原链不变。

## 11. Linear-work V2 两段修订结论

**指数强度段已补上实际过滤缺口。** V2不再仅凭独立Exp阈值推出μ_iw_i，而明确要求w对实际公开过滤可预测，且未完成时C_i−A_i(t)在该过滤下仍具同参数Exp条件law。已完成内容若揭露另一个阈值便不满足前件，所以peer的有界可逆Y1=−C2/(1+C2)反例被正确排除。τ=ΣC_i主守恒命题不需要这些指数/过滤假设。正文“不额外泄露”的例子是可满足此前件的构造说明，不是用独立指数拟合替代真实public-signal验证。

**仿射递归段已补上共同初始信息和同一表示对象。** V2明确共同horizon/F0、同一对两种过滤均适应的外生a,b、同一终端G及使条件表示成立的可积性，写出条件期望公式；不同条件投影、调度控制系数、不同初始信息或Z-affine不同测度变换均排除。两段足以关闭本次peer指出的省略，不证明某个实际encoder/公开信号已经满足前件，也未增加非线性NDU的调度等价结论。

## 12. 精确线性稿来源与本轮范围

V1：eb73bc469975710ae8f2ebd189f002c2e03d302f，5176B / 5108e5eff4817bd014634a6eb7ebef97a120105da2692912644ac48e69b7ec8f。
V2：3431db4793e32e102d251111f2806b7f6b35dce5，6014B / 27625fe71472370c839569ca5dea4a42d151fe3c63c0620e42d6646b4212a554。
Peer：8fb7e26bb8a44a37637da894648156659a5c1281，5501B / 9b071e718eb20906f7fb32d368caa8e2e7db03fb8eab188b2401517f3f752797。

三件本轮全文读取。以两个明确文本块替换V1重建V2逐字一致，其余字节不变。这里只做文件身份/文本核验与符号论证，未执行任何新数学参考、H、Rust或拟合入口。
