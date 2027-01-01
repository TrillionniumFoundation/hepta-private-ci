# 新桥24行 + 新域4点的固定资格计划 V1

SOURCE_ONLY，未构造任何fixture、未调用任何candidate/reference、未生成RUN。
本包已有桥、求解器增量、固定fixture与独立参考源码；完整持久化资格runner/transport尚未实现或授权。
不修改旧20多模态计划/90件资格，不重训，不再选输入，不读取任何真实模型或媒体。

## 1. 预注册的28个candidate入口

bridge_fixtures_v1.cases固定24项，invoke每项恰调用quantize_words一次。
point_fixtures_v1.cases固定4项，invoke每项恰调用新namespace evaluate_at一次。
共10正常返回、18预期拒绝：桥8正16拒，点2正2拒。
API声明的quantize_rows在本固定集合没有执行调用，64行完整批量覆盖仍为空。
不得在遇到结果后换成批量回放、增加候选或重复输入；需新版本才扩大范围。

| 桥案例 | 输入及可反驳的目标 |
|---|---|
| P01_256_ones |256个精确1；source_sum=256，各count65536，真实最大分子bit_length1099 |
| P02_gate_equality |255个1与末项6913，共乘2^-13；source_sum7/8，gate等号；首146低项2341，其余109低项2340，高项16180370 |
| P03_gate_strict |P02末项6912；source_sum7167/8192，严格高于gate；全counts交独立参考 |
| P04_subnormal_scale |256个最小正subnormal；source_sum=2^-1066，各count65536；不称其为可信softmax |
| P05_subnormal_nonuniform |subnormal原u64整数257..512；source_sum=98432/2^1074，全计数独立重建 |
| P06_two_labels |(1,7167)×2^-13；counts=(2341,16774875)，低标签得到唯一增量 |
| P07_three_labels |(1,2,3)/4；source_sum3/2，counts=(2796203,5592405,8388608)，非二次幂完整merge |
| P08_255_ties |255个精确1；count首项65794，其余65793，完整tie及孤立run |

P02是确实得到2340的桥行；P25/P26的L2最小floor矩阵则是独立的合法solver域合成输入。
不能把它们说成由P06产生，也不能据其名义类型声称真实head来源。

| 拒绝案例 | 确定首拒 |
|---|---|
| R01 list轴、R02 L1、R03 L257 |BridgeError/ROW_AXIS；首回调之后，尚无word decode |
| R04 uppercase |BridgeError/WORD_FORMAT |
| R05 NaN、R06 inf、R07负零、R08大于1 |BridgeError/WORD_DOMAIN；规范原字已见，尚未加入解码质量 |
| R09全零 |BridgeError/ZERO_SOURCE_MASS；完整source_sum0已保留 |
| R10单坐标零 |BridgeError/NORMALIZED_INPUT_FLOOR；两字已解码，首gate拒绝 |
| R11末项6914 |BridgeError/NORMALIZED_INPUT_FLOOR；源relative总质量7169，首低项失败，division0 |
| R12缺callback |BridgeError/CHECKPOINT_REQUIRED；Meter已entered，row未开始，checkpoint0 |
| R13非空work |TypeError；原{"prior":1}不清空、不添加本次work |
| R14首回调 |确切PlannedCheckpointStop；row_first，checkpoint1，未解码 |
| R15末回调 |确切PlannedCheckpointStop；L3的第7回调row_final，算术完成、final_checkpoint_passed=false、无返回 |
| R16整数替word |BridgeError/WORD_FORMAT |

R14/R15是预注册真实函数调用中的人工回调异常，不能称为实际墙钟到期或outer kill覆盖。
真实deadline/MemoryError/IO错误不能被宽泛TimeoutError标签冒认为预期PlannedCheckpointStop。
所有原输入及异常type/message/traceback、before/after工作必须保留；预期拒绝后的checker/IO错误也仍使整体失败。
任何保存或close的后错须作为secondary，不能替代原primary。
Meter的first_failure只是有界类别/阶段摘要，不能代替外层完整异常原件。

## 2. 固定4点

P25：两个模态各有两个互换的完整行(δ,1−δ)/(1−δ,δ)，η=(1/2,1/2)，单配对叶outcomes=(0,0)，w=(1,0)。
真实值logδ，完整梯度(1,(1−δ)/δ)，第二坐标严格大于4096且小于8192。
同点cut及四node/gradient域都必须来自该同一输入；不重新选择权重。

P26：保留P25叶，加另一个配对叶outcomes=(1,1)，概率(1,0)的chance根，根fee=1/32。
零质量叶仍完整求值/保留；其log值、梯度不能丢失，也不假造发生概率。
根真实方差为0，h(U)=logδ−1/32；根梯度为P25梯度/h'(U)。
ρ<1/32给第二梯度>(7167×32/33)>4096；8192共同盒继续覆盖。
这只是一层实际收费backup；不是新生产模型成本测量。

