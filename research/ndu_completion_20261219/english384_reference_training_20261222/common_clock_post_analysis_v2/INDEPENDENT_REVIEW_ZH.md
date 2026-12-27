# Common-clock post-analysis reconstruction v2：独立源码与执行接合审阅

## 结论与范围

完整静读 CORE_INDEX de69a8fdd826feb4b5dacb7cd12a5d01592df8f0 所列七件新 Python 源（合计88,240 B、1,636行），有限步证明 bundle f74058b8f3d9c5adace786be2299dbfc462f649c 内三件全文，以及最终 INDEX 566d861f46d72170f69d603e7ad745778b79922f 所绑定的全部19件运行源、materialize_post.py、源差分和执行合同。限定在已核原件及明示的原运行准入前提下，未发现可以确定的正常路径数学或执行接合阻断；不要求修改冻结候选。两个独立大模板与完整清单亦已全文核同；未发现新的源级阻断。

这是 source-only 静态审阅。未执行 Python、compile/import、梯度、拟合、teacher、typed readout、rollout、模型、H 或宿主命令，没有读 CAL/UJI/test，也没有写普通 ref。本报告覆盖19-source freeze、AUTH/template、九输入map和materializer的静态控制；它不将源码内的未来准入检查冒作已经发生的完整材料化或科学H。新源明示是丢失未发表草稿后的reconstruction，不冒称旧草稿原字。

## 1. 原件与语义覆盖

首批九个外部对象（core index、七源、proof bundle）共126,649 B；最终index/review bundle两件446,733 B；最后CONFIG/REQUEST/MF三件708,956 B。合计14个直接读取对象、1,282,338 B，全部核完整bytes、SHA256和Git blob ID。proof bundle内三件另核完整bytes/SHA256/Git ID，合计33,747 B；最终32payload合计1,302,856 B全部逐项核同，含19运行源。三个原H/Root审阅侧件53,453 B亦从CONFIG的原UTF8正文核完整身份。这些嵌入内容验证与14次直接读取分别登记，不重复计为额外Git fetch。父科学actual publication 1ad45f5d1c1d8ab9d703e610066c5884c6f02727由冻结合同绑定；原九个数值输出没有在本审阅重取或计算。最终bundle中的原运行清单、Root准入模板、原数值catalog及继承epoch源已经纳入静态接合。源码pin、旧实际接受条件和新宿主首末检查仍须在实际运行成立，本文没有凭模板替它填true。

全文覆盖 joint_post_math.py、post_readout.py、post_transport.py、post_programs.py、run_post_analysis.py、minilm_start.py、post_entry.py；后续又全文核继承的五件runtime支持源和全部JSON运行合同，以及417行materializer。有限步证明451行、两个JSON合同和最终123行后验说明均已读。读取、嵌入内容核验和由差分重构父源在AUDIT_READS中分列。

## 2. 最终梯度与约束优化后验界

joint_post_math.py:83–121核200个已存whole-four commit及非增链，明确all201_objectives_recomputed=False。它不重算201目标，不验证各次BLAS梯度全误差，也不宣称实际PGD收敛率。最终candidate/accepted/导出words必须相等，最后iteration=199。

124–255从320×800原Q24特征与3,204实际F64参数词解析精确有理数，重算1,280未裁剪实仿射值并接原readout。合法槽896、列覆盖[320,128,128,320]，非法target保持None。四列两384维L2、32维L1与bias的s=65535/65536内缩约束逐项核，不把Q24格点当连续最优集合。

精确梯度针对原有理区间中点/64，不假造未保存actual-Y表。令E=(896/320)eps²，eps为原utility conversion-error上界/64。源码用|Fdata,mid−Fdata,Y|≤2√(Fdata,mid E)+E，||gmid−gY||≤√(2LE)，并核ridge与原actual-Y目标精确相等。这由同一B_i的正定性、B_i≤I与充分Hessian上界L推出，缩放只处理一次。actual_Y_gradient_enclosed_not_reconstructed=True正确。

