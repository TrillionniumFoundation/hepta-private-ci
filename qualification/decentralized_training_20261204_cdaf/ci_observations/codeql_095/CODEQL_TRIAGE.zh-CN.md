# 979 条 Rust 与 2 条 Python 告警的证据分组

## 审查结果

**本次原始告警中，没有确认新的生产固定密钥漏洞；两个历史 Python 工具确实保留正则复杂度缺陷。** 前一句只针对这里的具体常量/数据流，不能推导整个仓库没有安全问题。两个 Python 缺陷没有被删除、修复或标成不存在；当前未找到现行工作流/脚本的字面调用入口。

审查绑定 Chain `0952922ecb156c402fcbe12b502f814e95596b95`。head 与 prospective merge `99557de8044901b2f2f7d30c7bc8fc4f638c9396` 均报告 tree `9074b5c95f7fc83556b023218f1e69e4fc17dff5`，前后 source identity 相同，各初始化、分析、保留和 SARIF 校验阶段成功。这证明扫描执行和结果保留，不能把其中的告警解释成零风险。原 artifact 的 `code_scanning_upload` 为 `never`；本次审查也没有提交 dismiss、过滤配置或降低 CI 门槛。

六份输入为 Rust head `15817654247`、Rust merge `15819700320`、Python head `15818287246`、Python merge `15818272609`、Actions head `15817582834`、Actions merge `15818156186`。所有原 ZIP、内层 SARIF 和 source receipt 的哈希见 `INPUT_IDENTITIES.json`。

Rust head/merge 的原始结果 JSON **不逐字相同**，186 条结果含不同 artifact table 索引，结果顺序也有差别。只去除 `artifactLocation.index` 并按完整结果多重集合比较后，979 条结果完全对应。规则、位置、消息、fingerprints、related locations、code flows 均保留。Python 2 条和 Actions 0 条的原始结果列表本身相同。因此这是同一 tree 的两套扫描观察，不是 1,958 个不同 Rust 漏洞。

## 保留真实严重度

原始结果没有直接写 `level`。必须通过 `rule.toolComponent.index=1` 找到 `tool.extensions` 的实际规则，不能把缺少 result-level 的值当成无严重度。

| 规则 | 数量 / 每个 source | 默认级别 | security-severity | precision |
|---|---:|---|---:|---|
| `rust/hard-coded-cryptographic-value` | 979 | warning | 9.8 | high |
| `py/redos` | 2 | error | 7.5 | high |
| Actions 本轮结果 | 0 | — | — | — |

这些分数是规则元数据，不是对每一个调用环境已完成的可利用性鉴定。Rust 消息把 956 条标成 nonce、18 条标成 salt、5 条标成 key；其中 nonce 还包括交易计数、task_id 及测试挑战坐标，不能仅按这个名称决定随机化要求。

## 全量分组，没有按文件名整类排除

| 实际代码作用域或行为 | Rust 数量 | 证据与处置 |
|---|---:|---|
| 当前库/应用源码中的 `cfg(test)` 模块 | 571 | 109 条位于 9 个普通 src 文件的内联测试模块；462 条通过实际外部模块门控链进入测试。 |
| Cargo 集成测试及其显式 helper 模块 | 365 | 确认 package 默认 autotests 和具体测试根/`#[path]` 链；测试调用生产 verifier 不会把固定测试字面量变成正常入口常量。 |
| 当前 examples 自己的 `cfg(test)` | 24 | 逐位置确认测试模块，而不是把所有 example 无条件忽略。 |
| 研究库自己的 `cfg(test)` | 3 | 三份关系实现中的确定性 nonce 向量。 |
| 保留的历史 Rust 测试/成本源码 | 7 | 当前 workspace target 之外的历史源码快照，保留其原字节与研究含义。 |
| 使用前完整覆盖的缓冲区 | 4 | 三处当前 src，加一处 example；具体写入覆盖见下一节。 |
| 明确的错误证明成本/拒绝对照 | 2 | 固定挑战坐标只用于 false-search / FalseTrace 分支。 |
| 研究候选操作计数 | 3 | 各用 nonce=0 测量一次候选操作数，输出明确不授予生产或工作下界资格。 |
| **总计** | **979** | 每条在 `ALERT_TRIAGE.json` 中有唯一 ID、主位置、理由、门控/数据流引用。 |

审查范围包含 109 个 Rust 主位置文件，加上 related/codeFlows 额外触及的 10 个文件，共 119 个 Rust 文件；另有 2 个 Python 文件。为核验门控和 target，又读取并固定了 60 个上下文文件。保留所有 181 个文件的 Git blob 和 SHA256，没有把某个文件夹的名字当成安全证明。

门控证据包括容易遗漏的 `cfg(all(test, target_os = "linux"))`、重命名 `#[path]` 模块，以及 `storage_service/tests → version_tests → version_shard_plan_tests → recovery_tests` 多层链。这里的检查是对这些具体源码作用域的静态复核，不声称实现了完整 Rust 编译器或新的全程序可达性证明。

