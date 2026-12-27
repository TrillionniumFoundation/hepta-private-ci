# 尺度扩展源码

本目录是在已冻结 0.1B Prediction residual 数值实现之外新增的实验包装与证据汇总。没有改动原 `common.py`、`collect.py`、`fit.py`、`runtime.py`、v1 campaign trainer 或其已有 checkpoint。

| 文件 | 用途 |
|---|---|
| PROTOCOL_ZH.md | 在新尺度真实 DEV 评价前固定的实验范围与资源分段规则 |
| initial_reference.py | 从父 checkpoint 原始初始哈希验证并物化同种子 step0 对照，绑定曝光与归一化 |
| pilot_resource.py | 64 个真实 TRAIN 窗口的资源测量；该块保留为正式 cache 首块 |
| count_parent_net_changes.py | 父 selected64 的 Blocks/Input 对精确 step0 的逐元素数值净变化；与独立父审计源码相同 |
| aggregate_scale_v2.py | 三个尺度均完整后，从已有收据汇总全部 72 个候选、基线、对照和成本；不会打开逐行数据或执行训练 |
| stage_scale_receipts.py | 远端部分完成证据打包；相关远端作业终态尚未取得，不能据源码存在推断打包完成 |
| recover_stage_delivery.py | 本地恢复后的原件完整性校验及分阶段报告构建；仅读取收据和独立父净修改审计 |

目前本地分阶段报告可在仓库根目录执行以下命令重建。它验证 `RECOVERY_PROVENANCE.json` 中每个原件 SHA256，完整复用已验证聚合函数校核 0.5B 双体，并对 1B 未完成范围作显式限制。它只重写新分阶段汇总与 manifest，不改动收据、模型或旧阶段文件。

```bash
python tools/hcsn/rsi_stem_20261227/prediction_residual_scale_extension/recover_stage_delivery.py --delivery .
```

远端新尺度目录为 `/home/alex/hcsn_stem49878/prediction_residual_results/paired_0p5b_selected64_v1` 与 `paired_1b_selected64_v1`。大尺度使用 step0 对照，不能称为 head-only64；100M 对照来自已有 head-only64，但已核验其 Body/Input 与 step0 逐张量一致。

完整三尺度聚合需要所有双体的 `runtime_verification.json` 已具备。1B 初始体和完整 GPU 核验没有完成前，不运行聚合器主入口生成所谓完整结论。
