# Agentd 完整准入边界：实际验证

本目录记录冻结 main `6f9c1d5adba582098378573a56cee66a112c15ec` 上七个 Rust 文件的验证。参数与拓扑可塑性，以及 RunStart、RunAttachContext、RunMarkDispatched，统一使用既有完整 runtime readiness；取消、查询和终态协调保留原边界。

## 实际结果

|阶段|结果|说明|
|---|---|---|
|首次定向编译|exit 101|新测试引用了本 crate 未依赖的 pretty_assertions；改用标准 assert_eq!，没有增加依赖|
|修正后四项回归|4 通过|0.162 秒；326 项是该 filter 未选中项|
|首次完整包|321 通过、3 失败、6 未执行|三个 terminal-capture 集成测试缺少本候选的 codex CLI；原日志保留|
|当前候选 CLI 构建|exit 0|cargo build --locked -p codex-cli --bin codex；没有复用其他源码的 CLI|
|完整包复验|324 通过、0 失败、6 未执行|just test -p codex-hepta-agentd --locked；27.158 秒，23 个测试二进制|
|Clippy 与格式化|均 exit 0|just fix -p codex-hepta-agentd --locked，然后 just fmt；按 AGENTS 不在两者后重复测试|

使用仓库默认 profile、Rust/Cargo 1.96.0、Nextest 0.9.154、Just 1.58.0，4 个 Cargo 构建任务和独立临时目录。没有覆盖 RUSTFLAGS、构建 target 或 debug 设置。既有编译及 Clippy 警告保留。

四项定向回归逐一关闭四个 runtime 前提：参数／拓扑请求经实际 owner 队列返回 Unavailable，五份持久文件字节不变；三个 Run 前进态入口拒绝推进，既有状态不变，取消与读取仍可用。六项未执行来自原有忽略／配置，未新增跳过。Nextest 控制台记录六项；JUnit 只列 324 个实际执行用例，因此其 skipped 字段为 0。

## 原始证据与来源

- [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json) 绑定失败编译版本、实际测试版本与最终格式化版本的七份源码。
- [GATES.json](GATES.json) 保留三次尝试的命令、退出码、耗时与工具版本。
- [JUNIT.xml](JUNIT.xml) 是最终完整包的 JUnit 投影。
- [NATIVE_GATE_LOGS.tar.gz](NATIVE_GATE_LOGS.tar.gz) 保留完整失败与成功日志、原始回执投影、文件摘要、三处格式差异和未交付的自动 Clippy 改动。
- [PROJECTION.json](PROJECTION.json) 说明原文件与公开投影的对应；未裁剪日志行或改写结论。
- [PUBLIC_FILES.json](PUBLIC_FILES.json) 列出这批冻结资料及其哈希；本说明随后追加，没有回写冻结清单。

Clippy 还把 compaction_checkpoint_host.rs 的两个等价闭包改成方法引用。该改动不属于七文件修复，已在独立执行副本恢复，只作为排除证据保留。最终交付源码相对通过测试的版本只有三处格式换行。

未投影的原始私有归档为 120851 字节，SHA-256 `40646b111ea1b82b771b2d3d680e8efff26463c500b3d0434ffa12e9af0a598b`。公开投影以具名占位符替换构建账户目录和临时端点，故压缩包摘要不同。原始私有归档没有发布；以上公开来源已随先前提交保留。

本说明补上总报告到该目录的入口，不产生新构建或测试结果。这些证据支持指定源码的编译、准入回归、包级测试及格式检查；普通请求学习闭环、全仓资格和一般 RSI 另行验收。
