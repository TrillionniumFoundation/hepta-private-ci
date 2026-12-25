# T producer 完整入口独立静态审阅

## 结论与实际范围

限定源码范围内，未发现新的确定正常路径阻断。原 pixel_study.admit 与新64输入相容，15个模块顺序和158文件运行库准入可接合；16个固定oracle与实际提取共享同一个Account，原失败、费用、末次身份及外部H终态门保留。此结论不是16例或T提取已经执行、不是物化完整、不是实际九门通过。

本轮独立全文读取不可变索引 f0e296540eebb1e1012fbbc2731b787c0d05861e（9070 B，SHA256 5f709cbfb872013c2ecfaee9dd0b51ce17193fccc5b821b10c417bc199033024）列出的19件139798 B，并逐件第二次完整fetch、比对原文和SHA。另完整读取16件已有依赖/父入口/清单168275 B，逐件符合新依赖表固定pin。原3个未变数学/费用模块以既有独审为基础，本轮补核导入与实际被调用边界；没有把55个声明外源都称本轮重新完成语义审阅。精确范围、版本和pin见READ_IDENTITIES.json。

仅进行了源文本、JSON身份及纯JS字节差分校核。未执行候选、Python导入/AST、oracle、模型、AD、LP、exp/log或任何H进程；未读取数据NPZ、解压数组或生成系数。报告仅保存为Git不可变blob，没有tree/commit/ref写入。

## 入口与输入的确定接合

原入口 run_pixel.py 为20040 B / f31e05874f637e97f1011c5042c160ebe68935816d46455c79e242c7bef32d8c；新 run_T.py 为17458 B / e8862ce9e904522f81b3f4ae19ee561762c9fd6f4eb47111ed5b2d51f9bbf376。ENTRY_DELTA.patch 的11个hunk、45新增/76删除已逐hunk零模糊正反重构为这两份全文；pixel_entry_io.py为原5467 B / 2805c90a7ea69f0ab9556aa9e54f333e895cdafec3e9e0f8297aa8d1f237a6b3字节。

新表与原72项加inner的73项严格比较：仅删三个seed各自slot/summary/decision/reference，共12项；仅添三个STEP600 checkpoint；其余61项的完整记录逐字相等。新表确有64项105735223 B。

原admit直接读取的是endpoint_manifest、endpoint_freeze、parent、driver、inner、search、input_order、E96_manifest、E96_result九项。它从inner/SEARCH中核原逐trial决策与summary，没有访问已删的独立逐seed键。因此没有此处正常路径KeyError。training_data在随后data读取；每seed再消费完整trial、16个数组卷、checkpoint，共10+3×18=64项。

保留原H八键精确等值，483成员输出清单、110源freeze及publication、parent/driver/inner首末身份和完整10试次的接合；七个cheap拒绝的CE仍None，14个未运行槽仍未知。历史选择7103/k2、8207/k3、9301/k2仅作来源，不与后来4/6/4来源混用，不重新筛选。

所消费trial与inner原trial完整相等。STEP600整archive pin同时等于原model_binding.checkpoint_pin和E96 fixed_weight_binding.STEP600；选出的W payload完整SHA又同时绑定原21-role中torch.float64[64,32]和E96的<f8>[64,32]。同512 ID、target来源、每32行input_index及ID顺序均有实际门。原完整64成员NPZ库存仍核，只解压九个baseline计数/完整q+/ID/index成员；没有解码candidate、图像或梯度。

## 模块与运行库

加载顺序为exact_cost、bounded_npz、baseline_io、e96_arithmetic、e96_io、word_stdlib_runtime、pixel_exact、pixel_row、pixel_fold、pixel_npz、pixel_study、t_diagonal、t_oracles、t_checkpoint、t_study。每个模块pin均属于已完整读取的源表，导入前置模块先登记；bootstrap的e96_qual_owner_io和pixel_entry_io另按固定字节加载。

新模块只增已在原stdlib闭包中的io/stat/zipfile/json/math/struct等，不导入NumPy、Torch或模型。原Runtime仍核sys.path两项、实际sys.modules和file-backed maps，并对158文件30395828 B首末全SHA。RUNTIME_BINDINGS.json本轮全文核为27507 B / 990268d3a715d13303127cdc29367a21e3afb6831ece3e76ae5635d16defd50e；这不是本轮重新核了158个安装文件的当前状态。

REQUESTS完整argv有-I、-S、-B和-X pycache_prefix=<新run>/pycache，满足Runtime要求；不能丢掉-X再执行。本轮未发现应修pycache的缺口。实际运行仍须独立满足当前所有文件、模块、maps和解释器身份，静态可接合不预填这些观察。

