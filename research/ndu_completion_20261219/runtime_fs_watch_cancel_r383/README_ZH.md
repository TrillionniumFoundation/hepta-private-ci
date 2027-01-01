# FsWatch 发送等待取消 SOURCE_ONLY 候选

本包修复真实 fs/watch worker 在等待通知排队或 write acknowledgement 时不观察自身 terminate_rx 的缺口。当前基点 b6f389a4f765fa3265dd72920c5fb3b3480e3497 的完整 before 与研究头 5ca64cc3f3f12225d7eb005f73c7c420e455fa49 逐字相同，新测试路径在两头均实际 NOT_FOUND。此适用性不等于研究头依赖闭包通过资格。

唯一生产改变是为原发送 future 加同一 terminate_rx 的 biased select。独立测试文件包含两项真实 OS watch / queue / ack 交错测试；变更合计 125 行（121 增、4 删），两目标文件，无依赖、协议、费用或权限变更。

完整源码、前后像、补丁、规则、normal runner/contracts、直接 caller、回归设计和原始身份回执均保留。FIX/FMT 后不自行复测。正常命令为 `just test -p codex-app-server` → `just fix -p codex-app-server` → `just fmt`，均 UNRUN。当前本地 offline，没有 H、Rust、AST、模型或普通 ref 写入。

本包不替代 stale-completion 修复，不修改远端 output splitting/ACK，也不将其空 payload 现象写成已复现事故。支持文件只按各自实际全文或明确范围审阅，canonical 新增另由独立 delta 及 Root 接合。
