# 原始Event、有状态HIA与外层owner的独立只读核验

日期：2026-12-29，America/New_York。固定对象为 `/tmp/hcsn_85cbbb4d4f72/stateful_owner_probe`；生产源码基线为 `4d328bcbf01400e869a8cb0206411a577e471ec0`。本次没有运行资格程序或原生模型，没有修改源码，也没有读取private目录。数值、摘要和计数核对记录见 [STATEFUL_OWNER_REVIEW_CHECKS.json](STATEFUL_OWNER_REVIEW_CHECKS.json)。

## 1. 独立结论

**保存证据支持真实接通：原始Event→新HCSN状态计算→真实SharedEncoderOwner/CellHead→外层不可变状态对象与真实witness CAS→冷进程加载状态→消费下一Event。** 这已超出此前仅向CellHead提供预计算特征的验证范围。

此处owner是研究外层checkpoint owner，复用开放SharedEncoderDriver和真实FileAnchorWitnessStore。它没有新增生产sealed CellKernelV1/CellCheckpointV1，没有接入生产CellOwnerJournalV1、Agentd或设备效果。报告当前明确保留了这些边界，不需要改写为更强的能力声明。

## 2. 原始输入和真实计算路径

RAW_INPUTS.json的完整结构已独立核对：仅含schema、两个profile的实际权重，以及每案例的index/name/group/原始events。Event只有risk、evidence、progress、uncertainty、budget、dt六字段，没有reference、预计算features、states或heads。

harness/main.rs把每个f64的原始64位分成四个u16 limb，各左移8位，形成24个符合既有Q24范围检查的整数。它们是事件位编码，不是26维HCSN特征。真实SharedEncoderOwnerV1先校验generation、encoder绑定和canonical input digest，再调用开放driver。

HiaDriver启动新的hia_worker.py进程，传入编码事件、固定模型身份、上一state文件位置及预期content digest。worker通过冻结StemCell.load_state恢复状态，或仅在第一事件使用initial_state；随后调用冻结model.step。实际推进包括HIA renewal一次、lowpass十二次和dense_readout一次。动力学系数、指数衰减及elapsed-time clock仍由冻结host代码计算，因此不能称全部数值过程已进入HIA。

我独立从108条原始Event重建编码向量及canonical输入摘要，并逐项比较全部648个原始数值的f64位模式，均与实际worker回执一致。新产生的26维特征摘要也全部符合真实shared encoder的canonical格式。

## 3. 真实生产类型的使用

源码实际调用`SharedEncoderOwnerV1::new/encode_for_cells`、`CellHeadV1::new/evaluate`和`FileAnchorWitnessStore::open/compare_and_swap`。这些类型来自未修改的真实crate，研究代码只实现开放的SharedEncoderDriver及外层协调流程。相关四个来源目录的309份文件摘要、本轮实际binary摘要、冻结17份Python源码均已重新核对相符。

CellHead数值系数通过既有DatasetIndependent artifact的真实pinned加载取得，调用前取得authenticated CURRENT，并在RevalidatingCandidate::with_current内执行。原Population decoder也来自固定源码。因为encoder由原identity变为HCSN组合，harness重新按真实API计算head digest并明确绑定新的encoder；没有冒用旧head身份。

HIA的完整44行权重来自本次固定、带摘要绑定的RAW_INPUTS；被既有artifact owner发布并冷加载的Population只提供Decision四行、Value第0行和原始uncertainty这六行。不能据此称十一角色完整typed bundle已经被生产owner采用。

每次encode_for_cells只传入一个cell_id；本轮没有验证多个typed cell共享一次encoder后的组织/器官图执行。

108次真实CellHead得到648个整数分数。我使用实际权重、实际新产生的features_q24，以独立Fraction量化及任意精度整数乘加/向零除法再次计算648项，全部相等。调用日志及源码均表明每事件真实shared driver恰好调用一次。

## 4. 持久化、ACK与跨进程续算

第一、第二阶段PID分别为117、714，命令均退出0。第一阶段结束后，其完整回执文件摘要被作为第二阶段输入；第二阶段54个job携带的expected anchor逐个等于对应第一阶段的真实ACK。

每条分区推进的源码顺序为：

1. 打开真实witness并获取文件锁，校验scope/objective/generation、当前anchor与调用方保留值，以及下一事件sequence。
2. 从anchor指向的不可变checkpoint恢复上一state文件位置及摘要；核验外层字节摘要，再由冻结state decoder核验内部content digest、模型和scope。
3. 从恢复状态消费新的原始Event，执行真实HIA与CellHead。
4. 将新state文件和checkpoint envelope分别以create_new方式持久化，并同步文件及目录。
5. 调用真实witness CAS，要求当前值等于前驱、sequence严格加一；真实witness实现写入记录并sync_data后才更新当前anchor并返回。

