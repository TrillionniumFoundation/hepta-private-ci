# Encoder → Neuron → NDU：最小 typed 契约与可核误差

状态：固定源码静读与解析设计；未新增产品实现、未 AST/import、未编译/测试/模型/RNG/H。
基线为研究 ca42f670e3e2501363d22f952df578a314290b14；有关 Neuron 文件与 repo 设计所读 fc46 原字相同。
本稿只补接线中会改变动作排序的机制，不重写 321 行算子充分性稿，也不把信息充分性当成已有生产事实。
配套 SOURCE_SCOPE.json 给本人实际全文/段落范围；repo 的 23 件账不计作本人的全文阅读。

## 1. 已有链与本次新增边界

已存在 AgentdNeuronOwner::tick → tick_with_inference_control → private prepare/commit；
已有推理 admission、queue 观测、readback、journal/witness；不能写成“全部缺失”。[S01–S10]
本次仍缺四模态真实 producer owner 的认证构造与对应 readback，不能用 caller 填 receipt/hash 替代。
repo 设计 669995294be6d94f4b714ebd487db5bd0bf2218b 的新 20 维 profile 是明确实现目标。
ROOT已授权先实现 non-authorizing F32words→Q24→原stem/private只读结果；本稿冻结时尚未取得该层新产品源码，不将下述更后层接线计作已完成。

| 实际边界 | 原行为 | 下一消费者必须保留 |
|---|---|---|
| multimodal_stem 624e4f | 每模态冻结 Q24 affine；向零除法；超域拒绝；缺失块为0且不加bias | 原 F32→Q24 是另一个明确 quantizer，不能偷偷改为原 stem ties-even/clamp |
| 4×768→4 的生产建议 | 16 个投影值后追加4个 missing 位，共20 | 与研究 typed16/F32/tanh 不等价；需要新 head/calibration/runtime tuple |
| SharedEncoderOwner 29d818 | 校验后真实调用 driver 一次，返回私有共享 Arc | digest 绑定整数值，不证明输入来自哪个实际媒体/producer |
| NeuronModelRequest | 输入宽度必须等于配置且≤512；numeric输入是 feature_vector | metadata digest 含时钟不等于 head 已收到可用的时钟/预算数值 |
| feature Succeeded / Failed / Indeterminate | 物理调用终态；非成功无输出；adapter 返回原类错误 | 物理调用结束不表示控制 episode 已结束，也不产生终值reward |
| owner-terminal CE 9cf045 | 已配对原 Outcome.value，固定内部终态marker与 continuation=0 | 是 observed-unit terminal 目标；不能拿来补任意非末态的未来价值 |
| recursive.rs e471d9 | 有界Q32 scalar、零噪声的 instant+discount×continuation 并投影 | 不是任意 g_y/g_z solver；投影本身属于目标/算法合同 |

20 维 profile 四 projector 参数为 4×(768×4+4)=12304 个 i64。
这只是参数/算术大小；不代替实际 producer、head、allocator、journal 的成本或峰值内存。
全部模态缺失在现有 stem 会 NoModalitiesPresent；不得在适配器里把它改成合法全零初态。

## 2. 现有 stem 的严格算术界

令 Q=2^24、q=Q^-1；把输入 F32 words 当作精确表示的实数 x。
新 ties-even quantizer 若拒绝 NaN/Inf/|x|>8，输出 x̂∈qZ，则
`|x̂_i−x_i|≤q/2`；负零规范到0。这里不比较“理想 Transformer”或真实隐藏物理状态。
证明可直接按 IEEE-754 bits：正常数的 `Q|x|=M·2^(E−126)`，M=2^23+fraction、E为biased exponent；
subnormal的 `Q|x|=fraction·2^-125`。先检查有限和原数域，再对非负有理数做 nearest/tie-to-even 并恢复符号。
域内左移至多4位；右移超过24位时正常数严格小于1/2，subnormal也全部舍为0，不依赖宿主浮点舍入模式。
边界±8本身在Q24格点，因此输入域内舍入不越界；域外值即使能舍回边界也必须先拒绝。
令原冻结整数参数表示 A=a/Q、b=b_raw/Q；它们先按原源码逐字固定，不在此偷偷重量化。
现有 stem 对第j行的输出严格等于
`ĥ_j=q·trunc_toward_zero(Q·(b_j+Σ_i A_ji x̂_i))`。
以 `h*_j=b_j+Σ_i A_ji x_i` 为同参数精确 affine 参考，得到
`|ĥ_j−h*_j| < q + (q/2)Σ_i|A_ji| =: e_j`。                         (1)
证明：先对输入替换用三角不等式，再加一次向零除法误差<q；mask的0/1没有数值误差。
若要比较另一套原浮点参数 A*,b*，还须另加
`|b_j−b*_j| + Σ_i |A_ji−A*_ji|·|x_i|`，不能并入“原权重不变”声明。

