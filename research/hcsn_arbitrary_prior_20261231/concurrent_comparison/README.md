# 任意先验交叉验收复验

此脚本已在离线前完成实际移址验证。规范源码固定于 93652f5b63fef6b57266189c2afce215d990b456，协议绑定三个规范源码 SHA-256 与完整参考归档；不同源码应明确拒绝，不能冒用本轮资格。

```bash
python -B cross_validate_arbitrary_prior.py \
  --canonical-root /path/to/canonical-checkout \
  --reference-archive /path/to/FROZEN_REFERENCE_V3.tar.gz \
  --protocol CROSS_VALIDATION_PROTOCOL.json \
  --output /path/to/new-result.json
```

已解压归档可改用 --reference-root /path/to/extracted/frozen_reference。输出文件必须不存在；需 NumPy（冻结独立资格模块的原依赖）。

脚本与协议按离线前已回读 SHA-256 精确恢复；移址回执从完整已观察工具输出恢复。原始结果 JSON 尚未上传，已观察计数与原件摘要见 [结果摘要](../CROSS_VALIDATION_SUMMARY.json)。这份说明不把派生摘要替代成原始结果。