C是对称连续积集，D覆盖全C，故g·theta+h_C(-g)的outward sqrt及±D delta_g包围真实FW gap。以Glo和充分L，psi=Glo²/(2LD²)（Glo≤LD²），否则Glo−LD²/2，是可行线段上的optimum gap下界；min(F_Y(theta),Ghi)是上界，使用F≥0，未暗减常数。它不自动下界离散Q24格点gap；源码未作该声明。

R²=19s²/16、mu=1/410117推导成立。mu来自kappa=1/4、lambda=1/1024、每列≥2/5覆盖、||mean x||²≤800。未正则化bias由覆盖和ridge联合控制。约束最优VI给H-范数距离界，不能反用内点L·distance²/2公式。

## 3. readout、表示与优化不足

post_readout.py:21–93接完整episode/history/group、observable support、800词特征、mask、全部原Q32 scores、clip_delta、quantized_minus_clipped和unique-else-abstain selector。只是核原typed结果，不再调用native readout或另选动作。

94–125对同cell的M条一致行，用H≥(2kappa M/N)llᵀ得合法动作最优仿射score距离≤64√(N gap_upper/(kappa M))。仅严格间隔时报告“同一实际目标连续最优点不能反转这一对仿射分数”。这不是clip/tie部署最优证书，也不是一般表示不可学习性。未投影负梯度方向只作诊断，不是新参数提交。

126–147的同800+mask桶核原deterministic output sharing；区间分离给有限uniform-error/same-action worst-regret下界，不把下界0当足够表达能力。备选policy风险未计算。

## 4. 同 law、同 pair 的 regret 与风险

post_transport.py绑定原graph/teacher/fixed candidate/witness，仅遍历candidate可达图。合法choice的全部oracle Q与child对应，选择仍是保存的共享public policy。service子支持为同一正质量分割、duration=1、held-P及两prefix的P0/clock保持。

原mean_secant_interval数值有效性明确继承已接受producer；新核不调用exp/flow/teacher，也不独立重新认证该区间。它核同一oracle/candidate pair的值、support、children、capital、direct/recursive/intersection/local/U。正向incoming质量累计与反向同端点因子有限和精确相等；区间相交只作共同外包，不称点值恒等式。

post_prefix与EP11分列，后者加入T0→prefixL→prefixR，I0和随后公开packet分区保持。根按同一64原子law聚合，没有每节点另取worst-mu或两个独立min之差。两个错误风险用原p和整数error masses，不乘utility secant。scalar teacher仍为无风险约束oracle，其gap不推出风险可行或risk-constrained最优。

66–79只在child_U>0时以原U/child_U恢复Q96上界乘子；child_U=0时原U必须0，另取有理exp上界只乘零子树。没有新增exp或伪造正收益。

## 5. cheap 与完整程序费用

post_programs.py在同64worlds核独立fixed_LR_emit与queried根action0终态。前者无selection/query，后者仍付一个router：
- 共同原counts encoder=4、head=2，包含两个prefix；
- cheap全局止时6，charged compiled LR止时7；
- 额外query费1/4096、资源[0,0,8,4,0]，不退款；
- 同inputs/packet/head returns、paid/completed/output保持。

64条既存replay是逐字段验证，new_transitions=0。used+held+remaining、start/completion、true P/P_hat、原路由、付费头阈值、缺输出按错、末端费用均接同图。均值terminal gain=错误贡献+名义fee saving为恒等式；EP11_minus_terminal_correction不是单一因果归因。

post_entry.py:151–159将新EP11 gain interval、两risk delta、mean terminal f0 gain及门布尔值接已接受旧summary。旧负质量和production_adopted=False保留；未改候选或门。

## 6. 有限步证明

§1–6的Hessian、连续积集、强凸、有条件理想PGD/扰动式、支持gap、target/ridge/内缩误差及clip/selector分解成立。实际F非增不推出1/T率，未存actual-Y表通过转换外包处理。

