# FULL94 两端点与成功路径消费者：独立源码审阅

## 结论

**ADMIT_CONDITIONAL_SOURCE_ONLY。** 对本报告明确读到的冻结新源、数学定义、实际调用接口、保存路径和成功消费者，未发现必须修改的确定阻断。不要求改动 `d4e3d6a…` 冻结包。根可据此继续原固定协议的实际准入；本结论不是科学执行、资源必然足够、目标改善或全模型训练成功的证明。

本次没有导入候选，没有调用 installer、metadata builder、producer、reader、模型、codec、目标读取、CE、DP、tail 界、VJP、native 或其他数学函数；没有 H 调用或 Git ref/tree 写入。实际执行内容仅为文件读取、SHA/ZIP/CRC/EOF、AST/compile-only 等元数据验证。

## 1. 精确身份与实际读取范围

| 原件 | 大小 | SHA256 |
|---|---:|---|
| 新 SOURCE_MANIFEST.json | 8,602 B | `d4e3d6aec925c06d20ffb16efb9f56a762e7d1f49f0f086f31e5dc14420e3c19` |
| 新 SOURCE_ORIGINALS.zip | 139,818 B | `eacbc145e8d2a0c7779726e1e8dd1afecbdea0bd5b05f62b9c559d085c6d1657` |
| 外置 B R1 父 SOURCE_MANIFEST.json | 136,923 B | `0610c433831d16eb128b581d38ae58d8b969263bfae036583caecc84393f4c0f` |

新包 55 payload、56 ZIP members、27 Python 全部原字/ZIP/AST 核验；27 个 Python 的 3,293 行均已全文语义读取。12 份当前技术正文全文读取。逐项清单和 SHA 在 `READING_SCOPE.json`、`STATIC_IDENTITIES.json`；不能把此范围扩写成父包 607 文件的重新全文语义审查。

父包 607 payload 全部重新按原 MF 核字节；另核 14 份作者来源 pin 和 3 份 C0 来源 pin。针对实际接口另读旧 Recorder、media/codec、text head、GC capture/cells/contract、保存器、分页与关系消费者；完整文件与局部行段分别列在 `READING_SCOPE.json`。父包既有源不改；依赖的 same-point 仍是 `58b6b8…`，实际 F provider 仍是 V5 `08d556…`，没有把新的 R provider 冒充 F 来源。

## 2. 真实 caller、72 个保存区与目标时序

`run_ascii94_once → ascii94_load.run → ascii94_experiment.run` 是真正的执行入口，不是仅提供未来计划。它读取原公共输入、完整 checkpoint、两份实际 F 的来源，建立一个新 native client。两个端点各产生两行、每行 Stop 与八个物理/active 子节点，共 36 个实际节点；before 的 16 个 active contexts 只被一次五列反向消费。after 完整生成，不复用 before 的数值返回冒充新候选。

每个节点有独立 generation Store 和 score Store，共 36+36=72 个 lane；同一时刻只允许一个 node Store 活跃，另保留 main GC Store。每个 lane 有明确 endpoint/row/node/stage、唯一 run identity、独立顺序、完整 Recorder 事务和关闭原件。失败 lane 不会写入 completed 集合，不重开、不重试。

每个端点完成 18 个真实字符族：1,692 个逻辑四模态 bundle、6,768 个 payload 引用，来自 1,746 次实际序列化。全部 generation lane 的原 typed graph、CAS、比较结果和分页读回完成，main 的完整 seal 随后落盘；只有其后才能读取三个旧、已曝光的目标导出正文。after 仍有新 seal 和新的 release 事务，但复用已冻结目标缓存，不再读取新目标正文。`ascii94_targets` 与 `ascii94_saved_main.finish` 对这条先后关系和实际三份 export 顺序有显式约束。

“四模态 bundle 数”与“实际序列化次数”不同，源码没有隐藏这个区别。三份数字 payload 在同一节点的 94 个 bundle 中共用真实 anchor 原件；不是声称 94 次完整 compose，也不是只造映射而没有 94 个文本 payload。

## 3. 94 个文本质量与原硬质量的对应

