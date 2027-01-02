# LocalAttempt V1 四份 Rust 草稿独立静态审查

## 结论

在“独立 research 下的 std-only 记录验证与编码原型”这一范围内，未发现必须阻止保存该候选的类型、记录状态或 wire 编码缺陷。这个结论不是 Rust 编译、测试通过或生产接线证明。本次没有运行 Rust、fmt、native 或模型调用，也没有改动四份冻结源码。

审查基线 main 7e675161a3c9c8c3b7985389c7c63d41de622323；适用 AGENTS.md 的 Git blob 为 faa57cc0db48123e1011f1eb47692cd3bbbcfc3a。代码当前不进入 hepta-neuron，不注册 Cell V1 journal tag，不改变原 CellExecutionCostV1 七字段编码。

## 精确审查对象

|文件|字节|Git blob|SHA256|
|---|---:|---|---|
|local_attempt.rs|9652|2acf9dc1d2ed7c60f8041e63258388ab5c03bb21|eba27baf10af26344f244091469605b8b5f213624d122deaa2be3b69199712a2|
|local_attempt_codec.rs|4409|f687c65bdeb23cc8de70e44361d75ab52ee9dfb8|e919419842de8989cdcd003c2562d2edba8bcdccbe56b7a5d4d0dd6c3d115a0c|
|local_attempt_tests.rs|12520|77fc926cbb80c5ea45b92ccb6908433fa33d933f|72efdc39ed0703c4ddeee1b7e014190f42f90c4a1d3adfd9c0f69d71142fbae9|
|verify_local_attempt.rs|128|557bff17c0bf809d86b45bf183b77b2160b0c0f3|966d00560f1713489091d9363ae5ee28345c490b18cd7799bfcc481fecc12cda|

以上均直接读取 Git immutable blob，再与 /tmp/hepta-local-attempt-d053-r1 的本地字节计算 Git blob/SHA256 对照一致。哈希检查不是行为测试。

## 记录与身份边界

LocalAttemptLedgerV1 固定 scope、owner_epoch、accounting_manifest，entries 私有且最多128条。Key 不含这三个上下文字段中的 scope/accounting_manifest，但 record 先比较固定上下文，所以不能在一个 ledger 中通过改变它们新增同 key 身份。

Intent 的 subject 是四种有字段枚举，phase 从 subject 导出，避免独立 phase 字段与 subject 不一致。记录相同 key 的新 intent 时比较完整 typed intent；Observation 也重复完整 intent 并与原记录整体比较，request、artifact、numeric_profile、reservation、clock_domain 以及所有 subject commitment 都在比较中。没有按部分字段绑定的松脱。

Observation 必须晚于原 Intent；未知 intent、上下文不符、完整 intent 冲突或证据为空时不会插入或覆盖记录。相同观测返回 Identical，不累计另一笔费用。不同 outcome、evidence 或 usage 的观测不能覆盖已保存观测，包括 Unresolved/Unknown 之后的“补成零”或“补成已完成”。

需要明确的语义：key 是 (epoch,intent_id,phase)。四阶段测试明确重用同 epoch+intent_id 并产生四条记录，因此 intent_id 实际属于 phase 命名空间。这个实现不保证 epoch+intent_id 跨阶段唯一，也不证明不同 phase 的记录来自不同物理调用。文档中的“one owner-issued invocation identity”应连同完整 Key 理解；后续原 owner 必须明确 phase 绑定以及跨阶段原调用关系，不能从当前记录幂等推出执行 exactly-once。这是接线边界，不是要求把当前四阶段测试改成错误行为。

## 未知费用、聚合与恢复

pending Intent 没有 Observation，每个 metric 都计入 missing。Measurement::Unknown 与 Measured(0) 有独立表示与独立 wire tag。Returned 不自动补齐任何 metric，Rejected 不自动退款；Unresolved 仍可保留实际已测量部分，这与“结果未知”和“所有资源也必须未知”两个问题的区别相容。

Wall/CPU/调用数/输入输出字节使用 checked_add；溢出返回 Arithmetic，原 ledger 不变。AttemptPeakBytes 取单次 peak 最大值，不错误求和，也不宣称它是整个流程的同时占用峰值。任一参与项未知时 complete 为 Unknown，known 只保留已知部分。

空 ledger 的 complete 返回 Measured(0)，只表示已登记集合为空，不能证明四阶段都已实际执行或没有漏记。完整性仍需原 owner 的 episode/prefix 与持久日志保证，当前非零 digest 验证不提供这项证明。

record 返回 Added/Identical 都没有执行函数或授权能力。缺失 Observation 的恢复只会恢复 pending 记录，不授权重试。sealed Unknown 不能被静默补写；文档要求未来独立版本化 adjudication，与当前实现一致。

当前 ledger 只有内存 BTreeMap，codec 只有单条记录。没有 fsync、事务、顺序见证、partial-tail 恢复或崩溃窗口关闭；prefix replay 单元测试只能说明给定完整记录序列的重建语义。任何“durable exactly-once”“跨进程无重复扣费”或“已接入 NDU 预算结算”的称呼都超出此候选证据。

## Wire 编码

Intent 长度精确391字节：magic/version 5、kind 1、三项 identity 96、phase 1、三个 subject slot 96、六项 commitment 192。Observation 长度526字节：再加 outcome 1、evidence 32、六个17字节 measurement。

decode 在读取前限制总长度并检查 kind/length 配对；拒绝未知版本、未知 phase/outcome/tag、尾随字节、短记录，以及非 Candidate 的第三 subject slot 非零。Unknown 只接受 tag0且raw0，Measured 仅接受 tag1并完整保留u128 little-endian。Reader 使用 checked_add 和 slice.get，未发现不受控索引或截断数值路径。

此 HCLA/V1 格式没有注册到现有 Cell journal，也没有内层校验和/签名。完整性与认证必须由未来外层原 owner journal/witness 提供，非零 evidence 不等于已验证见证。

## 测试源码与未完成资格

10项测试源码覆盖四阶段合计、拒绝/未决费用、pending重放、完整 intent 字段变异、sealed Unknown、重新标记/计价拒绝、缺 intent/evidence、容量与u128溢出、每个完整记录前缀、严格 wire 与完整u128往返。多处比较整个 ledger，可检查失败路径不发生状态突变。

本次没有执行这10项 Rust 测试，也没有把作者的 Python 关系模型当作 Rust 结果。实际 qualification 仍需固定 Rust/toolchain 与明确 edition 的编译和运行；生产采用时还需原 owner 的持久执行意图、度量来源、完整性、授权/预算和恢复接线。外部 fixture 的 synthetic 11/17/23/31 等数字不是实测 Cell/HIA 成本。