§7–8用同条件均值pair的非线性flow secant，保留shared held-P、两prefix和完整11单位时钟。风险与utility分开运输。训练质量nu=M/320，普通policy占据d≤M/64=5nu、至多3choice，给同FIT64 contrast项√(30D_Y)；完整实现正因子可用3。须满足固定覆盖/单world不重复访问同cell前件，不称总体学习率。cheap比较A−D的A不可省，两个风险门独立。反例区分可行非增、边界最优、alias、clip/tie和未覆盖域，未把参数最优转为无条件策略收益。

## 7. 输出、失败与计数

run_post_analysis.py顺序保存五科学原件：FINAL_GRADIENT_AND_GAP.json、DEPLOYMENT_MARGIN_DIAGNOSIS.json、REGRET_ATTRIBUTION.json、COMPILED_LR_AND_LEDGER.json、POST_ANALYSIS.json。entry另保存EPOCH_BEFORE、SCIENCE_STATE、EPOCH_OBSERVATIONS、RESULT、OUTPUT_MANIFEST；正常9 MF members+MF=10，不重放原44输出。state须全阶段和persist receipts完成才complete。

错误保留活动阶段与已写prefix。收尾读回已访问原输入、sidecars、fractions inputs、source/AUTH与runtime snapshot；显式close错误进入CLEANUP。晚期RESULT/MF/write/readback/free/deadline失败仍返回H1，早期RESULT里的passed不能单独替代H+summary+全部MF。硬kill不保证Python finally完成。

固定算术尺寸：参数词3,204、feature词256,000、affine products1,025,280、legal gradient products717,696。它们是标注工作项，不是全部机器指令或物理I/O。gradient阶段sqrt11次，readout每group再2次，共11+2G≤651（G≤320），总帽2048。FINAL_GRADIENT的work是阶段快照，后续aggregate exact_arithmetic继续计readout sqrt，两个阶段计数不应要求逐字同；无须改源。

Fraction rat/pair/bounded为8192-bit接受门，不是Python内部每一步乘法的逐指令插桩。固定原件身份和H时间/内存仍必要；每行/节点tick不是单个系统调用时限。

minilm_start固定WORK180s、FINAL225s、显式read-request512MiB、write64MiB、read/write call32768、open16384、file4096，startup free floor2GiB含写headroom；它承认import内部IO不由app meter完整认证。AUTH仅startup要求600秒余量，收尾是同完整pin/metadata，不是再核600秒。无新增Owner/subprocess/download/compiler/model/fit。

## 8. 完整运行源、输入与数值epoch接合

SOURCE_BUNDLE.json 354e915697c2300313813b6a1788a098678dbcc9 含19件、210,811 B，其中12件Python；SOURCE_FREEZE b7bc39d535d0acf3064a8c9e3ee2ce0dbce03960列18件，其自身补成第19件。全部内容按最终索引核bytes/SHA256/GitID，七核心与首批完全相同。SOURCE_TARGET_MAP的每个源名、目标绝对路径和pin均匹配。

POST_INPUTS固定九个原输出、13,333,395 B；每件均与嵌入原OUTPUT_MANIFEST的对应成员相同。原RESULT与MF另计1,618,568 B；三个新复制的原H/Root审阅侧件53,453 B；三个仅只读的旧Fraction侧件594,228 B。原科学43个MF成员加MF共44文件，未把本次新增10输出混入旧44数量。这里核的是完整冻结身份和消费代码，未将九个数值输出重新执行或全部重新取回。

原数值epoch支持源为 minilm_epoch a5f122db、rescore_runtime e1a2291e、recovered_runtime 14bc62ea、bootstrap a2ae8571、recursive_runtime 77895760。旧recovery/Torch函数仅作为未调用的继承定义，post入口的MiniLmEpoch覆盖实际preflight/模块/map方法；本次没有Torch、NumPy、ORT或tokenizers工作。bootstrap是实际import依赖，已在19源内。

NUMERIC_BINDING完整保留原182文件与104,570,698 B，再以原Fraction观察添加10个实际文件、281,398 B；空alias表按原字消费。10个新增身份由原3侧件与9个原stdout分页接合，不从当前路径猜版本。旧allowed source roots仅替换为新SOURCE，不把旧inode冒新源身份；Python3.14.4、原解释器/库路径以及192 runtime文件均保持完整前后身份检查。模块/maps首末全核，19本地源亦入epoch。旧observer仅1constructor/0forward的范围未被升级成旧13项资格或本次新数值成功。

