# Rust 原生复验了 HIA 动作头的四个 Q24 摘要域和 Cell 数值边界

这是 `hia_cell_bridge.md` 的后续验证。初始环境没有 Rust，随后从 [Rust 官方发行目录](https://static.rust-lang.org/dist/2026-12-24/) 取得 rustc、cargo、标准库，按稳定版清单核对三个 x86_64-unknown-linux-gnu 归档的 SHA-256。工具链仅解包到独立工作目录。实际使用 rustc 1.101.0 和 cargo 1.101.0，未改系统安装。

## 验证范围

本轮重新执行冻结的 100 条 `propose_cases.jsonl`。53 条进入原 HIA 动作头，另 47 条在调度前拒答。再次核对 132 个候选的 18 维输入和投影向量，使用独立 Rust 程序逐项比较 Python 结果。没有读取新留出集。

| 直接编译执行的仓库实现 | 一致或有效 |
|---|---:|
| `canonical_shared_encoder_input_digest_v1` | 132 / 132 |
| `canonical_shared_encoder_feature_digest_v1` | 132 / 132 |
| `canonical_feature_vector_digest_v1` | 132 / 132 |
| `stem_feature_vector_digest_v1` | 132 / 132 |
| `CellRepresentationV1::validate` 的 drive 与 prediction 通道 | 53 / 53 |

边界实验中，3 个有效端点通过，9 个无效输入均返回原 Rust 枚举规定的错误。另把第一行一个摘要替换为全零，验证程序按预期比较失败。此负对照由实验程序执行，摘要生成函数本身不做外部身份校验。

## 具体编译内容

在 [hepta-private-ci 固定提交](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs) 下核对五个完整文件。启动程序按固定 SHA-256 校验输入后，逐字复制下列代码到隔离的最小 Cargo 项目。依赖使用仓库声明的 sha2 0.10 系列，具体版本和间接依赖见 `native_q24.lock`。

| 路径，相对于 codex-rs | 原文范围 |
|---|---|
| `hepta-types/src/digest.rs` | 整个模块，普通构建，不启用其测试模块 |
| `hepta-neuron/src/shared_encoder.rs` | 第 342–357 行，两项 shared 摘要和内部序列化函数 |
| `hepta-neuron/src/runtime_types.rs` | 第 307–312、479–481、630–637 行，错误类型、Neuron 输入摘要与内部序列化 |
| `hepta-infer-core/src/stem_feature_binding.rs` | 第 23–25、236–251、260–276 行，数值常量、错误类型与 Stem 摘要 |
| `hepta-neuron/src/cell_types.rs` | 第 117–140、349–374 行，Cell 表征、校验与错误类型 |

本研究新写的部分是独立模块导入、夹具传递、结果比对与异常用例。模型决策由 HIA 参考 VM 完成。此验证覆盖 Rust 的数值边界，不覆盖原工作区完整编译、生产依赖图、模型运行时收据、Agentd 生命周期或真实设备授权。前一阶段的分裂、撤销与重开实验仍是本地 Python 测试。

## 复现

在含冻结策略与本实验的 hepta-private-ci 根目录执行。使用 `interfaces.md` 所列外部 Hepta 源，令 `vm` 指向该目录。将对应 Rust 工具链的 bin 目录加入本进程 PATH。Cargo 使用临时项目和固定锁，首次运行需缓存或获取其依赖，已有缓存时可使用 `CARGO_NET_OFFLINE=true`。

```bash
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH="$vm" \
  python tools/hcsn/grounded_stem_20261230/native_q24.py --source "$PWD"
```

`native_q24_results.json` 保留实际工具版本、五份文件摘要、组装后 Rust 源码摘要、输入记录摘要和断言结果。临时目录仅产生本地二进制与构建缓存。没有发布权重或执行设备动作。
