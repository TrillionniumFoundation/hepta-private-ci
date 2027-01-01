# Hepta 去中心化轨迹学习、Neural Circuit 与 PoUW：双仓审计和实际推进

R2 / V18。交付前最后固定观察并完成增量审计的 Hepta main 为 8849d1af11a157f8d8a7fb8965f1df3048d6e9c7（2027-01-01 13:49:22 UTC直接读取主干ref，提交时间为13:47:56Z）；没有把之后未读取的main纳入已审范围。最终集成修复已正常推送为3b2d0c82b5ca7c85303dcf84e29bdf4e368a9795，固定基线仍为c35d156a427628d229815809c625285c86841741。Trillionnium-Chain main为660e56ddb933c9a30740599d86ea932d07dc6f5e。精确截点、审读范围和运行状态以R2/CURRENT_STATUS.json为准。

## 1. 结论

**可以构造这类系统，而且已经有可运行的局部构件；当前证据支持“有条件的去中心化持续学习”，尚不支持“用户越多就必然自发融合全部大模型优势”，也不支持“权重编辑全面替代 BP”。**

本轮已经把同目标 EM、分片统计的 HIA 原生合并、异步采用反例、PoUW 自适应检验及最新主干集成推进到具体证明、源文件和真实运行。当前最有价值的正面结果，是经典无参数梯度 EM 在固定两参数模型中真实改写原 F32 actor 的检查点，并在预先固定的新样本上略优于保存的 BP 臂。原来的直接矩编辑在多个指标上落后于 BP；这些失败保留，不能从“解析算子正确”跳到“全面训练优势”。

工程上应把 Cell 作为有状态、可编辑、可验证的数值单元，把 Circuit 作为具有版本、预算及明确消息语义的组合图，把 Chain 用于任务、采用事实、可用性、授权和结算。用户使用其他 Agent 时产生的授权可见轨迹是输入数据；它们不是教师全部能力的可识别描述，也不是自动可结算的 useful work。

## 2. 双仓最新进度与审计范围

### 2.1 Hepta 全路径重建

本轮依次闭合c35、7026，并继续重建2027-01-01 09:50:26 UTC固定观察到的main650全部路径与对象身份，未把GitHub compare的截断文件表当全仓。

| 对象 | 固定 c35 | 完整 7026 | main650 | b522 | 完整 71deb |
| --- | ---: | ---: | ---: | ---: | ---: |
| 非根条目 | 60,945 | 62,436 | 62,640 | 63,106 | 63,612 |
| blob 路径 | 52,348 | 53,538 | 53,707 | 54,112 | 54,546 |
| tree 路径含根 | 8,598 | 8,899 | 8,934 | 8,995 | 9,067 |
| 唯一 tree 对象 | 7,124 | 7,200 | 7,234 | 7,295 | 7,365 |
| 逻辑 blob 总字节 | 1,250,580,076 | 1,292,231,137 | 1,294,571,039 | 1,309,235,730 | 1,326,521,209 |
| 完整 tree 身份不匹配 | 0 | 0 | 0 | 0 | 0 |

c35 相对 1510 的 blob 变化为 7,384（新增5,609、修改814、删除961）。7026 相对 c35 的完整变化为1,531条路径，其中blob变化1,208（新增1,190、修改18、删除0）；变更分布为codex-rs 14、docs 1、research 1,015、tools 178。99个新tree对象和8,598条既有tree路径重新计算身份；无truncation或未展开tree。

完整清单、重建程序、原API、8899项tree核验、差异及metadata程序的一次路径错误和修正终态已保存于 Hepta_C35_to_7026_Complete_Metadata_20270101.zip；metadata重建不是科学运行。以上是完整路径和对象身份审计，不是对12.9亿字节逐行进行语义证明。后继c163及main650另按完整增量审查：7026→650为235条全部路径变化、186个blob变化（169新增、17修改、0删除），49个新tree及最终8934条tree路径全部重建一致。186份后像2736791B、17份前像和五个变更压缩包的全部成员均已取回核验；7026→650增量没有改动codex-rs。前一段c35→7026的14份Rust变化均属于hepta-neuron的PhaseBelief owner/clone/journal/recovery相关实现；其内容审读与c35集成资格分开记录。见[7026完整清单回执](R2/V18/audit/LATEST_7026_COMPLETE_METADATA_RECEIPT.json)。

根代理另外全文读了 26 份 Cell role 源文件/清单/测试，三个 Circuit 实现文件，以及当前关键集成接缝。17 份研究文档完整取得；已区分全文审阅、局部章节审阅和仅保全。仓内“199 模块审计”文档绑定历史 7ef 基线；作者的阅读计数不能充当本次根代理已逐行阅读 199 模块的证据。详见 [c35 源码审计](R2/V17/audit/C35_SOURCE_AUDIT_ZH.md)。

最后一次固定增量650→b522包含71个提交。compare只返回300个文件；完整重建实际得到517条路径变化、432个blob变化（405新增、27修改、0删除），其中codex-rs恰为17（7新增、10修改），全仓24个.rs变化为codex14份及research10份（codex另含BUILD与两份JSON）。旧8934条tree路径及86个新tree对象全部重新计算身份，最终无缺失、重复或摘要不一致。新/改blob元数据合计15273435B；源码内容与语义审读范围另列，不能把完整对象清单等同于全文语义证明。完整元数据见[固定b522回执](R2/V18/audit/MAINB522_COMPLETE_METADATA_RECEIPT.json)；根已取回17份codex后像及10份修改前像并逐字核Git身份，见[完整源码原件](R2/V18/audit/MAINB522_CODEX_COMPLETE_SOURCES.json)。

### 2.2 Cell、Circuit 与原生执行

| 子系统 | 已有实现 | 尚不能推出 |
| --- | --- | --- |
| Cell roles | 11 个 role 的轻量 owner 适配、真实学习状态字节、Decision Q32 绑定、拒绝额外权限 | 11 个独立 foundation 模型，或天然分化成功 |
| Circuit V2 | SQLite 持久化、lease/CAS、恢复及 UNKNOWN；同轮 DAG、延迟边与循环；实际模型路由 | 并行 MoE、多运营商网络、自发最优组织 |
| 数值可塑性 | 固定读出、矩反演、特定 EM、确定编码与检查点读写 | 任意 encoder、任意非凸目标均可解析训练 |
| Agentd 组合 | provider、Memory/Prompt/NDU owner、当前性检查、真实评分输入、durable admission | 任意轨迹已贯通学习、采用、消费和付费 |
| HIA | 固定 Core、VM 与机器码内核、借用 ABI 和拒绝路径 | 全框架 HIA 重写完成，或语言提供任务收益 |

Circuit V2 当前有界、顺序推进单个后继：256 节点、1024 边、64 端口、1024 轮、65536 激活等边界。预算耗尽保证拒绝或停止资源消耗，不等于数学收敛或任务成功。不同 owner ID 不能单独证明独立运营商。

最新7026的14份Rust变化已由子代理全文审读，保留7个c35前像，共21份原件253857B；root逐件核对身份，并全文读phase_belief_cell、phase_belief_clone和cell_journal_phase_clone三个生产文件31688B。新增的是双传感器、四相Erlang-2后验owner与真实journal/witness恢复，17个F32参数、完整四项F64后验、整数时钟和只读forecast。

双子shadow clone必须从live writable owner的当前witnessed checkpoint准备；恰好两个同agent/run/principal目标，generation加1，但numeric/model/runtime/clock不变，保留父后验、sequence和观测时间。它不切断父owner、不产生新观测、也不授权权重发布。复制后验不能计为两份独立训练数据。

新Rust的sum tolerance仍为1e−12，属于不同算法/模块；没有公开Checkpoint注入入口，不能把假设可构造的超质量状态写成已复现外部漏洞，也不能借用另一Python/native的64eps修复资格。保存的503/506上游门有自己的源码和格式后边界，不计作本轮最新main的新执行。完整范围见[7026源码审阅](R2/V18/audit/PHASE_BELIEF_7026_REVIEW_ZH.md)和[21原件](R2/V18/audit/PHASE_BELIEF_7026_COMPLETE_SOURCES.json)。


### 2.2.1 main650的最新研究增量

最新186变更包含Cell研究39份、HCSN研究19份、PFT研究49份、Gamma工具4份、R19工具74份及一个新workflow。根全文读13份关键文档/源码、完整审两个物理时钟文件的修改hunk；独立代理另审PFT与Cell/Gamma/HIA分支。完整取得内容与对象核验不等于每个blob均已完成语义证明。

新增的单事件rate_edit在已知物理律、固定初态、计数支持{0,1}及内部目标m下直接提出κ=λ[log p−log s+log(1−m)−log m]，不用迭代；仍是owner_committed=false的局部研究提案。仓内原21案/753检查与本次原件读取分开，公开118成员包中的两份元数据是事后公开版本，不能冒充原执行冻结输入。

R19的两个物理释放边界修复用已存F64数的Fraction精确差分类，避免舍入制造虚假reset原子；保留后续F64时间近似。已保存的299/341有限检查不自动覆盖旧全域资格，resolved-tiny窗口仍有明确20%近似差的结构性边界。

Gamma CLI v2新增严格九bool门与来源/进程退出合同；13子进程工程控制没有重执行原6708数值比较，默认正向科学加载路径仍待实际资格。Gaussian HIA pairwise R1是完整16函数源码候选及静态预算，正式compiler/VM/native计数仍0；它不能借原标量/计数内核的运行成绩。

新Phase跨进程workflow的实际run53121079421/job164496271149已于09:53:17 UTC成功。原110927B artifact和42件634115B内容全部读回；定向1 passed/507 skipped，完整crate507 passed/1 skipped，随后fix/fmt exit0。两次同一合成case各有不同producer/consumer PID，before/after、4份replay及后继sequence=4逐项一致。固定d10与650生产codex-rs树相同，覆盖正常退出后同平台、同二进制的跨进程恢复；最终格式化fixture由15447B到17748B且final_bytes_tested=false，未重测。该资格不自动覆盖crash、跨权重迁移或Agentd采用。见[最新原CI与Cell独审](R2/V18/audit/MAIN650_HEPTA_INDEPENDENT_REVIEW_ZH.md)。

PFT本次49件344593B已独立全文审阅，确定性单事件的盐跃矩阵、参数跳变、运行/junction成本与反向伴随符号一致。原有理控制18组174/174通过；实际Phase4桥接7条hybrid、16次DOP853、3384次flow，16维前向/反向最大差8.193445921733655e-13，3个冻结有限差分方向约1.84e-10、2.42e-10、1.06e-9。完整子进程wall22.7551秒、CPU19.9291秒，外层完整生命周期仍null。这补齐事件敏感度接口，仍用Dual与伴随，没有优化迭代、实际权重更新或同精度BP成本对照。guard恰为零来自z0坐标终点，不是轨迹/事件时间误差为零。见[49件独立审阅](R2/V18/audit/MAIN650_PFT_INDEPENDENT_REVIEW_ZH.md)。

跨参数分化合同明确：追溯改模须有足够历史重放或可证明的充分统计量运输；复制父p4和更换generation不自动成立。

见[main650完整增量审阅](R2/V18/audit/MAIN650_ROOT_LATEST_REVIEW_ZH.md)及[完整清单与原件回执](R2/V18/audit/LATEST650_COMPLETE_METADATA_RECEIPT.json)。这些主干新增结果与本轮下节的新执行分别记账。

### 2.2.2 b522：真实预测目标分化与最新资格

这段并发主干增量不是本轮重新运行或重新认领的实验。根全文审阅新forecast生产接口、严格clone兼容检查的关键段、目标绑定修复、四项新测试与相关生产差分，并从固定b522读取原122成员归档；13份tested/final源码逐字核对，最终13份与主干一致，原权威job、完整日志、JUnit和实际u64数值另行复核。

最新forecast genesis保留同一个17 F32过滤模型和完整四相后验，让两个子Cell分别预测H=0及H=1.6秒。原strict clone仍拒绝这种目标更改；新接口只在私有验证投影中消去读出差异，真实子代的header/checkpoint/receipt重新绑定实际target、horizon和canonical objective，投影不进入推理或提交。普通CJ03、原owner/witness及scope/fence边界延续。

| 原运行读出 | 当前预测 | 1.6秒预测 |
| --- | ---: | ---: |
| positive Q24 | 16037362 | 7957834 |
| negative Q24 | 739854 | 8819382 |
| 普通owner选择 | a | b |

两子代posterior位、时刻9223372036854775826和sequence=2相同；同H但不同标签对照的数值与选择相同。每条trace包含一次同tick额外只读kernel复算，不冒称零额外数值成本。新增F32权重为0，这是有实际行为作用的读出分化。

原V1因assert_eq宏歧义exit101、0测试；V2固定475bae8f加候选，定向4通过/509过滤，包512通过/1默认跳过，0retry。四个新case各执行两次，不是八个独立设计。原fix/fmt均exit0，fmt改变4文件，测试与格式后身份分开；根仅检查原件、没有重跑项目。新forecast恢复本身是同进程drop/reopen，不能借包内两套旧Phase进程测试称新格式已有跨进程资格。见[原报告](R2/V18/audit/MAINB522_PHASE_FORECAST_ORIGINAL_README_ZH.md)、[根原件核验](R2/V18/audit/MAINB522_PHASE_FORECAST_ROOT_ORIGINAL_REVIEW.json)。

