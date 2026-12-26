# 两仓进度复查

2026-12-26 11:16–11:22 UTC。最初的[主线及研究分支审计](AUDIT.md)和[链侧审计](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/984e9c48f3d3c491d9154bef586d7b9cea9a9450/qualification/cell-routing-20261226/AUDIT.md)保留原始时点。两条 main 仍为 da9e4800 和 660e56dd。这里另外读取四条正在推进的研究分支，以及六项集成或研究候选。不是第二次全量分支枚举。

## 六个候选

[固定头、状态分布与失败名称](followup.json)按提交读取并核对条数及编号唯一性。工作流是 Actions 运行，检查是该提交上 GitHub 返回的 check runs，一次工作流可包含多项检查。两个计数不能相加，观察也非原子。0 次失败但仍在排队不代表通过。

| 候选 | 提交前缀 | 失败工作流 / 全部 | 失败检查 / 全部 | 当前判断 |
|---|---|---:|---:|---|
| [Hepta #8811](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8811) | 3706286e | 1/3 | 5/47 | 阻断 CI 失败，目标为研究分支 |
| [Hepta #8795](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8795) | 77db76ad | 1/3 | 4/47 | 阻断 CI 失败，目标为修复分支 |
| [Hepta #8806](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8806) | 96bb8dfb | 0/4 | 0/9 | 新头，9 项排队 |
| [Hepta #8809](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8809) | cfdfe08e | 0/64 | 0/88 | 88 项排队 |
| [Chain #1107](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1107) | f1c354e8 | 8/20 | 33/136 | 涉及契约、外部证据和跨架构等失败 |
| [Chain #1118](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1118) | 56b7bce0 | 0/32 | 0/69 | 61 项排队、5 项执行中 |

这里核对的是状态与范围。处于不同基线、不同头的失败不能自动归因到某个 Cell 算法。所有六个候选在观察时均未合并。

## 研究分支的增量

- [Hepta e175](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b18f33c543ab6511ab8921764ce558e4e630a546/research/cell_utility/circuit_transfer/JUST.md)保存了序列缓存 is_empty 的独立补丁和三库投影。报告为两台 Linux 端各两次 509 项，未修改产品源码。本机没有 Rust 工具链，未将这些运行记入本机复验。[同一分支的其他结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b18f33c543ab6511ab8921764ce558e4e630a546/research/cell_utility/circuit_transfer/INDEX.md)包含四端试验、本地只读查询、条件图和隐藏层编辑，仍需独立受益证据。
- [Hepta e814](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ff981fb6e67e6ce3a1f91f5535eddae17b902484/research/cell_utility/budget159/stopping/nonlinear/weighted/weighted.json)已记录归一化读出、撤回和恢复的候选摘要。对已有试验的拟合回放不构成新用户的外部评价。
- [Chain e175](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/31b92f72e73cdffe0c56a73f07d9c2efb185b1e6/qualification/trajectory-useful-learning/circuit_transfer/README.md)在另一个四来源面板报告 4/24 的正平均贡献与负末次贡献，工具子集为 11/24。计价也暴露了与低查询成本规则并列的情况。这和本目录的三来源组合有不同分母。
- [Chain e814](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/5887050e1158511e077e7ab46d2929d95e286a48/qualification/trajectory-useful-learning/public_fit_next.md)已把交叉检查扩展至 431 个分支头，51 个候选路径与对象组合仍最多覆盖 31/60 个位置，新增集合没有同时满足两项历史排除的材料。这个 431 属于该分支的后续清单，本目录初读为 429。把已公开过的回放复制到新分支无法补齐独立材料。

## 12:48–12:49 UTC 再查

[逐项记录](progress12.json)按同一口径保存。两条 main 均未变化，六项仍未合并。Hepta #8811、#8795 和 Chain #1107 的提交及失败数与上表相同。以下三项已换头。

| 候选 | 当前提交前缀 | 工作流 | 检查 |
|---|---|---|---|
| Hepta #8806 | cf0d2763 | 3 排队、1 取消 | 38 排队、2 跳过、1 成功 |
| Hepta #8809 | e3e6382c | 56 排队、8 等待 | 87 排队 |
| Chain #1118 | 800125f7 | 12 排队、19 等待、1 运行中 | 61 排队、5 成功、1 运行中、1 中立、1 跳过 |

另四项来自各自分支的源码或报告，未计作本目录的新实验。

- [Hepta e175 四端低秩合并](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/efdb28140c2c1cec27af125a1f0b8044e18222df/research/cell_utility/circuit_transfer/TRANSFER16.md)报告 16 组系数一致，16 维联合更新八轮均落后未压缩解。追加来源三升五降。共享表示下的低秩近似有可测损失。
- [Chain e175 接收方计时](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a213e3f9a52eadcb970b9b68b7422d3dd21b8d0e/qualification/trajectory-useful-learning/circuit_transfer/SELF_CHECK.md)指出接收方已持有统计和系数时可本地再生数值证据，比随包发送少 7,888 字节，耗时增加约 14–16 毫秒。没有测量实际端到端吞吐。
- [Hepta e814](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3152a268abbc7085ed0605f519cc3ad4fca28daa/research/cell_utility/neuro_joint/student_teacher_continuation/verify.py)增加对吸收边界后继价值、预选上限与相邻值的复核。代码检查的是既定候选的预算边界。
- [Chain e814](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/428c912e5ef95f53b3475158be56f861d7c8c4a1/qualification/trajectory-useful-learning/public_fit_next.md)将路径与对象联查扩展到 304,988 组，已分类组合没有变化。按乐观上界仍缺 29/60 个位置。

本目录的[独立账户约束复算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/6eca5e6d48dbd72bf3b44ea3f36c2c9ed3bdef2f/qualification/cell-routing-20261226/FRONTIER.md)表明即使给出任意共同混合概率，23 个既有策略在逐账户无退步约束下最多仍是文字规则的 203/284。下一步检验能否在决策前识别适用情形。
