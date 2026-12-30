# 真实三请求的 completion-NDU：有限控制协议 V1

本协议是新研究 profile 的待审冻结候选。旧共同 forward 接口、权重、失败和数据均不修改；新控制实验尚未执行。`PROTOCOL_DRAFT_ZH.md` 保留原先根审版本，本文件补全动作、整数计价、工作量、独立值审计和实际执行资格。

## 1. 服务、能力与预声明范围

三个请求指定历史已训练 HCSN 模型：64 字节真实文字输入后生成 16 个自回归字节；28×28 真实 Fashion-MNIST 输入经 HCSN state bottleneck 返回一次图像；4096 容器/3942 有效样本的真实 FSDD 输入经最后有效 cache state 返回一次波形。沿用模型 generation `30da62fb…`、私有输入 manifest `b6d2861c…`、text 私有 RNG seed 2991。完整 SHA 写入 `contract.py` 和实际运行冻结。没有新训练或测试集选型。

效用衡量指定服务完成，不能由零数组、copy 或 mean 冒充执行指定模型。若合同改为任意可接受内容，便宜的 copy/silence/mean 必须重新进入合法集合并重新定价；这里不声称那个更大问题的最优性。三份输入属于三个独立请求，不是同一 context 的配对模态。原 image/speech 为 one-shot；text 为真实 AR。历史 video adapter 仍 unavailable；新视频 V2 的结果不改变本阶段合同，不能填 dummy 以满足 MP1 四输出。

每个策略执行共同的 36 个 generation slots，在 t=36 计算终端效用。一个 slot 是逻辑决策单位 Δ=1，不等于物理秒或 HCSN 的潜在 dt。每个策略还具有一个共同 setup 前缀。wait 不执行模型且不算完成。stop 只用于共同期限后的强制 cleanup，不属于本 profile 的 generation 选择集合；因此最优性不扩大到任意早停时机。

## 2. 可见状态、过滤动作与硬预算

具体 state 保留真实 tensor、RNG、pending byte、history、模型身份和 owner frontier。可在线计算的抽象是

\[
q=(t,k_T,k_I,k_S,B_{\rm MAC},B_{\rm calls},B_{\rm events},B_{\rm bytes},O,\mathcal I).
\]

其中 k_T∈{0,…,32}，k_I,k_S∈{0,1,2}。0 为 NEW；image/speech 的 1 为 READOUT_READY、2 才算完成；text 的奇数进度为 READOUT_READY，非零偶数且小于32为 ADVANCE_READY。第16次真实 readout 使 k_T=32。cleanup 后 TERMINAL 不代表服务完成，仍以期限前 k 是否达到 32/2/2 判断。

每 slot 先读取同一 SQLite 一致快照，核对所有真实 payload/phase/frontier、Binding、余额和操作配额。合法候选按 text、image、speech、wait 排序；每个未完成模型最多有一个下一 progress 动作。动作必须同时符合真实 adapter phase、冻结 quote、四轴余额及完成剩余 wait 和 cleanup 所需的 quota。实际 trace 记录过滤后的动作集合。未知 pending、失败或外部状态变化失效关闭；首轮使用一个受信任 dispatcher，不声称异步多 controller 的最优性。

| 动作 | dense MAC | root NN calls | HCSN events | 返回 tensor bytes |
| --- | ---: | ---: | ---: | ---: |
| text.initialize | 1048576 | 1 | 64 | 0 |
| text.advance | 16384 | 1 | 1 | 0 |
| text.readout | 0 | 0 | 0 | 1 |
| image.initialize | 254464 | 1 | 28 | 0 |
| image.readout | 58368 | 1 | 0 | 3136 |
| speech.initialize | 655360 | 1 | 64 | 0 |
| speech.readout | 270336 | 1 | 0 | 16384 |
| wait / cleanup stop | 0 | 0 | 0 | 0 |

MAC 硬上限固定为 1000000、1300000、1610000 三档；另外三轴固定20、171、19536。使用原 `BudgetOwner`，所有 run 的 `maximum_operations=80`。不建立第二套可恢复预算，不改变四轴的单位。

令 C_i(k_i) 为该服务执行前 k_i 个动作的四轴成本之和。成功 committed 状态满足 B=initial−ΣC_i(k_i)，O=80−1−t−Σk_i；其中1是 setup admission。每条图边保存并核验前后四轴余额、O、phase 和 cleanup quota。模型边花一个 controller admission 加一个模型 admission；wait 只花一个 controller admission。余下 quota 至少为剩余 slots 加 unfinished_count+1；最后的1是 controller close。

