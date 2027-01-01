# 已完成 c10 的回执来源准入

新 r4-c10 在正式 Colab 上仅执行一次，随后 `COLLECTED` 且所属 runtime/kernel 已释放。原 v4 exporter 正确拒绝了未预先固定的新 runner SHA，因此原顺序控制器停止，c11..c19 尚未派发。这里保留原拒绝，并单独准入实际已安装的固定来源；没有重新运行 c10。

## 指定来源与不变合同

原 adapter/runner 为 `6bad4f2e… / 4a235a8f…`；实际注册 release `private-upload-diagnostics-v1` 为 `ec12ada34cd268bc501ff94ebe28d8f49cc50bd624cdb7c723b14ce77447507d / e4d0b7b95735c95ee621e5ff6f69918199dd24bb688cc7f939734fe5efb1d34f`。完整源码与差分已由主审和独立同行静读；`Ledger.submit`、`Engine.submit`、`Engine.run` AST 完全相等。adapter 增加的是上传异常的有界元数据记录，runner 只改绑定的 adapter SHA。请求身份字节实际变化，不能称为相同请求；导出器仍必须核实际 ledger 的原 payload 摘要。

新 exporter 只替换两项固定 adapter/runner SHA，其余全文与旧版相同。它不自动接纳未来 runner 更新。原九角色 verifier、全部科学代码、输入、风险预算、精确支付、候选控制与最终质量门没有改变。原 exporter、旧 driver 的失败及第一次分配退休记录仍在。

导出的 dispatch payload 明确为从原单条 ledger 与已审 `Engine.run` 字典重建；`original_dispatch_payload_file_exists=false` 限于已审适配器的原工件合同和当前可得证据，不表示进行了全盘不存在性搜索。

准入协议 SHA 为 `620d965db8f6d35d4cf8d1bd2322180a339a54aa14b9814f180005026a4f05f5`。主审确认 11 项源长度与 SHA，同行结论 SHA 为 `9ba9215c453e8e011840e0559783c11f57786768d9159791cfe5524eac9e02c1`。

## 实际恢复结果

只对原 adapter job `71f6ea32-1446-42be-bf11-d8f7c61c02a2` 执行一次新 exporter，再执行原 `verify_construct_batch.py`。该元数据作业 durable exit 0；没有 provider 调用、Actor、LP 或 DP。原科学工件仍是同一次云执行输出。

原 verifier 通过全部必需身份与回执门：16 项 OPTIMAL；48 个 eta requested/returned/verified；16 次原固定路径前向。新增 Actor、Bellman max-DP、world 均为 0。`VERIFIED.json` 原字 3038 B / SHA `11a5b6cab77710d03dab4c4f0f50c2968d074867ecc8008f0b61d9b22d5ec4e7`；完整来源记录和元数据完成回执在 `completed_c10/`。

至此原 first160 加本批共 176 项构造已完成完整回执核验。剩余129的 driver 从 c11..c19 开始，沿原 v4 请求映射和输入，不重新遍历 c10 科学入口。审计 driver 只替换 exporter 路径与 pin，仍须等待全部305 GLOBAL_SEAL。所有 UNKNOWN 均停止相应派发并只恢复原身份。

这不是全305质量通过、独立律通过或生产 NDU 准入。真正的收益/风险结论仍以随后全部封存、20批独立审计和原有界聚合为准。

## 完整来源包

[Hepta_FixedC_CompletedC10_Receipt_Source_Amendment_V1_20261221_0b80.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-148f665ce8f8819190d037487c7c176d_8da960a3c0b48191a74898256d846263&account_id=personal)，68,683 B，SHA `ce1fe816cf3bc776da19052729c220e54739954ad5553a0ed5b0dfe9b745155f`。该包冻结于元数据恢复前，保留完整11源、实际release代码、差分、主审准入、同行审查及旧拒绝；恢复后的单独原字回执与原科学工件继续进入完整执行归档。