角色资格Harness还补齐objective与evaluation-profile精确绑定，并在每次owner操作前重新校验可变公共配置。父代仍可写，新目标校准、真实收益、异过滤权重迁移、采用、父fence/cutover和foundation/RSI闭环仍开放。源码另显示Phase测试用第二路径句柄读取live owner文件，注册没有Unix限定，而底层锁明确记录Windows排斥；这是一项待验证/修复的Windows平台义务，不能把Linux512通过推广，也不能冒称已经观察到b522 Windows失败。见[静态来源](R2/V18/audit/MAINB522_PHASE_WINDOWS_STATIC_OBSERVATION.json)。该义务与旧b38实际六项Agentd Os33失败分开记账。进一步固定八份源后确认，journal_bytes(&mut CellOwnerJournalV1)与FileAnchorWitnessStore::snapshot_bytes(&mut self)均已存在，可以直接复用owner持有的原句柄并恢复cursor。父Phase测试另有两处同类live路径读取。此处只完成接口映射，尚无源码修改或Windows运行；顺序读取两份文件也不等同跨文件原子快照。见[同句柄映射](R2/V18/audit/MAIN_B522_SAME_HANDLE_MAPPING.json)。


### 2.2.3 b522：事件合流、异构组织、控制与 Gaussian/Gamma

最新432份后像与27份前像共459件、15882179B已完整取回并核对长度、Git和SHA256；全部原件归档另存Library。独立代理进一步全文审阅44件关键理论、源与执行说明，共260960B。根已全文读其最终报告并逐项核13件审阅原件；这里的数值成绩属于并发主干原运行，不计本轮新增执行。见[完整语义审阅](R2/V18/audit/MAINB522_KEY_RESEARCH_INDEPENDENT_REVIEW_ZH.md)及[13件原件](R2/V18/audit/MAINB522_KEY_RESEARCH_INDEPENDENT_COMPLETE.json)。

事件合流在固定先验、转移/动作历史与真实条件观测模型下成立：按不可变observation origin去重，相同key的冲突载荷拒绝，clone不创造新信息，同一最终事件集合canonical replay得到同一后验。但不同到达顺序下已经发出的动作可以不同，末端posterior也不能一般地补出晚到证据所需的历史。最新原反例中，1微秒正时间更新使TV从1/8增至约0.1999996133；所以不能从“都是Bayesian Cell”推出逐边TV收缩。Hilbert距离的条件结果、正转移与固定量化实现仍须分别核定。

合流HIA小核已有作者408个固定案例、同artifact的baseline/candidate各调用一次，共816 native calls，输出相同；它检验的是限定整数域中的TV不等式，不能把两次同程序的时间差称作权重编辑加速。五内核mixed候选确有Sparse、Temporal、TemporalV2、Program、PhaseBelief类型化委派和变体不符拒绝，但仍是source-only，编译/Clippy/crate tests未完成。五内核、七功能族、十一角色属于不同分类。

| 最新研究 | 已保存的实际结果 | 当前资格边界 |
| --- | --- | --- |
| R19旧common-core四面板 | 56989条检查记录，285 entered calls；446成员原包身份全核 | 固定旧4bdada…/a3d967…两源，不转给当前核心 |
| R19精确物理时长 | 当前8cb114…/241a63…两源与原包一致；16配置、820检查，34 entered/30 returned/4指定拒绝 | 参考至多两层；不是任意层数/参数误差界 |
| Gaussian R2编译 | assemble6、verifier12、emit2、compile1原门通过 | 此compiler-only阶段VM/native均0 |
| Gaussian R2后继数值 | 原回执793 native与23 VM；完整29,269,170B原ZIP现已恢复 | 2395成员CRC/长度/SHA及23输入+2370输出+2清单闭合；owner/adopt/training仍0 |
| Gamma strict default | 原确定性面板重放208records、12 NPY逐字一致、9gates、6708 Fraction坐标比较 | 同源重放；无新增随机数据、HIA/native或owner采用 |
| Gamma adaptive NDU | 可预见动作、合法观测模型、有限控制与误差传播的条件推导 | 实际adaptive policy/在线编辑/owner仍未验收 |

Gaussian完整原包的保管缺口已于12:28:26 UTC关闭：447块固定同一ROG file version，整包SHA与b522原记录一致；根再次从磁盘流式读完2395成员及37,313,629逻辑字节。原145块部分包的9,502,720B逐段等于完整包对应区间，最终交付采用完整包，旧部分Library和八次历史读取错误保留。恢复没有导入程序，也没有重跑科学门；756标量、780状态、12派生比较及54.309秒仍是作者原执行记录。见[恢复原件](R2/V18/custody/GAUSSIAN_R2_COMPLETE_RECOVERY.json)及[完整补充审阅](R2/V18/audit/GAUSSIAN_R2_COMPLETE_RECOVERY_ADDENDUM_ZH.md)。

R19新修复保留精确物理时长，在每层先算E−n·h−z再转换一次binary64，修复严格正窗口被提前舍入吞掉的问题。原缺陷复现的35个流程检查通过，同时85个保存数值差中69个超新门限；这个旧PASS不能解释成旧核心数值正确。新820门的最大规定尺度误差约1.0648e−15，不是绝对误差；最坏age density绝对差约4.63。旧四面板、HIA、Rust与业务owner资格均不自动继承。

已知模型下的计数势、配分函数与Doob控制有完整条件推导；一般部分观测问题仍受可见信息与可实施控制约束。隐藏环境参数的全混合Gibbs倾斜可能改变参数先验或依赖不可见模式；该反例针对不合法的策略捷径，不是“所有直接权重编辑不可能”的证明。

新HIA renderer只完成context worker后即因客户端读取null结构结果失败，新增candidate/VM/native/adopt均0；thin caller完成四次材料加载，在首个adapter forward前被未声明模块变化拒绝，owner transaction0。失败费用和未知任务都保留。b522 Codespell ledger又引用旧12620B输入身份；实际旧scan用的是多一个末尾LF的12621B副本，原addendum保留，不能写成逐字同源；该LF未改变第147行或该URL诊断。

### 2.2.4 71deb：五内核进入主干与最终固定增量

这次直接读取主干ref固定到71deb，准确提交关系是相对b522 ahead61、behind0。完整差异为540条路径、446个blob（434新增、12修改、0删除）；旧8995条tree路径和93个新tree对象全部重新计算一致。8个codex变化均为Rust，其中3个新增；HIA两份，其余为proposals、qualification、research和tools。MODULE、两份依赖锁、workspace清单、CI和scripts均未在这段变化。原compare只返回300文件，未当成完整枚举。见[完整目录回执](R2/V18/audit/MAIN71DEB_COMPLETE_METADATA_RECEIPT.json)。

446份后像及12份前像已完整取得；488成员原包14,278,276B保存Library。根逐项核验487个载荷成员的长度和SHA256，以及458份源码图像的Git身份，无缺失或额外成员。完整清单、字节保管和语义审阅仍分别记账，见[原包回读](R2/V18/custody/MAIN71DEB_COMPLETE_DELTA_ROOT_CUSTODY.json)。

根全文审读10131B的cell_mixed.rs及相对b522的完整差分：主干现在实际加入Program和PhaseBelief，形成Sparse、Temporal、TemporalV2、Program、PhaseBelief五种类型化kernel。into_mixed保留原cell/bundle/state-schema、runtime、候选、输入上限、队列时限与resident预算；不同checkpoint变体立即拒绝，仍由原绑定分区表恢复内存分派类型。digest、sequence与wire字节计数继续委托实际状态，分区内不能随意切换kernel。这是异构Cell的实际代码接入，未由这一源码阅读推出新的训练、动态拓扑优化或端到端结算资格；该增量中的真实原门另按其源码身份审读。

期间曾把PR8911显示的base SHA dbe48误当新的main；独立compare明确它是b522之前3039个提交的祖先。已经纠正，没有据此修改主干或借用其旧锁。实际主干由直接ref读取确认，Chain仍660e56d。相关原API和纠正均保留于[旧PR基线纠正](R2/V18/audit/PR_BASE_ANCESTOR_OBSERVATION_CORRECTION.json)及[真实主干ref](R2/V18/audit/DIRECT_MAIN_REFS_1305.json)。

### 2.2.5 71deb：实际资格、研究边界与原件恢复

这段增量已另行完成独立语义审阅，根取得完整审阅及25份嵌入原件，逐份核验2,130,636B载荷，并全文读审阅与关键生产差分。Mixed R6的原门为516 passed、0 failed、另1 ignored；其中六项是新增方法，原测试墙时50.981852708秒、外层53.997293583秒，scoped Clippy与fmt成功。八份后像与实际资格源码相同；27份外部fixture及八项依赖/配置身份亦核齐。原R3编译失败、R4的509 passed/1 failed/1 ignored及R5的510 passed/1 ignored均保留。这支持五类kernel的类型化混合和指定恢复路径，不能推成学习效果、跨平台全部通过或动态组织已经实现。新Phase混合恢复测试仍有第二句柄读取live owner文件的静态平台风险，当前没有据此声称新Windows失败。见[71deb独立审阅](R2/V18/audit/MAIN71DEB_INDEPENDENT_REVIEW_ZH.md)。

主干Phase HIA实际完整构建新增到190模块、两个平台；V2将五个四返回值helper降低为17个至多单返回函数，算术保持。完整attempt01失败、独立B3成功和完整attempt02成功分别保留；后者builder墙时24.098386701秒、gate墙时26.545862683秒。此构建中的Phase数值入口、Rust安全桥和owner调用计数均为0，不能把编译成功记成这些运行成功。PR8937固定b38仍是189模块，两套身份及资格严格分开。

Gaussian binary R2的实际设计为12条长度64的结构化轨迹：三个先验、常量/交替观测及两种极性。两算法各768步，共1536次forward、12次next-predict、1524次数值参考比较、48项拒绝和1560个状态帧；不是1536个独立自然任务。科学程序墙时8.244833270秒、CPU6.449431453秒，外层墙时8.691080秒另列。它没有新增随机任务、参数训练、native或owner调用，亦不能与旧450项codec检查或793 native/23 VM的旧包混为一组新资格。

Gamma history95仍是源码候选；Active455普通门实际六项全部通过，三个测试SQLite不等于生产owner/model。另一个bank连续性诊断实际5/6失败，原因是JSON往返后的tuple/list身份差异，尚无修复验证。Serial2实际终态timeout124、stdout/stderr为空；没有证据确定VM/native调用次数，不能将计划中的24+24写成实际，也不能写成0。旧compose Work=20,470,936和四次model load/edit preparation继续计成本；forward=0不代表零开销。

新理论的有效边界同样已逐项审阅：C4快速极限是快坐标均匀分布与传播后的慢边缘的乘积；连续Gaussian参数先验与离散求积在参数空间的总变差距离仍为1，有限未来可观测律的逼近不能换成无限历史或参数全分布收敛；proper-score改善可以伴随阈值决策效用下降；递归收益需要新鲜独立评价块、所有候选预算及实际成本。残差Itô比较需覆盖全部可达域、可积性和事件顺序；共享KL预算不得每步重置。负效用等待在折现下可能数值提高NDU而没有新增信息，最优值还可能只是未取得的上确界。

原审阅中三份缺失归档随后全部从既有Library原版本恢复：Mixed R6原包1,964,710B、Gaussian CLOSED_RAW原包24,692,655B、固定c34 Full82原科学包2,222,340B。根已对三个选中原包及恢复附录完整读取成员，核对SHA和ZIP CRC/归档内容长度；科学字节未改，也没有重跑实验。Mixed原JUnit的516行无failure/error/skipped，另1 ignored仍保留在原命令摘要；原before/after的11,879来源路径逐字相同。Gaussian内层23,692,889B的STATES.f64b完整取得。c34的99份candidate inputs、四份外层合同及82方法恢复为原执行身份，不能转为当前71deb全仓复现。见[恢复附录](R2/V18/audit/MAIN71DEB_MISSING_ORIGINALS_ADDENDUM_ZH.md)、[九份完整保管原件](R2/V18/actual/MAIN71DEB_MISSING_ORIGINALS_COMPLETE.json)及[根逐件回读](R2/V18/custody/MAIN71DEB_MISSING_ORIGINALS_ROOT_READBACK.json)。

### 2.2.6 最终8849：显式HIA后端、联合状态与控制参考

交付前再固定的8849相对71deb为ahead15、behind0。完整树重建得到54,637个blob路径、9,087个含根tree路径、7,384个唯一tree、1,328,500,435B逻辑blob大小。旧9,067条tree路径与34个新tree对象均重算一致；最终138个全部路径变动，其中104个blob为91新增、13修改、0删除。18个codex-rs生产/配置路径含13个Rust文件，另有86个research路径。compare的104条只作事后交叉核对，未作为枚举来源。全部104后像及13前像2,624,888B已完整取得；根对157成员原包、156个manifest载荷和117份源图像全部核对身份。阅读范围按全文、hunk、结果结构、fixture头部和仅字节保全明确列出。见[完整增量审阅](R2/V18/audit/MAIN8849_FIXED_INCREMENT_REPORT_ZH.md)、[清单结果](R2/V18/audit/MAIN8849_COMPLETE_METADATA_RECEIPT.json)、[语义readset](R2/V18/audit/MAIN8849_SEMANTIC_READSET.json)及[根原包核对](R2/V18/custody/MAIN8849_ROOT_ARCHIVE_READBACK.json)。