这个界可完全由已冻结 Q24 参数求有理数；无需 samples、libm 或新的模型调用。
对于 n=768、|A_ji|≤8，粗上界为 `e_j≤3073/2^24`；实际行范数通常应保留，不能把粗界说成实测误差。
若源数据是 unit F32，该归一化后的原字就是本界起点；归一化误差与 raw→unit 信息变化另有合同。
在原合法域 n≤4096、raw值≤8Q，i128 accumulator 绝对值≤(8+64n)Q²<2^67。
所以域内乘累加有整数余量；源码仍保 checked 算术与输出±8拒绝。此结论不扩展输入/参数 cap。

若后接真实 CellHeadV1 的冻结 Q24 affine 行 c_j,d_j，对误差向量 e 有
`|ℓ̂_j−ℓ*_j| < q+Σ_i|c_ji|e_i`，前提是两端在同已声明输入/输出域。    (2)
这条只适用于该实际 affine head 或另有证明的相同算子；不能替代未知 SharedEncoder driver 的 Lipschitz 界。
原 stem/head 都可能因超域拒绝；若要证明“不会改变可行执行”，还需参考值距±8、uncertainty非负域及abstain阈值的裕量大于对应误差。
未经该裕量检查，数值误差小不保证 accepted/abstain 或动作mask不变。

## 3. 从算术误差到排序：必须补哪一条条件

若某冻结决策真正使用的动作分数 Q_a 与计算分数 Q̂_a 满足 `|Q̂_a−Q_a|≤β_a`，
则计算 winner a 的间隔 `Q̂_a−Q̂_b>β_a+β_b` 对全部 b 成立时，真实排序不变。
否则只可给 `max_a Q_a−Q_â≤β_â+β_a*`；统一β时为2β。证明是两次三角不等式。
β 必须包括该动作的 model/critic/统计/表示/算术缺口；(1)(2)只覆盖其中明确的算术部分。
CellHead 的 action_logits/value/uncertainty 字段没有自动提供“真实 Bellman Q*”语义。
ECE、OOD 和 metadata 通过也不提供统一 β；适用 continuation 类/状态域/置信事件应另有可核依据。
更直接的operator接口条件是：对固定同一mask/合法action及全部相关continuation u，
`|F_a(h,u)−F_a(h′,u)|≤Σ_j K_aj |h_j−h′_j|`，并且两端都在同有效域；此时本层可填 `ε_a≤Σ_j K_aj e_j`。
K必须来自真正消费者的统一界，不能从stem参数自动推给整个未知模型。若两端在同一真实耦合下的净payoff差≤d，
固定η CE的单调性及现金平移直接给误差≤d；未知joint law差、状态aliasing、mask跳变和错误terminal不包含在此d中。
有限全局传播再按既有算子误差递推；没有统一覆盖或共同菜单时，不由一组小数值误差推出全策略近优。

一个真实量化域内的反例：x=±2^-26 均是有限 F32，ties-even Q24 都量为0。
若动作a/b的真实奖励分别为“判断正/负正确得1，否则0”，压缩后必至少混淆一个输入，最坏 regret≥1/2。
这不是实际 encoder 已发生该损失的观测；它精确说明没有价值正则性时，≤2^-25 的数值界无法控制决策损失。
若只是比较连续 affine 分数 a=x、b=0，量化也可把严格正/负排序变成同一平局；必须固定 tie-rule 并检查间隔。


