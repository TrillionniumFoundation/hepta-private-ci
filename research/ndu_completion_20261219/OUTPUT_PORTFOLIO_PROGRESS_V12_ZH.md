# Hepta NDU 联合输出控制：V12 实际双 bias 事务与保存端点诊断

**本轮已实际完成并发表 HIA 96 字真实模型副本的更新、提交和完整恢复，以及三个固定接受点的 1536 对保存 NPZ 诊断。新的 mixed96 真实端点评价已启动，当前仍在运行。** 完整原件、负项、实际成本和独立审阅随成果推送。

本页接续 [V11](OUTPUT_PORTFOLIO_PROGRESS_V11_ZH.md) 与 [全仓审计](OUTPUT_PORTFOLIO_AUDIT_ZH.md)。用户日期为 2026-12-22，America/New_York；主机时钟不替代此日期。研究分支 research/ndu-completion-control-20261219-ec2b，PR #8660 open、未合并。状态以本页发表时已实际读取的结果为准。

## 1. 对原目标的结论与当前实现位置

encoder 初始化联合生成状态，反馈控制选择模态、精修、计算分配、继续和停止，递归 NDU 评价整个联合输出轨迹：这条建模路线成立。Merton 方法提供状态、控制、资源约束、终端条件与动态规划结构；实际生成还需要模态间依赖和完成义务。有限菜单上的 Bellman 最优性与共享参数网络训练的全局最优分别需要证明。

本轮把保存候选接到完整模型副本的真实 HIA 事务，并独立核验保存端点的整数概率律、全部叶指标和实际成本。目标继续遵循 [根聚合合同](ROOT_AGGREGATION_CONTRACT_ZH.md)、[训练目标参数推导](TRAINING_OBJECTIVE_PARAMETERS_ZH.md) 和 [效用单位合同](UTILITY_UNIT_CONTRACT_ZH.md)：固定风险偏好，物理平均预算乘子置于风险效用外，参数相关生成律保留 score 项。本轮 eta=5 和候选选择不变。

## 2. 保存 NPZ：1536 对实际诊断完成

H 1a2a7ff7adb-d253-1c076，request digest b4c62c5fcdc2aaaa7e5e42487f98fce398ecfc5e72a01e12fb9c2505e4a6346e。实际 exit0，complete、durable、terminal publication confirmed 为真，stdout 502 B / stderr 0 B，双 EOF。revision02 源码提交 662bf329bd772d2b5edd21086f41e893d9269827；它补齐 /proc/self/maps 的有限分块读取与完整 EOF，未执行旧 v1。

| 项目 | 实际结果 |
| --- | --- |
| 固定对象 | 7103/k4、8207/k5、9301/k4，各512输入 |
| 保存端点对 / payload | 1536 / 3072 |
| 数组来源 | 48端点卷、3候选bias NPZ；1251选定NPY |
| Fraction attempted / returned | 11850369 / 11850369，最大位长277 |
| 叶概率乘积 / MAC乘积 | 1443840 / 983040 |
| 原SUMMARY对照 | 均值、精确差值、整数MAC、负项数量与索引全部相等 |
| 新模型、AD、LP、exp、log、CE | 全为0 |
| 原件 | 12件、10945126 B，Root全文/全字节读取核SHA |
| 脚本账本到stdout构造 | wall 14.419601300 s；CPU 13.559675186 s |

最后一行是脚本账本窗口，不作为整个外层 H 的时长。

### 均值通过时的逐输入负项

| seed / k | quality下降 | pixel上升 | MAC上升 | correctness下降 | reward下降 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 7103 / 4 | 369 | 244 | 78 | 402 | 368 |
| 8207 / 5 | 412 | 267 | 42 | 448 | 412 |
| 9301 / 4 | 384 | 270 | 78 | 411 | 384 |

分母均为512。三组平均quality非减、pixel非增、路径MAC非增均通过；上表完整保留收益分布中的负项。固定分布扰动下能否仍通过，由后续新计算决定。