物理资源仅由原 owner 各扣一次。encoder、初始化和规划的既有支出不会因 wait、stop 或选择便宜策略而消失。返回 bytes 是提交后交给调用方的 tensor payload，仍不代表外部用户 delivery ack。

## 3. 效用币值与原标量 NDU

CU 是本实验从一开始声明的服务效用单位。它不是货币，不是 NLL/MSE 的公共语义尺度。未完成的 text/image/speech 分别损失0.6/0.3/0.4 CU。预算不足允许未完成；unavailable 能力不能被当作0质量分数。

固定 1 CU=10^10 ticks。价格为：每 MAC 100 ticks、每 root call 10^6、每 HCSN event 10^5、每返回 byte 100；每 slot controller decision 10^6；每 cleanup/close 10^6；每 run setup flat 10^7。native 最终 `completed_operations` 的每个累计工作单位另收1 tick。它不是所有 `checkpoint()` 调用次数，更不是 CPU 指令、焦耳或物理神经事件。

固定 Δ=1、ρ=.02、λ=.005、β=.1、M=4、R=.02，并用实际 IEEE binary64 词传输。每生成动作含 decision 的最大费用为 .01132576 CU，setup 在 native cap 内最多 .002 CU。终端值为

\[
V_{36}=-.6\,1[k_T<32]-.3\,1[k_I<2]-.4\,1[k_S<2]
          -.0001(\#unfinished+1).
\]

generation reward r 是本 slot 的四轴价格与 decision 费之和的负数；wait 为−.0001。对后继值 Y，复用原有唯一标量根：

\[
(1+\Delta\rho)u+\Delta\lambda\log\cosh u
=\mathbb E Y-\frac{\beta\operatorname{Var}(Y)}{\sqrt{1+\operatorname{Var}(Y)/\Delta}+1}+\Delta r.
\]

旧 `new_monotone_range_v2` 必须再次通过。这里 ρM−λ logcosh(M)>R 且 βM≤1；不提升 M≤4 的域。每条抽象边只有一个 count=1 后继，因此理论方差为0。text token 随机性不改变本合同的 phase/cost/completion。非零 β 并不证明已解决真实联合质量风险或风险分散；β=0 和 .1 的数学单原子值相同，数值包围宽度不必逐位相同。

若换 U′=aU+b，必须同时变换 terminal 和生成器 f′=a f((u′−b)/a,z′/a)，不能只换评分单位并保持同形参数。这里直接使用冻结负损失单位，不事后归一化测试指标。

## 4. 精确 quotient、外向数值界和工作上限

定义一个明确的理想化成功执行模型：每个已准入的固定 shape 动作成功返回符合冻结契约的结果；真实运行异常保留在模型外。对同一抽象 q 的任意具体 tensor/RNG 状态，模型与 objective 身份相同，合法动作和 quote 相同；成功动作的 phase 和四轴/owner余额变化只由动作决定；reward 与 terminal 也只依 q。具体 token 分布虽可不同，经 φ 映射都落在同一个下一 q。因此抽象 kernel 是逐个动作的精确 push-forward。

由共同有限 horizon 反向归纳，理想化模型的值在每个 φ 纤维上为常数，phase policy 可直接部署在可见 q 上。该证明不声称 phase 保留语义，不估计真实异常概率，也不把真实失败后继续执行的价值算成成功模型最优值。真实失败后保留 debit、poison并中止该 run，不将失败的未完成值替换成成功路径。

图含 terminal，总共37层。纯整数前置枚举已实际生成以下规模，尚未执行 NDU 或模型：

| MAC 上限 | states | action edges | 每层最大 states | 完整路径含 cleanup 的最大 owner operations |
| ---: | ---: | ---: | ---: | ---: |
| 1000000 | 248 | 521 | 7 | 43 |
| 1300000 | 971 | 2000 | 41 | 72 |
| 1610000 | 2187 | 5584 | 105 | 73 |

原 draft 的44/73/75为较松上界；本表是对全部 terminal 元数据重新枚举所得，不是新模型运行结果。每条边的实际 quota 仍由 owner 原子执行。

采用独立 `finite_moment_ndu_probe` TSV V1，四个绑定为 objective、model generation、cost schema、state map。输入只含身份、实际 F64 profile、层/节点/合法有序边、整数 ticks 和下一层全局 index，无 raw、future token、tensor、RNG 或质量 oracle。输入≤2 MiB、每行≤512 B，最多40层、4096 total states、128/layer、16384 edges、16 actions/state。stationary 总state≤128入口不适用，不能删掉 t 来迁就它。

所有 ticks 及10^10分母都≤2^53，可精确转成F64整数；除法仍须外扩。先用整数与实际 F64 profile 的精确 dyadic 比较做入域，再用相邻F64外扩包含真实有理数，并与已证域相交。端点求根继续传播 r 和 Y 的区间，不能把十进制除法当作无误差输入。

每 action 两端点给 [L_a,U_a]。最优值区间为[max L_a,max U_a]；选最大 lower bound，精确并列保留 text/image/speech/wait 当前本地顺序。另沿整条选中策略传播 policy-value 包围；根的上外扩 max(0,V*_upper−Vπ_lower) 是有限图策略差界。固定门10^-8 CU，不使用无限 horizon residual 公式。全部 STATE/ACTION 区间、choices、输入字节 SHA 和 `AUTHORITY DENY_ALL` 保留；数值建议不自动取得运行权限。

native 一次进程内共用 WorkControl 30000 ms / 10000000 completed operations，不在 state、edge、endpoint 或 selected-policy pass 间清零。沿原 point/enclosure 计数点的预执行保守估计为每端点 backup≤424单位，最大图kernel≤424×2×(5584+2187)=6589808，再留100×(N+E+L+1)=780900给解析/校验/DP，总≤7370708。该估计需与最终 native 源码计数点一起审查；freeze后不提高10^7门，超限是保留的失败。

## 5. 一次 setup、同一 owner 与计价自引用边界

run用原owner注册3个模型process和1个controller process。controller Binding绑定输入、目标、controller source、native binary、动作集合和资源/计价契约。精确图字节及native output digest在setup提交时进入controller state；图由已绑定源码/合同唯一构造，native回显精确字节身份。真实模型Binding继续由原ModelStore构造并严格核验。

setup admission在图编译和native进程之前，最多一次native attempt。native**只求36个generation slots**，先完成返回最终W；此时才冻结r_setup=−.001−W·10^-10。不能让native在计算包含自身“最终工作费”的setup根之后继续向同一个W计费，否则自引用。解析无合法最终W的失败只能披露已预留的工作cap，不能称其为实测CPU消费；保留原输出、错误和全部已花owner admissions。

每slot：真实状态核对→controller admit保持pending→纯元数据选择→再核共享余额/frontiers→若非wait调用原OwnerProcess admit/execute/complete→消费提交后真实tensor→controller提交新联合状态。controller不代替model扣四轴费用。choose/plan前后检查模型参数、raw input、实际payload、私有RNG、global RNG与全局model counters不变。每次lookup花一个原owner operation，不能免费循环。

native只接元数据，调用无参数，stdin完整TSV，stdout仅完整合同结果，stderr诊断。host有45 s进程组上限与8 MiB输出准入，覆盖启动与I/O，不提高内核30 s门。controller/native的过程CPU、哈希、校验、SQLite、模型加载和封装wall/RSS单列；flat fee及work tick是声明的效用价格，不是这些过程的精确能源模型。

崩溃或异常中的pending/failed不重试、不退费。该接口仍继承旧owner的提交后、外部tensor snapshot落盘前的恢复缺口；root的新DurableOwner是另一个profile，本阶段不把其fixture资格冒充已接入真实controller。外部ack/exactly-once也未闭合。

## 6. 固定基线、共同期限与无自引用值审计

每档预算按预声明次序运行9个策略：native NDU；text-image-speech、text-speech-image、image-text-speech、image-speech-text、speech-text-image、speech-image-text六个可完成性优先级；completion-loss/remaining-MAC greedy；all-wait。合计27个独立run，每个从真实初态重新注册。

优先级只在“当前剩余slots能完成、四轴成本能支付、owner quota足以做余下所有decision+所选服务progress+cleanup”的服务中取第一个；都不可完成则wait。greedy也只看这个集合，以该服务冻结completion loss除尚未付出的MAC。剩余MAC=0且loss>0定义为+∞；两个∞精确并列按text/image/speech顺序。其余比较使用整数交叉乘积，精确并列同序。baseline不运行未来模型，不读取native values或离线test oracle。

所有run严格36次decision；之后未完成模型经原stop清理，已完成模型不再stop，最后controller close。partial输出仍保留，但不能当作合同完成。各run都支付flat setup和每次decision/cleanup费用；NDU还支付自己实际W的费用。生成阶段的近最优性不保证其包含规划费的完整值优于便宜baseline，反结果必须保留。

27个部署run全部结束后，另作3次离线值审计。每档图有38层：layer0的9个action各收已冻结setup费；每个分支随后为该策略**实际已执行**的36步单action链和原terminal。共334 states、333 edges。根的9个ACTION区间就是9个固定策略的全费用值；audit自身W/wall单列为实验成本，不回收进部署setup、不影响任何选择。任一策略执行失败则不虚构该分支，也不报告完整9策略比较。native生成阶段selected-policy区间须与实际链的generation部分相交。

对同一NDU控制器，已支付setup是共同固定前缀。其单原子根映射在[-4,0]严格递增，导数≤1/[1+Δ(ρ−λ)]=1/1.015，因此不改变generation动作的精确排序，也能向前传播其有限差界。不同控制算法setup费用不同，仍须使用各自完整值比较，不能删掉W来报告优势。

## 7. 实际资格、冻结与原件范围

源码与native builder分别根审后冻结；实际native binary字节及其build/source receipt再绑定到独立RUN_FREEZE。不能拿占位binary或随机策略当成执行闭合。固定2个Torch threads、1个interop、最多2个可用affinity；RLIMIT_AS为每进程继承2GiB，ROG/平台过程树cgroup上限另据真实回执说明。整体科学240 s，平台合同600 s；总上限先到则保留失败，不追加循环试到成功。

冻结资格包括以下实际证据：

1. 3档27run全部时序、四轴余额、80操作quota、completion及partial历史；source/input/模型参数在前后保持身份一致。真实quote、模块hook counters与返回tensor bytes逐项相等。
2. setup和每slot选择前后，global/private RNG、payload、参数、raw input和neural counters不变；计划不执行未来Torch。3个native结果各做错误objective、输入digest、截断输出、授权升级、超过10^7的work等5个拒绝探针，再在第一档增加一个非根STATE的optimal upper<policy lower矛盾探针，共16个。逐STATE拒绝这种矛盾；这些是明确标识的坏结果探针，不是假装自然生成。
3. root policy-gap≤10^-8 CU才可部署。失败策略保留其setup支出、日志、owner状态和原native输出；不提高门，不删除已声明baseline。
4. 所有策略结束后才做source-direct references，比较真实输出与独立原模型调用，计入单列实验开销。完整实验全局neural hooks包括所有部署、reference和故障探针，不能只报告一条成功run的费用。
5. 一次预声明真实故障：额外image-first run在首个Linear前向处抛异常。已进入真实模型一次，setup/dispatch/model三次admission已消费，image完整quote不退；model和controller均failed，重试前后重新比较owner和GlobalMeter实际计数，确认没有新物理调用。它属于模型外失败资格，不并入成功NDU质量值。
6. 所有有效输出、state和SQLite仅留私有目录。公开图、源码、整数cost、intervals、digests、完整不利比较、routing失败、科学/资源回执。旧三个checkpoint、raw inputs和权重不进Git。

主结果只能称：已声明三请求服务完成合同下，有界原生NDU有限规划经真实adapter与共享owner落地的功能/数值资格。不能称解决了语义效用校准、同context四模态联合生成、全局训练最优、真实风险、外部交付或全部原目标blocker。

执行前独审修订：保留原候选fa3441…及11文件于source_history/candidate_v1。每个run返回后先私有保存已知真实payload/emission/frontier/physical history，再做cost/reference/fault断言。外层异常处理和finally保存此前或仍在处理的run证据、进度journal、错误trace及部分QUALIFICATION；每个私有snapshot仅尝试写一次，写失败单列，不能伪称完整。source-direct reference也先私有落盘再比较。这些文件是实验取证，带resumable_authority=false，不是任意硬崩溃下的事务snapshot恢复；旧commit与snapshot之间的缺口表述保留。修订未改变数据、模型、收益、动作、预算、原生阈值或训练协议，且发生在首次科学执行之前。

执行前V3名义类型修正：V2候选5595ef79…及全部源码/修订记录逐字保存在source_history/candidate_v2。旧state_codec.clone_tree只接受tensor、None、str、int、bool及有界容器，未放宽这一契约。physical history含numerical_kernel_seconds等Python float，现作为明确命名的model_physical_history_json字符串保存：标准JSON拒绝NaN/Infinity，UTF-8最多65536字节。tensor payload、真实emissions、controller state和frontier仍走原私有codec；后四类的非tensor字段只含原契约允许的类型。原始计时数值通过JSON可恢复，不能用字符串改写模型状态或资源数值。这只修复实验取证保存，未执行任何模型/native计算，也未改变16个坏结果门或任何科学配置。