原 `neural_media_codecs.quality(0, …)` 对 decoded **字节**作单位插入、删除、替换 Levenshtein，分母为 `max(1, n, m)`。原 text decoder 仍要求 UTF-8、至多 63 字节/EOS 合同。新支持固定为 ASCII 33…126，位置来自原输入 missing 槽，目标不参与选择位置或字符。

真实生成先调用一次原 full compose，anchor 为 ASCII 33；另 93 个文本值只修改实际 decoded anchor 的该字节，然后逐一调用原 serialize/decode/visible。读回消费者核实际文本字节、位置外原字、数字 payload 同字、完整 family mapping 和各次原 Recorder 请求/返回。没有把新算术返回伪装为 93 次旧 full reward。

对 `a(c)=L·c·R`、目标 `b`，源码所用恒等式是：

\[
d(a(c),b)=\min\{\min_j(P_j+1+S_j),\ \min_{j<m}(P_j+\mathbf1_{c\ne b_j}+S_{j+1})\},
\]

其中 `P_j=d(L,b[:j])`、`S_j=d(R,b[j:])`。最短编辑路径消耗被选字节的唯一一步要么删除它，要么匹配/替换；前后两段分别给这两个 DP 边界。反向拼接也给合法路径，所以公式双向成立，包含全部插入/删除情形。空目标的第二项为空时也被正确处理。

`ascii94_exact_quality` 保存完整两张 DP、边界、各候选项、94 个距离与 Fraction 质量。`ascii94_saved_scores` 不调用原 quality，而检查保存整数的每格递推、边界、94 个最小值和分母。由于 94>63，必有支持字符未出现在目标；“非恒定表”等价于匹配对角前沿严格优于 absent 距离的诊断亦正确。该诊断在目标释放后才发生，不用于筛支持或改实验。

每节点一次真实原 `media.exact_reward` 给完整四质量及 joint；I/A/V 复用以同 packet、同数字 payload、同 released target 为条件。新 joint 表逐行用原式 `sum(Q_T,Q_I,Q_A,Q_V)/8 + min(Q_T,Q_I,Q_A,Q_V)/2`；ASCII 33 行必须等于这次原硬返回。读回还把原 reward 输入、四次 decode/visible、target value pin、完整新 table 输入连在一起。因此这是精确评分复用，不是把旧 scalar joint 拆成四个猜测值。

## 4. terminal、反向与接受规则的范围

新 terminal 取实际节点输出的 94 个 logit words，与完整新硬质量表进入原 eta=4 归一 CE。非恒定列保留 raw 与 zero 两个原 CE 返回，再保留一次原 pullback；恒定列用 exact Fraction 等值恒等式、94 个精确零 bar，CE 调用数为零。108 个数字模态列必恒定，其余 J/T 列是否恒定由完整实际表决定。

`ascii94_terminal` 的输出 bar 只落在该 94 窗口；raw/state 的新 terminal bar 为零。后续仍通过同一真实 GC 五列 adjoint、active context、原 readout/物理/kernel/critic 链汇总到共享参数。`gc_cells` 的归一 log bar 为 `(prior−posterior)/eta`；这与有限输出概率律的导数一致。不能称为 argmax、硬 codec、机器整数舍入或全 IEEE 图的普通导数。

该解释只适用于声明的 94-bias 不变族。原 text head 为 `head + beta*(Wf+b)`；在本族内 beta、物理状态、critic、事件律和费词固定，active 插值两端对同一 bias 的系数相同。强制字符时覆盖整个窗口，故硬输出族对这 94 个 bias 的响应只经概率律。源码同时比较 before/after 的其它所有参数、实际 F、状态、law、数字输出、全部强制 payload 和质量；这些有限点检查不能替代文稿的结构条件。

J 继续使用原 GC raw action/context CE 及原 C0/费用位置；四 H 使用归一 CE。新 full94 terminal 是显式新目标定义，不能与原两字符 B 或旧确定性 argmax 的指标混称同一实验。新 selector 的增量规范 tariff 为 0 是预声明假设，全部实际离线枚举成本仍单独记账，不等于硬件免费或在线采样已实现。

