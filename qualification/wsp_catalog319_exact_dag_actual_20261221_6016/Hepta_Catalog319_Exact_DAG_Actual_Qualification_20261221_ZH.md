# 319 状态保存策略目录：精确 DAG 区间核与共同安全动作集实际验收

## 实际结论

根节点恰好执行新修订 V3 一次，原工具 chunk `4c47d9` 返回 exit 0。原进程回执的 `overall_passed=true`、child returncode 0、timeout false；入口的结束源字节、输入、解释器、资源和审计门均通过，审计拒绝为 0。原 worker 的 `entry_and_parent_ending_guards_pending` 字段原样保留，其后产生的两份原始回执独立完成执行合同。没有重写旧结果。

域是已曝光的 `old33_08_train_07`、319 个状态、原 independent/learned 两条固定 law 和三份原保存策略 R3、单轮 native、Adam。它是 `finite_saved_policy_catalog`，不是一个共同 Q 坐标区间，也不是95族资格。新工作确实进行了精确有理 min/max DAG 递推、Bellman 代入、优势和可达性计算；模型前向、Actor、native、训练、优化器、原完整 evaluate 调用、新候选和新世界均为 0。

## 数学结果和保存范围

每条 law 的固定五节点树是三策略全集、R3/native 二策略子集、R3 singleton、native singleton、Adam singleton。全部 10 节点通过。原始文件保存每节点全部319行上下界、允许动作、父允许动作图反向父边、实际重算状态、全部比较和失败列表。

保存值核验完成 10,208 个相关原 VALUES 包围比较、5,104 个父子单调比较，以及 3,828 个 singleton 对独立原保存 VALUES 的完全相等比较；失败行总数为 0。本次只读收尾逐项检查了所有保存布尔与行数，未重算任何 DP 或有理值。

两条 law 共638个 R3 Bellman 等式成立。全部合法动作共2,346个精确优势条目已保存，其中638个复用已完成的 R3 backup，另外1,708个作新增 backup。共同安全集覆盖319个状态，含403个动作成员，集合大小分布为 `{"1": 270, "2": 22, "3": 23, "5": 4}`。每态原 R3 动作保留，交集逐项与两份保存优势的非负标志一致。

六份原策略的正质量可达集合和每态 local advantage 全部保存。局部负优势即使可达，也不单独证明最终根价值下降；没有生成新的前向 occupancy，也没有把原模型结构/质量拒绝更改为通过。六份负行及可达标记在 ACTUAL_SUMMARY 和完整原件中保留，不删除不利结果。

## 实际工作与成本

两次完整 bounds 加八次子集增量，实际共重算1,050个状态：每条law依次319、93、10、10、93。这里是操作计数，不是实测速度优势。父允许动作图完整构建10次，扫描3190个状态；祖先阶段访问412个顶点、扫描332条父图边。bounds backup 2,332次，R3 backup638次，额外合法动作backup1,708次，合计4,678次。六次可达 BFS 实际访问62个顶点、扫描56条原边。最大保存有理分子277位、分母281位，低于冻结8192位上限。

worker 自报 CPU 0.199297043 秒、wall 0.197827809 秒，仅是 cooperative worker 范围。入口进程CPU快照为 0.364971879 秒。父等待后的 RUSAGE_CHILDREN 差值分别为 user 0.305920 秒、system 0.075007 秒；Popen 等待段 wall 0.404085675 秒。实现没有显式 wait4 API，不将这些范围互相替代。父归档后 wall 0.472029840 秒。

V2 的唯一 preexec 失败原件、`unknown_launch_outcome=true` 和 child CPU0.001117秒单独保留。新 V3 明确减少 child CPU 到7/8秒，worker cooperative 到6秒，父hard10秒不增加；其他科学源码、12输入和目标未变。CPython 错误管道静态推导与旧通用 unknown 字段并列，不篡改原回执。

## 下一真实单 Q 接口

私有 `QUALIFIED_SAFE_SET_HANDOFF_PRIVATE.json` 给出本次 COMMON、两份 advantage、两份 baseline、完整 input-domain、原执行门和全部12输入的实际路径与完整 SHA。后继可直接消费638个已验 R3 等式和319个共同安全集合，不为转交重做 backup、归一化或 BFS。

新的单 Q 权重规划仍须单独绑定真实 checkpoint、其余全部权重、同次 H48、有限 F32 区间、合格数值实现和合法动作/tie 次序。原46686、R4、box及真实 NDU 硬门保持独立。共同安全动作是固定law下逐态弱支配的充分条件，不是所有有利策略的必要条件，也不证明这些动作可以由一个共享权重点共同实现。本次不宣称 Q区间全局最优、全95族资格、已注册NDU通过或交易收益提升。

## 原件与只读复核

原 OUTPUTS.zip 为2,504,351字节，SHA256 `99f4be8455e692662c2e55884ff63c4cdc3efada09a17204c1e7387582d144d3`。其79成员逐字等于原actual与冻结source/input/prior；44项 retained manifest、35项 scientific manifest、42项冻结准备文件以及解释器全字节 pin 均通过只读复核。完整保全包含源、原输入、所有好坏行、claim、原两流、ENTRY/PROCESS、root原工具/准入、旧失败和本次收尾脚本。公开小件仅放无账户/凭据/opaque版本的结果、来源pins和本报告。
