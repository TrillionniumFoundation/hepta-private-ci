# Active Cell V1：固定真实编辑、显式采用、新租约与冷重开消费资格协议

状态：SOURCE_ONLY，完整候选待根审查；截至冻结没有导入候选、调用 Stem 或求解器。本文不把此前 Native Event 的实际资格重复计入本轮。

## 1. 固定来源与适用范围

持久工作根为 /workspace/scratch/a05362eb1284/active_cell_persistent_v1。上游 profile 基准为 b4f42878a20de6822085c27014262e7e42d4ca0b；新增 active_cell.py 不在该 commit，回执另绑定完整 source_sha256。该字段表示进程内读取的来源，不是机器执行测量。

原 Owner、Stem、memory 求解器、NativeEventOwner 及其运行闭包均保持原字节。SOURCE_BINDING_V1.json 全量复核原 Native Event plan 的 33 个输入，以及当前运行目录内 15 个原来源文件。新增消费者仅以独立类型 ActiveCellLease、ActiveCellConsumption 和子类 ActiveCellOwner 形成显式入口；原接口行为不变。没有把历史 2×28 二分类字段强转为 Stem 的 28×71 参数。

本轮重用 Library 中原实际 NumPy fixture、BASE_OWNER.sqlite 和原 HIA NPZ。没有重新生成权重、随机种子或 fixture。原 HIA NPZ 的 runtime 不兼容事实保留；本轮检查其原 loads 拒绝，不执行 HIA。原库与原 NPZ 不改写。实验中只写新隔离数据库和完整原件。

## 2. 固定三个真实求解调用

全部调用原 Stem.edit("PRED", ...)，内部调用原 preserved_readout_proposal，无 stub、monkeypatch 或替换算法。71 维设计仅最后 bias 坐标为 1，PRED 对应原 readout 的 8:12 行，原四个 bias 均为 F32 正零。

| 场景 | target 第一分量 | 保护矩阵 | max_norm |
|---|---:|---|---:|
| 正例 | 1/16 | I71 的前 70 行 | 1/8 |
| F32 非有限拒绝 | 2^129 | 0×71 | 2^130 |
| F32 实际 norm 拒绝 | 1 + 3·2^-25 | 0×71 | 1 + 7·2^-26 |

正例必须只把 readout[8,70] 改为 F32 1/16，保持全部其他参数字节、core、runtime、contract 和 backend。候选 parent 必须是 model0，identity 必须变为 model1。

两负例必须先由真实 F64 求解器正常返回，再命中原 Stem.edit 新增的 F32 检查。函数入口 profile 和即时返回证据记录完整矩阵、选项、F64 proposal 与 metrics。任何参数检查、LAPACK、F64 范数或保留约束的早拒绝均不算两项成功。

第一负例的实际 proposal 必须有限，F64 norm 在原预算内，bias 超过 F32 溢出阈值。第二负例的实际 F64 proposal 必须先通过原预算，物化 F32 后独立计算的 norm 必须超过同一预算；预算保持 Python F64，不预先转成 F32。验算使用实际返回值，不把目标值代替 LAPACK 输出。任何实际不同结果原样保留，禁止换参数或放宽门重跑。

## 3. 显式软件评价器与原 adopt

两项预先固定的软件 probe 均从原 initial State 开始：
1. numeric32 全零，elapsed=0；
2. x[0]=-1、x[5]=1/4，其余零，elapsed=1/4。

父模型与候选各执行两次，共四次 Stem 正常返回。两对 full State 和 features 必须逐字一致，除第一 PRED 外 27 个输出必须逐字一致。

两个 evaluator 使用同一四份已实际记录的输出，不额外 forward。拒绝 oracle 的目标等于父模型实际第一 PRED；正例 oracle 的目标等于父模型该分数加 1/16。old_loss、new_loss 和 retained_error 从原输出计算，交给原 Owner.adopt 的既有门。independent_cases=2 指两项作者定义的软件 probe，不表示 IID、自然任务或未见 heldout 收益。评价器信任边界不变；这证明生命周期接线，不证明自然任务质量改善。

原 adopt 共四次入口：陈旧 epoch 在 evaluator 前拒绝；不改善 oracle 在一次 callback 后拒绝；正例由第二次 callback 成功采用；随后旧 parent 与当前 head 不匹配，在 evaluator 前拒绝。必须只有两次 evaluator callback。显式四次软件采用尝试不是自主采用策略。

## 4. 原租约、新租约和下一事件

第一阶段先以 fixture-lease 执行原 native prefix：x[0]=1、x[1]=1/4、x[2]=-1/2，其余零，elapsed=1/2，sequence=0。这是一次真实 Stem 返回。

成功采用后 cell epoch=1、active model1；旧 fixture-lease 仍为 epoch0/model0/cursor1。open_active 必须对 expected_epoch 与 expected_model 做事务内 CAS；错误 epoch 和错误 model 分别拒绝且数据库不变。