AUTH四个可填字段严格为approved、source_publication、source_freeze、expires_at_ms；运行预算、原actual证据、Fraction扩展及其他字段不能随批准改变。主REQUEST精确传AUTH的完整SHA和固定freeze SHA。startup要求600秒余量；收尾只核原AUTH完整pin/metadata，不能写成收尾再次600秒。新运行actual字段均为null。

## 9. 精确父差分与路径隔离

PARENT_DELTA.patch f583d9e67587a669d184128c4a19778e0dbd70b1含23 hunks、+1216/−341。独立逐行反向重构父源，再正向应用，均与完整新件字节一致；没有换行规范化。三件非空父的bytes/SHA256/Git blob ID全部等于冻结父：

|父源|完整blob|字节|
|---|---|---:|
|minilm_start.py|10f993d51ea388add1d54995d0fab39e9c004a2e|21732|
|common_clock_entry.py|60f25cda3cb71c64b544d5bb7ef6592d3e3a9271|19357|
|materialize_common_clock.py|fca81763ebb1b154a764309820b26c89f2d9cd22|18836|

这三份父正文来自可逆差分重构及完整identity校验，不声称另行fetch旧父。五件纯新增核以/dev/null为父。39个保留helper逐函数核同；最终判据仍是完整双向字节差分。

新根固定为 /dev/shm/ndu-english384-common-clock-post-282018167c22-v1；SOURCE为其source_v1，AUTH为transport_v1/AUTH.post.json，未来输出为run_v1。原科学根 /dev/shm/ndu-english384-common-clock-joint-282018167c22-v1 只读，原输入、旧Fraction证据及旧失败/质量结论不改。没有免费state restore、额外fit、teacher或policy rollout。

## 10. 材料化器及其失败边界

materialize_post.py d501158c2ff1413f696601b4639e1b5a5efb1259共19,599 B、417行。配置仅bundle_utf8、authority、parent_evidence_utf8三键；输入≤1 MiB、完整SHA先核。随后核整个226,989 B bundle、逐件encoding/bytes/SHA、精确成员集、freeze、AUTH模板差分、三个原H侧件完整原文，以及旧Fraction三原件首遍。JSON重复键拒绝；成员名平坦且安全。

全部12件Python先compile exact bytes，**首次新写入之前全部完成**；不exec/import候选，不调用Owner、subprocess、编译器、网络或科学操作。新根必须不存在且路径组件canonical；新目录0700，文件0600、O_EXCL/O_NOFOLLOW/O_CLOEXEC。源19件、实际批准AUTH一件、原H侧件三件共23payload完整write/fsync，再两遍完整读取、SHA和metadata一致、目录集合精确。旧Fraction三件再次完整核同。run_v1不创建。

receipt第24件独立create-only、fsync并两遍readback；最终目录集合、剩余空间、close和deadline全部通过才stdout passed/H0。中途失败保存已创建前缀，原文件不删不写；晚close或最终门失败即使receipt已有passed字段仍H1，不能单凭receipt批准。H硬终止不保证Python finally完成。

预算独立复算如下；是显式逻辑请求/返回/写字节门，不是总物理I/O或资源预留：

|材料化项目|精确上界或计数|
|---|---:|
|源payload|210811 B|
|批准AUTH帽|16384 B|
|三个原H侧件|53453 B|
|23payload写入上界|280648 B|
|receipt帽|65536 B|
|全部新写上界|346184 B|
|含最大stdin、两遍旧Fraction、两遍payload、两遍receipt的返回字节上界|2929400 B|
|正常无short-read opens/fsync|82 / 28|
|read-request / write硬帽|8 MiB / 2 MiB|
|read/write calls / opens / fsync硬帽|1024 / 1024 / 256 / 128|
|H / work / final|120 / 90 / 110秒|
|memory / CPU|256 MiB / 200%|