R27：首行首坐标2339/2^24，其余补到1；明确在新概率域门拒绝。
R28：首行(δ,1)；两个坐标分别合法，但完整和不为1，在归一化门拒绝。
两者均在任何evaluation_attempt/log/inverse之前拒绝，不宣称覆盖更深算法分支。

两正常点合计4个node value、8个node gradient坐标；
候选2个完整point、1个backup、6个正η log项、12个exact_leaf_product。
候选range_reduction分别26、28，总54；LOG2每个Arithmetic对象至多一次，不把它算作叶项。
最终qualifier应读原work/by_kind/library_observed逐项检查，而不是把参考工作强制等于candidate。
拒绝没有“结果0”替代缺失；未知费用、校准、producer字段保持null/false的原语义。

## 3. 封存以后才导入参考

未来runner顺序固定：
先将28个完整typed输入、返回或异常、caller work、原solver附件持久保存并生成SHA清单；
只在这个全candidate seal成功后导入reference/exact_row_reference_v1.py与independent_decimal.py。
预期拒绝也必须有完整原件；非法输入不准调用Problem.record假装合法。
未来source admission须覆盖真正导入模块路径/bytes、before/after身份和同一任务输入；本包不是此runner的替代。

8行exact参考逐字解释原F64，用struct/as_integer_ratio而非候选common-unit解码；
用Fraction精确归一和Python标准排序，不调用候选merge、gate、floor或任何helper。
独立核source words/source_sum、每项gate、全部counts、Σcount、floor、tie序、probabilities与精确误差界。
参考正常轴长合计1540，因此decodes=normalization_terms=divisions=1540、sorted_rows8。
参考checkpoint合计3×1540+2×8=4636；increments记录实际值，通用上界1532。
这是stdlib受限排序调用的计量，不是排序内部比较次数或全部Python指令证明。
固定长度/位宽与统一外层时钟共同限界；不承诺任意机器在某毫秒完成。

P25/P26各调用一次逐字继承的独立Decimal110参考。
它用配对差平方求Var、独立方向链以及280步二分，不import candidate/P256、不作FD。
预声明总账：2参考点，root_attempts=roots=1，h_evaluations=280；
leaf_nodes3、leaf_terms6、leaf_logs6、mixture_products12、mean_terms2、variance_pairs4、
directional_mean_terms4、directional_variance_pairs8。
全部4个node value及8个node gradient与记录区间作1e-40诊断比较；
容差只用于独立Decimal诊断，绝不是向外舍入证明。
严格关系另核：P25梯度0包住精确1、梯度1包住精确(1−δ)/δ；
P26保留两叶/零边、根值/梯度及实际fee记录完整。
同点输出域/计数/metadata/null独立检查，不从candidate的passed布尔接受。

## 4. 纸面预算和未来执行前置

24个行入口保守预留130032桥组单位；4个点入口各固定80M，最多320M reservation。
已有每点53M理论上界不承诺deadline或最大8点；当前固定两点较小也不能因此减去失败调用花费。
桥与求解器是不同工作账；未来外层需明确跨28个调用预留与实际累计。
独立参考8行+2点另列账，不能藏进candidate计数或把它当在线免费oracle。

提出未来单进程1CPU/AS512MiB、phase240秒、child270秒、tree300秒；
所有桥checkpoint及4点deadline同一单调时钟，不在每个调用重新延长240秒。
这些是待具体runner/RUN冻结的拟执行门；本源码不创建时钟信号、执行器或provider。
P25/P26所用原M9参数/所有迭代帽、32bit输入/4096bit端点、8192梯度盒均不得因输出改门。
当前2..256/64行profile不保证所有大输入在固定秒数内返回；任何预算/时钟停止都保留完整partial。

成功桥row record保守24KiB、单row work48KiB；固定8 exact参考完整行<192KiB/行。
每固定小point record保守1MiB，合计candidate/参考/元数据可用16MiB总帽和单JSON2MiB作为未来设计起点。
实际writer名单、文件数、source/normal/failed receipts、per-file/fsync/自身manifest与工具返回容量须由完整runner另冻；
不宣称本包已有特定“52文件”实际名单，也不沿用旧90件的127名单。
输出超限即失败，不能截断成功记录或把未知失败字段补成0。

## 5. 明确未覆盖

24桥均为逐行；64行aggregate的边界/失败行累计只在源码与证明中审阅，尚无实际批量案例。
本包4点没有optimize调用，不覆盖全face实际枚举及停止状态；其算法来自已有独审的多模态V2。
没有producer、自然标签/模型调用、训练、实际理想F64误差、数据校准或同任务净收益证明。
所有原件/源审/已有actual均保留各自版本，不用新的SOURCE_ONLY声明覆盖任何旧UNKNOWN或负结果。
