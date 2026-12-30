# 主线 signed outcome 候选与实际验证

## 改动解决的问题

Signed upgrade 通过 `with_slot` 借用当前 slot 时，slot 已暂时移出 map。原 `preflight_upgrade` 再从 map 查询同一 slot，会拒绝本来有效的请求。本候选把共用检查提取到接收实际借用 slot 的内部入口；公开预检仍从 map 获取 slot，signed 路径直接使用原 owner 持有的 slot。Release refresh、authority 检查及原检查顺序保持在相应准入边界内。

Prepared intent 的写入、控制 revision 更新或后续 effect/Queued 持久化一旦报错，现有 owner 不能仅凭错误就证明请求没有产生持久效果。候选将这些不确定结果归为 `SignedMutationIndeterminate`，避免向调用者返回可安全重试的普通拒绝；已知的前置拒绝继续保持前置拒绝。内存中记录 RecoveryRequired 的路径仍保留，其落盘失败不会被当作已成功落盘。

四个新的 daemon 级测试分别覆盖：实际借用 slot 成功到达 durable queue；Prepared 后 driver 失败返回 indeterminate；拒绝 grant 不产生发布或控制 revision 前进；已有 intent 无法读取时保留 unknown outcome。它们使用实际 daemon 签名准入、registry 与 journal 路径，不只是比较静态枚举。

## 两个可分开审阅的源码阶段

本候选的最终源码补丁较大，主要包含测试支撑代码。提交按两个依赖阶段拆分：

1. 六条路径的 native paired fixture 支撑：提取原 child handlers 到共享模块，由小型独立 binary 和原测试调用，增加 Cargo/Bazel 绑定；Linux 调试信息压缩只作用于该 fixture binary。这个阶段约 578 行增加与删除，包含原 handler 的机械搬移。
2. 五条路径的 signed outcome 修正及 daemon 测试：约 604 行增加与删除，其中新测试模块 512 行；同时保留 daemon 测试的短 socket 根目录与可选原件留存入口。

这两个提交的**组合最终源码**才是此处完整验证的对象；拆分提交没有被冒充为两个独立验证的候选。实际 final patch 的 11 条路径与 14 个完整源码文件身份见 `DELIVERY_BINDING.json`。

## 实际验证与原件

基线为 main `7b19b2269f57776d464d0f5364dd601a2765ba2b`。在原生 Linux 执行环境，对精确候选运行了 `just test` 的 supervisor 包门：127 个唯一测试身份全部通过，0 retry；保留一个原有 ignored helper `paired_child_process`。Nextest UUID 为 `76d66fa8-3a8e-4bda-87bb-4b31b7f268bd`。完整 XML 摘要、原命令、源码前后快照及独立核验在附带原件中。

随后实际执行 `just fix --locked -p codex-hepta-supervisor` 和 `just fmt`，均退出 0。Fix 未改变源码；fmt 只改变两个文件中的六处换行或可选尾逗号，已逐处静态审阅。按照仓库规定，格式化之后没有再运行行为测试。本分支源码逐字复制该最终格式化产物：完整补丁 SHA-256 为 `aa0e1ce880427126f7a4d08034bd8a5f054e6e36b2cd244c679f7d80a13f9ef1`。

`NATIVE_ORIGINALS.tar.gz` 保留 54 件完整原件及核验文件，成员清单、逐文件大小与 SHA-256 在 `DELIVERY_BINDING.json`。所有成员已解压重算摘要。较大的运行时 fixture 原始内容归档继续保留在原远端，随此交付提供其清单及完整流式核验结果；此小型交付没有假装包含该大归档。

## 仍未闭合的范围

此 PR 保持 draft。127 项结果只覆盖记录中的 Linux/Rust 工具链；没有把以前另一基线上的 136 项结果转移到本候选，也没有宣称已覆盖 Bazel、macOS、Windows 或所有 Linux linker。

审阅发现明确的可移植性待办：fixture 的 `--compress-sections` 参数目前按整个 Linux 条件选择，而该细粒度参数依赖所用 linker 的能力。Rust 自 1.90 起为 `x86_64-unknown-linux-gnu` 默认使用 LLD，不能从这个单一 target 的默认值推断所有 Linux target 或显式 linker override 均相同。主线 `.cargo/config.toml` 没有为所有 Linux 强制 LLD。后继工作将确定最小兼容修正及独立资格；已经验证的这批源码和原件保持不变。

官方依据：[Rust 1.90 发布说明](https://blog.rust-lang.org/2025/09/18/Rust-1.90.0/)、[LLVM LLD 选项定义](https://github.com/llvm/llvm-project/blob/main/lld/docs/ld.lld.1)、[GNU ld 选项](https://sourceware.org/binutils/docs/ld/Options.html)。GNU 文档对普通 `--compress-debug-sections` 的支持不能自动证明细粒度 `--compress-sections` 的兼容性。

Agentd 原有 currentness/handoff 延迟失败是另一条仍在继续诊断的链，不由本 PR 的 supervisor 测试通过而闭合。本候选也不声称模型效用改进、自动策略采纳或 RSI。
