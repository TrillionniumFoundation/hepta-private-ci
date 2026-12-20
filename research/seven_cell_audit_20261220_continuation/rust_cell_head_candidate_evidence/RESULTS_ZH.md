# Rust Q24 CellHeadV1 参数候选 A1：真实三库验收

## 结论

**2026-12-20，已发布源码在 ROG 新隔离目录中一次通过 9/9 项 Rust 功能检验。** 实际编译了原 `codex-hepta-types`、`codex-hepta-infer-core`、`codex-hepta-neuron` 和新研究适配 crate，使用真实 `CellHeadV1`、真实构造器、规范 digest、SharedEncoder owner/batch 及真实 head 前向。没有用替代类型或 Python 数值模型冒充 Rust 产品 API。

这闭合了“外部最终 Q24 action 权重 → 有来源绑定的不可变 head 候选”这一段。A1 **尚未实现 native delta 的 checked-add、`CellUpdatePortV1`、独立资格评价、采纳或 Rust Agentd 接线**，也没有训练或预测质量改进结论。

## 固定来源与实际入口

新 13 源已发布于 `9f147a2346e09a6d6ffbb2d973ba412bc7438772`，根执行者先逐 Git blob 回读并固定外部 source manifest，再授权本次运行。产品依赖来自固定 main `9b849ab60cb26677831b3fcac409317093e9585e` 的三个 crate：174 个 `.rs`/原 Cargo manifest 共 1,880,825 字节逐 Git blob、SHA-256 校验。新 Cargo workspace 只提供继承元数据、已缓存第三方依赖版本和独立 Cargo.lock；没有改写这三个库的类型或函数。它不等于完整产品 workspace/Cargo.lock，也不证明全仓构建通过。

| 证据 | SHA-256 |
|---|---|
| 根外部研究 source manifest | `0c2704211ba1a85a3454b1acacf72ca3b49f0201d7dfe66b88805db002902116` |
| 正式 183 文件 harness manifest | `8602bef50534edef5bc32195a5b5a164a4766c3b1dce856bcf62afcac9a0aa39` |
| Cargo.lock | `0176e9cb9441044d45ed2f686714d9f63f5be733fb6ab7d301072bb6301d861c` |
| HIA 代理源审报告（未执行模型） | `4f508fa1aef87983099e48b0a2e3ccee8b685f033029bc53ae144e658b653b8e` |
| 正式 RUN.json | `a6ba062d4afd2a6ae37674071d373bfcd20b864011b4171ec0266d176a8b8a3d` |
| stdout.log | `9ce6ef22f831fc9dcb0ecac2706530aa5f32fdbefd6aa8ab7082b3824782ac6b` |
| stderr.log | `7b571a02eaa341a7c5cde9fc14024e606bc4102b7e7758c76eab1bef22e2b305` |
| 源外只读复核结果 | `f57dfbbffc0f4298a3881ac8362c982eb99de39dc0e578a0a57441c08ad0dff2` |

正式入口为冻结 workspace 中的 `just test`，其 recipe 使用 `cargo test --offline --locked -p codex-hepta-head-candidate-research --lib -- --nocapture --test-threads=1`。没有下载依赖，也没有执行依赖 crate 的 tests/bin。ROG durable job 为 `1a294dca4f7-d253-7d7`；唯一实际运行 exit 0，外部 process status 确认输出完整、已持久化、未超时。

## 已实现的合同

`candidate.rs` 限定输入宽度 1–64、action 宽度 1–16、许可坐标数 1–256。坐标只能指向 action 行；全部 bias、value/uncertainty 行、abstain threshold、cell id、encoder digest 和未许可 action 权重保持源值。接收的是区间 `[-8×2^24, 8×2^24]` 内的最终 `i64` Q24 值，拒绝越界，不裁剪、量化或隐式加 delta。参数标识为 `head.action-weight.r{action}.c{feature}`。

mask 的长度分帧与原 `propose_cell_update` 一致，绑定调用者顺序而不排序；重复坐标拒绝。实际变化集合由源值逐项比较得出，不把所有许可坐标都称作已改变。发生变化时使用真实 `Generation::next()`，重新计算原 `canonical_cell_head_digest_v1`，并交原 `CellHeadV1::new` 验证。无变化则直接返回 NoUpdate，保留原 generation 与 pins，不生成 successor。

codec 使用固定 `HEPTACH1` 和 u16 版本 1，明确整数端序、向量形状和上限，拒绝尾字节、未知版本、截断和错误形状。外部 source payload pin、head 语义 digest 和候选 payload digest 分别保存；它们不冒充 Bundle digest。调用方提供的 pin 必须来自独立保留的来源，输入自算 pin 本身不构成来源授权。候选包装保留 source/mask/变化集合；裸 payload 不声称包含训练 lineage。

构造器合法不代表所有输入都通过输出范围约束，更不代表候选更好。正式采用仍需真实前向和独立 EVAL，不继承旧资格。

## 九项实际功能检验

