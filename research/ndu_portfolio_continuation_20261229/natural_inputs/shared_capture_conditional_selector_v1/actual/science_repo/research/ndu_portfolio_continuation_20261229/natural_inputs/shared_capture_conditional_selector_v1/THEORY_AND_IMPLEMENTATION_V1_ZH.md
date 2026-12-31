# 同一 capture 条件回报估计与真实付费 selector V1

## 状态和本阶段结论

SOURCE_ONLY；新文件没有被导入或调用，没有读取媒体或Tensor、运行任何模型/native、训练或Git。已有冻结的 SharedCapture/JointForward/Owner 与 stochastic_finite_ndu_probe 保持原字节。本候选是实际回报数据到数值核及付费执行成员的接线实现；数据采集、完整资格入口和实际运行仍须独立末审。

首版选择一次并保存计划，因为没有新的外部观测。执行期间只按真实进度、预算、操作数及 owner frontier 核对。没有把重新读取 readout 内容、同 capture 更晚的真实帧或未知deadline偷偷加入信息集；若以后允许这些信息反馈，状态/核/策略集合和统计覆盖都要重冻。本版不是任意神经生成过程的全局最优。

## 1. 数据和最小可识别估计

原DATA_MANIFEST c2e6505f…记录34 capture，21/7/6既有划分，24帧RGB32。每capture只使用预声明window0：过去0–3、未来4–7。原decoder已用过这些训练capture，原开发验证/测试也不是新外部确认。本阶段不把样本量写成17倍重叠窗口数。

data代理独立实现真实前缀采集和终端scorer；共用原字节 return_contract.py。21条train-bank仅含真实完整轨迹的标量误差/输出身份，另13条评价数据隔离。未来像素只交终端scorer；selector可读旧训练标签bank，不读取当前请求的未来像素。训练capture自评时从估计支持集中排除自己；这不把已读/已训练的数据变成新的隐私或泛化保证。

令 Z=φ(X) 为两个固定过去整数之4-cell映射。对cell z的合格训练capture集合 I_z，排除当前同名capture后，各原子权重1/|I_z|，不按结果换阈值、挑邻居、复制样本或删稀有事件。空cell明确unsupported；单原子零经验方差不是确定未来。

每个 j 保留同一capture的四个视频误差向量 e_V,j，不分别打乱各未来帧。图像目标是已知过去frame3；给定完整X和冻结模型，其误差为确定函数。故我们明确选择结构化近似：图像点预测 m_I(z)=cell经验均值，所有未来原子共用这个常量；视频误差向量保留同capture联合经验分布。图像样本间变化只诊断点预测误差，不作为未来风险，更不制造图像—视频分散收益。

对最终图像存在指示 i∈{0,1}、视频输出数 v∈{0,…,4}，定义模型原子
Y_j(i,v)=−[i m_I(z)+(1−i)]/2−[Σ_(t≤v)e_V,j,t+(4−v)]/8。
该值在[-1,0]。现有数据精确确定的是这个声明估计量，不是任意真实P(future|完整X)。同cell内不同X的输出误差也是不同任务的误差；因此状态抽象、条件模型、图像点预测和分布偏移误差都保留unknown。未来独立capture校准/模型学习是剩余缺口，没有把普通Hoeffding套到参与decoder训练的21样本上。

## 2. 十个真实计划与可行集

catalog包括图像无/有 × 视频前0–4帧。每计划用原 initialize/readout/advance 报价；两成员在各自prefix需要动作时并行派发，耗尽目标prefix后WAIT至固定8槽，随后统一cleanup和close。动作在实际host仍按固定成员次序计算，理论没有把它当物理同时计算或连续分数份额。

这是可执行的有限前缀目录，不包含所有合法调度顺序、任意提前停止、按输出像素重新控制或自然解码器参数优化。若rho导致延后费用有利，本目录也不自动拥有所有延后计划；不能称它全调度最优。原owner four-axis与原模型quotes不变，新owner上限32操作，实际计划筛选用本次两票decision已经扣除后的余量。设置上限32是新候选合同，不改旧20票实验。

