# 固定 55 对候选：保存数据前验、条件证明与新协议

## 结论

本件只对保存的原字节做 WAV 结构解析、整数 SSE、Fraction 和 F32 位词核验。没有调用模型、codec、逆查询、DP/LP、exp/log，也没有使用开发集选择候选。已完成的原 64 对实验仍为 UNKNOWN_EXACT_MENU_NOT_REALIZED / HOLD，64 请求、0 对采用、三份完整 checkpoint 全回滚至 677d。

新的候选规则预先明确：仅保留原查询中两个坐标在全部 152 发生处均匹配的 55 对，沿原完整幅度和保存的 110 个 F32 词；其余 9 对的残差为 0，偏置保留原 677d 词。残差为 0 不表示偏置为 0。9 对索引为 [1,2,16,20,25,34,36,50,52]。本件不是将原 exact64 门放宽后改判。

普通本地纯数据 reader 已 exit0，38,702 次显式数据断言通过。读取34个固定原件12,366,330B，608个payload全SHA；152×16,000原始PCM及8个固定目标逐样本平方和，与保存G公式和context聚合完全相等。断言数包含JSON重键/输入身份等，不冒称每样本一个单列断言。

八个原音频floor全部通过代入；另外24项在同保存路径与计数法则下保持原品质等号。19/152处SSE gain为负，最小−1,415,790。P06_02相对当前677d音频品质下降，但仍高于原95899κ。严格CE没有计算，模型同时安装110词后的完整PCM没有验证，因此当前不构成科学接受或部署。

## 固定原件与边界

当前中心677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8，3,308,492B；功能身份c836a1be573d0fca8623ee02feaba025ad17cb27e0d7ecae7c19ef24e26cfca1。
原floor checkpoint95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2，原功能身份6d982f3218a6da6edd5dc5d185b3fd4f2d3aa05f74a6b5d64e25d139dca6c664。
固定模型Git281650ab9c84f747bf87d44b771c5837e12ae51b、树ae8ae423f7811f6b896e9da2039fe07a426b9b0f、codec1e6ede5207f0a41ab642e5d551460e025e1b5f97。
实际查询Git33e0b31247e0b0c2480b1da5b5313b5e50aa36d0，99980B/SHAa51793378ac32710a74fb6e123488339b9345d600c018f4789fe63484262c3e3。
固定系数3578B/SHA2016bb28eb63eb5dde0e9604cb38082d9a15b8beeb0762adfd1e8d011869a63c；PROBLEM379856B/SHA8cabe2f838b95b32aa8e48ed18691167908cdcafbeb5ca472ab897d1bc08bc02。
原新64实验55对匹配仅是该probe字段，不是新候选完整PCM验收；实际最后完整阶段是all_requested_coordinate_words，未到final_full_PCM。不能把未找到9对说成数学不可行。

## 精确代入

每对在i加d、j减d，G=(target_i−old_i)−(target_j−old_j)。支持互不重叠时：
SSE55 = SSE0 − 2ΣG_j d55_j + 2Σd55_j²。
保留55原幅，9个d55为0；残差平方范数为4,137,146。K=16,000×65,535²=68,717,379,600,000，品质q=1−SSE/K。原每context73叶完整计数之和1024；发生处count是所有引用该payload的叶count和。原32κ与run_bound原件、实际quality_measures和PROBLEM交叉一致，没有把κ换成当前677d。

| context | 假想加权SSE | 原floor SSE上限 | 精确余量 |
|---|---:|---:|---:|
| P06_02 | 418676801108 | 418760441588 | 83640480 |
| P09_01 | 5153189682268 | 5161952908940 | 8763226672 |
| P14_03 | 1513446470140 | 1517482768900 | 4036298760 |
| P08_25 | 5053649525028 | 5064189420740 | 10539895712 |
| P15_11 | 16961603354080 | 16986224764616 | 24621410536 |
| P16_02 | 31605772999992 | 31634334695632 | 28561695640 |
| P12_05 | 67143824469428 | 67161960147540 | 18135678112 |
| P22_105 | 7470846744888 | 7482443327552 | 11596582664 |