[全部诊断原件](staged_saved_npz_diagnostic_20261222/zero_exp_actual_v2/) 已发表至 ec5c45ba9b74f35e6c9fbdaebb960ce7e287ec74。三份512行JSONL各拆成四段原始128行字节，以保持每次提交少于500文本变更行；ORIGINALS.json与reassemble_originals.py可按完整SHA还原原12件。没有重新序列化原JSON。

新root CE、Armijo及五门在本诊断中仍为null。旧CE仅作历史字段；原gzip TRACE、observer、Dense调用和时序没有重建，历史资料缺失单独保留。

## 3. 新 CE 与固定输入分布扰动

后继固定同三候选、同512输入、gamma=5、原160-bit外向区间与求值顺序。每pair使用新缓存，所有新exp/log计费；原图每pair四次CE，包括两端actual_moment内部CE检查，共6150次CE/log，含六次根计算。

最小统计保留每个输入的两端moment区间与exact cheap差值，用于 [epsilon=1/512鲁棒根合同](finite_context_robust_root_20261222/contract_revision_02/ROBUST_ROOT_CONTRACT_ZH.md)。集合为(511/512)u+(1/512)Delta，u是512输入均匀分布；cheap最坏值为有限支持函数，根moment比率外向上界通过全部顶点核验。比率上界严格小于1时给出严格正根收益下界，后处理只需新的有理运算。

此时CE薄后继30件/202791 B源码已冻结，独立审阅正在进行，尚未派发。固定支持上的鲁棒结果与跨域保留集评价分别记录。

## 4. HIA mixed96：真实事务与独审完成

H 1a2a80f7a9b-d253-1c3ca，digest b39f325ab51cbb446db5582fc98fadd4114f97f357ac3a43be0b3d06080c1a5e。实际exit0、三终态为真，223 B stdout / 164 B stderr完整双EOF。stderr为run_model_copy.py:147的SyntaxWarning，原字节及SHA保留。

样本固定7103/k0，在本次端点收益出现前选定。完整模型119864 B、21角色；选区顺序为旧64字[75672,76184)，随后新32字[52376,52632)。实际变化[64,4]；新块28个同值槽仍在两个方向真实调用计费。

| 阶段 | generation / epoch | 活跃模型 | 完成字调用 |
| --- | --- | --- | ---: |
| Stage | 0 / 1 | 原完整模型 | 96 |
| Commit | 1 / 2 | 完整候选 | 96 |
| Restore | 2 / 3 | 原完整模型 | 192 |

最终模型逐字恢复，pending_stage、candidate_artifact、reservation均null，同一lease正常释放。原/恢复模型SHA为116d4a470398ca3fe540b04e837f7ca1aa7d4a4d4f61c955bcc0424e8e85aaf8，完整候选SHA为005708692ad0c941a294bc2870bb3ba022e1a524ffb9b01bc24b67d0192bd656；其他19角色的119096 B逐字不变。

[实际独审](hia_mixed96_model_snapshot_20261222/actual_independent_v1/) 核到192个独立Native PID、192个不同process-output receipt与192条ledger。96 forward+96 inverse的原整数参数、交换、返回和流逐项相等；完成重放没有额外Native，stale/conflict按原规则拒绝。384个流引用及对应回执去重为385件/470401 B，独审已全文读取核SHA。

| 成本窗口 | 实际值 |
| --- | ---: |
| 192字调用Native measured time | 1639797 ns |
| 两次准入Native measured time | 14567 ns |
| 合计194次Native measured time | 1654364 ns |
| 192次host call wall加总 | 37.081735495 s |
| 事务预留至末次transition | 40.089733504 s |
| owned child receipt窗口 | 44.709164921 s |
| 外层到RESULT收尾窗口 | 46.609020446 s |

这些窗口有重叠，不能相加。Native measured time保留原ctypes/FFI口径；192项actual_native_cpu_ns仍为null。两次build、四个linker命令、五个SMT query、两次reference与两次准入Native另有实际记录。