成功新租约 active-follow 显式使用 epoch1/model1，parent_session=fixture-lease、start_cursor=1，复制完整相同 core/contract 的 State。消费者保存不可变 lease 原文、source binding、初始状态 hash 和模型 payload hash。不会把活动 head 后续改变隐式投射到旧 lease。

第一阶段完整关闭 DB 后，第二阶段由新的独立子进程复制已提交数据库并冷重开，Owner cache 初始必须为空。restore_lease 只读恢复相同 canonical bytes，不重新选择更晚 head。该过程是正常关闭后的冷重开，不是崩溃恢复。

第二阶段唯一新事件为 x[3]=1/8、其他零、elapsed=0、sequence=1：
- active-follow 通过 consume_first 实际使用 model1/epoch1；
- fixture-lease 通过原 native step_event 实际使用 model0/epoch0。
共两次 Stem 正常返回。二者 before/after full State 与 features 完全相同，27 个保留输出逐位一致；第一 PRED 的实际差应与 1/16 的独立有限精度界相符。

随后显式 rollback 使 active head 成为 model0/epoch2。原新租约的重复首次事件仍返回原 model1 receipt 原文，0 新 Stem；撤销 model1 后原重复事件必须拒绝；关闭旧 session 后旧重复事件必须拒绝。恶意修改 lease 的 model 字段在任何 Stem 调用前拒绝。全部拒绝前后精确逻辑数据库一致。

只资格 continued 模式。initial 模式、新 core 重放、多线程竞争、跨进程并发 CAS、进程崩溃、整库回滚防护不在本轮动态资格范围。

## 5. 固定运行数量与证据

第一阶段 12 个 case、5 次 Stem 正常返回、3 次真实求解正常返回；第二阶段 6 个 case、2 次 Stem 正常返回、0 求解。合计 18 case、7 次 Stem、3 次求解。0 新轨迹采样、0 模型训练、0 LP、0 历史 observer/readout、0 外部工具动作、0 Cargo。

完整保存两个数据库、model1 NPZ、lease 原文、3 个 native receipt、每次 call/return 的即时 JSONL 与终态 JSON、原父终态、stdout/stderr、全部 case 和输入前后 guard。不得仅保存 PASS 摘要。

独立 verifier 只导入标准库和本包独立 codec/model/lifecycle 读件器，不导入 candidate、Owner、Stem、NumPy、SciPy 或求解器。它从原来源字节和 NPZ 重建 runtime/core/model identity、21 数组保全与一项 readout delta，重建每条 receipt、全部 SQLite 行与 lineage、每项拒绝和精确输出闭集。

71 项 readout 独立 Fraction 误差界为 gamma143·sum|w_i f_i|+288·2^-1074；原 15 项 theta 投影使用 2·gamma33·(sum|terms|+1/2)+72·2^-1074。gamma_k=k/(2^53-k)。新旧实际 PRED 差的偏差不超过两条原 dot 绝对误差界之和。没有经验 epsilon 调参。其他 hidden/core forward 不以独立第二份完整实现重算；实际来源 profile、状态和有限 readout 证据共同界定本轮软件调用资格。

## 6. 唯一有界执行合同

运行顺序固定为 edit_adopt_lease → consume_after_reopen → verify。每阶段原唯一目录必须不存在；每阶段父进程 exit0/full、子进程 reaped、owned group 空、输入前后全 pin 一致、数值 RESULTS.success=true 后才可进入下一阶段。失败或 unknown 保留原身份，仅回收/读件，不换目录重派。

沿用已实际 Native Event wrapper 的五个 helper AST：pin、retain、limits、group_empty、stop_group。每子进程 60 秒 wall，CPU soft/hard 40/45 秒，AS 1 GiB，单 CPU affinity，BLAS 1 线程，nice15，文件单项 16 MiB，256 descriptors，core0，启动前本文件系统至少 32 MiB 可用。保留完整终态与回收证据，不声称全端到端硬 wall 上限或 cgroup 聚合内存限制。

资源优先复用当前已固定的本地数值环境，不申请 Colab/Kaggle GPU：本轮是短小的 CPU/SQLite 软件互操作资格，无新训练且没有 GPU 可受益的任务。任何实际后检查失败均保留，不改脚本或门重跑。

## 7. 结论边界

本轮若通过，只闭合固定 NumPy 软件 profile 的非空 readout 编辑、真实采用/CAS、新租约与冷重开下一事件消费这一局部接口。不会据此关闭普通自然任务收益、在线历史特征研究、HIA、去中心化训练、PoN 共识、分布式存储/可用性、生产吞吐量或端到端智能进化 blocker。

完整实际将存 Library；原 fixture 与来源已存 Library。持久工作目录减少重连丢失风险，也不能替代持久归档和完整内容身份。
