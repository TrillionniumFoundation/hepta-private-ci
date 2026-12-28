# 普通请求路径迁移到 8809 候选

[独立提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c05b8d4db114b9638e5108b8a0e275d87e40f575) · [逐文件对象与运行记录](ordinary_port.json) · [主线上的早期独立版本](ORDINARY_DRIVER.md)

基于候选 c701a2538a5301c45fc453ca5a7e5af4b70cc2d3。迁移单次预留、索引、持久账本、观察等待及冷进程核对，保留候选已有的原始接口。新驱动单独命名为 native_terminal_indexed_request。模型服务、授权、观察、撤销和宿主均受测试控制。不能据此认定独立用户在使用，亦不能结算。

## 发现与改动

两项历史重开测试先遇到临时目录配额不足。切到项目提供的宿主临时目录后，持久化用例仍可遇到状态锁占用。应用服务的回调可能在宿主清空后继续持有强引用。现将回调限定在原提示管线的弱引用上，实际执行时才获取管线与本次调用所需的强引用。未开始的旧回调遇到已关闭的管线会明确失败，正在执行的持久操作可完成。继任者的文件锁保持独占。另将恢复测试中的输入对齐当前采用的有效样本。

## 在 Linux x86-64 上复测

Rust 1.99.0，同源构建 Codex，锁定依赖，单测试线程，临时目录位于 /var/tmp。2026-12-28 UTC 12:25:29 到 12:39:37 的连续八条命令都返回 0。日志摘要按原始字节求 SHA-256，顺序摘要按下一行方法生成。各组有交叠，禁止相加作为独立用例总数。

~~~python
ordered = [line.split(") ", 1)[1] for line in lines if re.match("^ *PASS ", line)]
digest = hashlib.sha256(("\n".join(ordered)+"\n").encode()).hexdigest()
~~~

|范围|通过|未选或忽略|
|---|---:|---:|
|提示运行时|33|2846|
|历史重开两例|2|639|
|原生应用服务|75|566|
|普通路径和历史|32|609|
|提交边界、持久驱动、历史和新增索引驱动|9|1|
|共用终端运行时|50|2829|

另两条是 CLI 构建和有针对性的 Clippy 检查。仍有警告，未证明整个工作区通过。取回独立分支后，逐项检查候选基线与远端提交的差异集合，要求等于工作树上 16 个改动和 8 个新增文件的并集。逐文件重算 Git blob 并同时比对提交、上传清单、物理工作树三者。全部 24 项一致。没有变更原 PR 或主线。

## 复测入口

在该提交的 codex-rs 目录运行。以下仅列出可独立复现关键断言的筛选命令，附加关闭重试。CLI 必须指向当前源构建产物，按本机配置设置 CARGO_TARGET_DIR。

~~~sh
export NEXTEST_TEST_THREADS=1
cargo build --locked -p codex-cli --bin codex
export HEPTA_COGNITIVE_TEST_CODEX_EXE="$CARGO_TARGET_DIR/debug/codex"
just test --locked -p codex-hepta-agentd --lib --retries 0 prompt_runtime shared_terminal_runtime
just test --locked -p codex-hepta-infer-worker-host --lib --retries 0 native_app_server::tests ordinary_
just test --locked -p codex-hepta-agentd --retries 0 --test intuition_policy_commit_boundary --test native_terminal_capture_durable_driver --test native_terminal_capture_durable_history --test native_terminal_indexed_request
~~~