本结果闭合固定双bias隔离模型副本的u64 apply/commit/restore。模型forward和注册Linear MAC均为0。后续正检查F64算术和有界数组能否直接接入前向；内核纳秒不能替代完整训练费用比较。

[全部564原件](hia_mixed96_model_snapshot_20261222/actual_v1/) 共10432776 B；archive各原件和解压成员完整核SHA，Root完整读取1984031 B ZIP并核SHA，普通ref完整base64/blob回读相等。归档提交d2ef9ba42c8b0b09a266db5b100a51237c40c1bc。

## 5. Mixed96真实端点：已进入科学运行

| 阶段 | 实际H | 结果 |
| --- | --- | --- |
| 装配 | 1a2a809f073-d253-1c2b3 | exit0；209文件，682次读取 |
| 运行时冻结 | 1a2a80abf9c-d253-1c2da | exit0；211文件，7095493 B |
| prelaunch | 1a2a8155653-d253-1c4f5 | exit0；483822 B完整RESULT，身份首末相等 |
| 科学 | 1a2a8170478-d253-1c559 | 已派发，最后读取状态running |

科学digest为a66903accdc23bfb5f67c4a9b4bbb28b69948c5a36cd672025025f09472755cc。三个STEP600模型、512输入、24保存候选、rho=r=1/16、k=0..7，保持k-major和每seed首个五门通过即停止；原root CE、quality、pixel、完整96维p/4 Armijo及实际MAC门不变。

211件已在同一普通ref ff8b66ecfb2efbbcbe3e91b4627dff0f20b9b052全文核大小/SHA/blob。73件复用baseline映射，33件旧efficiency，103件已发表E96，2件新metadata；GitHub connector回执使用实际接口字段。[冻结与映射](e96_reference_projection_20261222/endpoint_freeze_actual_v1/) · [实际prelaunch](e96_reference_projection_20261222/endpoint_prelaunch_actual_v1/)

装配读取预约25210082 B、实际返回23118182 B、写入7147196 B。768读/32 MiB预约/8 MiB写帽成立；科学仍H3000 s、CPU200%、2 GiB、4 GiB输出，候选空间与科学预算未扩大。115项资格只覆盖66个逐字复用Python，25个新改目标不继承；20边界、24字值和真实科学分别绑定。

## 6. 剩余具体环节与仓库状态

| 环节 | 下一项实际出口 |
| --- | --- |
| 96维真实收益 | 当前科学任务的五门、全部负项、恢复、成本与父子终态 |
| 分布鲁棒性 | 固定三点的新interval CE与epsilon=1/512后处理 |
| HIA真实前向 | F64 add/mul、有界数组及完整模型布局的可执行接口 |
| 泛化 | 原USPS三候选全拒绝保留；新确认使用未曝光数据 |
| 全模态 | 语音/视频encoder、codec、同步、联合评价及完成义务接入 |
| 一般NDU与训练 | 递归效用近似器、共享参数训练及同任务总费用比较 |
| 历史复核 | staged TRACE当前缺失；新诊断保留自己的来源与费用 |
| 云资源 | 原Colab/Kaggle未知效果保持身份；有限工作在绑定ROG继续 |

原USPS三组root CE上端为负、quality/pixel变差继续保留。已曝光USPS未用于本轮重新选择rho或候选。当前明确工程与核验环节已闭合，完整全模态训练、一般全局最优和训练成本优势仍需要对应结果。

本轮再次直接读取main为c85ff8b89a7111f5deb37e0c42434ab78dac2026，与V11相同。隐私撤回文件不恢复，Final Native V3保持ca4bf923d0be4ce3679f4a067134b1d0a81513c3；pocket4训练不变。原Colab UNKNOWN与Kaggle OAuth未重放、换key/账号或取消。

每个本任务文本提交实际变更少于500行，均完成普通ref全文/blob回读。未创建小时续研任务；推导、实现、实际结果和独审继续随完成随推。