PhaseBelief新增显式HIA数值后端，默认parse_numeric仍为Rust，parse_numeric_hia才选择HIA。后端及实际验收的静态归档进入配置、clone和forecast身份，旧Rust checkpoint不能改名后复用。owner继续保存u64绝对时钟；新增ABI为200B输入、72B输出、空workspace，只传经界检查的elapsed/horizon，不把大于2^53的绝对时间转换为浮点。非法数值拒绝，没有静默Rust fallback。原链接准入仍限定Linux x86_64 GNU、64位、小端，不能推广到Darwin/Windows。

数值、journal、dedup、clone及forecast测试源码已经接入；所读增量没有这些新后像自身的实际原生结果。旧Mixed 516方法、179行fixture数据、PR8937 final33及45项HIA元数据均不能借用。一个kernel step的一次调用也不等于完整owner commit只调用一次；新测试区分dispatch和验证调用，成本须按实际层级记录。主干这一步使HIA连接更具体，尚未闭合MCP轨迹到参数采用和真实收益的完整路径。

PRED联合状态研究用两种合法八原子belief给出具体反例：全部二元边缘相同，下一观察概率仍分别为31/64和33/64，并导致相反最优动作；原件记录21项Fraction检查。固定八原子支持加入三阶矩可恢复完整质量，但未证明这两个belief均从当前固定连续先验可达，也没有证明现存完整joint-state实现错误。对Circuit接口的含义是必须保留任务所需的联合状态，不能把任意未来查询压成少量边缘摘要。

同一固定终点、带观察成本的PRED→CTRL参考记录最终15项有理检查，并保存243个两步策略的完整比较：wait→observe值139/200；自适应三步净值637/800，高于始终取三次的627/800。这是明确有限任务与声明取样费用下的结果，尚未扣真实搜索、CPU和owner执行成本。此前14检查版仍保留，不能写成只运行过一次。新seed面板只冻结两个已知失败家族、每族16个seed及镜像；8,320帧和20,775,168个F64槽是计划数，实际科学执行仍为0。

CFD/QPR的新复核确认保存的82方法中包含两次Adam/BP更新，formal_fits_started=0不能写成零优化；缺原回执的18次正式训练仍HOLD。NDU Bank cohort2的普通诊断已实际6/6、exit0，修复了tuple/list的JSON往返表达；原生产compose的module-name失败仍在，不是新学习收益通过。共享预算反馈文稿仍依赖完整观察、匹配成本、固定有限时域等假设。以上均按并发主干原件审读，未计作本轮重新执行，也不互借PR8937资格。

### 2.3 Trillionnium-Chain

固定 main 660e56d 的完整树覆盖41,872个blob路径、逻辑3,981,513,006字节；另一个固定ee994分支覆盖42,715个blob路径、逻辑4,053,849,903字节。两份精确库存已从R2 Checkpoint v7原压缩包恢复，原member身份与库文件SHA一致；独立重建main 4,538个、历史分支4,657个tree路径全部0 mismatch，并比对真实Git commit/root。保存的424/435次非截断查询是原库存记录，未冒称本次重新执行这些查询。见[独立完整树复核](R2/V18/audit/CHAIN_COMPLETE_INVENTORIES_INDEPENDENT_READBACK.json)。这是对象清单覆盖，不是4GB源码的全部语义证明。C29/C30/C32相关源、真实门与关键接口另有具体审读和原件范围。

C32合法本地源有44/44源身份、242/242边界及fmt/graph门的既有记录；此次最终回收没有找回后续44/242的全部原日志，原18新增与24回归的完整原件不能替代它们。原metadata唯一请求仍UNKNOWN、未取得job ID，没有重派或把旧门搬到新提交。

本轮Chain源码已正常推送为[draft PR1120](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1120)，head720d318ed183b0fd8cc5da7d19731a9f8021a954，base是fix/chain-owned-paired-readback-v12-20261227@7036395693dc3d8512d6fe15b41281c0254c8afe，而非main。保留C30同编码器Q24、prospective provenance及34+44实际门的各自身份；不把旧57项资格冒充新提交验证。

**16 worker、4秒目标仍是HOLD_NO_GO。** 当前原配置仍为18个null参数、13个open义务、production_activation=false；原disabled压力组PUBLIC_REQUEST_DEADLINE、确认0。enabled和disabled来自不同CI VM，不能据此声称observer提速。完整[C30/C32与压力专属审计](R2/V18/CHAIN_FINAL_AUDIT_ZH.md)及其原件包已保存。 多运营商权重保管、发现、按需加载、授权/撤销、真实Hepta消费、后继采用与结算尚需在同一实际链路闭合。现有接口和局部数值通过不能替代端到端资格。当前研究在既有共识和成熟密码库边界内做功能、恢复、资源与互操作验证。

## 3. 本轮新增的实验

### 3.1 同 observed-NLL 目标：EM 对照原 BP

原矩编辑与 BP 优化目标不同。本轮新增同 observed marginal NLL 目标的 EM，冻结两参数 tied HMM、原训练观察、原初始点和 32 轮预算。仅 EM 新拟合；original、initial、Direct、BP 全部读取原保存 NPZ。新测试在所有候选封存后生成，每家族 64 个独立 base episode 加镜像；镜像仍按一对计独立样本。

| 家族 / 保存臂 | 新测试 observation NLL | latent accuracy |
| --- | ---: | ---: |
| h=1/8，original | 0.663175448520 | 79.34570313% |
| h=1/8，initial | 0.655464947858 | 80.37109375% |
| h=1/8，Direct 矩编辑 | 0.661674487280 | 78.34472656% |
| h=1/8，BP | 0.654360580776 | 80.76171875% |
| h=1/8，EM | **0.654341917784** | **80.81054688%** |
| h=1/4，original | 0.686592814764 | 75.65917969% |
| h=1/4，initial | 0.682809325516 | 75.04882813% |
| h=1/4，Direct 矩编辑 | 0.678777376606 | 77.46582031% |
| h=1/4，BP | 0.678259594689 | **79.83398438%** |
| h=1/4，EM | **0.678166067889** | **79.83398438%** |

EM 相对 BP 的配对 NLL 差约 -1.8663e-5、-9.3527e-5；64 对中改善/退化分别 35/29、37/27。这是有限描述性改进，未声明统计显著性。新 seed 不是新任务家族。

独立 Fraction 参考枚举 624 条隐路径，432 项对照通过。两次 EM 各实际执行 129024 次 backward transition。EM 不算参数梯度，但使用前向/后向隐状态推断和迭代优化。

连续点编码到 Q16 后训练 NLL 分别退化约 4.41e-9、5.01e-8，已保留。两次 EM 拟合 CPU 约 2.134 / 2.138 秒，完整窗口 wall 35.0949 秒、CPU 33.7968 秒；旧 BP 历史拟合费用另列，不能将当前 EM 与旧进程计时写成新的公平速度排名。

[完整结果](R2/V17/actual/EM003_REPORT_ZH.md)及[实际原件包](R2/V17/actual/EM003_ACTUAL_BUNDLE.json)附五项指标、原检查点及费用。完整 293 成员 ZIP 已进入 Library。

### 3.2 分片 EM 统计：HIA VM、机器码与 ABI

同一冻结 E 步下，完整 episode 的 F/C/T/O 期望统计可相加；M 步在已知箱约束内用比率更新。T=0 保持对应参数，O=0 整体 no-op。不同父权重产生的统计不能当同一次集中 EM。

新 HIA 内核接受最多 8 个 shard，36 个 i64 输入、10 个 i64 输出，Q20 统计转 Q16 参数。335 份固定编译器源、真实对象/共享库和参考均保全。

| 执行项 | 实际结果 |
| --- | ---: |
| VM / native 数值调用 | 44 / 44 |
| native ABI 拒绝案 | 8 |
| 独立参考 / 比较 | 701 项通过，另 6 个 host 检查通过 |
| 候选 / no-op / 拒绝 | 19 / 2 / 23 |
| VM 总步数 / 最大单例 | 18,918 / 639 |
| 完整资格窗口 wall / CPU | 5.1833 / 4.9456 秒 |

拒绝均核对未写输出；没有把 CPU 分辨率下的 0 当作免费调用。319 份完整原件取回和逐字核验。这里只合并保存统计，没有新 E 步、训练观察或真实消费者采用。

固定反例保留：先对 shard 量化再相加，与重新划分 episode 后量化，编码统计可差 1。某案例最终参数恰巧相同不证明重新分片不变。见[分布式 EM 推导](R2/V17/theory/DISTRIBUTED_EM_STATISTICS_AND_HIA_MERGE_ZH.md)及[HIA 实录](R2/V17/actual/EM_SHARD_HIA_REPORT_ZH.md)。

### 3.3 异步更新对当前父权重重新判断

完成 6 个精确案：18 个数据集视图、54 个 episode、216 条枚举隐路径、60 项核对。同步与近旧统计候选改善当前目标；更旧的 M 步可使当前目标变差，必须拒绝。在连续最优点附近，Q16 也可造成约 5e-14 的实际下降。保守界可拒绝本来有益的候选；no-op 与有效训练分开。

旧统计仅用于产生候选；实际采用时冻结 current parent，按明确目标和新评价判断，并通过 CAS 串行采用。见[异步 EM](R2/V17/theory/ASYNC_CELL_EM_ACCEPTANCE_ZH.md)、[精确控制](R2/V17/actual/ASYNC_EM_CONTROL001_COMPLETE.json)。

### 3.4 最新四相PhaseBelief：专用EM及正算子误差界

在固定四循环CTMC、同一跳转速率λ、外生观测时刻及可忽略缺失机制下，令w_k(a)=P(Poisson(a) mod4=k)、a=λΔ。已推得
\[
E[N\mid i,j]=a\,w_{j-i-1}(a)/w_{j-i}(a),
\]
下标按mod4。按全序列端点平滑后验加权得到期望总跳转数，连续M步为λ_new=clip(E N/ΣΔ)；每个传感器的对称错误率由后验加权错误数/非缺失观测数更新，无观测或无间隔的项保持。

当前F32发射对转为F64后要求严格互补，实际合法ε是j/2^24网格。离散M步应比较连续最优两侧的合法邻点并保留旧值；任意舍入不能直接继承EM单调性。速率也需按实际F32可表示集合处理。这是新四相模型的推导，未冒用旧两状态EM003的运行成绩。

另给出理想四循环转移分量到均匀分布的偏差≤0.5e^{-a}+0.25e^{-2a}；a≥40时小于2^{-56}。正Taylor保留n=0,…,32的全部项、b≤0.5、至多7次卷积平方的纯截断L1误差保守小于2^{-96}。机器舍入误差、源码的均匀cutoff与精确模型差异分开；实际Rust目标仍必须对真实parent/candidate重评。

完整证明见[Phase CTMC EM与误差界](R2/V18/theory/PHASE_BELIEF_CTMC_EM_AND_NUMERIC_BOUNDS_ZH.md)。这是新增理论和源码对照，专用新E步/M步、Rust/HIA资格及自然任务验证尚未执行。

## 4. PoUW：从“训练发生”到“可验证的净改进”

### 4.1 评价对象

模型变化、编辑范数、训练耗时、正确执行算子都不能单独证明对用户有用。实际收益应在共同任务分布、共同起点与费用口径下比较，包含推理、学习、验证、通信、存储、失败和恢复。

固定候选与父权重，以独立反馈 cluster 为单位得到配对净收益 D∈[-1,1]。相关 episode、同一会话及镜像不能伪装成独立样本。尚未执行的动作结果保持 UNKNOWN，不能从已执行动作推算所有反事实收益。

### 4.2 自适应候选与随时查看

第 t 个候选分配 alpha_t=delta/[t(t+1)]，使全程候选预算不超过 delta。固定样本 Hoeffding 下界可用；边看边决定停止时，不能继续用固定 n 临界值。

本轮推导并实现 mixture e-process：在完整全局过去条件下，零假设 E[D_n|过去]≤g，其中 g∈[0,1)。令 X_n=(D_n-g)/(1+g)，可预测 lambda_n∈[0,1] 的乘积 M_n=∏(1+lambda_n X_n) 为非负超鞅。预先固定权重混合多个 M，以 1/alpha_t 為界，可随时停止并控制错误采用。各 epoch 另分预算；变更父权重、评价律或目标不能继承旧财富。

