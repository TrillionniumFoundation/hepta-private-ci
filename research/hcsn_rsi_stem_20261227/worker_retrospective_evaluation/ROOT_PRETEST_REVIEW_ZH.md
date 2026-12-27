# 历史 worker TEST 执行器的根任务审阅

日期：2026-12-27，America/New_York。审阅对象为 `tools/hcsn/rsi_stem_20261227/worker_retrospective_eval/IMPLEMENTATION_PRETEST_FREEZE_V1.json`，SHA-256 `bbde11f225ab2248299976073899542f329e5d522589d8ea655d603301615e96`。

## 已核查的实现

根任务完整阅读五份 Python 源及协议，核对交付 manifest 的九项字节数／SHA。固定六个同尺度 transfer／initial 模型，metadata 与两个已预定义的 TRAIN 基线；完整 TEST 的 26,712 条合格物理执行、17 个预声明 cohort、七种指标和配对方向保持一致。

以下关键条件已通过源码审查：

- 所有六臂实际 artifact、selection、head patch、feature receipt、fit report、qualified materialization 及额外训练 helper 都在打开 TEST 之前绑定；CPU mmap 核查 lineage、normalization、profile 和实际 FP32 head 字节。
- selection 与 artifact 声明 TRAIN-only；最后冻结不打开数据 NPZ、不做 GPU 前向。公开 manifest 的聚合数量此前已可见，文档未冒称完全盲态。
- 原始 split、删失／purge mask、精确行白名单和起止时间分别核对；未知终态不能变成零标签。参考 TRAIN／dev 只读取输入，用于两种 novelty 诊断。
- 主指标保留每个物理执行的权重；请求组指标先组内平均再组间平均；重复输入只减少相同数值前向，不减少评分分母。
- worker 缓存绑定 Q24 输入、模型／源码／normalization／profile；不同模型不共享 latent 缓存。越界或非有限输出使整个臂不可评价，不能删掉坏行计算有利指标。
- baseline helper 只重算原先声明的常数和 executable shrinkage 公式，不重新搜索超参数；必须精确复现原完整 TRAIN 指标字典，才生成新参数制品。

审阅发现首次 NPZ 写入未创建父目录，会阻断新的 prepared 目录或 chunk 目录。冻结前已修复，并加入真正嵌套目录的创建、读回、拒绝覆盖和保留原字节检查。材料化 helper 及绑定生成器也纳入五源身份，避免资格程序所导入源码未被锁定。

## 实际资格与边界

根任务使用独立进程重新执行同一冻结资格程序，`--require-torch`，56 项全部通过。回执为 [ROOT_CPU_QUALIFICATION_V1.json](ROOT_CPU_QUALIFICATION_V1.json)，SHA-256 `17ce46a28de33780408ac0fc7307ecdc029d896817b0191c4e900112ad242bf6`。这是同一组资格的再次运行，不计作另外 56 个独立研究样本，也不是第二个独立指标实现。

资格仅使用明确标识的合成数组、临时 NPZ 和小型 checkpoint；没有打开真实 TEST、运行大模型 GPU 前向或证明任务质量。源码／协议可发布冻结。真正的六臂最终权重身份冻结，仍须等全部物化及基线参数回执可核查；其后才能显式 `prepare --acknowledge-test-read`。远程隧道未连接时，启动请求和原 durable job 的未知状态应先恢复核查，不能重投或预记成功。

下一步依次是六臂最后身份冻结、公开固定冻结摘要、一次 prepare、各臂有界评分与完整聚合。失败、不可评和不利结果均保留。当前状态不等于历史 TEST 已评分。
