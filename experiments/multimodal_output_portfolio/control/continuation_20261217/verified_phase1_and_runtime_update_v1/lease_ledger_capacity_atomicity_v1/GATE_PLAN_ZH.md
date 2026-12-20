# ROOT 正常应用和验证门（本包未执行）

## 应用前

- 固定 preimage：lease_ledger.rs Git 2b70c835242e817fd51ba6eba9d3f1b812483254；lease_ledger_tests.rs Git 27fa9bbbfde2fa936f35da0e4d90a9b9bb272e82。完整 bytes/SHA256 见 PREIMAGES.json。
- ROOT 目标分支这两个文件须逐字匹配；如已有合法后续变更，生成单独合并候选及新身份，不覆盖冻结原件。
- 只应用 proposed/ 两路径及 PATCH.diff。不存在资源 profile、owner registry、host observation、限额、测试 deadline、retry 或 UNKNOWN 任务状态的外部修改。
- 本包 root AGENTS 原文身份 faa57cc0db48123e1011f1eb47692cd3bbbcfc3a；这些目标路径没有嵌套 AGENTS。实际分支若有新规则，ROOT 以真实分支为准。

## 具体门

以下命令仅是 ROOT 的执行计划：

1. 在隔离工作副本正常应用两文件 patch，核候选完整 postimages。
2. just fmt。保存格式化后的新 source hashes；不覆盖本包原静态身份。
3. just clippy -p codex-hepta-fleet --all-targets。
4. just test -p codex-hepta-fleet。保留所有原 tests，不跳过、删改或延长测试 gate；六个新增 unit functions 应在真实枚举中出现并正常执行。
5. 保存 normal command receipt、退出码、完整 stdout/stderr、tests 的 pass/fail/skip/retry、最终源码 hashes。未知或失败均保留原状态，不用本包 metadata 检查替代。

根 justfile a215a76cf407ace9715bca39c20497014e7dd4dc 的 test recipe 使用 scripts/run-nextest.py；不得直接 cargo test。此处没有 common/core/protocol 或 Cargo dependencies 改动，不要求扩大到全 workspace 或更新 MODULE.bazel.lock。AGENTS 对大型变更的末尾 just fix -p 和不因末尾 fix/fmt 再重复 tests 的规则仍适用；ROOT 如实际使用 fix，应保留其完整差分和新 source 身份。

## 回归范围

新增六函数 / 十菜单覆盖：

- 当前有效、已满资源的 lease 续期与精确重放；
- exact expiry 和 expiry 后两种成功容量重准入；
- 三条资源轴分别不足时完整 typed ledger 不变；
- 新容量加法溢出时完整 typed ledger 不变；
- Renew / Revoke 的最后 generation 错误原子性；
- 最后一次可表示 Revoke、revoked replay、旧 generation 和 revoked Renew 的原拒绝语义。

最大整数值只作为公开 typed state 的有限边界单测；没有执行网络、远端 probe、故障利用或实际资源竞争。本包测试草稿也不将 host observation 当成真实物理容量测量。

## 编译接线与消费者

原 src/lease_ledger.rs 已使用 cfg(test) + path="lease_ledger_tests.rs"，本包保持不变；没有新 module 或 feature。pretty_assertions 已在 crate 原 dev-dependencies，新增测试返回 Result，不新增 expect/unwrap。

本包完整保全 lib.rs / authority_port.rs / standalone leased bin 的限定消费者证据。FleetAuthorityPort 原调用 issue；本包不添加或声称存在云端 Renew dispatcher。正常库测试即使通过，也不能据此声称 Colab/Kaggle allocation、实际 host capacity 或模型执行已获验收。
