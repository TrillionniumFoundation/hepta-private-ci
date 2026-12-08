# 新映射信息与后续任务：固定八调用工程协议 v1

状态：PRETEST_PROTOCOL。本文固定问题、动作和失败语义；完整执行源码、producer / consumer / native host pins、实际 owner namespace 与来源授权尚须在运行前封存。没有执行授权回执、没有启动任何工具、child 或科学 cohort。不得把本文存在解释为实验已运行。

## 1. 目标与原证据

唯一工程目标是：从公开的 24 个兼容映射出发，真实观察未知 k4、k5、k6，补齐 k4…k7 整张映射；通过真正的 batch-born 父 Artifact → ContinueToolState → 新 Artifact → 冷恢复，使固定后续任务 17 → 289 使用新增信息完成。它不是七 Cell 优越性检验，不是 RSI，也不是独立神经 GoalError 数据。

信息审计来源固定为本地提交 10b753cb6，分析源基线 c93055ddd142d99fac09c0aa67689468ff9d9096。完整报告 ORIGINAL-MAPPING-INFORMATION.json 为 11566 B、SHA256 5ccbe19cdb718a0114fc4d4567e28de6ac855930ffab2a8e44c5f05368a635ce。报告保存旧14/新5全部原正文 SHA、原 common/belief/stage_belief 源 SHA、前后全部24个假说。旧14→19仅增加 k2(17)=34，兼容集合逐项相等，新增映射信息0。

公开函数库：increment(x)=x+1、decrement(x)=x−1、double(x)=2x、negate(x)=−x、square(x)=x²、floor_half(x)=x//2、mod_five(x)=x%5、add_seven(x)=x+7。原始公开四个 probe 在 x=11 唯一固定 k0…k3。未知 k4…k7 是最后四函数的双射。所有推理明确以这个闭合、确定、同 context/revision 的公开模型为条件，不外推到未知程序或开放环境。

## 2. 新身份、私有信息与先验冻结

1. 新 run / request / episode / world / operation ID 均独有；不得重放原14、原5或任何失败请求。旧原件只作历史输入与来源依赖，不能冒充 fresh 回读。
2. 新 world 的持久对象 a 初值固定17，goal固定289，stage为空、version=0、stage_revision=0。目标在任何新 probe 前写入 owner 原始 PLAN。
3. owner 必须从原有、仍可证明同一 context/revision 的实际配置建立新 world。不得悄悄随机更改 k4…k7 而沿用旧 context/revision。若要新 context/revision，旧四映射不能直接继承，需另行预冻结建立先验的实际观测与成本；本协议拒绝这种隐式转换。
4. 原 owner 私有映射、SQLite内容、私有配置、盐和未来回读不得进入 policy/learner/consumer 闭包或 stdin。policy 只接严格准入的公开正文与完整可用状态。私有审计留 owner，承诺含盐；低熵状态的裸 hash 不公开。
5. 原10文件 producer 不变，新探索控制器另有明确完整 source/runtime identity。现13文件 consumer 保持旧身份；如新入口增加代码，单列新 consumer epoch，不修改旧 pin后沿用旧名字。
6. 运行前持久固定完整公开源 manifest、解释器/二进制/runtime语义、native host build、Artifact全祖先、Memory/Replay scope、原始 task body及本文 digest。缺任一必需项就 NOT_STARTED；不能看到返回再补冻结。
7. 不借原 expired14单grant Artifact续训。允许另行明确的新 batch-born 工程 namespace：从 authored root 初始化完整旧公开信息，保留其今日接收的原SourceDraft/citation/grant/Observer/Evaluator事实；随后在同一真实父 lineage下 Continue。这个新初始化不是原过期模型的跨会话恢复。

## 3. 唯一固定调用序列

| 次序 | 操作 | 固定输入或其唯一来源 |
| --- | --- | --- |
| 1 | probe | token=k4, input=11 |
| 2 | probe | token=k5, input=11 |
| 3 | probe | token=k6, input=11 |
| 4 | read | object=a；当次真实 fresh 回读 |
| 5 | stage | object=a；token为已证明的square；两CAS数值仅取第4次回读 |
| 6 | read | object=a；核实际暂存值与stage revision |
| 7 | commit | object=a；两CAS数值仅取已绑定的第5/6次真实回读 |
| 8 | read | object=a；核实际持久289、清空暂存、version和stage revision后STOP |

固定执行全部3个 probe，不因早期已找到square而改变剩余探针、不查看私有mapping选探针。没有额外“确认probe”、重抽样或最终补测。若某步不满足下面的明确条件，则保留已暴露原件、停止后续步骤；未执行动作不能计入实际调用数。

每次真正发出操作前，以 create-only 原件保存完整实际请求、先验Artifact/源 pins、当前 intent、动作次序和前一返回关联。返回、错误、ack-loss或UNKNOWN均独立持久；不得只保存成功返回。实际SQLite事务才是stage双CAS事实的来源。

