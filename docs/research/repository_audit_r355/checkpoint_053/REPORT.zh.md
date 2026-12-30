# 固定 85f 语义审计 checkpoint 053

本包新增3件 canonical Rust全文：lease_lifecycle、Windows retained-directory持久化、crate lib。累计458新读+385精确继承=843/29670；hepta/src595/917，剩322。固定快照和父052保持不变；支持测试原文单列而不计入canonical增量。

## 真实边界

租约owner保存真实文件，但仅记录issue/renew/revoke意图及可信调用者观察；它没有动态provider dispatch。Windows路径通过既有私有目录/子文件helper保留句柄并sync，Unix路径是完整写入→file sync→rename→parent sync。lib明确区分metadata DENY_ALL与另一个HTTPS授权入口。这些能力不是模态生成器，也不提供NDU质量/时钟校准。

## 三个具体闭合项

1. 读取上限8MiB，但写入没有同一总字节上限。65536行和每lease16KiB并不能保证整个序列化registry可重开。应在任何替换前按同一总字节帽拒绝。
2. rename已成功、目录sync失败时，磁盘可能较新而self.state仍旧；实例没有故障隔离，后续mutation可覆盖未知提交。reopen也只读不补屏障。需保留不确定性并在同文件/父目录恢复后才继续。
3. 同lease可有prepared renew和revoke。先接受revoke再收到早先renew观察，会重新写Active，缺少意图generation/当前state/观察时间顺序约束。这里是metadata状态机反例；不能据此宣称独立FinalUseAuthority已可被绕过。

242行现有测试全文附包；它们仅覆盖单操作Unknown、重开、expiry等，0执行。另一个checkpoint051的AuthBus host修复由Root新指派SOURCE_ONLY准备，本包不混改它。所有旧负结果与gate状态保持。0 H/ref/test/compile/model。
