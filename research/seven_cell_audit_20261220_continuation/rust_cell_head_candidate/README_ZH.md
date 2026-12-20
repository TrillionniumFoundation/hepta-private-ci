# Q24 head 候选首切片

范围和固定九项验收见 [CONTRACT_ZH.md](CONTRACT_ZH.md)。`candidate.rs`/`codec.rs`/`attempt.rs` 使用真实产品 API；`candidate_tests.rs` 为确定性功能夹具。这里没有训练、独立资格评估或 daemon 接线。

源码准备状态：rog 已有 Rust 1.100.0、Cargo 1.100.0、just 1.58.0；新 Rust 源已通过 `just fmt` 语法解析/格式化。第一次离线锁定因缓存索引不提供所请求的 serde 版本而失败，失败日志保留；第二次用明确列出的已有版本生成 Cargo.lock，SHA-256 为 `0176e9cb9441044d45ed2f686714d9f63f5be733fb6ab7d301072bb6301d861c`。这只是锁定准备；正式编译和九项检验须在独立审阅、发布和外部 source pin 后执行。

在含已固定 Git blobs 的工作区准备新目录（只复制源码，不执行 Rust）：

```sh
python prepare_harness.py --repository /path/to/hepta-private-ci --output /path/to/absent-harness
```

根执行者须核新研究源的外部 pin、全部 174 个产品 blob、生成 workspace 中全部源码和 Cargo.lock，并封存不可变 `SOURCE_MANIFEST.json`。它不应仅信任脚本自己生成的来源声明。传到授权主机后仍逐字节核对；每轮使用新目录，保留原失败。

在冻结 workspace 中，仅通过下列 scoped recipe 执行测试：

```sh
just test
```

该 recipe 以 `--offline --locked` 测本研究 lib，编译三个未经改写的真实 crate 作为依赖，不运行依赖 crate 的 tests/bin。不下载依赖，不修改生产 checkout，构建 target 留在隔离目录。真实前向夹具预期有两次成功 Rust head evaluate、一次旧 generation 拒绝及两次 IdentityEncoder driver 调用；这些是功能执行，不是 HIA native 调用或科学评价。

完整 stdout/stderr、退出码、实际 wall/CPU、工具身份、源/lock 前后 pins、NoUpdate 显式 attempt 输出均须保留。编译失败也属于结果。构造源码及契约、验收源码及 harness 可分别作为两个小提交审阅，生成的产品 pins/Cargo.lock 属机械来源清单；不因分批发布改变验收或参数。
