# StatefulPhaseMedia：显式持续状态接入自然生成模型

本目录是新的源码候选，尚未导入、执行、测试或训练。它不修改已冻结的自然模型、paired测量、carry检查或DAG检查。目标是让已有自然head和policy真正消费持续物理状态，而不是把F64值暗藏在原F32 tensor的额外属性中。

## 1. 可调用接口和所有权

StatefulPhaseMedia(base, engine)接收原NeuralMedia实例和已经按来源核验的CarryReference实例。它是一个显式接口对象，不注册隐藏参数，不构造新随机权重，不调用原initialized，也不伪装成旧PhaseMedia或旧build_tree可直接接收的类型。

- begin(embedding, mask, body)返回PhaseMediaState。embedding是CPU F32[4,768]，来源可以是已保存的四塔E64向量；这不是重新运行或训练四个大encoder。它执行原base.initial的小stem，再将16坐标升为F64、映射CENTER+SCALE*h，经过4宏步得到完整物理态。
- policy(state)和head(state, mode, innovation)直接调用原F32策略/生成方法。每次读出都由当前F64物理态计算；读出转换不会回写physical。head仍只读16维状态，policy读这16维加公开mask与预算；没有把原embedding作为cross-attention的key/value接入，也不声称保存输入等于具备条件注意力。
- observe(state, action, feedback, body, projection, kind=..., payload=...)接收已经观察到的输出。action只允许0至3；feedback是CPU F64[16]。kind明确区分有原payload字节的serialized_feedback和没有实际序列化声明的differentiable_feedback。
- stop(state)只改变显式终止标记，物理态与剩余预算不推进。
- named_optimizer_tensors(body, projection)列出原stem/head/policy的12块与外置body/projection。它不替调用方构造优化器或执行更新。

PhaseMediaState明确保存CPU F64[1,2,4,2]的全部膜/适应坐标、F32[4]的公开mask、剩余精修次数、停止标记、公开观测事件及已推进的宏步数。事件只含action、公开反馈、反馈语义和可选实际payload；私有创新sign不进入状态或投影。输入context编号、目标标签和评价分数不是该接口的参数。

这是可信API实际产生的Torch状态，不是对手工伪造dataclass的来源认证。frozen dataclass不使Torch底层存储变成只读；调用方不得在活跃计算图上原地修改状态或共享参数，原carry桥的saved-tensor版本检查仍保留。完整四模态输出缓存另由调用方显式管理；后面的两步连接用payload索引缓存展示了这一点。

## 2. 参数、dtype和推进时序

原base仍由调用方持有。原flow1/flow2四块共1968坐标不调用，也不列入新的optimizer清单。原adapter、policy、四个head保持原F32参数对象，合计825155坐标。外置body含U0[4,1]、bias0[4]、U1[4,4]、bias1[4]，全部CPU F64，共28个坐标；U的绝对值界为1，bias为4。

外置PublicProjection包含F64 weight[44]和标量bias，共45坐标；weight界为1、bias界为4。投影使用：

features = [完整F64 readout16, action onehot5, feedback16, 动作后remaining onehot3, mask4]
held = tanh(features @ weight + bias)

前向只检查合法域，不偷偷clamp参数。后续优化器要显式投影，并且在整段forward/backward完成前保持同一组共享参数。所列总坐标是825228，并非每个坐标都可识别或有非零梯度：STOP从不执行phase，因此其action投影坐标恒不用；本两步合同只在动作后remaining=1时继续phase，所以remaining=0和2的投影坐标也恒不用，固定mask还会形成常数列。

初始化只在begin发生。其held input为0，随后每个需要继续生成的动作使用公开投影得到的held input。物理核仍是原按层升序sample-and-hold RK4，dt=.1、substeps=2；通道端点使用原常数延拓，没有新增first-passage/reset或动态边界。

两步输出树沿用原有“只有未来还要生成时才advance”的时序：remaining=2的非STOP动作后，持续推进4个宏步，进入remaining=1。remaining=1的末次精修已产生终端输出，observe只记反馈和remaining=0，phase_advanced=false；不额外计算一个没有后继用途的phase。原始开始4宏步，一条活跃路径最多再推进4宏步。F64物理态从不经F32读出重建。

begin现在使用原scalar carry桥，原PhaseInitial使用vectorized初始核；这是明确的新接口，不宣称两者逐字相同或沿用旧模型的完整运行资格。base头没有已证实的hidden≤1拒绝条件；接口检查实际F32读出与输出的有限性，但不把早期数值范围当成新的全局语义保证。

## 3. 必须显式处理的反馈训练边界

反馈cotangent只表示对传入的16维观测的偏导。如果观测来自原soft_feedback，它的Torch计算图可继续回传到head；如果观测来自真实UTF8/PNG/WAV/AVI解码值，它就是已经观察到的常数，接口不会自动穿过argmax、EOS、PCM或codec。

F64 readout同时进入公开投影，因此旧物理态的总梯度包含直接carry项和“readout→projection→held input→carry”的间接项。真实head/policy则经原生F64→F32 cast连接回物理态。carry的原实际forward trace被custom autograd留在ctx内供离散VJP使用；没有重新构造前向轨迹。这里只有一阶、CPU的混合精度数值AD，不是IEEE舍入函数的经典导数，也不提供二阶、CUDA、vmap/JVP或BP-free训练。

