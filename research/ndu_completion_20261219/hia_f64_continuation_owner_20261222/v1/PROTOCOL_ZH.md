# HIA v8 F64 字值与 host owner 适配协议（SOURCE ONLY）
## 1. 已存在的接口
当前实际发现的 catalog 为 61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8；默认外部 ABI 是整数/bool 标量、至多一个返回值。固定 Hepta 17a779bd 的 HIAAgentService 提供 acquire_slot / invoke_lease / release_slot；本草案只消费 host 已持有的 lease，不自行 acquire、adopt、release。
现成 wsp_f64_words_stage_v1 使用 v9 readbuf/mutbuf，不适用于当前默认 v8。本草案新增一个 v8 标量函数，只组合已存在 const、bit.and、compare、bool.and、select。无新 opcode，无执行 profile 扩权。
## 2. 字值函数的准确作用
ndu_f64_word_proposal_v1(expected, observed, replacement) 接收三个 u64。仅当 expected == observed 且旧、新 IEEE-754 binary64 指数都不为全1时返回 replacement；否则返回正无穷的 u64 位模式作为拒绝哨兵。
它不读取共享内存，不执行浮点运算，不是硬件 CAS，也不是跨64字原子操作。+0/-0 位模式保持区别。512字节完整参数对象的并发串行化、版本比较、暂存和恢复由 host owner 承担。
## 3. Host 入参和持久边界
host 必须提供：真实 HIAAgentService、已准入且实际资格通过的 Core SHA、仍有效的完整 lease、独立 canonical SQLite 路径、固定 cost_contract，以及可信 quality_validator。
owner 机械复用固定 runtime 8851e601 的 SnapshotOwner SQLite FULL/WAL、typed-wire 全 head 比较、request-key/digest replay、intent/unknown 记录。两份 references 未修改。
新增 advisory flock 覆盖 initialize/stage/decide/ready_snapshot 的完整方法；包括 RESULT 数据库提交和最后 deadline 检查。所有使用者须遵守同一 canonical namespace；它不抵抗有权任意改数据库的进程。
初始化仅接受 f64le/[64]/parameter::theta.image_refiner__2__bias、完整512字节有限值、父 full-model identity、其余角色 identity、continuation、quality-contract 和 validator 源身份。
stage 在任何 invoke 前完成整批父字节/编辑集/候选摘要检查，并 durable 预留全部 forward+inverse。编辑集须1..64个、严格升序不重复、old逐字匹配、new有限且与old不同。
各调用依次持久保存 intent、实际返回原观察、通过后的 complete；所有完整返回字拼成512字节，与预声明候选精确相等后才 retain。暂存 head 的 active artifact 与 generation 仍为父；仅 epoch/quality_pending/candidate_artifact 改变。
## 4. 决策、回滚与 UNKNOWN
可信 quality_validator 是现有 host 的证据验证职责；不是 Agent 提供 accepted=true 就能替代。它必须先核完整实际 H/Owner/双流/manifest/source-input/model-restoration，再返回本适配器的严格接口。
五门键逐字取自固定 S3 backtrack_math.assess：root_net_CE_strict_increase、mean_quality_nondecrease、mean_pixel_error_nonincrease、actual_reference_Armijo_quarter、mean_path_MAC_nonincrease。accepted 必须等于全部五门的合取。
返回还必须绑定同一父/候选512字节、父/候选完整模型身份、未编辑角色、质量合同、validator源及候选 continuation。exit必须真正int0，完整字段必须bool true，实际Linear调用/MAC不能以None替代。
本包没有伪造一个已部署的完整 S3 validator。原 backtrack_saved.check 及实际终态观测仍需由可信 host 运行/消费；其 inner assess 不是完整来源验证。当前真实 S3 六候选全部拒绝，不得借本包采用。
已知完整质量拒绝时，用同一 held lease 逐字执行反向条件提案，重构后与全部父512字节相等，才能返回 parent_retained。父一直未作为候选应用到真实模型；这里的恢复证明是 host 参数字节证明。
五门全真时仅发布新的不可变参数引用与 generation，更新完整 model/continuation 绑定；production_applied 始终false。真实模型拷贝/实际输出/MP1确认须由已有消费者另外完成，不能从 snapshot publication 推断。
任何可能已发出的调用无完整结果、错误值、过期、保存失败或反向失败，都保留 intent/unknown 与 reservation，不自动重试、解锁参数状态、换key、释放lease或回填成功。重新打开SQLite只能观察；本版无自动恢复/清除未知操作。
若提交后的最后期限检查失败，在同一flock仍持有时将该head/operation锁存unknown；ready_snapshot与相同key replay拒绝。原错误优先，失败日志写入异常仅附注，原 durable intent 不删除。
## 5. 费用与时钟
每批n编辑预留2n调用槽，范围最多128 lifetime slots。已知成功不用反向调用时，未用槽仍保守占用，不称为实际工作。每个调用沿原 context max_native_wall_ms，不启动自制runner、不抬高原context。
单一transaction monotonic/boot epoch从stage入参前开始，quality等待和逆向沿同deadline；最低保留5秒清理余量。每次调用前与返回后、最终数据库提交前后检查。host文件系统阻塞不可由合作式检查抢占；真实外层仍须正常有界Owner，晚返回不能准入。
native CPU未知保留None；控制调用墙钟与预留上界单列。word proposal不执行模型，不能把该层无模型调用折成完整推理零成本。
registered_linear_cost.py消费固定 forward_ledger.py 的完整保存report，按实际shape与operation_returned核算 batch-one width×height。验证失败但运算已返回的MAC仍计入；未知/未恢复 report不能变成cost_ledger_complete。该字段仅说明费用记录完整，不代替整个路径/模型/Owner的实际成功。
模型费用分 live_selected_path 与 counterfactual_audit_row；层MAC、actor288MAC、实际返回和尝试数分别记录。它不估计硬件FLOPs/墙钟提速，不包含softmax、激活、采样编表、拷贝、解析或HIA控制开销。
真实两输出研究路径的注册MAC为 STOP6080/T9568/TI14496/I11296/IT14496。Native MP1 的四模态费用表不同，本包不做强行换算或假反馈。
## 6. Continuation 接线
continuation_words.rs 用 f64::from_bits 还原有限字值，保留非终点-0，要求唯一排序state IDs、正有限eta与mp1.terminal的canonical+0，然后直接调用原 FrozenJointEntropicTargetV1::new。
其返回值原样传给 JointPortfolioHostV1::new。原 ca4bf 的完整合法菜单、共同联合律、paid Emit、WorkControl、confirmed joint feedback 与DENY_ALL均不变。
这是目标值输入桥，不是HIA浮点求值、Bellman求解、误差证明或真实四模态evaluator。数值/总体误差界仍按原实现未知，不用None假造通过。
## 7. 后续验证和部署缺口
所有新增源目前只写入/静态检查；未导入候选、未组装HIA、未运行Host测试/Rust/模型/Native，未触碰原UNKNOWN。
需要根单独预发布后：有限Host测试；实际当前HIA对12组字值及4个ABI拒绝例的正常资格；薄Rust4组测试。Host fake正例只能验证owner协议，不能当真实科学接受或HIA实现证据。
当前未取得本新函数的实际 native artifact/Core qualification/lease，故本包不能立即声称已经接通生产；它给出使用真实API的实现与明确待填的可信边界。
