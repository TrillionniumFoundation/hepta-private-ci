# 实际状态驱动的共享 T：development N2，独立 v3r2 候选

## 1. 新合同与固定来源

本包在本次实际返回的根状态和四个一次 continuation 状态上使用同一个新 T。固定原 owner 的23块829287词、独立kernel32词、输入、readout、head、driver及ψ。T明确新增6392词，全零初始化；它不是恢复或重造旧参数。最多两个事前固定LP提案，无重试、换seed、改j或追加步数。

固定原ordinal0/1：P25_05/P30_113、participant:P25/participant:P30。所有16行均已development曝光，不能称新holdout。顺序不按新reward选择；按完整ObservedPacket.identity排除旧两条Stop-ceiling输入。公开原件及完整64次encoder来源来自保存manifest，本包0encoder；每组6144B raw/unit F32仅将unit的768词提升为F64，不再归一化。

原23块只能来自成功missing-text v2 shared_all_paths：owner f7b9ffd39ea958fa0addad90127884c603a9997ada709ba9e435130cb544ff66，NPZ6640040B/SHA820e2228152e19ac8a56165f60d712255cc2f1a2472b0babcfe3553201aed5bd。经原构造器恢复后完整seal及逐词核同。Kernel只解码原成功compact63成员中的weight/bias两件，不解码其G/M或旧cohort输入。T的weight(4,94,16)、bias(4,94)位于[-4,4]，beta=1，identity绑定原owner及当前完整源码manifest。

## 2. 真实前向与共享中间值

本包是独立depth1 profile：每行root Emit、A−、A+、B−、B+五终端，子节点强停。原actor/kernel/16 q.step算术原字继承；A/B与事件枚举是预声明的完整有限路径，不是新learned policy。paid末状态真正进入learned16→完整四头→T→原compose/codec。旧Tree、Bank.reward_targets、work()不伪造、不放宽。

初始10终端实际执行10次input/initial/四头、8次actor/kernel、128个q.step；每分支重复root工作完整计入实际成本。另对2个原static重新compose，逐字验证零T保留四模态硬payload。

训练后的12候选只重跑新T及真实compose/codec，复用**本次同owner/input/kernel**已保存的实际状态、readout和原四头。它们不叫新encoder/QVI/head前向，也不复用旧hard G/M。任何非T参数、输入、law、ψ或费用改变都使此中间值合同失效。全部12新输出重新评分。

## 3. 有界标签与参数提案

每输入取原missing byte offsets的前min(4,n)位置；目标不生成mask。对每个真实终端，有限byte-Levenshtein DP在ASCII33..126替换族中求最小距离，其他字节固定。当前文本属于此族；全表、backpointer、traceback保留，并由原codec.edit_distance重新检查新旧完整byte距离。不同路径可给不同标签，不强制同context所有path文本相同。

令x̃=(实际16特征,1)，原logit差Δl。每个正确标签t及竞争c要求 Δl+(W_t−W_c)·x̃≥γ。共享四slot共6392参数，加γ一次highs-ds最大化γ，盒[-4,4]、γ∈[0,4]，上界3720行/130200稀疏项。shared_T使用10个实际状态，strong_direct_T只用2根；同容量、同solver配置及资源上限，Direct允许不花剩余预算，不宣称实际算术量相同。

完整CSR和OptimizeResult先保留。status0不构成证明。新 v3r2 对 shared_T 与 strong_direct_T 使用同一独立后处理：仅将6392个参数夹到原闭盒[-4,4]，保留原 gamma 及所有未越界词（含正负零），原 solver 返回不改。只有 projected_x 在完整原约束上的精确 Fraction margin 全部>0 才支持提案；owner 从 projected_x 构造，否则恢复零T。原 gamma 不是投影后 margin 下界。精确word margin仍不证明普通F64或硬argmax行为，所以12候选都实际执行T/codec并逐完整文本核对拟定标签；所有窗口最终同时生效。LP只是监督提案，不是硬codec或全局NDU梯度，不是全网最优。

## 4. 目标门与跨主机准备

Root可在独立operator preparation中预置目标原字；实际descriptor/body读取次数和完整日志SHA必须单列进入绑定。该I/O在科学门外，不能宣称全项目target_reads=0。

科学顺序固定：12初始bundle/48payload写入、fsync、完整prefix及typed读回后，才读2个committed row descriptor与2份text监督；两个LP后，12新bundle/48payload再次完整封口，才读其余6份目标。随后全部24终端作四模态joint评分。共8次科学target payload读取/8 decode、2 descriptor读取，无postcheck重读。文本监督复用是明确development训练评估。推理入口无target/标签/路径/评分参数；TargetGate私有对象不传通用Meter，只保存完整显式绑定。

目标描述严格使用成功 GenV3 的 Range ABI：`{row,source,targets,trace,partial_source}`，并逐项核对 row.id/candidate_index/source_group、原selection/source URL及四个name/bytes/SHA。旧草稿的顶层ordinal格式已在冻结前纠正，原稿和精确差分独立保留；不得将旧检查写成已通过。公开PRIVATE_DESCRIPTOR_ADMISSION原件仅承诺路径/哈希，不含目标正文。原row上的prospective标签仅为历史来源，本次仍是已曝光development。descriptor完整bytes先由Meter保存返回，才JSON解码或索引；typed返回保留tuple/Fraction/原数组，最终JSON只作明确投影，不声称投影与原类型相同。

