# 首次统一源的 workflow 验证失败与最小修复

实际 push run 为 [52856512962](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52856512962)，source 4010cf9be3ca9060a0268ddd274a6410c45d4b37，tree 8f2ce95e863ac64f26232a701ad26f039dae25ae，分支 research/decentralized-cell-continual-20261229-b949，attempt 1。创建与完成均为 2026-12-30 22:50:39 UTC，结论 failure。实际 jobs 返回空数组，commit check-runs 也为空；没有运行任何 Python 控制、Rust 编译/测试或 fix/fmt。相邻文件保留 GitHub 的真实 run/jobs JSON。

本次实现的 job-level env 错误使用了 runner.temp。GitHub 的[官方上下文可用性表](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#context-availability)明确 jobs.<job_id>.env 不允许 runner 上下文；它只能在已分配 runner 的相应 step 等位置使用。此配置缺陷与零 job 的 workflow 验证失败一致。工具未取得额外 annotation 文本，不能虚构服务器未返回的详细诊断。

最小修复删除两处 job-level runner 表达式，在 checkout 后、原 initialize 前增加一个 run step，从原生 RUNNER_TEMP/GITHUB_RUN_ID/GITHUB_RUN_ATTEMPT 构造原样的两个绝对路径并写入 GITHUB_ENV。所有后续消费者继续使用 QUALIFICATION_OUT/CARGO_TARGET_DIR；来源、路径隔离检查、初始化后的共享 110 分钟预算、120 分钟 job 上界、七阶段命令、原 nextest timeout/retry、动作 pins 和最终 fix/fmt 顺序都不变。

本修复在独立分支交协调者审查后再合入；没有重跑失败的 4010 源，没有变更 Rust、Cargo/Bazel 锁、测试或 original Mac e468 请求。修复的 workflow 仍须由新准确 source 的真实 GitHub job 验证，尚不能声明通过。
