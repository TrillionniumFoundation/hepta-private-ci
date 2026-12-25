# 外部固定三候选的独立后验 CE：SOURCE ONLY

## 固定来源和范围

只消费已闭合H 1a2aba86cc6-d253-235a1。原RESULT为802027 B / b11888673553adfa8227e1a7bde86ad0a53431e05cbaa5ae245904baac820e72；MANIFEST为18282 B / f87cbf769d14dfaa921d435ba86e9fbdff64ecdea4e4d5029ffcc04fd04f186f。INPUT_OBSERVATION固定H八键、155文件source wrapper、原publication/receipt。原H0不替代本次新H0。

只能是7103/k4、8207/k6、9301/k4，各512行，ID4000000..4000511顺序不变。不是旧k2/k3/k2或USPS test2007候选。输入为当前7291行USPS train已冻结首512 cohort，不新增未曝光holdout或泛化宣称。

原quality/pixel均值及robust门false、MAC门true、CE null、Armijo未评。新的CE即使为正也不改原SUMMARY/DECISION、不放行旧门或重选参数。数学负结论是完整诊断；缺件/预算错误是incomplete。

## 实际读取和复用

77原件共105973235 B首末全SHA：48 ARRAYS、父子结果/manifest/输入身份、每trial的SUMMARY/DECISION/TRIAL/PROPOSAL/CANDIDATE_BIAS。proposal/bias只完整读字节，其96字身份依赖已闭合父端和候选pin，不执行proposal/旧driver。metadata准入后才解码NPZ。

每NPZ严格64成员，读取18成员：IDs/index、两端reward/四u64分子/六类count。每端570count、141行；physical_p0 shape=(10,)，actor_1=(10,10,3)，沿原BASE。原父端已核37成员law/reward与26 baseline数组；本包再核count行、行动mask、共同上游count，原from_saved_tables每端470整数积，保存q+字节SHA须与重建一致。不能由均值/条件CE反推reward/moment。

new_ce_v1的interval_math、saved_ce_functions、npz_ce_budget、npz_ce_core、bounded_npz、baseline_io、npz_cheap_io与3辅助逐字复用。CEFold.add/IntervalWork不改；三个原函数体与references原文件逐字核。新ExternalCEFold仅覆盖finish的原null准入及输出。Work复用当前155源saved_error_budget。REUSE_MAP与入口/IO patch给出完整来源。

## 新计算图

每pair fresh cache，baseline→candidate，每端interval_score后actual_moment再ce作原相等门。每pair四CE/log、每seed另两rootCE，完整6150次。eta5、160bit格、48Taylor/10平方、原log与512累加顺序不变。moment先均值再ce相减给root NDU；mean conditional CE另报，明确不是root。

1536 pair各预约143593ticks，3 root各2617，总220566699，原帽225000000。COUNTS给实际费用，预约不冒实际。exp键帽983040，另须等于原parent43008键；冷LOG2一次。caller与legacy各983040reward Fraction分列，legacy中途失败仅逐调用320上界。不调用旧cost proof，不记其3072构造。

q+绑定3072端/1443840整数积/433152验证count行/1536 pair，积<=2^208；解析、比较、codec/hash只在完整CPU/wall中，不冒称计入有限乘法。

## 固定epsilon根包围

P=(511/512)u+(1/512)Delta_512，两端同一个mu；不是TV球。保留全512配对moment区间，每个下端严格正。rLj=(511 sum l_candidate+512 l_candidate,j)/(511 sum u_baseline+512 u_baseline,j)，rUj取candidate上端/baseline下端。共同262144乘2^160消去；正分母加权平均证明实际maxratio处于[rL,rU]=[max rLj,max rUj]。

G=inf_mu(Jcandidate−Jbaseline)=−log(maxratio)/5，
所以(1−rU)/5 <= G <= (1/rL−1)/5。两界精确Fraction，无额外exp/log。
rU<1证明全P严格提高；rL>1证明某个mu严格下降、最差增量负；rL=1证明非全P严格提高；其它未决。最差负不表示所有mu下降；uniform另由原CE区间报告。

完整robust每seed1030 Fraction/8192整数操作/12290整数检查；三seed3090/24576/36870，帽4000/30000/45000。返回位帽16384，moment输入4096，保守结果<=4118位；不含原interval内部整数/gcd，两账分列。

纸面边界：恒等moment给r=1和G=0；candidate为baseline一半时零log下界1/10；两倍时上界−1/10。原“uniform提高但epsilon顶点下降”反例保留。这里只是符号检查，不是已跑fixtures，不以旧资格冒新入口运行。

## 资源与失败

H300s/512MiB/CPU100，工作270s/收尾290s。固定/usr/bin/python3.14及158文件profile，保留-I -S -B -X pycache_prefix。源/runtime首末SHA，实际模块/映射仅在固定闭包内。

source只核全部清单业务文件与实际模块，不声称递归目录库存，不打开/删工具侧件。薄入口移除旧rglob门的范围明确，实际未知模块仍拒绝。输出create-only且完整普通文件库存恰20件；原源码/数据/科学结果不写。

512MiB/640普通读总帽保持。最坏source32×1MiB+manifest64KiB两遍、runtime60791656 B、77输入两遍211946470 B、输出32MiB两遍、maps两次1MiB+1，总409184080 B、最多576读。maps每次请求<=4096，累计<=1MiB+1，返回数据<=1MiB且明确EOF。NPY payload53354496 B，含最大header55134336 B，864个EOF预约后55135200 B；新64MiB帽低于父96MiB。

输入外层显式stamp完成231次，reader内616个lstat/fstat；其它路径元数据工作只归进程费用。输出32MiB总/16MiB单件/64KiB行。volume/JSON fsync、close、全SHA回读，累计实际write返回，首错/close错分开。

坏pin、缺行、时限/位帽/IO/cleanup/末次identity失败均incomplete，完成row/trial与费用保留。RESULT早于最终manifest/库存，必须结合实际H整数0、完整/持久/终态和双EOF，不能只看complete忽略晚期失败。

20件包括new rows、moments、summary、512顶点ratio、interval全部预约事件、原准入、runtime与结果。不再全解码368278004 B/145件，只消费77件并依赖原父端。无新forward/AD/LP/scorer/F64概率编译器/optimizer/方向/候选选择。exp/log是新工作，原CE轨迹和门不复活，Armijo仍null。

## 交付

只建不可变Git blobs，Root审阅、物化、发表并唯一派发。当前0候选import/AST/exp/log/H。Root填REQUEST_TEMPLATE最终manifest SHA，唯一key不自动重试；环境/原件缺失如实失败，不重建数据或改帽。