唯一提案只改 `T_bias[0,:]`，固定步长 1/16、原 ±4 box；原 11 参数中其它字节必须相同。实际接受合取：原 J 梯度词与实际 F64 位移的精确 Fraction 内积 >0，且完整 after J 的返回词严格大于 before。无四 H floor；四 H 全报告。零位移、抵消、词内积非正、J 不升均可得到有效 `HOLD`。不据此推严格实数改善、全局最优或未曝光泛化。

## 5. 独立核过的固定调用账

| 项目 | 两端点总计 | 依据 |
|---|---:|---|
| 完整 N2 / 行 / 节点 | 2 / 4 / 36 | `experiment` 与原 `generate_row` 调用 |
| generation / score lane | 36 / 36 | 固定 `(endpoint,row,node,stage)` 集合 |
| 原完整 compose / hard reward | 36 / 36 | 每节点各一次原调用 |
| serialize / generation decode / generation visible | 各 3,492 | 每节点 4 anchor +93 文本 |
| score decode / score visible / 原 mode-quality | 各 144 | 每原 reward 四模态 |
| 新 text DP table / joint table | 各 36 | 每节点各一次新函数 |
| codec Recorder calls / 成对原捕获 | 10,836 / 21,672 | `36×(292+9)`，每调用 request/return |
| 逻辑 bundle / payload 引用 | 3,384 / 13,536 | 每节点 94×4 |
| terminal columns | 180 | 36×5 |
| 恒定数字列 / 非恒定 CE 上限 | 108 / 72 | 精确等值分支 |
| 原 GC CE cells / raw+zero | 94 / 188 | 继承原两 N2 图 |
| native LIN / VJP / 全命令 | 16 / 8 / 26 | before 8LIN、8VJP、after 8LIN、HELLO/QUIT |
| native callback / contexts | 103 / 16 | 原客户端与独立 wire join |
| 公共 input decode / 旧 export body read | 8 / 3 | 与节点 codec 账分列 |
| 新 F / 新投影 R / FD / 部署 sampler | 0 / 0 / 0 / 0 | 无对应执行支路 |

计数不是只抄作者表格：已从每个 Recorder 的具体嵌套调用、实际 retainer 标签、lane 完成记录和消费者固定集合逐项对应。源的 count gate 同时要求所有 observed return 都有 durable ACK；精确值是否在未来实际达到，仍由真实 normal/原件决定。

## 6. 成功消费者能否消费原生成返回

已全文读 `verify_ascii94_saved`、`ascii94_saved_readback/graph/node/main/core/scores` 及其必要旧分页/关系 ABI。该消费者是独立 saved-byte 任务，不用失败前缀的成功替代 producer 成功。它先要求实际完整 producer request/start/status/logs 和 receipt，使用 canonical `start.job.id`，再核精确原请求、source/绑定/输出、终态、完整日志与公开结果。

完整 archive 稳定 whole SHA、全部成员命名空间、每成员 CRC/SHA/EOF 与 ARCHIVE_REPORT/实际文件逐项绑定。main 与 72 个 lane 的 INDEX、CLOSE、CAS、dense tuple 原词、stencil、entry comparison 和分页原件都进入检查；未绑定的额外 lane 文件不能跳过。INDEX 排序后的 stencil 字典不被误作原文件插入顺序，原编号文件逐个核对。

每个 graph 经完整 typed validation/materialization 与 dense expansion 后才投影到语义关系；原别名、独立实例与跨 stencil 边界先验证。投影不代替原图，也不把相同内容的不同逻辑调用合并。ACK 核六字段、run、phase、sequence、原 entry SHA 与 label；跨 Store 引用用实际 lane identity/原 receipt，未混用 main 的序号。

已核的跨层关系包括：真实节点→anchor 输出→97 次实际 codec→94 个 bundle→全批 seal→旧 target release→原 hard anchor→完整新 DP/joint 表→terminal→同一 GC scalar graph；同时核 before contexts 的一次五列消费、候选 PB 与唯一 readout 的返回归属、两端点不变族、原 J 列与实际提案、完整 selected owner/公开 RESULT。

