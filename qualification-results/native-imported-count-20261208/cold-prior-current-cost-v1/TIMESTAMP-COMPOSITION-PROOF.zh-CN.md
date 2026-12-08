# 同一个真实 token 包围保护时钟读取

## 原调用与精确改动

原 timestamp 执行 `check_current → clock.now → check_current`。每个 `check_current` 本身又执行真实 `verify_use → Memory clock → with_verified_use`，合计七次保护时钟读取。期间没有业务正文使用、pipe I/O、模型运算、外部回调或更新。

新私有 `current_token_and_time` 执行原始 `verify_use`，比较 opaque token 中的完整 lease 与本 owner 保存的实际 lease，再读取原 Memory 保护时钟并检查保守的整数秒有效期。timestamp 随即通过原 `with_verified_use` 消费这个同一 token，并返回上述实际时间。共两次注册表时钟读取及一次 Memory 时钟读取；如果二者是同一实际时钟，仍是三次独立的真实读取。未从调用者接受时间、grant 或布尔证明。

普通 `current_token` 只丢弃新增返回的时间部分，调用顺序、错误与检查条件保持。`check_current`、`admit_pending`、源 cut 观察、Replay 门、SQLite writer exclusion、trust/evidence 验证、Artifact 读后时效门以及传输循环逐次检查均未改动。

## 使用条件为何仍成立

设固定保存的完整实际 lease 为 L。初始 token 来自真实 registry `verify_use`，不是结构体重建。Memory 时钟读取时要求 token.lease=L 且时间小于原 material 保守到期时间。最后 `with_verified_use` 重新取得真实 owner fence，并在等待 fence 后读取注册表自己的时钟；原 `validate_live` 检查 authority epoch、revision、binding、撤销表、当前 registry 中的完整 lease 相等、尚未生效及到期条件。它先释放 fence，再进入只返回已选时间数值的有界闭包，没有持锁执行外部 I/O。

因此在 Memory 读时钟之后、最终 token 消费之前完成的撤销、替换、epoch 变更或注册表时效失败仍会拒绝返回。Memory 与 registry 使用不同 Clock 实例时也没有把二者偷换：前者仍实际读取并校验 material 的保守到期，后者仍由原 registry 在最终门检查其真实 lease 时效。返回时间只是原时钟的观察值，不能转换成未来权限。

这里证明的是明确使用边界上的条件保留，不是逐故障轨迹等价。被删除的中间重复观察若恰好采样到瞬态错误，旧程序可能拒绝而新程序不会采样那一次；没有声称观察所有瞬时状态。保护时钟自己的失效、回滚和超龄策略没有更改或缓存。

## 可证伪的检查

新增测试包装真实 `HostAnchoredAuthorityClockV1`，先读取它的真实值，随后在同一调用内通过原 administrator 实际撤销 lease，再将原时间返回。wrapper 不伪造或平移时间。测试要求真实撤销回执存在、hook 确实触发，且 timestamp 的最终错误必须是撤销；任何泛化失败不算通过。正常返回还必须落在相同真实时钟的外层前后两次读之间。

性能和真实完整正链仍由下一次原生运行判定。本文件不宣称 PASS，也不改变任何预算。