## 4. 缺模态、clock/budget 和噪声坐标

**缺失是一个观测事件。** present 的全零向量与 missing 的零填充块只有末尾mask能区分。
原mask极性为 missing=1、present=0；丢mask或按另一个 active-mask 极性解释会换状态。
例：use在present时得1、missing时得−1，wait恒0；数值块全零也须选择相反动作。
producer failed/indeterminate 不是已授权的 missing；若产品明确允许失败后fallback，必须把失败事实、已花费用和该分支的条件law一起记录，不能只置缺失位。
模态到达/选择若依赖隐藏状态或动作，其 mask 本身也是联合观测的一部分，不能用独立边际随机缺失模型替换。

**20个数只描述本次观测，通常不是完整控制状态。**
最低限度还要保留当前可观察的绝对episode时钟/离散步、剩余硬预算、completion reserve、decoder/checkpoint阶段、当前合法动作菜单及固定目标。
这些量可在owner的精确typed context中，不必全部损失量化到Q24；但动作可行性、备份与策略必须实际读取同一context。
若学习head依赖其中某量，只有将其按新profile加入输入packing或显式typed参数才算接线；hash承诺该量并不等于head能据其数值作决策。
原 model_request 只把 feature_vector 作为数值输入；旧 input_digest 含时间等字段的事实不能替代这个检查。[S04/S05]
若初始时钟/预算在整个适用域恒定，可不增加数值输入；进入动态闭环后不能继续沿用这个特例。
改变dimension或packing必须绑定新 head/calibration/runtime generation，不保留旧20维头的有效性声明。

Clock须有单位和epoch；物理执行耗时、排队时长、模型离散Δ、折现时钟分别定义。
现有 preflight 要求logical sequence和monotonic时间前进；cell的clock恢复明确要求保留原epoch，不用恢复等待时间填真实queue成本。[S07/S09]
deadline是绝对条件；reset/rollover改变局部存储或状态不能恢复已耗预算、重置root折现或凭空免去completion费。
仅用剩余预算形成action mask仍不总足够：两状态可有同当前合法动作，但后续可负担的动作不同，Q值因此不同。

**共同noise坐标是driver的一部分。** 固定η entropic有限联合law不需凭空补W；一般g_z方案则必须保同一行的reward、next state、innovation和条件时钟/协方差。
同一个随机seed、同边际output或typed媒体树的私有σ分支不自动提供Brownian innovation合同。
若t'=c t、c>0，W'_{t'}=√c O W_{t'/c}，O正交，则Z'=OZ/√c，
正确变换为 `g'(t',x,y,z',a)=g(t'/c,x,y,√c Oᵀz',a)/c`。
forward同时须 b'=b/c、Σ'=ΣOᵀ/√c（此处Σ是diffusion矩阵）；只重标timestamp或旋转encoder维度而不变换driver不保证价值不变。
这只是同一已存在模型的坐标变换，不认证新clock与真实物理过程相符，也不修复非单调离散solver。

## 5. 非末态观测与成本：两个精确排序反例

**物理call Succeeded ≠ episode terminal。**
feature receipt的终态只是一次实际推理完成；原 owner-terminal CE明确使用其单位terminal目标，continuation=0且不加费用。
不能将某次成功forward、非末态奖励或Neuron信号直接转成那个terminal字段。
例：动作A本步reward0、下一状态终值1；B本步reward1/2后终止。
正确总收益在任意η>0下均选A；将两行都映射到内部终态marker得到A0/B1/2，严格选B。
因此新动态消费者至少须区分 `ObservationOnly / Transition / EpisodeTerminal`，最后一种才在同目标下令continuation=0。
这个判别必须由真实episode/transition owner产生；既有签名、digest或“调用完成”本身不证明经济终态。

