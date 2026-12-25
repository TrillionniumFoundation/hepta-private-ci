# Saved-law consumer 外层：限定独立源码审阅

## 结论与范围

在本次完整读取的新三 Python 共605行、入口父差分及必要来源/预算接线内，未发现确定阻断。最终索引7a8a4b33a15e2fe6ecaa5f1f6df333e94a7d33d1，运行freeze8a408a3667f12809d136b673c41006198925e65e。入口先运行新增8例，再仅一次计算3234行；constant与visible conditional两种固定组合共享该次行结果。没有调用旧18例、模型、AD、LP、科学RNG、exp或log。

这不是新8例或保存数据计算已通过。900秒是否足够、16MiB LAW_RESULT能否容纳真实结果仍由实际门决定。本审阅没有运行候选函数、Python、AST、Tensor、模型、资格或H，没有宿主或Git ref写入。

29个不可变对象269440 B首末完整字节相同，身份见READ_IDENTITIES.json。范围含新三核、入口父文、patch、最终manifest/freeze/map/request/AUTH/plan/budget、必要旧IO/decoder/epoch模块、原capture来源元数据及三件实际小回执。conditional数学核沿用独审MF ea531b27032442fef698d7b9bd69a7267e03ac87；本次只补读共享回调边界，不重做数学证明或旧资格。后续fixed32物化器不在本报告内。

## 源码与装配

| 源 | 行数 | blob |
|---|---:|---|
| run_saved_law.py | 301 | 8360701ba511733641dd387fdcec9a3081962a4a |
| law_saved_study.py | 176 | 99a29adb2ced479589353851a156f1342c8bc4aa |
| law_capture_admission.py | 128 | 6cea83af812f9d1defc0f37c44fb42687450aa13 |

ENTRY_DELTA从父2034b06eff387955e4eb88c9deee9b0d02ffdb39正向逐字重构新入口，逆向逐字重构原父；10hunks、+97/−108。旧checked完整读取、首末版本、单链接、O_NOFOLLOW和独立cleanup账保留；新预算显式写入后继。

32件物化表=30运行payload+manifest+freeze，共415019 B；每项relative、绝对目标、bytes、SHA与freeze/manifest相等，REQUEST/AUTH的两份metadata pins也相同。最终CONSUMER_PLAN的output是目录字符串，output_contract另列。

SOURCE_BINDINGS保留起草时capture review pending；ACTUAL_CAPTURE_PROVENANCE明确后来的Root完整review，不更写历史起草状态。AUTH模板两个review字段仍false、publication仍null，须Root填真实值才可准入。本报告不把source文本身份冒作宿主物化完成。

## 实际capture与原18例准入

admission先核原capture完整freeze/manifest字节和30成员表。原18例由law_run_checks.admission消费既有RESULT/MANIFEST及H八字段，核名称、group、原source首末、runtime与cleanup，不调用run。

capture固定同一H、12产物和RESULT的13项manifest，核原RESULT的stage/revision/output、首错/收尾、14输入与30源码首末、原资格来源、runtime及12输出。51实际batch的policy/offset/count与planned/attempted/returned MAC、exp、metric逐项相接；18参数、3buffer、42 snapshot成员和12序列化记录均入门。合计2090561088 MAC、1034880历史exp、112585392 metric scalar只作来源费用，不记成本轮新模型工作。

本次独立读取实际capture的ROOT_REVIEW、H_STATUS、MANIFEST，核H1a2ae0123f7-d253-27d8d及digest7638bcf1a263c10a4c322b8670d073c1d17e89f5875f7da02de9ae0435da5423；RESULT pin3892945 B/fe19f19da5a90675a559c55d9267d3e16083b8523154d260920dc2eec189d184与plan吻合。本次没有重新读取3.89MB完整RESULT或12NPZ；Root完整读收和未来入口的整文件SHA门分开保留。consumer自己重新读取三个snapshot与三个P1078；其它六产物只是原producer闭合及pins，代码明确该边界。

## 数据与单次共享计算

18固定文件包括P1078/C512原数据、六个旧P/C表、三个snapshot、三个capture P表及四原回执。每份前后按同bytes/SHA、完整读、路径/fd首末stat核验，原始输入单次29664351 B。

prepare解码11普通NPZ/80成员。原data_gate完整核x/target/label/id和真实顺序，C确为P前512完整记录；每个旧C的八成员再与旧P[:512]逐字核。prefix由固定INPUT_PLAN和实际数据门共同承担，没有把任意C或仅ID相等当作前提。

真实F32 Px/Cx按C序导出，连原FEATURE/Q32结果送既有条件核，不用ID、label、target代替feature。旧producer F64 normalized MAC列与raw MAC分别保存；snapshot中的F64 exp、leaf/node值不重算或替换。域仍为已暴露训练P/C，非holdout。

adapter显式复制1462784 B、payload哈希1094144 B、旧F64→Fraction16170次；原decoder复制/哈希另列，未冒充全操作计数。新增8例逐项记录started/returned/complete，首错终止并保留余下not_run，成功后才进入evaluation。study.started在调用前置位，拒绝再次进入。

evaluate_payloads对每个snapshot每行只调用一次saved_row，完成3234行和constant fold后，将同一rows对象交additional_fold。callback事前挂partial账，两个fold完成才置table_law_evaluated与study.complete。没有第二次Q52遍历、新LP或新exp。

## 费用、epoch与失败

named IO和loaded-runtime IO分账。新named上限192次/192MiB，正常102次；含最大AUTH时预约60289914 B，EOF探针先预约。普通80成员/2207040 payload B受原16MiB解压门，三snapshot42成员/56201664 payload B受60MiB门；行切片3234×2175×8=56271600 B。

loaded runtime仍为原2GiB/4100 opens/16384 calls/8 Reader/2048文件，未随named预算放宽。入口用原physical venv、-I -S -B、固定pycache与显式sys.path。preflight保留14critical内容/链接，另核当前libc/libm和两Torch定义源；before/after完整modules/maps/files/SHA相同，首次snapshot事前投影第二遍费用，余量不足拒绝。没有把此源码审阅叫重做703资格或当前epoch已通过。

请求900秒、工作720、收尾840，2GiB/CPU200；失败不自动重试/分块。正常35312046 rational wrappers、455994节点参考/量化等是有限源账，旧18例不构成吞吐保证。conditional预约1276480<2000000；其它静态小例/fold上界与运行计数分列。数值大对象、Python开销与输出缓冲均受实际内存帽，未预填RSS。

LAW_RESULT≤16MiB，RESULT≤6MiB，其它metadata≤65536，累计32MiB并留65536紧急余量，全部create-only且完整字节回读。文档10–15MiB只是估计，真实超帽必须失败。完整3234行不全序列化，但汇总、当前行与partial账保留。

第一工作错误保存traceback；after epoch和每份输入/源复读错误分别追加final_errors。只有新8例、study、两fold、LAW_RESULT回读、源/输入首末、epoch和cleanup全满足才passed。写RESULT/MANIFEST、stdout后仍核deadline；晚错另存FINALIZATION_FAILED，不把先写passed当作H0。

saved F64 exp仅表示原保存数值。外层保持旧表、capture表、精确saved-mass乘积、P*区间、Q52的分解，不合并来源或数值。physical_accepted恒false；没有实际条件均匀票、decoder或端到端MAC认证，也不声称全模态训练完成。当前冻结源无需因本审阅改写，实际成功/失败仍待Root按固定请求执行。