| 检验 | 实际结果 |
|---|---|
| payload 往返、真实类型及规范 digest | PASS；payload pin 与 head digest 区分 |
| 仅实际 action 变化、完整源对象及字节不变 | PASS；mask 中未变化项不进入 changed set |
| NoUpdate 与 generation 溢出 | PASS；最大 u64 generation 无变化仍保留，真实变更则拒绝溢出 |
| mask 顺序、重复项和空集合 | PASS；不静默重排 |
| 原 payload pin 及改后重算 pin 的语义破坏 | PASS；两层分别拒绝 |
| 所有截断前缀、尾字节、未知版本和容量上限 | PASS；解析受界限约束 |
| 禁止坐标、数值越界、输入 profile 越界 | PASS |
| 64×16 模型、256 个实际变更坐标边界 | PASS；未许可矩阵后缀保持原样 |
| 原产品真实 head 前向及旧 generation 拒绝 | PASS；有两次成功前向和一次拒绝 |

最后一项实际断言通过的 Q24 值：action 从 `[16777216, -8388608]` 变为 `[20971520, -8388608]`；value 两者均为 `11010048`，uncertainty 两者均为 `4194304`，abstain 均为 false。数值来自固定测试中的返回值断言；没有另存逐请求 tensor trace。两份 batch 由真实 SharedEncoderOwner 加显式 IdentityEncoder 测试 driver 生成；该 driver 实际调用两次。旧 generation batch 触发真实 `CellHeadError::GenerationMismatch`。

NoUpdate 日志保留 generation `18446744073709551615`。源外复核不导入实现、不执行 Rust，按公开 codec 和原 canonical 字节布局独立重建了该 fixture 的三个身份：payload `e4b1e299091e0d70332c5f09d37f65c77064d0d2c885afb24540e8398fe08cef`，head `4305de392434dc5bf3b6605545ecd628bc987a651590374765f97b388edfa0b3`，mask `c10a9e96fbc964e2a16eaa680e6366846da3c6d5a95e48c15be5770db0bbac7e`，均与实际日志一致。

## 成本与未隐藏的记录

| 项目 | 实测或执行范围 |
|---|---|
| 唯一构建加测试 wall | 6.475802848 秒 |
| 子进程累计 user CPU | 9.315157 秒 |
| 子进程累计 system CPU | 1.155559 秒 |
| 累计 CPU | 10.470716 秒；并发编译使它可超过 wall |
| NoUpdate 构造耗时 | 10,600 ns，即 10.6 µs；单次 `Instant` 记录，不是性能基准 |
| 实际 Rust head | 2 次成功前向、1 次 generation 拒绝 |
| IdentityEncoder 测试 driver | 2 次 |
| HIA native / 训练步 / 新科学标签 | 0 / 0 / 0 |
| 源外只读复核 | 0.222644883 秒 wall，0 新模型/native 调用、0 新标签 |

NoUpdate 成本由显式 `ConstructionAttemptV1` 保留，不放进模型身份，不伪造成训练步数或 `CellUpdateCandidateV1`。这正是避免为进入状态机而制造假 successor 的边界。

第一次离线依赖锁定因本机缓存索引版本冲突退出 101；采用明确的已有版本后第二次锁定成功。它发生在任何 Rust 编译或测试前，原失败完整保留。正式源包首次直传超时，随后确认目标不存在，再经有偏移校验的分块上传和整包 digest commit 成功；没有重启测试。共享盘短时写满造成一份外层 status 的零字节 partial，也原样保留；实际 ROG RUN 和五份原日志未丢失。

编译保留了一项新研究 manifest 没有继承 workspace lints 的 warning；没有修改已冻结源码来隐藏 warning，也没有重跑功能检验。初始 launcher 的固定 `target/debug/deps` glob 没找到实际测试二进制；随后只读取得 stderr 所列真实运行文件的身份，原 RUN 的空 inventory 保持原样。该二进制为 2,177,720 字节，SHA-256 `eb3c303cb276a07806b6b8f682ff4b27088fbbe09bf988664d8c36c6bbe86ad8`。只保存身份，不把 target 大目录装入证据包。

## 下一条真正缺口

下一切片需要把真实原生更新输出解释为明确版本的 delta 或最终权重，逐坐标使用 checked-add/范围检查，并绑定 source payload、数据/credit profile、mask、真实步骤和实际成本，再通过原 `CellUpdatePortV1` 进行候选提案。独立评价、采纳与旧新请求生命周期应继续由已有 owner 语义承担。本轮结果不声称这些已完成，也不构成七类细胞普遍学习能力、RSI、预测收益或全原生 Agentd 的证据。

源码入口：[candidate.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9f147a2346e09a6d6ffbb2d973ba412bc7438772/research/seven_cell_audit_20261220_continuation/rust_cell_head_candidate/candidate.rs)、[codec.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9f147a2346e09a6d6ffbb2d973ba412bc7438772/research/seven_cell_audit_20261220_continuation/rust_cell_head_candidate/codec.rs)、[功能检验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9f147a2346e09a6d6ffbb2d973ba412bc7438772/research/seven_cell_audit_20261220_continuation/rust_cell_head_candidate/candidate_tests.rs)、[合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9f147a2346e09a6d6ffbb2d973ba412bc7438772/research/seven_cell_audit_20261220_continuation/rust_cell_head_candidate/CONTRACT_ZH.md)。完整原始来源、锁定、准备失败、实际日志、外部 pins、二进制补充身份和源外 checker 一并封存；无 target 目录。
