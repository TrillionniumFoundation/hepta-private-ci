# 同一次真实 Native 观察的双目标组合

## 本次增量

固定源码：`cd55c24f7dc2b0ebffcc5a06545f9c4086ab9460`，tree `a7e1a413fcbf40ba5a5fcc2193093174b66dbd21`，父提交 `a9d1cc37978fd6b38c943aa351f830ae3586c2b8`。只改 `codex-rs/hepta-agentd/tests/native_q24_encoder/strict_combination.rs`；24 行新增、4 行删除。完整远端内容与 blob `dec8044b6d4472abb08569e6437314936fafcdcb` 已读回一致。

文件名沿用已集成的 strict_combination，实际构造器改为 `CellHeadObservationHostV1::new_dual_q24`。本次没有改生产实现、依赖或测试发现布局；原 21994 的严格组合清单保留历史身份，不重写为这次结果。

## 同一次调用链

已有一个真实 Native 终态 capture 提供 source Replay。实际选中并加载的 base、adapter 两矩阵处理该请求的完整原输入，真实 FinalUse 与 WAL 记录该次执行；batch 保留原 request ID、input digest、encoder digest 和实际 generation。第二份真实加载的同一 current head 供学习宿主使用，不借用别名或重贴 features 代次。

同一个 sealed observation 经真实 CellHeadObservationHost 到 CellUpdateOwner，先拒绝未入账分区，再由已授权的真实 owner 提议候选。双目标门消费同一观测保留的行；精确 retained receipt 复用不重复执行 Encoder、solver 或目标检查。随后还是同一个候选进入原 publication API、CURRENT 读回和 cold load。该路径不自动采用新 bundle、不提交新来源许可、不提供独立质量资格。

## 新断言与资格状态

| 检查 | 该源码要求 |
| --- | --- |
| 表示目标 | 相对实际 source 严格下降 |
| 实际输出目标 | 真实 Q24 输出 SSE 加固定 source 先验严格下降 |
| 实际数据误差 | candidate raw SSE 严格低于 source raw SSE |
| 身份 | 精确 dataset、source head、candidate head；数值结果 DENY_ALL |
| 首次单行运行 | checks=1，rows_started=1，rows_completed=1，head_evaluations=2 |
| 成本保留 | prepared 与 update cost 指向同一次 runtime attempt |
| 精确重放 | 新 checks/rows/head evaluations/elapsed 全为零，原结果与保留行字节不变 |
| 物理链路 | 同一真实两矩阵、原输入、实际授权、WAL cold readback |
| 发布边界 | 同一候选的真实 prepare/publish/readback；旧代 batch 被新 head 拒绝 |

Linux 顶层测试数仍为 11：10 项 owner 控制及 1 项原 Native 实际组合；本次将双门检查加进原实际组合，没有增加第二次 teacher capture。

待统一固定源上的原生命令：

```sh
just test -p codex-hepta-agentd --test native_q24_encoder
```

本分支未运行 Rust 编译、测试、fix/fmt 或新 CI。既有旧源测试结果不能归到这个提交。应由唯一资格队列对最终组合 source 执行；必要测试完成后，按仓库要求做最终 fix/fmt，不以修订前的结果冒充修订后已测试。

权重和 teacher 终态是明确的组件夹具。本次关闭的是可验证组合源码缺口，不证明预训练能力、独立效用、收益、普通 CLI 已安装 provider，或原四 seed 云训练已经结束。