## 四处缓冲初始化为什么不构成报告所指的固定值

1. [`pq_auth.rs:125`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/0952922ecb156c402fcbe12b502f814e95596b95/trillionnium/crates/trnm-crypto-primitives/src/pq_auth.rs#L125)：下一行 `fixed_spki.copy_from_slice(spki)` 覆盖整个数组。真实 verifier key 在第 123 行已从调用者 SPKI 建立；零数组仅是保存公钥编码的目标缓冲。
2. [`pq_auth.rs:279`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/0952922ecb156c402fcbe12b502f814e95596b95/trillionnium/crates/trnm-crypto-primitives/src/pq_auth.rs#L279)：第 280、281 行写入互补的 prefix 与 suffix 区间，分别为规范 ASN.1 前缀和传入 signing key 的 verifying-key 编码。返回之前所有字节均已写入，而且这是公钥编码。
3. [`public_evaluation.rs:52`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/0952922ecb156c402fcbe12b502f814e95596b95/trillionnium/crates/trnm-mvcc-fee/src/public_evaluation.rs#L52)：先要求恰好 64 个合法小写十六进制字符，再用 `hex::decode_to_slice` 写满 32 字节；`?` 在解码失败时直接返回错误。盐来自保留的输入记录，不能从初始化 `[0;32]` 推断实际盐恒为零。
4. [`llm_zero_gain_round.rs:242`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/0952922ecb156c402fcbe12b502f814e95596b95/trillionnium/crates/trnm-pon-node/examples/llm_zero_gain_round.rs#L242)：下一行 `File::open("/dev/urandom")?.read_exact(&mut salt)?` 成功后才使用盐；失败返回，成功完整覆盖 32 字节。这里没有以零盐作为熵读取失败后的默认值。

因此不需要通过删除初始化、换成不安全未初始化内存或更改密码协议来消除这些告警。也不能据此断言所有调用者提供的密钥、salt 或身份政策都正确；那不是这四个初始化位置能够证明的事。

跨文件路径同样被复核：`release_owner/proof_test_keys.rs` 和 `service_test_fixture.rs` 在 `release_owner.rs:194/220` 受真实的 test+Linux 门控。`cell_sealed_research_next_use_v1.rs:515` 的 seed 在第 516 行由 `getrandom` 成功填充后才派生 SPKI。worker 的相关路径携带测试 `task_id` 到命令 nonce 字段，不能把 task_id 当作自动 commit/reveal salt。其余公钥路径转发调用者 pin，不新建固定私钥。十个文件的独立说明保存在 `FILE_TRIAGE.json`。

## 两个保留的 Python 问题

具体位置为历史目录 `evidence/pon-throughput-continuation-20261104/parent-and-tail/ci/` 下：

- `workflow_wiring_static.original.py:60`。
- `workflow_wiring_static.py:79`。

两处 `test_names` 使用同一模式：

```python
r'#\[test\]\s*(?:#\[[^\n]*\]\s*)*fn ([A-Za-z0-9_]+)\('
```

问题在于外层重复属性组内部的 `[^\n]*` 可以跨越其他 `#[...]`。对于 `#[test]` 后连接 n 个 `#[a]`、尾部不含必需 `fn` 的同一行输入，分组可以按许多不同边界分割；仅完整属性之间的分隔就提供至少 `2^(n-1)` 种候选组合。失败后回溯需要处理这些歧义。这是代码结构上的复杂度问题；本轮没有运行恶意输入耗时试验。

两个函数直接读取完整本地 Rust 源文件，没有输入字节或行长度上限。原版固定历史 scratch 路径，后续版允许参数化重放目录。对历史固定文件重放与接受任意新源码是不同的暴露条件。

在固定 commit 的 `.github`、`scripts`、`formal`、`config`、`trillionnium/Cargo.toml` 中，精确检索 `workflow_wiring_static` 未找到字面引用，命令和返回码保留在 `ARCHIVED_REGEX_ENTRY_SCAN.json`。这支持“尚未发现现行入口”，不排除手工调用、动态拼接路径或未来重新引入。它们应记录为**未修复的历史工具复杂度缺陷**，而不是生产网络服务的已证实 DoS，也不是不存在的告警。

本次不修改历史证据。若未来恢复这个功能，最小工作应放在新的维护脚本：逐行/逐 token 有界提取属性和函数，明确所接受的 Rust 子集，拒绝无法无歧义处理的输入；无需改动旧脚本来重写过去。未发现现行调用者，因此当前没有新的生产补丁可诚实地宣称已经闭合这两个历史缺陷。

## 结果的实际边界

此次完成的是所有报告位置的归因、元数据与源身份保留、真实残余问题分离；没有静默排除告警，也没有把规则成功执行等同于安全证明。Actions 0 条仅表示本次启用查询在该 tree 没有结果。对最终合成的新 commit，应继续保留原 CI 的 source identity 和结果要求；本包仍然只绑定所列固定源码，不能自动授予未来源码相同结论。
