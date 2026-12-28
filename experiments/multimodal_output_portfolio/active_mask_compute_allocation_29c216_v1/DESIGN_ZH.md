# 真实 active-mask 计算分配：最小增量设计 V1

## 0. 结论和交付范围

**最小可实现改造是在已经生成的 parent 之后，增加独立离散 mask，只为 active 模态调用 candidate；gain 继续只控制这些已执行分支的 raw 更新。**
它能改变新增 residual candidate 的真实调用数，不能追溯省掉已执行的公共前缀、四个 baseline head、已有四个 root residual 或编码器。
本包是完整技术推导、预算合同源码和预注册资格设计；没有新 producer/reader/normal 运行入口，不是科学执行准入。
源码只做 AST/compile 检查，任何 forward、VJP、FD、mask 菜单、codec、模型、目标或 H 调用均为零。
本文不声称性能、质量或自然任务泛化改善。原冻结 Joint/H2、阴性结果、失败归档及中央账本保持不变。

## 1. 已完整读取的真实执行链

全文读取范围和每份原字 SHA 在 SOURCE_AUDIT.json；下面的 S 编号对应其中的 source_id，具体定位列在 locations。

| 已存接口 | 实际行为 | 对新改造的约束 |
|---|---|---|
| S01 gain_primitive.forward | 先 reserve 全四分支，for m in range(4) 总调用四次 candidate；即使 gain=0，candidate、exp/expm1、selected flow 都完成，只跳过最终赋值 | 不能只改收费，也不能把原 zero_gain 返回当“已跳过” |
| S02 gain_contract.forward_work/reverse_work | forward 固定4 candidate，reverse固定4 candidate PB+1 readout PB | 新 mask 要有新向量、新验证器；不能冒报旧 MF |
| S03 gain_experiment | zero_gain 用例明确要求 candidate_calls==4；20 forwards/80 candidate/2 reverse/8 candidate PB | 原测试在正确维护原合同，不应改成新成功历史 |
| S04 modal_execution.static_subsets | 先 common_static 算全四，再复制出16菜单 | 这是离线组合诊断，不是16种真实按需执行的证据 |
| S05 h2_engine | prepare_root 实际做 common_static；generate_row 完整枚举73节点/72边 | 在循环里少跑分支会破坏旧拓扑、预算、CE支持及读回，不能作为局部修补 |
| S06 h2_raw.candidate | 临时 initial_output 从已算好的 full-head cache 复制四输出，再调用单模态 actuator | 即使只选一模态仍有公共验证/复制开销；没有重算 head 不等于没有成本 |
| S07 modal_actuators | 真正的单模态残差、visible stencil、重复slot梯度已存在 | 保留它们的算术与完整 partial/return |
| S08 natural400_learned_composed | 一次 readout 后总算四个 head affine，后三个 tanh | 第一版只跳过新增 residual，不是 sparse foundation/head |
| S09 gain_parent | 同一物理 state/cache；验证完整 raw/output，但未要求所有 numeric output=tanh(raw) | 新 identity carry 必须保留 raw/output 两类独立 bar |
| S10–S12 retention/dense/verify_saved | 候选原返回先保存；CAS复用不代表免执行；现验证器硬要求每mode20返回 | 新 reader 必须按 mask 检查存在与缺席，不能沿用全四条计数 |
| S13–S15 fees/path_budget/h2_budget | 整块价格、真实前缀、强制Stop/finish与离线枚举分账 | active gain 趋零不退费；mask0仍须承担已发生的公共费用 |

这里的“源码确认”不是把 Joint 的旧失败改成成功，也不是把 H2 math 通过但全读回失败改成闭合。
本次未读任何新目标或媒体正文；没有更新原 profile。
依赖树中没有 h2_reverse.py，本包不声称重审整张 H2 reverse；改造仅作用于完整读过的 Joint 局部原语，H2整图接入条件见§8。

## 2. 控制、状态和执行域

令 M∈{0,…,15}，A(M)={m:M&(1<<m)}，顺序固定 T、I、A、V。
状态包含 physical400、完整 R=(R_m)、完整 O=(O_m)、derived readout/head cache K、parent/base/packet/owner/source身份、剩余预算 B、已付前缀账 L。
M 是离散控制；只有 m∈A 才有连续 g_m。inactive g 用 None，不能用“一个仍有导数的0”代替。
首版连续域固定 1/64≤g_m≤63/64、3/4≤τ≤5/4；FD中心在严格内部。域端点仅给一侧/受限含义。元数据合同用 Fraction；实际调用还须保存 F64 原词并核其精确 dyadic 值，不能用四舍五入后的显示值替代准入。
mask0是**已进入本层后不再执行 residual 的 identity**，不是未支付输入、readout、critic或历史warmup的 pre-entry Stop。

