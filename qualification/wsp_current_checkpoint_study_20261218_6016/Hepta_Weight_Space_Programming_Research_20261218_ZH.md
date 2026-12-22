# Hepta 权重空间编程研究：当前结果、可编辑性与六模块问题地图

**V74 研究报告。** 用户日历基准为 2026-12-20，America/New_York；远端设备时间按原件保留。本版增加公开ICL补丁的真实T4回放与完整恢复、主线6134的前瞻质量与表示冲突、HCSN v3最新实际拒绝结果，以及带路径概率和资源费用的风险允许动作推导。12月17日新论文及其固定源码审查也已纳入。此前原生组件资格、失败和成本继续保留；报告尚未获得 Pocket4 新模型的生产采用结论。[BASE68]

## 一、目前可以下的结论

研究已经从“能否直接改权重”推进到更明确的问题：**给定表示与机器语义，哪些行为要求能够由同一组权重实现；即便局部目标可精确求解，是否真能提高带风险和费用的任务质量。**

当前最有解释力的结果有八项。

1. **共同 Q147 的一个原线性合同确实不相容。** 新 IPM 返回的 99 行支持经一次精确恢复及独立原字后验，已在原始 O 层得到正 gap，且不使用盒约束。这里不再是“求解器未找到点”或“新增舍入裕量可能过严”。但它仍限定于固定特征、B49、动作比较和旧 margin，不能推广成全部实际浮点 Actor 或全局价值不可改善。[IPM]
2. **Ridge 的代理目标已解得极准，开发质量仍下降。** 同一 A、同一八维支持、同一 λ=1/1024 目标下，直接解的实际存储 gap 约为 3.60928×10^-16，开发正确数却从 1685/2172 降为 1670；Adam200 的目标残差较大，正确数为 1689。优化误差、存储变化、分类质量已分别保留。[RIDGE]
3. **Pocket4 的固定当前 B 无法精确保护一个真实父层响应。** 同一保存 ACT 输入上的两个精确点积非零，结合父/当前 B 的列空间交集为零，构成具体层内拒绝依据。允许联合 rank4 表达类后的同输入兼容性实验已运行，但在预定证据容量门停止，数学状态仍未决。[ACTGUARD] [RANK4]
4. **有限世界存在有价值的抽象策略，不代表它可写入共享权重。** 六个可达恢复点的策略定理在两个固定 law 下成立；现在的 99 行证明进一步定位了把指定动作、旧保护和共同读出同时实现时的冲突。[SIX] [IPM]
5. **原生组件已有多项完整实际资格，完整自主规划器尚未闭合。** 行构造、逆像、投影、区间聚合、参数修改/恢复和研究事务已经有实际证据；从真实模型缺陷出发，自主选择可行编辑并通过完整 NDU、生产 owner 事务的端到端系统仍需继续完成。[H319] [HREAL] [HMTC]
6. **公开 ICL 补丁V2已真实回放并完整恢复。** 同Qwen2.5-0.5B、层14/unit4234、三向量合计2688个声明标量，训练模板test从3/114升至103/114；箭头格式仅从4/114升至10/114。四格式均低于16-shot对照。实际无backward/optimizer，全部参数身份恢复及114条基线重生成通过。V1依赖阶段的OSError27与费用保持独立记录。[ICLV2] [ICLFAIL]
7. **新前瞻64中，受限直接编辑的根收益增量均为零。** 两个READ49直接臂改变了部分状态动作，却没有改变任一根收益；完整MLP训练臂均值为正，但每law仍有25个负根、27个CVaR更差根。没有一种路线据此通过全部质量要求。[MAIN73]
8. **HCSN v3关闭了固定面板的目标可达性，尚未获得有效body编辑。** 四scale全部256例forced轨迹通过，16个回归均有效、32允许坐标均实际修改，但四候选自由运行CE均上升，正确数195降至194，全部拒绝并返回原checkpoint。可达目标、可解回归和实际任务下降是三个不同的门。[HCSNV3]

最新 Pocket4 只读证据还定位了模型之前的输入阻塞：观察到的一个约30分钟完成分段为0条QUOTE、362次SOCKET_CONNECT_FAILED；与此同时resident因HOST_FULL_MEMORY_PSI_PRESSURE停在资源预检，本轮training_data_refresh_performed=false。输入文件持续增长不代表有新行情，权重训练也不能替代真实观察。详见第6.1节与完整诊断。[P4SOURCE72]

这些结果包含局部成功、负结果及未决项。没有证据支持“所有模块已经闭合”“20 小时已完成”或“无需传统训练”。

### 证据分层

| 层次 | 本研究实际核验的对象 | 不自动推出的结论 |
| --- | --- | --- |
| 来源与身份 | 固定提交、原模型字节、输入、law、后端、请求与成本 | 模型质量 |
| 数学可编辑性 | 精确线性合同、秩、零空间、对偶、有限 DAG 推导 | 实际浮点行为或全模型不可行 |
| 存储与执行 | 唯一舍入、完整未编辑字、实际调用与恢复 | 任务收益 |
| 行为与价值 | 全动作、根/非根、两 law、退化索引及固定质量门 | 新分布或全部风险指标 |
| NDU 与采用 | 递归目标、风险、调用/容量/生成/验证费用、事务权限 | 只凭平均收益即可生产采用 |

数值 status、进程 exit code、科学接受状态和模型质量分别记录。exit0 可以表示完整保留了 UNRESOLVED；求解 status0 也不能代替精确后验或实际任务门。[IPM] [RANK4]

## 二、六模块问题地图

状态与隐藏表示是下面六模块的共同输入和耦合条件，不单列为一个已解决模块。Q147、B49、LoRA 和新增单元各自的参数域不能混用；固定 H 的旧门也不能直接用于 body 改变后的模型。

| 模块 | 已有结果 | 当前实质问题 |
| --- | --- | --- |
| First Passage / 首次到达 | 固定 DAG 的根可达闭包、首次编辑曝光概率及增益恒等式；278 状态实际 p=0/G=0 反例 | 把部署初态、真正到达概率、尾部结果和费用连接到编辑目标 |
| Reset | 已区分有限 DAG 与重复事件系统；循环系统需单独的 transience/contraction 条件 | reset 改变路径及后续费用时，完整闭环价值与风险验证 |
| Call / Put / STOP | 原终止分数和 first-legal 条件已核；六点终止常量必要门通过；三处全动作一步门冲突有实际结果 | 允许动作与终止共同分量的可编辑性，不能只盯某个 logit |
| Belief | B49 三段动作结构、固定 law/候选 law 边界及原精确拒绝已建立 | 改 Belief 时同时评估 learned law 与独立 law，不以自报概率替代收益 |
| Continuation Q | 共享读出约束、95 个单坐标族、真实原生区间组件；最新原合同 99 行精确障碍 | 先改变真正冲突的表示或明确的行为条件，再生成可接受共同权重 |
| NDU | 原 FBSDE 语义、收益/风险反例、费用边界与研究事务已核 | 实际 Pocket4 新质量、完整净收益与风险、生产采用及回滚闭合 |

固定同一 hidden row 并共享参数时，各世界的动作要求不是独立标签。合法 mask、first-legal 次序、终止竞争分数和 margin 都参与约束；相同输入在相同这些条件下不能要求互相矛盾的赢家。保护锚点的零空间可以限制编辑，但同一零空间在训练样本外不保证保护。实际 F32/F64、不同 BLAS 和顺序原生读出之间也必须保留机器语义边界。[old] [IPM] [ROWSPACE]


### 固定 main58f88 的端到端研究证据

以下历史增量审查固定到6d52a895bec13a449d6c7e9248b688779bf1ffdc，其196参数比较见第4.4节；后继6134及HCSN路径新版本另列于本节末尾。下面保留固定提交58f88e255e0531691a97c257dce6d74c1e0d5484的实际来源，不是本稿重跑，也不与本线程Q147或Pocket4候选混为同一实验。[MAIN68]

| 已完成的研究 | 具体保存结果 | 仍不能推出什么 |
| --- | --- | --- |
| 固定X85输入别名 | 241世界/105400状态；11934重复类，最优动作集合交空为0；类内V*/合法Q*/gap差异均0 | 仅排除这些已曝光learned/OwnTableLaw数据的精确输入别名冲突；不证明h48或有限读出充分 |
| 同Pocket4父子尾部 | 552行PRICE选项全同，train32双方1正确、ACT40双方20、历史480双方28；子CE略降 | 原事件仍FAILED：1104次尾部后CPU边界、264/552 act2_input超NOOP；不能追认资格或线上质量 |
| PRICE校准语义 | raw train1/32→固定V3校准9/32，prior也9/32；校准512行全class3 | ACT监督来自parent raw正确性；改成最终校准正确性的ACT40效果未测，不能称新收益 |
| 原预算内scorer编辑上界 | 同完整ideal-parent图、固定current ACT：W1固定四行+W3最多1/32，任意四行最多7/32，全768行松弛最多18/32 | 是声明理想允许族的必要正确数上界，不是新准确率或整个实际F32模型不可能性 |
| 新64世界六臂确认 | C相对E6均值为正，但independent有2负根/300负状态；两law各21根CVaR95比E6坏、23根比R3坏；四候选综合门全失败 | 已曝光64不能再称新holdout；C额外构图/DP/策略表也不能算免费同容量编辑 |
| HIA原字/范围基础核 | 权重字17个Core操作、范围43个；375唯一输入，750native+750VM；同Core/ELF，outcome=unchanged | 字节一致是资格，不是性能或模型质量提升；独立验证的模型与调用假设仍须保留 |

X85原审计额外核了395534个合法Q和114134条continuation项，新增DP为0，但并非零算术成本。上界原程序明确采用共同理想父图，不能将当前capture点误差直接当未来统一FP界。新64的robust_A虽然对E6无负根/负状态，32个IID根却全零增益，两law各10根低于R3、11根CVaR95比R3坏。上述结论分别保留其固定law、奖励语义、父中心预算与信息边界。[X85MAIN] [BOUNDSMAIN] [FRESH64MAIN] [H17MAIN]

### main6d52 对下一轮编辑的直接约束

31个提交的比较已分六段覆盖625条唯一路径，相关31份源码/报告固定读取，完整增量审查另附。[MAIN72] 新发现不能全部归因于权重没训练好：

