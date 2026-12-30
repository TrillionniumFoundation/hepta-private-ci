# 三成员 setup 内付费计算选择 V1：实现、费用与证明范围

状态 SOURCE_ONLY。新 namespace 为 shared_capture_three_setup_compute_v1。仅写源、AST、逐字身份核验；没有导入候选、Torch、求根、native、媒体读取或科学运行。旧 Copy15、原三成员 direct、四成员 compute-choice、Storage V2 和实际结果均不修改。

## 1. 实际接口

ThreeSetupSession(pool, policy_inputs, request_id, directory, policy=..., bank_path/pins/provenance..., binary=..., restore=False) 接受原 CaptureRegistry 所需的真实原对象。模型资产加载早于本库，其真实成本不抹去。构造不会运行模型、raw initializer、cell law 或 native。它注册真正 controller/image/video 三成员，原 JointOwner 事务源不改。

setup() 调 JointForward.execute("three.setup","setup",(),callback)。owner 首先 admit_batch，实扣一条 controller operation；之后 callback 才调用 SetupPlanner.choose。先读实际 SQLite 三成员、完整 Bindings、epoch/revision、snapshots、空 outbox、初态字段、producer方法/shape，再读当前过去和训练bank，做Fraction判界，必要时一次原native。最后 controller 的完整 value_json 与 storage_proof_json 同一 complete_batch 提交。没有独立 decision 成员或第二张决策票据。

step() 按已存计划运行八个 service/WAIT 槽。模型 raw callback 只在该槽完整批次 pending 后发生。ImageChoiceAdapter 的 union Binding 在注册时固定，copy/learned/absent由已提交值选择，不能换 Binding/成员。原两个image delegate和 VideoAdapter 的 kernel/quote/state数学字节保持。每次核全部三成员当前epoch/revision；旧worker不能借同revision继续工作。

finish() 先把未完成模型stop与controller cleanup一批提交；若两模型均终止，合法动作是controller wait。再单独close。空cleanup分支沿旧 q_fixed_session V2 的真实规则，原V1失败留存。

restore=True只从owner三成员完整快照恢复，由restore_portfolio统一增加三者epoch；没有新planner、bank估计、native或raw能力。本版仅接续已完成所有被选initializer的READY状态，或CLEANED状态。若下一计划仍需initialize，在读快照预检查阶段拒绝，不先变epoch。这不减少从合法初态正常执行的十五计划集合，不宣称任意时点raw-free恢复。pending/failed/closed的恢复拒绝沿原owner。

## 2. 1100000起点与真实八槽费

固定偏好、八个generation backups（终端风险与第7槽合一次）及setup外层一次不变。声明任务价格：
1000000 fixed host decision fee + 100000 one controller reservation + actual_native_W。
native单价仍1tick；最多一次原native仍30秒/1e7，原host runner45秒，原ELF不改不重编。

three_contract.all_plans机械复制旧15项，只改cleanup_owner_operations减1及第7槽fee_rate_ticks减100000，删除不存在的decision stop。物理动作/发生槽/progress/四轴累计/生成owner操作全部不变。全部十五计划在FULL_LIMITS=(2506240,10,476,52288)、32操作、4MiB retained下证明；不外推较小预算。

这与旧真实三成员direct的1100000起点及动作/末槽费用一致。新state/wire/guard/判界增加的host工作必须真实计时。同一声明价格不证明CPU等成本。fixed_direct分支也先进入真实setup，选择copy_video4，不读训练bank、不建runner；不是旧comparator的相同Binding或历史执行。

controller存declared_charged_fee_ticks：setup commit记声明固定费+已验证W；每槽commit按observed_cost四轴价+实际票数；cleanup/close到真实commit才计。最终检查总额=setup_fee+八个估值槽费。估值将未来cleanup/close合第7槽，不是提前执行或虚增票数。

1000000明确是新版本对全部query/proof/hash/银行/元数据的预声明平价，不是“新增分析免费”，也不是由实际CPU测得的成本。complete_host_cost_ticks和net_value_in_measured_cost_units保持null；full_setup_ndu_value尚未求出也为null。native成功分支的pre_declared_setup_h_argument_interval只按这个显式价格扣费，不能写成已测全部端到端成本下净效用。原模型加载、注册及失败host开销另留实际记录，未取得换算/上界时不得填0。

## 3. 纯数学复用与计算动作

政策预先绑定为fixed_direct_copy4或prefix_bounds_then_one_native，objective同时声明二者。后一种路线对同capture配对经验支持做解析支配；一幸存者analytic_direct（未知绝对值保持null），否则一次最多5项真实原ABI调用、验证完整输出后选first maximum lower。失败poison、不退款、不免费fallback。

直接复用的纯数学为已冻 shared_capture_compute_choice_v1.interval_proof.difference_bounds及精确profile/Fraction约束。新prefix_bounds以完整三成员catalog为前提；相对费差与四成员相同，learned/absent→copy及copy前缀逐路径界仍成立。不复用四成员pending、PaidQuery、storage table或1300000 setup值。

