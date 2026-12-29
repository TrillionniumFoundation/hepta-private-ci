# B04 同版本应用包导出与双空库标定

**[已验证]** 在公开修订 `878b8f9bbdd03b642ff9745283126232fa83210e`、树 `e8c27b7b1dc739044b3caece4ee346994e826513` 上，项目的原生导出测试 1/1 通过，另有 5 项被筛除。导出测试、辅助程序所用节点库、开发 CLI 和待接私仓三库同一修订。CLI 二进制沿用第 97 阶段同源构建，SHA-256 为 `fe3c5633cab000cc0cda4d37d4d28621edd8b27b1aa70e297d3faa65aa759fa9`。第 97、99 阶段的早期包仍来自 `660e56dd`，原历史记录保持原样。

## 可复算的结果

**[已验证]** 实际导出文件 `manifest.json` 与原生测试标准输出中的清单逐字节相同。新清单 SHA-256 为 `27e8ba3ab2127eb9f930dcb853a63daa407033842a51d686b6f64abd3770eb5a`。四个导出目录内每份包都经过同版 Rust 库的 `Packet::decode_for_settings`、目标 ID 与高度检查、`encode_for_settings`，逐件与原字节比较相等。任务、owner-mismatch、provider-loader 三者包体相同，只有接收上下文或用途不同。连同评估者，共两个不同的目标包。控制项的预期值不能充当实际接纳结果。

| 工件 | 字节 | 跨版本同位置差异字节数 | 本轮作用 |
|---|---:|---:|---|
| manifest.json | 1,507 | 821 | 四个导出条目的声明 |
| application.json | 28,629 | 305 | 固定公开开发配置 |
| prefix.bin | 53,571 | 3,819 | 高度 1 的前缀，重新编码相等 |
| task/packet.bin | 57,412 | 7,334 | 高度 2 的任务，重新编码相等 |
| evaluator/packet.bin | 53,323 | 未比较 | 高度 16 的评估者，重新编码相等 |

前四项对照物均为第 97 阶段保留的旧版原字节。差异统计为两个同长文件中不相等的字节位置数。配置改变了 `ca_certificate_sha256`、`genesis`、`genesis_time`、`network`、`network_policy`、`parameters`。全新开发夹具的时间和证书等字段也在变化，无法单独归因于代码修订。

**[已验证]** 首次标定中 `prefix106.rs` 只读导出模板的临时副本，确认前缀为原链头、任务尚未存储，获得真实前缀后创建另一高度 0 的空库。二次标定由 `open106.rs` 从冻结的两包重新解码，并再创建独立空库。两个助手的接纳次数均为 0。两轮各执行 13 次固定的开发 CLI 调用，其中 4 次前置、7 次任务、2 次末尾重读。每轮仅各提交 H1、H2 一次。每轮原始输出共 23,659 字节，两轮 13 对文件逐字节一致。最后两个活动深度分别为 1 和 0，`accepted_task` 为空。这里的 26 次命令来自标定，未包含任何下一轮私仓调用。

## 初次退出与恢复

**[已验证]** 初次独立编译 Cargo 报告完成，132 个编译产物均为首次构建。主机同时存在其他工作，编译后空余容量低于 54 GiB，外层脚本退出 1，未运行导出测试。仅在自己的新临时检出对 `evidence/` 做稀疏处理，41,911 个索引条目保留，36,222 个归档文件不再物化。观测到磁盘空余从 55,457,861,632 恢复为 59,335,344,128 字节。再次预检后 132 个产物全部复用，编译确认和原生导出各自退出 0。原机 `inspect106.py` 重读 7 次项目预检、8 个指定源文件、162 份锁定依赖、Cargo 两轮终态、10 份原生导出文件、两套本机命令与私仓候选对象。Rust 和 Cargo 均为 1.95.0，系统 OpenSSL 报告 3.5.5。没有在本轮重编第 97 阶段的节点 CLI。

## 独立复核

从本目录使用 Python 3.11 或以上版本。以下核对只读取现有记录。第一项检查清单中的全部文件，后续按固定选择器核对退出、字段、摘要、标定字节及补丁范围。

```sh
sha256sum -c SHA256SUMS
python3 -IB test106.py
python3 -IBO test106.py
python3 -IBO proof106.py | cmp - verified106.json
python3 -IBO verify106.py runs/cli_only_106 | cmp - calibrated106.json
```

原始工作区仍在时，可额外重读旧包、新包、二进制、Cargo 记录及指定源目录，校验同一批字节和候选 Git 树。第二条命令中的原始目录与当前离线材料目录分开。

```sh
python3 -IBO inspect106.py "$R4/step106/export" | cmp - inspected.json
python3 -IBO proof106.py --original "$R4/step106/export" | cmp - verified106.json
```

归档包含摘要、原生公开测试清单和标定输出。离线模式不能单独重做 Rust 解析、核对数据库文件字节或替代执行系统的原始见证。原始数据、Cargo 缓存、测试可执行文件、存储目录及应用配置均留在原机。补丁中含私仓测试上下文，全包只供私仓内部复核。

## 运行方式与边界

公开导出器的路径为 `trillionnium/crates/trnm-pon-node/tests/pq_application_local_cli/export.rs`。从同一干净的公开版本和独立 Cargo 目标目录运行下列选择器，先在本机准备好锁定依赖和 OpenSSL。输出路径必须绝对且尚不存在。导出器接受外部传入的提交 ID，单看这一个值不能证明构建来源。原始流程还通过源码树、具体文件、锁、构建记录和二进制指纹作交叉核对。

```sh
bash scripts/project-preflight.sh
export HEPTA_PON_CHAIN_SOURCE=878b8f9bbdd03b642ff9745283126232fa83210e
export HEPTA_PON_NPQ6_FIXTURE_OUT="$NEW_ABSOLUTE_OUTPUT"
cargo test --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --features pq-native-openssl --test pq_application_local_cli -- --ignored --exact export::export_ordinary_npq6_task_and_evaluator_control_material --test-threads=1 --nocapture
```

`export106.py` 保留原来的隔离构建调用。`sparse106.py` 与 `resume106.py` 只对应原机一次性磁盘中断恢复。`calibrate106.py`、`bind106.py` 和 `adapt106.py` 以本批固定的输入和原机布局为前提。重新导出的新字节应另做标定，不能沿用本次冻结的哈希结果。

**[已实现]** 新测试引用 474 字节，SHA-256 为 `1fc7af8ec38b8b701660e010ca139e39920859d2f0562071f3f0221b2cb0c45f`。`test-only.patch` 以私仓 `4d5713289010f588d1bd5bdbb463b8416384958c` 为父，仅变动两个测试支持文件的 11 个等长字面量。`git apply --check` 通过，独立推算候选树为 `c6f7d0ba7cbca8beab71411e826ddff500afba45`。调用方可在新原机目录按 `exchange106.py` 的 `prepare`、`relay`、`after` 与一个显式选择的受控用例衔接，再执行 `python3 -IBO verify106.py --linked "runs/$RUN_NAME"`。还需独立复核私仓构建、真实调用出口、阶段与运行器退出。

**[未解决 / 纯概念]** 本批材料不证明外部采用、真实客户授权、普通信用、模型收益、网络终局或生产启用。后续同源普通使用的实际联测应独立计证。
