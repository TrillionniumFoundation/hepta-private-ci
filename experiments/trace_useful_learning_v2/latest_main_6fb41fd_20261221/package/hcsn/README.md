# HCSN main@6fb 只读审计交付

固定来源：TrillionniumFoundation/hepta-private-ci@6fb41fddbb9edfe4cadf98ae42bd99bb59107c6f。

- [AUDIT_ZH.md](AUDIT_ZH.md)：正负结果、4D训练与166梯度资格、共享32回归失败、成本及复现pin缺口。
- [CODE_LOCATIONS.md](CODE_LOCATIONS.md)：关键源码及本轮实际审阅范围。
- [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json)：38原字文本的Git blob、字节数、SHA256、URL、review_scope。
- [SOURCE_BINDING_CHECK.json](SOURCE_BINDING_CHECK.json)：12项source pin，其中2引用同一失配training_common.rs；历史输入另列。
- [BINARY_AND_ARCHIVE_BINDINGS.json](BINARY_AND_ARCHIVE_BINDINGS.json)：大模型/数据/归档不内嵌，仅保留原记录身份，不称本轮重新获取。
- [SNAPSHOT_VERIFICATION.json](SNAPSHOT_VERIFICATION.json)：实际文本身份核对结果，passed不表示训练或全部复现gate通过。
- [verify_snapshot.py](verify_snapshot.py)：标准库文本身份检查，无实验模块导入、模型、solver或编译。
- snapshots/：按仓库路径保存原字文本。
- PACKAGE_MANIFEST.json、CHECKSUMS.sha256：包内完整性清单。

没有修改生产树、publisher、旧Mac包或历史协议。没有新训练/性能数据。38快照Git blob全部重算相等；当前checkout与v3/v4 source pin失配保留为新发现。后续原版本恢复另交独立工件，不修改本包。