source_pass声明55外源450250 B，加本地13项和MF，共69项；96件/2MiB门足够，重复路径不被偷换。SOURCE_BINDINGS.dependencies.bytes=450250指55外源合计，而相邻sha256指17751 B的DEPENDENCIES.json，字段命名有说明歧义；实际own.files对该JSON的17751 B/SHA正确，源码未用450250作该文件pin，故不是运行阻断或放宽字节门。

## 数学核与16个oracle

固定W绝对值的共同二进制分母U=2^E，s_j=U+sum A_jk；目标整数权重omega及Omega来自原单位区间f32。原完整320叶q+逐项重构，110个固定I/TI质量之和为N/D，D=2^208且0<=N<=D。代码实现
Td_j=5N omega_j s_j/(8D Omega U)，
Tu_k=N sum_j omega_j A_jk(5s_j+8U)/(8D Omega U^2)。
同固定图的系数可先合并质量；没有从端点数值猜全段模型行为。

upper_grid在正分母下向160bit网格取ceil，并核qd>=n及qd<n+d；96项非负。每输入先外包，再按同一epsilon=1/512的512顶点，使用(511 sum q+512 q_i)/512^2向上取整，逐坐标误差小于两个网格，未跨512个不同Omega累加Fraction。PSD仅指增大非负对角保持该实数扩展上包，不是dense Hessian逐元素取整。

16项纸面oracle的10返回/6指定拒绝与代码相符，包括W正负对称、目标非均匀、半质量/零质量、ceil1/3、常量和单尖峰512顶点、有限极端F64/最小f32，以及NaN、短W、target>1、N>D、511行、16385位拒绝。极端正例用独立Fraction检查指定系数。最后位帽例明确保留attempted1/returned0/max16385；没有将TimeoutError或全局费用门作为期望拒绝。

非阻断的文字限定：核心说明中“对任意实步s额外二次宽度严格小于2网格乘sum s²”，严格号适用于s非零；s=0时两边均0，应读为等号或统一非严格上界。实际逐坐标严格外包及输出字段不受影响，无需为此改动冻结算法。

T的delta、machine_difference_bound、actual_endpoint_feasibility保持null。它不能证明当前pixel门改善，也没有提供新方向、实际F64可行桥或新的九门证书。

## 预算与失败

固定64原输入正常首末两遍211470446 B、128次文件读；各预留1B EOF合计211470574 B，低于160次/232MiB。53次NPZ、437个选定成员、22941696 B净payload和23842353 B含最大头/EOF预约均在60/500/32MiB门内。checkpoint只解压固定W成员：全目录唯一/普通/有限/声明总量受原帽约束，整archive SHA与原模型身份相接；未把未解码载荷说成逐成员已验。

全部显式读分区上界为276MiB Book+232MiB数据+两maps 2097154 B+bootstrap 5779 B，即534779541 B，小于512MiB的536870912 B。Book含最终输出全文hash读取；这不是总OS/import/codec所有I/O逐字计量。CRC/codec内部和解释器工作保留wall/CPU范围。

实际提取的源码逐项上界为15004582整数操作、15881638整数检查、38912个IEEE字、0数值Fraction构造；16oracle另有825000/827000/600/17000保守上界。17个实例共享先预约Account；宽上界17m/18m/1000/100k低于20m/26m/10000/200000总门。原exact_cost导入时一个Fraction常数独立列报，未抹掉负例已发生的操作。16384位帽不变；泛有限输入中间整数4800位和返回2220位的保守推导与实现相容。

实际工作240s、收尾280s、外H300s、2GiB/CPU100。正常九个数学文件加八元数据共17件；64KiB单行、原32MiB raw/64MiB compressed单流、184MiB数学/192MiB最终总量及32文件门保留。固定帽不承诺任意抽象极端矩阵都能完成，超限必须是真失败，不能截断系数。

admitted工作中的普通need、读/解压、Work、时间异常锁存primary；cleanup另列。所有Work实例、target/seed/行进度、部分输入/输出均进入失败结果。收尾再核原输入、source、158runtime和AUTH；RESULT后还有全库存/全文件SHA/metadata原写pin相等门。晚期失败保存TERMINAL_ERROR并返回非零；stdout后再检查deadline。bootstrap或AUTH拒绝发生在输出建立前，外部H失败仍是最终边界，不预言必有完整RESULT。只有Root收齐真实整数0、完整/持久/终态及双EOF，才能把新阶段记完成。

## 仍需Root的真实边界

索引及协议如实保留部分execution元数据尚未ROG物化、一个create超时状态未知；本审只确认不可变Git原文。Root仍须将准确源路径全部闭合、正常ref发表、填真实AUTH和唯一请求，不能以blob存在代替本地已就绪。原源码、数据、旧资格和历史失败均不改。当前actual_H、T数值和新运行费用仍未知。