P06_02相对原κ余量174251/146597076480000；相对当前677d差−6161329/732985382400000。全局CE prior仍1/8，32floor仍逐context×modality，不能用均值覆盖单根。

## 逐坐标与反馈条件证明

实际head先由固定公共h和innovation σ形成private向量，再TF.linear(private,head2_w,head2_b)，随后逐坐标tanh。固定同一h、σ、权重和逐坐标执行语义，输出i只受head2_b[i]影响。已有55对探测支持选择110词的候选依据，但不自动保证实际后端同时安装后的一致性；须以fresh完整树验收。

原codec逐坐标执行int(round(32767*v))。若所有152处实际PCM精确等于old+z55并无clip，因每对支持均位于同一个15-bin且和为0，每bin整数和与长度不变。音频反馈除以32768是精确二进制缩放；最多1067个int16值的中间整数和绝对值小于2^26，低于F64的53位精确能力。同sum/length因此给出相同F64最终除法及16个反馈词（含valid=1）。

由相同initial和每个action/σ路径上的相同反馈，H=2逐层advance输入相同，条件上可推出后继h、固定policy、integer counts和完整chance law不变；非音频head输入/权重不变，text分支的固定initial-memory c也不变。原字history及其SHA会因audio payload改变而改变，只能按action/innovation路径对应，不能要求raw history摘要相同。

这只是带明确前提的结构命题。两坐标probe绝不能替代同时安装110词后2,432,000个音频PCM词、456个非音频payload与fresh完整法则的检查。

## 位词与可恢复数据

110新词来自实际query，均finite且[-4,4]；头偏移2408908B、长度64000B。失败18坐标及其他15872偏置保持原字，其他参数不改。policy115词SHA仍dc100bc72193e2615e83e28b01e9ea1767b5ca745df17eab45087453cc52965d。
本地已完成的纯内存checkpoint字节替换SHA为583913b24b215bbd8e1ddf2d618f58926f23b46d60dfb6ff3b0f85ff276496d5。其相对677d精确位移平方72790824357089195769/18889465931478580854784，parameter_R8_enforced=false。该SHA是候选准备身份，不是模型输出或部署证据。

原124109B raw报告（SHA3803590b4e7aecb167933492a0b9eb9971a8d9206199f36b572a7bb6113a7239）和27738B完整old/new词表（SHA0e889fd7873dbb72ac13ae50556eda37549a49ebf4af256b66f1f16100469369）已在offline前成功写入本地，但工具内存未保全文，尚不能冒称已Git保存。已另从真实query Git全文恢复110新词表，保留原checkpoint绑定；它是新恢复文档，不冒充原27738B文件。

## 后续新单候选接口（仅准备，未启动）

新版本/目录绑定当前完整677d、实际110词表、原95899κ、完整训练原字与六源码。先fresh重建8训练baseline，逐字核608payload、152音频preinnovation参数、72actor节点、584leaf law及原interval，不以8root初值等同full law。
一次安装110固定词，无任何新逆搜索；fresh8candidate逐词核152×16000 PCM=baseline+z55、456非音频payload原字同；按路径核state、feedback、policy、counts、法则、完成性、费用与全checkpoint身份。任何准入失败/miss/UNKNOWN都HOLD并回滚整个checkpoint。
候选按自己的完整law通过原32floor，并相对当前677d通过原严格CE。method、非空合法weight edit、原box、strictCE、32floor同时满足才接受，不沿旧逐发生正增益门。
决策后才读取原44中的19dev原件与开发媒体作8retained dev观察。24fresh树/1824payload/216policy/192advance/24initial的完整记录仍须纳新源与预算；旧5320查询不重做。当前没有新科学执行。

## 负记录与收件事实

首次纯数据reader将单context局部0..72叶索引误比到PROBLEM全局0..583索引，在context1正常exit1；修为context×73+local后exit0。原数据/原科学不改，错误及唯一literal差分保留。检查数38702属于修正后实际reader，不含假称成功的初次运行。
原105件接收尚不完整：45文本均已Git保存/全文回读，60复用项中57个远端file_info核同；旧44仅10/61块，ROG与localexec均暂停。没有对partial XZ解压，没有用未接开发包选55。
