# 联合策略—参数：恢复后独立 CPU600 承载

本包只承载已经独立审阅的有限数学实验，作者未执行任何数学、模型、项目或 H 调用。唯一数学来源为恢复包 MF 27e7e98ca147004fddfbd748a436093b05eb564f3559d665c4725dc1c8b53e98；原 e9a5 的八个新增数学核、继承核和三个固定输入逐字不变。恢复包只替换丢失的非执行封装元数据。原目录丢失和旧封装不可恢复的事实单列于 RECOVERY_SCOPE_ZH.md。

## 真正执行什么

COLAB_ENTRY.py 是提交到正式 private CPU600 的唯一入口。它完整验证两份私有输入，再将本包源完整展开；RUN_OWNER.py 使用同一绝对时钟依次启动两个新 Python 进程。JOINT_CHILD.py 的 producer 调用原 jp_suite.produce 一次和 jp_negatives.produce 一次；reader 只调用原 jpr_main.verify 与 jpr_negatives.verify，不导入 producer 数值核。完整 13 点、27 表、13 对固定策略方向关系、16 个登记非 no-op 负例保持不变。

所有 119 份逻辑原件按原字保留。raw chunk 为 2 MiB，逐块无损 zlib，物理文件每件不超过 3 MiB；原长度和 SHA 与压缩长度和 SHA 分别保存。末尾将整个真实输出目录写入 ZIP_STORED 连续流，固定 24 个 3 MiB 片（尾空片也保存），加 manifest、STATE 和官方两份 attestation，共 28 个正式产物。没有第三个整档落盘。

## 门与状态

root plan 默认 approved=false，四项 flags=false，所有 actual=null。producer 完整成功并机械接上原进程、全文日志、源码、输入及全部原件后才启动 reader。reader 的状态记录只有在全部数值、16 个精确 code/path 负例、源码稳定、进程退出与保全全部成功后才具备提交资格。HOLD 原样保留。没有修改项目权重，也没有把有限登记最优上界称为连续参数全局最优。

READ_COLLECTED.py 是完全标准库的后置字节/生命周期消费者：核 28 产物、全 ZIP、119 原始逻辑字节、两个实际子进程及官方 owned allocate→run→release，不重新运行数学。root 仍须审实际 H 原封套及最终完整原件；本包不预填 root actual。

## 路由

正式云账户固定 qiqian，不轮换账户，不重新派发未知 request。PREPARE_INPUTS.py 只制作两个私有输入与五个 normal，不分配或执行云任务。详细命令见 REMOTE_SEQUENCE_ZH.md。本地 RUN_OWNER.py 保留显式 root_local_process 路径，不能由此取得 Colab 资格。资源硬帽和失败前缀规则见 RESOURCE_PROOF_ZH.md；任何帽都不是成功时间保证。
