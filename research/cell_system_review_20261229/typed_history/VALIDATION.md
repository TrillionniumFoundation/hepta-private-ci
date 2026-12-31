# Typed Cell 历史读取：实现及实际验证

## 已完成的范围

在阶段 C `613d138b3ffeaf1e316ef00050c392cf33efefb9` 的 Rust 源码上，将历史返回对象和 `witnessed_history` 泛型化为 `K: CellKernelV1`。历史 snapshot 保留完整 `K::Checkpoint`；默认参数仍为 `SparseConfig`，原 `activation_q24()` 仅对 Sparse 特化可用。没有通过投影或类型转换丢弃 Temporal V2 的 Q61 低位。

生产扫描算法和条件分支保持原样：仍检查全部 CJ03 frames 和请求之后的 suffix、精确 commit 身份、最终独立 witness；仍保留健康 fencing、游标恢复、64 查询及 1 MiB 源材料上限。该材料上限不是 RSS 或线缆字节测量。

两个新增持久 journal 测试覆盖：

- V2 已提交状态的 Q24 投影全零但 Q61 低位非零。后续更新、reset、新 pending、重开和新提交后，历史对象仍与原完整对象相等；旧历史不能冒充 current export。
- 同一 journal 的 Sparse、Temporal V1、Temporal V2 类型身份保持。逆序查询、后续提交和冷恢复后仍返回原完整对象及 variant。

读取前后比较 journal/witness 字节、锚点、非 EOF 游标、live snapshot、pending admission，以及模型和 encoder 调用计数。既有历史负例和容量测试一同参加本阶段 crate 回归。

## 源码身份与执行

实际 host 为 ROG，job 为 `1a2c0e14acc-49c7-138e7`。执行前检查44个 baseline 条目：42个阶段 A/B/C 源文件身份、历史扫描原实现，以及新增测试文件尚不存在。源文件和测试的原始实现说明见 [TYPED_HISTORY_IMPLEMENTATION.md](../validation/TYPED_HISTORY_IMPLEMENTATION.md)。它保留测试前的静态冻结身份，本文件记录后续真实执行。

| 阶段 | 结果 | 命令耗时 |
|---|---|---:|
| `just test -p codex-hepta-neuron --locked --retries 0` | **363通过，0失败，0跳过**；runner报告7.530秒 | 12.562秒 |
| Agentd、infer-worker-host、intelligence 三个消费者 `cargo check --all-targets --locked` | 退出码0 | 167.288秒 |
| `just fix -p codex-hepta-neuron --locked` | 退出码0 | 8.407秒 |
| `just fmt` | 退出码0 | 0.546秒 |

最终 durable process state 为 succeeded、退出码0、输出完整且持久，terminal publication 已确认。记录见 [PROCESS_STATUS.json](PROCESS_STATUS.json)。这些是本阶段的执行；没有将阶段 A 的472、阶段 B 的348、阶段 C 的361相加作为同一个最终树的测试数。

三文件集合身份按路径排序连接 `path + NUL + lowercase SHA256 + LF` 后计算 SHA-256：

| 集合 | SHA-256 |
|---|---|
| 测试前 | b9cb9eb54cc624d5e54c741e4ed43fae76e3f3c3d8fdbf39aa25f135ccabae5b |
| fix/fmt 后交付 | d881d7560057e5e8675f8af2baaddae488c608b125098c11486c27519bf9229b |

测试和消费者编译期间三文件未变化。fix/fmt 后，生产历史扫描与模块挂载文件逐字节不变，仅新测试文件发生换行／缩进变化；逐 hunk 已复核，无语义改动。无不属于本阶段的 Rust 文件被改变。遵循仓库 AGENTS，本阶段没有在 fix/fmt 后重复运行测试。

固定源、完整命令与前后哈希见 [TESTED_SOURCE.json](TESTED_SOURCE.json)、[FINAL_SOURCE.json](FINAL_SOURCE.json)、[VALIDATION_RESULT.json](VALIDATION_RESULT.json)。八个命令日志均保留压缩原件的公开版本，仅替换测试 checkout 路径和 operator home 前缀；原始／公开日志长度和摘要分别见 [LOG_MANIFEST.json](LOG_MANIFEST.json)。传输 bundle 为62257字节，SHA-256 `161987c97e41dd9651d71d0e8aa4c0656df846958a82470e7fa9e3fdcb553220`；解压 JSON SHA-256 为 `dc340bd0a7eca1d34fd4fb658518759b938d981e560698175bde77fa061d41b2`。

## 与 LEARN 和 RSI 的关系

本阶段关闭的是 typed 历史读取的接口缺口。它使已接纳 kernel 的学习候选和审计消费者能够取得原类型、原精度的已提交状态；历史观察仍不授予当前训练、写入、执行或采用权限。

`propose_cell_update`、专用 MEM/PRED 学习、后继参数迁移和真实 provider 接线仍需各自实现与验收。没有据此将泛型训练算法、完整 LEARN、生产学习闭环或一般 RSI 标为完成。