本次逐条核对108份公开state payload的文件摘要、内部content digest，以及可重建的canonical checkpoint摘要，均与ACK绑定一致。第二阶段54条前驱关系全部正确。完整状态的b/ready/memory/clock数值位模式、scope和model_id，与worker回执及不中断参考逐项相同。不是将上一回执的features直接作为下一步输入。

这仍不等于生产journal的完整生命周期。没有因一次成功冷续算而证明lost-ACK reconciliation、故障写入修复、并发撤销、分布式effect fencing、后继模型cutover或Agentd next-use。

## 5. 原生记录及54个reset反事实

实际外层owner阶段共有108份HIA日志，每份严格为1次renewal、12次lowpass、1次dense_readout，合计1,512次原生调用，状态均为0。独立将保存的b/ready按原ABI交错编码、十二个memory数值逐项编码，以及44个head整数编码后，其字节摘要分别与每个真实native返回记录相符。实际state文件中的数值确实对应原生输出。

独立参考日志包含每分区三步：不中断运行的第一事件、不中断运行的第二事件，以及第二事件从initial_state重新开始的反事实。54个分区合计162次renewal、1,944次lowpass和162次dense_readout，共2,268个调用记录。

我按源码执行顺序拆分这些记录，确认：

- 前两步共108组原生输入/输出记录，与实际外层owner的108步完整对应。
- 每个分区的第二事件正常续算与reset反事实，dense输入摘要不同，输出摘要也不同，合计54/54。两者使用同一固定权重和同一输入事件，差别来自历史状态；不是只修改case标签。
- 反事实调用是额外新计算的记录，没有与实际owner的108个推进混为同一计数。

这些54个scope是27个预设案例×两个权重profile，不是54项独立新语义任务。108次事件与648项CellHead分数应计为本协议的集成验证量。

## 6. JSON 1 ULP修正的实际范围

第一次尝试保留在development_v1，明确passed=false。比较两个build receipt后，绑定的研究源文件中**只有独立Cargo.toml改变**：为真实serde_json 1.0.157启用float_roundtrip。harness/main.rs、hia_worker.py、verify_continuation.py和其他检查代码的摘要均未变；输入绑定及验收预算也相同。

我按两次保存回执重新比较确认：

- 两次的108份真实state文件摘要全部相同。
- 原始Event位模式、全部features_q24、44行heads_q24和六行CellHead整数结果全部相同。
- 旧回执只有before/after的case 8第二事件各一处memory显示数值与实际state文件不同，位模式距离各为1 ULP。
- 修正后返回回执、实际保存状态与不中断参考的数值位模式完全一致；没有将相等检查改成容差检查。

因此本组已观察到的问题确实只发生在JSON解析/重新封装的回执浮点值，不是动力学、权重或实际持久state的修补。准确说法是“修正研究workspace的JSON解析配置”；该feature作用于该workspace的serde_json解析器，不应说成它只作用于某一个显示字段。当前报告的表述已足够准确。

## 7. 负例、交付和证据身份

七个保存拒绝结果与代码路径一致：错误generation、错误input digest在driver前拒绝；旧anchor及错误witness scope在推进前拒绝；错误state scope、模型、content digest由冻结state decoder拒绝，三份公开native日志调用数全0。它们是实际执行的有限负例集合，不能代替完整生产故障矩阵。

PUBLIC_FILES.json列出的269份文件共4,306,206字节，逐项大小及SHA256全部核对通过。检查时先拒绝绝对/越界路径、private、owner及构建cache路径，再读取明确清单文件。没有读取私有材料或打包原始owner目录。

关键身份：

- 最终RESULT：`5e239fd7717c45319fcc7ca9ac482e9491f365e0ccdf882ad64c10cfa8d49a9b`
- PROTOCOL：`f462d55ad86e2c6d0b2ce9ae1380833d6f8b70b12205a17f63008471caa67bd0`
- BUILD_RECEIPT：`e77674bee65041f80a1079edf9e526d5a53fe6e00be88515a0c78244ae2e7320`
- 实际研究binary：`03c0ffc77308f4285d320cde4c413bdf52ddfd4ede6735bf26e7840eb7d20ba8`
- 实际HIA ELF：`7ced68bc184b54839708d65b471b3f003ce2a3efc637ef14469635bed77be529`

最终结论可保留为“26维冻结HCSN模型的原始Event、有状态HIA、真实shared encoder/CellHead及研究外层持久owner冷续算资格通过”。不应扩展为生产sealed kernel、27/28维增长模型资格、生产Agentd、多模态或通用foundation/RSI目标已经完成。