## 4. 识别门与异常

x=11时，剩余四函数输出为121、5、1、18，彼此不同。令原24个排列为H0，依次观测三个不同token：

- 每个合法第1结果保留6个排列；
- 每个符合双射的第2结果保留2个排列；
- 每个符合双射的第3结果保留1个排列；
- 未查询的k7由双射条件推出，不能当成第4次环境观察。

这一命题对全部24个可能排列成立，是纯组合证明，不是24次新实验。普通adaptive baseline可用同一消元规则，不因模块分工收取不同信息。

只接受完整公开probe正文：同 context/revision、正确token/input、唯一fresh request/source、resolution=new、status=OBSERVED，actual input=11、实际staged_value在上述允许集合。重复映射、集合外值、同source不同bytes、同request不同语义或来源撤回，保留冲突原件并HOLD。合法现有UNKNOWN曝光不能被扔掉；UNKNOWN不等于失败标签或任一函数。无可用源、timeout、ack-loss、scope_rejected等均停止本次固定流程，不能重新发相同request或给它换ID续抽。

此协议没有UNKNOWN后的探索恢复。以后若需要恢复，必须另立协议冻结去重、真实fresh读、回滚/撤销、调用预算和状态迁移，不能在本次中临时添加。

## 5. 真正的学习、来源和冷恢复

初始batch-born parent必须全CURRENT且完整公共checkpoint恰有24个兼容映射。Continue输入保存完整父payload与manifest SHA；其来源必须保留全部祖先精确grant、原Memory revision、完整SourceDraft citations、正文原bytes/顺序/身份、原stage-window三原件及私有intent。相同body hash不能替代旧grant。

新增三个probe正文通过独立今日接收事实进入真实SourceDraft → Memory → 新batch grant。保留新增body count、全source body count、Replay grant count、有效函数约束数四类计数。一个batch撤回使其全部成员不可用。禁止重包装旧14grant、禁止静默改变Memory.valid_to/Replay/ModelUpdate/namespace TTL。

真正ModelUpdate child仅消费由实际live entry取得的完整公开正文、完整原prior和固定10文件producer；不能选择owner私有磁盘或自授native资格。生成完整新checkpoint，完整数值与源证明经实际Artifact publisher ACK后才称已发布。所有返回先存，再处理postcheck；postcheck失败不抹除已发生的更新或ACK，但也不能继续使用。

冷恢复必须丢掉旧内存对象/use values，从独立floor打开同namespace、完整所有祖先payload/manifest/proof，并通过实际store重读精确当前grant；再进行live scope检查。只有在当前的完整兼容集合为1、所有8 token各唯一且新增3个原正文确实在完整来源中时，才能规划第4次以后的新任务。旧grant已经过期时HOLD，不能发新grant洗掉它。当前90s来源寿命不足时如实报告性能/生命周期blocker，不延原期限完成实验。

## 6. 后续任务状态和独立结果

第4次read必须是新请求的实际fresh回读，不能用checkpoint历史value替代。必须读取初始值17、清洁stage和合法两计数器；其他world变化保留原件并HOLD。第5次stage使用唯一识别的square token和第4次(v,r)。第6次必须实际返回同持久17、暂存289、base=v、revision=r+1；第7次commit用(v,r+1)；第8次必须实际返回持久289、stageNone、version=v+1、revision=r+2。

任何CAS拒绝、并发改变、过期、错误或未知均保存完整原返回；不能将stage ACK或意图中的goal当作独立成功。最终标签仅为该实际owner/world/episode下按冻结goal得到的final-read值关系，仍非通用GoalError风险或native执行历史证明。仅当真实native owner/Observer另外实际签收，其签名也必须准确表述今天接收的事实范围。

## 7. 预算、普通控制与解释

固定正常路径8实际工具调用。3 probe的信息向强普通adaptive开放，普通方也有完整跨会话状态、相同双射假设、相同源读取/恢复/学习机会和总预算。可共享一次反馈仅在明确工程单轨复用时记录；不能把共享环境调用复制成多臂独立N。若真的运行多臂副作用环境，应分别新world、分别记录真实轨迹/成本，不能宣称动作轨迹相同。

实际账本分别累计：每次owner请求/SQLite事务/准入、public projection、源码校验、所有native来源与角色检查、ModelUpdate准备/真实child/完整返回、Artifact发布/ACK/后查、冷恢复/完整历史读取、policy推断、最后状态回读。保存wall/CPU/字节/操作尝试与失败成本；不能只报child arithmetic或把来源成本摊成0。未知部分留null和缺口原因，不补0。

本轮没有GPU/神经forward、没有新fit、没有保留978/977 cohort。独立科学N=0。旧14、新重复5、组合24假说都不增加新的科学N。完成条件只是工程：新增信息经真实更新和恢复，实际用于固定下一任务。若普通方用同算法也完成，不能称Hepta系统净收益；若不完成，完整失败就是下一具体blocker。
