# 三根私有视图不等式修正：实际结果与下一处方法阻断

## 已执行结论

唯一科学任务 `1a28de0c911-774e-83f3` 正常结束，退出码 0；16 个提案、全部四臂四轮和原有树/字节验收均完成。科学结果是 **16 次文本修正全部被拒绝，0 次应用**。全部 16 次 CE 门通过，全部 16 次四模态严格内容增益门 B 未通过。三个 gated 臂共 12 次 HOLD，保留初始权重；ungated 臂按预定消融提交四次 soft proposal。

程序执行通过说明本次有限实验完成；本结果没有产生可部署的四模态严格增益模型。原 gate、原失败支持、原创新、原完整字节输出和全部失败结果保留。

| 臂 | 修正应用/尝试 | CE 通过 | B 通过 | 最终权重 |
|---|---:|---:|---:|---|
| joint_gated | 0/4 | 4/4 | 0/4 | initial |
| joint_ungated | 0/4 | 4/4 | 0/4 | 第4次 soft proposal |
| static_gated | 0/4 | 4/4 | 0/4 | initial |
| factorized_gated | 0/4 | 4/4 | 0/4 | initial |

依据：[verification 原文](originals/calculation/verification.json)、[32 个逐轮原件索引](ROUND_ORIGINAL_BLOB_INDEX.json)、[完整提案逐项分析](analysis/THREE_VIEW_ACTUAL_PROPOSALS_V2.md)。

## 失败的位置

所有修正均完成固定 64 扫，无本地 CPU/wall stop。所有试探头通过盒界和合并半径检查；全部拒绝原因原文为 `actual F32 legal margin or decoded target mismatch`。

16 个试探结果的 24 个私有视图，共 384 次 after probe，实际 UTF-8 payload 全部相同：`open fridge`，十六进制 `6f70656e20667269646765`。每个提案仅最后一个训练包 P22_105 的三个视图匹配；合计 48 个匹配、336 个不匹配。所有 before probe 均未匹配目标。ROOT 从原件独立核对这些计数，与分析记录一致。

joint_gated 第1次试探的逐视图最小合法裕量范围约为 −0.009583719074726105 至 0.007728308439254761。生成器报告合并编辑范数约 2.0915747080623173，小于 R=8；球投影重缩放次数为零。因而不能将本次失败归因于半径被耗尽。也不能仅凭特征行数 24 大于维数 17 宣布所有不等式无解。

逐槽 `max_deficit` 是访问过程中见到的最大违约，不是最后一次迭代的全部最终残差。旧原件只保存特征/头哈希、完整解码字节、裕量和编辑范数，没有保存被丢弃试探的完整参数、全部私有特征和 logits；仅靠这些记录无法分离顺序投影干扰、F32 转换、算子累加误差或特征几何退化。

本次 rejected repair 返回 unchanged soft candidate，所以已保存的 joint_gated round_01 proposed checkpoint 实际就是本轮 soft 权重。通用元数据中的“没有另存 soft checkpoint”不等于该 fallback 情形下 soft 权重不可获得。

- initial 完整文件 SHA：`d82b85c59d506f2f0005e37623a6cafdbea65ffe3b343338f58f3d9465c9a348`。
- joint_gated proposal 01 完整文件 SHA：`6a22126c0686f6b472b5603f5ddbc48e205543660bba6a208d3d491ae1cccd41`。
- historical combined soft text SHA：`d808c92d2592df215d3b76a03364521cfda808eae39596e9d0a5280361dcb37c`。
- historical discarded trial text SHA：`0dcb7b73ee3863b4b365ab05c7b223110c0689965affc03309802a49880d4c6f`。

下一步已经冻结为单次线性诊断：从这些原件、相同 8 个 train 包和同一源重建一次旧试探；必须匹配历史完整文本参数哈希、24 个 after 头/字节/裕量及非时间计数后才称重建匹配。分别导出生成 F64、参数转 F32 后回升到 F64、实际 F32 算子的结果。其实际执行状态与产物属于单独任务，本报告不提前声明成功。

