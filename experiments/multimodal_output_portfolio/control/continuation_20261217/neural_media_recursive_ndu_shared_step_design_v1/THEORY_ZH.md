# NeuralMedia 的同参数递归 NDU 单步桥

## 本交付的范围与来源

本目录给出完整的新提案模块 shared_ndu_step.py、纯有理实际评价器 actual_ndu_assessment.py、单次入口 run_full_theta_pair.py，以及固定 INPUT/PROCESS/预算。准备者没有执行 Torch、模型、科学程序、AST、compile、import候选或 H。旧 model、tree、codec、adjoint、双输入桥、bank loader与严格entropic核心均保留原字节。ROOT审阅完整源码及输入后唯一启动。

目标是把原递归 NDU 的 terminal/raw-weight adjoint 接回同一套 NeuralMedia 参数，产生完整新 checkpoint，再让真实编码格式输出决定质量与保留状态。已有固定 catalog 的上下界不因本准备改变。

直接来源：

- S1：neural_media_model.py，42699 B，SHA256 4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8，Git 281650ab9c84f747bf87d44b771c5837e12ae51b。
- S2：neural_media_tree.py，24665 B，SHA256 d16dfa15cbf24f548c3d83e1c9339c80585230cd53c4a472a749c68138e5f97d，Git ae8ae423f7811f6b896e9da2039fe07a426b9b0f；build_tree_text_memory 是原 catalog 的物理路由。
- S3：neural_media_codecs.py，11489 B，SHA256 628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36，Git 1e6ede5207f0a41ab642e5d551460e025e1b5f97。
- S4：原 recursive_ndu_adjoint.py，Git 12d44ff17840810bf24348e1d89343cb5563cf9f；固定双输入桥 Git 9ec11c09d1b2016801296f6d8518a77df92aaa7b。
- S5：原 worker_helpers.py，53465 B，SHA256 069d711801229621e14fe8fea7483cba9ca2fd274276c44fbc6f00a88e26f165，Git 97481871a5e3907985dc8bc9cbfa88364450a4d8。bank准入以其load_bank语义为准。
- S6：原完整 BANK_MANIFEST.json，61803 B，SHA256 909d479dfe4b72615bbafa36ea5973dda1266cf816abdca74e978b0226fa644c，Git 1c61fff70a9bb4362400984fae84118aee0fa431。
- S7：v5实际接收ROOT_NORMAL只包含保存状态上的144次policy forward，没有新encoder/head/advance/codec或训练。该正常状态不能代替本实验。
- S8：原 empirical_entropic_interval.py，8862 B，Git e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40。新实验原样保留其严格CE计算，和递归NDU分列。
- S9：ROOT完整bank字节回执，23788 B，SHA256 d8a1b5bbdf5c7c83bf555d5cbdfe754bc864cab35f540c9e5f3536800e8a0e75，Git 8cd33832c39b6696f1388d3e51220b978acdf5ff；145文件1789527B、0 decode/model/train。

## 1. 原目标、参数与文本路由

S1 的 soft_partition 最小化 exponential terminal partition。其joint terminal为exp(fee−(mean quality+min quality)/2)，直接用裸softmax p混合。propose用该目标做一步，随后另行做train-only文本修复。它没有局部mean-variance/cubic递归，也不使用原连续floor-mixture q。

S1 的 from_checkpoint 冻结policy_w/policy_b共115参数。新trainable_checkpoint保留完整3308492字节baseline，解冻全部16个block、827123参数，包括4模态adapter、两层flow、四head与policy。起点固定为677d…完整checkpoint；mean与implicit两臂使用同一字节。旧更强的policy-only下界保持独立历史地位，本单步不能替代它。

S2 使用c=h0的persistent text memory：任何层的text head都读c，其他3模态读当前h。S1旧soft_partition的second text head读h1。新soft_graph显式保持text-initial-memory-v1。其76个raw head与9个state/policy词利用已有前向输出逐项绑定baseline真树，不增加模型调用。

