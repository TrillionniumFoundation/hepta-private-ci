# ROOT 对 production façade 提案的实际整合门

Batch14 已接收：71584a 正常 exit0，459 项核查，累计693路径。四个 proposed postimage 已完整核对，尚未应用为生产源码。

当前研究分支提交8f4a8a2343c8576847ab28aba00fd00eadd28de2的四个原文件均已正常完整读取，Git blob与提案preimage一致。

ROOT完整读取根AGENTS.md（faa57cc0db48123e1011f1eb47692cd3bbbcfc3a）。Rust测试必须使用just test；依赖变更须在仓库根运行just bazel-lock-update并同批包含MODULE.bazel.lock；格式化使用codex-rs下just fmt；缺失正常工具应安装。原提案直接cargo test只作为未执行建议保留，ROOT将改用对应just入口，保持精确测试选择和恰好一项测试真正执行的要求。

本地有git，没有可用cargo/rustc。现有Library目录为审计原件与提案，不能当作完整可编译checkout。ROOT正在通过配置的HeptaRuntime主机找完整工作副本与工具链。未更改功能默认值、writer权限、恢复约束或测试，没有声称Cargo/Bazel或部署已通过。

冻结原件保持；实际应用、锁文件生成、格式化与测试须有后续正常执行记录。