## 对输出组合研究的含义

所有轮的固定 μ 文本质量增益为 0。三个 gated 臂的最终权重等于初始权重，其 eval 原始质量四元组逐项不变；区间运算返回很小的负保守下界不等于实际模型性能下降。ungated 第4轮的 train audio 增益为负，最终 eval audio 也下降；CE 改善不能替代逐模态质量要求。

对本固定模型、固定输入/输出 mask、固定创新和完整 H=2 合法支持，若非负文本质量在全支持均匀 μ 上均值为零，则支持中每条路径质量都为零。同支持下仅改变自适应分配策略 π 不能得到正文本质量，故正文本 floor 无可行策略。这是有限支持的直接结论，不应扩大为其它 checkpoint、其它 mask、其它任务或全模型的不可能性。根部 24 个 probe 不能代替 73 条 canonical 路径的全支持核验。

研究实现必须分开两层：

1. 固定生成器 θ 的内层：对完整可见历史、实际字节和失败净收益求受限组合最优值，并报告可行性与界。
2. 外层 θ：提高编码状态和生成头能力，再对原目标和全部质量约束做独立验收。

内层 LP/有理数有限 oracle 有助于区分“分配未优化”和“现有生成器做不到”。它不自动求出共享神经参数的全局最优值，也不能从零支持质量创造语义能力。

## 实际资源与完整性

父程序计时到发布前 wall 301.86466534715146 秒、聚合 CPU 288.563409 秒；child_phase wall 300.492012552917 秒。reaped child CPU 286.639127 秒、child 峰值 RSS 520,761,344 B；父进程自身 CPU 1.924282 秒、峰值 RSS 101,150,720 B。两个峰值不能相加成同时占用量。

1024 次总 sweep，377,856 次组访问，67,611,648 次竞争者扫描，283,918 次半空间更新；768 次额外文本 head/实际字节解码、256 次 root initial、384 个 private feature views；lstsq 为 0；无新大 encoder forward。修正成本包含于 worker CPU/wall，不应重复相加。

原计算子目录 485 个文件、75,987,131 B；整个 run 490 个文件、76,072,868 B。此提交包含逐轮全部 32 个 proposal/decision、父/子状态和日志、完整 manifest 与 verification，以及逐项分析。两份大 JSON 已分块接收、逐块与全文件 SHA 核对；日志保留原 requires_grad→scalar warning。原始 H 文本直接保存，未把大整数版本转为 JS number 后冒称原文。

独立数据保存任务已产生 8,013,346 B ZIP，SHA256 `7458a92d0188871fc96f4b6c28c85600b426aaf51f42b0871734d1f884887bd2`，保存器完成全 490 路径回读检查。ROOT 接收与独立 ZIP/XOR 恢复在本报告发布时仍进行中；这不属于新科学训练，也不提前算作 ROOT 完整恢复已通过。

## 仓库工程边界

同批提交的[生产调用链审阅](../../worker_producer_boundary_audit_v1/AUDIT_ZH.md)对 5 个具体源文件 3,231 行、129,682 B 完整审阅并记录 83 项文字/身份核对。batch/gated 部分处于测试配置，生产 public microbatch 入口另在实路径；已有 Q24 kernel 不等于已接通训练得到的四模态生成器。失败成本、持久化和真实 producer 接入仍需按具体调用链完成。

worker 失败结果观测修复已在 c911cf56783ae461e2ec4093f47adedd97829958；全 crate CI event ecec61a30f74bc34d64e4662b3aaa673f6f5ce48 对应 run 50479132867，发布本报告前最新查询仍 queued、无 runner/steps。旧四 crate run 50474887641 也仍 queued。代码已推送不等于编译测试已通过。

本报告对应上述实际读取和执行范围；文件 inventory、哈希扫描或若干模块的完整审阅均不等于整个仓库已完成逐行语义审计。
