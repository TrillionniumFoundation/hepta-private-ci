# J-priority 共享 W 一步候选独立审阅

## 1. 结论与实际状态

**ADMIT_CONDITIONAL_SOURCE_ONLY**：完整读取的新方法、15 个顶层运行源码及选定继承 ABI 中，未发现要求修改冻结 MF 2dc1bb5a… 的新增确定数学或执行阻断。三份纯词核及最小闭包另见 word_core/ADMISSION.json；实际七组词资格的独立保存数据验收为 **PASS_SAVED_ORIGINALS_ONLY**，不是再次执行资格。

这不是当前 project/trial 的启动准入。冻结候选明确要求 provider 026960b9…、same-point 58b6b8de… 的真实成功两 F、同点 NDU、十 R。Root 最新报告两份 V4 F 已 exit1，原因是环境 metadata 的 list/tuple 表示不一致；这些失败原件不能填成成功来源。未来 V5 必须显式改版和准入；不能用旧 MF、root flag 或小词资格替代。本轮按分工未重新审阅 V5。

本同行没有导入候选、调用词核／QP／梯度／模型／投影／NDU／codec／目标／H，没有写 Git refs。实际执行仅为标准库元数据核验和一次保存数据读取脚本。

## 2. 原字、差分与全文范围

| 对象 | 字节／成员 | SHA256 |
|---|---:|---|
| 父 SOURCE_MANIFEST | 139950 B | 2dc1bb5a17f4c006f82b60d6e7507db721c8fff866d0c58ffb920b3f63bc83f5 |
| 父 HANDOFF | 2902 B | 32360cbee6166ba95b4ff17d643919abe451fb5506a83973b49648b1c47b4006 |
| 父源码 ZIP | 4288499 B／620成员 | 77cf0ef2007e83027e5f9cc544cf0e1ea66c2c75e91d8bca52c77f63f1af87c5 |
| 纯词闭包 MF | 933 B | d7991b6dcdc1f6ae1648d425530e880dac0f4960015200881d89f844554e4d63 |
| 纯词闭包 ZIP | 176824 B／8成员 | 6b94496a49f22772f7f19871f608ecc0cc0122ee87042583cc23ca42b33451c8 |

全字核 619 payload／620 ZIP 成员、CRC/SHA/EOF、无重复/越界/符号链接成员，291 Python 仅 AST；FULL_METADATA.json 有 2423 项纯元数据关系。纯词闭包另有 39 项检查、3 AST，后者是重复来源检查，不能相加声称294独立源码。

对 equal-five V1R2 MF334e3bde…，旧12顶层模块只有 sw_contract、sw_proposal、sw_sources 改动，另9件原字；新增3份 word 源。505件 same-point 58b6 原字不变，方向依赖 MFcc146158… 及其有理 QP 原件逐字核同。

全文语义读取：全部15顶层Python、5份正文、SOURCE_DELTA、7模板、FIXED_COUNTS/RESOURCES；继承全文读取 quality_routes、feasible_direction、bounded_rational、eg_replay_sum、eg_sources、gc_contract、gc_retention、gh_retention、gh_capture、h2_calls。READ_LIST.json 列准确路径/SHA。未把619件身份检查称为本轮619件全文语义复审。

## 3. 五列来源与代理最优性

sw_baseline 绑定真实 source/run、原binding hash、native终结、完整 INDEX、十ticket及六个保存条目。全旧大档/normal的独立准入仍是root义务，函数没有冒称自己重读全部旧档。

五次原 aggregate_column 各消费两份不同R journal，核完整gradient、replay typed join、forward/cotangent ticket、原F journal、实际seed字和共同W。两行F32 partial提升到F64后实际相加；context posterior已在seed，不重复除二。这是保存条件伴随，不是跨进程统一IEEE导数或changing-output硬codec梯度。

新propose核五列名称、W全字/SHA、(768,d)、d<=2048、同point source/run。完整原F64请求和代理返回先保存再引用ACK；没有缺H补零或跨点借梯度。

整数20bit最近偶数代理、Gram和原字斜率的完整手推见 word_core/REVIEW_ZH.md。代理误差逐坐标<=2^-21；Gram分子<2^61、分母2^40，原PSD/256bit输入门未放宽。代理可能改变近零、抵消和活动面，代理HOLD不等价于真实梯度或硬任务无改善。

quality_routes.j_priority 只传四个零右端，复用原QP：
min 1/2||d||²-b_J·d，b_m·d>=0。
接受KKT给 d*=b_J+Σλ_m b_m、λ>=0、slack>=0、互补，故 b_J·d*=||d*||²。严格凸目标给唯一方向，不要求唯一乘子。非零才有代理J正斜率；零仅是该代理保护锥一阶停点。奇异面不造解、资源/位数拒绝和缺KKT只返回HOLD，未冒称不可行。

原QP至多16活动面，完整面返回先保全后判定；本消费不依赖浮点逆误差来制造KKT。

## 4. 真正的位移与硬端点

同一正标量 S=max(1,Σ|c_i|) 缩放系数保留零右端约束符号；源码完整保存精确系数及实际F64词。系数下溢、顺序加法与maxabs共同缩放不被称为精确KKT lift。不能把此规则无条件推广到正margin。

