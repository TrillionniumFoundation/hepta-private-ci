# 鲁棒参考方向 → 96 个 binary64 字值：限定独审

## 结论及范围

完整读取 numeric_word_bridge_review_v1 的 7 件（23,266 B / 418 行），首末全文和 SHA 一致。核对全部 10 个绑定源码及三个原 ORIGINAL_WORDS 文件的完整字节身份；另沿原 endpoint_math SOURCE_BINDINGS 找到并读取 e96_sparse_budget.Book。没有发现此小核及其位界/舍入合同中的确定阻断错误。

本审只覆盖新 robust_word_slot.py、BRIDGE 与有限边界计划，以及其实际调用到的旧字值、算术和薄接线接口；不重复背书旧数值求解器，也不把尚未交付的外层 caller、资格或科学端点记为通过。原包 execution_ready=false 是准确状态。没有 import、AST、模型、AD、LP、Fraction 算法、候选形成/验证、H、provider 或 Git 执行。

## 1. 同一真实 baseline 与固定八步

坐标序固定为 theta.image_refiner__2__bias 的 64 字及 theta.image_refiner__0__bias 的 32 字；原三 seed、512 IDs、r=1/16、t=2^-k（k=0..7）均未改变。每槽从原 words 独立形成，没有累计修改上一槽。

三个已保存 ORIGINAL_WORDS 的文件 pin、角色 shape / torch.float64 / SHA，以及原 checkpoint pin 都有完整实际原件。本核用 canonical hex 解析并核两角色的 <64d / <32d 字节 SHA。它不会自行重读 NPZ 或调用模型。真正来源和 checkpoint pin 的准入仍属于外层：仅伪造相同 header 不能代替实际文件/H/模型身份。

prepare_matrix 完整准入 2049 行、196704 个系数，形成由 tuple/Fraction 构成的只读 matrix；form/verify 各自需独立 prepare，并可各自复用八槽。MappingProxyType 是只读容器，不是来源票据；文档明确要求真实 prepare 和完整外部绑定。

## 2. 一次 RN-even、零符号与至多一次向内调整

非零方向坐标先构造精确有理 target=x+trz，再由 producer 一次 float(target)。verifier 不复用这次转换，而通过旧 nearest 的两个相邻字距离、偶尾位、零符号和有限溢出规则检查保存 RN 字。

零方向坐标直接复制原 canonical words，包括 -0；没有把 Fraction 的零自动变成正零而破坏字节身份。所有原 words 有限；非有限、非 canonical、解析错误和预算异常保留 incomplete。

若有限 RN 字超出 [x-rho,x+rho]，向原 x 一次 nextafter 足够：目标在该闭区间内，越界 RN 字与目标相邻，向 x 的紧邻字位于 x 与目标之间或其边界。实现仍重新计算真实 s=stored-x 并严格核 |s|<=rho，不以该说明代替实际门；不循环修补或调整步长。

全部 proposed words、96 个实际 s、rounded words、inward 索引、角色 SHA、changed_words 与实际半径都被保存。verify 逐字段精确类型比较重建结果，bool 冒整数、改后继字或漏末行不会因为宽松 JSON 比较通过。

## 3. 实际字值的参考门，而非理想步的替代

每槽都用原 Fraction 系数重新扫描实际 s 的 1536 个 H 行及 512 个 R 行。每一乘积分别向外 floor/ceil 至 2^-160，按原序相加，不以 float 容差准入。

充分门是所有 upper(Hs)<=0、所有 lower(Rs)>0、实际半径成立和精确 p=g·s>0。若 hard lower>0 或 root upper<=0 或精确 p<=0，属于完成的参考拒绝；跨零而不能证明符号则为 word_reference_bounds_unresolved。两者都不等于原问题不可行，也不应启动模型。异常/预算耗尽则另为 unresolved_incomplete。

若 v=trz、e=s-v，则每行 a·s=tr(a·z)+a·e，且 |a·e|<=sum_j |a_j| |e_j|。新核直接检查左边，避免用理想线性余量偷换实际字值。

对 96 项的既定外包，0<=a·s-L<96·2^-160 且 0<=U-a·s<96·2^-160。因而严格理想余量 m 足以覆盖舍入及该外包误差的一个保守条件是 tr m>sum|a_j e_j|+96·2^-160。此条件不是新增准入规则；代码直接核实际 L/U，并诚实保留真零行的跨零未决。

