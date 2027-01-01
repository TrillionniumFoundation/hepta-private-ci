# H36 联合静态权重覆盖：终值族与真实入口最小设计 V1

状态：只读源码与有限域设计。没有新生产实现、runner、测试、替身 controller、输入银行、模型调用或 Git ref 修改。
结论：现有 source129 可以复用完整图的数值包络算法，却不能直接消费可变 w。须先建立有真实来源的新终值族，再版本化图生成、scope 和 owner 准入。旧固定 I/S tick 目标保持不动。

## 1. 已读原件与当前接缝

基点为 packet f81fa6baca4288e7707be115bb09089b935d0cda / map0f3db13deb6ac89729bae25fd0a797b2937fc078，ROOT 接受5107a3edd6d776e743e5e2f30e1ed7ee534a040d。
本次完整读了其 contract/admission/producer/numeric/policy/records/meter，以及原 quality_contract/quality_graph/four_contract/graph_input/fixed-family policy/owner_observation；逐件身份见随附 SOURCE_READSET。这是接缝审读，不是重新声称独立审完全部129源码。
沿用联合覆盖 V2 b74e607d1c0854f802c4c4b433bbafd5dd8e9cf3。不重复其“max政策不凹”或覆盖证明，也不把原同政策 bundle 的切面移到 maxπ 目标。

| 已存在的精确入口 | 源码约束 | 新 w 接线的最小要求 |
| --- | --- | --- |
| quality_contract.read_evidence；7bd4067a… | records 恰为 image、speech；各一份 target/output F32，重算两个 loss | 完整、有来源的多分量输出银行；不是把这两个模态当两个可调偏好 |
| graph_input._graph；6ca71719… | 每行 terminal 必须等于原 terminal_debit_ticks(progress,quality)，收费和完整服务轴相等 | 新目标版本的全终值生成器；旧校验不放松 |
| admission.freeze；710196cb… | 2,478节点/7,844服务边，全部复制后重编码等于原 graph bytes | 保留旧图原件；新点图绑定新 terminal table，而非冒充旧图原字 |
| producer.evaluate_graph/owner_check；599f581c… | 原 quality/objective/input/plan 与当前 owner 前后相同 | 一个真实版本化 family/owner 合同，不能替换 Node 后借旧 verify 通过 |
| owner_observation.capture；f0a855e7… | exact OfflineContentController、exact JointOwner、同 Work、READY/current frontiers | 新类型/目标必须明确准入；不能子类伪装或创建镜像余额 |
| numeric.sweep；f4a7754d… | 已准入整图、M4终值、原费用、同 profile；全动作与共享 child | 数值公式可复用；它是内部函数，不负责证明新终值来源 |
| policy.current_path；2a31b71c… | 原 FrozenStep、terminal_ticks、objective/quality/snapshot digest | 新见证须额外绑定 family、w、raw/tick语义和点图；不借旧质量摘要冒充新目标 |

原质量偏好是固定的(0.6,0.3,0.4,0.5)，I/S 项为0.3与0.4；原 terminal_loss 还含未完成损失及 cleanup。新 w 必须是同一输出空间内不同分量的组合权重，不能重命名上述偏好系数。
本次读取的 source129 及原 quality 接口只建立了单个 image 输出和单个 speech 输出。未建立 K≥2 的兼容输出银行。K=1 只有一个权重，不能包装成已完成的新组合优化。
这些旧请求本身标为 four frozen independent requests；同一冻结请求 tuple 不等于真实同场景多模态条件律已识别。

## 2. 必须先冻结的 TerminalFamily

