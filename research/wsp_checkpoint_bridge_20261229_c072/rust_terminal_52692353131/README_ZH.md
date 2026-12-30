# PR762 原 source 与 prospective merge 的 Rust CI 实际终态

GitHub [run 52692353131](https://github.com/TrillionniumFoundation/hepta-runtime/actions/runs/52692353131) 的 pull_request attempt 1 已于 **2026-12-30 08:13:24 UTC** 完成，workflow conclusion 为 success。本目录保存两个 job 的完整原始日志的无损 gzip、原 GitHub jobs/run/PR 回执、准确计数及文件 SHA。

| Job | 实际被检源 | all-features | no-default-features | 终态 |
|---|---|---|---|---|
| 163071879646，Rust exact-head validation | `0d1ca654727a3f1cd9c2ae6bd33239bc0bd22dd3` | 3019 passed，46 skipped | 2974 passed，34 skipped | success，07:38:35 UTC |
| 163071880045，Rust prospective-merge validation | `d6ffec1b081cfb9109f12699f2daa729e20e01b6` | 3019 passed，46 skipped | 2974 passed，34 skipped | success，08:13:24 UTC |

prospective merge 的 base 是 `41091c355af0eb91dc3d9eff1bc72ef3944e4ac2`，head 是上述 0d1。两份日志分别包含实际 checkout 身份打印及各自两条 nextest Summary，`RESULT.json` 保留这些原文。没有把更早 push CI 的同数结果复制为本轮计数，也没有把 source job 的成功授给 prospective job。

原 API 中两个 job 的所有已列步骤均 success，包括 fmt、两 feature check/clippy/nextest、REA 映射与证据门、控制面回归、release build 和后续实际 release smoke。部分 gate 在两 job 中的排列和集合不同，完整步骤以 `JOBS_FULL_API.json` 为准；不把表中的通过数解释为所有平台或所有真实远端配置均已资格。

日志身份：

| Job | 解压后字节数 | 解压后 SHA-256 |
|---|---:|---|
| 163071879646 | 1,501,237 | `4fea4d047a9014eff1b6dbe1fb4cbafd89ede53921a7f7c0e1ae6ff0a0cfb010` |
| 163071880045 | 1,484,158 | `234d41995a86afc42912a692e26a45c84b40ca6bdc0e6b076ac5aa38ae30fbb7` |

两个 gzip 已实际解压回验，与获取的完整原日志 UTF-8 字节完全一致。gzip 的长度和 SHA 另列于 RESULT 与 manifest。它们不是截取的通过行。

## PR 仍未合并的原因

同一 PR 的另一 required workflow [run 52692353121](https://github.com/TrillionniumFoundation/hepta-runtime/actions/runs/52692353121) 仍保留真实失败：native job `163071879705` 超过原 60 分钟 deadline，聚合 job `163106509576` 随后失败。该原始 annotation、HOLD、日志和调用记录留在本任务的独立超时包。这里的 Rust 成功没有覆盖那项失败。

本次 PR 观察仍为 open、merged=false、mergeable_state=unstable；head/base 与上表一致。没有执行 merge，没有把随后准备的 CI 分区修复视作已测试。本目录只资格上表明确的源码与原 workflow 执行；将来任何新 commit 或新的分区 qualification 都需各自源绑定的实际回执。
