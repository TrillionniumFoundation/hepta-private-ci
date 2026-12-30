# 两套实际原件之间的有限保存比较协议

## 1. 当前接口与未完成项

本包有纸面误差定理、原字段解释、完整只读来源表，以及 `source/comparison_relations.py` 的可调用关系核。该核只静读/AST，未调用；它不再运行旧 producer、新隐式 producer 或两个原 reader。

尚无本包自己的远端安装器、hard-deadline 外层、collect/lifecycle 证明适配器或 H normal。新隐式实验必须先真实完成 producer、独立保存 reader、完整原件回收和 root 准入；不能从安装成功、plan、运行请求或局部标准输出推定这些条件。

## 2. 固定来源

旧源 MF 是 `7bdc52bc007118f79d38555af80ac7a0b29df27077f011db22672ed250a6f19d`。旧全 producer ZIP 为2,744,071B / `d4002f69387534a9aa6f45084a28cac444092f07133e3db3dbdc7df0c03ee3cb`、33成员。本次只做全ZIP/FILE_INDEX/每成员SHA与CRC元数据复核，没有重算数学。

旧完整root保存准入原字是1,760B / `d8b611b84e225a9097b40dd4380731b9b4b10c52388be26b53a8b67b21591d17`，已保全。它记录原独立reader的424,204关系、3,968cells、12,628options、6,481平方对、58附加关系，保留16连续HOLD；这是历史root实际结论，不是本包重新运行的结果。

新隐式源 MF 唯一为 `7afe3f2ea1ef4c14ec57c34a0d151e988e07d57e2a620c0c3d824fa87abdac49`。固定模型JSON为1,483B / `8cc7f43fff6572c6cc5850b0fbb23c0b619143fdb3e2bebc8f2c1e181a0d6d0d`。该源只算case5连续值；定理证明F0同值后可用于case6最优值，不能用于case6 biased own连续值。任何源变化都要另版处理，不接受“兼容SHA”。

## 3. Callable 与原字角色

唯一入口：`inspect_admitted_saved(old_files, new_files, gate, guard)`。

两组 files 为完整原字bytes映射。未来root拥有的外层须先核只读文件全SHA/EOF/token、完整归档来源、source/normal/process/reader/collect/release，然后传入有名gate。gate布尔不是本函数对lifecycle的证明；root normal必须锁gate原字SHA。模板全部新门false、未来pin为null，直接调用必拒绝。

旧七角色：`CASE_SPEC.json`来自ZIP的`private/CASE_SPEC.json`；`RESULT.json`、`ALGEBRA.jsonl`、`case03.jsonl`至`case06.jsonl`均来自`run/`。每件完整pin硬锁在源中。

特别地，ZIP的`run/RESULT.json`是21,416B / `0f6669f2412ee77bdd98495f744e476b1db8e3ab101e38cbc66e99bea557239b`；阅读用的pretty `PRODUCER_RESULT.decoded.json` 是39,070B / `870c8950a4c5036bd570107b0b9eb438555005f5a6ff149cc54a9e8d786bde81`，不能冒充同一原字。

新九角色：固定`CASE_SPEC.json`，以及`INITIAL_ROOTS.json`、`EXP_TERMS.json`、`INVERSE_TRANSCRIPTS.jsonl`、`VALUE_ENDPOINTS.json`、`PROOF_CHECKS.json`、`RESULT.json`、`SAVED_CHECKS.json`、`NEGATIVE_CHECKS.json`。六数学输出pin须与原独立reader和原八负例的input pins全相同。本核不重算A、多项式、平方根、exp、二分或ODE。

## 4. 新增关系的完整范围

