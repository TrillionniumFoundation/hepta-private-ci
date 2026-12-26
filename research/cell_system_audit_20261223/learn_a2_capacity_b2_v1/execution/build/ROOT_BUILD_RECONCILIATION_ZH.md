# B2 单次真实构建：root 核对

这批原件对应固定源码清单 `636b7b3f36ac77abe2d48b1f4a29308dc2fdca12fc874599d8e87b68301089f1`，在产品父提交 `555b6055d7ff17abf1e503821dd95f9839213511` 的独立 checkout 上执行。只有原 A2 的 MAX_OUTPUT 从 128 MiB 改到 512 MiB；另外 17 份候选 Rust 源和 58 份产品参照文件保持身份一致。

原 h job `1a2a6298a8b-d253-17dca` 权威终态 succeeded / exit 0，非取消、非超时，日志与终态已持久。它执行一次 `cargo build --locked -p codex-hepta-agentd --example learn_r1_a2`，单 Cargo job、默认 features，无自动重试。原始 request、start、terminal、双流及命令记录随本批保留。

实际 ELF 为 73,264,664 B，SHA256 `616fe5a91a02414d93540da1113477342f711ef411d4862b9f2cfd6779dde8ac`；其 Git blob 为 `4d4b7b1d7091d53e0fbbf2b15624d1964a7f97e2`。该身份是原构建产物及其完整字节副本，不是从源码清单推断的二进制。

Cargo 子区间 443,329,948,554 ns，子 CPU 423.662131 s，所见子进程最大个体 RSS 2,773,296 KiB。构建外层实际观测区间 444,445,763,470 ns 包括前后来源核查、构建、复制和结果留存；子区间嵌套其中，不能相加。bootstrap 和最后 interval receipt 写入不自计入，历史全部开发成本仍未知。

准备和环境观察是不同原始执行。实际工具为 Rust/Cargo 1.96.0、LLVM 22.1.2、just 1.58.0、nextest 0.9.154；完整工具路径及 SHA 在原环境记录中。共享 target 的只读观察不是排他占用证明，曾有 16 项进程权限不可见；实际构建由 Cargo 自身锁串行协调。

随后原六 CLI 的有限容量资格是另一执行 `1a2a6328db9-d253-17ed4`，有 17 次 Reader 调用；其完整原件和五个外部门另行出版，不能把旧 30 案例 / 133 Reader 写成本次重测。

本批发布时，原 scoped fix 子命令返回 0，但外层因两份既有文件越界而返回 1；原失败已保留，18 份候选仍等于受测源。精确恢复与格式化尚未写为完成。资格 ELF 始终绑定格式化之前的受测源；不能把之后的文本样式变动称为又经过一次构建。
