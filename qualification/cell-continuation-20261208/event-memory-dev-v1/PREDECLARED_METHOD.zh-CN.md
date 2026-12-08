# 公开事件记忆 DEV：事先冻结协议

本协议固定两份程序、四点公开域、三种联合采样律、5 个 suite、最多 20 次 solve 调用和 3 个状态进程。它验证普通基线的状态闭环，不测量七细胞优势或独立泛化。
A/B/C 都使用相同边际 D={-333333334,0,1,2} 与 n=4，分别是独立有放回、重复同一次抽样、均匀无放回。原始 OS 随机字节、拒绝采样过程及有序输入在每次候选运行前写入 ATTEMPT 并 fsync。
两程序的公开规格相同：R 是准确仿射夹紧；M 的括号改变了仿射式。原始预冻结调用顺序为 R_A1、M_A1、M_A2、M_B1、M_C1。
执行代码完成后、任何候选执行前，将固定完整递归源码 manifest、runtime 语义、已解析的 public population 与三个事件合同，写成 PLAN。源码和运行环境变化即停止；不调参、不改输入、不丢弃失败或重试。

## 三个独立状态进程

1. 从空的新事件命名空间接收 R_A1 与 M_A1 的真实原件，学习并保存 checkpoint1。
2. 冷恢复 checkpoint1，接收 M_A2、M_B1、M_C1；验证重复 M_A2 幂等与反事实零信用；保存撤回前状态，再按本计划撤回 M_A1 并保存 checkpoint2。撤回理由是预先安排的状态机制测试，不声称原标签错误。
3. 再次冷恢复 checkpoint2，回读恢复 snapshot 与 R/M 在 A/B/C 下的查询。保留 R 的已观察状态不等于证明一般旧任务能力保持。

## 回执与曝光边界

每次 execution child 必须从已写定的 attempt 读取实际输入与固定源码，独立返回带精确类型的 actual/expected、异常和调用计数。准入内存前按完整字节 SHA 回读实际 attempt 与 execution 原件并重算所有关联；不凭新 receipt 中两个 origin 字段自证。
任一子进程未知、超时、退出、解析或输入身份不一致均保留原始失败回执；未知套件仍在分母中。实际不可观察调用数保持 unknown，并保存已知下界与计划上界。
新状态代码同步保留每个 projection/event 的 exposure、resolved、unknown、conflicted、withdrawn 互斥计数。撤回优先归入 withdrawn，冲突原件仍在日志；不同事件归属存在矛盾时，分别记录该事件上的声明曝光，不冒称可加总为独立样本。
只对可解释的有限事件计算普通平滑统计量；没有缺失随机假设或 sampler/checker owner 见证，不能把它解释为总体风险或复用旧校准。
原 53d、两个 pending reserved cohorts、原核心源码及旧科学执行均保持原封存边界。本阶段 neural forwards/fits 和独立确认样本均为 0。
