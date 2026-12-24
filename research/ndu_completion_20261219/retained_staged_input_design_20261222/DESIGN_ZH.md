# 原 staged trace 缺失：备份核对与最小替代研究设计

## 当前事实

Root 实际只读 H 1a2a7c878c5-d253-1b687 完整 exit1，首错是原 staged science/7103/k4/TRACE_000.jsonl.gz 不存在。其旧身份是5334237 B / 1288b884d094e9eee0388ece71616e38450ae8fda19307f778f08f7c609fdcd5。Root完整名称检查报告575 entries、272 NPZ、0数值行TRACE、无tar/zip。此失败保持，不改为成功。

本次仅列已知目录和读取已存在公开清单。原 staged runtime/source、旧 strict runtime、Root publication 顶层均未定位到可证明的 staged 全档备份。已存在的669748600 B FULL_SCIENCE.tar.xz属于早先六失败 H17724，其264成员清单与本次304份行TRACE按完整bytes/SHA交叉查找，无匹配。没有解压或重读该大档，也没有声称全设备/云端不存在其它备份。精确范围与限制在 READONLY_SCOPE.json。

Root已读到的原 TRIAL_RESULT 与历史 H0、保存父检查均继续作为原记录保留。现在无法再全字节重核缺失的304文件；“当时实际通过”与“今天能否逐件重读”分开报告。

## 不改变当前实验的门

已冻结 baseline复用 candidate_v1 的历史306文件门保持。不得伪造缺失gzip、从SUMMARY补写TRACE、复制另一运行同名文件、改旧manifest、删掉未能比较的负行或把robust H1翻转。115有限资格可以独立运行，但其通过不使缺件科学比较具备条件。

下述若获Root后续批准，是新命名的新保存值诊断，明确不是旧 trace恢复，也不是当前完整历史等价门已经闭合。没有新owner。

## 仍可能从保存NPZ核验的量

先完整核所有实际文件对原manifest的字节长度/SHA与普通文件身份，固定16个trial原顺序、每个512行，逐卷32行、输入ID和两个角色不变。只要有缺件或身份不符，诊断应停止/未完成，不换数据。当前272个NPZ仅有旧清单身份与Root存在性观察；本稿没有解码或重新哈希这些数组。

| 新诊断可核验项 | 必需原件与精确计算 | 不可扩大为 |
|---|---|---|
| 每端完整整数q+律 | 256个ARRAYS的6族counts、掩码、Q=2^52；固定叶语义；从计数构成320个共同分母Q^4的整数权重，并与保存四limb字一致 | 原141次编译调用/时序的重新实证 |
| 每行及全512均值 | 保存quality/reward/correct/pixel_error的finite F64字按Fraction精确读取；整数权重求和；leaf_macs同样精确求和 | 再次运行模型或再次生成这些F64评分 |
| 逐输入负项与均值cheap三门 | 完整8192 pair的新精确差分；与仍完整的SUMMARY/RESULT中的mean与negative_rows名单比较 | 找回原逐行TRACE全部字段 |
| 路径MAC及差值恒等式 | counts、完整320叶注册MAC；实际两端固定上游counts后再用I→IT简式，且与全律均值差独立相等 | GPU/延迟/物理整轮评价成本 |
| 旧父校验留下的逐行绑定 | 若原PARENT_ARRAY_CHECKS.jsonl.gz完整匹配2621412 B / d80eafc0901ed90bbd88b7abedb31300f755317d139336c22253a205c736bf36，可逐行比MAC差、reward-key并集、reward与joint-count payload SHA | 该父文件未保存的Dense输入输出/调用耗时 |
| 候选实际步与来源 | 16个CANDIDATE_BIAS、原PROPOSAL/S2字证、原baseline及MODEL_ROLES完整身份；比较真实保存字偏移和固定预测内积 | 新梯度、重新LP、原执行写回/恢复动作被重新观察 |
| 有限NDU/Armijo数值 | 另行批准后，用原reward字与整数律重新执行固定interval_math及原rounding grouping，再与保留root/mean-conditional区间比较 | 原CE_TRACE数值/时间字段原字节已恢复 |

各行均为“可按上述条件形成的新证据”，本稿未实际计算。原SUMMARY保存了每种负项的完整input_index/identifier列表，不只有总数；应利用它逐项比较，不能仅比均值。

## 最小实施顺序

第一段只做字节准入、NPY格式与有限性、整数律/精确均值/负项对照，不需要Torch/NumPy模型、反向、LP或exp/log。可复用已有 bounded_npz、staged_payload_saved、hard_mac_actual 的保存值接口，使用core r2消费前预约和完整actual-byte记录；不调用原main或原模型入口。

最小每卷选取26个NPY成员：input_index/ids共2；两角色6族counts共12；reward/leaf_macs共4；quality/correct/pixel_error共6；joint numerator四limb共2。ZIP完整成员集合、重复/尾随数据、dtype/shape、finite F64、各counts总量与masked动作均照原门。保存NPZ格式完整身份和各选中payload身份，首末再次核原文件。RETAINED_NPZ_PLAN.json给出原272件完整pin与固定trial顺序。

第二段只有在第一段完整通过、Root明确批准后，才允许新的有界区间数值诊断。使用同一gamma=5、每行fresh pair cache、baseline→candidate顺序、原逐行向外moment累加再over(512)的图；root CE不得替换为平均conditional CE。仅原3个CE-evaluated trial走该段；原13个cheap拒绝的CE/Armijo维持not_evaluated/None。所有新exp/区间/Fraction/读写/CPU费用另记，不写成历史成本。

这段可用同一保存字重新得到“当前计算的区间”，并核保留SUMMARY的根区间与三选点；仍不能产生原CE_TRACE的原wall/cpu/执行时间线或gzip身份。有限8步、固定三选点、原五门不改，不能按新诊断挑选/调阈值。新外部分布负结果也不能用于更换本诊断候选。

## 无法由NPZ恢复的执行证据

原304份TRACE/CE_TRACE的压缩字节、逐调用wall/cpu、原Dense调用输入输出SHA与调用次序、observer过程、每个compiler调用及部分失败前缀、逐行实时checkpoint、当时RNG/可变对象状态观察，不能从最终数组反推出。全量父RESULT和H0中的保存统计仍可引用为历史记录，但不是新逐调用独立复核。

这同样限制baseline复用的强等价结论：NPZ数值对照可以支持同保存值/同判定，不足独立证明原运行所有可观察写效应被保留，不能把预测的forward数量称为新实际观察。若以后创建独立的新比较实验，必须明确其较窄证据范围，单列新forward账本和状态不变量；它不得被记为缺件的原完整历史对照已通过。

本稿0数组解码/代数重折叠/exp-log/模型/梯度/LP/Git/云执行。当前combined冻结不变。
