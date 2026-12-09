# Chain mixture V2：集成交付摘要

2026-12-09。已交付 [草稿 PR #1089](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1089)。

## 固定身份

- Head：`fix/chain-usefulness-mixture-current-20261209-0910`
- Commit：`9d2a030509ec243c296b3ce9154a008961eecf4a`
- 唯一 parent：`2ef39f13e29ebd34967d27861b581bacf5ae9293`
- Tree：`72b64be628bd6d5ab81673d3cbae94985734346c`
- PR base：`fix/chain-retained-panel-inputs-20261208-a892`
- 仅 3 文件，645 行增加、17 行删除；未合并或激活生产。

## 改进及验证

V1 固定 λ=1/2 的 betting process 控制假阳性，但某些正均值备择下期望对数增长为负。V2 将七个预先固定的小投注账户及一个只依赖历史的自适应账户按 1/8 相加。条件零假设下保持超鞅；在明确的 i.i.d. 正均值条件及无管理上限时获得渐近检测一致性。有限 4096-cluster 上限仍可能不确定。

27 项 clustered-usefulness 回归、4 项 retained-panel FIFO 输入回归和项目 preflight 通过。独立审阅覆盖精确财富、停止时刻、事务中断、冷恢复和风险预留原子性。远端三个文件的 Git blob SHA 与 SHA256 均重新下载核对；完整 tree 与本地预计算 index 相同。

旧 7631 分支与当前 FIFO 基线分叉。原实现及审阅的两次提交在当前依赖链已逐字节重放，25 路径和 2 路径的 raw diff 分别一致，见 `REPLAY_EQUIVALENCE.json`。新补丁接在 2ef 上，保留 signed dual owner heads、unique-maximum action contract 以及 FIFO 拒绝修复。见 [固定比较](https://github.com/TrillionniumFoundation/Trillionnium-Chain/compare/2ef39f13e29ebd34967d27861b581bacf5ae9293...9d2a030509ec243c296b3ce9154a008961eecf4a)。

## 兼容边界

现有 retained-panel controller 仍直接使用 V1，没有暗中切到 V2。controller 将被改模块纳入 source pins，所以旧 enrollment 不能自动获得新 source 的资格。V2 需要新的 namespace、明确分配的全局风险预算及 fresh source-pinned enrollment。

本次没有重跑完整 Rust/Clippy 或 native-owner 实验，也没有证明真实用户任务的净收益、全局风险账本、防 Sybil 结算或生产共识资格。固定计数账本与理论检测能力不等同于训练加速。

## 三文件内容身份

| 路径 | SHA256 |
|---|---|
| scripts/dev_clustered_usefulness.py | 264d9268b13783e9ee3ad4e3d66ed309f84121b4a954988ed2692e001d4db40c |
| scripts/test_dev_clustered_usefulness_v2.py | 6a1ccded380916a7851bd950573d4ef3621a8545ef97ecc6f18a54e569819564 |
| docs/development/CLUSTERED_NET_USEFULNESS_V2.md | ee8ff0e2d9b6dc8f5fd87cc574f0a5868ed82100ed5a7925cfe16f4780ea72fc |

补丁文件身份另见 `PATCH_MANIFEST.json`。完整验证原件由本轮审计工作区保留；本摘要只公开交付身份、验证结论与适用边界。
