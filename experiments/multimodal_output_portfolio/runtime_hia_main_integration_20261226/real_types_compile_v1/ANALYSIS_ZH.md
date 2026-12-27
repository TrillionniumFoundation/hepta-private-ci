# 真实 hepta-types 接口编译与调用合同验证

## 实际结论

两份隔离提案 `research_contract.rs`、`runtime_envelope.rs` 已在 ROG 用固定 main 的真实、完整 `codex-hepta-types` crate 首次编译成功。原 Rust 文件没有修改，10 个契约测试全部通过。此结果把原来的“源码级接口设计”推进到“真实类型可编译，并已实际验证所列描述符及回执规则”；尚未注册数值 worker，也没有执行新的模型、NDU、FD、VJP 或目标读取。

唯一实际编译作业是 `1a2b577fbed-d253-38c46`，正常终态 `succeeded / exit 0`，完整且 durable 的 normal stdout 为 247 字节，stderr 为 0。Cargo 的原始两流另外完整保存：stdout 13,557 字节，stderr 808 字节；后一份是正常编译进度和测试入口信息。原始编译及测试耗时 3.0257892119698226 秒，子进程 user 1.911044 秒、system 0.447973 秒、累计子进程峰值 RSS 210,268 KiB。`RESULT.json` 的 3.6621607639826834 秒范围包含输入准备和两次 Cargo 子进程，到结果写入前为止，不包含其后的最终 ZIP 封口。

原输出根：`rog:/home/qian-qi/work/ndu-main-real-types-compile-29c21622-20261226-v1`。本次固定界限为 normal 240 秒、100% CPU quota、2 GiB memory、nice 15；Cargo metadata 30 秒，编译及测试 150 秒。没有为通过而提高界限或重复编译。

## 编译输入与隔离

固定 main 为 `26eb2d635916be55600fdd1c47cc4d07d24e2805`。57 份原件包括完整 hepta-types crate、原 workspace Cargo.toml、Cargo.lock 与 rust-toolchain.toml；每份都与固定 Git blob 身份、字节数和 SHA-256 核同。

原提案两文件的 SHA-256 分别是：

- `research_contract.rs`：`c8d939fdc56a034edc65d490ec092d277b83929bd130440afd3e8d0ed2e8980b`。
- `runtime_envelope.rs`：`8761233f44e3138f7cab151472e1bd8bc58ef6d6d23a8d4eda9f074587618c07`。

新的外层 workspace 仅容纳真实 hepta-types 和隔离 bridge。workspace package 元数据、lints、sha2 依赖声明及 dev profile 与原 main 对应部分相同。bridge Cargo.toml 仅移除原独立 `[workspace]` 声明以加入这个 workspace，并显式加入一个测试 target。完整原 manifest 和新 manifest 同时保留；没有修改线上 checkout 或 ref。

执行使用显式 Rust/Cargo 1.96.0 二进制，实际工具 SHA 在 `TOOL_IDENTITIES.json`。新的 `CARGO_HOME`、vendor 和 target 都在独立 owned 目录。Cargo 从 `/` 启动以避开用户目录的祖先 Cargo 配置；根目录如有未计划 Cargo 配置会拒绝。仅从已存在的缓存复制 10 个包归档，逐个要求其完整 SHA 等于固定 main lock checksum，再生成独立 vendor 校验文件。没有下载依赖、安装工具或调用 rustup。

先执行 `cargo metadata --offline` 解析并保全原返回，再核对 10 个解析包版本及 checksum 全部等于固定 main。随后唯一 `cargo test --offline --locked --jobs 1` 编译测试。解析锁共 10 个 registry 包；实际 x86-64 编译日志显示 9 个 registry library，libc 的解析存在不等于该目标实际编译它。原完整 main 的其它 workspace feature 合并没有在这个小 workspace 中重演。

根代理已报告最新 main `0767cb0774c4ef2829f6b432d2f503ae95d9851e` 相对固定版本仅有 research 目录新增，hepta-types/execution_contract 没变。这里仍以实际固定输入为验收对象；最新相关输入是否同字可另引用根的 delta 证据，不把本次小 crate 验证写成最新 main 或全仓 CI 通过。

## 十项实际验证