preencoded bank是固定4×768输入。梯度通过model.initial回到可训练adapter，但不调用或更新生产bank的基础encoder。原始多模态encoder的端到端训练、外部encoder生产者认证不由本实验完成。[S1,S2,S5,S6]

## 2. 明确的局部训练目标

baseline真正发出的字节定义公开分组Π0。8个公开根须不同；每context的8个第一次分支按完整public key合并为原7组。键包含root h0/mask、first action、emitted bytes；隐藏innovation、target、context ID和相似latent都不能充当公开键。[S2,原v5 admit_catalog]

每次可微advance使用当前h0、原action/budget/mask，observation取baseline真实codec给出的固定16维feedback。同一公开分组不会因训练图暴露sigma而出现两个actor。所有adapter、flow、head、policy仍属于同一个θ。

这是固定公开观察的局部软效用目标。反馈常量导数为0，没有head→codec→feedback梯度，没有straight-through estimator。codec舍入与公开分组切换的导数不在此图内；候选实际评价必须重新构造公开分组。

actor law为pbar_i=p_i/Σp，q_i=(1+11 pbar_i)/16。VJP穿过归一化与floor-mixture。每context仍有73条路径：
μ0=qroot_STOP；
μ_(a,s,STOP)=qroot_a qchild_(a,s),STOP/2；
μ_(a,s,b,t)=qroot_a qchild_(a,s),b/4。

soft terminal为φ_l=Σ_m Qsoft_m/8+min_m Qsoft_m/2−fee(depth_l)。原fee只扣一次，没有另加running reward、Q32舍入、平移缩放或φ clip。每个实际soft φ须有限且在[0,1]，越域使本次共同图失败，不能只留下较有利的一臂。

原cubic profile固定alpha=1/4,beta=1,cubic=1/8,dt=1/8，即F(U)=9U/8+U³/64；另两profile维持mean、recursive mean-variance。φ∈[0,1]时Var≤mean，故mean−alpha Var∈[0,1]；F严格递增，每层值仍在[0,1]。同域child导数非负。hard failure=-1或negative net reward不在此论证域内，实际评价必须保留原负值并报domain_fail，不clip或删叶。[S3,S4]

## 3. 图与同θ梯度的严格关系

对固定context与公开组G，令W_G=Σ_(l∈G) μ_l。内节点用原算子
U_G=R({φ_l, raw weight μ_l:l∈G})；
根为U_c=R({φ_0,U_G},{μ_0,W_G})。
初始8个不同公开context的主目标为J=(1/8)Σ_c U_c。

GraphSpec有73个terminal、7个公开组和1个root；raw-weight张量为72个inner μ，随后μ0和7个W_G，共80项。μ与W_G来自同一attached Torch图。原R自身负责各节点归一化；不能把inner权重单独detach或忘记outer W的导数。

固定profile处，原adjoint提供a_l=∂J/∂φ_l、b_e=∂J/∂w_e。链式法则给
∇θJ=Σ_l a_l∇θφ_l+Σ_e b_e∇θw_e。
新模块把这两个完整cotangent向量传给torch.autograd.grad(outputs=(φ,w), inputs=全部16参数block)。同一θ在adapter、flow、head、policy及所有节点中重复出现，autograd累加全部路径；没有给每节点单独优化器或独立θ。

每个context先构建一次前向图，mean与implicit分别做一次VJP，共16次。两目标共用完全相同的原始前向词、同一个起点、全部参数和原固定数据。8个context的F32 VJP按固定顺序累计到F64，再除8；这明确是一种浮点归约实现，不声称与另一归约顺序逐字相同。

叶效用含min和已有soft_quality clamp。若当前点位于非光滑边界，Torch给出其规定的局部AD/次梯度选择；不能声称该点存在唯一普通导数。源码记录最小质量并列的叶数。正常光滑点上的数学链式法则与所用原R梯度一致；binary64核心残差、F32模型反传和cast仍是数值参考，不是全程实数包围。

## 4. 固定一步与完整checkpoint