这是标准顺序检验原则的项目实例化，不主张基础数学为新发明。参考 Waudby-Smith 与 Ramdas，JRSSB 86(1), 2024，[期刊原文](https://doi.org/10.1093/jrsssb/qkad009)。[项目完整证明](R2/V17/theory/POUW_ANYTIME_MIXTURE_TEST_ZH.md)含停止时刻、条件律、编码方向、零财富吸收和反例。

### 4.3 有限精确控制

冻结 64 个候选、每候选最多 16 次二元观察、delta=0.05、g=0、五个 lambda∈{0,1/4,1/2,3/4,1} 等权混合。主程序用有理数动态规划，独立参考字面枚举全部 65536 条路径。两算法共享 CPython 整数/Fraction 后端，不是两套算术实现。

实际 622 项核对、1048576 次财富核对、13625156 次阈值比较通过，wall 2.9411 秒、CPU 2.9292 秒。下列 family 概率仅对本控制的独立 64 候选构造成立；一般证明不依赖该独立乘积。

| 规则 | 零假设下至少一次误采用概率 | 即使 16 次全胜也无法过门的候选数 |
| --- | ---: | ---: |
| mixture 随时检验 | 0.01478638 | 38 / 64 |
| 候选×时间 Bonferroni | 0.00016784 | 61 / 64 |
| 固定 16 步、只分候选预算 | 0.01976339 | 8 / 64 |

mixture 在本案比逐时间 Bonferroni 更有检出能力，没有全面支配固定终点检验。固定终点在该预算下更有力，但不能允许任意提前查看后接受。此前“每候选重复用 5%”的错误控制在同类案中 family 误采用约 0.91844，旧实录保留。

[实际结果](R2/V17/actual/POUW_ANYTIME_ACTUAL_REPORT_ZH.md)含每候选精确分数、停止时刻及三个预声明胜率的费用/检出结果。

### 4.4 HIA 数值内核

已写 pouw_anytime16.hepta、固定 Core、机械作者程序和预先冻结的 Fraction 参考。仅支持上述 g=0、二元收益、16 步、64 候选的有界域，用精确 i64 比较阈值，最大中间界小于 2^51。

37 个数值案和 8 个 ABI 案在执行前冻结，包括首次越界后回落、lambda=1 零财富吸收、边界长度及拒绝不写输出。新本地 build/link001 已唯一执行成功：实际外层 exit0、2.1656秒，生成46536B的新共享库，两个真实ld命令均成功；335编译器源前后相同，47原件全部核验。随后新唯一数值请求实际 exit0：37 VM、37 native数值、8 native ABI，750/750比较通过、0失败；完整327原件均核对长度/SHA256/Git对象身份，293条结果ledger与294个run文件集合相符。主资格窗口wall 11.607394013秒、CPU 7.920591960秒、peak RSS 35176KiB；不构成跨平台加速结论。P19实际first_hit=7、ever=1、accepted_now=0，验证历史越界与当前回落分别保留。见[新资格报告](R2/V18/actual/POUW_HIA_QUALIFICATION001_REPORT_ZH.md)、[327原件](R2/V18/actual/POUW_HIA_QUALIFICATION001_COMPLETE.json.gz)与[根回读](R2/V18/audit/POUW_HIA_ROOT_READBACK.json)。

它是纯数值检查器；宿主仍须绑定候选/epoch/父权重、反馈顺序、去重、授权和当前性。输入“胜利 bit”不自行产生有意义的 PoUW。

### 4.5 Cell 贡献

两个编辑分别对同父模型有益，合起来可无益。V(w)=1-(w-1)^2，从 w=0 单独加 1 都好；两个增量相加变成 w=2，总收益回到 0。

以实际串行采用边记增益；并行提议在最终组合上评价。给组件分信用需要预定义随机插入/移除试验、共同费用及交互项；没有观测覆盖，不能生成准确反事实信用。链结算符合合同的采用与消费事实，不是本地 loss 改善的算术和。见[采用与信用](R2/V17/theory/POUW_ADAPTIVE_ACCEPTANCE_AND_CREDIT_ZH.md)。

### 4.6 新推进：连续 Q16 收益与流式整数检验

新的独立推导令Q=2^16、S=2^20、固定r∈[0,Q]、每条收益z∈[-Q,Q]。五个财富从S开始，以d=4(Q+r)、a_b=d+b(z-r)作W'_b=floor(W_b·a_b/d)，五项全部更新后判断sumW≥100St(t+1)，首次命中即冻结。全局每个t只初始化一次，不能各Cell自行重置试验预算。

在相对于更新前全部并发历史的条件均值零假设E[z|past]≤r下，向下取整保留非负supermartingale。任意停止下单试验误接受率≤1/[20t(t+1)]，64个全局试验并集≤16/325。活跃sumW<A，故财富乘积<228698418577408000<2^58，更新后总和<872415232000<2^40，范围不随前缀长度增长。真实收益向下量化、阈值向上量化保守；epoch预算改变需重审机器范围。

这增加了连续收益和长流的数学路线，同时明确功效限制：即使IID二元反馈正概率为0.51，固定quarter-grid也没有正的长期对数漂移保证；最初49次全负以正概率将全部有风险的整数财富归零，此后永远不能命中。不能通过无成本补充最小财富修复。证明已独立全文审阅并采纳全局ordinal、并发history、零epoch预算和运算计数修正。新控制实际状态另列，不能继承旧binary HIA成绩。见[完整证明](R2/V18/theory/POUW_STREAMING_Q16_FLOOR_THEOREM_ZH.md)。

唯一流式Python控制已实际完成，外层exit0/wall0.946251419秒：37个整数主案例先封存，再调用37个Fraction参考，9组有理控制和7组跨案例关系全部通过；74次输入不变检查通过。179份原件逐件字节/SHA/Git核对，run目录159文件707348字节，158条ledger与完整文件集合一致。root独立复核了封存与参考加载顺序。

正例t=1连续正反馈第7条首次命中，t=64第19条首次命中；49/64负前缀后接64条正反馈仍不能恢复，负例完整保留。主程序776次向量/3880次分量更新，最大实际乘积228697868821069824；深度8零假设树256叶/510边，命中概率1/128≤1/40。CPU窗口0.476695424秒，峰RSS28736KiB；当前恢复环境重新核对Python/libc/timeout，不继承旧容器身份。这是Python有限控制，0HIA/VM/native、0模型/训练；Fraction参考与主程序是同一作者，不能称双盲。见[完整原件](R2/V18/actual/POUW_STREAMING_FLOOR_ACTUAL001_COMPLETE.json.gz)、[结果](R2/V18/actual/POUW_STREAMING_FLOOR_ACTUAL001_REPORT_ZH.md)、[root回读](R2/V18/audit/POUW_STREAMING_FLOOR_ROOT_READBACK.json)。

### 4.7 规范化财富：针对吸收归零的新推导

旧流式整数实际控制暴露正财富被绝对精度截成零的问题。本轮进一步推导W=m·2^e，27位规范化尾数与向下舍入，18个下注含1/64。每次更新满足(1−2^−27)Wf≤W′≤Wf，因此正乘子不人工归零，存储过程本身仍是非负超鞅；真正零乘子仍吸收。用二进制位长和至多33步长除法实现归一化，通用乘积<2^62、实际评分k≥−17；不直接左移大乘积。Q20保守验收读出、首次接受后停止、全局唯一候选预算和指数边界均有明确条件。

在额外IID二元备择、正向概率0.51下，下注1/64的舍入后对数增长下界>0.00018；Hoeffding给单个合法候选在200000次评分内至少95%检出的充分预算。这是理论界，不是已经执行的20万样本，也不是64候选同时95%保证。全局历史必须包括其他候选、任务揭露、调度和共享来源；不能只用每个Cell本地历史。

唯一冻结有限原型现已实际完成，原外层exit0、wall0.896553667秒：8个整数主组1157检查、47预期拒绝；主结果全部封存后才加载独立作者的Fraction参考，7组29218检查、15预期拒绝通过。8条流共实际消费356条固定评分；连续正向t1/t64分别第10/21条首次命中，49条负前缀后的恢复流在总第141条命中。256次正的1/2因子后仍为m=2^27、e=−283、zero=false，即使Q20读出已为0，内部正财富仍被保存。真正零乘子继续吸收。

entry窗口wall0.712852895秒、CPU0.710942370秒；self usage user0.768391/sys0.092903秒、peak RSS24576KiB，计时口径分别保留。21份原运行文件1053321B、43成员原包及所有源码/封存身份已由根代理逐件回读；不重跑原实验。Work计数包含拒绝边界、最大见到的整数含I64_MAX，不能把它当合法score乘积的最大值。Python Candidate无持久化授权/恢复接口，不能据此声称生产owner或链验证通过。见[实际完整原件](R2/V18/actual/POUW_NORMALIZED_DYADIC_ACTUAL001_COMPLETE.json)和[根回读](R2/V18/audit/POUW_NORMALIZED_DYADIC_ROOT_READBACK.json)。

完整[新定理](R2/V18/theory/POUW_NORMALIZED_DYADIC_WEALTH_THEOREM_ZH.md)及[独立审阅](R2/V18/audit/POUW_NORMALIZED_DYADIC_INDEPENDENT_REVIEW_ZH.md)已冻结。新实现与有限控制资格单独记录；旧37向量/3880检查及旧HIA750比较不转记给它。该改进没有凭空增加初始财富，也不替代真实反馈来源、评价费用或采用结算。

## 5. 其他 Agent / MCP 的轨迹如何接入

1. 用户授权的旁路记录器收集可见请求、工具调用/结果、输出、失败、延迟与反馈，绑定 schema、模型/工具版本、cohort、来源、撤销及有效期。
2. 表示层把可见历史映射为有版本的共同状态。encoder、单位及输出语义属于模型，统一 JSON 不等于统一表示。
3. 教师轨迹先在 shadow mode 训练/编辑本地 Cell，不能替换当前决策事实。延迟 outcome 只进入后继学习，不回填本次决策输入。
4. Circuit 按共同目标选择候选，显式计算不确定性、费用及拒绝条件。原 Agent 继续服务，直到新模型通过自己的采用标准。
5. 候选冻结后，用未参与该候选选择的新反馈评价，绑定基线与费用；通过后由单一采用 owner 更新，保留回滚和后继消费事实。
6. Chain 接收紧凑版本引用、采用、授权及结算事实；大权重、逐 token 激活及 Cell 热路径通信放在链外。

以下是建议的系统接口关系，不代表所有连接已经在生产运行：

```mermaid
flowchart TB
  T["授权 Agent / MCP 轨迹"] --> D["去重、授权与版本"]
  D --> E["共享表示与状态"]
  E --> C["稀疏 Cell Circuit"]
  C --> P["候选权重与拓扑"]
  P --> V["冻结后新反馈验证"]
  V -->|通过| A["采用与回滚记录"]
  V -->|拒绝| C
  A --> C
  A --> L["链上授权与结算"]
  C -->|低频巩固| F["共享基础模型"]
  F --> C
```

教师未暴露的内部推理和权重不属于输入。教师拥有额外隐藏信息时，公开动作分布相同也可产生不同任务表现：隐藏公平 bit Z，教师看见 Z 并选择 A=Z，学生独立随机选 A。公开动作边缘分布完全相同，教师却总正确、学生只有一半正确。动作频率模仿无法补出信息缺口。

## 6. 用户更多、Cell 更多，何时提升能力

### 6.1 覆盖与分配

此前已证明：对概率 p 的未覆盖区域，两个在已见数据上完全一样的教师，至少一个总体风险有 p(1-p)^N/4 下界。重复轨迹不能恢复未见区域的正确行为。

本轮补齐固定表示下的预算分配定理。对共同分布上的正交归一特征，独立新观测的无偏系数均值满足
\[
E\|\hat f_m-f\|^2=T_m+\sum_jv_j/n_j.
\]
在vⱼ>0、cⱼ>0、C>0且真实观测成本可加、预算为Σcⱼnⱼ≤C时，记Lₘ=Σ√(vⱼcⱼ)，连续最优配额为
\[
n_j^*=C\sqrt{v_j/c_j}/L_m,\qquad
\min\sum_jv_j/n_j=L_m^2/C.
\]
当全部n*≥2，向下取整给出成本不超C、方差至多2Lₘ²/C的可实施界。同质整数式要求cⱼ=1、vⱼ=V>0、⌊C⌋=km+r、k≥1、0≤r<m；均衡分配精确方差为V[(m−r)/k+r/(k+1)]，只有C本身为可整除整数时才等于Vm²/C。

在同质cⱼ=1、vⱼ=V>0、B>0、s>0的条件下，若表示尾项Tₘ≤Bm^{-2s}，连续规模m*=(sBC/V)^{1/(2s+2)}优化的是上包络Bm^{-2s}+Vm²/C，并不必然是实际风险的最优Cell数。在完整证明的可行内点和各配额n*≥2条件下，配合整数界可得固定字典下O(C^{-s/(s+1)})的风险上界。新增Cell的连续收益条件是θ_new²>(2Lₘ√(vc)+vc)/C；同质整数扩容还要求m+1≤⌊C⌋。因此扩容必须支付重新分配预算的方差代价。

严格反例：总预算12、两个方差/成本均为1的Cell，第二个没有新信号时，扩容使方差从1/12升到1/3。配额依赖同批数据的停止规则还可造成偏差；复制轨迹也不能降低原观测方差。定理要求固定配额或独立pilot后用新数据、固定表示与真实方差合同；方差上界只可优化代理上界。共享前向和R轮有向通信成本单独核算；稀疏通信κRdm不自动证明特征正交。

增长依据应是新覆盖、预测残差、独立增益、遗忘和总费用，决定分化、合并、休眠或删除。完整证明见[Cell扩容与成本定理](R2/V18/theory/CELL_GROWTH_COST_ALLOCATION_THEOREM_ZH.md)。原独立审阅和当时尚未执行的九项计划保持原字节；后续已完成唯一一次精确控制，九组全部通过。

| 精确控制 | 实际结果 |
| --- | --- |
| 异质成本分配 | v=(1,4), c=(1,4), C=10；n=(2,2)，风险5/2达到连续下界，整数枚举唯一最优 |
| 向下取整 | (10/3,20/3)→(3,6)，费用9、余量1；风险1≤二倍界9/5，未声称取整本身整数最优 |
| 同质整数配额 | C=11,m=3；(4,4,3)及排列风险5/6，连续界9/11，差1/66 |
| 无用与有用扩容 | 无用Cell使1/12→1/3；新系数为1时13/12→1/3 |
| 同批自适应停止 | 均值11/32、MSE3/16，错误随机配额代入15/128不成立 |
| 复制同一观测 | 风险仍1；两独立观测均值的风险为1/2 |
| 代理方差上界 | 实际风险0，代理“下界”1/4不能解释成真实风险下界 |
| 整数包络取等 | 总体尾1/4＋估计方差1/4＝风险1/2 |

实际完成58项主断言与77项比较，共135项显式断言；参考程序枚举12个固定实例、8671条完整训练历史、34684次四点总体损失，配额网格1351个向量、173个可行。第一组保留非零跨Cell协方差，参考风险直接由逐点预测平方误差积分得到。主程序先封存、参考随后导入，参考不导入主算法；二者仍由同一作者编写，算法独立不冒称独立作者。

外部chunk b655f3、exit0，唯一科学调用、自动重试0；入口墙时1.320576867秒，进程累计user/system CPU1.185356/0.083387秒，峰值RSS34048KiB。真实资源门和全部原件均保存，root对56件索引原件、10件源码及封存顺序复核相等，没有再执行实验。这是固定正交表示、冻结预算和合成计价下的精确控制，0模型、0原生、0真实用户和0网络实验；共享编码器、通信、验证和持久化的生产成本仍须实测。见[实际报告](R2/V18/actual/CELL_BUDGET_CONTROL001_REPORT_ZH.md)、[完整原件索引](R2/V18/actual/CELL_BUDGET_CONTROL001_COMPLETE_INDEX.json)、[根复核](R2/V18/audit/CELL_BUDGET_CONTROL001_ROOT_REVIEW.json)。


进一步把Circuit固定开销纳入同一总预算：令总预算B、固定初始化/通信/验证开销H≥0，并要求C=B−H>0。新增Cell令a=√(vc)，额外固定开销为h，且旧表示与v/c不变、H+h≥0、C−h>0。两个各自重新优化配额的连续风险前沿相比，严格改善当且仅当
\[
\theta_{\rm new}^{2}>
\frac{(2L_ma+a^2)C+L_m^2h}{C(C-h)}.
\]
这比只看新增信号多了一项旧Cell失去采样预算的代价。一个整数可行的精确反例：B=12，旧Cell v=c=1，新特征θ=3/4、v=c=1。无新增开销时(6,6)风险1/3，低于旧组织31/48；若新组织固定开销h=6，实际可用(3,3)，风险32/48反而更高。两组连续最优配额都是整数，所以退化并非取整误差。

该推论已完成独立静态审阅，最终稿补明m≥1及期望函数平方风险定义，代数与反例不变。成本为模型内合成计价，0新增科学/模型/HIA运行，旧九组控制不移借给它。它直接解释为何需要共享前向、Cell共置、批消息与单独测量采用费用；这些优化的实际节省仍须记录。见[完整推论](R2/V18/theory/CIRCUIT_OVERHEAD_AND_CELL_EXPANSION_ZH.md)及[独立审阅](R2/V18/audit/CIRCUIT_OVERHEAD_INDEPENDENT_REVIEW_ZH.md)。

### 6.2 模仿误差传播

新证明要求共同受控环境核 K_t、共同可见历史及相同初始分布。若教师历史分布下每步动作总变差误差为 epsilon_t，最大耦合首次偏离给出：

- 到时刻 t 偏离的概率≤min(1,Σ_{s≤t}epsilon_s)；
- 每步成本在 [0,1] 时，总成本差≤Σ_t min(1,Σ_{s≤t}epsilon_s)；
- epsilon_t≤epsilon 时，上界为 min(T,T(T+1)epsilon/2)。

若可证明首次偏离后累计恢复代价≤u，才可写 u·P(首次偏离≤T)；u 必须含偏离当步。这解释离线行为克隆的分布偏移，指出合法交互纠正数据的价值。经典参照：[Ross、Gordon、Bagnell，AISTATS 2011](https://proceedings.mlr.press/v15/ross11a.html)；本项目另给完整假设与推导。

### 6.3 融合模型长处

同一输出空间和测度下，q=Σ alpha_i p_i 的 log-loss≤专家 log-loss 加权均值，也≤某专家 log-loss-log(alpha_i)。这是有条件的融合，不保证逐样本、所有任务同时等于最优专家。

若带费用的路由评分对全部候选的一致误差≤eta，精确选估计最优项的真实分数至多比最优多 2eta。困难在共同评分、覆盖和校准；不可比单位与新任务分布不会被 router 自动修复。

给定基础知识 K 和被动数据 D，参数只是 A(K,D,R) 时，独立随机计算不增加关于未知事实的信息；计算仍可让已有信息更可用。主动采集时 R 影响 D，必须保留 I(Z;D,R|K)，不能错误删除随机策略信息。

见[轨迹—路由—增长证明](R2/V17/theory/TRAJECTORY_IDENTIFIABILITY_ROUTING_AND_GROWTH_R2_ZH.md)，含独立审阅后的隐藏信息与主动采集修正。

### 6.4 从专家网络到基础模型的巩固条件

运行许多专家并进行路由，可以先得到可扩展的组合系统。要进一步形成新的foundation model，还须把共享表示、长期知识和可迁移技能沉淀到可独立运行的参数与状态中。不同教师的tokenizer、隐藏空间、架构和训练目标不同；统一轨迹格式不能使其权重直接相加。

可实施路径是：保留来源与任务条件的多教师数据，训练共同encoder和结果预测；用稀疏专家承担局部技能；周期性将已通过新反馈验证的能力蒸馏或巩固到共享模型，再重新评估专家、路由和表示。表示版本改变会使旧充分统计失效，需运输证明、合法重放或新epoch。旧教师用于标注和交叉验证的费用也进入总成本。

晋级依据应包括：关闭教师后的自然任务质量；未见任务和未见来源的迁移；长期遗忘；拒绝与恢复；真实延迟、内存、通信及学习费用。训练数据和基准都来自同一教师时，只能量出对该教师的模仿，不能单独证明广泛的基础能力。不同任务偏好冲突时，应明示条件目标或Pareto取舍，不存在无条件同时实现全部教师所有指标最优的保证。

## 7. 高效、稳定的 Neural Circuit

### 7.1 统一接口，容纳不同动力学

Cell 合同至少绑定 schema、单位、表示/时间 epoch、内部状态、参数版本、可编辑掩码、局部统计、费用、误差及失败状态。感知、记忆、预测、价值/控制、动作、验证和学习可以共享合同而采用不同动力学。HCSN 可作为某些角色的结构化基座，特定解析形式不自动覆盖语言、视觉和工具规划的全部表示需求。

执行图和学习图分别维护。执行只激活少数 Cell，学习目标仍可有非零交叉 Gram；不能因为 top-k routing 就独立拟合再直接相加。固定线性读出可合并 A=Σwφφᵀ、B=Σwφyᵀ，解 (A+lambda I)W=B+lambda W0，共同 prior 只加一次。表示变更须有精确运输，或合法重放/新 epoch。

### 7.2 组织形成机制

强耦合、高频通信、共享表示的 Cell 共置；强连通分量组成受控反馈的局部循环，组间优先 DAG。按任务收益和通信/内存费用增删边。频繁共同激活可以提出候选边，独立增益及稳定性检查通过后才保留。

跨宿主消息用有界 typed state、必要统计和不可变模型引用；同宿主复用共享 buffer、批处理与快照。不要给每个 Cell 独立 daemon、MCP 连接或链交易。拓扑增长和模型采用以版本化事务进行，防止旧边、旧表示与新权重混用。

### 7.3 异步收敛条件

新证明要求共同不变的完备有限维积域X、自映射F:X→X、非负Lipschitz矩阵C及rho(C)<1，建立加权压缩。v=(I-C)^(-1)1，q=max_i(Cv)_i/v_i<1；最大延迟D、每B步公平更新所有坐标；误差、每次扰动eta及固定快照残差均在同一个v加权范数中度量。

令 a=eta/(1-q)、M0=max(E0,a)。在 t_k=k(B+D) 后，误差≤a+q^k(M0-a)。eta>0 时是噪声球，不是精确固定点。量化输入须仍在已证明状态域，或先作非扩张投影。

固定快照残差 r 给出到固定点距离 r/(1-q)；它不是任务收益保证。reset 不连续、任意切换目标、无界延迟和不公平调度不自动满足条件。见[异步 Circuit 证明](R2/V17/theory/ASYNC_NEURAL_CIRCUIT_CONVERGENCE_ZH.md)。这为执行提供明确判据，而非用仿生名称代替收敛证明。


### 7.4 新增 Cell 的反馈准入

本轮进一步完整推导并独立逐式审查了增长条件。设旧 Circuit 的非负影响界为 C，ρ(C)<1；加入一组 Cell 后整体界为 G=[[C,B],[A,D]]，四块C、A、B、D均非负。令 K=(I−C)⁻¹，则

\[
\rho(G)<1\quad\Longleftrightarrow\quad\rho(D+AKB)<1.
\]

它把新增 Cell 直接影响与经过旧网络返回的所有反馈路径一起核算。单个 Cell 对应 σ=d+aᵀKb<1。已有正权重w>0、Cw≤q₀w且0≤q₀<1时，使用 z₀=0、zₖ₊₁=Czₖ+b、rₖ=Cᵏb，可得到 σ 的有限计算包络：

\[
d+a^\top z_k\le\sigma\le
d+a^\top z_k+\frac{a^\top w}{1-q_0}\|r_k\|_w.
\]

上界<1才接受该收缩门，下界≥1可拒绝，余下保持未决；浮点实现需舍入误差界。直接系数全部小于1仍不充分：C=d=1/5、a=b=9/10时，σ=97/80，整体谱半径11/10。G若仅为保守上界，拒绝它不等于实际非线性系统必然发散。

逐版本稳定也不保证任意切换稳定：两个各自谱半径0的2×2非负矩阵，其交替乘积可以有谱半径4。需要共同正权重和严格裕量，或另证切换/迁移条件；共同权重的增量稳定仍不自动给持续输入的Agent一个共同固定点。所有结论要求共同完备不变乘积域、对新版本仍有效的全域块Lipschitz界及相应异步调度条件。稀疏准入器适合HIA实现，但本次仅闭合条件推导，新增数值/模型/VM/native/激活均0。完整证明及反例见[反馈准入](R2/V18/theory/CIRCUIT_GROWTH_FEEDBACK_ADMISSION_ZH.md)。

## 8. HIA 的作用与边界

HIA 对这条路线有实际用途：固定布局及算术语义；编辑域检查；确定量化；有限步骤 VM 对照；机器码热路径；typed 拒绝和借用 ABI。这有利于不同节点比较同一编辑程序的实际输出。

本轮已有 JointReadout、HMM 矩反演、保存 tuple 回放、EM shard 合并的 VM/native 原件。新 PoUW 内核继续从源审、对象构建到数值/ABI 资格；每份资格绑定固定源码和编译器，不能拿旧 .so 当新程序执行。

HIA 不替代 encoder 学习、目标识别、数据覆盖、反馈、独立评估或经济合同。宿主仍负责权限、owner、single writer、取消、恢复、可用性和结算。有限内核也不足以宣称整个框架全量 HIA 化，或全程序安全与性能已证明。


### 8.1 当前连接的权重编辑接口

本轮还核对了实际已暴露的HeptaRuntime接口合同。weight_artifact_patch能对单个safetensors tensor作1–1024个F32/F16/BF16精确字节修改，要求完整源SHA256与旧元素字节；最大源文件2GiB，生成独立候选及逆补丁。restore产生新恢复产物并匹配原父完整摘要。它们提供了可逆编辑的基础操作，尚不能代替模型评价或生产采用。

weight_linear_forward的合同仅为Rust F32单层Linear：最多64行、4096维、1048576个权重及16777216对乘加；它不是任意完整模型图的forward。GGUF可被inspect也不意味着可由safetensors patch接口编辑。HIA程序candidate/adopt另外绑定context、服务端验证/评价证据及准确generation/epoch，候选受理不等于运行或采用。

这说明端到端WSP的具体缺口还包括完整模型图/Cell实际forward、运行中权重消费与版本切换，以及完整文件身份核验和产物发布费用。后续分块张量或delta存储可作为实现方向，但必须单独开发验证。这里只读了[当前接口合同与边界](R2/V18/audit/RUNTIME_WEIGHT_EDIT_API_OBSERVATION.json)，0新增模型加载、编辑、推理或HIA采用，不以工具存在替代执行资格。

## 9. 最新权重编辑文献

查阅正式论文和 2026 年末预印本，并核对代码可得性及比较口径。预印本不标成顶会接收。

| 工作 | 可采用机制 | 边界 |
| --- | --- | --- |
| StableEdit，ICML 2026 | 连续编辑稳定性、协方差 | 使用 value gradient |
| M-ORE，ICML 2026 | 模态统计、低秩更新 | 闭式步骤仍使用损失梯度 |
| Theseus，ICML 2026 | 跨模型功能变化运输 | 需要校准激活、对应关系及权重访问 |
| NoProp，CoLLAs 2026 | 分块与局部学习 | 块内仍有 BP |
| WeightCode，2611.25476v2 | LLM 辅助定位、有限预算编辑 | 有限任务；主实验排除有限差分，附录三项探索另列 |
| A Systematic Study into Weight-Space Programming，2612.48142v1 | WSP 与 BP 比较 | 预印本、单 writer/单次运行，CIFAR 选择口径不对称 |
| Decoupled DiLoCo，2604.21428v1 | 异步局部训练、分片同步、掉线处理 | learner 仍用 AdamW，有 syncer |

Systematic Study 的 CNN/ViT WSP 与 BP 准确率分别为 66.62/72.08、56.28/74.94，10.64M 语言模型困惑度 183.03/31.68。CIFAR 的 BP 在官方 test 上选最佳 epoch，而 WSP 使用 validation；语言模型不是同一问题。因此不能把差距当无偏精确幅度，更不能据此声称 WSP 全面胜过 BP。

WeightCode 的少量 ViT 编辑和有限 label 查询成果可作为局部机制线索，不是全部大模型优势的并集。Decoupled DiLoCo 的百万芯片可靠性部分是模拟，真实规模与无许可多运营商条件应分开。

闭式训练的收益还取决于维度与条件数。固定d维特征的线性读出可以积累Gram矩阵并求解，但统计存储通常为O(d²)，稠密求解为O(d³)，并需考虑病态矩阵；它在小而有结构的Cell内有吸引力，并不自动比所有批次和维度下的梯度法便宜。神经算子前向解析、参数逆问题可解和任务效用最优，是三个不同命题。NDU的全局价值目标若依赖未知环境、隐藏状态或不完整反事实，前向解析式本身也不能提供缺失的监督信息。

采用分层可塑性：解析闭式、EM、统计合并优先用于匹配的局部目标；经验证的权重编辑修复明确缺陷；encoder、表示和复杂非凸任务保留局部 BP 或经过比较的其他方法。总成本包含候选生成、失败提议、验证和回滚，不能只比写一次权重的时间。

原始来源：[StableEdit](https://proceedings.mlr.press/v306/ma26f.html)、[M-ORE正式目录](https://proceedings.mlr.press/v306/li26ji.html)及[作者公开稿第4节梯度定义](https://fangmingliu.github.io/files/icml26-mllm.pdf)、[Theseus](https://proceedings.mlr.press/v306/rinaldi26a.html)、[NoProp](https://proceedings.mlr.press/v330/li26a.html)、[WeightCode v2](https://arxiv.org/html/2611.25476v2)、[Systematic Study v1](https://arxiv.org/html/2612.48142v1)、[Decoupled DiLoCo](https://arxiv.org/html/2604.21428v1)。[独立口径审阅](R2/V17/audit/WSP_LATEST_INDEPENDENT_REVIEW_ZH.md)保留版本及限制。

## 10. 工程修复与真实执行门

### 10.1 Phase-type 概率域

固定 c35 原 Python 的概率质量容差为 1e-12，native 为 64*eps(binary64)=2^-46，且 Python 缺少逐分量 p≤1 的检查。本轮改三个生产 hunk，统一质量/evidence 上界并补分量检查；native.py/HIA 不修改，不作重归一化或 clamp。

真实红组 4 个定向方法全部失败，14 个 AssertionError 子项、0 error/skip。修复后原 13 方法加新增 6 方法共 **19/19 passed**，包含真正冷 Python 子进程读回状态。唯一外层 exit0、wall 1.9367 秒，完整 40 文件原件保全。

model.py hash 改变 runtime ID，旧状态按原门拒绝。该功能通过不能继承旧 6000 episode 面板的任务质量资格。fmt 单独推进，不把未覆盖 tools/hcsn 的 Ruff 选择器写成已格式化这两个源。见[实际修复](R2/V17/actual/PHASE_PROBABILITY_REPORT_ZH.md)。

### 10.2 PR 8935 与 c35 的集成

旧 48 源 566 passed、57 源失败、59 源修复分别有固定身份。Mac 59 源唯一原 job 现已取回权威终态：08:33:35.141 UTC failed/exit1，非 timeout。CLI、worker build 实际 exit0；五库执行 798 项，795 passed、3 failed，另 2 项跳过。三个失败均是普通CLI的readiness cancellation：authored、lattice、stopping。后续 capture/fix/fmt 未启动。原59源码测试前后逐字相同，17阶段均回收；完整外层耗时1846.2544秒。已保全错误传播修复候选；原三方法诊断状态仍为UNKNOWN，不重派旧请求。见[完整终态与日志](R2/V17/actual/N2B59_GATE001_TERMINAL_COMPLETE.json)。完整原始归档随后由原custody job成功生成并取回：98份payload加manifest共99个ZIP成员，2833464B，44段固定version/SHA和全部成员CRC、原件长度/SHA核对通过，已保存Library。一次把payload数误当ZIP成员数的验收失败保留；没有修改原ZIP或重跑测试。见[归档与最终诊断状态](R2/V18/custody/N2B59_COMPLETE_ARCHIVE_LIBRARY_AND_FINAL_UNKNOWN.json)。

c35 完整集成候选有 64 份源，保留 current Memory/Context/NDU、同一预算 permit 与原 deadline；selected Cells 不覆盖 current owner；真实 intuition request 在评分成功后才传给 State。native 侧补齐 source/objective/handoff 保留字节费用与 replay 比较，沿用真实 durable settle。

根审候选001发现同一 impl 重复 ready()；候选002仅删除后加的方法，其余63文件不变。旧候选完整保留，002仍需正常依赖解析、Bazel 锁更新、五项目默认门和 Linux hia-native 门。词法扫描不是编译。

ROG、pocket4 的轻量只读 provider 探测超时且无 job ID；原 key 与参数保全，不重复派发。本地没有 Rust/just/Bazel，Colab/Kaggle 未发现可调用插件。这些直接provider路径未返回有效执行资格；随后使用下节固定base PR的正常CI作为独立构建路径，仍以其真实状态为准。见[根审阅](R2/V17/audit/PR8935_C35_COMPLETE_ROOT_REVIEW001_ZH.md)和[候选002](R2/V17/audit/PR8935_C35_CANDIDATE002_HANDOFF.json)。

### 10.3 固定 c35 集成 PR、实际失败与修复

64源集成候选002已发布为[draft PR8937](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8937)，固定base为c35d156a427628d229815809c625285c86841741。最初head 80bcd725e6f63c47dd23ec49f16b568b643adb12保留原20个研究文件，64源全部Git全文回读相等；双父顺序为22940bfe6ee9ab914c33a94c11805de6321b708e、c35。平台原merge tree等于候选；mergeable不表示测试通过。main、原PR8935和HIA分支未被改写。

原事件实际揭示了归档体积、Codespell、zbus依赖、Objective作用域和HIA源码绑定失败。保留完整日志后已普通推送两次修复：

| 修复提交 | 具体内容 | 已有验证 |
| --- | --- | --- |
| d87eaa1322cce022c5a15dcdfe265c1d236f4b92 | 681997B完整源容器无损压缩至134918B；修正现有Codespell精确来源清单 | 7个树路径，64个Rust源不变；29项原测试通过；后续实际Blob size门成功 |
| b38ef5db4647304d0163ad4d409d0e9b76a8cbdf | 修正Objective三个实际E0425表达式；按原生成器更新两份当前HIA绑定 | 3个树路径全文回读；原绑定刷新先失败、写入后通过，9项原测试通过 |

此前b38正常事件包含HIA owners、blocking-ci、architecture、NDU bridge、typed YAML和v8-canary六个工作流，另有CLA启动失败。typed YAML、v8元数据、architecture base、canonical contract和三个原生分片已实际成功；两个v8 build跳过。source-head job164500088402已于10:40:43 UTC完成success，涵盖inference owner、持久操作恢复、模块生命周期、Objective/Prompt策略、权限语义、采用与显式回滚、compiled service lifecycle及真实进程重启。完整1413690B原日志与164674B、68成员原artifact均已取回，32份命令回执的日志长度/摘要及前后clean源码身份逐一核对；通过测试调用数合计1103、失败0，这不是去重后的测试名数量。该资格仅属于b38，不转记给下一次锁/格式/绑定修复。见[原始日志](R2/V18/PR8937_B38_ARCHITECTURE_SOURCE_ORIGINAL_LOG.json.gz)、[完整artifact](R2/V18/PR8937_B38_ARCHITECTURE_SOURCE_ORIGINAL_ARTIFACT.json)和[回读](R2/V18/PR8937_B38_ARCHITECTURE_SOURCE_READBACK.json)。其他构建在该回读截点仍有运行项。Codespell、cargo-deny、Rustfmt、NDU特征闭包和Objective时间戳当前绑定仍有真实失败；这些状态不被已通过的局部门覆盖。前一head的工作流由新PR事件自动取消，未手工重跑旧事件。最终job级截点以CURRENT_STATUS为准。

Codespell剩余440条诊断和13对新增编码警告已经逐项审阅：426条UTF-8上下文与真实行匹配，另两条属于PDF压缩流；12条新日志诊断以三份原stderr无损压缩保存。现有29文件/130条/3对台账及11个旧校验函数不变，新115路径/428条/13对通过单独精确表绑定，不扩大词表或skip。实际35/35方法通过，135路径限定扫描原exit65并被严格核验为恰好428条/13对；缺失或注入诊断均拒绝。原just fmt exit0、两份Python后像AST相同，格式化后未补测。下次全仓严格期望558条/16对，仍须由真实CI观测，不能把限定扫描写成全仓通过。根已全文复核checker、新六方法、b38六份前像及三份日志解压等于原字节。见[完整审阅](R2/V18/audit/PR8937_CODESPELL_REMAINING001_REVIEW_ZH.md)、[候选后像](R2/V18/source/PR8937_CODESPELL_REMAINING001_CANDIDATE.json)和[实际验证原件](R2/V18/actual/PR8937_CODESPELL_REMAINING001_VALIDATION.json.gz)。

cargo-deny完整原日志确认RUSTSEC-2026-0752：zbus 6.10.0的D-Bus死锁，修复版本为^5.19.3或>=6.12.0；其他bans/licenses/sources部分通过。已在固定d87完整12715文件工作区执行原cargo update -p zbus --precise 6.12.0，实际exit0、520.470906秒，新Cargo.lock为1212ac72a4f6da511014c7b2ff6e643c6f2aa2c5、426623B，全部Cargo.toml不变。原生成同时升级zbus_macros/zbus_utils、去除旧zocket，并改变13个同版本包的依赖引用；Windows及tempfile的变化完整保留，未称只有单一版本号变化。原just bazel-lock-update在Bazel 9.2.0官方二进制下载阶段达到1800秒命令限时，returncode−9、timed_out=true，尚未得到mod deps或新Bazel锁。原finally中的bazel shutdown也在下载包装器中超时120秒，returncode−9；外层权威终态failed/exit1、output_complete=true，cleanup_qualified=false；新Windows测试依赖改变后，后继使用明确的新输入集合正常同步锁。随后独立取得同版本官方Bazel：原单次Range响应206、补8889312B，完整60465184B的SHA256与官方release一致，实际--version为bazel 9.2.0、exit0、外层succeeded/0。传输601.152秒，原600秒守卫在阻塞read前检查而非硬外墙上限；原720秒外门未超，实际费用保留。这只是工具取得，截至该阶段尚不是Bazel锁生成通过。见[完整工具原件](R2/V18/actual/PR8937_OFFICIAL_BAZEL003_TOOL_ACQUISITION.json)。无手写锁或忽略规则。见[原Cargo终态](R2/V18/actual/PR8937_CARGO_UPDATE002_CHECKPOINT.json)。


官方Bazel 9.2.0工具恢复后，原just bazel-lock-update的004运行实际于973.071秒后exit37，外层failed/1，原因是固定V8 15.0.245.2官方源码归档Premature EOF；并未触及1800秒上限。所属workspace的bazel shutdown实际exit0，cleanup_qualified=true。截至该阶段没有可接受的新MODULE.bazel.lock。原日志、完整终态与原输入身份保存在[004失败原件](R2/V18/actual/PR8937_BAZEL_LOCK004_FAILED_COMPLETE.json)。针对已定位的传输问题，后继005仅恢复同一官方URL和MODULE固定SHA256的完整归档；先核两个已知精确缓存，再限定一次600秒/128MiB传输，完整摘要相同才接受。原HEAD最终200没有Content-Length，未编造归档长度；新锁仍须由原Bazel流程生成。见[冻结恢复源码](R2/V18/source/PR8937_V8_OFFICIAL_RECOVERY005_SOURCE.json)及[原HEAD与缓存观测](R2/V18/actual/PR8937_V8_OFFICIAL_PREFLIGHT005.json)。恢复是否成功由后继真实终态记录，不能从下载计划推断依赖门通过。


005完整传输随后真实失败：curl在600.059651秒返回28，外层exit1；wrapper未超时，子进程已回收。实际收到8,497,205B，原GET响应这次给出总长32,838,188B，均速约14,161B/s，部分文件SHA保存但不具备依赖资格，repo/cache写入均0。原005身份未重派；后继先核官方Range语义，支持则从已保留前缀续取，不支持则由其他已授权host取得同一固定摘要文件。见[005完整失败原件](R2/V18/actual/PR8937_V8_ARCHIVE_RECOVERY005_FAILED_COMPLETE.json)。


后继1字节Range探测收到200且无Content-Range，因此没有拼接既有partial。x230单次600秒GET也真实exit28，收到7,678,945B，原失败保留。最终在ROG的同摘要Bazel缓存找到完整32,838,188B归档；经已实证SSH别名一次scp于0.390426秒成功，Mac目的完整SHA与ROG原版本再次吻合，外层succeeded/0，0外网GET、0仓库写、0归档执行。它解决了固定依赖字节取得问题；锁仍由Mac原Bazel 9.2.0及原just命令生成，help与预取改绑这次成功的真实receipt，不覆盖旧005失败。见[完整缓存转运](R2/V18/actual/PR8937_V8_ROG_CACHE_TRANSFER009_COMPLETE.json)、[x230原失败](R2/V18/actual/PR8937_V8_X230_ACQUISITION008_FAILED.json)和[Range原探测](R2/V18/actual/PR8937_V8_RANGE007_ORIGINAL.json)。

官方9.2.0的实际--version及完整fetch --long均exit0，三项所需选项--repo、--distdir、--lockfile_mode经真实帮助输出核对。继V8之后，预取定位到protobuf-34.0.bazel.tar.gz；ROG同一content-addressed缓存已有完整7,036,742B，原MODULE锁与官方registry source记录一致，Mac一次scp用0.2580215秒成功取得同SHA，运行中的011输入未改。归档取得、普通预取与原锁生成分别记账，只有最后一步实际成功才获得新锁。见[接口原件](R2/V18/actual/PR8937_BAZEL_HELP010_COMPLETE.json)、[Protobuf转运](R2/V18/actual/PR8937_PROTOBUF_CACHE012_COMPLETE.json)。另一次Range探测的初始包装源码因字符串替换错误在Python解析期exit1、HTTP请求0，原153B错误及修正源码完整保留，未从记录中删除；见[原解析失败](R2/V18/actual/PR8937_V8_PROBE006_SYNTAX_FAILURE.json)。

V8单distdir预取011随后达到原预算：fetch返回−9、timed_out=true、记录墙时599.865秒，外层failed/1；原workspace shutdown成功并确认子进程回收。其当时等待的是Protobuf，13件完整原件保留；后继013使用已核对的两个独立distdir，正常预取实际状态另列，没有修改011的活动输入或将失败改名为成功。见[011完整失败](R2/V18/actual/PR8937_BAZEL_DISTDIR011_FAILED_COMPLETE.json)。

双distdir预取013随后实际exit2、58.734581秒、未超时；所属Bazel shutdown0，cleanup_qualified=true。阻断是固定BCR Protobuf的load.patch连接超时，完整13原件保留。按原MODULE锁盘点44份source.json全部身份匹配；32份归档94,198,730B已核，11缺失、1超原单件核验预算；53份patch/overlay已核、29缺失。实际失败的load.patch已在ROG找到463B同摘要原件。随后017将346个固定摘要对象与33个原canonical标记复制到Mac独立cache，379文件/128,199,007B逐件通过，0原cache写、0仓库写、0外网GET，实际新cache写为379件。新018通过原.bazelrc已有try-import挂载create-only局部配置，运行原just recipe；局部配置须在终态按摘要移除，锁和最终format结果另记。见[013失败](R2/V18/actual/PR8937_BAZEL_DISTDIR013_FAILED_COMPLETE.json)、[归档盘点](R2/V18/audit/PR8937_BAZEL_CACHE_INVENTORY014.json)、[补丁盘点](R2/V18/audit/PR8937_BAZEL_PATCH_INVENTORY015.json)、[缓存实际转运](R2/V18/actual/PR8937_BAZEL_CACHE_SEED017_COMPLETE.json)。

HIA刷新工作树已按固定b38恢复4661路径、117639658B，含完整3883个HIA路径，源码身份错配0、tracked/untracked均clean、named refs不变。恢复过程完整346原件（原字节34812452B）已经固定version文件通道取回、逐件length/SHA/Git核对并存Library；一次缺块读取失败及此前网络失败均保留。该阶段只表示最终输入准备完成；后继最终32后像及原生成器结果见10.3.1，新native资格仍单列。见[完整源码交接](R2/V18/actual/PR8937_HIA_FIXED_SOURCE008_HANDOFF.json)及[346原件最终归档回执](R2/V18/custody/PR8937_HIA_FIXED_SOURCE346_COMPLETE_HANDOFF.json)。

Rustfmt完整日志明确列出20个文件；最终原格式过程将覆盖这些文件、Objective后像以及新增Memory源和Worker BUILD，此前该最终过程尚未执行；后继实际fmt036结果见10.3.1。锁和原20源变化直接触及47份当前HIA合同，加入新Memory输入后直接影响估计为49份，依赖DAG涉及74份inventories及8份历史逆补丁，使用原生成器按最终源刷新；保持frozen/noncurrent和旧资格隔离。该步骤完成情况由最终交接及CURRENT_STATUS记录，不把更新源码摘要称作native资格。 独立只读审阅确认82派生节点无环，23拟输入的直接影响47、传递估计55；当时actual changed数待生成；最终原运行得到62个生成文件，见10.3.1。模块计数参数是189，不是74。原生成器逐文件原子替换但没有整组事务，故仅在独立静止候选树运行，失败状态保留，后验完成前不发布部分树。八份历史逆补丁只证明原字节可恢复，不证明新依赖图语义等价。见[完整独立审阅](R2/V18/PR8937_HIA_BINDING_DAG_PEER001_COMPLETE.json)。

根代理另已完成两项有完整前后原件的候选修复。Objective时间戳仅将qualification_sources中objective_runtime.rs一行绑定到已发布b38的20472B后像；11个路径中的其他10行、原算法source_authority、历史资格隔离和校验器均不变。原24测试先复现3个错误，更新后24/24通过、exit0、wall1.677873268秒。NDU bridge仅在精确集合中加入已由现有依赖启用的四个模块：joint-action-table-owner、world-model-probabilities、neuron-multimodal-affine和ndu-coefficient-profile。来自实际失败job的460308B Cargo metadata保持原样；原检查失败、新检查通过、缺模块/额外模块/缺owner原生特性三项负控制均仍拒绝，五项结果符合预期。没有重算Cargo图，也没有把这些元数据控制写成Rust编译或HIA执行通过。见[时间戳完整原件](R2/V18/source/PR8937_TIMESTAMP_BINDING001_FULL_ORIGINALS.json.gz)、[NDU完整原件](R2/V18/source/PR8937_NDU_CLOSURE001_FULL_ORIGINALS.json.gz)及[五份失败日志](R2/V18/audit/PR8937_B38_CI_FAILURE_LOGS.json.gz)。它们与剩余已审阅修复的最终提交、独立审阅及实际门状态另列。

截至650，c35→7026→650差异与本候选64源/20原研究文件逐路径比对的交集是hepta-neuron/BUILD.bazel：main新增Phase numeric fixture，本候选新增Cell测试支持导出。最新b522还更新了scripts/check_codespell_evidence.py及相关通用审阅账本，合并时须按这些新前像重新比对，不能沿用“只有一个交集”的旧观察。当前PR仍固定c35，保留为普通候选分支；未覆盖main，也未把新main身份转作旧候选资格。

Windows Bazel shard2随后于10:50:10 UTC返回真实失败：129/176目标已执行，128通过、2编译失败、1 Memory目标失败、45跳过。两个编译目标在Worker测试库报告2个E0053及8个E0308，明确来自Ledger/Intelligence的两套workspace crate身份。已完整审读十份相关源，候选只给Worker的Agentd测试变体补两条原有类型依赖映射，prod target、crate_features、aliases/deps规则不变；独立审阅通过，实际新构建另计。见[源与候选](R2/V18/source/PR8937_BAZEL_SHARED_CRATE_IDENTITY001.json)及[独立审阅](R2/V18/audit/PR8937_BAZEL_SHARED_CRATE_INDEPENDENT_REVIEW.json)。

同一Windows日志中的243个不同Memory失败块都先命中既有SQLite ACL拒绝：242个经过公共fleet测试目录，另1个直接使用TempDir作fleet。不能把重复日志尾部另算测试，也不能从未记录SID推断具体宽权限主体。原检查保留；三文件修复候选已由独立代理冻结、根代理复核：Windows使用现有私有目录接口，两个local_outcome构造复用公共layout，明确新增cfg(windows)的dev-dependency。公共layout非Windows创建规则不变，但local_outcome两处的非Windows测试路径也改为temp/fleet。35份保全载荷身份全部吻合，243块中的1426原日志行独立逐项匹配。见[完整候选](R2/V18/source/PR8937_WINDOWS_MEMORY_PRIVATE_FIXTURE_CANDIDATE.json)、[原失败正文](R2/V18/audit/PR8937_WINDOWS_MEMORY_ORIGINAL_FAILURES.json)和[根复核](R2/V18/audit/PR8937_WINDOWS_MEMORY_ROOT_REVIEW.json)。原8,158,499B日志完整无损保存Library，未把受限尾部摘录当全日志。锁生成、格式化与当前绑定须包含这一实际新输入集合；当前仍不将Windows资格记为通过。

新的Cargo004实际在解析该候选时exit101（外层failed/exit1）：原候选误将目录path-utils当作workspace包名，codex-utils-path-utils不存在。按根Cargo实际映射和原helper导出，仅更正依赖键为codex-utils-path及Rust引用为codex_utils_path，两份纠正后像已全文核对，原候选、原静态审阅和失败日志保留。后继Cargo005已独立成功：原命令cargo update -p codex-hepta-memory --offline实际exit0、1.254935秒，外层succeeded/0，生成426644B锁45b81f181aeff697d6b35e8070ae0880f9a2cf36。根逐字比较整份锁与此前Cargo002锁，只有Memory增加codex-utils-path这一条边，其他解析不变；期间全部manifest身份不变。见[005完整原件](R2/V18/actual/PR8937_CARGO_SYNC005_COMPLETE.json)。旧Cargo004失败仍保留，Bazel生成另计。见[实际失败](R2/V18/actual/PR8937_CARGO_SYNC004_FAILED.json)及[两行修正](R2/V18/source/PR8937_MEMORY_WORKSPACE_NAME_CORRECTION005.json)。

11:12:42 UTC回读的晚CI已有40个job。原Linux native shard0完成22,862项：22,845通过、17失败、64跳过；17个失败各有框架原两次尝试，共34个panic记录，根没有重跑。均集中在canonical Agent/HTTP路径的零HTTP、未达proof回调或实际turn为failed。原Windows shard3另有6个Hepta测试直接读取owner仍持有锁的文件，返回Os33；shard4的authored CLI正例因无盘符/tmp路径被原绝对路径门拒绝，Worker编译仍是既有两套crate身份问题。Core/TUI的flaky目标单独保留，没有归因给Hepta修复。四份完整日志共24,398,549B已无损保存Library。

根已冻结另外两份最小source-only候选：CLI测试采用现有测试约定的Windows带盘符绝对路径；canonical Runtime把libtest自身current_exe改为已有cargo_bin("codex")，并在失败终态输出原error供诊断，返回行为与业务断言保持。根对实际helper路径类型、既有Cargo依赖和Bazel CLI运行数据做了来源复核。这证明一个具体夹具错误已定位，尚不能断言17项均由同一原因造成或已通过；Windows锁夹具的实际修复另列。见[两文件候选](R2/V18/source/PR8937_LATE_NATIVE_FIXTURE_CANDIDATE001.json)、[完整源与晚CI审阅](R2/V18/audit/PR8937_LATE_CI_ROOT_REVIEW001.json)及[原日志库回执](R2/V18/custody/PR8937_B38_LATE_CI_LIBRARY.json)。

Windows Os33四文件候选已冻结：历史Cell owner退出后再读原文件；共享参数夹具在owner生命周期之间保存完整字节，再经已有resume/reopen接口恢复同scope/fence；原runtime cancel→join→drop后保留完整字节比较。空writer/owner.lock仍保留为文件图条目，并严格要求普通非symlink零长度文件，其余payload逐字读取不变。生产锁、权限、签名、scope/fence与负控未修改。根已完整读四份后像及patch，独立审阅重放11 hunk、核10个原方法不变。夹具确实在两段owner生命周期之间释放锁，最终比较为退出后的净字节不变，不是live原子快照；这是source-only候选，真实Windows运行尚待新提交。见[四文件原件](R2/V18/source/PR8937_WINDOWS_RANGE_LOCK_FIXTURE001.json)、[根复核](R2/V18/audit/PR8937_WINDOWS_RANGE_LOCK_ROOT_REVIEW001.json)、[完整独审](R2/V18/audit/PR8937_WINDOWS_RANGE_LOCK_PEER001_ZH.md)及[另两文件独审](R2/V18/audit/PR8937_LATE_NATIVE_FIXTURE_PEER001.json)。

原b38 Windows Clippy于11:26:00 UTC终态failure，完整日志2940901B，SHA256 2cc2d0780bbec24f8eb2a8c5ec2f552e6efc007a0fd2dd2011437f17e37bf2ec。具体编译错误仍为Worker build方法依赖类型身份不一致的E0053，已纳入现有BUILD候选；该原失败不因候选存在而转为通过。最终格式输入为原20 Rust、Objective1、Memory2和晚到6份，共29 Rust，另Worker BUILD、Memory Cargo和两份实际生成锁；最终实际changed数量以原formatter结果为准。

对59源实际失败，原CLI先返回work取消错误，可能掩盖daemon先失败的原因。候选002保存first_completed并显式处理两侧成功/失败的四种组合；双错同时输出owner与work原始Display，保留原取消、await、timeout、owner约束。已冻结独立APFS COW源与cache的唯一三方法诊断：两条正常locked/offline build、原3个失败方法、0retry。远端启动调用及一次原key列表恢复超时，尚无jobID，故状态UNKNOWN，不宣称已经或尚未运行，不重复启动。完整源码与调用原件随V18保存。

另发现Darwin共享fixture默认临时目录可能导致超过103字节的Unix socket路径。已保全fixed57/c35各自before/after，macOS改用短/tmp目录并断言实际长度，其余平台不变。这是尚待真实owner错误/实际路径支持的独立候选，未改UNKNOWN运行树，未宣称3项失败已修复。

### 10.3.1 最终依赖、格式及HIA绑定的实际结果

以上逐阶段记录保留原失败；本节给出最终后继结果。Bazel018已正式cancelled/−15，随后仅对其原client执行停止和普通shutdown；四个原PID及日志持有者确认消失，任务局部user.bazelrc按原摘要移除，十项源输入不变。它没有生成可采用的新锁，不能记为成功。合并缓存022共383文件、302,019,041B，实际一次scp为1.611秒；新Bazel023在独立、固定输入上使用原`just bazel-lock-update`，于2027-01-01 13:09:44.974 UTC自然成功，命令exit0、墙时720.273445秒，随后shutdown0、cleanup_qualified=true。023没有收到SIGINT，也没有重派。此命令墙时不是纯计算量，waited-child CPU不涵盖后台Bazel server。见[018完整终态](R2/V18/actual/PR8937_BAZEL_CANCEL018_COMPLETE.json)、[022实际转运](R2/V18/actual/PR8937_BAZEL_CACHE_COMBINED022_COMPLETE.json)及[023完整结果](R2/V18/actual/PR8937_BAZEL_LOCK023_RESULT.json)。

最终MODULE.bazel.lock为1,778,500B，Git `fb7c41e3dcdfe872877c5355b66be4e1f9baee12`，已由根全文回读。与固定原锁相比仅七个JSON叶节点变化：zbus、zbus_macros、zbus_utils的版本键替换，以及移除zocket_0.2.3；其它MODULE元数据相同。九个非MODULE输入和全部Cargo manifest前后相同。Cargo005生成的426,644B锁仍为`45b81f181aeff697d6b35e8070ae0880f9a2cf36`。来源与结构比较见[33文件最终索引](R2/V18/actual/PR8937_FINAL33_INDEX.json)、[根回读](R2/V18/custody/PR8937_FINAL33_ROOT_READBACK.json)及[MODULE原字节](R2/V18/actual/PR8937_MODULE_BAZEL_LOCK023_FINAL.lock.gz)。

首个fmt004在原Rust格式分组完成后，因固定buildifier取得阶段达到内部300秒预算而失败；六个自有子进程均已确认回收。官方v8.5.1 Mac arm64 buildifier按固定SHA取得，原DotSlash fetch与版本调用成功后，独立APFS COW工作区的原`just fmt`于13:24:47.352 UTC完成，fmt036实际exit0、命令墙时1.010725秒，选择29个Rust文件和一个BUILD文件。相对fmt004之后的源码没有新增差异；相对最初格式输入的36,371B完整差分仍保留，涉及原CI报告的20份Rust源。1.010725秒不代表整个格式修复总成本。没有修改wrapper、版本或provider，也没有把首次失败写成成功。ROG另行取得但最终未使用的六个Rust工具归档116,800,244B/73.268208633秒单列为额外成本。见[fmt036原结果](R2/V18/actual/PR8937_FINAL32_FORMAT036_RESULT.json)、[完整格式差分](R2/V18/actual/PR8937_FINAL32_FORMAT_COMPLETE.diff)和[83份原日志](R2/V18/actual/PR8937_ORIGINAL_LOGS_AND_RECEIPTS.json.gz)。

最终32份源码及Cargo锁后像在独立b38工作树逐项覆盖后，运行原HIA生成器：before-check exit1，write exit0，after-check exit0，45项元数据测试全部通过、0 skipped，git diff检查通过。原操作墙时19.398134458秒、child CPU17.709031秒。最终实际变化为62文件：54份当前合同、8份历史逆投影，共321个current字段；此前47/49直接命中及55/57传递影响均为不同输入截面的估计，不再当作实际计数。当前74份inventories、8份inverse projections、189模块参数保持原合同。根从11个远端非递归tree独立核验全部62前像，再逐份核验62后像的长度、SHA256和Git身份。原四合同admission检查没有改动合同，没有执行新的native资格。见[HIA实际完整索引](R2/V18/actual/PR8937_HIA_FINAL_ACTUAL_INDEX.json)与[根前后像核对](R2/V18/custody/PR8937_HIA_ROOT_AFTERIMAGE_READBACK.json)。

MODULE锁不是原生成器的输入，Cargo.lock是。完整静态依赖阅读与独立审阅确认，可在不修改Bazel活跃输入的条件下，于独立COW副本提前进行格式化及后继HIA刷新。本次实际执行时，Bazel023已先自然成功，随后fmt036完成，再按最终32份后像运行原HIA生成器；没有重跑Bazel锁，也没有修改运行中输入。旧Objective单行时间戳候选已由这次完整原生成器输出取代，不再单独叠加。八份逆投影仅保持历史输入可恢复，45项metadata检查不替代新Windows/Linux编译、实际owner或模型收益资格。见[依赖审阅](R2/V18/audit/PR8937_HIA_MODULE_LOCK_DEPENDENCY_REVIEW.json)、[独立确认](R2/V18/audit/PR8937_HIA_MODULE_LOCK_DEPENDENCY_PEER.json)和[调度条件](R2/V18/audit/PR8937_FINAL32_HIA_SCHEDULING_ADDENDUM.json)。

最终独立审阅随后完成：全部241原件、74合同的5,953条来源及17,195个身份字段与固定清单及最终输入一致；321项变化严格为97个bytes、127个sha256和97个git_blob。非current的JSON类型、值、键和顺序保留，20份未改合同逐字不变；重写合同不冒称整文件字节不变。独立算法重放8逆补丁的75个投影出现项，均恢复原冻结身份，原45方法逐行全部ok。该审阅未重跑生成器、项目或native，结论仅接受此固定来源维护。见[完整最终独审](R2/V18/audit/PR8937_HIA_FINAL_AFTERIMAGE_PEER_ZH.md)及[241原件根核对](R2/V18/custody/PR8937_HIA_FINAL_241_ROOT_CUSTODY.json)。

最终代码集含104份已绑定后像，其中103份相对b38改变，另有三份原stderr日志的无损压缩替换删除；唯一已相同的objective_runtime后像不重复改写。已于2027-01-01 13:56:24 UTC普通CAS发布为`3b2d0c82b5ca7c85303dcf84e29bdf4e368a9795`，父提交b38，完整tree为`92d833a6829845ba36829cb331993303a077052c`。远端完整compare的106路径逐项相同，全部103个改变后像已完整字节核验；MODULE使用此前全文远端回读并再次确认新提交内同一blob。一次误用仅支持UTF-8的fetch读取gzip被接口400拒绝，改用明示支持的固定ref/base64文件读取后核对相同；没有真实字节不符或修改原科学文件。见[最终普通推送回执](R2/V18/custody/PR8937_FINAL_REPAIR_PUBLICATION.json)、[完整远端内容回读](R2/V18/custody/PR8937_FINAL_PAYLOAD_FULL_READBACK.json)及[提交与全部路径原API](R2/V18/custody/PR8937_FINAL_COMMIT_COMPARE_READBACK.json.gz)。

14:01:01–14:02:11 UTC的独立只读快照确认新head六条run及当时可见的10个job全部queued，runner_id=0、steps为空；不能由started_at字段推成已执行。CLA是startup_failure、0 job，workflow为active，具体annotation入口被连接器URL允许列表拒绝，原因仍UNKNOWN。没有重派、取消或改动工作流/权限，也不继承b38架构成绩。PR8937保持draft和原c35基线。见[完整17次原API](R2/V18/audit/PR8937_NEW_CI_READONLY_COMPLETE.json)与[有界CI结论](R2/V18/audit/PR8937_NEW_CI_READONLY_ZH.md)。

### 10.4 PR 8906 平台 required

离线 37/37 已实际通过。平台 run 53106882029 的 base/source 两 job 成功；最终 required 在 08:13:59 UTC **失败**：事件 base 113ce6c，实际 main 已变为 e367716，freshness 正确拒绝。两个子 job 成功不能写成 PR 当前可合并。

没有删 freshness 检查，也没有把旧事件重跑当新 base 资格。完整日志和实际 fresh/base 状态保留于[required 终态](R2/V17/audit/CI_PR8906_REQUIRED_FINAL_FAILURE.json)。

## 11. 剩余 blocker 和闭合标准

| blocker | 本轮推进 | 仍需的实际闭合 |
| --- | --- | --- |
| 轨迹可识别性 | 覆盖下界、隐藏信息反例、模仿误差界 | 允许的数据接口、共同历史和反馈覆盖 |
| 可编辑表示 | 读出、两状态HMM/EM实际运行，最新四相CTMC专用EM推导 | 真实 encoder、多模态表示及同预算对照 |
| 异步合并 | 同 E 步统计可加、旧统计反例、CAS 条件 | 多运营商丢包/延迟/版本变化端到端验证 |
| Circuit 收敛 | 延迟/公平调度/压缩证明；新增块反馈等价条件与有限残差门 | 真实 Cell 的域与常数、reset/switch 条件 |
| PoUW 统计 | 候选预算、随时检验、流式控制、归零反例及规范化财富新证明 | fresh feedback、去重、费用、采用绑定；新原型资格单列 |
| PoUW HIA | 37 VM + 37 native + 8 ABI，750比较全过 | fresh反馈、宿主owner及链状态接入 |
| 组件信用 | 同父相加反例、串行采用规则 | 交互贡献试验、实际合同结算 |
| Phase 概率域 | 19/19 功能修复 | 普通发布和新 runtime 任务资格 |
| 最新 Rust 集成 | c35 64源、重复方法修复、draft PR8937发布 | 新平台实际build/test/native及3项CLI诊断；最终依赖锁、fmt与HIA当前绑定刷新已有原成功结果 |
| CI 当前资格 | 已发布d87/b38修复；Blob size及多个实际门通过；两项新元数据修复有红绿控制 | 最终锁生成、fmt及45项HIA元数据已通过；新提交的build/test/owner等正式平台门仍须实际结果，运行或跳过不算通过 |
| Chain C32 / 吞吐 | 局部门记录 | 原 UNKNOWN 请求终态、16 worker/4 秒 |
| 多运营商闭环 | 接口与局部事实 | 保管/发现/加载/撤销/消费/结算连续原件 |
| foundation model | 条件融合、精确成本分配与整数扩容定理 | 教师关闭后的自然任务、遗忘、总费用、长期增长 |
| RSI | 局部编辑器/验证器 | 多代改进器更新的实际持久净收益 |

没有把所有状态统一改成“全部闭合”。已完成的有限门直接交付源码与原件；开放项明确到真实验收，避免将计划、作者声称、旧成绩和当前运行混在一起。

两项历史UNKNOWN在12:42 UTC又各完成一次按原host和原幂等键的有界只读恢复。Mac诊断与ROG C32均先返回pending，再沿原游标返回durable inventory source time budget exceeded；没有完整清单、权威ID或终态。没有重派执行，也不把查不到解释为未运行。原失败与不确定状态保留，见[诊断恢复](R2/V18/audit/N2B59_UNKNOWN_READONLY_RECOVERY002.json)和[C32恢复](R2/V18/audit/C32_UNKNOWN_READONLY_RECOVERY002.json)。

## 12. 持续工作与交付

连续主动工作起点 2026-12-31 13:33:04 UTC，20 小时点 2027-01-01 09:33:04 UTC。本轮在2027-01-01 09:33:07 UTC实际读回时已跨72003秒，随后继续双仓原件核验、CI失败定位、整理与发布；最终截点由CURRENT_STATUS记录。工作包含持续的推导、独立审阅、源码修改与真实实验；未创建按小时续研任务，未用人为延长的单个实验代替研究。这个跨度不是20小时CPU计算量。

发布采用普通父提交与预期 head 校验，保留其他分支、HIA 分支、原失败和历史证据。源码、证明、控制案、日志和 Library 索引V17由[原manifest](R2/V17/MANIFEST.json)和[发布回读](R2/V17/PUBLICATION_RECEIPT.json)绑定，新交付由V18 manifest绑定；[V16 报告](R2/V17/history/V16_REPORT_ZH.md)、[V16 状态](R2/V17/history/V16_CURRENT_STATUS.json)保留。推送与归档不计新增科学实验。

最终证据截点为2027-01-01 14:06:27 UTC，距本轮起点88403秒。后续正常Git推送、逐字回读与Library保存由外部发布回执绑定，不添加科学执行次数。共享工作区写满后，仅迁移本任务交付目录并逐件核对字节、mode、xattrs及symlink目标，原逻辑路径保留；未删除或修改其他任务文件。