两次phase seal只认证当时已完成返回；整个normal成功、archive、source后验另验。内层serializer/decode/visible/corruption/quality各原调用都有独立request/return，失败保留实际前缀。v1的begin及before snapshot移入v2 try，v1不覆盖。

## 5. 递归NDU、外部CE和费用

eta4、原状态ψ与原native两点population C/B/Z/cubic固定。两个动态mode×2行×2action=8 fresh LINEARIZE，无旧factor/handle，无VJP。终端actual gross−9P−T费，Refine在cubic外扣18P；根action CE使用原logπ，再扣一次base/setup/copy/extra，context再CE。_ce/_context/_step_record函数体逐字继承。

独立external CE从每个新硬分数和完整path fee重新算指数矩，按实际logπ及kernel log词汇总，extra只根扣一次。它的全context×path posterior不同于NDU递归posterior；本包不求任何目标梯度。raw log质量残差与精确whole-box门独立报告；普通F64值不是全图IEEE或严格实数gain外包。

实际实现DP文本时，逐终端text q非降、其余q冻结，joint=sum(q)/8+min(q)/2单调。但递归实数改善还要求相同状态/law/ψ/费用、全共同box两子单调门及正权重；不得由margin或局部state秩代替这些条件。也不保证动态优于Direct。

费用沿旧规范P=1/2000；机器C0费用保留原F64 PRICE乘法词。static原15单位、dynamic根16单位、每16tick增加18；setup1/1024、visiblecopy/2^24、原extra词3f589374bc6a7efa一次。T每终端另1规范单位，**不是已测硬件tariff**，原价格和ψ不因结果变化。

Direct上限向量与paid相同，实际可以早停。全树枚举、重复initial/actor/head、训练DP/LP、存储、readback及原encoder成本另列。规范单路径费用不能称为这次离线计算总成本或部署实际延迟。

## 6. 矩阵、预算与接受

完整成功固定1208 named calls、647 snapshots、3063 captures、2 events、3065 frames。39 native callback=start2+HELLO/8LINEARIZE/QUIT双向20+terminal1+8scalar双向16。任何失败记录实际前缀，不补计划数。

ROG normal300秒、child wait240秒、科学180秒（包括record/readback）、1CPU、AS2GiB、CPU190/200秒、raw768MiB、scienceZIP1GiB、outerZIP2GiB、free disk至少4GiB。库原硬cap不改；成功必须完整3063/3065。归档与OS I/O不承诺实时完成；超时保留失败不重跑。

CPU190/200秒是科学Python进程的soft/hard门；继承native worker另有20/25秒及128MiB限制。它们不是同一合计CPU计时器。normal1CPU/2GiB controller覆盖进程树，各进程实际CPU和总wall、完整保存/归档开销另列。环境/source准入与最终归档由外层/child总限覆盖，180秒work计时从本次Store建立起，包括科学及全返回读回。

固定六mode：base_static、zero_T_static、zero_T_dynamic、shared_T_static、shared_T_dynamic、strong_direct_T。新mode必须完整构造实现、hard CE≥本cohort fresh base_static、net NDU>base_static+2^-24才能进菜单。用保存F64精确有理比较取最高NDU、原序tie，base_static永在。只选全局mode，不偷用每行oracle；0自动部署。实验可完整成功而所有提案拒绝。

本新包目前科学0，仅source/AST。旧实际RESULT001e5a0c7106a1a6c1b0863c3274b4ebf940a826ee1c3cc8a095462d1de76fd1仅认证owner来源，不认证新cohort/T质量。

## v3r2 的读回和来源边界

原 T V2 的 MemoryError、原 Direct 零参数回退与所有旧输出保持原件。本版本逐字继承 memory-only V3 的四份 Python：a72g_typed、tb2_artifacts、run_text_block、tb2_success；投影两模块另来自已独立复核的确定性 overlay。纯 M01–M05 仅检查小型合成内存语义，不能代替完整 T producer 的2GiB/180s实际门。

计数仍为1208 named /647 snapshots /3063 captures /2 events /3065 frames；新增内部投影扫描、复制、exact margin 和保全字节均落同一原 work/raw/AS 预算，不能称其零成本。完整旧 actor72_io 归档已经是1MiB流式 SHA/CRC/EOF，本次不改该算法。新保全仅共享逐字复核的 immutable NPY backing，并释放大图引用。

完整 raw solver x 与 proposal_check.projected_x 都在原 exact_T_margin_check 返回图中保留。所有新 recovery 或独立读回器在 supported 时必须从 projected_x 核 owner，不能从 raw x 重建。旧 T2 reader 的 raw-x eligibility/margin/owner 规则仅适用于旧版本；新适配必须独立版本保留完整原返回。无新数据选择、无探索偏置、无全局NDU梯度主张。
