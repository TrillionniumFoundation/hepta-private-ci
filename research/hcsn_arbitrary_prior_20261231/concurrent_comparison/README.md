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

脚本与协议按离线前已回读 SHA-256 精确恢复；移址回执从完整已观察工具输出恢复。原先两份结果 JSON 随临时工作区丢失，原摘要继续保留，不将其重构为原件。2027-01-01 已用未修改脚本、协议和 SHA-256 绑定的源码完成新执行，完整原始输出见 [REPLAY_RESULT_20270101.json](REPLAY_RESULT_20270101.json)：17 输入、16 个共同准入案例、122 状态通过，29 输入摘要保持不变。当前 main 7ef551bb 的三个规范源码与被验证版本逐字节一致。新执行约 0.736 秒墙钟；这是本地复验，不继承云端或 native 资格。历史与新执行分别见[结果摘要](../CROSS_VALIDATION_SUMMARY.json)。