两个累积梯度各自取scale=(1/8)/max(1,||g||2)，做一次最大化方向的F64加法、原box4投影，再转换回F32。此处按目标梯度上升，与旧exponential loss的下降符号不同。没有第二步、line search、λ菜单、训练后文本修复或heldout调参。mean两臂同前向、同一步、同预算；任何较强mean结果都保留。

每一臂输出完整3308492字节checkpoint及完整6616984字节F64累积梯度，均沿原SHAPES次序。nominal norm cap属于舍入前提案；最终F32编辑的平方范数由所有827123对F32整数单位独立累加并记录，不能把nominal cap直接当最终严格半径证书。zero gradient或RNE无变化也保留实际相同checkpoint及角色，不伪造进步。

旧from_checkpoint用于冷加载会重新冻结policy，但推理不需要梯度。冷加载必须比对完整layout、全部827123词和完整SHA；不能仅替换115词或只保存新policy。训练时显式解冻与推理时冻结两个状态都在metadata中说明。[S1]

## 5. 真正评价的公开分组与域

每一个新hot/cold模型都调用原build_tree_text_memory，从实际头输出发出完整UTF-8/PNG/WAV/AVI，再decode、feedback、advance。76次head、9次policy、73条路径全保留；包括零概率路径、失败状态和原STOP合法菜单。targets只在整棵公开树完成后进入evaluate_tree。[S2,S3]

新媒体字节改变时，新的public key必须重建。沿baseline Π0套新值不能称实际递归NDU。还须检查跨context初始公开键：若encoder变化造成两个root键相同，实际公开条件分布应合并这些contexts，而不能继续把context ID当可观测变量。

一般的实际cohort计算如下。按原root_key分成A类，π_A=|A|/8。该类内所有第一次分支按完整public_key合并为G。每条路径取cohort质量μ_(c,l)/|A|；G内的原R同时包含该组所有contexts/innovation的terminal分布。outer root的STOP项为类内每个context的φ_(c,0)，各自带对应质量；其他项为U_G及各W_G。最终J=Σ_A π_A U_A。这种single-candidate重分组是在固定实际对象上评价，不产生分组边界的训练导数。

所有实际terminal都保留原reward、Q32值和failure=-1。只有完整叶菜单处于原[0,1]域时，才运行该三profile的原域递归；否则整个相应cohort标为domain_fail，保存所有原值，不能删坏叶后取均值。原legacy exponential/strict CE目标与新递归NDU分列，既不改旧结果，也不以一个代替另一个。负值需要的更一般区间证明属于后续新版本。

## 6. 数据隔离与完整固定顺序

原manifest定义16名不同participant：packets08–15是原8个train；00–07是8个eval。promise任务的BANK_FILES只列train子集；完整bank来自原epic16组装路径，必须用完整manifest145件准入，不能误以73件train inventory包括heldout。ROOT已另行完成完整bank的纯字节检查，准备者没有decode或调用encoder。

预定顺序：

1. pinned原venv/source/checkpoint/bank准入，仅读取/解码train模型数据。冷加载677d baseline，重新生成8棵train真树，保存完整媒体/质量；只留训练需要的紧凑引用，释放decoded大数组。
2. 原train公开组与实际词绑定通过后，执行本模块固定608-head共享前向、24次原core图求值、16次VJP、两次单步。所有candidate完整checkpoint、layout、梯度、proposal metadata先落盘并冻结。
3. 分别用hot candidate完整生成train树；只依据原train κ、完整性、原域和主NDU给出train推荐/拒绝记录。不得改checkpoint或回退步长。baseline、mean、NDU角色全保留，不能隐藏mean更强。
4. 推荐记录冻结后才读取eval输入和targets。baseline、两candidate做固定8个eval树；其结果可拒绝采用，但不能反向改候选、选另一臂、选λ或修复。
5. 对两candidate分别从完整新字节新建cold模型，完整重做train+eval前向。逐项核state/policy词、legal菜单、public分组、head承诺与所有serialized media字节，和同checkpoint的hot对象一致。完整checkpoint同一性是前置门。
6. 统一保存三种law、三profile、所有原32 train κ、逐模态真实quality与uniform-path content指标、全部failure位置，以及eval相对同baseline的独立非退化比较。原hard目标可有独立严格核心调用；不得用binary64参考值冒充其原证书。外层producer与独立于Torch的有理评价器实现这一验收阶段；完整冷重建归档逐字一致后才复用已算hot区间。

