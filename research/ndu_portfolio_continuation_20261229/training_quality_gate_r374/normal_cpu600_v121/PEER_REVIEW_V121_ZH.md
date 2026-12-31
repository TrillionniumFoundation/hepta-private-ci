# v1.2.1：异常、时限与保存接口的只读复核

范围：完整v1.2 owner/science/freeze及原33源中的Meter/Evidence/环境/forward与replay路径；后继只增加migration_io.Evidence的兼容方法。当前未执行Torch、迁移、模型、根、训练、fault injection或provider。结论是源码接合意见，不是运行成功。

## 1. 唯一确定阻断与最小修复

原training_meter.py的Meter.predict在prediction.finish的emit失败时调用：
self.evidence.record_retention_failure("prediction.finish", error)。
v1.2 migration_io.Evidence仅有error/put/emit/tensors/document等方法，没有这个名字。因此该真实失败路径会抛AttributeError：
- 如果神经forward原本失败，finally中的AttributeError成为最外层结构化异常；原错误只可能留在Python异常链。
- 如果forward成功但finish记录失败，也会将记录错误改成AttributeError。
两者仍不能使迁移通过，但不满足原失败与保存失败分别保留的接口合同。

v1.2.1只在Evidence.retained前添加四行：
    def record_retention_failure(self, scope, error):
        """Compatibility with the unchanged training_meter.Meter protocol."""
        self.error(scope, error)

没有模型、菜单、预算、概率或更新逻辑变化。旧v1.2原件与发现记录保留；migration_io由3913 B变4079 B，SHA256为03052498f36b51b8e415ecf29d74287ff14394b94c22d5188949474e19b2c925。freeze因该成员身份和revision更新而变3430 B / e8bbfcbde70d082651eeca3e5a4537a132f220d0a0f8ff38532f676096cfbc2f。其他12个science Python及全部4 helper/template原字不变。

纸面调用链：Meter保存finish失败→兼容方法→self.error→migration evidence.errors。原forward已经失败时，Meter保留该原异常；forward成功时，Meter重新抛出本次finish记录异常。migration最终passed条件要求errors为空，所以两种情况都不能放行训练。未运行这些失败分支，不能称fault-injection资格通过。

## 2. 迁移未通过不能进入训练

QUALITY_MIGRATION_ENTRY.py第104行同时检查migration.passed、migration_pin与preparation，任一失败立即异常退出；第111行先写并完整回读MIGRATION_JOIN，随后重新核原/新源码，第119行才调用training_run。prepared只复用唯一load的loaded/pinned_types，训练重新构造自己的原模型；没有再次module_types。

migration_gate的passed还要求完整有限菜单、无primary/integrity/retention错误、2F/2B与analytic5计数恰合、报告活动时间≤60秒。MIGRATION_RESULT的write/fsync/close/完整readback失败会令内存报告失败、result_pin为空、preparation为空。即使失败发生在完整JSON字节写完之后，磁盘旧快照中可能仍有passed=true，也不能单独据此放行；调用方使用最终返回状态且要求后继JOIN。

同理，training RESULT在最终保存失败前可能已序列化旧状态；combined返回状态、后续stdout绑定与owner完整检查共同决定是否完成。不能只读一个较早磁盘布尔值推PASS。训练异常之后已经发生的模型/参数工作保留为实际或未知部分，不能声称“失败所以没计算”。

## 3. 450/480/550/600不是可相加的预算

令t0为owner STARTED，t1为QUALITY_MIGRATION_ENTRY.main的started，t2为migration_gate.run的began。
- 迁移Evidence guard为t2+60；最终迁移passed还检查其已记录活动耗时≤60。
- 训练沿原Evidence以t1+450为活动deadline，因此entry初始化/迁移占用这450秒。不是迁移60秒后再另给训练450秒。
- owner capture与child alarm使用t0+480，覆盖整个child。若stage/导入较慢，该绝对门可能早于t1+450；不会把额外时间补给科学代码。
- owner文件/归档clock为t0+550，给正常外层600秒之前留余量；清理wait上限5秒。
- 继承CPU soft/hard(550,560)是每进程CPU时间，不能与上述wall time或aggregate CPU混同。

60/450主要是活动检查，允许失败收尾/allow_late记录；它们不是对单个C++内核的抢占证明。parent480秒终止尝试及normal外层门仍独立存在。原training_environment报告保留历史full_tree_seconds=540字段，本版真实owner执行的收口门是550；该旧字段不能解释成当前额外执行了540秒的检查，也不能据此扩展预算。源码与新owner协议分别记录各自来源。

## 4. 86+4MiB与ZIP槽

QualityEvidence逐次扫描实际文件，部分pending也计入86MiB，保留8MiB终态空间；原public32/private64/单件4MiB拒绝规则仍在。migration Evidence独立4MiB并留128KiB末尾结果空间。总科学物理上限90MiB，不靠逻辑计数漏掉半文件。

v1.2.1实际source增量后的完整数据：
- 63源/合同390874 B；
- PUBLIC_PACK432851 B；
- entry188248 B；
- control≤524288 B；
- 两日志各65537 B，index≤65536 B；
- ZIP头与目录按160件、每名≤512 UTF8 B给176022 B上界。

元数据合计1908893 B，总ZIP≤96280733 B；23×4MiB容量96468992 B，余188259 B。正常26请求工件加2自动回执，共28；artifact最坏97779714 B<96MiB。原14输入正文不重复归档，来源/pin/normal attestation独立保留。这里没有把文件系统写入总量或process-tree配额当作该artifact上界。

当前固定源码命名上界也与160件一致：63源、11 control、1可选bootstrap、2流、64训练、8迁移、1index共150≤160。输入namespace和原件身份始终另核。

## 5. 失败工件与终态顺序

archive helper从真实目录枚举，包括两级private下.pending文件；迁移/训练目录缺失有明确字段，不制造科学结果。每成员读取失败、缺失、越界、控制保存失败均进入Errors；OWNER_BEFORE_ARCHIVE失败也继续尝试保全其它已产生原件。

ZIP使用STORED，先逐成员读回，再保存23槽并逐槽回读、拼接核同。未用槽为空文件。压缩/close/write/readback异常保留实际产生的prefix与失败状态；不能把不完整ZIP标成完整证据。正常完成还要求child exit0、双EOF、无capture溢出、完整JOIN/combined/disk/stream接合和saved validation。

owner最终磁盘回执之后的close/stdout错误由后继stream/exit继续表达，磁盘status单独不足。硬杀、全部存储或stdout不可写仍可能使收尾证据不足；这种结果只能保持失败/未知，不能推断训练完成或provider已释放。进程组完全静止、aggregate cgroup配额与normal release均没有从本程序推断。

## 6. 当前实际验证与剩余项

v1.2.1在中断前已完成静态装配；随后环境替换丢失/dev/shm与V8。本次从已封v1.2完整源精确恢复唯一补丁、freeze、公用载荷，并重建相同entry。新PUB与entry完整SHA256分别匹配中断前b4863537…与3131bd4e…；没有恢复或伪造遗失的旧静态receipt。

SOURCE_RECOVERY_STATIC.json是此次新发生的18 AST、source完整pin及有界压缩回读记录，不是旧receipt副本。全过程0Torch/model/roots/training/provider。尚待根普通Colab取得实际迁移/双臂轨迹和全部收集回执；本次没有发现除上述接口缺失之外的新增确定阻断。
