# 已资格化增长运行链的可迁移复跑补充包

本补充包解决原公开增长包的实际复现缺口：原包有 `RUST_SOURCE_BINDINGS.json`，但三个真实依赖 crate 的正文没有打包，Cargo 适配清单还指向本次环境的 `/tmp/...`。原包只包含三个 Rust harness 源文件，不能仅凭那些摘要在另一目录恢复依赖源码。

这里逐文件补齐原清单里的 181 个 `.rs`，总计 1,985,802 字节。它们来自已经测试的真实 `hepta-types`、`hepta-infer-core`、`hepta-neuron` 源树，每一个内容 SHA-256 都与既有绑定相同。`pinned_repo/` 是这些已绑定 crate 源码的最小树，不是假造依赖，也不冒称整个 Git checkout。原 `RUST_SOURCE_BINDINGS.json` 的内容 SHA-256 为 `01578456a55b84f74c7501d48964593996bec8f7f8be8938a0ee3822fb578f26`。

补充包还包含 17 个逐字节相同的冻结 Python 模块 `frozen_stem/`，以及原已资格化 ELF、Core JSON、build JSON 的 `native/`。这些都是显式公共文件；没有递归读取或打包 owner/private 状态、密钥、凭证、Cargo cache 或构建 target。

## 入口与约束

`replay.py` 必须显式接收：

- `--repo-root`：包含 `codex-rs/{hepta-types,hepta-infer-core,hepta-neuron}/src` 的已绑定源码根。
- `--original-stem-root`：包含原 17 个冻结 Python 模块的目录。
- `--hcsn-native`：包含原 HIA Q24 V1 ELF、Core JSON 和 build JSON 的目录。
- `--qualification-root`：原增长公开 V1 包的解压根，必须通过其固定 PUBLIC_FILES 摘要。
- `--output-root`：本次新复跑输出目录，必须尚不存在。

入口先验证原公开清单与实际使用文件，接着逐项验证 181 个 Rust 源文件、完整文件名集合、17 个冻结模块和 3 个 native 文件。任何变动都会在构建前拒绝。它不会搜索替代目录，不会自动换成最新生产代码，也不会为缺失依赖填入伪实现。当前生产工作树的替代负例已经实际执行，被 `hepta-types/topology.rs` 的摘要不一致拒绝，没有创建运行输出；原始 argv、退出码和 stderr 保存在 `CURRENT_MAIN_REJECTION.json`。

校验后，入口把输入复制到指定新输出目录，重新核验 Rust 字节，生成只改变 `[lib]` 路径的相对 Cargo 适配清单。原 Rust 实现、Python worker、feature provider、runtime、权重、头和原始事件网格内容不改。它绕过原 `prepare.py` 的历史定位路径，直接从已绑定公开输入构造新的路径绑定，重算 `BINDINGS.json` 和 `PROTOCOL.json` 的路径及新二进制身份。迁移后的 identity 变化在新回执里明确记录，不覆盖旧回执。

随后实际执行 `cargo build --locked --offline`，再启动独立 phase 0、phase 1 进程，重放 594 个原始 Event+Metadata 事件，运行原独立整数/CPU/HIA核验和显式迁移/旧请求/拒绝检查。没有直接调用 `cargo test`。

## 在新路径运行

先把原公开增长 V1 包和本补充包分别解压到任意可写工作目录。下例中的路径应替换为实际位置：

```bash
python /path/to/portable/replay.py \
  --repo-root /path/to/portable/pinned_repo \
  --original-stem-root /path/to/portable/frozen_stem \
  --hcsn-native /path/to/portable/native \
  --qualification-root /path/to/growth-public-v1 \
  --output-root /path/to/new-replay \
  --cargo /path/to/real/rust/bin/cargo \
  --cargo-home /path/to/existing-real-cargo-cache
```

可追加 `--check-only`，只做完整绑定核验，不建立输出、不构建、不调用 HIA。全程默认锁定且离线构建：调用者需要实际 Rust 工具链和 Cargo.lock 所要求的真实注册包缓存。若缓存缺失，入口会保留构建失败日志并停止；不宣称本补充包包含所有第三方依赖。原锁定版本中存在已 yanked 的 serde 1.0.229，因此必须保留既有真实 Cargo.lock，不能删除锁文件后重新解析版本。

这里的可迁移指路径迁移。所附 HIA ELF 的平台仍是 Linux x86-64；它不是跨架构 ELF，也不从本结果推出 Android 上的 HIA 资格。Python 需要 NumPy。本轮 Adreno 浮点资格在独立手机包中。

## 证据边界

`replay_evidence/` 保存本次实际重新构建、重放和验证的日志与结果。`BINDING_REVIEW.json` 给出实际输入路径和源绑定，`COMMANDS.json` 给出每一步 argv、返回码、耗时、stdout/stderr 内容摘要，`REPLAY_RESULT.json` 记录新二进制和协议身份。

本次入口已经完整实际运行，不止完成 `--check-only`。新构建用时约 71 秒；phase 0 和 phase 1 的真实进程号分别为 521、1417，各消费 297 事件。594 次 SharedEncoderOwner 调用、6534 次真实 CellHead 计算、39204 个独立整数分数核验均通过，随后 3 个显式迁移事件、2 个旧版本继续请求、12 个拒绝用例通过。实际运行目录为 `/home/agent/hcsn_85cbbb4d4f72_continuation/growth_runtime_portable_replay_v1`。

除新路径绑定摘要和实际进程号外，新 `RESULT.json` 的全部字段与原公开资格结果相同，见 `REPLAY_COMPARISON.json`。新二进制 SHA-256 为 `4b7b335c039aca00f7a37c1dbd46be845476d21dd45d353aae74bce02cfb9329`；新协议 SHA-256 为 `0378590fcf6067467c6b51a45ad7c6053c6e3d59e30bdcef59407deda675da45`。

本补充包不改变原 V1 有限网格资格的范围。HIA Q24 V1 在微小时间步上的量化停滞反例仍然成立；同一 ELF 的路径迁移并非数值算法修复。新生产 kernel 或高精度 carry 状态必须独立命名、迁移和验证。