- 原196参数结构为`Q=(0,q1,q2,q3,1−2p,2p−1)`，所以两个终止通道的最大值始终不低于STOP。保持这套结构无法产生严格正margin的STOP；风险终点修订须同时重写一致的Continuation语义，单改终点偏移不够。费用已在X[3]中，缺口是实际float、规范Fraction与规划重建的绑定。
- 原生终点阈值核已核1258输入，共2516次native与2516次VM。阈值来自精确支付效用并向F64边界取整，原生部分作字比较；它不是完整风险Bellman控制器。固定C实际305世界控制器在该head仍属源码准备。
- Pocket4单纯形校准的直接法与梯度法得到相同grid，train32由9提高到13，但已曝光480由193降至115。class0的7参数整行在F64和F32均为0，导致8个真class0样本理想NLL无限。统一正概率底可以消除理想零支持，却保持排序，不能改善这些样本的理想准确率。ACT读取raw PRICE，不能把V3后校准改动直接当作ACT改变。
- HCSN边界通道的新实现有11项资格、108值例与19组十维Jacobian，但输出中仍没有独立vanilla Put合同或Reset动力学。R19依赖补齐后的实际回放依旧156条中12失败、gate=false。解析局部资格和整体回放门分别保留。


### main6134及HCSN后继的实质变化

6d52→6134的40个线性提交已按8段比较覆盖473个唯一变更路径，42份相关源码/原结果共495445字节固定读取。Head196保存量诊断在134211状态中发现6组、13成员的teacher最优集合冲突；development_174的实际损失全部来自Continuation分歧，terminal regret为0、调用数仍为7，不能一概归因为STOP或调用更多。[MAIN73]

新READ49父策略优势守卫在开发域成立，但新64世界中两直接臂根指标全部不变；同批完整4324参数MLP反向传播提高均值同时保留负根与风险退化。十二个事前比较的同时下界均未证明总体平均正增益。相同MSE最优、小规模QP可行和新分布价值改善须分别评价。[MAIN73]

路径限定的后继核查固定到4b6c03b80ab767a9fcb6e31372df0736a8d61284：HCSN v3已实际完成，原6134“尚无成功执行证据”只保留为当时状态。v3四候选forced目标可达但free CE全部上升；回归gain下界均未激活、线性系统条件良好，已有证据不支持继续把问题归因于求解器失败或正增益边界。下一诊断应区分共享系数残差、ridge收缩和forced-to-free变化。[HCSNV3]

本轮随后对保存的16个8维二次型完成精确有理数诊断：去ridge但保留gain约束后的最小残差仍为anchor的77.91%–84.11%；即使取消gain约束，宽松下界仍为73.08%–78.11%。16次LDL和80次线性求解耗自身CPU0.451858秒；另一次独立核验检查保存最优性条件及全部聚合，没有再求解。它定位了保存线性目标的大量剩余误差，不能跨过原浮点累加误差或自由运行语义而声称全模型不可实现。[FLOOR74]

## 三、最新方法：程序复播、重新生成与训练必须分开

| 来源 | 已核到的方法与公开材料 | 对本研究的含义 |
| --- | --- | --- |
| WeightCode，arXiv 2611.25476v2 | 代理编写可重建的参数程序；跨模型程序转移与固定 delta 复制是不同对照；已核作者固定代码提交 | 保留样本、检查器和 retention 费用；不能只引用最终补丁大小作为总预算 |
| Post-Cutoff Tabular，2612.26234v1 | 官方数据、32 条训练支持、保存网络程序及训练基线；同架构比较可实际执行 | 已做固定 River 问题，结果见下一节；标签语义和代码电路须分别解释 |
| ICL WSP，2611.26841v2 | 七个已生成 delta 与回放脚本；固定仓库 82a218c340b4ba32b5f224d552100090cd70a69e | 当前是作者公开补丁 replay，不是新 GPT 编辑代理复现 |
| Self-Upgrading Embodied Agents，2611.31117v2 | 四次夜间运行，一次保留；报告 7.7 小时，包括前向及保留任务验证 | 无 BP 不等于适应免费；尚未在本项目执行具身环境 |
| Theta，2612.25075 | 权重条件 VAE；固定示例通过冻结 decoder 对潜变量运行 Adam | 预训练、解码及潜变量梯度费用都要计入，不能称为完全无梯度 |
| ALTER，2612.16706v1 | 功能空间与矩统计约束可用于低秩编辑 | 实际父 B 已变化，必须采用真实父锚点，不能照搬零父近似 |
| Weight-Space Programming Doesn’t Need Transformers，2611.22055v1 | 已读固定作者源码 c3324efa…；覆盖关联表构建、架构与评分规则 | 稳定编号、非加性汇合、归一化依赖必须纳入语义编辑闭包；本轮为源审读，不是新回放 |
| Weight-Space Programming Needs a Standard Library，2612.22773v1 | 2026-12-14预印本；固定作者代码ca2afba7…；四核心模块与MIT已读，两个有效输入合同已实际复现 | 默认低方差保护不等于严格零空间，最终FP32必须重新验收；工具静态检查不能代替NDU |
| Tool Use and Reasoning are Key…，2612.27474v1 | 2026-12-16预印本；14个开放权重模型，任务工具/forward预算不同，部分128K重试 | 推理、定位、接口与总搜索成本分别比较；论文成绩不是本线程模型实测 |

WeightCode 已审作者代码固定到 Gen-Verse/Weight-Intelligence 的 297c24db4b63c09a78d3552ac5f90865eaf95c9a；代码版本早于论文 v2，数据比例与默认配置差异不能隐藏。论文转移结果不等于本项目独立复现，也不能把聚合 retention 当逐例无退化。Post-Cutoff 的具名/盲名汇总、未经校正 p 值和多重比较校正也必须分开；公开论文中的“post-cutoff”不自动成为我们反复开发后的新留出集。[WCA] [POST]

本轮最新代码审读带来三个可用的算子边界，而非新模型实验。[LATEST]

