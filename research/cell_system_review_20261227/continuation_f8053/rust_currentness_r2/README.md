# Rust currentness R2：已执行验证与源码交付

本目录保存 2026-12-27（America/New_York）这一轮的实际 Rust 交付，基于分支父提交 `c695baeb1944d3b65f5d555d1f4fb3854caaca55`。本次更新 36 个 Rust 源文件；原有 21 文件增量与本轮合起来为 53 个唯一声明源文件。没有将旧 21 个文件重新整体覆盖。

## 已完成的工程增量

- canonical Objective 的原始 publication、prompt-owner 枚举和 provider 返回值绑定；provider 与后续 owner 准备使用同一个原始预算和工作槽。
- 原始 deadline 传入七 owner 的各个边界；真实 runs 锁等待过期时保留已提交的 policy receipt，并拒绝迟到 admission。
- parameter plasticity 在真实 owner 解析返回后重新检查 daemon readiness 和宿主时钟；原始 receipt/attestation 不重签、不改时间。有效窗口保持 inclusive expiry。
- 已安装的 Cell sequence owner 保留原 population、Reader、worker、control、单调时钟和 host incarnation；真实状态消费、冷重开精确历史、旧 incarnation token 拒绝和实际 control cancellation 由集成回归覆盖。

## 实际标准门

| 门 | 结果 | 记录 |
|---|---|---|
| `cargo build -p codex-cli --bin codex --locked --profile dev-small` | PASS；真实 CLI `--version` PASS | 原日志在完整归档 |
| `just test -p codex-hepta-agentd --locked --retries 0 --cargo-profile dev-small` | 354 执行、354 PASS；现有配置另跳过 6 项 | default JUnit 与完整 nextest 日志 |
| 原 `qualification-legacy-learning-write` feature 下精确七 owner 回归 | 1 执行、1 PASS | 独立 feature JUnit；未开启生产 legacy writer |
| `just test -p codex-hepta-infer-worker-host --locked --retries 0 --cargo-profile dev-small` | 192 执行、192 PASS | 3 个新 installed-owner 名称精确命中 |
| 两个 affected crate 的 `just fix`、`just fmt`、`git diff --check` | 全部 PASS | `gates-v1/GATE_RESULTS.json` |

agentd 的 17 个必需回归名称由 default 与原 feature 的两份真实 JUnit 联合覆盖。单独 feature 运行有意只选择该原有 cfg 测试，不能把它的其余过滤项说成完整 feature suite 已运行。fix/fmt 后没有仅为格式化重复整套测试；测试时与最终源码的身份以及机械差异分别记录。

实际 CLI：385046688 bytes，SHA-256 `3c375f909ffbf4eed1abdd60833e3d2010e226cf9ba92760958614155dfeadbe`。Cargo.lock 保持 `7fb40fdd6a468b3fde0dd359b1740ffa945fcc8f2f5149e045102ed8cae2119a`。

## 完整性与保留的失败

最终输入核验覆盖原固定索引 10802 项：10777 项保持原样，25 个既有源加 28 个新增源组成 53 个声明增量；无缺失、无未声明变化、无模式变化。原 ROG 工作副本的 21 个既有交付源逐项保持不变。

1. 初始输入校验把 symlink 当普通文件读取，误报 bubblewrap LICENSE；V2 使用 Git 的 readlink/blob 语义纠正，未修改被检源码。V1/V2 两份报告均保留。
2. 第一版覆盖断言额外要求了一个原本被 cfg(feature) 排除的 legacy-qualified 测试。default crate 门本身通过；保留原断言失败后，用其原 feature 实际运行并取得单独 PASS。断言没有删除。
3. scoped Clippy 产生了已有的 compaction_checkpoint_host 两处方法引用改写。完整最终输入审计先如实报告第 54 个未声明变化；随后仅在 diff 与历史已核 patch 逐字节一致时精确撤回。首次失败身份、排除 patch、恢复后的成功身份全部保留。

## 仍未关闭的范围

本轮没有证明跨 owner 原子 snapshot 或全事务 freshness，也没有证明真实 RSI。parameter 检查后的 owner/authority 变化以及首次持久化前的跨 owner 线性化仍需单独协议与实际竞态验证。普通 Cell 的默认安装、typed installation binding、多 operation 行为闭环及后续 owned neural continuation 仍按其独立 blocker 追踪；该交付不把准备好的下一轮候选算为已运行结果。

## 可复核归档

`combined-r2-verified-export.tar.gz` 保存 53 源 union、原始验证脚本、完整 stdout 日志、JUnit、前后像身份、格式化 diff 与失败记录，共 94 个有独立大小/SHA-256 的条目以及 `EXPORT_MANIFEST.json`。

归档大小：278893 bytes。归档 SHA-256：`80fa5517b5cc536c9136b3b5765299da6b3ac30eac28c457fe6a94fa09c37a3f`。

远端受控源码与证据在 `/home/qian-qi/hepta-cell-audit-f8053/currentness-r2`。两次本地 scratch 目录消失不影响这份实际构建源、归档或已执行结果；发布内容从归档逐项重新验证后取出。
