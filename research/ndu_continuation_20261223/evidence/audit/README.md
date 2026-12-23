# 审计与独立机制核验原件

主线固定在 `17568f4011b1947a3731dbc764689244b6ef0ac5`；本轮后续 `ls-remote` 复核仍为该提交。完整 Git 叶路径为 18,322 个。`repo_audit_17568f4_inventory.json` 保存顶层计数、Hepta crate 及 HIA 路径清单；审查范围是全路径盘点加相关实现调用链，不是全部路径的逐行正确性证明。

原数字双输出资料来自 `c11481263abbf48c01b4b5ae5c928df5b2810f0b` 的 `research/ndu_completion_20261219/joint_control_digits_20261220/evidence/hepta-ndu-joint-20261220.tar.xz`，SHA256 为 `fcf44c688d7127e9b4605a51db3761663e6fc169346b2e89103823b06008c11b`。

## 保存的检查

- `joint_digits_failure_decomposition.json`：24 个 split×seed×arm 的完整保存分数分解。`../../analyze_baseline.py` 是加入路径参数的可移植重现脚本；重新运行后所有 24 个数值记录与初次诊断完全一致，脚本摘要已经更新。标签知情的初始路线选择仅作事后诊断，不是可部署策略，也不是全部历史自适应策略的上界。
- `numpy_replay_identity.json`：旧指标、17,256 张采样图像及 actor 概率的数值回放核验。原归档未包含巨大 terminal-law 缓存，本记录没有声称比较不存在的缓存。
- `numpy_rollout_identity.json`：1280 条 selected-path 的真实执行核验。
- `continuation_review_checks.json`：V1 冻结后续策略的根标签和五路线成本独立枚举。
- `SOURCE_REVIEW_V1.md`：V1 审查时的完整意见；其中封存策略对象绑定、响应误差诊断、image_count 命名问题已在正式执行版本 `9b0495cb42b13068b5ff451d719f952c32cf27d3` 修复。`../v1/analysis_summary.json` 对正式版本另行验证了源身份、选型和全部结果。
- `SOURCE_REVIEW_V2.md`、`continuation_v2_review_receipt.json`：V2 的 token bank 索引、独立 root 目标以及 300 条真实权重路径的核验。该审阅只使用训练输入，没有作策略拟合或验证/测试选型。

V1 与 V2 的原始研究结果分别保存在兄弟目录，不用后续修正覆盖先前负结果。数值容差只用于所列浮点回放检查，不是全部状态上的统计误差上界。

## 重算原负结果分解

先验证并解包上面的固定归档，然后从仓库根执行：

```bash
python3 research/ndu_continuation_20261223/analyze_baseline.py \
  --bundle /path/to/hepta-ndu-joint-20261220 \
  --output /path/to/joint_digits_failure_decomposition.json
```