最小一期限定一个已付费面 F、K≤4 个完整输出分量、一个回合内固定 w；保留全 K 坐标，未付费坐标为0，已付费0不删除。
域为 w≥0、sum w=1、w_j≥epsilon 对 j∈F，0≤epsilon≤1/|F|。代表点使用原128位权重共同分母门；epsilon与单元数据保持明确有限有理数门，不能把高位宽 LP 见证自动再入点oracle。
FamilyScope 至少绑定：版本、原外生任务/目标、原 topology/fee-clock/profile、全部模型/报告与目标输入身份、固定付费面及费用来源、整个 raw 终值族定义、rounding规则、36-slot终点、当前 pre-state/epoch/revision、冻结执行预算/政策域和规划预留。
同一 FamilyScope 允许不同 w 点，但每点另有 point digest、完整 terminal-table digest 和 complete-policy digest。政策节点版本必须绑定这个点，不跨点复用 child 版本。当前公开READY仍限0≤slot<36；数学n=0或表的零行不授权重开已结束的owner。
其 raw 函数须在全部合法终点 p 和全部 w∈W_F 上满足：
(1) 完整 G_F(p,w) 已含 cleanup/close，位于[-4,0]；
(2) 固定非负费用仍≤1/32，后继/合法性/条件成功律不随 w 改变；
(3) |G_F(p,w)−G_F(p,w')|≤L_F||w−w'||₁，L_F有可核推导；
(4) 所有模型/输出与收费都在同一源版本，缺失报告或费用有效性不能填0。
若 w 改变 encoder/HCSN 动态、条件律、解码长度、服务费用或合法性，这个“仅终值变化”接口应拒绝；不能把额外变化隐去。
真实完整 controller 仍需原 Torch 依赖和私有 READY/owner/输出证据。公开历史 graph/JSON 不能替代这些对象；本设计不创建或恢复它们。

## 3. 一个可实现、但目前缺真实银行的最小 raw 子族

若保持原 I/S 重建任务，条件性最小子族可用 K 份同一目标 tuple 的实际保存输出。每份分量必须同时有 image784 与 speech4096 元素（同一有效语音前缀 n），模型/来源/收费可核。
image 与 target 均在[0,1]；speech 在[-1,1]并沿原PCM目标严格域。将原有限 F32 字精确解为 dyadic，不调用模型、不把理想未舍入网络输出假定为这些字。
令 x_m(w)=Σ_i w_i x_mi，固定 target t_m：
loss_I(w)=||x_I(w)−t_I||²/784，
loss_S(w)=||x_S(w)−t_S||²/(4n)。
这是冻结已保存输出的数学混合，不是宣称实际 decoder 已执行混合或重新编码后的 F32误差为0。
原完成条件不变。令 T=10^10，D0(p)=原 terminal_loss(p)，I_p/S_p 为对应模态已完成的指示：
G_raw(p,w)=−[D0(p)+3·10^9 I_p loss_I(w)+4·10^9 S_p loss_S(w)]/T。
D0包含未完成模态损失和原cleanup；完成的I/S由其实际内容损失替代。text/video仍为原完成目标，不声称已有其内容质量。
因为两项loss∈[0,1]，所有完整终值仍在[-1.8005,0]⊂[-4,0]。固定用户偏好没有被优化。
沿simplex差量Σδw=0，image逐元素 |δx|≤||δw||₁/2，speech逐元素 |δx|≤||δw||₁。用平方差分解和上述归一化，两项loss各为1-Lipschitz。
故 L_p≤0.3 I_p+0.4 S_p，统一 L_F=7/10 足够。这是一条条件性银行合同的证明，不是现存 K≥2 数据或真实质量提升证据。
若加入新的固定 terminal 费用，必须有来源并重验完整[-4,0]域；固定费用不改L，但未知实际组合成本不能当0。若费用随w变，本一期合同不适用。

只有各分量的标量 loss 不足以构造混合 loss。例：target=1/2，分量(0,1)与(0,0)均有两个loss=1/4；等权混合的loss分别为0和1/4。须保存完整相同目标下的输出或有来源的全部交叉Gram，不能仅混合 quality.loss。
可从完整F32银行构造 signed Gram G_mij=<x_mi−t_m,x_mj−t_m>/(归一化分母)，再用 wᵀG_mw。PSD由实际向量构造给出，不把任意caller矩阵当已验证Gram。
这条数学子族不新造样本，不提供替身数据，不认定当前四模态实际调用/费用已经支持 K 组输出。缺银行或当前owner模型映射就保持阻断。

## 4. 原字长与最小有限预处理

保留原 F32 精确2^149缩放。K≤4、有效维度≤4096、权重共同分母Q<2^128。
Gram有共同分母 D_I=784·2^298、D_S=4n·2^298≤2^312；每个 signed Gram 分子绝对值≤对应D_m。
用整数 W_i=Qw_i 先算 A_m=Σ_ij W_iW_j A_mij，最后 loss=A_m/(Q²D_m)。非负权重使任一部分和绝对值≤Q²D_m<2^568，保留负交叉项，不做浮点归约。
两模态质量项采用同一个Q²，并以 D_I D_S 合成分母；加原≤35bit终值tick与≤33bit质量系数、最后除T。保守的 raw 分子/分母及未约分加乘可放在1024bit内；P256转换再乘2^256仍低于1280bit。
因此这个特定整数配方可用2048bit前置拒绝门，仍小于原4096bit算术门；不是允许任意用户Fraction/Gram运算静默越界。实际实现必须逐原语兑现此配方与检查，当前只有设计。
K4的对称Gram最多每模态10项，合计10·(784+4096)=48800个元素乘积及对应累计；这是预处理设计计数，不是已测Work。两项loss在每个w只需各一个4×4二次型。
各终点只有四种I/S完成掩码；可每点保留四份完整质量和/一次ceil，再逐2478节点加其原D0。不能为每项loss分别ceil。
每份原QualityEvidence门仍131072B。四份完整原件已可达524288B，不能放进旧单件131072B并声称兼容；新银行包、哈希、保留与Work须另外明确计量。
银行准入、F32重核、Gram交叉项、点终值生成、P256转换、全图计算、记录和覆盖均使用同一caller Work/绝对deadline，没有内部new Work。

## 5. 一次向下tick量化与一份误差

建议新目标明确为上述连续 raw 终值族；数值点可复用原tick图后端，但必须保存原raw值与编译关系。
只对完整 G_raw 做一次 G_tick=floor(T·G_raw)/T；其等价负损失表示是在汇总完成质量项后一次ceil。不得先分别舍入各模型、各模态、各slot或g备份。
要求 raw与quantized完整终值均通过[-4,0]，并保留全部节点的
0≤G_raw(p,w)−G_tick(p,w)<1/T。
令 n=36−当前真实slot、C=(1+rho−lambda)^−1；同一固定费用、相同成功后继和完整政策恰有n个真实槽（含TAIL全部WAIT）。
原g单调且C-Lipschitz，逐槽归纳即对同一完整政策成立
J_tick(π,w)≤J_raw(π,w)≤J_tick(π,w)+C^n/T。
对同一Π取max也成立。若点w_B的完整tick图给出 l_tick≤J_tick(π_B,w_B) 与 V_tick*(w_B)≤u_tick，则任意同单元w满足
V_tick*(w)≤V_raw*(w)≤u_tick(w_B)+C^n/T+C^n L_F r_B。
因此raw目标可用原tick lower及同一完整π_B作有效lower，upper增加这一份舍入项和覆盖半径项；不凭空加第二份舍入误差。
可用该点全部raw/tick差的最大值delta_B≤1/T替换1/T。点P256区间宽度已在u_tick/l_tick中，不再重复加；理想网络/F32混合重编码/自然律误差仍单独未知。
原Tables.minus[n][0]是C^n的向外包围，可取其hi/2^256再做向外乘加；不得用未经外包围的float C^n或把ceil误差塞成0。
这不把tick族本身宣称为Lipschitz连续；它可能跳变。若最终要声称仍优化tick族，必须明确其版本和同一条带舍入项的界，而非直接复用raw连续性一句话。

## 6. 最小点结果及覆盖接口

PreparedFamily只能由新完整准入构造，保存不可变原件、完整轴/费用、raw终值族与rounding合同、同一当前owner快照和执行预算版本。不能接收外部伪造“已准入”缓存。
点调用输入：PreparedFamily、完整原格式w、同一个Work、fresh有界progress。先全准入→生成全部raw与tick终值→生成新版本点图→全图lower/upper/完整政策→原件/owner/source末门。
PointEvidence至少保存：family/snapshot/point/graph/table身份；原w；全部raw/tick/舍入差来源；同点[l_tick,u_tick]；同点完整π_B/child版本；C^n外包围；L_F来源；actual Work before/after与所有partial；raw修正上界；真实返回状态。
原numeric.sweep的数学操作可复用，但要由新已准入入口调用；原admission/graph_input/owner_check应保留原样或由显式新版本并行实现，不能降低旧门。
原FrozenStep的真实clock/动作/slot_fee/quote验证可复用。新策略外层须另绑定raw/tick目标、family与w；旧quality_digest或旧binary64 plan不能充当新w最优性来源。
一个控制生命周期中只有同一个持久owner；纯点求值不重新setup、dispatch、注册run或扣一份镜像余额。新family实际owner准入目前尚未建立，数值结果继续不产生执行许可。

覆盖层只维护已声明闭域的有限单元和同点见证。对 B⊆W_F 和可行代表w_B，取 r_B=min(2,Σ_j max(|a_j−w_Bj|,|b_j−w_Bj|)) 即为精确有理数半径上界；不是任取一个更小r。
保留 U_B=min(0,u_tick+Cn_upper·delta_B+Cn_upper·L_F·r_B)，全局U=max_B U_B；lower=max已完成点的l_tick并绑定完整(w,π)。
一期可保守固定delta_B=1/T。若单元各端点的原Fraction分子/分母≤512bit、代表权重共分母≤128bit，则四坐标radius分母≤2560bit；差的比较和求和未约分中间量也有限。取P_hi为原表C^n外包围的raw上端，可直接用
U_raw=min(0,u_tick.hi+ceil(P_hi·(7T·r_num+10r_den)/(10T·r_den)))。
这一次最终有向ceil覆盖LF=7/10的半径及唯一tick偏差，最多另加不足一个P256单位；保守乘法分子<2^2864，低于原4096bit门。新实现须前置位宽检查并收费，不能以此设计代替已有代码计量。比较全局端点可用P256整数；反序gap应拒绝，不用clip掩盖。
未完成点/预算耗尽单元保留原父upper或非正目标的0上界。子覆盖与继承界先保存，之后才替换父；剪枝upper继续参加全局max。
同一固定预算/Π版本内方可单调收紧。行政恢复、frontier或可行执行预算变化要重新绑定，失效lower留历史而不参加新的max。
一期可限一个paid face；若未列出全部合法面，就不能报告跨面全局gap。代表点若越过128bit门应保留单元未闭合，不改原门或隐式舍入代表。
未通过全部最后身份/owner门的provisional保留为失败原件；不得悄悄作为已返回点提交覆盖。原完整P0 cuts也不能跨π替代上述全图upper。

## 7. Work、容量与尚缺的实现

source129的完整公开入口上界为91875856个逻辑单位，包含两次source/owner观察和完整32MiB原件hash预留；原Work帽100M不变。不能简单循环这个入口并保证多个完整图点。
需要独立证明一次共同准入/银行预处理可共享的部分，以及每点真实生成/图遍历/原件和末门费用。表和cache复用不能删除过去实际费用，也不能接受不匹配的owner/cache。
原source129 intended originals最多50件、32MiB；这不是整个w覆盖的容量。多点原件、raw表、银行和覆盖状态须另有有限容量与失败保留；本稿不冒称旧32MiB已经覆盖全部。
在新账表尚未落实前，最小可声明行为仅是预算内一次完整点与未处理单元的有效粗界。它不是实用收敛或必达容差的证明。
本稿不增加候选次数、测试或provider路线；未来实现须在原100M和绝对deadline内按实际reserve，成功或失败均保留已花工作。

## 8. 具体阻塞清单与最小文件切分

| 阻塞 | 当前事实 | 可交付的最小解决项 |
| --- | --- | --- |
| 多分量真实输出 | 旧reader只有一I一S，单loss不能提供交叉Gram | 有来源、同目标tuple、同规范/完整成本的K份输出；不造样本 |
| 新目标/owner准入 | 旧exact类、generation、图/quality/plan原字不接纳w | 新family scope及版本化图/owner合同，复用同一持久owner |
| raw/tick误差 | 原一次ceil对可变w会产生跳变 | 全raw族+唯一完整终值floor+一份Cn/T修正，保留原字与目标版本 |
| 真实费用/后继不变 | K组输出/组合的物理成本与映射未由旧表证明 | 完整固定费用/资源来源；缺项None，不能免费附加报告 |
| 多点共享预算 | 单旧完整入口已约91.9M预留 | 逐阶段新账表与不可伪造共享准入，不能内部new Work |
| 点gap精度 | 初始仿射包络有真实松弛 | 有效点细化；w单元变小不能消去这部分gap |
| 全生命周期 | 旧公开完整入口需Torch/private READY、实际policy可行性仍false | 真实对象与额外owner整策准入；静态证据不授予dispatch |

后续源码最小切为：terminal_family（真实银行、Gram、域/字长/一次floor）、point_binding（新scope/完整图与政策来源）、cover_state（有限单元、半径/upper与成对lower）。重用原数值核，先不写新runner或通用oracle；是否需一个独立owner-admission薄层取决于真实producer接口，不能先伪装成已接通。
ROOT共享inverse-table稿06c12f470c4c6d57df4b102678c2187435901455本次仅全文读其接口设计，当前待独审。它可能收紧同一个g的点数值gap；不提供输出银行、终值语义、自然校准或真实owner可行性。未审稿不作本设计成立的前提。
所有旧129/96源码、fixed-I/S实际和bundle8准备原件保持不变。当前交付是可反驳的接口/数据义务及有限数学子族，未完成新w生命周期或执行任何实验。