| 测试 | 实际检查 |
|---|---|
| Learned22 请求 | 22 块、829,263 词的描述符能生成真实 RuntimeToolIntentV1；原生 validate 通过；重复编码一致 |
| Actor23 描述符 | 显式 23 块、829,287 词布局与 Learned22 区分；缺 residual 块拒绝。此项不是 actor 数值资格 |
| 张量和参数布局 | 维度交换、字节长度变化、块次序变化和零摘要被拒绝 |
| 输入及 owner 绑定 | owner、TIAV 顺序、initial mode、参数和 kernel 摘要变化均改变请求原字 |
| 外层调用绑定 | tool、host scope、idempotency key、operation 的变化被纳入 payload 与 common intent digest |
| 请求边界 | 非法 batch、资源界、零 owner 身份和零 deadline 被拒绝 |
| 正常回执 | 用原生 ExecutionReceiptV1/RuntimeReceiptV1 构造的合成正例能完成 join，结果保持 DENY_ALL |
| 回执身份 | operation、generation 和 outcome digest 不一致由真实原生验证器拒绝 |
| 流与终态 | 截短 stdout、Failed/Indeterminate 状态、缺 exit code、过大完整流不能转成成功 |
| 结果引用 | 结果属于另一请求/operation，或 close artifact 为零长度时被拒绝 |

这些测试使用明确的合成 artifact 描述符和合成回执字段，直接实例化真实 main 类型，并没有构造替代 hepta-types 的 stub。测试没有解析科学 artifact 正文、没有真的提交 worker，也没有把合成正例当成真实数值结果。当前接口只校验描述符与操作/回执的一致性。

## 原件保全与复核

`RESULT.json` 为 1,966 字节，SHA-256 `64b3e77351b4a5fbb39810be584414a64cebbf2d9670674ece988ac574805221`。全部 66 个非 self 源码/计划成员的 before/after 身份相同。只读复核器逐项核对正常终态、两层两流、十个实际 test 名、fresh 编译 artifact、锁文件和固定 Git 原件，共 174 条检查通过。复核器没有调用 Cargo 或任何候选数值模块。

实际测试可执行文件 9,141,168 字节，SHA-256 `5cf0e2f17df80917a27bc351083ec7a89d62ac2983845dd48740a663629f1304`，原文件和保全副本相同。完整 `COMPILATION_EVIDENCE.original.zip` 为 2,767,568 字节，SHA-256 `d552336cbcb42177cdec3c70228ed94dcf80e6eb3d0574ce0453dea71afde779`，共 87 成员。远端封口和本机 43 个同 version 分片转存均已完成完整成员 CRC、长度、SHA、EOCD/EOF 与整包 SHA 核对。归档包括全部 source、原始命令请求/返回/两流、验证控制和该测试可执行文件；不声称它还包含被明确排除的 Cargo 临时产物或整个系统环境。

初次直接 `binary_write` 因新父目录尚不存在返回 FileNotFoundError，发生在任何编译前，原错误保留在 `REMOTE_WRITE_00.original.json`。随后唯一正常 create-only 准备作业 `1a2b577a976-d253-38c32` 创建 owned 根并逐字核三份输入，完整 normal 662/0、exit 0。之后首次编译即通过。更早的只读工具链发现失败保留在独立 discovery 目录，未冒称成功，也没有混入本次编译计数。

## 下一实现边界

下一独立版本需要补上真正的 worker，而不是只继续扩充描述符测试：按照内容地址解析 artifact 正文；以原工厂验证 F64 字、boxes、owner/input/kernel/Memory 绑定；在明确配置和资源界下进入已有 numeric 入口；先保存完整真实返回，再形成匹配运行终态和日志的原生回执；由下游独立读取科学结果及 durable 记录。

现行 learned22 objective 的 `evaluate_actual` 和 `evaluate_proposal` 明确拒绝硬质量/部署费用资格，其可用入口是 retained G/M 的 `evaluate_independent_inputs`。新适配必须保留这个区别，不能把旧 hard evaluation 或未来 C 的返回直接冒充成这个诊断目标。live HIA manifest 原件仍有已记录证据缺口；本次 Rust 类型通过不填补该整数执行准入。

新 worker 将放入独立目录实现和源审。本轮不会自动执行新的模型、C、FD、VJP 或修改线上 main/ref。
