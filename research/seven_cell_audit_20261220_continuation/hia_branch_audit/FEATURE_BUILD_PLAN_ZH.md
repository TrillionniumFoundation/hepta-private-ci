# temporal-credit 隔离 feature：实际编译检查

## 已执行的结果

ROG 的独立新目录使用固定 product 提交 `e20ab931d1ebe5c4facf218a1e08df998b90c58c` 的 Cargo manifest、`lib.rs`、`borrowed.rs` 和 `neuron_temporal_credit.rs`。每份输入先核 Git blob，再真实执行 `git apply --check` 和 `git apply`；只修改新目录中的副本。

编译器为 **rustc 1.100.0 (`0ef1bc386`, 2026-11-09)，LLVM 23.1.5，x86_64-unknown-linux-gnu**。使用 edition 2024、`--crate-type lib --emit=metadata`，启用原 manifest 的完整隔离闭包：`hia-native` 和 `neuron-temporal-credit`。

| 检查 | 实际结果 |
| --- | --- |
| 原始源码 | exit 1，`E0432: unresolved import crate::borrowed` |
| 一行 cfg 补丁后 | exit 0，无编译错误，实际生成 `.rmeta` |
| patch 检查/应用 | 均 exit 0 |
| 原输入回读 | 字节一致 |
| 两个原 HIA 分支 | 未修改、未提交、未推送 |

ROG durable job 为 `1a293fad494-774e-caf3`，已确认 `succeeded`、exit 0。`FEATURE_CFG_RESULT.json` 是原 RESULT 的逐字节副本，SHA256 `eb703c136c73754b277ff5ac21be9c8af73e61dbb5369f814e20768f2eec21e5`。实际 patched lib 的 SHA256 `c6824409c5b996d60815828291d3d20eafbb5eb884c9982f27eda7c261de24de` 与原 patch 清单一致。

这把隔离 cfg 缺项推进为真实编译器验证。**它不是完整 Cargo 构建、HIA native 链接、算子执行或生产资格化。** 本次独立 metadata 检查没有修改生产构建 gate。

## 复现有限检查

需要 Python 3.11+、已安装的 Rust 2024 编译器、Git 及四份固定输入。source-root 含 Cargo.toml 和 src/。`borrowed.rs` 固定 blob 为 `2f93b71eaea6ed258360c0963553820531b8998a`；它在原 64 文件之外，本次另按固定 head 的目录/tree 核实，不追改原 FETCH_INDEX 或历史结果。

```sh
python3 -I -B probe_feature_cfg.py \
  --source-root /path/to/exported/hia-native \
  --patch /path/to/product_temporal_credit_borrowed_cfg.patch \
  --rustc /path/to/rustc \
  --output-dir /path/to/new-cfg-probe
```

输出目录必须新建且不与输入重叠。脚本保留 before/after 源码、实际 patch、命令、stdout/stderr、返回码和编译器版本。只有原始源码发生准确 E0432 且补丁后实际成功，才输出 `PASS_CFG_METADATA_ONLY`。

## 完整 Cargo gate 的真实依赖

固定 `codex-rs/utils/hia-native/build.rs` include `hia/cargo_build.rs` 和 `hia/cargo_fd_build.rs`，本 feature 调用 `link_native("neuron_temporal_credit")`。正常 gate 需要 CODEX_HIA_NATIVE_LIB_DIR 下真实的 `neuron_temporal_credit.link`、`build.json`、三代 B1/B2/B3 bootstrap、namespaced object、static archive，以及 producer/archive/ELF naming 对应来源与回执。源码树还需固定 toolchain lock、HIA 源、driver、Cargo helpers 的递归 include 和继承的 workspace 元数据。

`hia/build.py` 的实际 CLI 没有单模块选择；默认遍历 lock 的全部模块和平台组件。不能拷出 crate 并删 build.rs、编造空 archive 或借用另一算子的 receipt 后声称 product Cargo PASS。

完整构建最小正常方案是在独立固定 product checkout 应用 patch，使用固定 Hepta 编译器 checkout `ef784f65c50bcc3c72ffffbb715caadcf0f96b44`，执行：

```sh
python3 hia/build.py \
  --hepta-root /path/to/fixed-hepta-compiler \
  --output /path/to/new-product-native-build
CODEX_HIA_NATIVE_LIB_DIR=/path/to/new-product-native-build \
  cargo check --manifest-path codex-rs/utils/hia-native/Cargo.toml \
  --no-default-features --features neuron-temporal-credit
```

上述完整构建命令本次**未执行**，缺完整来源/产物闭包，不能记通过。后续仍需原分支的算子功能和冷启动资格化；同一 compiler 哈希不能将本次 LMS/BE 结果转移给 temporal-credit 算子。

## 证据保留

证据包 `hia_branch_feature_probe_v1/` 保存实际上传源码、原远端 RESULT/非空诊断/命令、固定 head 的目录与 src tree、补充 gate 源码和 durable 回执。空日志原件仍在 ROG；本地不按空哈希重造文件冒充原件。新 `FEATURE_CFG_SOURCE_MANIFEST.json` 单独记录本次来源和结果，不改变历史 64 文件 PASS。
