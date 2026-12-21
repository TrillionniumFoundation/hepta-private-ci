# Durable ledger v1：实际有限资格结果

唯一原执行为 h job 1a29a05c29d-d253-54a9，稳定 key hepta8250-ledger-qualification-v1，父进程 exit 0。冻结源 cd0da69a4773ee024aed18e26c66e0414d4942c3236ad2851afb33a3d0067b80 未修改，没有失败后换源重跑。

## 实际观察

9 个独立子进程，原退出码为 [71,72,0,79,0,0,0,0,0]。71、72、79 是事先声明的实际进程终止，原记录保留其非零返回。8 次分配后 next_j=9，所有指标累计分配 alpha=2/45，小于 campaign delta=1/20；拒绝和未知尝试没有返还 j。

197 个实际 scorer 入口，196 个返回，1 个返回未知。三次完整 n=32 的原 CellOwner 评分：j=1 RULE_PASS、j=2 RULE_HOLD、j=8 RULE_PASS。j=2 是固定更差候选，原 owner 成功结算不代表候选通过质量门。

j=7 的完整输入先已占用；实际只有5次入口、4次返回，第5次未知。冷恢复拒绝再次 execute 和未知 readback；显式 ABANDONED_SPENT 后，原 CellOwner intent 仍 pending、receipt 仍 null、work 预留仍保留。新候选使用下一编号，未恢复旧额度。

四类坏 batch 保存原输入并拒绝：partial、跨 sampler 别名复用、错误 reservation、批次内部重复。两个独立进程在同一屏障后申请同 key，仅有一个 j=8。当前 checkpoint 恢复后 j 未倒退；旧 effectful checkpoint 拒绝。容量满、原目录重建、campaign 变化，以及独立副本丢失消费记录均拒绝。

已知唯一 ID 为8个 batch ID、223个 sample receipt ID、223个 unit ID，共454行。这是固定功能单位的身份计数，不是独立随机样本证明。

## 原成本和未知

三个原 owner 已结算 receipt 合计 work=195，包含192个 arm 与3个 wrapper。未知尝试另有4个已返回 arm 的 work；已知下限合计199，未返回调用的成本仍不能估成0。196个返回 arm 合计 work=196，与 owner 的195存在重叠，不能再次相加。

9个功能子进程的观察跨度为1,406,505,314 ns；合计 user CPU 0.430052 s、system CPU 0.089480 s。并发两进程只计合计CPU。以上包含本次功能夹具与文件同步，不是模型/HIA速度比较；准备成本未测字段保留 null。检查器、源校验和归档是另外的进程，原日志另存。

## 独立原包核验

原 EVIDENCE.tar.xz 为137,556 B，SHA256 ae5b55e9affb9015d5a89c4ffc61f72c6dbbc85cfe6a3a150462357ad3567cb9。独立程序没有导入 Ledger 或 scorer；实际核验306个成员、原manifest、44份源输入、全部回调marker，并用1个只读 immutable SQLite 连接核对状态、成本和ID计数。

复核前后355个原源/证据文件字节保持不变，当前 scorer/native/training 调用均0。独立复核 job 1a29a09a596-d253-54f9 实际 exit 0。原数据库413,696 B，SHA256 f9ad431c6872295efbd732fe657ad1fbeef92384476207dfe132495a349d6b3e。

完整原件和30份原依赖在 EVIDENCE.tar.xz 中。本目录另提供14份新增源、SOURCE_FREEZE、限定静态审阅记录和可读结果。外层 h 启动、终态和日志查询原件，与父驱动及每个子进程的记录分开保存。原3次硬退出和1次未知均未丢弃。

## 此次未覆盖

固定夹具没有实际触发 budget_exceeded、非法 scorer 返回、任意 SQL/IO故障窗口、断电或任意并发调度。相关实现经过限定静态阅读，但不能算作本次实测通过路径。

诚实稳定的样本身份、候选与真实模型的对应、确认数据未泄漏和条件 iid 仍由外部宿主/采样来源承担。一个整体回滚后仍自洽的旧数据库仍不可检测；当前没有外部单调 witness。

本切片为研究级有限功能资格。没有生产 selection、activation 或部署变更，未验证真实学习头在新任务上的收益，也不构成 RSI 证明。