固定实际树总数80：baseline train/eval共16；两个candidate各hot train/eval16和cold train/eval16，共64。hot/cold重复是序列化功能验收，不扩大训练菜单。actual genotype变化导致新的catalog，已有固定677d catalog的global upper不能与新分数拼成更小gap。

## 7. 成本、资源和仍需完成的执行件

完整模型作业与旧saved-node v5身份分开。ROOT已先查云优先资源：Kaggle三个账户metadata均不可认证ready，旧Colab d49仍UNKNOWN；不向其重放科学请求。本次预算提案采用已验证desktop原Python3.12.3/Torch2.14.1+cpu，CPU0单核nice15、1GiB、swap0。新task固定为 /home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-recursive-one-step-v1，source/inputpins与单次命令在本包PROCESS中固定。ROOT负责按照真实H/systemd控制面stage、唯一dispatch和接收原作业；这里没有猜测或调用H API。

固定共享work cap为180CPU/240wall秒；总publication deadline为189CPU/250wall秒、RLIMIT_CPU为189/190秒、service255秒；不自动重试或安装依赖。单输出8MiB、全量256MiB。每个新checkpoint3308492B、每个完整F64梯度6616984B。各context物理输出顺序写出并释放；不把80棵decoded树同时留内存。所有真实媒体字节保存；raw head仅保留SHA承诺，不能声称完整raw-head数组已回收。

这些上限是准入限额，不是已测运行成本或必成功保证。详见固定菜单/预算JSON。失败保留真实阶段、完成计数和已经写出的前缀；无法完成菜单不能宣称训练有效或已部署。

本包已实现完整outer producer、三law重建、原门验收、两个新checkpoint的冷加载完整前向、以及唯一科学命令。正常实际终态、全产物回读、独立ROOT接收仍是后继事实，不能由本包prepared标志替代。原fee、κ、三profile、模型和bank不会为了取得通过而修改。基础encoder训练、改变public partition的可微方法、通用负值域、高阶梯度、随机采样部署和全局最优仍无本实验结论。

## 8. 实际有理区间验收的证明

actual_ndu_assessment.py不导入Torch、模型或codec，不执行训练。它从真树已保存的20字节policy F32 words按exact Fraction重建normalized p，独立核原Hamilton16计数，并用N=2^60的largest-remainder latent权重构造fine64：
q_i=(1+11p_i)/16，q_i^fine=(2^60+11w_i)/2^64。
每个节点独立检查Σw=2^60、Σq=Σqfine=1、min q≥1/16，以及原TV≤33/(40·2^60)。fine64是动作边缘law计算，没有熵源或抽样调用；不能据此声称实际随机部署已经验收。

对任何归一化非负权重p及x∈[0,1]^n，令m=Σp_i x_i、v=Σp_i(x_i−m)^2。因为0≤v≤m(1−m)，m−v/4∈[0,1]。mean及mean-variance profile用exact Fraction计算；implicit profile令G=2^80，固定80个bit从高到低试取k，比较

(72kG²+k³)·den(rhs) ≤ 64G³·num(rhs)。

每次比较为整数运算。h严格递增，h(1)>1≥rhs，故80bit greedy求得最大k<G使h(k/G)≤rhs。若相等，根就是k/G；否则[k/G,(k+1)/G]严格包围唯一根。保存两个端点的exact polynomial值、rhs和80次比较计数。没有新exp或浮点cubic求根。

局部算子的child导数为p_i[1−(x_i−m)/2]/h'(R)≥0；mean/MV同理且各导数和分别为1、1、1/h'(R)≤1。因此，当内组根有区间时，外root分别用所有内组下端和所有上端求值，必包围真根。丢弃组值之间的相关性只扩大区间，不会缩小。实际整棵树每层最多两个非平凡节点，固定概率/公开分组下的sup-norm Lipschitz系数≤1。