精确 p 与 p/4 独立保存，不用理想 tr(g·z) 或浮点预测取代 Armijo RHS。参考梯度不是 q+ 的真实梯度，未知曲率、F64 forward 与整数概率桥的余项没有补零。即使参考全部严格，也仍须原五项实际门。

## 4. 位界和注册工作量

每个 g 的分子/分母准入 <=4096 bit，D=lcm(denominators) <=16384 bit。逐次 LCM 在已接受前缀下最多约 20480 bit，超 profile 作为 incomplete；不是把原 LP 问题判为零最优。

有限 binary64 差 s 的分母整除 2^1074。半径门后 |s_j|<=1/16，因此精确 p 的每个部分和分母整除 D·2^1074，位数 <=17458，绝对值小于 96·2^4096/16<2^4099。p 和 p/4 的已返回 Fraction 分子/分母保守 <22000 bit；原 32768 bit 帽足够。此证明不声称覆盖 Python 内部 GCD 临时整数。

H/R 系数 <=16384 bit，乘实际 dyadic s 再作160位移位，所登记的 Fraction/整数保守 <18000 bit。每槽固定196608个 product；每项1 mul和两个add（每add两次sub），故全行983040 registered scalars。精确p另288、p/4另1；字值解析/nearest/构造的额外注册操作保守10000，合计仍<1m/槽。最多6 prepare+24 form+24 verify共54 API的声明与代码相符。

解析、Fraction检查、LCM、round/nearest/nextafter attempted/returned、partial words、wall/CPU各自列账。该1m不是总Python指令/IO/MAC，也不是整个未来caller的总成本；IO、输出体积和全局截止必须在薄入口中另冻结。

## 5. 一项怀疑已关闭：旧 p 解析器实际帽

旧 e96_pair_slot.read_record(...,32768) 委托 e96_sparse_budget.Book.read。实际 Book.read 默认 raw_input=False，采用32768 bit；raw_input_bits=4096只用于原稀疏矩阵原始输入。新p/p4的保守<22000位可被同门读取，不需升帽。

该源为 downstream_review_v1/e96_sparse_budget.py，5776 B，SHA b5b62ac333961c6725c39986a68153829d743bd6943a18b37d059ff8f8bae5ae。没有把这项已核事实误报成新的阻断或改源码理由。

## 6. 仍须完成的最小薄接线

| 原文件 / 责任 | 必要改动及保持的门 |
| --- | --- |
| E96BiasEdit | 允许新已独立验证 schema，仍核真实64+32原字、候选SHA、21角色/其余19角色、copy后身份、partial-copy poison和恢复。 |
| e96_staged_decision + e96_saved_reference | 同时改读 root_reference_prediction 与 p/4；真实解析次数/费用一致保存。不能伪造旧四产品向量。 |
| e96_search | 旧构造器强制24 mixed slots全qualified，不可原样接入。保留24预声明位置、k-major和每seed首个五门通过；分清无见证、参考拒绝、包围未决、失败未完和首过后未运行。 |
| baseline cache | origin集合等于真实启动trial的seed集合；不为补满三origin额外跑模型。 |
| 来源/外层 | 原checkpoint、witness/H/CHECK_PRODUCTS、完整矩阵/ID、双方独立prepare与保存后verify、原owner/IO/截止必须实际绑定。 |

原 root CE strict、mean quality非减、mean pixel非增、quarter Armijo、actual mean path MAC非增五门保持定义。cheap拒绝的CE与相关robust门须not_evaluated；接受须五门全部实测。epsilon=1/512的真实robust诊断另存；若五门首过但robust未过，仍保留该事实，不事后更换槽或调门。

本包依赖和已读原件没有 USPS 输入或候选重选路径。本审没有读取外部分布数据。有限八步不保证成功：例如原字2^53加不超过1/16的位移可全部舍入回原字，p=0；缩步更小不会消除此问题。

## 身份与判读

SOURCE_MANIFEST 1071 B / 4d3a1675adf86e74a18feaa43dbc47f7f371123af96fb05f40b79ffd5725cb21。
robust_word_slot.py 11141 B / 715cfd1f0bccb9f6a140393e23bc271a8b8654355c3455ba18656d18e850c8bf。
7件首末与13件绑定依赖/原words均全文回读匹配；补充两件父绑定/Book单列于READ_IDENTITIES。审阅通过仅限上述源码数学与接口，不等于新的见证、资格、端点或全动态NDU最优证据。