10计划最坏采用原完整10个模型动作；8个generation/WAIT coordinator，加setup1、decision2、cleanup至多4、close1。源码逐计划核真实操作数，不用松上界替代准入。retained storage仍由原durable complete_batch核验；selector可行不保证未来serialization不会失败。

## 3. 条件 NDU 图和已资格核复用

冻结profile为真实binary64 (δ,ρ,λ,β,M,R)=(1,.02,.005,.1,4,1/32)，字节直接回显；无需取原模型近似解析解。βM≤1且(ρ−λ)M>R，原单调域成立。费用是冻结整数ticks/1e10的rate，δ=1。所有实际动作费用和末槽cleanup/close费用先按声明报价精确计算，再交原核。

h(u)=(1+δρ)u+δλ logcosh(u)。每条计划中，前7次备份的后继是点质量，所以方差0。第8次才对尚未揭示的完整未来误差场景作一次联合law备份：
h(U)=EY−βδ(√(1+Var(Y)/δ)−1)+δr。
同一未来不在每个内部计算步骤重复抽样/重复罚风险。若真实失败/中途观测成为目标的一部分，必须另定义其概率和揭示时点；当前功能失败保留原件和unknown效用，未伪造失败概率。

每计划终端最多21原子。10计划的210个terminal不能硬塞进原128宽度；因此固定最多两个比较组，每组≤5计划，terminal宽≤105。每组为9层、最多141状态、40动作、140 outcome，原30s/1e7工作门不变。所有计划都完整比较，分组不删方案。两次原生调用的工作量和原件均保存。

四BIND分别是实际objective、共同冻结模型世代、PRICE_SPEC和本次query/law/完整plan-state map摘要，不使用numerical_only或fixture身份。新codec严格核输入、profile、每状态/动作、最优/策略双区间、终端有理ticks及完整计数。原数学核只保证这个输入有限模型；真实request/owner语义由本源码和资格负责。

## 4. 两个数值误差层次

每个真实binary64 loss提升为精确Fraction；图像均值和配对收益组合也在Fraction中形成。终端效用向下floor到1e−10网格，没有用未知解析U喂solver。每原子误差在[0,1/S)，S=1e10。

单调备份的sup Lipschitz常数C=1/[1+δ(ρ−λ)]<1。8层相同费用下，向下量化的任意固定计划值 U_K 满足 U_K≤U≤U_K+C^8/S≤U_K+1/S。每组ACTION区间包围各完整固定计划U_K；取全部可行计划最大lower，原并列顺序保持，得到模型内损失上界
max_plan upper_K − selected_lower_K + 1/S。
源码用精确Fraction比较已解码F64端点，最终需要≤1e−8。native本身的根/算术区间与终端量化是不同项。没有附加统计/高维条件模型误差界。

这个界只对目录内声明模型成立。value保存true_conditional_model_error_bound=null。不能把有限核间隙、少数prefix一致或错误MSE当作自然最优性的证明。

## 5. 真实收费、一次选择与恢复

PaidDecisionAdapter是实际第三成员，JointForward.register/restore的总成员为controller/image/video/decision。它的四轴quote是0，因为没有神经MAC、neural_calls、HCSN events或新用户Tensor输出；这不是CPU免费。一次controller+decision原子admission消耗两owner操作，所有bank解析、过去特征、建图、native和解释均在此后发生。源码还读取真实inspect_batch并逐成员核epoch/revision/state_digest/status/完整Binding。真实run表列名是objective，没有虚构closed列；活动性由原pending/active进程状态约束。

昂贵工作在generation之前完成，因此共同setup价可在取得实际W以后冻结：
c_setup=[selector_fixed(1e6)+owner(3×1e5)+W]/1e10。
W是最多两个native成功计数总和，不是CPU指令或MAC。宿主读取、分类、建图、验证、文件I/O/归档与native等待墙钟独立报告；固定费用是明确偏好价格，不伪称其等于物理耗时。

所有计划共用已沉没setup费用。严格递增的共同外层h^{-1}(U_generation−c_setup)保留本目录排序；因此不用让求解器“知道自己的最终W”形成自引用。value保留generation区间、setup价和outer h之前的参数区间；full_setup_ndu_value保持null，不能把该参数叫完整U。后续独立完整setup审计不反馈选择、其成本另列。

