# Memory 原生验证与最终格式化差异

## v4：原收据保持失败，包测试实际通过

原生任务 `1a23981ab92-e37d-20cb` 在限定 Memory 包上执行 297 项测试，297 通过，7 项既有跳过项。包命令 211.288 秒（构建 42.88 秒，测试 167.519 秒）；`just fix -p codex-hepta-memory --offline` 和最终 `just fmt` 均退出 0。runner 随后的严格字节一致检查失败，原 `FAILED_OR_INCOMPLETE` 收据未被改写。

完整 `test_source` 与 `final_source` 清单逐项比较，只改变一个测试文件：`cognitive_store_tests.rs` 的 `.is_some_and(|error| error.is_foreign_key_violation())` 改为 `.is_some_and(sqlx::error::DatabaseError::is_foreign_key_violation)`。它使用同一 trait 方法；没有新增求值、分支、状态修改或生产代码变化。文件由 45,146 变为 45,158 字节。测试时 SHA256 为 `d6a0992040f5102488bbe6f0fb2118ce6e2850174b41e5b0a690f060bdce5da9`，最终为 `03273d4f74b9dba7650d58aa7a4761b6611583461ffb0bb2de19c9723931804e`。

本地未格式化恢复测试与测试时源码还有两处换行差异；它们由**测试前** `just fmt` 引入，不是测试后的差异。完整树清单用于区分这两种情况。没有为了最终格式化重新执行旧测试。

## v2、v3：错误及拒绝记录

v2 的新时间点控制错误地第二次调用含时钟 nonce 的候选文件命名函数，因而找不到实际候选。实际结果为 296 通过、1 失败、7 跳过；随后改为枚举实际候选并核查唯一性、文件类型和旧指针。

v3 在修改源码前拒绝，因为期望 preimage 来自未格式化输入，实际文件则已被 v2 测试前的格式化修改。读回后与 v2 测试快照逐字相符，未观察到其他写入者。本轮保留它的原 preflight 失败。

## v5：新生产功能的独立包资格

后续新增签名发布 effect fence、Agentd 显式入口、rename 后不确定错误控制和错误清理锁生命周期修正，属于新的功能变更，重新取得包资格。

任务 `1a239995e78-e37d-21b9` 执行 `just test -p codex-hepta-memory --offline --test-threads 2`：303 项执行全部通过，7 项既有跳过项；命令 182.329 秒，其中构建 40.35 秒、测试 140.351 秒。限定包 `just fix` 32.694 秒，最终 `just fmt` 3.459 秒，两者均退出 0。最终完整源码清单与测试时及测试结束时逐字一致，收据为 `MEMORY_PACKAGE_PASSED`。

6 项新增测试覆盖 verifier-only 窗口、真正发布过程的同 owner 撤销拒绝、错误绑定/已撤销拒绝、nonce 重放、rename 后目录 fsync 错误的 active 保留，以及错误 reconciliation 中实际 OS 锁对另一个 owner 的拒绝。签名 issuer 是明确的 qualification fixture；这不是生产 issuer 已部署的证据。Agentd 源码已纳入输入和格式化，但此命令不为 Agentd 提供编译或测试资格。

## 重放资料

`native_evidence_v2_v4.tar.gz` 保留三个原始目录的 28 个文件，含 runner、输入包、完整源码清单、原日志及当时以 .rs 保存、后来受格式化影响的源码副本；SHA256：`78c79d7986157e4063616431f6062b4b705462365437a1741a000d3e8b1f994b`。v5 单独导出，字节相同的 before/after/final 清单以明确引用节省重复存储，完整引用见其 `EXPORT_MANIFEST.json`。所有原日志的摘要位于各自 receipt。

原生环境使用实际已保留工具链、offline、2 个 Cargo 构建 job、2 个测试线程和 600 秒任务上限。构建 job 数不是操作系统 CPU 配额。本轮未运行全仓测试、模型训练或外部 provider 调用。

## 源码证据副本被格式化后的核对

本仓 `just fmt` 调用 `scripts/format.py`，会收集 untracked `.rs`，并按最近 Cargo.toml 选择 edition；没有 Cargo 包的归档副本使用默认 2021。这导致保存在 `qualification/.../tested/*.rs` 的副本后来被格式化，尽管真正包源码的 pre-test／after-test／final inventory 完全一致。**不能把这些副本的文件名当作测试身份。** 原副本和所有收据均保留。

v2/v4 的四份副本均按各自原始 test inventory SHA 恢复为 `.rs.txt`，完整来源和摘要见 `SNAPSHOT_COPY_RECONCILIATION.json`。v5 的 13 份实际源码由当前仍与原 test inventory 完全相符的文件重新只读导出为 `.rs.txt`；其中 9 份曾与被格式化的归档副本不同。导出的压缩包为 `native_v5_exact_source.tar.gz`，SHA256 `7d60819caef162df1a5657e1c2934027d9ef76d5ff49ea99f30ff0c425f3df08`，逐文件核对见 `v5/EXACT_SOURCE_RECOVERY.json`。这是按已经保存的原始 SHA 恢复确切字节，没有重跑测试或修改旧结果。

最后还将待发布 Memory、cognitive-store、contracts、paths、types 五包的全部 201 个文件与实际 v5 test inventory 逐项比较，均完全相同，见 `v5/PUBLISHED_SOURCE_EQUALITY.json`。它是这些包的源码一致性检查，不能升格为整个工作区的测试或 Agentd 原生资格。后续 runner 应在创建时保存为 `.rs.txt` 或压缩字节，并立即核对摘要，避免 formatter 改动证据。
