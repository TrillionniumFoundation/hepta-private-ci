# 七 crate 组合门禁：已测试输入与完整证据

## 已执行结果

固定源码在全新目录通过原仓 just / nextest 入口，两条冻结命令均 exit 0。常规组合门禁为 774 passed、6 skipped；随后独立进程只执行保留日志冷读，为 1 passed、13 filtered/skipped。后者读取前一命令产出的 404 个原文件，合计 762687 bytes；本次封包独立读回确认，live 后、cold 前、cold 后及当前保留副本的路径、大小、SHA256 全部一致。

| 调用 | 命令墙钟 | JUnit 实际执行 |
|---|---:|---:|
| 七 crate 常规门禁 | 63.103344106 秒 | 774，无 failure/error |
| 独立 cold 门禁 | 0.240479450 秒 | 1，无 failure/error |
| 整体 Python driver | 64.017531061 秒 | 包含以上两条命令与入口开销 |

两轮原 stdout/stderr、各自命令后保存的 JUnit 和完整 REPLAY_RESULT 都在归档中。JUnit 只包含实际执行项；默认跳过及过滤数量以原 nextest 日志为准，不把子进程 worker 或重放次数当作新增科学样本。执行收据记录全部 473 个受清单管理的输入在 gate 结束时没有变更；本次封包另逐项核验不可变源码 ZIP 的 473 个 payload。

## 固定输入和范围

产品来源为 98035e9f82585b6232e99837406a3ee26dc5c69a；temporal 来源树为 7a7f2468dd72784baacee4fbf852377dd84094ec，runner 四文件来源 main dd25ea192c1be82044066706d38d894f74865ee6。七个成员分别为 hepta-types、hepta-infer-core、hepta-neuron、hepta-learning-artifacts，以及 head-candidate、source-admission、temporal-durable 三个研究 crate；完整包名、命令与来源在 REPLAY_MANIFEST.json。

combined_sources.zip 保持原字节：1437417 bytes，SHA256 f7147bea21a5576a7b0ac8e165ab683d08c3486033e8834df00460b3953e0097；内含 473 个 payload 和原清单。REPLAY_MANIFEST.json 的 SHA256 为 e04cad1107cb1f46c68875cd95e44af73014779fb90f8444868b5d5117cca2d2。REPLAY_FRESH.py 的 SHA256 为 8b9853474e919e73c2aceca2065d4ad1b0094efac82b9b8cf0b106ad17a2d2ca。

这是缩减为七 crate、保留原入口并显式投影 nextest 配置的组合功能资格，不是完整 monorepo 资格，也不是新学习收益、泛化或 RSI 实验。该包封存测试当时的原始输入；root 随后的 scoped fix/fmt 与最终源码差异单独交付，不混入本证据包。

## 工具、依赖与准备记录

实际工具是 Rust/Cargo 1.96.0、just 1.58.0、cargo-nextest 0.9.154。入口固定 RUSTUP_TOOLCHAIN 并核对四项工具版本；两项 fixture 环境变量清除继承值，冻结到同一个 fresh/replay_evidence/retained 目录。原 justfile 的 working-directory=codex-rs，继续调用原 scripts/run-nextest.py。v5 相对已审 v4 只新增每命令 JUnit 原字节保留，已逐文本核对该增量。

最终 active lock SHA256 为 e5fe43af431b526718f5ec24a72b1ce9b4b176fae8dbfc12021970857dcd37fa。依赖更正记录含 50 个解析包、两个原固定 patch 来源、完整版本/来源核对和实际 features 差异；两个 mismatch 列表为空。全部准备、失败前缀、原投影、依赖更正及 metadata 输出保留在 prepared/preparation_evidence；不把旧隔离环境的通过结果冒充本次组合环境的结果。

## 重放与离线核验

将同目录的 combined_sources.zip 与 REPLAY_FRESH.py 保留在一起。在具备上述工具版本的 Linux 环境中运行：

```sh
python3 -B REPLAY_FRESH.py --dest /absolute/path/to/a-new-directory --fetch
```

目标目录必须不存在；旧运行会保留。依赖已缓存时可省略 --fetch。脚本先按原清单核验并解包，然后执行已冻结的两条 just test 命令；实际测试使用 --locked --offline。工具不匹配或某条命令失败时，失败 receipt 与日志保留，后续 gate 停止。

完整证据归档解包后，可只读核验现有文件，不调用 Rust、native 或训练：

```sh
python3 -B VERIFY_TESTED_DELIVERY.py --root /absolute/path/to/extracted-evidence
```

VERIFICATION_RESULT.json 保存本次已执行的只读核验。ARCHIVE_MANIFEST.json 逐个列出所有外层 payload 的大小和 SHA256；封包后又从实际 ZIP 逐文件读回核对。本交付没有重新运行测试、fix 或 fmt。外层仅包含固定源码 ZIP、准备记录和 fresh_run1/replay_evidence；不含 fresh_run1 的工作源码、target、.git、缓存、工具二进制或凭据。