令d=1/(1+rho+lambda)、C=1/(1+rho-lambda)，同配对原子的量化终端增益在[delta_L,delta_U]，八槽费用差a_i=fee(long)-fee(short)。严格界：
L=d^8 delta_L+Σ d^(i+1)max(-a_i,0)-Σ C^(i+1)max(a_i,0)，
U=C^8 delta_U+Σ C^(i+1)max(-a_i,0)-Σ d^(i+1)max(a_i,0)。
合法盒内Phi非负偏导和为1；对盒内终端向量连线积分，再逐槽替换真实费用。仅L>0或U<0删除，零保留，保存支配链。全law支持一起比较，不用一次未来或旧postseal根。

真实条件误差、失败终态及其全条件law未知；optimal_stopping_claim=False。不声称一般随机计算控制最优停止。少分组不证明W、host或完整效用改善；本源码未观察新W、幸存者或收益。

## 4. 真正三成员scope与新wire

SetupQuery新名义类型，used_operations_post_admit=1，拒绝旧PaidQuery used3。SetupScope核原JointOwner及模块SHA、文件device/inode、同run/objective/三Bindings、唯一真实pending controller/setup票据和operations恰1；余轴等于起始full；读三frontier及pending前驱、三snapshot payload/state SHA与新wire解码，实读outbox为空且retained ledger=全部snapshot bytes。controller NEW恰17字段、image/video原初态完整字段，额外metadata拒绝。检查新bridge/adapter及原delegate模型/方法/固定CPU F32 eval shape；全读回相同后返回不可变scope，epoch变化即拒绝。

Proof是DENY_ALL数据，不是owner票据或caller预测bytes。新typed_wire使用独立magic HCSC3F3+0x01，controller UTF8上界98304；没有decision角色。原树格式/四种Tensor shape/计数/无alias算术与受信单层no_grad来源门复用原源。Storage210实过只作下层依据，新controller/schema/magic/scope/生产者全链仍须新资格。

## 5. 所有180prefix的存储上界

对N普通/键节点、K个Tensor出现、U UTF8字节、D F32数据，B=16+16N+32K+U+D。N≤1024，rank≤4。controller无Tensor，U≤98304，所以B=114704；不是旧8192元数据controller，也不虚设decision。

原模型状态源级界：copy image2×3136数据→30928；learned init4×128数据→25232，readout再2×3136→31568；未初始化image/video24592。video生成前缀0..8界为24592,53424,78064,65744,90384,78064,102704,90384,102704。每次image/video outbox3200/12352，所有未ACK累计；stop后的state按原schema保留、pending按实际stop清除，3136逻辑输出不冒充snapshot。

table(scope)每计划12行：真实pending setup、commit setup、八槽、cleanup、close，15×12=180。未修改成员用本次实际snapshot长度，修改成员用严格shape/metadata界；当前outbox实读为空，未来全部未ACK输出计入，不取ACK信用。每行≤同一owner实读容量。copy k0..4纸面峰为173424、239248、263920、288592、300944；十五总体最大301584；初态粗界163888。anchor使用实际字节，不用这些整数伪装实测。

value/proof格式推导见FORMAT_MAJORANT。参数/source/shape/任务/budget/wire任何超出冻结范围均unsupported，不能外推一般15→5。旧4成员实际峰326176不是本版已通过结果。

## 6. 费用与失败的真实时间点

host_events保存entered/completed/原异常/实际纳秒；嵌套时间不得相加当独占CPU。构造、source、hash、query、proof、bank、Fraction、graph、codec、owner检查均有包含它们的真实host区间。scope_validation_blocks只计完成验证块，不冒充实际SQLite读取次数；原caller库内部读取见其原记录。

注册阶段的host工作真实存在，但不会伪称已经owner收费。只有核实真实setup pending后才确认1100000基本声明费发生。若从未admit，物理host成本仍存在；任务setup费未发生或unknown，不能填零计算。

native调用入口、Popen attempts/started/completed与验证后的W分别记。parse成功后立刻保存W，后续accept_validation持久化失败不得抹掉。失败W未得时总费null，已知固定费/原尝试仍留；不把没返回的完整值当fallback。每服务事务的source/guard/codec工作属于原operation声明费，同时实际测量。未知host全费用/失败效用不被声明平价掩盖。

## 7. 明确尚未完成

IMPLEMENTATION_MAP逐项列22Py的新编/机械派生/纯核心复用，SOURCE_DIFFS固定原基底差异；无global monkeypatch或旧generation重标签。当前没有实际资格入口、RUN或运输授权。后继资格必须审新scope/字符串majorant/producer，固定实际输入和全部调用预算后由runtime唯一执行。旧实验和四负结果不重跑、不覆盖。