- 同向 SwiGLU 单元的新增贡献可写为 \(v\,s^2\sigma(\alpha s)/\sigma(\alpha)\)。其标量非负；单个固定 v 只提供一条射线。对保护输入 K 的严格零贡献要求 \(k^\top K=0\)。若覆盖原非零单元，还须减去原贡献，不能把“近静默”直接当零。
- 作者保留的 \(W'=(I+10uu^\top)W\) 是可逆左乘，保持 ker W 与 rank W；它可放大已有方向，却不能区分已经被 W 合并的输入。这不限制一般 \(uv^\top\) 增量。
- Theta tokenizer 会先转 F32 再按参考 dtype 恢复，不能被当作任意 F64 参数的逐字无损通道。其高层 inference_mode 与 notebook 中保留潜变量梯度的 decoder 路径不同。

这些结构提示应进入 planner 的执行前判断：先确认编辑族能表达需求，再付出 forward、求解和验证费用。它们不替代实际 checkpoint 上的质量门。

### 语义条目、参数字和行为变化的范围

最新关联表源码审读发现，词表/概念编号、max/min 汇合、行归一化和目标布局会扩大一条语义编辑的影响。因而本研究将源条目差分、实际参数字差分和逐输入行为变化分别记录。新增 HIA 依赖闭包组件已实际完成412个独立BFS预期用例：同镜像两角色共824次native与824次VM，四路输出全部一致，完整测量与成本原件已保存。它解决给定依赖图上的验证失效传播；图完整性、独立机器级循环证明和全模型质量不由这次功能资格自动推出。[COMPILER72] [DEPENDENCY72]

最新标准库的两例有效输入复现进一步区分软保护和硬保护：二维满秩背景下返回非零更新，最终FP32背景平均漂移约0.49751243；真实零方向例保持背景，但ridge残差仍约0.00497514。两例不是模型质量实验。四模块源审还发现部分工具使用显式梯度/Newton，以及F64诊断与返回FP32之间的语义边界；详细代码身份、原结果与接入要求见专文。[STDLIB72]

12月17日新增HAR和WISP、12月14日WorldEdit的原文及固定代码审查补充了对照边界：HAR从零构造CNN的完整成本含大量缓存token，能耗是估算；WISP允许架构和历史窗口改变，须单列容量；WorldEdit包含梯度步骤，属于混合方法。这些作者结果不能替代Hepta实际质量，详细来源和未复现部分保存在专题记录。[LATEST74]

### 公开 ICL 回放：保留V1失败，V2已完成

本次固定 capital_fable_s2、Qwen2.5-0.5B，层14/unit4234，修改三条长度896的向量；作者提交、模型 commit、MIT 许可及原 16/30/114 切分均已冻结。未直接 import 顶层会加载 SST-2 的 tasks.py。协议包含四种格式、base0/base16shot/edited0、固定编辑 train/dev、WikiText 24×512 窗、恢复原三片和完整参数身份再验；全部真实 forward 与生成 token 必须保存。[ICLPREP]

正常plan通过public T4、600秒、31件artifact合同后，唯一远端submit已返回failed。FAILURE为declared_dependency_install_failed，PIP_STDERR明确记录OSError27: File too large，stdout位于47.7MB的pyarrow22.0.0 cp313 wheel。依赖pip确实运行，不能把模型/数据下载记录为0误解成没有任何网络传输；模型、forward和generation尚未开始。

原31件artifact及2logs均正常收取、missing=0，路由状态COLLECTED，release.phase=released且仅一次release submit。child CPU1.974463秒、outer自身.004377046秒、原wholewall5.417111754秒；pip子进程1.817121秒已包含在child内，不能再次相加。这些失败费用属于公开复现准备，不是模型质量测量。

完整原件50成员、展开460283B；私有归档Hepta_ICL_Capital_Replay_V1_Failure_Complete_20261220.private.zip为132830B，SHA256 d3595ad9db8359220ddbadbf36e1771a10f19de8d6fdaf50c605900b04a988c1，位于根节点已保全的ROG同任务complete_failure_v71目录。此状态来自根节点完整工具/产物收取通知；准备包只绑定源码协议，不能代替失败原件。

只读审计绑定了原实际profile：公开runner把32MiB回传产物上限同时作为子进程RLIMIT_FSIZE，worker和pip继承。这一源码机制与原wheel失败吻合；原事件没有保存getrlimit直接测量。[RUNTIMEFILE]

后继V72正式版本已实际stage/activate，新增`public-ml-600s-work1g-art32m-v1`：工作单文件1GiB、回传产物32MiB、日志8MiB与600秒云预算分别表达，保留旧profile和旧请求。它不是总磁盘配额，也不承诺每个日志写入瞬间被8MiB限制。源码与资格已推hepta-runtime@761a219…；V73又正式发布来源绑定的旧私有staging预留核销接口，45件新源和两个入口完整读回、176件旧源不变，已推05186267…。两条原私有请求的预留已依据独立来源证据正式核销，科学行unknown与旧费用仍保留。[RESOURCE72] [RETIRE73]

独立V2请求的实际plan、T4绑定与资源合同一致；唯一submit后科学完成，31件artifact和2日志全部收取、missing=0，release确认。固定补丁回放的test结果如下，分母均114：[ICLV2]

| 固定格式 | 原模型zero-shot | 原模型16-shot | 编辑后zero-shot |
| --- | ---: | ---: | ---: |
| 原训练模板 | 3 | 110 | 103 |
| qa | 1 | 107 | 82 |
| word_answer | 1 | 109 | 92 |
| arrow | 4 | 109 | 10 |

编辑后train为14/16、dev为27/30；WikiText24窗PPL由17.3425579071变为17.3706150055。以上沿用冻结作者评分。一次不调用模型的逐行独立复核确认：QA编辑主指标82/114中，26项为作者规范化首行完整匹配，另56项由认可别名后接空格或逗号的前缀规则接受；完整生成匹配为8/114。后两项是保存输出的次级描述，没有更换冻结主指标。arrow的严格首行匹配仍为2/114，与原zero-shot相同。完整生成指标还受没有答案停止符、最多生成8 token的流程影响，16-shot可能答对后接着生成下一例。四格式与PPL重现了作者公开标量，但这些任务及补丁此前已经曝光，属于固定重放，不是独立发现或新holdout。[ICLV2]

实际480次root-model forward、54次generate、1528序列，0 backward/optimizer/editor/search、0自动模型或batch重试。worker wall157.0739秒、自身CPU116.0669秒；CPU不含GPU计算。GPU峰allocated约2.647GB、reserved约3.337GB。全部费用包括下载、载入、身份核验、编辑、评分与恢复；作者原44轮搜索的费用独立列示，未被本次重放重新测量。[ICLV2]

finally以保存原字赋回三片，完整参数身份及114行基线生成完全恢复。它证明该固定补丁的执行与回滚，不构成Hepta内部电路已被自动定位修复，也不构成相同总预算下超过传统训练的结论。[ICLV2]

Kaggle最后一次三个账号HTTP_ERROR/ready=false是具体观察，不等于永久不可用。V2成功测量的是作者已发布补丁；新的GPT生成、搜索总预算与新holdout仍须分别完成。

## 四、实际方法比较：求解正确、存储正确、质量改善是三件事

### 4.1 保留既有正负对照

公开 SCAN 程序复播曾把固定支持从 0/2568 提升至 2563/2568，同时原任务保持 996/1000。单独 embedding、单独 output、去偏置、负方向以及随机同支持同范数等消融并不等价；其中随机臂还出现原任务退化。该结果证明一个具体作者公开程序的效果，不能升级为新的 GPT 自主生成成功。[old]

River 的原三臂严格采用同架构：A 为作者保存程序重建，B 从 A 暖启动 Adam200，C 为随机初始化的同架构 Adam200。其实际计算已完成，开发正确数分别为 1685、1570、1529/2172；B/C 训练集均全对。但整次资格为 FAILED_EXIT2：三次未绑定 python312.zip 读取以及未登记输出导致 ending 门失败。模型、曲线、预测和成本仍保全，不能把后来新实验的成功反向写成这次资格成功。[POSTACT]

原零单元编辑提供了另一种清晰对照。第八个二层 ReLU 单元的整行、偏置、输出列为零，在标准 ReLU'(0)=0、零 Adam 状态和 weight_decay=0 下，暖训练不能激活它。独立一次 LP 编辑了允许的21词，其他347词保持；训练从30升为31/32，但开发从1685降到1676/2172，12个改善、21个退化。19个 incoming 字存储后的原 LP reserve 中索引5的一条为负，实际训练分类门却通过；两项继续分别报告。[ZERO] [ZEROV2] [ZEROACT]

随后的正常 Colab 行空间诊断得到训练增广特征32×19的精确列秩19。于是保持全部32个训练预激活时，唯一实数代表就是原 D；该问题已经闭合，不能继续列作“等待最小范数投影”。这次没有新候选、RN32或 forward。它不排除只保护动作、改输出层或改变表示的其他合同。[ROWACT]

原单向负输出 ReLU 家族也有结构上限：两个原训练错误中，一个属于相反类别方向；在该固定实数单向族内训练最多31/32，旧 D 已达到这个上限。月份电路的注释与实际表达式曾单独核对，不能据注释误读来制造新修复。后续 Ridge 改为双方向读出和同一个固定目标，没有回切原 QP/CE 设计。[MONOTONE] [MONTH]

### 4.2 同目标 Ridge / Adam200：实际完成并正常释放

固定 A 的隐藏特征和八个读出差分坐标，冻结 common 分量及死亡列。令 \(t=2y-1\)，预先固定

\[
F(\delta)=\frac{\|\Phi(q_A+\delta)-t\|^2}{64}
+\frac{1}{2\cdot1024}\|\delta\|^2,\qquad
H=\Phi^\top\Phi/32+I/1024.
\]

H 严格正定。直接臂只做一次分数自由精确解及八个正规方程独立核验；Adam 臂从同一零差分、零状态，按固定 lr=.003、β1=.9、β2=.999、ε=10^-8 执行200步解析梯度，不选最佳中间步。双方相同的是问题、起点、支持、正则与存储规则；计算预算、精度和持久化工作量并未匹配。[RIDGE]

| 条件 | 训练正确/32 | 开发正确/2172 | 开发 balanced accuracy |
| --- | ---: | ---: | ---: |
| 原 A | 30 | 1685 | 65.058130% |
| Direct 实际存储 | 30 | 1670 | 62.244400% |
| Adam200 实际存储 | 28 | 1689 | 67.360224% |

以下显示值均直接引用已保存的分子/分母转换记录，没有在本报告重新求值。[RIDGESCALARS]

| 点 | 精确目标的保存显示值 | 与唯一实数最优值的差 |
| --- | ---: | ---: |
| A | 0.8297843396790994 | 0.7030470696600901 |
| Direct 理想解 | 0.1267372700190093 | 0 |
| Direct 存储点 | 0.1267372700190097 | 3.6092814241×10^-16 |
| Adam200 理想迭代点 | 0.3194335737860828 | 0.1926963037670734 |
| Adam200 存储点 | 0.3194335592949874 | 0.1926962892759780 |

四个非最优点均保存独立恒等式
\[
F(\delta)-F(\delta_*)=\tfrac12(\delta-\delta_*)^\top H(\delta-\delta_*).
\]
实际存储的目标必须从两行真实参数差重新形成；理想 δ 不能代替存储点。32次 RN32 及32次独立相邻数/偶数 tie 检查、完整未编辑字、原 H/logits 身份均实际通过。Adam 的存储效应约为 −1.4491095415×10^-8，允许是负数，不能一律称作“舍入损失”。[RIDGE]

全部改善与退化都保留：A→Direct 为65改善/80退化，A→Adam为39/35，Direct→Adam为96/77。Direct 修复训练21但破坏原正确9，24仍错；Adam保留21/24错误并新增17/23错误。低训练损失、训练分类、开发质量三者并不等价。训练质量不作为进入开发评价的筛选门，因此负结果没有被隐藏。[RIDGE]

这项对照排除了“Direct 本次开发回归主要因为该冻结代理目标没有充分求解”的解释；它没有证明梯度普遍更好，也没有证明 ridge、直接编辑或某个正则在新数据上普遍更差。所有2172条都已曝光，两个候选在本次开发评价前封存，并不等于研究设计从未受历史开发结果影响。

### 4.3 费用和传统基线的范围

| 实际工作 | 保存费用/次数 | 计费边界 |
| --- | --- | --- |
| Ridge 精确系统构造与求解 | CPU .016645662秒 | 属于全部整数处理和科学源码总CPU，不重复相加 |
| Ridge Adam200 | CPU .218119481秒；wall 2.859556046秒 | 含403条逐步持久化记录，不能拿它对无 journal 的另一算法作纯内核加速结论 |
| Ridge 整数处理合计 | CPU .083756251秒 | 含求解、存储、目标及 gap |
| Ridge 科学源码至归档 | CPU 1.844536389秒；wall 7.261070139秒 | 六个完整 forward、6612行，另32行尾部资格 |
| Ridge 实际梯度 | 200次；201 score matvec、200 transpose matvec | neural backward=0 不代表没有梯度；每次256标量乘积项不是256个完整 dot |
| River 原三臂 | 400次 BP；496次 Torch forward、118592行；另6次 NumPy评价、13032行 | 原 ending 失败仍计费 |
| 已保存同支持161世界比较 | 直接规划与固定Adam均有完整行为/价值原件 | 后验与精确证明费用单列；不把不同计时边界折成通用加速倍数 |

Ridge 两次控制器调用在 pre-effect 账户检查超时，inspect 当时均为 PLANNED、空 effects/receipts。正常账户检查后，第三次控制器调用推进同一未启动请求，实际科学 submit 仅1次；最终 COLLECTED 并 release。控制器失败和科学实际成本分别保留。[RIDGE] [RIDGECTRL]

传统训练仍是实质基线。既有161/128世界以及固定177的比较已出现直接编辑和训练在根值、非根退化、分布外表现上的不同权衡；Credit-g 等异构任务也有配对结果。这些历史证据不能被新的小读出结果抹去，也不能合并成同目标、同预算、同未见支持的一次总排名。[D161] [D128] [RANKACT] [RA3] [old]

### 4.4 新主线：196 参数直接编辑与同目标 PGD

本轮重新读取固定 main6d52a895 中完整比较报告：保持 E6 解析核心和 W1 不变，对 196 个 F64 读出参数作同一二次目标、同一联合球的直接解与 PGD20/100/500/2000 对照。所有 305 世界均已曝光，七候选全部拒绝，没有生产采用。[HEAD196]

| 对照结果 | 已保存的实际观测 |
| --- | --- |
| direct_joint196 / PGD500 / PGD2000 | 在 134,211 个状态上动作逐字一致，参数和目标值并非逐字相同 |
| 联合编辑，相对 E6 | learned 均值 −0.04396126096，166 负根、210 根 CVaR95 变坏；independent 均值 −0.03477167246，161 负根、209 根风险变坏 |
| belief49 单独编辑 | learned 均值 +0.006822274809，仍有 31 负根、21 根风险变坏 |
| 精确二次目标后验 | 直接解和 PGD2000 均已近最优，PGD2000 的保存目标略低；不能宣称直接解严格更优 |

由动作完全一致可判断：继续把这个固定代理目标优化得更准，不能改变这三个已观测策略的价值排序。这个结果加强了“代理拟合误差不是当前唯一 blocker”的判断；它仍未确定全部损失的因果来源。下一步须检查终止/continuation 的竞争 margin、已保存首次分歧与占用加权损失，以及 NDU 目标本身。[HEAD196]

这是主线保存实验的源审读整合，未在本线程重新执行。PGD 是缓存 Gram 上的末层训练，不是全网 BP；新旧失败、重复应用和未知模型执行价格保持原报告范围。[HEAD196]

## 五、从可取的策略到可实现的共同权重

### 5.1 根闭包结果保留，但不会自动转成参数可行性

在固定177世界、两个共同 law 下，原 R3/E6 完整保存值形成 \(M=\max(V_{R3},V_{E6})\)。以 \(\Delta=V_{E6}-V_{R3}\) 定义一步残差，联合两父正概率可达闭包只含1569个状态；两个 law 的三模式实际标记逐字一致。219个全状态恢复中仅六点可达：[R177] [SIX]

| 世界 | state | E6 → 恢复R3 |
| --- | ---: | --- |
| iid17 | 251 | 1→4 |
| iid26 | 117 | 3→5 |
| iid31 | 20 | 2→1 |
| iid41 | 8 | 1→2 |
| iid55 | 116 | 2→1 |
| iid63 | 30 | 2→1 |

每个对应世界只有一个可达恢复点，后继 E6 值等于包络 M。其相对 E6 优势为 \(\Gamma_{R3}(d)+M(d)-V_{E6}(d)>0\)：11个负 Δ 的情形由父值差给严格性，iid41 learned 情形由保存的严格正 Γ 给出。此前路径相同且到达概率正，故六世界×两 law 均严格优于 E6，其余根保持；只声称不低于两父最大值，不声称每个根严格超过两父最大值。[MATH]

三处闭包外冲突也没有消失。全合法动作26个 Γ 的实际符号表明，iid35/state124 与 iid53/states42、61 不存在满足同一 M 的共同两 law 一步门的动作；各自一侧唯一零动作在另一 law 为负，因此随机混合也不能满足该一步充分门。它只排除这个门，不是全局价值、全部动作规划或表示修复的不可能性证明。[C3]

### 5.2 99 行精确障碍：本次已经关闭的可行性问题

共同 Q147 保持 body、B49 和非Q原字。first-legal 比较中，目标必须严格超过排在它前面的合法竞争动作，对排在它后面的竞争动作允许相等；旧行原 margin 继续保留。半径/外盒中心是原 P196，不是 R3、E6 或单坐标父563a。95个非空单坐标族不能拼成任意共同编辑盒。[Q147ACT] [JOINT]

前序共同 primal LP 的数值 infeasible、单/双行未找到障碍、dual simplex 1000次上限都不足以证明原问题不相容。新 IPM 在相同18545变量、148等式的 D-dual 上返回99个正支持；随后一次精确恢复和独立原字后验得到

\[
\lambda_i>0,\quad \sum_i\lambda_i=1,\quad
\sum_i\lambda_i a_i=0,\quad g_O=\sum_i\lambda_i c_i^O>0.
\]

原 O 行若同时成立，加权相加即得到 \(0\ge g_O>0\)。即使把该支持中的新严格行闭化，矛盾仍在。E/D的正 gap 另行保存，但这里的结论已经属于 **原始 O 合同**；O 仍含旧合同本来的 margin。[IPM]

| 支持来源 | 实际行数 | 必须保留的解释 |
| --- | ---: | --- |
| 原 active 保护 | 62 | 对应92个不同 world-state、31世界，不是62个独立样本 |
| 新闭包保护/恢复比较 | 37 | 33条保留E6、4条六点中的 continuation 恢复 |
| 盒约束 | 0 | 放大或删除本次盒不能解除这99条固定条件的矛盾 |
| 总支持 | 99 | 合并129个不同 world-state、61个已曝光世界 |

四条恢复来自 iid31/41/55/63，另两个终止恢复不在支持中。Q3/action3 完全未出现，action0也未出现；实际独立活动读出只有 Q1/Q2 的98个参数。因此，只改独立 Q3 或只为 Q3 加特征不会改变这组固定矛盾行。共享 body 改变则是另一问题。[IPM]

新增tap还必须保持原分组语义：原62旧行包含92个成员，若新特征在同组成员间不同，不能继续只取canonical成员。应展开全部129个比较，或以λ_i/m_i均分形成明确的必要响应。均值99行上的新列响应非零及rank99结论只属于那个99行平均问题，**不保证展开129行可行**。目前这些新tap只有SOURCE_ONLY合同，没有已计算的实际Cᵀλ或新的可行点。

新的解析结果补齐了这里的组内缺口。令 \(c_{is}\) 为第 i 组中成员 s 的新增列、\(z\) 为新增系数，定义
\[
\gamma(z)=\sum_i\lambda_i\min_{s\in G_i}c_{is}^{\top}z,\qquad
g=\lambda^\top b>0.
\]
在已保存 rank98/正一维左核前提下，且旧 q 无界时，完整129成员子系统可行当且仅当 \(\gamma(z)\ge g\)；保留任意严格组时须 \(\gamma(z)>g\)。单列可用 \(L=\sum\lambda_i\min_s c_{is}\)、\(U=\sum\lambda_i\max_s c_{is}\) 直接判断：无界系数能解除此子系统当且仅当 L>0 或 U<0。平均响应非零仍可能同时满足 L≤0≤U，因此不能代替这个判据。

多列对应 \(K=\sum_i\lambda_i\operatorname{conv}\{c_{is}\}\)。无界新系数可行当且仅当 \(0\notin K\)；预算 \(\|z\|\le\rho\) 的最大最不利响应为 \(\rho\min_{u\in K}\|u\|_*\)。所有单列都失败也不排除多列协同。完整证明已独立复核，仍不构成完整18545行、旧参数盒、机器存储、Actor或NDU的可行性结论；新数值诊断尚待执行。[GROUPED]

主精确迹的增强矩阵秩99及正 λ 还给出该99行子系统的包含最小性；它不是全部18545行的最小行数矛盾，也不意味着删全问题任意一行就可行。独立 verifier 核伴随和 gap，没有重新算一次 rank，不能混称双重独立秩证明。

**此时重复原合同的求解器、邻点或更大盒不再是优先问题。** 应先明确允许改变哪个条件：旧保护 margin、动作目标、表示、B49、机器语义或价值可行域。它不证明完整 F64 Actor、允许另选安全动作的策略、body/架构编辑或整个 NDU 不可改善。


### 5.3 障碍如何指导新编辑，而不是只留下一个“失败”

设在同一99行上引入新响应列 C 和系数 z，要求 \(Aq+Cz\ge c\)。旧 λ 给出必要条件

\[
(C^\top\lambda)^\top z\ge g_O.
\]

因此 \(C^\top\lambda=0\) 的新增方向不能解除此障碍；旧特征线性组合也不会增加需要的行空间。若约束 \(\|z\|\le\rho\)，还必须满足 \(\rho\|C^\top\lambda\|_*\ge g_O\)。这些是来源明确、可在训练前检查的必要条件，不是完整修复的充分条件。[DUALREPAIR]

对本99行支持，rank A=98，左零空间由 λ 张成。新增单列 c 若满足 \(\lambda^\top c\ne0\)，则这个支持的增广行秩可达99，在无界实数域可拟合该支持的任意 RHS；仍未解决其余行、参数预算、F32存储、共享非线性表示或 NDU。放松保护行 r≥0 时也要满足 \(\lambda^\top r\ge g_O\)；若给定正代价权重，才能谈相应放松费用下界，不能事后挑便宜标签删除。

若要把精确线性障碍推广到某个实际 FP 实现，需要覆盖整个候选域的误差界 ε，并证明 \(g_O>\sum_i\lambda_i\epsilon_i\)。当前不能从有限末点后验直接取得这项全域资格。保存 H 的 new-feature 梯度、实际 body 修改以及多世界共享特征也须重新绑定，不能把旧 A 当作不变。

进一步固定正定度量 H 后，新增特征可行方向的最小幅度可写为 g/d，其中 d 是分组响应 Minkowski 集 K 到原点的 H⁻¹ 距离；严格比较需要幅度严格大于该下确界。如果全部新列在同一组内均匀分配下的加权均值为零，则 0∈K，联合使用这些列也保留原正 gap 障碍。完整推导与舍入误差界已保存；本轮尚未计算实际 K、d 或新参数。[RADIUS72]

### 5.4 DS/IPM 的完整成本没有被证明结果抹去

两臂数值数组逐字同题。DS 为 status1/nit1000/x=null，仍是未决；IPM 为 status0/nit42/crossover_nit29。公开 crossover_nit 是 primal/dual pushes，不是29次完整 simplex 迭代，也不能把42+29当作与71次 DS 同成本。[IPM]

IPM一次数值调用 CPU3.239643067秒，精确恢复7.915385011秒，独立原字核验3.443245294秒；child+parent总19.676685957秒。旧 DS 总7.174393206秒，两臂合计26.851079163秒只覆盖这两个方法臂，未含更早 primal、扫描、恢复和全部研究费用。99个pivot、565950次Bareiss更新/整除、1131900个更新乘积以及14553个独立伴随乘积都实际计入。此次没有新候选、RN32、Actor、DP、训练或新 H/B 点积。[IPM]

## 六、Pocket4：真实父保护障碍已定位，新的质量还没有

### 6.1 当前报告采用的真实来源

V71快照的114 completed、2 failed、0 running/admitted及WAITING_FOR_NEW_MATURE_LABELS、新成熟行0继续作为历史证据保留。[P4V71] V72后续只读状态已变为HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE，资源阶段NEW_TRAINING_RESOURCE_PREFLIGHT、唯一拒绝理由HOST_FULL_MEMORY_PSI_PRESSURE，training_data_refresh_performed=false。因此不能称最新状态刚刚重算后仍是零成熟标签。[P4SOURCE72]

source health实际评估为HOLD_NEW_FUSION_WINDOW、0 usable/24 unusable；后续STALE_HOLD_HEARTBEAT只更新发布心跳，不代表新报价。一个有界观察到的已完成分段（不是全目录全局最新证明）持续1,800,006ms，完整回执QUOTE=0、FAILURE=362，全部SOCKET_CONNECT_FAILED。尾部88条失败与END交叉核验，未重放未读取前缀。实际输入的最新权威quote距该设备快照约47.8天；这不是以客户端日期重写的时间差。[P4SOURCE72]

实际trainer、source-health和feed使用不同部署release，必须逐一绑定。reader源码证明失败事件不生成标签、最大anchor age为24小时、旧行不能填缺口；InputWait最多5分钟且输入版本变更失效。固定repo把SOCKET_CONNECT_FAILED定位在原生Unix连接阶段，不能仅凭该码区分不存在、拒绝、权限或超时。后续只读已完整绑定实际launcher、producer与gateway：两端socket路径相同、挂载及网络命名空间相同，但路径不存在、gateway自身Unix表也没有对应监听项。两次检查间gateway PID变化；Type=simple的active状态不代表ready。具体启动至bind/listen的根因及修复仍待完成。没有调用quote、刷新guard、训练或修改权重。[P4SOURCE72]

完整私有证据含118个清单文件及一个manifest，ZIP为343917B、SHA256 `5644e55fecd5bcad4a925121c50136b7eb6165cd46522874596612dc558bd8f7`，已保存至[Library原件](https://chatgpt.com/library?file_id=libfile_fde3_f-6719f8f8057c819195748f646eb1a6b4_8da960a3c0b48191a74898256d846263&account_id=personal)。公开摘要保留可验证结论；设备内部路径、原请求和未决控制器的完整记录在私包中。

当前适配器仍为9988B/SHA 94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0；候选清单219353B/SHA 4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9也与冻结输入一致。六个F32因子共2379参数，BA有效支持3968元素；因子等价缩放会改变坐标范数，不能直接当功能距离。评估累计observed=1005、censored=3431、REJECTED=71，active_prediction_workers=0；最后候选登记为NO_FORWARD_TRIAL、future_observations=0，历史REJECTED不是这一个候选的性能判决。[P4V71] [P4G]

保存训练谱系区分 PRICE32与ACT40、不同优化器重置和冻结层；重复任务数不等于独立模型数。已有历史测量、归一化/校准分支及尾部失败继续留存，不能拿旧快照分数代替当前候选的新 forward。快照无 forward trial、无成熟未来观察、无自动交易/生产采用；这项实际质量缺口仍然存在。

### 6.2 从列空间理论推进到真实 ACT 输入

父和当前 scorer.1 的 B 均秩2，拼接秩4，故在选定四个输出通道的两个列空间交集为{0}。它们同属于实际 RowLoRALinear 的行0–3编辑；ACT2 的64输入列编辑是另一接口。正确输入是 scorer.1 原 LayerNorm 输入，不是随意截取的别层 H。[P4ALTER] [PARENT]

本轮事先固定 capture ordinal32、marker0 的第一个 ACT40 输入 k，没有先扫描找非零点。两条父 A 行与该768维F32输入的精确点积均严格正；所有2304词解码、1536乘法/1536加法及两点积完整原件已保存。于是 \(B_pA_pk\) 是父列空间非零向量，不可能等于当前列空间中的 \(B_cA_{\rm new}k\)。这将原“表达类可能不同”推进成一个真实输入上的精确父层保护排除。[ACTGUARD]

它只否定固定当前 B、同base/同输入下精确再现四通道父实数增量。近似保护、实际两层 F.linear 舍入、GELU后或最终PRICE/ACT输出相同，仍是不同问题。本次没有 forward、矩统计、拟合、候选或历史 rank 重算。parent+child约 .183480605秒，点积内计时只是其中子集。

### 6.3 真实父锚点与扩展表达类

对 \(X\in{\rm col}(B_c)\)，同时拟合当前和父功能、并正则有效矩阵到明确参考 R，令
\[
M=C_n+sC_g+\mu I\succ0,\qquad
F=D_cC_n+sD_pC_g+\mu R.
\]
则唯一有效矩阵解为 \(X_*=P_{B_c}FM^{-1}\)；B不满列秩时 A 因子本身可以不唯一。此处正则的是 X−R，不是因子A−Aref。guard的正交分解给出无法由当前列空间消除的 \((I-P_{B_c})D_p\) 分量；不能在没有实际 Cg 时填入一个误差数值。[PARENT]

已知两个 B 列空间交零且 Bp 单射时，对输入 K 精确父保护等价于 \(A_pK=0\)。固定 ACT 点已不满足该条件；但没有据此宣布所有近似 guard 或部署分布都不可行。

允许 \(\bar B=[B_c\ B_p]\) 的 rank4 扩展会增加容量。\(D_*=D_c(I-P_G)+D_pP_G\) 能在G上保护父、在G正交补保当前，却不一般保当前PRICE输入 N。两者同时兼容仍要求共享输入关系一致，等价于
\[
\ker[N\ G]\subseteq\ker[D_cN\ D_pG].
\]
原始输入与真实父/当前映射缺一不可；换成零父锚点会得到另一问题。[PARENT] [RANK4]

### 6.4 rank4 实际已执行，但没有判定兼容性

唯一 rank4 同输入实验以 UNRESOLVED_RESOURCE_CAP 完整结束：预先冻结的 RELATIONS.jsonl 16MiB门触发。已提交34个ACT独立列和关系，保存第35个目标四向量后停止，尚未进入PRICE列目标/消元阶段。rank_G、rank_N、rank_joint均为null，不能把已认证下界34写成完整rank，也没有不兼容关系见证。[RANK4]

实际做了390144词lift、53760个目标乘加、473620次分数自由更新/整除和947240次乘法；最大9810bit、全部前缀保留。child+parent CPU11.773367256秒，无候选/forward/优化。exit0在此表示未决终态与证据完整，不代表数学通过。后继固定单prime的充分秩判据目前仍属独立 SOURCE_ONLY 设计，不能沿用旧请求延长预算或写成已完成。


### 6.4 同时保护与修复的最小参数修改

新推导合并保护PRICE与恢复ACT的合同：ΔN=0、ΔG=R。令V=(I−P_N)G，若原X=[G,N]满列秩，则V满列秩，唯一最小Frobenius有效编辑为Δ_*=RV†。利用B̄=[B_c,B_p]可取F_*=[A_c;0]+[−A_cG;A_pG]V†。完整证明、固定Σ度量下的解、条件数风险及容量对照已保全。[MINEDIT]

公式尚未用于构造候选。rank-4适配器增加1544参数，从2379到3923，需要显式loader/scale合同与同容量训练对照。固定素数诊断已正常提交一次，但最近同身份inspect仍为RECONCILIATION_REQUIRED、FileNotFoundError；没有可接受的科学终态，不能声称满秩已证明或实际计算调用为零。[MODSTATUS]

## 七、原生权重规划：组件实际覆盖与尚未完成的闭环

### 7.1 全147族的实际结果是一段策略平台

原共同父563a的147个独立 support≤1几何族中，95非空、52空族全部保留。319状态×95族共30305条约束、63162条事件及完整策略结构已经实际求出：95族的充分内域与必要外域均覆盖各自完整几何区间，每族只有1个策略cell，95个319状态动作向量相同，状态切换与同rank原子边界组均为0。[ALL147]

零切换不是忽略 safe→safe 变化；原程序保存完整获胜半线和切换字段，这次半线没有穿过族内域。范围是固定 H、固定终止分数和 literal 顺序RN64语义。它既不是原BLAS全族等价证明，也不是任意共同Q147修改无效，更不代表 NDU 中编辑距离、资源等轴也相同。

实际共享逆加18117次，对同一结构重复尾法的操作数估计为228216次；旧重复尾法没有运行，因此只报告结构节省，不报告CPU加速倍数或所有算法下界。唯一child wait4 CPU4.617605秒，worker计时属于其中；后置字节审查另计。之后原Q56最多四个整数边界关系已独立对账通过，不再列为未执行。[ALL147] [Q56AFTER]

### 7.2 已完成的 HIA 组件接合

| 已实际范围 | 保存结果 | 边界 |
| --- | --- | --- |
| real319 固定行 | 957读出行；45936乘、46893加；974912B frame逐字一致 | Q1..3来自563a；Q0/4/5来自保存E6，不能称整个E6原生复现 |
| inverse-add 链 | 18117条实际threshold匹配；保存后继suffix接合 | 复用冻结来源，不追加旧参考计算 |
| H26投影 | 9093条真实cut/请求逐字对齐 | 不是新增模型评价 |
| 中点/聚合资格 | 24 cut+16 aggregate，23成功/17预定拒绝均符合 | 功能范围与真实输入范围分别保留 |
| 真实cut与95聚合 | 8901 product+192 bias；30305局部与95全局区间一致 | 没有选取新模型候选 |
| M/T/C整数独审 | 9093组保存中间整数关系通过 | 独立原字检验，非新native运行或新subnormal全域覆盖 |
| 依赖闭包 | 412例，824 native+824 VM，独立BFS预期全部相同 | 同镜像功能验证；不自动抽取完整模型依赖图，也无独立循环机器证明 |

real319的前两次前置错误、40例前的导入失败、真实聚合首版的geometry身份混淆均保留。real319三次合计5.527524750 CPU秒；40例资格两次合计3.401802687秒；真实cut/aggregate两次合计6.221654978秒，后置字节审查1.698218366秒另计。M/T/C独审本身1.364135846秒，不能把这些重叠范围相加当作同一程序的速度。[H319] [H40] [HREAL] [HMTC]

旧研究入口还包括完整参数读出、整数筛查、F32 patch、恢复、KKT、有限DAG价值门，以及实际 stdio MCP 的同key对账/拒绝/恢复。它们绑定特定来源和 owner/generation 合同；HIA程序的 adopt/rollback 不自动等于模型生产 incumbent 切换。[old]

新增依赖核实际evaluate wall为6.919537487秒，评估前该context四工具合计0.676896768秒；原生和VM子进程成本另列。全局无context账本前缀无法归因本任务，外部模型/发现成本未知，不作为零成本；同镜像单次重复不能声称稳定加速比。完整原生镜像、Core、测量与成本账本已入Library。[DEPENDENCY72] [DEPENDENCYRAW72]

### 7.3 完整 planner 还需要做什么

完整流程应同时包含：识别真实 checkpoint 的表达类与风险；从实际初态和价值缺陷编译目标；在共享权重下判断可行性；生成一个有完整来源的存储候选；验证实际 Actor、价值、风险、费用；最后由独立事务完成采用或恢复。当前已验证的是其中多个有限组件，部分编排仍由宿主完成，尚不能说原生系统能自主从 Pocket4 质量缺陷生成并部署合格新模型。

规划器应保留三个不同终态：固定表示和目标冲突；实数提议到存储/执行不一致；执行合格但质量或净收益不足。本次Q147、旧舍入候选、Ridge分别提供了可核查实例。将三者统一当“求解不够久”会重复消耗预算。

## 八、NDU：根收益、尾部风险、表示与费用

### 8.1 精确局部修复不保证原根有收益

固定 iid00 的已实现残差策略仅在 B={11,14,17,20}恢复R3；四目标改变、其余593保存状态不变。新增278状态研究完整计算两law的 G、首达概率p、非终止步数Hplus/Hold，共8场、2224标量更新、1216边乘及累加。原根两law均为G=0、p=0、Hplus=Hold；只有9个条件状态保存非零正G，全部278行H相同。[EXPOSURE]

因此，从原固定根出发，两策略在首次进入B前可以同路径耦合且几乎必然不进入B。相同语义定义下的有界路径指标保持；新增实现成本仍可能在每次决策发生，不能乘p=0就消失。若净差写为 \(-E\sum c-K\)，严格下降的准确条件是 \(E\sum c+K>0\)；逐处正费用的推论还需所有相关费用及K非负。当前没有完整NDU profile和实际单价，不能把费用含义冒称已执行NDU拒绝。

### 8.2 按真实递归目标评价

仓库原 NDU_FBSDE_SPEC 中，价值状态P与递归效用U同时参与过程；噪声回归满足 \(Z\Sigma=B\)，仅当 \(\Sigma=\Delta t I\) 才能直接用B/Δt。把一个Q行优化或平均根收益当作完整递归目标，会漏掉状态、Belief、费用、风险和后续控制。[NDUSPEC]

只有在子任务明确冻结定义后，才可采用例如
\[
J(\pi)=E_\mu V_\pi-\lambda_r\mathcal R_\mu(\pi)
-\lambda_t C_{\rm inference}(\pi)-\lambda_s C_{\rm storage}(\pi)
-\{C_{\rm synthesis}+C_{\rm verification}\}/m
\]
这样的专门记账式。系数、复用次数和风险定义须来自合同；已纳入递归状态的费用不能再扣。GPT生成、失败候选、依赖安装、完整验证和数据搬运都不免费。

有限DAG的非负残差经逆拓扑给出价值下界；循环Reset必须另证非负转移/折现核的收敛条件，如谱半径小于1。固定law证明不能直接用于candidate-owned law改变。逐步切换law的辅助残差博弈可给保守下界，不能冒充“未知但固定law”的最优NDU。

### 8.3 已有风险和表示反例约束下一步

保存的368状态案例中，联合控制把independent均值约.23607提高到.47737、失败概率约.35697降到.17631，却把固定费用.05升到.17；两失败概率均大于5%，CVaR95由1.05恶化至1.17。均值增益和尾部风险恶化可以同时成立，混合策略也不能靠线性插值最终回报来代替尾部分布计算。[CVAR]

HCSN48行八维读出则显示另一种限制：原条件数下界超过1.426×10^8，标准化两列后仍超过2.223×10^6。逐点保护下八维单位预算的严格MSE改善上界约3.87084×10^-8，实际修复约1.27837×10^-8；旧存储点超单位盒2^-54的问题已由单字修订明确处理。tiny代理改善没有被称为实际能力或交易收益。[old]

根导向实际比较已出现“根收益零但额外调用为正”的世界：若要求每个根都不退化，统一正额外单价可能没有容许空间。另有修改能提高均值但不能保护所有R3父floor、全部非根或CVaR。下一轮目标应按共同表示、实际访问和硬风险门定义，不能仅把若干局部标签中看似高收益的动作堆成共享训练目标。[RA3] [NDUTHEORY]

### 8.4 直接从根风险目标导出编辑条件

新推导把固定根分布上的均值–CVaR写为固定阈值η的终态hinge效用。基线最优η保持整个轨迹不变时，候选相对基线的效用差等于候选占用分布下的基线优势之和；全候选可达状态优势非负便给出根目标不降低的充分条件。η仅ε最优时损失界为λε；均值与CVaR分别有硬门时，分别控制收益优势和hinge损失优势，不能只优化加权和。[RISKPOLICY72]

证明明确要求所有候选前缀—基线后缀混合策略绝对可积，并用闭包归纳保证覆盖。固定动作分配、合法mask、顺序、特征和仿射竞争差后，可编译为权重比较；正严格裕量、闭凸参数域与正定度量给连续最小编辑，F32仍是另一个离散验收问题。未冻结正裕量时最小值可能不取得，多个可接受动作对应多面体并集也不能直接叫一个凸QP。独立审阅的反例和修正一并保留。[RISKREVIEW72]

### 8.5 随机NDU还要检查Z反馈与时间离散

一般递归NDU可以用保序Bellman算子得到候选优势充分条件；有Reset的无限时域另需相应收缩等条件。研究规格中的随机Euler值更新若用continuation值回归Z，完整导数必须包含Z反馈。标量有限分支下，充分步长条件可写为Δt(Lu+Lz max||Σ⁻¹m||)≤1，且必须绑定坐标、协方差、参数域和单调投影。[NDUMON72]

等概率增量±1、Σ=1、f(u,z)=z、Δt=2给出精确反例：把负增量分支的continuation从0提高到1，根Euler值却从0降到−1/2。它定位了新的数学检查义务，不是对实际checkpoint的失效判决。实际generator/Jacobian、协方差同坐标界及全可达验证尚未齐备，不能据此宣称完整NDU已修复。

### 8.6 实际Q32与Reset固定点的区别

固定6d52源码中的recursive utility是标量、零噪声、有限时域Q32递推。非负折扣、最近偶数舍入与区间裁剪共同保持序关系；其合法折扣范围也使中间i128与最终i64转换不溢出。这个结论可以支撑对应HIA原语移植，不能替代随机Z通道条件。[NDUQ32]

实数收缩不会自动保留为机器收缩：γ=3/4、即时效用0时，Q32 raw值0、1、2都是最近偶数舍入后的固定点，实数映射却仅有0一个固定点。有限路径每步舍入最多q/2，q=2^-32；同系数实数参照的β收缩下，机器残差r给出误差界(r+q/2)/(1−β)。这为未来Reset验收提供明确误差预算，不把现有有限时域原语误报成循环错误。[NDUQ32]


### 8.7 共享表示与可达净增益

新增推导把同参数族下完整分数、mask及tie次序相同的状态合为一类，并对该类所有成员的风险允许动作取交集。确定性基线的零优势动作使交集非空，但任意逐类选择仍可能无法由同一组共享权重实现；teacher最优集合冲突不能直接升级为全部风险允许改进不可能。[ACTION74]

严格根收益还需实际可达性：若全候选可达域的基线效用优势非负，且候选沿一条概率下界p*的路径到达其实际赢家优势至少δ的状态，则根目标增量至少p*δ；近似基线风险阈值及未计入收益的增量资源费用使下界成为p*δ−λε−ΔC。原稿缺少“目标动作必须是候选实际赢家”的前提，独立反例发现后已修正并保留原审阅。该结果尚未被实例化为新的真实p*、δ或checkpoint增益。[ACTION74]

## 九、失败、未决与资源记录继续有效

本版压缩逐轮叙事，但不删除失败或重置成本。完整原件仍按原key保留；后来的独立修订只获得自己的结果。

| 历史/本轮项目 | 保留的实际终态 | 后续成功不能改写什么 |
| --- | --- | --- |
| River A/B/C | 数值路径完成，ending audit与输出登记失败 | 新Ridge资格不追认旧三臂整体通过 |
| unused-unit D | 实际train门通过；一个原LP存储reserve为负；开发质量下降 | 不把分类通过写成全部严格LP margin通过 |
| Q147第一次候选 | 新比较8条、旧后验517条失败 | R4/box通过不能替代行为接受 |
| Q147共同primal | status2/nit855，未返回候选 | 这条数值状态本身不是原合同精确证明 |
| 单/双行扫描、DS | 未发现窄支持；DS到1000次上限且x=null | 保留其未决与费用；新99行结果是独立新证据 |
| Q147 runtime前置/ending错误 | 缺charset来源、proc/self/maps身份规则错误分别保留 | 修复caller和新合同不覆盖旧失败 |
| 原all147云任务 | 科学wrapper未派发有源级证据；归档PUT效果/业务仍未知 | 独立本地成功不表示旧云请求成功或自动授权释放 |
| HIA各组件前置失败 | 覆盖/计数/导入/geometry身份误判保留 | 后续正确版本仅补充自己的资格与总费用 |
| Pocket4 rank4 | 证据容量门，已保存34独立列下界 | 不从资源停止推兼容/不兼容或完整rank |
| Ridge控制路径 | 两次pre-effect auth超时；正常恢复后实际科学submit1 | 两次控制器失败不伪装成功，也不当成三次科学实验 |
| ICL原V1请求 | 单次submit，依赖pip OSError27；模型/数据下载、forward/generation为0；已COLLECTED/released | 原失败与费用保留；新公开大文件合同已正式发布，新模型回放结果独立验收 |
| ICL独立V2 | T4实际完成，31工件+2日志回收、原字恢复和release通过 | 补丁重放不替代新GPT生成；四格式差异和作者搜索费用保留 |
| Q147运行时元数据V73 | 首个image stat门拒绝，0科学输入/求解，结果收取且release确认 | 未产出完整profile，不能填入科学freezer；V74仅增加失败观测字段 |
| Q147元数据V74首次plan | ACCOUNT_OR_REQUEST_BUSY，未形成新job；后续只读观察见另一个存活任务持锁 | 后续快照不反推首次持有者；不删锁、不把lease=0解释成解锁资格 |
| HCSN v3本轮源码恢复 | 原f64修订typecheck通过；先行完整构建60秒超时保留 | 当前root未执行模型，主线run3另有真实结果，不能混同两次身份 |

科学阶段与after-only费用分别记录；ZIP中的重复原件副本不是重复执行。源码准备中的 SOURCE_ONLY 是当时状态，实际结果由独立终态更新，不回写历史。本版新增功能资格和两例数学原语检查单独记账，没有借环境恢复重跑已完成的模型实验。独立新合同不得被用来重投历史效果未知的科学请求。

正常 Colab 已成功完成行空间与Ridge任务并 collect/release，因此“没有可用云场地”不再是这两项的未闭合原因。Kaggle最后一次HTTP_ERROR是具体时间观察，不等于永久不可用或凭据失效。本次ICL属于public T4合同，不能套用private CPU60/1GiB来解释其状态；具体基础设施错误由原收据决定。

## 十、目前真正剩余的五项工作

| 剩余问题 | 已经关闭的部分 | 下一结果必须满足的条件 |
| --- | --- | --- |
| 实际Pocket4新质量 | 父/当前参数谱系；固定ACT父层响应的精确拒绝 | 新候选及实际forward窗口、成熟观察、独立费用与风险；rank4兼容性不能靠旧未决推断 |
| 精确NDU收益与风险 | 固定图根可达性、局部残差、G/p/H、部分CVaR和费用反例 | 真实初态/动态law/全部硬门/调用与容量成本共同定义，不能只汇报均值或代理损失 |
| 完整native自主planner | 多个真实整数/浮点组件、完整区间原件及研究事务 | 真实checkpoint语义→目标→结构选择→存储候选→完整质量→owner采用/恢复的端到端资格 |
| GPT生成式复现 | SCAN/作者网络程序复播；ICL固定补丁T4实跑、四格式和完整恢复 | 重新生成程序的独立合同、外部模型与搜索总预算、所有失败/验证成本；不把delta replay改名为生成 |
| 新holdout与公平强基线 | 多个已曝光支持上的直接法、Adam和同目标比较 | 事前冻结新任务/新数据及模型选择规则；保持同问题比较与不同目标比较的明确区别 |

旧问题不能无限延长：原Q147固定线性合同已经有精确障碍；训练32×19全部预激活等价类已经满秩；固定负方向单ReLU族已达到其训练上限；all147原独立族在固定语义下已是策略平台。后继应明确改变表达类、行为目标或评价分布中的哪一项，而不是在已关闭的问题上继续增加迭代并称为新进展。

## 十一、原件与版本入口

本文引用的Git链接均固定到具体提交；Library链接指向相应保存工件。公开摘要保留源、结果和支持映射，原张量、完整模型、私有输入及账户控制原件仍在私有完整归档。下表列出本版最重要的新增身份，不替代各包内完整manifest。

| 结果 | 精确身份/入口 |
| --- | --- |
| V68原主报告 | 558eaccb 提交下固定主报告路径，完整历史保留在固定提交；本稿为后继研究报告 |
| IPM原合同障碍 | 103bfc5b…提交；完整私有ZIP SHA256 e7f86f94600c27ada047d5b9092ab8a1d26b374e3bd5493b11e8cc5ecbd55795 |
| Ridge最终报告 | 558eaccb…提交；12317B，SHA256 00de344588b84250c1ff65b9b8e20bc18207ba02d182a11100612b3cef0701ba |
| Ridge全部实际科学原件 | 2574914B，SHA256 9f120567182bfa43675866248e9e0735915b1d67e8dda10143597db26a498eff；[完整私有包][RIDGERAW] |
| 固定ACT原RESULT | 4014B，SHA256 35c6be9c54f58868293d3d8c451866411ac5d039bb2cf90f175bfde449aba03a |
| rank4未决报告 | 5383B，SHA256 d7b8a9d92cc4dc51bbde638462328873a3f0bd3035931ec352816ecb61ab79b5 |
| ICL V1/V2 | V1依赖失败保留；V2实际源SHA256 f207f3e11c745738d72d7ea7d60a6148ebacb8b8ac1a83f857f7047ff9f352cd；结果见[ICLV2] |

本版没有重跑已经完成的rank/gap/Hepta模型对照；新增ICL固定补丁复现、有限原生功能资格、标准库合同验证、只读诊断及代数研究分别保留实际身份。主线HCSN结果属于该固定提交的另一次科学执行；新rank4判据和Pocket4质量仍未闭合。


[old]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/25fbc74bac9cf031516336359bb7e9736cfc5378/qualification/wsp_current_checkpoint_study_20261218_6016/Hepta_Weight_Space_Programming_Research_20261218_ZH.md
[HMTC]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/d88c1a2ff3cfe3772d49c4ebe2634851c14064a4/qualification/wsp_hia_cut_mtc_afteronly_20261221_v68_6016/README.md
[D161]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/25fbc74bac9cf031516336359bb7e9736cfc5378/qualification/wsp_bp4_exact_recovery_original_audit_20261218_6016/README_ZH.md
[D128]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/802e5881e451611028f5075e64ad4876c2ab9a87/qualification/wsp_bp4_five_endpoint_fresh128_20261218_6016/results
[R177]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/25fbc74bac9cf031516336359bb7e9736cfc5378/qualification/wsp_research_continuation_20261220_v62_6016/rootreach177_actual/REPORT_ROOTREACH177_ACTUAL_ZH.md
[SIX]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/25fbc74bac9cf031516336359bb7e9736cfc5378/qualification/wsp_research_continuation_20261220_v62_6016/six_root_repairs/SIX_STATE_ROOT_CLOSURE_POLICY_THEOREM_V62_ZH.md
[MATH]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/45792a755664842b17816e0f74b45e7cf871f530/qualification/wsp_research_continuation_20261220_v62_6016/independent_math_addendum/Hepta_Six_State_And_Three_Conflict_Actual_Sign_Addendum_ZH.md
[WCA]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/45792a755664842b17816e0f74b45e7cf871f530/qualification/wsp_research_continuation_20261220_v62_6016/weightcode_pinned_review/Hepta_WeightCode_Paper_And_Pinned_Code_Independent_Review_ZH.md
[POST]: https://arxiv.org/html/2612.26234v1
[P4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0a508e1c493884c2e84ad03e6f317bb3a88ce843/qualification/wsp_research_continuation_20261220_v67_6016/representation_diagnostics/Pocket4_Readonly_Refresh_V67_Public_Summary.json
[P4G]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11ce5c38852a9186db80ffa31c2b8f8c23655600/research/wsp_pocket4_effective_geometry_20261221_0b80/README_ZH.md
[C3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/25fbc74bac9cf031516336359bb7e9736cfc5378/qualification/wsp_research_continuation_20261220_v62_6016/three_conflict_all_legal_actual/REPORT_ZH.md
[H319]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/e96704e0de51df0eaaba0cda6de7935071136dc8/experiments/weight/hia_fixed_rows_real319_byte_composition_source_20261221_v1/actual_v3/ACTUAL_REPORT_ZH.md
[POSTACT]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d07ab11c093e93f689898b181f6562ba9d91ae9/qualification/wsp_research_continuation_20261220_v65_6016/postcutoff_three_arm_actual/Hepta_PostCutoff_River_Three_Arm_Actual_And_Qualification_Failure_ZH.md
[Q147ACT]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d8a6f13b957c22c22551d48fd5240d8ef8048145/qualification/wsp_research_continuation_20261220_v63_6016/q147_single_lp_negative_actual/afteronly/REPORT_Q147_SINGLE_LP_NEGATIVE_ZH.md
[ZERO]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5c63403176439f56c49a4ef8b4aef5c3dc5b449/qualification/wsp_research_continuation_20261220_v64_6016/unused_unit_one_edit/Unused_Unit_Gradient_Lock_And_One_Edit_ZH.md
[ZEROV2]: https://github.com/TrillionniumFoundation/hepta-runtime/tree/d18c6d7547a4a3ee8957b799ecee88a29b1c4df6/experiments/weight/unused_unit_single_edit_source_20261221/v2
[ZEROACT]: https://chatgpt.com/library?file_id=libfile_fde3_f-5ef121884c488191bc9fbff052742b97_8da960a3c0b48191a74898256d846263&account_id=personal
[RA3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f53bcaba29b65087c9fcf2f8fc4faba33a0ffd95/research/wsp_root_aware_three_arm_20261221_0b80/root_aware_edit/README.zh.md
[RANKACT]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d07ab11c093e93f689898b181f6562ba9d91ae9/qualification/wsp_research_continuation_20261220_v65_6016/same_objective_rank_one/Rank_One_Same_Objective_Actual_ZH.md
[H40]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/d6d04c5277e16ae1167211bf3bfe19a3d3addbe5/experiments/weight/hia_midpoint_rank_aggregate_qualification_20261221_v1/retained_elf_v2/ACTUAL_REPORT_ZH.md
[NDUSPEC]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f53bcaba29b65087c9fcf2f8fc4faba33a0ffd95/docs/learning/NDU_FBSDE_SPEC.md
[CVAR]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f53bcaba29b65087c9fcf2f8fc4faba33a0ffd95/research/wsp_risk_control_planning_20261221_0b80/Case_Report_ZH.md
[NDUTHEORY]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d07ab11c093e93f689898b181f6562ba9d91ae9/qualification/wsp_research_continuation_20261220_v63_6016/ndu_and_storage_theory/NDU_Distribution_Action_Gates_And_First_Passage_ZH.md
[JOINT]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5f64fe661b0dc8490dfe785855daa095b97f1c12/qualification/wsp_research_continuation_20261220_v63_6016/q147_joint_robust_lp_negative_actual/afteronly/REPORT_Q147_JOINT_ROBUST_LP_NEGATIVE_ZH.md
[HREAL]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/56654535cd4bac4a1c5ca4f656fe0c3eaaab6202/experiments/weight/hia_real9093_cut95_aggregate_20261221/actual_v2/Hepta_HIA_Real9093_Cut95_Aggregate_Actual_V2_Report_ZH.md
[ROWSPACE]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/27d58661d48647f51869d001218004a905011f75/qualification/wsp_research_continuation_20261220_v66_6016/representation_theory/Training_Rowspace_Weight_Editing_Theory_ZH.md
[MONTH]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/27d58661d48647f51869d001218004a905011f75/qualification/wsp_research_continuation_20261220_v66_6016/representation_theory/WSP_Representation_Claims_And_Month_Domain_ZH.md
[ROWACT]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fe5cf254626f4507fd866a69c1ce07dfdd0b4871/qualification/wsp_research_continuation_20261220_v67_6016/rowspace_colab_actual/Hepta_River_Training_Rowspace_Actual_Full_Rank_ZH.md
[P4ALTER]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/7361a9fbcc6160dcd3a9b629869293dc897dac14/qualification/wsp_alter_pocket4_readonly_v65/Hepta_ALTER_Pocket4_Readonly_Source_Adaptation_ZH.md
[PARENT]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/07d535c95fd6d2b0b267a31542778d31b4300031/qualification/wsp_research_continuation_20261220_v67_6016/lora_parent_anchor_theory
[MONOTONE]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0a508e1c493884c2e84ad03e6f317bb3a88ce843/qualification/wsp_research_continuation_20261220_v67_6016/representation_diagnostics/Full_Rank_And_Monotone_Edit_Quality_Limits_ZH.md
[BASE68]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/558eaccb169cc48523b9f67138a7089a98f41a5d/qualification/wsp_current_checkpoint_study_20261218_6016/Hepta_Weight_Space_Programming_Research_20261218_ZH.md
[IPM]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/103bfc5b0f7f82383b1082645dd55125d22c3202/qualification/wsp_research_continuation_20261220_v70_6016/q147_multirow_ipm_exact_obstruction_actual/afteronly/REPORT_Q147_IPM_EXACT_OBSTRUCTION_ZH.md
[DUALREPAIR]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/103bfc5b0f7f82383b1082645dd55125d22c3202/qualification/wsp_research_continuation_20261220_v70_6016/Dual_Obstruction_Guided_Weight_Space_Repair_ZH.md
[RIDGE]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/558eaccb169cc48523b9f67138a7089a98f41a5d/qualification/wsp_readout_ridge_adam200_actual_20261220_6016/actual/Hepta_Same_Objective_Ridge_Adam200_Actual_Comparison_ZH.md
[RIDGESCALARS]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/558eaccb169cc48523b9f67138a7089a98f41a5d/qualification/wsp_readout_ridge_adam200_actual_20261220_6016/actual/SAVED_RESULT_REVIEW_AND_SCALAR_DISPLAY.public.json
[RIDGECTRL]: https://chatgpt.com/library?file_id=libfile_fde3_f-b956e05f0d4481918486d1c580e06483_8da960a3c0b48191a74898256d846263&account_id=personal
[ACTGUARD]: https://chatgpt.com/library?file_id=libfile_fde3_f-102a626c97788191a574d2ca5e93a14d_8da960a3c0b48191a74898256d846263&account_id=personal
[RANK4]: https://chatgpt.com/library?file_id=libfile_fde3_f-4310843526948191baaf0b3499ea6c26_8da960a3c0b48191a74898256d846263&account_id=personal
[LATEST]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8043fbebc855fec7e8f1c16f7e85d58c3fb09e86/qualification/wsp_research_continuation_20261220_v69_6016/Latest_WSP_Primary_Sources_and_Editability_Derivations_ZH.md
[ICLPREP]: https://chatgpt.com/library?file_id=libfile_fde3_f-076ac6e040d08191ad48fa3560ce8667_8da960a3c0b48191a74898256d846263&account_id=personal
[ALL147]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8043fbebc855fec7e8f1c16f7e85d58c3fb09e86/qualification/wsp_all147_local_observed_20261221_6016/Hepta_All147_Shared_Inverse_Actual_Result_20261221_ZH.md
[Q56AFTER]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8043fbebc855fec7e8f1c16f7e85d58c3fb09e86/qualification/wsp_all147_after_only_q56_actual_20261221_6016
[EXPOSURE]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8043fbebc855fec7e8f1c16f7e85d58c3fb09e86/qualification/wsp_saved278_exposure_actual_20261221_6016/Hepta_Fixed278_Gain_Exposure_Steps_Actual_20261221_ZH.md

[RIDGERAW]: https://chatgpt.com/library?file_id=libfile_fde3_f-cc5bb1b5db188191a31adeb242ea0928_8da960a3c0b48191a74898256d846263&account_id=personal

[MAIN68]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d15e4511fa96727dca02c25ae6cc18b04a4e2931/qualification/wsp_research_continuation_20261220_v68_6016/main58f88_review/Main58f88_Research_Integration_and_Weight_Edit_Directions_ZH.md

[X85MAIN]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/58f88e255e0531691a97c257dce6d74c1e0d5484/research/hepta-wsp-fixed241-representation-alias-audit-20261221-0b80-r1/README.zh.md

[BOUNDSMAIN]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/58f88e255e0531691a97c257dce6d74c1e0d5484/research/hepta-wsp-pocket-any-four-upper-bounds-20261221-0b80-r1/README.zh.md

[FRESH64MAIN]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/58f88e255e0531691a97c257dce6d74c1e0d5484/research/wsp_interval_jointq_confirm64_20261221_0b80/Hepta_Interval_Endpoint_JointQ_Confirm64_20261221_0b80_ZH.md

[H17MAIN]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/58f88e255e0531691a97c257dce6d74c1e0d5484/research/wsp_hia_f64_primitives_20261221_0b80/README.zh.md

[GROUPED]: ../wsp_research_continuation_20261220_v71_6016/Grouped_State_Weight_Edit_Feasibility_ZH.md

[ICLFAIL]: ../wsp_research_continuation_20261220_v71_6016/icl_capital_replay_v1_failed/ACTUAL_FAILURE_SUMMARY.public.json

[RUNTIMEFILE]: ../wsp_research_continuation_20261220_v71_6016/Hepta_Public_Colab_File_Cap_Readonly_Review_V71_ZH.md

[P4V71]: ../wsp_research_continuation_20261220_v71_6016/Pocket4_Readonly_Refresh_V71_Public_Summary.json

[MINEDIT]: ../wsp_research_continuation_20261220_v71_6016/Conditional_Minimum_Weight_Edit_ZH.md

[MODSTATUS]: ../wsp_research_continuation_20261220_v71_6016/MODULAR_NORMAL_SUBMISSION_STATUS.public.json


[COMPILER72]: ../wsp_research_continuation_20261220_v72_6016/Latest_WSP_Compiler_Dependencies_And_REA_ZH.md

[RADIUS72]: ../wsp_research_continuation_20261220_v72_6016/Grouped_Feature_Minimum_Edit_Radius_ZH.md

[HEAD196]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d52a895bec13a449d6c7e9248b688779bf1ffdc/research/wsp_ownc_head196_comparison_20261221_0b80/README.zh.md

[STDLIB72]: ../wsp_research_continuation_20261220_v72_6016/Latest_WSP_Standard_Library_Code_And_Contracts_ZH.md
[DEPENDENCY72]: ../wsp_research_continuation_20261220_v72_6016/native_dependency/public_actual/Native_Dependency_Closure_Actual_ZH.md
[DEPENDENCYRAW72]: https://chatgpt.com/library?file_id=libfile_fde3_f-a17cae8572d48191b6e9a74903269f93_8da960a3c0b48191a74898256d846263&account_id=personal
[RESOURCE72]: https://github.com/TrillionniumFoundation/hepta-runtime/tree/761a219347f2be01f068a245e633f12b8f0ed479/research/wsp_public_ml_resource_contract_20261220_v72_6016
[RETIRE73]: https://github.com/TrillionniumFoundation/hepta-runtime/tree/051862670f437969b2ed974f091d9f24f62b7c3e/research/wsp_private_stage_absence_20261220_v73_6016
[P4SOURCE72]: ../wsp_research_continuation_20261220_v72_6016/pocket4_source/PUBLIC_SOURCE_BLOCKER_SUMMARY_ZH.md
[RISKPOLICY72]: ../wsp_research_continuation_20261220_v72_6016/Risk_Consistent_Policy_Improvement_To_Weight_Constraints_ZH.md
[RISKREVIEW72]: ../wsp_research_continuation_20261220_v72_6016/Risk_Improvement_Independent_Review_ZH.md
[NDUMON72]: ../wsp_research_continuation_20261220_v72_6016/NDU_Bellman_Monotonicity_And_Weight_Edit_Gates_ZH.md
[NDUQ32]: ../wsp_research_continuation_20261220_v72_6016/NDU_Q32_Order_Reset_And_Source_Binding_ZH.md

[MAIN72]: ../wsp_research_continuation_20261220_v72_6016/main_delta_audit/MAIN_DELTA_AUDIT_ZH.md

[MAIN73]: ../wsp_research_continuation_20261220_v72_6016/main_delta_audit_v73/MAIN_DELTA_AUDIT_ZH.md
[LATEST74]: ../wsp_research_continuation_20261220_v72_6016/Latest_WSP_December_17_Control_Cost_And_Protocol_ZH.md
[ACTION74]: ../wsp_research_continuation_20261220_v72_6016/Risk_Admissible_Action_Quotients_And_Reachable_Gain_ZH.md
[HCSNV3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4b6c03b80ab767a9fcb6e31372df0736a8d61284/tools/hcsn/reachable_inverse_20261221/RESULT_REPORT.md
[ICLV2]: ../wsp_research_continuation_20261220_v72_6016/icl_capital_replay_v2/ICL_V2_ACTUAL_REPLAY_AND_SCORING_REVIEW_ZH.md
[FLOOR74]: ../wsp_research_continuation_20261220_v72_6016/hcsn_shared_force_floor_v74/RESULT_REPORT_ZH.md