结果以有界JSON字符串进入原codec，避免Python float/FP64 Tensor类型不兼容。原native输入/输出/receipt及另加VALIDATION保留，不从模型重建。初始原生receipt在数值解析前W=null；追加validation明确真实解析W，不改原件。

plan_once不推进经济generation槽。dispatch_slot逐次使用实际owner余额和已执行prefix核表，再调用原JointForward。阶段之间不再native，不再取过去raw，唯首次initialize有原请求raw。恢复原四成员fence、保留已付计划与旧查询锚点；新动作始终使用恢复后的真实Frontier，绝不用旧u64 revision替代epoch及绑定。原计划不是旧owner ticket。原子commit后进程死亡可按原restore继续；pending/failed或未确认commit禁止自动重跑/退款。

任何plan失败会poison本实例并由原JointForward.fail_batch失败整批。固定费和票的已发生事实保留；native失败总W/U可能unknown，不能填0或免费换baseline。

## 6. 实际基线与已知图像copy

提供4个可执行固定目录基线：no-output WAIT到deadline、image-only、video-only、原full-parallel。每个基线实际使用相应原动作；其无需native的事实不抹去host建表/验证/owner/状态费用。基线的setup价只能含其真实调用和声明基础费，不能强迫它支付NDU未用的solver费用来制造等预算胜利。原输出和新输出须分别保存，质量、费用和效用各报告。

KnownImageCopyAdapter是另绑定的可执行比较器：只从已知frame3的实际灰度请求clone，initialize即产生3136字节并终止，0神经调用但真实CPU验证、两次显式clone、serialization、retained storage及两owner票仍计量。它不读未来，不拿future target-copy充基线。可在video正常四帧计划的slot1执行copy替代图像原readout；slot0不执行图像HCSN初始化。原视频路径保持实际接口。

在相同像素重建目标、可行保存空间及可比较费用下，copy质量0误差且省去原image两个神经动作；这说明本目录排除copy后即使最优，也不是通用图像/多模态输出最优。copy有不同Binding/动作集合，不能宣称它与原十计划优化范围相同。首版保留它作为实际外部参照，不把其零误差掩盖或重新称为语义生成能力。

## 7. 本轮仍待闭合的实际部件

数据代理的capture Registry/collector/scorer正在独立源门，尚无新bank可供本候选真实读取。FrozenSelectorFactory已实现延迟读取：只在两票准入后核train-only原文件身份、canonical摘要与source/参数身份。实际bank和其外部身份仍待生成，不能猜填。完整资格和transport尚未冻结，当前源码中的二进制pin只绑定既有已经成功的stochastic核，不是对本接线已经运行的宣称。

真正条件误差需独立capture校准或可验证世界模型/critic，当前为null；真实共同语义收益、图文/声画配对、可执行连续分数份额、输入自适应观测策略、非凸大模型全局训练仍未闭合。本候选推进的是有实际来源、费用和恢复语义的条件选择器。


## 附：混合点预测/law的误差项

将同一请求的真实图像MSE记为a(x)，a∈[0,1]。对配置(i,k)，写G=c(i,k,a(x))+Z_k，其中Z_k=−Σ_(j≤k)L_V,j/8∈[−k/8,0]，c=−[i a(x)+(1−i)]/2−(4−k)/8。方差对确定平移不变，故用cell图像点ā与配对video经验矩替换后，在同profile/费用下
|U−Û|≤C[(i/2)|a(x)−ā|+|μ_Z−μ̂_Z|+(β/2)|m2_Z−m̂2_Z|]。
这里的两个video矩都取Z_k自身，不能误用含图像随机样本的整G经验二阶矩。证明由Z非正可行矩域的|∂μ F|≤1、|∂m2 F|≤β/2以及h逆C-Lipschitz直接组成；再按真实剩余7个确定备份乘C^7。固定请求a(x)−ā的误差不是已知零，更不因样本mean准确就变成独立校准保证。本候选无此误差的实测统一界。