**随机成本应与输出保留配对。**
η=ln2，动作A gross reward=1，成本C=0或2等概率；B确定净收益−1/4。
真 A 的partition=(2^-1+2^1)/2=5/4，CE_A=−log2(5/4)<−1/4=CE_B，
因为(5/4)^4=625/256>2。若错误用 CE(gross)−E[C]，A被记成0而反选A。
确定常数费用可以按CE平移精确外减；上述随机费用不能照搬。一般含g_y的NDU连现金平移也须另证。
同理，只保留forward成功样本会条件化law；失败/取消的观测成本、合法fallback和终结规则不能从分母里删掉。
没有数值或总体费用上界时，Unknown不能填0，也没有有限已验证β。若有真实统一 |费用误差|≤c，
固定η且相同样本/目标的CE误差≤c；这不自动推广到不同可行动作或任意general-g目标。

现有 inference_control adapter在验证receipt后将Failed/Cancelled转Rejected、Indeterminate转相应Err，
返回值不携完整原receipt。因此真正cost/attempt owner须在转换前持久保留原结果；新pure投影器不能补写它未观察的费用。
cell admission/readback确实已存在，未知保持pending且不得重派；它不会自行产生缺失的encoder或head原始观测。
当前terminal-table训练attempt结算与推理attempt是不同合同；不复用一个ID或caller费用字段虚构后者。

## 6. 建议只增加的两个最小契约

以下是待实现名称/字段，不冒称已有公共Rust API或新增授权。

**A. FrozenEncodedInputContractV1：不可变数值/语义描述。**
固定slot次序与ID、raw/unit F32 word格式、model/processor/normalizer provenance、F32→Q24 ties-even规则、
原Q24 projector完整参数/manifest、missing位极性、输出packing(本profile20)、range reject、head/calibration/runtime tuple。
同时明确reference目标是“冻结Q24参数作用于这些原F32数”，把算术界(1)与仍未知的representation/value误差分字段。
固定适用状态/菜单、objective/单位/clock/预算/decoder合同；非固定初值context若影响决策，需版本化packing或显式受控输入。
纯contract constructor可做字节/数值验证但不授予模型使用权，所有现有DENY_ALL、lease、cfg和私有prepare/commit保留。

**B. OwnerEncodedStateBindingV1：从真实原件构造的私有只读token。**
由真实producer/source owner按已保存operation取得原media、F32 words与原终态，再绑定A及当前scope/generation/fence。
带本次state所需的精确clock/budget/decoder context、合法mask、cost事实引用及相应未知状态；不接受另传未绑定vector。
在Neuron调用前冻结；之后沿真实Agentd owner和已有typed inference-control→private prepare/commit。
同operation恢复只读同原件，不通过重新forward取得一个“更完整”的token；任何后置拒绝仍保留已发生执行。
不将这些新字段塞进既有ndu_snapshot_digest或body_generation冒用旧语义；需要真实新外层binding或明确V2字段。

当前已授权第一层只关闭“给定合法F32原字→确定20 Q24→私有只读数值结果”，不认证producer、不激活daemon、不改变cap。
真实观测来源→Neuron消费者是后续需要实际owner接线的独立阶段；两阶段均不能把NDU动态消费标为已准入。
只有当真实transition owner进一步提供同一合同的 `(state,action,reward,next-state,clock,cost,terminal-kind)`
以及general-g所需的paired innovation/solver时，才允许非末态backup。
不能为了尽快接通，把owner-terminal observed-unit CE改成动态控制或把pure receipt builder当授权入口。


## 7. 下一源码应覆盖的有意义边界（本稿未执行）

1. 精确word：0x33000000（+q/2）→0、0x33000001→1、0x32ffffff→0；
   负半格→0、−0→0，±8允许，紧邻越界word及NaN/Inf拒绝。核大小端约定与shape上界；不靠宿主float cast默认模式。
2. 原stem算术：单输入raw=3、weight_raw=−Q/2、bias=0时，输出raw=−1；
   这证明仍为向零截断，不能换成会给−2的ties-even。missing分支不加bias，按manifest次序追加missing=1。
   present全零与missing必须保持不同mask；全部missing、重复/未知modality、错误generation/digest、超域输出仍由实际原入口拒绝。
3. 新第一层只读结果：由私有构造固定原words/profile/原stem参数的身份，调用方不能另传替代vector绕过转换；
   数值正确和身份一致不授予source真实性、模型使用权、Cell capability或NDU采纳权限。
