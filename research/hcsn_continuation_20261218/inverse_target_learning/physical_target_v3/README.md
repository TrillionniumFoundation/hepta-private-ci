# Physical-target V3

这是针对 V2 固定 raw 射线撞到参数盒边界的独立研究模块。它保留 V1/V2 文件，使用解析物理 Jacobian 与 margin LP 选择可行物理目标，随后解 protected encoder A 更新。它使用导数和约束优化，不使用 loss BP/autograd。已知物理目标不需要物理逆辨识。

- 理论与限制：[THEORY_ZH.md](THEORY_ZH.md)
- 冻结协议：[protocol_v3.json](protocol_v3.json)
- 源清单：[FROZEN_SOURCES_V3.json](FROZEN_SOURCES_V3.json)
- 非科学序列化资格：[QUALIFICATION_V3.json](QUALIFICATION_V3.json)

正式执行必须等冻结文件发布远端并获得 root 的执行授权。发布前仅完成源检查和序列化资格。正式调用为：

```bash
python -B research/hcsn_continuation_20261218/inverse_target_learning/physical_target_v3/run.py \
  --protocol research/hcsn_continuation_20261218/inverse_target_learning/physical_target_v3/protocol_v3.json \
  --manifest research/hcsn_continuation_20261218/inverse_target_learning/physical_target_v3/FROZEN_SOURCES_V3.json \
  --source-commit PUBLISHED_40_CHARACTER_COMMIT \
  --output research/hcsn_continuation_20261218/inverse_target_learning/physical_target_v3/results/run_v1
```

输出目录不得已存在。每个 candidate 使用单独不可变 NPZ；其中 `record_json` 为 JSON Unicode 字符串，其他键为数组，可用 `np.load(..., allow_pickle=False)` 读取。case `summary.json` 是含 SHA-256 的完整 shard manifest。失败、负对照、不利 heldout 和全成本都保留。

当前面板沿用 V2 已见的 15 个开发 case，不是未见数据上的独立确认。正式结果尚未产生时，不得把目录存在或序列化资格当训练成功。
