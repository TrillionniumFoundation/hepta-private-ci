# a968 的 NDU 与 Cell 增量复核

固定 cut：a9685740129f2033fb1d9d8764977e6da1605fc0。本根线程新增模型、训练、oracle、Rust/HIA 和 provider 调用均为零。全树身份范围另见 SUMMARY；这里是有明确来源的语义与既存记录审查。

## 1. 已有执行与新目标采用

完整读 CONTROL_ARCHITECTURE_V2_ZH.md、Cell 当前报告、projection_signal_review 理论及五份 NDU 状态 README。另完整读取 TV24 原 REFERENCE_SUMMARY、TERMINAL_GATE、SUPERVISION、ROOT_ACTUAL_ACCEPTANCE；two-moment/TV104 的原 TERMINAL 和 unittest.stderr。

原 TV24 有24个候选公开调用，10返回/14拒绝；10独立参考、2501 active-set groups、45 vertex batches、510 moves。REFERENCE_SUMMARY 的10 records及 ledger 和接受记录相符。原外层terminal passed=true、elapsed 3.285365115s；supervisor 科学2.145972927s、exit0、完整进程树回收。这里实际做的是读原JSON、日志与范围核对，没有重跑740项旧reader、1040项旧transport或科学。

两组ordinary stderr各列8个命名方法且OK；原TERMINAL保留同一名单、0重试、0动态调用插桩、没有host physical cost。51/21 API位置和4/266原语是静态计划，不提升为运行计量。旧archive_pending标签保留，当前交付由后续接受记录解释。

有限CDF、TV成员检查和两矩界是控制问题的部件，没有完成耦合非线性NDU全局极值、自然概率校准或新模型效用。联合DAG8个拟方法、inner-gap22个拟公开调用以及新FourModal只读family接口仍为源码状态。

## 2. 真实连接与缺口

普通Cell仍按合法activation选一个候选并给one-hot PPM；ndu_snapshot_digest是绑定字段，不是M20调用。research_joint_portfolio是研究用途、entropic目标且不安装到普通Agentd；不能重标为P256隐式NDU。

仓内已经有FourRegistry、真实四模态adapters、JointForward和JointOwner。旧功能组、H36和TAIL有各自不同的实际动作/预算/完成条件。应复用原setup、报价、reserve、pending、complete_batch、restore和outbox。新目标还缺同条件配对report/标签、完整续行估值和费用producer；旧H36 binary64最优续行区间不能冒称新P256固定策略值。

只读family接口的gap针对已列出的固定续行策略族，global_policy_gap保持None。首步动作齐全不代表后继策略齐全；外部输入区间和scope字节不单独证明实际自然过程。

## 3. 模型与时间单位

三种NDU时间合同是方差率缩放、不缩放方差、随机实际持续时间的决策时刻目标，各自生成元/风险率与费用分开。固定count精度不支持无限细分而误差自动消失。

仿射CTMC资源时钟的逐价值Hamiltonian可在完整多面体顶点取最大，但固定整槽exp(dQ)不保持对资源动作的仿射性。三状态两段跳转例说明内部整槽动作可能有严格优势。最终输出组合的二次协方差目标又是另一对象，不能借连续反馈结论删除已有动作。

foundation支路StructuredStem输入是四维数值坐标，网格密度增加不增加语义知识；同名HCSN各支路的状态、reset、runtime与目标不同。名称与参数数量不能作为通用模型证据。

## 4. Cell投影与组织结构

TemporalTraceV2在相同模型、tau、实际dt、输入坐标、完整Q61条件下，逐坐标更新与投影交换。公开Q24不是完整checkpoint；低位见证说明降到Q24再升回去会改变后续状态。

子均值直接平均可能失真；维数加权后仍可差一个Q24 LSB或1ppm。活动数可由完整activation重算，非零prediction误差和需要原representation。原稿给出两个世界全部child signal相同而父error不同的反例。

原五组BigInt参考14/14，0 Rust/HIA/owner。它没有诊断主线已使用错误聚合，也没有新生产aggregator资格。完整cohort、ordered projection、epoch/genesis、原receipt配对、logical round与全局输入仍由原owner提供。

## 5. 范围

NDU_CELL_READ_SCOPE.json列出本根线程16个完整读取对象。HCSN任意先验/额度/效用的29件独审另存MAIN_A968_HCSN_AUDIT_ZH.md和READ_SCOPE.json。根完整读了子报告，未冒称逐字重读其全部526KB结果和实现。

本增量是状态口径、真实调用点与数学合同复核，不覆盖原UNKNOWN，不重复执行已有科学，不授予新的生产或采用资格。