数值检查范围要保持准确：DP/Fraction/保存词位移等明确关系由 reader 重新检查；CE、native、VJP 和模型算术不重新求值。特别是完整 CE/local-pullback 原请求/返回虽都被原图审计保全，消费者不是逐个重算所有 CE 指数、梯度加法或对每条新 logit-bar 实施第二套数学实现。此部分正确性依赖冻结源码、完整原始输入/返回及已列因果 join；不能把 reader PASS 写成“整个数值算法已独立重算”或“全 IEEE/实数导数一致”。

## 7. 资源、耐久与失败终态

生产 AS 3 GiB、单 CPU，work/close/absolute/normal=14,400/3,600/18,000/18,300 秒，CPU soft/hard=7,200/7,800 秒，起始 disk≥64 GiB。独立 native 子进程另有原 20/25 CPU、128 MiB AS 上限；没有把该额外子预算说成主进程 CPU 上限已包含它。

main Store 3 GiB，generation lane 512 MiB，score lane 64 MiB，单 CLOSE 8 MiB；另有总 evidence 24 GiB、raw 23 GiB、200,000 文件和 25 GiB ZIP 上限。所有 main/lane 写入共享全局预留计数，失败预留不退还；CLOSE 原件也计入总量。原 graph/dense/stencil 上限保持，未靠丢字节或放宽 alias 来避开 cap。ZIP 使用 STORED 且成员/路径上限显式有限。

这些是会导致失败的硬边界，不是证明 RSS/CPU/磁盘实际必能装下。源码和文稿诚实保留这一区别。saved-reader 的独立元数据/检查流/归档上限为 256/64/272 MiB，其实际耗时与可完成性也须真运行确认。

work 超时先锁定并武装不可延长的硬 closing deadline，再抛出；普通失败尽力保存原错误、完成前缀、active lane 的 incomplete 状态、source-before/after 和 PROCESS。最后 stdout flush 也在同一硬期限内；到期 `_exit(124)` 不依赖异常展开。硬 kill/存储失败只保证此前 durable prefix，不宣称必有完整 ZIP。成功合取完整 source、native 终止、全部 lane、主保存读回、archive 和无 closing error；没有吞错后沿旧 passed 状态成功返回。

## 8. 理论文稿与实际解释边界

`ascii94_tail_bounds.py` 的 exact-word-real 尾界是另一未运行的有界库，不在本科学 normal 内执行，不改变本次 F64 接受标准。其 exp 正级数/有向有理界、CE 省略误差和有限 N2 传播只在明列共同域内成立；本次未数值调用。

全94仍可能零信号；共享 94-bias 跨节点加总也可能抵消。文稿的非零充分条件要求共同方向/正 adjoint/固定族等前提，不从单节点非恒定自动推全目标可升。一般 C0 负 child partial 反例不等于当前冻结 profile 已有 bug：当前系数、ContinuationBox 和实际 pullback 符号门保持；`whole_box` 的更强检查没有被冒称本新 caller 的已执行门。

原理论快照中“library-only/尚无 outer”的历史叙述不作为当前执行合同；新包 `SOURCE_SCOPE_ZH.md`、`ROOT_EXECUTION_SEQUENCE_ZH.md` 和实际入口明确给出了当前 source-only 可执行范围。原 B、三臂、同点或安装 PASS 都不能替代 FULL94 的新 producer/reader 实际。

## 9. 根后续能据此做什么

可继续原 seven-flags review、实际资源与 key 准入后唯一固定 producer；成功后再运行冻结成功消费者。需要保留有效 HOLD 与完整失败，不能调整支持、阈值、费用或重试原 key 来换结论。本报告未新增实验矩阵或验收门，也未要求重做旧 F/R。

本报告交付时：FULL94 producer、完整 saved-reader、tail 数值和严格实数改善在本 peer 内均为 **null / 未执行**。根已进行的源安装不由本报告重标为科学通过。最终科学判定与任何外部采纳仍由实际原件和根审决定。
