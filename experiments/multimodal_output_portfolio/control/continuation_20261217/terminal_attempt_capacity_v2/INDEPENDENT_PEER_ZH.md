# Terminal attempt store：显式容量 V2 独立静态审阅

结论：本包范围内未发现剩余静态阻断；编译、Unix 回归和真实工程门尚待执行。
绑定 package e8bc35075773406c0652e3a6d971b0e1fa5efd8b；没有执行候选、AST、模型、测试、H 或 ref 写入。

## 1. 实读与身份

全文读取新 store 210 行、tests 153 行、合同 30 行及完整 package。
store 7c76555312dbb385faa2c30f741b1be30088b5ed：11,367 B，SHA256 0c5d1bf14d434b77b7f0ec33051d7cfc580feeafc8ea01991b1a3c3fb980dcba。
tests e7044abe1fb94e311f137b1df6d59b67791c2bf2：7,466 B，SHA256 c3bd6d596ac3887b87847a39eb7d891f94fe803b4f7d107ea853dc7015a4797f。
contract d68e0466c436bd2b93c41b78b1067d0d696ec7d0：2,869 B，SHA256 08ddd25a5e398e1b55aa79ed05ec061928664f2ec3f19db34fc3ebda0c1c19ae。
三件 UTF-8 bytes/SHA256/Git SHA1 均独立计算匹配。
9 个唯一替换正向精确重建新 store，反向逐字恢复已读原 57392214a57562e25d80c586ccd9942eba5b690c。
新 tests 以原 1e602dd26b5cfe5decec41a010a6fd2445beca0e 全字节为前缀，仅追加 42 行；原六叶与 Unix gate 未动。
复核实际 FileAnchorWitnessStore e9e4e7301a7a244c54afc681befd8796b23e496b 的 open 78–134 行；其整份 269 行沿前次实际全文审阅，未把本次局部重读称新全文覆盖。

## 2. 版本边界与原语义

CreateEmpty 仍选择原 8 次/16 条、HPTATJ01 和 v1 witness objective；不会因新增常量默默扩大原文件容量。
只有显式 CreateEmptyV2 选择 16 次/32 条、HPTATJ02 和 v2 objective；现自动 config 尚未改为这个选项。
RecoverReadOnly 先读取实际 40 B header，并核 owner scope，再选择唯一对应的 magic/objective/record 上限；未知头、错 owner 和缺失两历史文件拒绝。
恢复路径没有 create、truncate、append、CAS、版本迁移或重训。实际 witness 的 open 仍保留原锁及 sync_data 行为，不将这类 I/O 费用称零。
journal magic、链 hash 所用 header 与 witness objective 同时分版本；测试只改 journal magic 后，真实 witness 的完整 header 比较会拒绝不一致。
两个独立普通单链接文件、原 Journal RAII 锁、witness 独占锁、owner digest、未知/坏链/partial-suffix 规则均未改。
这依赖既有可信 owner/host 文件保全，不把 metadata 或 digest 升格为签名。

## 3. 容量与保留范围

record cap 跟随文件版本；FRAME_CAP=1 MiB、FILE_CAP=16 MiB 保持不变。
start 原样要求两个 record 槽及两帧最坏字节余量；final 仍占已留槽，append 的实际长度/前后文件长度/原 witness 顺序不变。
16 是次数上限，不保证 16 个最大帧 attempt 都能装入 16 MiB。字节准入可以更早拒绝，合同已明确这一点。
V2 的 32 witness records 处于真实 FileAnchorWitnessStore 的 4096 上限内；V1 的 16 record 边界不变。
已开始但未见 final、完整但未 ACK final、可解析 partial tail、缺失已见证历史仍分别保留原状态；恢复绝不获得新的 writable 权限。

## 4. 新测试的实际证明范围

第一新叶拟在真实私有文件写入 16 对空观测 start/final，拒绝第 17 次；核 magic、两字节 cap、完整只读恢复、原文件不变及拒绝重建。
第二新叶拟对真实 V2 文件只修改 journal magic，验证与保留的 v2 witness 不相容。属于正常数据完整性回归，不运行复现。
两叶没有构造训练收益、CreditBatch、授权或资源计量，也不替代 actual native owner fixture。
旧六叶完整保留，尤其 V1 八次容量断言；本次不是用修改旧断言掩盖容量差别。
尚未编译，未证明外部所有 public enum 穷举消费者的兼容性；正常 whole-crate gate 仍须覆盖实际新增 enum variant 的类型接线。

## 5. 未闭合项

本包没有修改 caller、config 默认选择、durable 文件轮换、恢复后继续写入或历史部署迁移。
同一恢复文件中的原 ID 仍可查询；跨版本迁移/合并历史不是本包能力。
未来明确 caller attempt ID 的新版本需独立审阅。当前正在准备的 aeea160d whole-Agentd 门仍绑定旧 V1 产品源，不能冒充本容量 V2 已测试。
结论限定静态源码和精确差分；没有实际运行结果或全 CellUpdate/全局 NDU 改善主张。