codec的原Q32舍入误差≤2^-33。前述单调性与sup-norm界推出：当原未量化net payoff和Q32 payoff均在[0,1]，同一实际law/分组的quantized与unquantized递归J相差≤2^-33；比较两个checkpoint时差值误差≤2^-32。因此只在新区间lo减旧区间hi严格大于2^-32时声明未量化实际NDU严格提高。比较中该margin为舍入传播界，不改变原quality κ，也不以它掩盖区间重叠。

每个cohort最多64个公开child组与8个root类。三law的implicit总逆根次数≤3(64+2·8)=240；六个baseline/hot cohort总上限1440次、115200个整数bit比较。三profile全部local调用上限4032。cold不重复求根：其完整TREE、CALLS与76个media成员的归档和hot归档必须逐字相等，同时核两侧保存pins，因此同一数值输入可复用完全相同证书。若不等，立即保留失败，不继续假定同law。

## 9. 固定门与失败语义

train推荐的主目标始终为continuous_q的implicit_cubic_q8over9；没有对三个profile取平均。两臂都必须完整、原域有效、三law各自全部32个原κ通过，并对同一live baseline取得上述严格未量化NDU改善。若仅一臂通过就记录该臂；若两臂都通过，只有区间严格分离才推荐更强者；区间重叠则不推荐。mean-trained更强会被显式记录，不调弱对照或换主目标。

推荐先固定到TRAIN_DECISION_FROZEN.json，然后读取heldout张量及targets。heldout对每个context×modality按相同law与live baseline比较32个非退化坐标；这是新明确命名的nonregression门，不是把train κ冒充heldout κ。两个候选都照固定菜单评价。heldout可拒绝已推荐者，不能改选另一臂，也不能回退/调step/修复。

旧strict CE与historical uniform-path content B均完整报告，仍是不同标准。本包不宣称通过新NDU门就通过旧两门。全部结果的deployment_accepted固定false；生成器类别已经改变，也不把旧固定catalog的.643777…上界与新分数联接。单步是实际训练链的功能与方法实验，不是完整约束优化算法；原κ中的perfect-text门可能使一步更新被拒绝，这种失败仍是实测结论。

入口在每个模型/codec调用前后做透明计数和提交。它不改变任何原return值。每个完成context存TREE、CALLS和全部76媒体文件。未返回完整树时保留已发出的媒体、最后head原词与调用前缀；不得补写不存在的叶。soft域失败保留context、leaf、depth、实际soft质量、fee、net-value及F64词。资源失败保留已完成菜单和原异常，不以另一较小菜单重试。

历史677d train输出比较也保留。原context/target身份是硬门；若相同checkpoint在本次固定runtime的浮点输出不同，HISTORICAL_BASELINE逐字段保存差异，不能声称旧输出逐字重现。两臂仍共用该次live baseline，原κ不改，并且任何旧固定catalog上界均不转移。两个hot参数对象在全验收后再次与冻结checkpoint逐字核对；输入原件与全部144数据文件再读pin检查。

## 10. 准备状态和后继接收

这里只创建源码、固定JSON/文档及不可变Git blob。没有执行本实验、模型forward、VJP、solver、R或legacy certificate；没有改Git ref。ROOT需要先全文审三份新源、输入、预算及原依赖，再以唯一新task启动。返回正常exit0只表示完整预定实验结束，仍须看实际quality/domain/heldout结果；exit1且publication_complete=true表示有正常封装的失败前缀，不能当作全部blocker闭合。

ROOT接收应逐件回读ARTIFACT_MANIFEST绑定的所有文件，核完整checkpoint/gradient byte数量、80归档全部media字节、冻结顺序、cold32次逐字相同、每个φ/quality/count和80bit polynomial证书。接收可以独立纯有理复核现有证书，不再发模型或新科学候选。尚无actual pins，因此本包没有预填分数、成功门、ROOT_NORMAL或已启动job身份。