4. 进入真实owner阶段后，同数值但媒体/slot/raw-unit/producer不同可形成不同合法binding，不能借用旧operation/prepared token。
   真实forward后的拒绝、pending、丢reply、witness失败与readback应保原结果/成本，不在恢复时重派。
5. 同观测、不同clock/budget/decoder若允许不同策略，测试必须通过实际numeric packing/typed参数与菜单分支；
   只改变hash而决策函数没有读取该字段，不能算完成此项。
6. 物理Succeeded与EpisodeTerminal通过实际消费者区分；动态消费缺joint成本/terminal-kind及所需innovation时应明确拒绝。
   不为仅作纯数值投影的第一层增造episode终态；也不改变当前owner-terminal observed-unit目标。
7. 对冻结参数保留逐行有理e_j；如要声称排序不变，另核实际分数语义、所有相关gap与共同菜单。
   未知β不填0；只在有限输入上验证仍只支持该有限范围，不自动证明自然任务/全策略充分性。

这些是产品回归的接口条件，不是另外启动一个重复的模型或手算实验。
当前没有候选测试/forward、没有新训练或自然收益；下一真实source由repo独占实现，ROOT决定正常工程门。
已经运行的旧typed16/有限媒体试验不转移给新20维profile；量化、投影、head、费用、表示差分别记账。

## 8. 源码依据与交付边界

当前可直接实现的是第1层的word规则、既有stem算术与20维mask packing。
自然encoder对全历史决策的充分性、实际producer认证、动态transition所有者、一般g_z创新和共享参数全局最优仍各自待接。
旧模型误差/portfolio regret稿72ff1b2d2f92cf35dabba316bebf6d54072f4739给条件传播；
一般NDU稿36379dc312b6d3b3e73d632354f23522c8493995给driver/变分边界。两者都不把下面的字节准入变成价值准入。
ROOT已独审321行算子充分性稿563885ed02b1b663f536ea202e0e571e1c862a2c（peer4e533f60f79210a6cc680b2f0f5252a1651c5439）；
本稿只提供该理论在具体生产接口上必须满足的附加量化、状态与来源条件，不扩其结论。

| ID | 路径（均在codex-rs/） | 固定Git blob |
|---|---|---|
| S01 | hepta-neuron/src/multimodal_stem.rs | 624e4fcbd86d3d0b6604015db547d0a416b3afa9 |
| S02 | hepta-neuron/src/shared_encoder.rs | 29d818857df1f4f72353a828664d04797efdc62c |
| S03 | hepta-infer-core/src/neuron_feature.rs | 03fab127ea8daedd4f5b1d332a47c2e78aa5f8b6 |
| S04 | hepta-neuron/src/runtime_types.rs | 79eb64c6dbbcb8cf09f6178352fc73c626eae2f4 |
| S05 | hepta-neuron/src/runtime.rs | 2495a6f7ade8534c8a144e592d83171d78194311 |
| S06 | hepta-neuron/src/runtime_binding.rs | 53cd320f74c8d448b6c00beadc36d07c82c8be95 |
| S07 | hepta-neuron/src/runtime_prepared.rs | 108f8ba75c2ed18ff796aac36a2448db46676bec |
| S08 | hepta-neuron/src/inference_control.rs | 4a18bed8ebb8299de2e23001f89924a14a6ecf03 |
| S09 | hepta-neuron/src/cell_inference.rs | 6a3eca4f35dfe570c514836b5faf94dbc6fb665a |
| S10 | hepta-agentd/src/neuron_runtime.rs | 58b196367826f87b9a0c65f7d24fd229b8d47413 |
| S11 | hepta-neuron/src/cell_head.rs | 43e2259fd71a000c953cad69b85f024e506de1e3 |
| S12 | hepta-bellman-operator/src/owner_terminal_joint.rs | 9cf0458b0140c658d4b003a7ebb441c61506aaf3 |
| S13 | hepta-ndu/src/recursive.rs | e471d92e69c160f9f5c82727e1ce6b7a1be0ed2d |

SOURCE_SCOPE.json区分本次全文、选择段及原全文+精确delta阅读；不将目录发现计为源码全文。
所有哈希只用于保全所读文本；没有把hash非零当认证、owner权限或研究结论。