原生成器、base、packet、可见 stencil、selected positions、owner β均固定为已准入来源。
第一版允许同一已冻结 parent 下对新增候选 owner 作明确局部扰动，历史 parent.owner 与 current candidate.owner 必须分别记录。
这只给“条件于此 parent”的局部梯度；若训练改变了生成该 parent 的 owner，必须重新 forward 前缀并反传其来源，不能复用旧 parent 假装整图训练。
本层不改变物理 state，所以缓存可复用；若 physical/readout/head owner 任一改变，必须按真实新来源重建缓存，四-head工作照计。

## 3. Forward 的完整定义

设 P_m 是原 selected 坐标，c_m=C_m(K,θ_m,packet) 是原 candidate raw。仅当 m∈A 时，实际调用 C_m，并保存全部返回。
对 j∈P_m：

\[
 \alpha_m=1-e^{-g_m\tau},\quad d_m=c_m-R_m,\quad
 R'_m=R_m+\alpha_m d_m,\qquad O'_m=\chi_m(R'_m),
\]
其中文本 χ_T 为恒等映射，numeric χ_m=tanh。其余每个 raw/output 字都分别保持原字。

对 m∉A，不查询该 candidate、不计算它的 stencil/exp/expm1/flow，也没有候选 tape。
R'_m=R_m、O'_m=O_m；可以创建有界 copy，也可保留不可变同对象，但必须在 typed graph 中忠实记录实际 alias。
不能先算全四再把 inactive tape 丢掉，也不能使用以前 owner/状态的 candidate 冒充本次 active 返回。

最小执行顺序如下（这是实施算法，不是已执行入口）：

1. 保存完整请求、parent/current-owner、离散 M、稀疏 g、τ、费用政策、预算和 selection 来源。
2. 核 parent/cache/source 身份与全部可行预算；保存 reservation 和可完成 finish 的剩余量。
3. 按 m=0…3：inactive只保存 skip 原因/parent引用；active先保存 dispatch-intent，再调用原 candidate。
4. 每个 candidate 的 partial、完整 return 和 ACK 均先于语义断言；随后只对 active 计算原 exp/expm1 与 flow并保存全数组。
5. 保存完整 successor 和逐字 carry/预算核验；一个 forward live context只允许消费一次。
6. 成功须所有 active 返回齐；异常保留已返回前缀、发出意图、尚未调用模式及原异常，绝不补算或自动重跑。

dispatch-intent 持久化后进程崩溃时，“实际是否已进入函数”可能无法独立确定；记录 UNKNOWN/保守占用，不能凭意图写 completed。
正常 returned/validated 分开。已开始但失败的 whole block 不退费；未开始的 reservation 不冒充实际工作。三者必须在失败报告中分账。

## 4. 固定 active-set 的完整局部 VJP

给定下游独立 barR'、barO'、barS'。先复制 barR=barR'、barO=barO'、barS=barS'。
只在 active 的 selected 坐标形成

\[
 \lambda_m=\bar R'_m+\chi'_m(R'_m)\bar O'_m,\qquad
 \bar c_m=\alpha_m\lambda_m,\quad
 \bar R_m=(1-\alpha_m)\lambda_m,\quad \bar O_m=0 .
\]

这些赋值仅覆盖 active selected 坐标。inactive 和 active-but-nonselected 的 raw/output bar 各自原样 carry，**不再穿 tanh**。
旧 joint reverse 把全部 fresh output bar 先转 raw；它适合其声明的复合状态图，不能直接作为这个 product-state identity map 的反向。

\[
 \bar g_m=\tau e^{-g_m\tau}\langle\lambda_m,d_m\rangle,\qquad
 \bar\tau=\sum_{m\in A}g_m e^{-g_m\tau}\langle\lambda_m,d_m\rangle .
\]

inactive没有 g 输入，也没有 g bar。不能以导数零暗示 mask 的跨边界可微性。
每个 active 的 barc 送入原 h2_raw.candidate_raw_pullback；重复 slot 梯度仍相加，text 仍用原 affine PB。
将所有 active 的 feature_bar 相加后，调用**一次** shared readout.pullback，并把所得 full400 bar加到物理carry。
mask0没有candidate PB，也不调用一个“零种子 readout PB”来冒充节约；其 full400、R、O 的反向是 identity。
8个生成器参数块的 inactive贡献为零；drive/critic未被本层消费。base head/readout 在首版固定，readout参数返回只作明确诊断。
若以后解冻 base head/readout/encoder，必须补其真正参数边，并把 parent_raw、parent_outputs、parent_physical全部接回唯一前缀反向；当前局部资格不证明 encoder 或 foundation 全梯度。

此为固定支持、固定可见坐标、固定codec拓扑的精确实数表达式导数。实际 exp/tanh/round/有限精度程序须另做经验检查或误差桥；不是IEEE全图可微证明。

## 5. 离散 mask 与连续 gain 不合并成一个光滑问题

从 inactive切到active要开始整块计算和整块付费。即使 g趋近0，active费用不趋零，调用次数也不趋零。
边界处不可通过 centered FD穿过mask比较，不能以straight-through称作原问题梯度。固定mask内部才应用§4。
可用预声明有限mask实际比较；训练时每个枚举候选的计算和retention都必须计入离线账。
部署若只执行一个mask，可由不读candidate/target的actor输出mask；必须保存其真实输入/owner、输出law和选择，额外actor成本照计。

若用随机mask和同η的归一CE，
\[
 J=-\eta^{-1}\log\sum_M\pi_\omega(M|s)e^{-\eta Q_M},
\]
则在固定可行支持上
\[
 dJ=\sum_M\widetilde\pi_M\,dQ_M
       -\eta^{-1}\sum_M\widetilde\pi_M\,d\log\pi_M .
\]
其中所有 Q 内的连续 gain、generator、child、费用路径仍须展开。有限枚举给出精确求和但不是免费训练。
该恒等式不说明用单样本和未知归一常数的比值估计就是无偏。
现有5-action/115词critic不自动成为16-maskactor；首版只资格固定mask executor，不声称新actor已实现或容量相同。
若逐点max作为离线参照，其全状态自由度也不能冒充共享网络可实现最优。

## 6. 三种账本与成本守恒

必须分别记录：①真实已发起/返回的operator及原语计数；②预声明规范现金价格；③实际CPU/wall/峰值内存和IO。
旧 mm4_fees 的 P=1/2000 是规范整块价，不是硬件时间校准。四个模式有相同 P，并不表示相同计算量。

| 计费/工作项 | mask0 | 非空mask | 费用位置 |
|---|---:|---:|---|
| 已执行input、初态、原四head和common四residual、warmup | 原账原值 | 原账原值 | 保留其已发生的原层级；不重新扣也不返还 |
| 本层选择器 | 若真调用则支付 | 若真调用则支付 | decision原件对应的一次位置；固定外部mask资格没有假actor |
| 新whole candidate+对应flow | 0块 | k=popcount(M)块 | 每active完整新block一次，不乘gain |
| 当前parent重新readout/head | 若未调用为0 | 若cache有效为0 | 若真的重建则原全head/readout计数照计 |
| final完整输出/codec/验证 | 按实际完成要求预留 | 同样预留 | 不因mask0而删除finish |
| 离线16mask、FD、训练、独立读回 | 全部实际计数 | 全部实际计数 | 不装入单一路径“小预算”而隐去 |

可显式预声明新flow-block的规范价仍为 P_m=1/2000；**这是新profile将candidate与flow组成一个整块的定价约定**，不是从旧standalone actuator自动推得的硬件定价。
本包 allocation_contract 只给该整块增量及工作向量。总费用还必须绑定原 common/decision/finish 精确 Fraction或原F64词，禁止用这个增量替换旧dynamic_root/current/static_total。
若研究目标要求硬件意义的“true cost”，必须用实际原语/资源向量约束，并另行校准现金价格；不能因P未变就宣称真实成本同一。

记可用预算 B、实际已付公共账 L、finish预留 F。mask准入必须满足 W(M)+F≤B（逐分量），并保存 B'=B−W(M)。
若反向属于训练资格，则另预留 Wrev(M)；在线推理不会凭空支付或产生VJP。
现金约束另满足 C_local(M)+C_finish≤B_cash；在success时 C_local=Σ_active P_m。失败以已开始whole-block计价且不退其费，未开始部分单列reservation。
C_sunk不进入新的重复收费项。无可行继续时只能在finish仍可行时Stop；若连finish不够，明确预算失败，不返回虚假完整output。
若继承非线性NDU，把本层局部费用放在明确的一次后置位置 Q_M=Fν^-1(C_M+hr)−c_local(M)；不得移入C、跨根平移或重复扣。
旧H2既有child/current/critic/root各层费用不能因新式而再加一遍。新mask拓扑的完整NDU profile和cash-placement表须单独冻结。

## 7. 可核验的实际工作向量

每模态 selected raw宽度 w=(376,768,8000,6144)。文本4slots×94，numeric维数按已保存missing region。
candidate层原声明计数保持：

| m | candidate multiply | candidate add | candidate tanh | flow multiply | flow add | flow tanh |
|---|---:|---:|---:|---:|---:|---:|
| T | 6392 | 6392 | 0 | 376 | 752 | 0 |
| I | 14592 | 15360 | 768 | 768 | 1536 | 768 |
| A | 152000 | 160000 | 8000 | 8000 | 16000 | 8000 |
| V | 116736 | 122880 | 6144 | 6144 | 12288 | 6144 |

另每active有1 gain multiply、1 exp、1 expm1、1真实candidate调用；reverse有k candidate PB和1_{k>0} readout PB。
这些是与原源码相同口径的数学原语计数，不含所有Python比较、内存复制、源码哈希、对象编码和CPU指令。
公共验证、full-array carry、temporary initial_output、retention有独立资源上限；它们在mask0也不消失。
离线矩阵总花费逐实际调用相加，不用 Σπ_M W(M)代替已枚举所有候选的成本。

## 8. 最小源码切口与严格ABI

不要直接修改原源。独立新profile至少有以下切口：

| 新模块/职责 | 原字复用边界 | 必须改变的门 |
|---|---|---|
| active_mask_step forward/VJP | 原candidate、visible stencil、raw PB、readout PB | loop只active、分离两类carry、一次cachePB、mask0不PB |
| allocation_contract.py（本包已写） | 只引用原尺寸/计数/P | sparse gains、mask工作向量、finish+reverse预算 |
| active_parent/source admission | 原parent的physical/raw/cache内容 | 不覆盖origin_owner；新增call身份、mask与派生parent身份 |
| active_saved_relations | 原lossless typed/dense/CAS字节语法 | 按mask核真实请求返回；inactive必须没有candidate/tape/exp/PB；不沿用旧每mode20 |
| 独立outer/协议 | 借用已审的保全原则 | 新sourceMF、新key、真资源上限、所有失败保存、完整close/readback成功合取 |

完整请求至少绑定：新source MF、原依赖MF、run/call/row、base/packet/parent/current-owner/cache identity、M、g、τ、selection receipt、费用政策pin、公共已付账引用、remaining与finish reserve。
完整返回至少保存：active modes、逐mode dispatch状态、完整candidate receipts、active flow数组、inactive skip/carry引用、完整新R/O/state、计划/已开始/已返回工作与费用、before/after预算及完整readback ACK。
reverse绑定同一live tape与所有三类种子，返回parent raw/output/physical分别、8参数条、仅active gain条、duration、feature汇总和一次readout原返回引用。
旧source/owner/body/codec/public输入与所有入站原字必须在运行前后核同；不能以一个 caller-supplied passed布尔值替代准入。
公共parent/fullhead cache可在**相同输入和全部依赖身份**下复用；跨owner/状态/packet复用须拒绝。CAS同内容复用只减少存储，不把实际重复调用改写为cache-hit免算。

这个新parent不能直接冒充旧H2 node：旧path只接受(mode,sign)，raw alpha固定1/2，full graph固定73节点。
第一版应止于Joint局部step接口。要递归使用，新增flow-path/节点类型/预算时钟；不能把τ当16tick物理时长或用旧alpha字段伪装。
接回整图时，对同一上游节点累计所有子边的raw/output/physical bar后再一次反传；不对每个兄弟重复root initial/readout。
新emit若未来启用必须完整四payload和原owner/packet/codec/visible mask核验，inactive输出也属于同一完整交付；首资格不执行codec。

## 9. 固定资格矩阵（尚未执行）

首版保持原两已曝光development行，只作执行语义/局部VJP资格，不读目标，不称held-out或新的自然数据。
所有方向由固定索引奇偶与原domain检查生成，不能看返回值择方向或重试。原generator8块、base、drive/critic固定范围逐字核对。

| 组 | 固定任务 | 计划调用 |
|---|---|---:|
| A | 每row独立执行全部16mask中心；每个真实结果做一次probe和VJP，包括mask0 identity | 32 forward、32 reverse、64 candidate、64 candidate PB、30 readout PB |
| B | mask5(T+A)、10(I+V)，每row的generator、active gain、duration、physical-boundary、raw/output五方向各±端点 | 40 forward、80 candidate、20 centered-FD比较 |
| C | mask5/10各row只改inactive生成器块，固定+端点；比较完整R/O原字，同时owner身份必须改变并留存 | 4 forward、8 candidate、4不变性对照 |
| 总计 | 不含原输入/初始化/公共warmup | 76 forward、32 reverse、152 candidate、152 exp、152 expm1、64 candidate PB、30 readout PB |

每个group A中心fresh计算；不把一个all4中心的候选拆给其他mask以冒充真实skip。
B的physical方向按原boundary有界域，实际head/readout须重新调用：8个endpoint composition，不能复用中心cache。
raw/output方向：numeric两类输入分别扰动；文本须保持R=O约束。不得偷偷调用with_raw把numeric output强制变成tanh而漏掉独立carry测试。
FD ε=2^-15、原atol=2^-18/rtol=2^-8只作预声明经验返回门。若方向因原域没有非零可行双端点，报告该项ineligible/HOLD，不换方向或调阈值。
center reverse的种子与probe须一致；每行固定seed=1分别比较，不把两row平均的1/2偷偷混入单行FD。
可保存ε中央差分与解析方向值，但无三阶导数和机器误差界时，不称uniform VJP证明；仅一次固定矩阵的经验一致。
physical FD只检查所声明boundary方向，不把它说成所有400坐标的独立数值资格；其余链来自源公式和完整原返回。
纯结构拒绝项另预声明：非法mask/缺active gain/多余inactive gain、预算不够finish、source/owner/cache错配、重复reverse、持久化失败。当前0执行这些项。
首次若选择重新生成公共parent，旧输入65+checkpoint61和两row各44 warmup须另计；warmup新增10候选、32ticks、4readout/head-pair。
因此不能把本层152候选说成整个实验只有152；若复用已完整准入保存parent，须明确作为saved-input新profile，不冒称fresh warmup。

## 10. 有限资源与保全模型

QUALIFICATION_PLAN.json 把上面的精确局部算子数与下列硬上限分开；它不是现成H normal或资源实测。
单个raw/output四块总47,808个F64；一份完整R+O为764,928字节；所有selected flow6数组合计最多733,824字节。
最大numeric candidate的design/products/partial为54n个F64；加4个n数组和stencil两数组为60n，n≤8000，约3.84MB，不含原图、对象节点和原owner。
这些尺寸说明顺序处理一个case有小的数值工作集；不保证旧16MiB skeleton门适用，旧失败必须保留。
新writer仍须完整原字、长tuple无损表示和每逻辑实例身份；不能通过summary、删重复返回或降精度凑资源。

建议的第一实现硬封顶（均待root新源码准入；不是完成时间预测）：

- 1 CPU；AS3GiB；同一时刻只保留一个case和最多一个live reverse。
- 每forward完整证据阶段≤64MiB；每reverse≤32MiB；公共准入/输入/父图≤256MiB。
- 全76 forward+32 reverse的阶段上限总和≤6144MiB，按原字字节累加，不能只数压缩后体积。
- 全部retention≤6GiB，控制/索引另≤128MiB，原档≤7GiB；运行前真实可用盘≥16GiB。
- 每forward最多64逻辑capture、每reverse最多32，公共与终态≤1024；总≤8192。超限保留前缀并失败，不能静默漏掉内层原件。
- CPU数学≤3600s；whole process≤4800s；closing硬期限=min(entry+4800,math_end+600)，到期不可捕获非零退出。reader另隔离≤1200s/3GiB，且无科学replay。
- 单流≤8MiB，完整保存截断/EOF状态；所有父子进程和pipe收尾继承真实资源，不允许leader退出后无限等后代。

上述阶段byte/capture门是可执行资源上界设计，不是已证明每个未运行producer必然完成的结论。封完整producer时必须逐retention-call核真实count，并以最终source确定这些门；若静态上界不够，先另版审阅，不能失败后自动扩门重跑。
成功须science返回完整、所有原件先落盘、file+directory fsync、ACK读回、阶段索引与source前后同字、整档SHA/CRC/EOF、独立inert全图/费用/预算join全部通过。
关闭、归档、receipt、stdout均受同一个absolute closing期限；到期保留前缀但不能再进行重工作或打印PASS。
该计划不继承旧540s/288MiB合同，不给任何尚未运行源码填actual job或passed。

## 11. 下一实现与判定

最小下一项是上述局部active_mask_step及其saved reader，先完成0/单模态/混合mask的真实调用和双carry ABI，再考虑训练16-mask actor。
若新执行成功，只能报告“这个source/profile的新增candidate调用随mask变化，固定范围VJP经验检查通过”；CPU节省需实际资源对照，质量改进需同费用的独立输出/质量验收。
原base/foundation、四个dense head、已付common prefix仍存在；这不是完整模型按需路由，也不是连续rate按比例减少计算。
原自然四模态、未触及cohort、每模态hard门、跨模态一致性、实际云ownership和真实运行准入仍独立。