构造器不隐式初始化。显式调用zero_drive_initialization(body24)会保留传入的bias0/U1/bias1三个F64 Tensor对象，另建U0每坐标=1/16、projection weight与bias全零的新叶Tensor。新增叶默认requires_grad=true；原24坐标的开关原样保留。这给出一个确定可用的启动合同：开始及首步held仍为0，理想实数方程的forward与零驱动相同，但非零U0允许首步projection梯度传到物理核。它不保证每个目标的梯度非零，也不承诺不同实现的浮点词相同。begin使用支持完整28坐标的carry接口；它不把非零U0传给会拒绝它的旧VectorizedPhaseBridge。

如果调用方另选U0=0并且projection同时给held=0，U0的输入梯度和projection经U0的梯度都可能为零，形成双零启动的结构停滞。提供28+45个坐标本身并不证明反馈已经有效进入生成器。固定输入paired测量的U0=0及held=0完全不变；这里仅新增初始化函数源码，未调用它。

## 4. 一个真正可接线的有限递归NDU路径

stateful_recursive.py提供两个分离的可调用步骤：

generate_two_step(model, embedding, mask, body, projection)
score_recursive(tree, preference, quality, terminal_utility, prices)

第一步只接观察输入与模型参数，先完成全部9个决策状态、76个原head输出、73个终端缓存、81条动作/创新边和8次反馈carry。原soft_feedback只收到生成raw head，不接目标。终端缓存是四个显式payload索引，创新sign仅是离线枚举路径标签；它不成为actor输入。

第二步才调用私有quality(mode, raw)闭包，计算76个单输出质量，再由terminal_utility(q4, depth)得到73个尚未扣费的终端效用。quality返回[0,1]的F32/F64标量Tensor，连接时显式升F64；terminal_utility返回F64标量。显式FixedPathPrices合同包含initial、transition、四模态emission、stop的非负固定价格与单位/范围说明，连接器按原path扣费一次：initial覆盖stem、初始phase、四个初始head、root actor及codec；transition覆盖已观察反馈、投影、一次持续phase及下个actor；emission覆盖该次精修head和codec；stop覆盖终止开销。深度0/1/2分别需要0/1/1次transition，末次输出没有未来phase。原始utility、charge和net reward都返回保存；中间reward为0、terminal beta为0。

这些价格作为完整路径的终端等价惩罚统一扣除。在一般gamma/beta下，连initial价格也会随经过的后继节点受到递归缩放；这不等于在实际发生时刻扣除running费用。若需要后者，须按每一步的发生时点重新定义中间reward及递归合同，不能沿用本终端累计费用解释。

这些是调用方先固定的研究价格，不是测得MAC或wall-time。没有默认沿用旧10/64、15/64、19/64，也不能将旧MLP费用当成新carry实耗。若调用方有意重用旧数值，必须在合同说明其固定研究价格身份。实际stem/初始phase、每次carry、heads、actor、codec和全树训练开销还需独立计量；本候选未计时、不证明净计算收益。全树枚举执行1次initial与8次continuation、76次head、9次actor，和一条部署路径的资源计价不同。

递归器直接复用已冻结ndu_torch.Layout/value及recursive_ndu后端，不复制CE核。对节点d使用：

V_d = c_d + gamma_d * CE_{kappa_d}(r_edge + beta_edge * V_child).

RecursivePreference明确传入两层c、gamma、kappa及非终端beta；它们是固定native标量，不是自动加入模型优化的Tensor。原后端的有限域、risk-span与overflow拒绝保留。相同生成器参数在各分支被重复使用，Torch会对这些真实共享参数累加cotangent，不会把9个节点变成9套自由策略参数。

## 5. 训练律与实际输出律的差别

实际policy(state)仍返回原F32概率；已有整数consumer可以另外执行原1+largest_remainder(11*p)规则，但需要新的显式state/schema接入，不能把本类型冒称旧审计已通过。

两步递归连接采用明确的连续floor松弛：先将原F32有效policy logits升为F64，计算softmax p，再令pi=1/16+11*p/16，并以log(pi)接入后端。它与整数法则的平均/floor结构对齐，却不执行16格取整，不把连续梯度当成取整梯度，也不声称使用原F32 softmax词逐字定义了同一law。两创新边的概率固定各1/2，没有新增RNG或可训练创新概率。

quality可以选择可微代理，也可以选择已经序列化输出的常数质量；两者有不同的梯度语义。使用原soft_quality并不能证明实际字符串或媒体质量同步改善。这个源码候选没有 optimizer、line search、接受门、训练或新测试调用。

当c0=c1=0、各层gamma=beta=1且kappa一致，只有完整终端reward时，递归可以退化为终端entropic CE。时变kappa或一般缩放不能未经条件就用旧终端指数LP替代。这里实现的是有明确参数和状态的有限递归偏好族，不是一般Duffie–Epstein全域模型或HJB最优性的证据。

单次score_recursive给一个观察输入的值。训练集上的均值、输入混合CE、或加一个固定输入先验根节点，是不同的全局目标，须在后续协议中明确选择；该API不暗中替调用方选目标。

## 6. 后续实际接入必须换新profile

旧公共树把F32 hidden作为转移状态的一部分；新转移还依赖完整F64 physical。两个F32读出相同但F64物理态不同的节点，未来可能不同，不能沿用旧F32键将它们错误合并。完整原输入/公开历史、F64状态、已有四输出缓存和预算应按新的producer与独立reader契约绑定；旧b86/a16/typed-law/posterior的PASS不会自动迁移。

这份实现保留了可训练的原head/policy并真正持续携带物理状态，但没有证明16个坐标或44维到1维投影的信息充分性、非空完成、语义匹配、泛化、共享神经全局最优或HIA对整个模型的覆盖。它也不修改当前正在运行的paired测量与DAG Torch两项检查。下一步只有在源码审阅和独立执行协议固定后才进行连接验证或训练。