1. 读取四个完整旧case stream，共1,984cells，按真实循环核每条index、N/n/fuel/state。吸收state1最优/own都为1；终端reset只付一次。case5 own与最优同字；case6最优与case5同字，自己的F1标签仍保留。原风险平方与全选项数学由已经绑定的旧完整reader继承，不能把本核的少量新关系冒称重做该全审。
2. 新五时刻0、1/8、1/4、1/2、1乘旧N必须为整数n。完整2cases×4N×5t×2fuel＝80个最优单状态差区间，只有10个新的连续端点，不能称80次独立连续求解。case6与case5共享连续最优值的数学关系明示。
3. t0误差严格为0；其余将实际端点差与理论有号界相交。t1使用收紧常数；中间时刻只求式(7)/(11)的有限有理幂，不重放格递推。交集空或仅落在严格理论边界时拒绝，不能裁到0。
4. 仅把fuel1、n=N两状态组成原RESULT的8条case5/6外部均值，误差除2后另判。不能把fuel0下界或者单状态状态复制成均值状态。
5. 原own-policy regret仍用own子值所产生的完整原端点，逐字段连接原标签。case6永久均值下界5/256只作独立理论诊断，不重算其连续own，也不要求负例变好。
6. 原8条case3/4解析记录连接原格与已保存连续解析区间，再和新binomial界相交；不新算exp或binomial值。
7. 原16条连续HOLD全文保留。case5原标签依`2e+grid_width`恢复，明确它是单状态连续包络精度门；不把新值或原格真实差的标签写回旧记录。

返回仅有`relation_check_passed`，同时明确`whole_actual_lifecycle_verified_by_this_kernel=false`、`actual_execution=null`、`root_final_admission=null`。新实际运行必须由独立外层补全，不能反向引用本核来证明它自己的准入。

## 5. 四种状态与拒绝

连续值精度、单状态格偏差、固定测度均值偏差、own-policy regret分开。对误差交集I，上端≤1/1000为`ERROR_BOUND_CERTIFIED`，下端>阈值为`ERROR_EXCEEDS_TOLERANCE`，其余`BUDGET_HOLD`。这些是新增性质，不是旧producer状态。

没有要求全部行通过：两fuel旧单状态行预期超阈值；fuel1的N64均值可通过；case6 own负例保留。若实际区间与定理冲突，应完整拒绝，不删除行或放宽常数。N64均值的理论余量961/65536000可能小于新连续区间宽度，必须记录使用完整已证界的非空交集，不能称裸端点差已通过。

必须拒绝：任一实际门缺失；角色缺失/额外；旧pin不同；用decoded文本替换raw；新source/CASE_SPEC不同；JSON重复键、float/NaN；非规范或非约分有理数、bool坐标；缺/重时刻或fuel；独立reader的pins与producer不连；把case6 own冒称case5连续值；相交为空；任何旧HOLD被改写。

拒绝对照尚是计划。应分别在实际外层测试source/pin/gate拒绝，在纯关系层测试错fuel、漏1/2权重、反转区间、把最优值当own、把包络宽度当偏差。受保护原字突变会先被pin门拒绝，不能假称已触达更深的数学谓词。本包未运行任何对照。

## 6. 有限预算与待接外层

建议新保存算术task：CPU1/nice15、AS256MiB、work20s、close10s、absolute30s，CPU soft25/hard30s；总输入≤4MiB、单输出≤2MiB。它们是建议合同与终止帽，不是已测运行时。未来外层须保全原输入/原日志/失败前缀，file与目录fsync；close硬alarm不得被普通except吞掉。

核最多100,000次need；整数/有理数≤4096bits；完整旧1,984cells/58algebra/32summaries，新10endpoint；80状态交集、8均值、8原own-regret、8beta0关系。界的幂指数≤64。没有生成过程、最优控制求解、模型、目标函数、原reader调用。

本包没有远端载体，不能借旧任务额度、路径或actual身份运行。实际生命周期适配和独立hard-deadline外层完成后，应再冻结/根审/正式normal；当前所有future实际保持空。

## 7. 下一有限问题

case5单状态任意整数最小N目前只有必要/充分范围：fuel0为120…350、fuel1为70…127；case3/4分别182…189、91…95。它们来自定理，不是执行过候选搜索。若需要精确最小N，另注册有限新格预算，逐点保留结果，以自己格区间对同一已准入连续区间判定。不得借旧15872-option预算，不把必要下界首整数冒称最小可行。

固定均值在旧dyadic集合中的首个通过N64已经由纸面界得出。新隐式方法解决连续值精度，原格偏差与有意次优策略保持各自结论。