固定只生成一个1/16候选并实际转F32，完整trial64/trial32先保全，非有限即拒绝。随后对五原F64列和实际F32位移作整数点积，公共分母2^1223；这是保存原字的精确关系，不是FD或硬导数。实际W变、J严格正、四H非负才成为CANDIDATE；否则NO_WORD_CHANGE/HOLD，不试第二步长、方向或精度。

这是一种保守方法规则。保护四个条件列不代表所有有限可行改善都已被搜索，特别不能因某一有松弛的H条件列被保护，就否定其它可接受端点。

CANDIDATE只打开下一门。sw_cached读原两F完整typed缓存与共同W，真实重做八Linear／八pool，返回新profile两ticket；旧tower forward不重跑，新值不能冒称旧F或完整新encoder。实际调用返回ACK须同run/phase且严格递增。

trial独立normal，不自动派发。它核project完整成功、同source/point、完整W和两ticket、同checkpoint/观察/数值环境，重新生成两行N2 physical/raw/output。完整费用与baseline原字身份相同。新W改变状态后，原固定state-dependent ψ重新计算；固定ψ权重不等于各节点rho/kappa/A数值不变。

18bundle／72payload完整emit/seal/读回后，才读三份已授权已曝光target export，重算18次硬四评分；target law必须与baseline相同。八新native LIN、零VJP，47个CE cell／94 raw-CE调用，不借旧child value或native handle。

最终原sw_accept以两个完整J/四H保存F64词转Fraction比较：J_trial>J_initial且四H各自>=initial。只有一次候选，所以current=initial；不是多步移动地板。J为原raw-log净NDU，四H为normalized gross-quality CE。负结果选回原W身份且保留；不覆盖模型/checkpoint或自动部署。

精确词比较没有提供整个生成器/codec/IEEE的实数包络，条件伴随不变成硬生成导数；两个输入均是已曝光开发样本，不称holdout或自然泛化。

## 5. 保存、数量与资源

新增proposal正常完成分支记录数为2B+F+31，B<=384、F<=16，故<=815，低于896硬门。五次原aggregate记录另计，仍受全局store限制；815不是完整project全部记录数。

原F64列12MiB、代理6MiB；五原列60MiB、五代理30MiB。一次lift返回term+partial_sum为24MiB，低于原32MiB graph pool；单数组12MiB低于16MiB blob门。无CAS去重假设时新proposal显式大body合计<=252MiB；这不是完整typed/RSS界。exact标量metadata单1MiB/总32MiB，Fraction与大斜率分子显式字符串投影，无JSON浮点替代或typed i64误用。

C.keep核真实durable/sequence/SHA；exact块回调沿同一入口，不造ACK。原store保留全typed/raw/dense tuple与alias，完整原件比较后ACK；关闭全图读取后才成功。deadline、native终结、保全无错及完整归档必须同时成立。

Project work2400/close600/absolute3000/normal3300，CPU2700/3000、AS16GiB；trial3600/900/4500/4800，CPU4200/4500、AS3GiB。旧source/environment/完整R读取、保全归档全部计在总门内。块check之外还有不可捕获绝对timer；超限保留首次失败，不裁剪或延长。资源是硬限制，不是实测足够性保证。硬终止只保证已经durable的前缀。

## 6. Root唯一词资格实际的独立保存数据验收

原job **1a2bce48033-49c7-9068**：真实normal succeeded/exit0、完整durable、stdout86B/stderr0。读取实际START的job.id并核请求host/executable/args/cwd/key，不把顶层不存在的job_id当准入，也未经过JS Number解释64bit请求指纹。

原ORIGINALS.zip **47763B / 06845698869d6ffe53b2acf8dbf0ee27a661cf39ea5a24895c6111e98964456c**，7成员全CRC/SHA/EOF与盘上原件及receipt一致。全46journal帧核offset/顺序/SHA/EOF；11请求、7返回、4预期ValueError、18内部检查、1Gram块、3斜率块、1实际拒绝ACK返回、1complete。source before/after相同，三Py仍为已审父原字。

独立saved-only读取脚本 read_word_actual.py 运行一次，仅解码原JSON/bytes/Fraction和比较已有关系，131项保存关系全部通过。它没有重新调用proxy/Gram/dot/QP/模型。逐案原返回匹配源码预声明常量；Gram块与全返回、斜率块公共分母与全返回、18 observed与对应原返回、四拒绝完整异常/顺序、缺ACK先保留再拒绝均已核。资格检查数仍是18；131不能加算为新实验。

原receipt elapsed词00007f1318393440，小端F64显示约20.223023622995242秒；保存测量CPU user约0.0379秒、system约0.011秒，以原词为准。不得把normal墙时当CPU或高维训练性能。此actual只闭合七组合成词核，原RESULT明确actual_shared_W_proposal_or_endpoint_qualified=false。

原资格ZIP、全部normal原件、完整返回/receipt和root读回说明逐字保留在 word_actual/originals；本同行结果 word_actual/READBACK.json。纯词源准入小结保持原字，实际验收为后置新增记录。

## 7. 下一真实门

完整方法尚需成功的两F、同点NDU与十R，以及明确的新provider来源适配。当前V4两F失败不追认成功；完整candidate高维QP、新W、缓存投影和新硬端点均未执行。本审阅不改变旧equal-five、provider或same-point冻结源，也没有授予新目标/重跑/部署权限。

