# Native V2 源码准备：fmt / fix 的独立证据

本目录只记录一次已经完成的**源码准备阶段**。原 job 的 authoritative terminal 为 `succeeded / exit 0`，三包 `just fix` 和前后两次 scoped `just fmt` 均返回 0；**本准备 job 没有执行测试，也没有执行专门的 codex helper build**。[RESULT.json](RESULT.json) 中对应的两个布尔字段均为 false，不能把 Clippy 检查测试目标误称为运行了测试。

## 1. 实际源码与准备后像

本次从 `48964c3c2ae8bf56b2996ece042beb378bd0935d` / tree `8c943dad8fd69ac1a3c1a8b422d57121de2d5589` 建立独立检出。准备前工作树干净；初次 fmt 会产生排版修改，因此中间 fix 及末次 fmt 对应的是这份实际工作树，而不是声称全过程始终与未修改的 Git tree 相同。

[SOURCE_BEFORE.json](SOURCE_BEFORE.json) 与 [SOURCE_AFTER.json](SOURCE_AFTER.json) 各保存 493 项源码/构建输入身份。两份清单的路径集合相同，前后只有以下 4 项变化：

| 路径（相对仓库根） | 准备阶段差异 |
| --- | --- |
| `codex-rs/hepta-infer-core/src/native_candidate_completion_tests.rs` | Rust 排版 |
| `codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs` | Rust 排版 |
| `codex-rs/hepta-infer-worker-host/src/native_generation_exact_candidate.rs` | Rust 排版 |
| `codex-rs/hepta-infer-worker-host/tests/native_generation_cli.rs` | Rust 排版 |

完整差异为 [FIX_FMT.patch](FIX_FMT.patch)，**7,958 bytes / SHA-256 `fc6fd3747b2eead814690a521cc196f8f7815ea8db59d1fcb873a81c01363bd4`**，与私有原件逐字节相同。独立复核确认差异为换行、缩进、五个可选尾逗号以及单表达式布尔闭包的外层花括号整理；字符串、注释、条件与断言保持。补丁的独立发布及后续 helper / test 资格应绑定后继的实际源码身份；本目录不会把准备结果升级成后继测试 PASS。

Cargo.lock 保持 `6b84e0ff635464845fe5ce1fd95cedc72f3837bfbc3cd98c2210b3a706392997`。旧 `33136ec68171a7a074135ac307884652deda8ee6` 检出的 HEAD、tree `f13a41c519659c42c23bb6c3d8a63e71a83776ab` 与干净 status 前后一致；这是旧检出身份未变，不是将旧 `331` 测试结论转给新源码。

## 2. 实际步骤和耗时

以下为执行 driver 在每次命令外测得的 elapsed seconds：

| 准备步骤 | 实际命令范围 | 返回码 | 秒 |
| --- | --- | ---: | ---: |
| 初次 scoped fmt | `just fmt --base 33136ec68171a7a074135ac307884652deda8ee6` | 0 | 1.084719032049179 |
| 三包 fix | `just fix -p codex-hepta-infer-core -p codex-hepta-infer-worker-host -p codex-hepta-agentd` | 0 | **263.33868560008705** |
| 末次 scoped fmt | 与初次相同 | 0 | 0.9702238137833774 |
| 差异空白核对 | `git diff --check 48964c3c2ae8bf56b2996ece042beb378bd0935d` | 0 | 0.015268463641405106 |

原记录另外保留 local shared clone、严格 pack 导入及固定 detached checkout 的独立耗时，分别为 3.376842570025474、0.06742845615372062、1.6546598933637142 秒。它们不是三包 fix 的额外内部步骤，不应重复计入该 263.33868560008705 秒。

仓库的 `fix` recipe 是 `cargo clippy --fix --tests --allow-dirty`，此处的 `--tests` 表示检查测试目标，**没有调用测试执行器**。实际 cwd 是独立检出的 `codex-rs`；[PREPARATION_DRIVER.redacted.py.txt](PREPARATION_DRIVER.redacted.py.txt) 是已经执行的准备 driver 的阅读副本，真实原件身份为 6,788 bytes / SHA-256 `ab01c68b643405837ded91887bca7653cc6e297540e4afeebc4e69e5640dcb34`。

## 3. 终态与完整日志

实际 job ID 为 `1a293340098-774e-c2fd`，请求 digest 为 `481df9dd27e886b275200bbf676ff85de7966f73216bc0f61c159f985a8f01ae`。身份来自保留的原始运行/读取记录，不是由本报告新建的运行。

[TERMINAL_STATUS.json](TERMINAL_STATUS.json)、[TERMINAL.json](TERMINAL.json) 与 [TERMINAL_WITNESS.json](TERMINAL_WITNESS.json) 保存实际终态及 witness 的字段脱敏投影，launch nonce 仅保留在私有原件。已在私有原件上交叉核对 job ID、nonce 和 witness 中的 exit SHA；公开 witness 的 exit SHA 仍指原始 exit 字节，而不是脱敏后的文件。记录为无 timeout、无 cancel、无截断，stdout/stderr 均完整、已同步并持久化。

| 日志 | 原始字节 | 脱敏后完整字节 | gzip 字节 | 保留换行数 |
| --- | ---: | ---: | ---: | ---: |
| [PREPARATION.stdout.redacted.log.gz](PREPARATION.stdout.redacted.log.gz) | 8,702 | 7,432 | 1,566 | 16 |
| [PREPARATION.stderr.redacted.log.gz](PREPARATION.stderr.redacted.log.gz) | 74,519 | 67,337 | 11,695 | 1,304 |

原始 stdout SHA 为 `894e990e82a18921bee9416a15f966e3f2b395f6fc041bf70256091678960996`；stderr SHA 为 `66404bd769981cbedf9d419c3d4f105150c8323fb2627340bdc2f2ea46fd5734`。它们的长度与运行 terminal 的 seen / stored 字段分别相等。全部编译诊断均保留，没有为了摘要删除日志行。

读取准备前清单的末块时，确有一次 SSH 255 读取失败；随后对同一版本读取成功并取得完整原件。这是**artifact readback 的恢复**，不是重复执行准备、helper 或测试。详情见 [RETRIEVAL_NOTE.json](RETRIEVAL_NOTE.json)，原始读取包的身份也保留在总清单中。

## 4. 脱敏与公开身份

[EVIDENCE_IDENTITIES.json](EVIDENCE_IDENTITIES.json) 分别列出私有原件、公开文件、脱敏后内容及 gzip 的字节数和 SHA，避免把这些不同字节流混称为一个身份。

公开路径使用确定的前缀替换，如 `<NEW_CHECKOUT>`、`<OLD_CHECKOUT>`、`<CARGO_TARGET_DIR>`；真实用户目录及工具路径映射保留在私有 `V2_PREPARATION_REDACTION_MAP_PRIVATE.json`，没有进入仓库。三份终态投影另将 launch nonce 替换为 `<LAUNCH_NONCE>`，真实值单独保存在私有映射；对应公开身份已分别更新。原始 JSON 中的时间戳和 fingerprint 没有经过 JavaScript 数值重编码。日志按 UTF-8 原文替换路径，不移除行；gzip 对脱敏后的完整字节流无损压缩，mtime 固定为 0，并已反向解压核对。

本地公开整理只读取现成原件、核对身份、替换路径及压缩，不运行 Cargo、模型、helper 或远端命令。另备的后继 helper / 未插桩 gate driver 属于独立阶段，未计入本目录的已完成运行统计。
