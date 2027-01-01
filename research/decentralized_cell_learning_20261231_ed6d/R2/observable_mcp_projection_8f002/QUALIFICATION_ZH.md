# 可见 MCP 投影原生资格与交付状态

## 结果

基于 `8f002e40209b849d55f56a33a35f3e006a63bf70` 的窄 adapter 投影已经实际编译并运行原 crate 套件：**43 项通过、0 跳过**，包括新增 9 项回归。后续 scoped Clippy/fix 和格式化均 exit 0。生产 owner 尚未接线，未采集真实用户轨迹，未生产训练目标或自动采用权重更新。本目录是可审查源码候选，推送前先交根代理核对差异。

| 原命令 / 阶段 | 真实结果 | 计时口径 |
|---|---|---|
| 首次 `just test -p codex-hepta-codex-adapter` | exit 101；依赖 C 编译器写系统 `/tmp` 时 Disk quota exceeded，测试未开始 | wrapper 内该子进程 wall 21.576 s |
| 相同源码、相同测试命令，任务专属 TMPDIR | exit 0；43/43，0 skipped | wrapper 内编译加运行 wall 381.813 s；nextest 单独报告测试阶段 0.103 s |
| `just fix -p codex-hepta-codex-adapter` | exit 0；一个冗余测试 clone 自动修正 | wrapper 内子进程 wall 186.119 s |
| `just fmt` | exit 0 | wrapper 内子进程 wall 1.278 s |
| 最终补丁 `git apply --check --whitespace=error-all` | exit 0 | 静态补丁检查，非编译/测试 |

这些计时不包括此前 Git 传输、工具 RPC、外层 Python 启动或整个审计工作，不是模型训练性能结果。原测试日志中的 dependency warnings 保留，未声称零警告。原生测试采用既有测试框架和 synthetic fixtures；“真实执行测试”不代表真实 provider 或真实用户轨迹的验证。

## 文件身份

最终补丁 SHA256：`c4dc0307f7ff7253e6ae95f178e540816dd17ae9a33024222ca5d6f9f3c6e682`。

| 最终源码 | SHA256 |
|---|---|
| `codex-rs/hepta-codex-adapter/src/lib.rs` | `2f251be89749b3c009b88c223b45725c00a677e986e4a26aa686ec667636f8d0` |
| `codex-rs/hepta-codex-adapter/src/observable_mcp.rs` | `48b7f2e29549f7ebabdf4d44fc6d79729285ceb0287348b9e7c51d7d200058cc` |
| `codex-rs/hepta-codex-adapter/src/observable_mcp_tests.rs` | `c1d80b811cf6f996d1d18dbb65c8e432688a1801f5257c4614280809165b9216` |

测试发生在 fix/fmt 之前。原实现 SHA 为 `17bf39e73f6dec5c5bd0fb005c2940c61ca31c42bab0e64068f98d54e2788ae7`，测试文件 SHA 为 `6023f81a36c260861a202e6cafdbc5a89d42398e36bf310ba11fa0eacac1799b`。随后生产实现仅格式和尾逗号变化，测试仅移除一个末次使用的多余 clone 并格式化；没有改变断言、候选或测试门。遵守仓库 AGENTS，不在 fix/fmt 后重复测试。

## 保留的失败与恢复

初次固定源 fetch 成功，checkout 达到 240 秒限制后失败，原日志未覆盖。随后观察到独立 checkout 的 git/index-pack 正在缓慢接收重复 baseline 对象；该准备作业在进入源码应用/Rust 命令之前被明确取消并取得终态（stdout 只含两条准备步骤）。之后只读复用已有 f564 Git 对象缓存，在新的独立工作树检出同一 8f002，逐字核验原 lib Git blob 后应用候选。没有重放未知作业，也没有把取消或超时写成成功。

首次实际测试中的 `/tmp` 配额错误与源码逻辑无关。修复仅设置本任务 TMPDIR，沿原 target 缓存和同一源码恢复原命令；最初 exit 101 日志仍独立保留。

## 持久位置

- ROG 根目录：`/home/qian-qi/work/hepta-observable-mcp-8f002-ed6d/`
- 真实验证树：该目录下 `verified-worktree/`，固定基线的本地候选分支。
- 初始未格式化候选：`candidate/` 与 `evidence/CANDIDATE_PAYLOAD.json`。
- 完整日志：`evidence/just_test.log`、`evidence/just_test_002.log`、`evidence/just_fix.log`、`evidence/just_fmt.log`。
- 结构回执：`evidence/APPLIED_SOURCE.json`、`evidence/TMPDIR_REPAIR.json`、`evidence/VALIDATION_TMPDIR_STEPS.json`、`evidence/FINAL_VALIDATION.json`。
- 主验证 durable job：`1a2ccd56c3a-13a23-5008`；工作树源码不会由后续文档整理改动。

上下文/授权真实性、默认关闭的采集范围、原始输入引用、start/completion 配对、容量拒绝、结算后发布和后续训练权限等 owner 接线要求，已另写 `OWNER_WIRING_CONTRACTS_ZH.md`，只是只读盘点，未声称已经实现。
