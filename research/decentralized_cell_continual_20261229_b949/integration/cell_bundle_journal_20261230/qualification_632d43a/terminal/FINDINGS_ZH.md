# Journal r2 原生资格终态

唯一执行：source `632d43a2af72fd64e4f49383751bd2323b2196fa`，tree `4a1221f9ef08547a4e8c369a407ebe1f7fe5a2b2`，parent `04c4b740a34e294cb0353386d0b2427889efffdc`。GitHub run52917041304/job163827955509/attempt1，2026-12-31T06:49:53Z completed/success。

## 实际结果

原 `just test --locked -p codex-hepta-learning-artifacts --lib cell_parameter_bundle_journal --test-threads=1` 完整执行13个固定测试，13 passed、0 failed、221 skipped，nextest Summary0.075秒，整个命令13.290860486秒。13个完整名及原始顺序保存在 `original/01-bundle-journal.cases.json`，与同源命令收据及8382字节原日志绑定。测试前后源码clean且身份相同。此轮编排12个Python控制也实际通过。

随后原授权顺序scoped just fix与just fmt --base1c8均返回0；没有后测。后处理产生118653字节patch，SHA256 c3c739a9ac0604a713473b79c5d434b8e32c9fcf04c4bbfac977e3aa2cf180a0，共11路径（7个journal模块/测试、crate lib、旧owner_snapshot_reuse_tests、2个资格Python）。本提交完整保留原patch及SUMMARY内改变后字节身份，尚不将这11项全称为仅格式；语义和最小集成差量另审。修改后源码没有继承已测632d的资格，未补跑测试。

原525执行的12pass/1fail保持不变；本轮生产差量仅把非法fixture StableId字符串改成合法的operation:other-scope。没有修改生产拒绝门，也没有再次运行525对象。

## 原件和核验

原artifact18310542123 ZIP38506字节，SHA256 9a0c73eff33668af2c16732f37f6495c32deaf12d9fbbbc210f3d7650fb85b1d，18/18成员CRC及完整原字节/SHA/Git blob已核验。完整job log142035字节，SHA256 d32feb4662c3c14c9bb7a707ba24b74896c0d8043d699855c37ddcff57b3b581。命令收据的source/tested/run/attempt及日志字节、cases对原命令的关联、fix/fmt各自原日志已逐项核对。

先前离线前reader误把cases.json当成具有独立run字段的命令收据而断言失败；该reader失败不改变CI结果。环境重置后从同一原artifact重新读取，V2 reader按原schema_version区分命令收据，并通过对应命令绑定cases；未重新执行科学或Rust作业。首次reader错误的对话记录仍保留，丢失的本地reader临时文件没有被伪称已归档。

## 严格范围

这是原bundle owner的完整publish请求、expected-head和receipt在真实文件/witness上的冷open回放、失败与拒绝控制。不是两owner整体恢复，不是断电物理实验，不证明Memory授权/跨进程opaque observation恢复，不改变CJ03/Temporal split等既有边界。
