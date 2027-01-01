# main.rs：完整 1–44 行复核

1. TopCli flatten CliConfigOverrides 与 codex_exec::Cli；main 的真实返回类型是 anyhow::Result<()>。[19–28] main 把 async closure 交给 arg0_dispatch_or_else，解析 TopCli、把 root overrides prepend 到 inner.config_overrides，再执行 run_main(inner,arg0_paths).await? 并返回 Ok(())。[29–39]
2. 该文件没有 completion-script 分支，也没有 color_eyre::Result、codex_exec::run 或名为 run 的入口；旧笔记这三个说法撤回。真实跨文件链是 codex_exec::run_main→run_exec_session，后者的返回在 run_main 末尾直接 .await。[lib.rs 246、562–582、660] 本文件的 ? 可以继续传递返回错误；不能仅凭入口把所有依赖生命周期都标为通过。
3. 文件头描述 arg0 为 codex-linux-sandbox 时的分派用途，但具体分派实现属于 codex-arg0，不能把头注释算成本文件已经完成全部 sandbox 语义审计。[1–17] 本文件本身没有 helper 构建、神经训练或 NDU 费用计算逻辑。
4. 42–44 只是外置 main_tests.rs 声明。本轮完整复读 1–44，未运行该测试或任何 Rust 门；不修改固定源，不新增 canonical 信用。原 audit7 的 current 适用性与支持范围保持原始记录，后继 -o 修复的额外 arg0 源复核单列，不倒填旧批。

更正：anyhow::Result<()> / run_main 是逐字源码事实，替代原 color_eyre/run/completion-script 表述。