source-only材料化中的语法compile是未来动作；本独审没有执行它。源码静读及字节差分不能替代实际Python parser结果。

## 11. 科学请求、额外开销与验收口径

科学H240秒、work180秒、final225秒、memory1GiB、CPU200%。主应用显式请求读512MiB，epoch另2GiB，合计2.5GiB；opens分别16384与4100、合计20484。主写64MiB、单件16MiB、4096文件帽；正常五科学输出加四执行输出，再MF共10件。2GiB free floor及初始64MiB写余量保留，现有free观测不构成预留。imports内部IO明确不由应用meter全部覆盖，不能把上述opens当整个解释器的所有文件访问。

正常精确算术尺寸及sqrt分阶段口径见§7。BUDGET登记pair_direction_products_upper=512640是保守帽；按冻结mask最多(896−320)×801=461376项，不是少计。所有8192-bit门、节点tick、总H上限各有独立含义；不将它们冒作每个大整数内部操作的计数或单syscall取消保证。

技术接受须完整原H0/终态/stdout、RESULT/所有MF成员以及晚期close/收尾结果接合。旧负EP11 gain、风险失败、production_adopted=false不因新后验核成功而改变。最终梯度/误差界是本次新的只读分析工作，不能称零运算；其余teacher/模型/fit/rollout/exp/CALTEST调用均为0的源码合同。

## 12. 两大模板、清单与原H字段接合

最后独立读取的CONFIG f34015eab6d311babde4641d48431581edeceaeb（314,219 B）、REQUEST 5a7a667095e3aa22ebb4f91c4ce65f0eace8142d（387,551 B）和MANIFEST a83026b3d0e6e7e2dd2bfd4d67257090e6d21780（7,186 B）完整bytes/SHA256/GitID均同。MF的32项和最终index/review bundle的32项逐项一致，全部payload当前完整可读、合计1,302,856 B；没有以只读清单代替源码正文。

CONFIG的bundle_utf8与完整SOURCE_BUNDLE原字相同；authority与AUTH.template的原字段一致；三parent_evidence_utf8逐件保留原始正文，不重新序列化。REQUEST的stdin与CONFIG原字一致，args[4]与materialize_post.py原字一致；其host=rog、executable=/usr/bin/python3.14、-I/-S/-B/-c、H120秒/256MiB/CPU200%与材料化合同一致。args[6]仍为待填实际stdin SHA，dispatchable=false；只允许Root填四个AUTH字段并按真正编码重算stdin SHA，不会替Root猜publication或批准。

三个嵌入原件分别为Root review 22,950 B、H status 562 B、H read 29,941 B。原H job/digest、H0/complete/durable/terminal、无timeout/cancel/retry，以及stdout9640 B/stderr0的raw hex与UTF8正文、offset/size/next_offset、dual EOF和记录长度全部接合。Root review确有219项passed；这是原接受记录的静态字段核对，不是本独审重新执行219项。原summary的200更新、8typed、44输出、0constructor/0forward、无first/late/cleanup error与consumer字段一致。原MF members是43键object（Python len计键），不是数组；加MF共44文件。

原Root review technical_run_complete=true而quality_improved=false，summary production_adopted=false、cheap LR的正收益/双风险联合门为false均保留。新源没有用技术H0替换质量判断，也没有以原observer的0forward构造成功冒作MiniLM原13资格。

## 13. 实际前件与结论边界

全部19运行源、materializer、父差分、数学证明、32payload清单及独立大模板已完成本轮静态审阅。当前限定范围未见新的确定正常路径阻断，不建议修改冻结源或扩病例。

原九个数值输出没有在本独审重取或重算；本次材料化、科学H、最终梯度、F/regret值及新输出均没有执行。新执行身份、资源余量和所有首末检查仍由Root单独实际取得。源码审核不等于Python解析器运行，不保证固定时间/内存帽一定足够，也不替代最后H/全MF/late-error接合。

本结论不作性能、统计泛化、风险最优或采用声明；原负结果保持。未新增候选、门、试验或普通ref。