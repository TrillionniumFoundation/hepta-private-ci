# Drain 夹具单次 hosted 门：待执行源码

## 固定范围

源夹具来自 `1298ce9a34cd4813870a5fef77beba17be4309d2`，前像是最新已读主分支 `3a17a043393dd6f9612f8a1f7d9f85effc7ec86b`。
仅验证既有 Unix 测试 `owner_service::tests::owner_service_invalid_durable_drain_does_not_acknowledge_or_reopen`。
本文件冻结时没有编译、没有运行该测试，也没有移动 ref。

入口仅接受同仓 PR 8951 的 synchronize 事件、before 为 `703718b8808df99c9e36f888d806ea12d1e6aa20`、run_attempt 为 1。
最终 head 由根代理完成并发整合后确定。入口检出事件 head；旧主分支、旧失败 head 及 PR merge ref 均不替代它。
完整测试文件必须保持已审后像 SHA256 `3737660246ad4f1475d5f19a51ea17d43eb755496b0dc8863394ce763cd31398`。
若同路径有新的并发修改，先保留新内容并重新审阅、冻结身份，不能覆盖到旧后像以通过准入。

## 原有执行路径

`blocking-ci.yml` 的 Ubuntu 24.04 Hepta scoped native job 是本入口的来源。
复用它的 build-essential、bubblewrap、libcap-dev、pkg-config、用户命名空间配置和四项 Cargo 构建资源环境。
just 固定为 1.51.0，nextest 固定为 0.9.103，安装 action 与 checkout/upload action 均沿用原精确提交。
Rust 编译器仍由仓库 `codex-rs/rust-toolchain.toml` 选择，执行前记录实际版本。
实际调用原 `scripts/hepta_ci_exec.py`、根 `just test`、`scripts/run-nextest.py`，不新造测试执行器。

冻结命令为：

```text
just test --locked -p codex-hepta-learning-artifacts --lib --retries 0 --no-tests fail -E 'test(=owner_service::tests::owner_service_invalid_durable_drain_does_not_acknowledge_or_reopen)'
```

`just test` 仍使用原 local profile。显式 CLI retries=0 覆盖原配置的 retries=1；既不改 nextest 配置，也不运行第二次。
精确名称 filter 加 --lib 和单 package 限定该一项测试。记录必须显示恰好 1 passed、0 failed，命令退出 0，前后完整 Git 身份相同。
依赖仍需正常编译，但不运行依赖测试、原来的其余 23340 项通过测试或整个 shard。
本门为该 crate 的普通默认 feature 路径；它不替代原 feature-unified 全 workspace shard 的完整资格。

已只读追过该 Linux 默认 package 的本仓依赖 Cargo manifests：
learning-artifacts、cell-roles、contracts、intuition、memory-retrieval、types、bellman-operator、ndu、neuron、cognitive-types、infer-core、learning-ledger。
该默认闭包不启用 HIA native 可选依赖，也不依赖 V8 或 Agentd，因此不执行原全 shard 的 V8 下载或 Agentd 资格输入准备。
这里只读得出入口依赖范围，实际 Cargo 锁和构建来源仍由新执行记录绑定。

## 证据与限制

证据目录和 Cargo target 均为 RUNNER_TEMP 下按 run_id/run_attempt 命名的新目录；目录已存在时拒绝。最前 Bash step 将这两个路径写入 GITHUB_ENV，job.env 不引用该层不支持的 runner 上下文。
原执行记录保存完整合并 stdout/stderr 字节、日志摘要、退出码、超时/截断状态、实际 source/head/tree/parents 和前后 clean 状态。
3300 秒命令期限及原 64 MiB 输出限额仍生效；超限或超时为失败，不计通过。外层 job 60 分钟。
入口另保存完整被测夹具、13 个直接相关原件的实际字节身份、编译工具版本和新进程的 umask 观测。
该新 umask 不是旧失败进程的 umask，不能用来补造旧错误 variant 或旧文件权限。
准备、编译、断言、来源不一致等任何失败只保留这一轮原件；没有 fallback、重试或自动换配置。
上传步骤 always 执行；若 runner 被外部强制销毁，可能仅剩 GitHub 原始日志，此时不能声称本地 artifact 完整。

本次修改不会改变生产私有路径检查，也不放松原 `IdentityConflict` 精确断言。
原失败日志仅观测断言不匹配；没有打印实际返回 variant。文件默认权限导致提前 PathBoundary 仅为有源码依据的条件性解释。
原 935374 字节 gzip 的精确大文件登记由根代理统一处理，本入口不修改 allowlist。
