# F52 reference 锁一致性与实际格式化独立复核

## 结论

原 `--locked` 失败有确切 manifest/lock 原因：固定 9b849 的 `codex-hepta-cognitive-types` 已声明 `ed25519-dalek` workspace 依赖，独立 `qualification/hnmf-reference/Cargo.lock` 仍只有旧 24 包，并且该路径包的 dependency list 没有该项。原参考修复本身没有改依赖，因而此前“保留原锁”准入假设在真实 check 阶段暴露为已有锁漂移。应另作正常、保守 Cargo 锁刷新，并保留所有原始 `--locked` 编译和测试门。不能把锁刷新自身算作测试通过。

ROOT 的原 RESULT `3b746f0a2717826f94f83be6777b5327ffeefb17` 已完整读取：just fmt exit 0，cargo check --all-targets --locked exit 101，未进入 Rust tests；原 stderr `2a5a2ae985055aa1cae219294449c3af5239c890` 333 B 明确报告锁文件需要更新。此附录不替换失败记录，也不重写原作者 DELIVERY。

## 精确 manifest 链

| 文件 | 固定 Git 对象 | 相关事实 |
|---|---|---|
| reference Cargo.toml | c7154a0846379d29c5ddcd4d2818bc51475e693f | 12–15 行为单一 cognitive-types 路径依赖及独立 workspace |
| reference Cargo.lock | 0bca7785bf1abdbf3f9011f8d7ab411a6119ee64 | 20–34 行，cognitive-types 只有 types/serde/serde_json；types 只有 sha2 |
| cognitive-types Cargo.toml | 4f30b1de2c5c7b6233b708a3f0a9786c1c65e1a6 | 16–20 行已有 ed25519-dalek workspace 依赖 |
| hepta-types Cargo.toml | 753e54835f933be4bf647417b2fb4c90a5e55181 | 16–17 行仍只有 sha2 workspace；未见其直接依赖漂移 |
| codex-rs Cargo.toml | 7dce4790c11fdbfdf8ab858e47c93ab71f06c9f8 | 411 行 dalek 3.0.0 + alloc/pkcs8；496/498 行 serde/serde_json 为主版本1；505 行 sha2 0.10 |
| canonical Cargo.lock | f6e76802cbc4c30923a7324a28086d9860588155 | 已有 dalek3.0.0 与其实际传递依赖；sha2 0.10.9/0.11.0 并存 |

旧 reference 的 sha2 0.10.9 满足类型包原 0.10 要求。其 serde/serde_core/serde_derive1.0.228 和 serde_json1.0.149 比主锁旧，但满足可见直接 manifest 的版本1要求；不能仅因与主锁不同就强制升级。主锁含整个工作区的 feature union，例如 sha2 0.10.9 的额外 dependency 行，并非独立 reference 最小闭包。只加一个 dalek 字符串也不能补齐缺失 registry packages 和多版本依赖消歧。传递包的最终必要版本/feature集合由正常 Cargo 实际解析并由 ROOT 审 diff，本文没有伪造新锁或预填包数。

## 最小正常执行建议

在 ROOT 已隔离的 F52 repo 根，先把下述操作单独记录为锁维护：

```sh
cargo update --manifest-path qualification/hnmf-reference/Cargo.toml --workspace --offline
```

Cargo 官方文档说明 `--workspace` 只更新 workspace 包，其他包只在锁中缺失时解析；offline 仅使用现有本地依赖资料。实际新锁必须完整接收，核对原包身份与必要传递依赖。若本地缺少资料，保留正常失败，不能删掉后续测试门的 `--locked` 来掩盖准入问题。本文不建议 `cargo generate-lockfile`，因为其官方定义会对已有锁按最新可用版本重建全部包。

刷新成功并审阅实际差分后，原 check、fix、Clippy、full reference tests、registry self-test/verify 都按原合同继续。测试仍为 `just test`，并使用先前已冻结的 standalone nextest 投影 `114e7fc2df83e6c48ce98f3759cd25c2b649cc88`；只需确认新锁仍不含原删除的十个 codex package 条件。默认/local、四个 generic override、group、deadline、retry、全部19函数预期都不变。实际 skipped/failed/timeout 必须从原日志分别记录。

## Bazel 门仍需要

根 AGENTS `faa57cc0db48123e1011f1eb47692cd3bbbcfc3a` 第37–39行明确 Cargo.toml 或 Cargo.lock 变化都要在 repo 根执行 `just bazel-lock-update`；justfile `a215a76...` 第148–150行对应 `bazel mod deps --lockfile_mode=update`。本附录完整针见 SOURCE_IDENTITIES，短前缀不用于执行绑定。

固定 MODULE.bazel `3a58f4bb2bf370113a6e44b1c77b79b9df07e617` 第320–355行只有两个 `crate.from_cargo` 输入：codex-rs 和 tools/argument-comment-lint 的 manifest/lock；没有 reference。因此本次可能得到 byte-identical MODULE.bazel.lock，但必须由原正常门观察，不能提前宣称无需门或已通过。实际有变动则同变更携带并审范围；没有变动则保留原字节针和正常 exit。

## 实际 fmt 后像的完整差分

生产源 `bb5d0b7b54ff3c3940ac4f99075ca3fd5926dd52` → `2bdf71bd9c431ed5f66960319b25d5018bc07ee1`：2088→2096行，唯一 hunk 为 imports 16行改24行。逐项核对路径、私有/public use、别名全部相同；从 `pub const PPM` 到 EOF 原字相等，五处 checked generation、effective delta、原14测试及新模块接线未改。

新增测试 `0c4c91396fe7b5c8fd5ef2f64772f1f39b1e73e0` → `c7113f7bc431b1e1b51e5dfad6a4dd6d920a98c2`：374→388行，七 hunks 为折行、链式布局和合法尾逗号。已完整显示阅读所有八 hunks；参数注释、数字、字符串、断言、五函数逻辑不变。FORMAT_ONLY.diff 保存全差分；FORMAT_REVIEW 记录普通文本校验。额外去空白/逗号比较只是辅助，不能称 AST 证明；本代理没有 import、AST、编译或 Rust 测试。

## 证据与范围

原作者包 `6fca2c15d053870a8f801ea3500b78a315f3c51e`、nextest 附录 `71750d241526997c5f61df875667a66674d2cb79` 和 T 独立 peer `96bc09e23a9c1cc16100994f72b972000b704848` 保持原字节。T 的670+67项是文本/投影检查，ROOT 的原 fmt/check 是实际命令，二者明确分开。本附录只做依赖及构建一致性维护，不分析密码方案的算法或数学安全性，不运行模型，也不推进 reference 的 production authority。

所有新增件仅 normal Git create/full-fetch 精确保全，本地工作区没有声称写入；没有 H、项目执行、tree、commit 或 ref 写入。零新增全仓语义覆盖信用。

来源：Cargo 官方 [cargo update](https://doc.rust-lang.org/cargo/commands/cargo-update.html) 的 workspace/offline/locked 条款；[generate-lockfile](https://doc.rust-lang.org/cargo/commands/cargo-generate-lockfile.html) 的已有锁重建语义。版本化1.96文档 URL 本次工具失败，未作为证据。项目准确原文/字节针均在 SOURCE_IDENTITIES。
