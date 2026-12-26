# 预约 Stage B：固定草稿独立审阅

本次审阅对应 `/tmp/hepta-input-reservation-writer-b-5362` 的七个 Rust 文件，以 `DRAFT_SOURCE_MANIFEST.json`（SHA-256 `86d150886cc8fbcd1181fca4ac88f1f01819d6fad3f537169f5c684ad28113dd`）为唯一输入。审阅时这些文件尚未执行原生格式化、编译或测试。本文不赋予其 native 资格，也不改动 Stage A 正在运行的测试输入。

## 结论与实际范围

完整阅读新增 writer、historical 查询、context 编码提取、公开接口接线和八项测试后，未发现阻止进入受控 native 资格流程的 P0/P1 问题。原 `LedgerWriter::commit` 及后续代码与草稿父逐字节一致，原 witness、文件锁和 backend append 路径没有被复制或替换。七个文件的大小、SHA-256 和权限均与冻结 manifest 一致；复核结果见同目录 `SOURCE_REVIEW.json`。

本次实现的是原 writer 对签名预约的认证追加与 fresh ACK 区分。它不连接真实 worker，不认证另一个 owner 的 capture/RunStart 声明，也不授予训练、模型采用、FinalUse 或奖励权限。

## 认证与编码

新签名使用独立的 `hepta.learning-ledger.production-input-reservation.v1` 域，绑定 record/episode、完整有界 context、预期信任分发 digest 与 generation。后两个字段不能仅由 verifier 的 signer 集合 digest 代替：相同 signer 集合可以被 root 重新分发为另一代。writer 在追加前比较实际 backend binding、实际 objective 和当前已激活分发身份，随后通过原 Generator verifier 验签。保存的 Generator、controller、credential、key、scope、epoch 和 evidence digest 都从该验证结果及原 evidence 导出，不信任调用者提供认证 metadata。

对 tag 10 的 context 编码段进行了独立文本提取比对；新 `encode_context` 的字段、字节宽度和顺序与 Stage A 原编码段完全相同。Generator 认证尾段也逐字节一致。原 record 结构校验被拆成 context 与认证 metadata 两段，但 header 错误优先于长度和 digest 错误的语义仍保持。原 tag 0–9 的 codec 文件不在本次修改范围内。

context 中的 canonical authority epoch 与 Generator 信任 epoch 属于不同 owner，当前实现正确保留二者，不强制数值相等。前者的真实性仍须后续 Agentd 桥从原运行对象核实。

## fresh、重放和未知状态

fresh 构造点只位于 `append.disposition == Appended` 且后置条件全部满足的分支。它要求追加前原协议认定 witness lag 为零、签入 predecessor 等于原 head、序号恰好递增一次，以及追加后实际 backend frontier 与独立 witness 完全一致。fresh 类型的字段私有，没有 Clone、Copy、Deserialize 或公共构造器。

这里复用原 `validate_witness_state` 很关键：合法新建 segmented ledger 的 segment 0 与 pristine witness 的 None 是原协议接受的空初态，不能用简单的整个 frontier 相等替换。追加后的实际 frontier 则严格相等。对应第八项测试使用真实 segmented 文件与 witness 构造该初态。

exact replay 一律返回 Historical，包括 ledger 已提交、witness 失败后补 ACK 的原请求。原 commit 的 lag=1 限制仍只允许最后一条 exact replay；其他新事件不能穿过尚未解决的原提交。任何 commit 或后置检查错误都不生成 fresh 对象，也不声称持久写入已回滚。

fresh 对象只能证明构造时这个 writer 的一次新预约 ACK。未来 Stage C 消费它时，仍需核对同一个 writer/原 sink 身份、当前运行生命周期与权限、真实 fresh RunStart、原 capture ACK 和实际 worker 调用；先拿到 fresh、随后撤销或变更生命周期，不能凭持有旧对象绕过这些检查。

## 历史查询

新查询复用原私有 `historical_record` 与 `historical_receipt`。它核对原类型、predecessor、实际 ledger binding、原 Generator role/principal、新 payload digest，以及由完整原 evidence 重算的认证摘要。构造预期 record 时保留原认证身份，同时用请求的完整 context 与分发身份做 exact event 匹配。最终必须由原 core prepare 返回同一记录的 IdempotentReplay。

查询不调用当前 verifier 重新授权，不 advance witness，也不生成 fresh。这使签名后来过期、信任轮换或源记录撤回仍可保留原事实，同时新签名不能冒充旧 evidence。poisoned witness 不构成可读的历史证明，仍需先走原文件恢复。

当前 ACK-only recovery 的事件集合没有被放宽。若原证据已过期或撤销且预约仍未被 witness 确认，正常 current-verified append 不能补发权限；历史查询只能报告事实，不能恢复 fresh。后续若增加专门恢复协议，应保持“只确认原事实、永不重发执行权”的边界。

## 八项草稿测试的区分力与限制

测试复用原 production/historical 的实际文件、root-signed trust、签名 helper 与 persistent-state 读取。覆盖首次 fresh、exact replay 与冷恢复只读；真实只读 witness 导致 ledger-success/witness-failure；lag=1 时拒绝其他新请求；exact retry 补 ACK 仍 Historical；27 个请求字段变更不能复用旧签名；错误 role、签名和有效期；同 signer 集合的新分发代次与随后撤销；永久 episode 占用；旧 Decision 与预约双向竞争；segmented 合法空态。

断言比较原文件、witness 与投影状态，避免只检查一个返回标记。源码中的测试 key、输入 commitment 与时间都是明确的资格夹具，不能当作外部用户授权或实际物理 worker 执行证明。测试结果目前未知，必须在固定源上执行原 `just test -p codex-hepta-learning-ledger`，并保留任何首次失败。

## 下一步要求

先映射到 Stage A 实际通过的源字节，再冻结本阶段 native 候选。初始格式化/Clippy 的任何变化应单独审阅，随后运行 Learning Ledger 包测试；最终 fix/fmt 后核对通过输入字节不变，不重跑测试来掩盖最终变化。原 Agentd integration 的 missing-pretty-import 修复属于 A 的单独输入修复，不能在 B 的父身份中漏记。

本审阅不建议为 future worker 构造空 callback 或泛化 consumer trait；生产闭环应把新的私有 admission 放进现有真实 worker 闭包，并由真实返回结果继续生成后续 Decision 证据。
