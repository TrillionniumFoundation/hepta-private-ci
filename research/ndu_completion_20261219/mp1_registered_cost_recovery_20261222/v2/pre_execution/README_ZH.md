# MP1 已注册成本与严格恢复增量（格式化V2，Rust测试未执行）

## 固定来源与实现选择

基线为 research commit c889e6e589ab25d141fd4c576f531226dda140ab。真实远端读取显示 MP1 owner/protocol 与先前 main d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3 同字节；本分支的 joint_action_table.rs 返回404，bellman lib没有联合表导出。因此本批只扩展已存在并由 ndu-modality-portfolio binary 实际编入的MP1，不复制main联合估值栈。

修改对象保存在 candidate/codex-rs/hepta-ndu/src/，原件在baseline同路径。没有改dirty checkout、Git、原封存审阅包、工作profile、估值或权限。

本批新增两个实现模块、一个单元测试文件；修改owner、原TSV分发和原protocol测试。V2保留V1全部原字节，只对新隔离副本运行仓库固定Rust 1.96.0内的rustfmt：六个格式化子进程及一次--check均实际0，H任务1a2a2f0fcf5-d253-130e2实际0。四文件只发生格式变化，两文件同字节。格式器确实解析Rust源，但没有类型检查、编译、Rust测试、模型或HIA执行。完整范围和下一步阻碍见EXECUTION_PREPARATION_ZH.md。

## 实际会消费的调用点

- 原SessionV1::choose仍预扣原费用；仅在成功选择后把pending标志设为reserved。
- 原confirm_refinement/confirm_emission仍先做全部原检查；成功后清除uncertain。失败不更改标志或账本。
- 原modality_portfolio_protocol::command新增COSTS/UNKNOWN/CHECKPOINT/RESTORE分发，调用两个新增模块；原binary无需新入口或新依赖。
- 原INIT/CHOOSE/REFINED/EMITTED输入与成功输出格式不变，原4096B行限制与unfinished EOF失败保留。
- 所有五动作、policy、1e-12选择规则、模态顺序、固定MAC和四输出完成规则不变。

## 本批关闭的具体缺口

RegisteredCostStateV1区分initial_macs、acknowledged_macs、reserved_macs、uncertain_macs、remaining_macs。五项之和恒为原budget_macs；pending费用只能在reserved和uncertain之一，未知结果不退款，不解除原AwaitRefinement/AwaitOutputs，不能再次choose。

initial_macs只是原constructor的已注册预扣，不宣称模型init发生；acknowledged_macs只是原确认API已接收的动作费用，不宣称来源已认证或实际MAC已测量。新结构没有制造actual cost/terminal证明。

checkpoint绑定完整原Config（含原始latent、q、policy、成本）、Snapshot、输出和unknown标志。恢复只允许新建、未作任何动作的owner；先核外部pin，再核可达结构，最后一次提交状态。任一拒绝保持整个owner不变。

可达结构包括：总refine≤2、版本/余额与phase一致、pending模态count>0、尚未完成任何ack的模态latent仍是initial、Committed准确前缀及最后pending模态、Clean不含refine、Emit须完成Committed计划、仅Sealed有四个非零output、uncertain仅存在于pending。

已确认refinement可以数值不变；恢复不强求hash变化，不从hash相等推断未执行。非零摘要、完整checkpoint或pin也不证明来自真实模型。

## 外部host仍必须提供

RecoveryPinV1必须从独立、可信且最新的host恢复存储取得。把checkpoint自己附带的pin原样信任只能检测意外损坏，不认证来源或防回滚。TSV没有新增信任通道，也没有授权token。

同一version内的UNKNOWN、ack和phase变化会改变checkpoint摘要。host必须原子保存最新完整checkpoint与pin，并与真实operation/outbox前驱绑定；只保存version不足。此增量没有实现磁盘事务、跨进程单writer、真实operation ID、授权或provider observer。

RESTORE是纯内存状态恢复，不触发refiner/decoder/init，也不重试unknown。真实host恢复后仍应只查询原operation，并按既有真实观察合同决定是否提供ack。旧MP1的摘要确认边界原样保留。

本批没有修改WorkControlV1。联合估值的跨调用结构work累计、真实planning/MAC/wall、实际backend receipts、部分模态profile和未知误差界仍是独立未闭合项。

## 测试交付与发布批次

新增8个owner测试、3个wire测试，原6个测试原样保留；所有测试目前仅源码。测试包括unknown重复、错误ack不结算、重复choose/restore拒绝、paid STOP恢复、同version不同phase旧pin拒绝、完整Config绑定、匹配checksum但不合法结构拒绝、pending未ack latent拒绝、Committed前缀/结束点、实际Cursor EOF与wire重放。

测试使用原MP1的摘要fixture，只验证状态机/账本/协议，不计作真实神经执行或模型收益。详细条件与根后继命令见TEST_PLAN_ZH.md。

STAGE_A.patch为运行时实现和原调用点；中间版本暂不声明新测试模块，避免中间批引用尚未加入的测试文件；是否编译成功仍待实际验证。STAGE_B.patch在A后加入测试文件、测试模块声明和wire测试；完整candidate是两批最终字节。每批实质增删行小于500，文稿/元数据单独提交。根是唯一发布/执行者。
