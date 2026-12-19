# FINISH hazard 的原始 CPU 工程结果

原 run [50085041044](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50085041044)、attempt 1、job 154415671402 在提交 `9dfea12208a53375df33c4f9e173c7a408de56f1` 实际成功。本目录保留原始 ZIP、原运行回执及随后一次独立只读核验，没有重新执行 Torch gate。

## 原始结果

| 项目 | 实际结果 |
| --- | --- |
| 固定工程组 | 6 组通过 |
| 完整参数梯度 | 6 种预算拓扑 × 2 种风险参数，共 12 个完整 8 参数梯度 |
| 中央差分 | 原 gate 的 240 个差分对 |
| 非法输入拒绝 | 27 项 |
| 实际 Torch 子进程 | 2.292985960 秒墙钟；1.892942 秒 user+system CPU |
| 子进程峰值 RSS | 331,677,696 字节 |
| 实际约束 | 1 CPU；4 GiB 地址空间；CPU 软/硬 90/100 秒；墙钟 120 秒 |
| 依赖 | Python 3.12.16、NumPy 2.4.6、PyTorch 2.14.1+cpu |
| 退出与清理 | exit 0，未超时，本次自有进程组已不存在 |

风险中性及 eta=3 两个目标分别验证。没有潜在决策的预算拓扑保留可连接的零梯度；强制 FINISH 不增加虚构策略概率。测试同时核对完整费用、终点概率、解析 hazard 梯度及实际自动微分。

## 独立核验

原 artifact 17134316080 的完整 ZIP 是 115,466 字节，SHA256 为
`f718d92515e73cc5ba7314dae6e3d5fe4c2aa4e496540cac56757aab3661d046`，
与平台提供的 digest 一致。全部 54 个实际成员、17 个预先冻结 source pins、隐藏 workflow 及 source 前后身份均已核验。

独立读取器只读取这些原件，采用直接终点概率乘积的导数；它不复用被测 backward continuation 递推，也不使用 LR score 公式计算参照。另有 120 位 Decimal 值复核。

- 自动微分／原解析／原 LR 梯度与独立乘积导数的最大绝对差：`3.469446951953614e-17`。
- 原 240 个差分结果与独立方向导数的最大绝对差：`2.506689300574294e-11`。
- 原值与独立值的最大绝对差：`1.1102230246251565e-16`。

独立读取器执行一次，未导入 Torch，未调用 backbone。原始输入、输出及负例异常均保留，详见 [ARCHIVE_MANIFEST.json](ARCHIVE_MANIFEST.json) 和 [independent_review.json](independent_review.json)。

真实 `just fmt --base b99de85284d9418af4c71a46c7bc0e14bdbfc6f1` 及 `git diff --exit-code` 都退出 0；formatter 输出为没有归属它的变更文件。这不能写成 Ruff 已格式化 experiments 中的 Python。

## 对研究目标的意义

这关闭了固定世界、预算约束下 FINISH policy 目标及其一阶导数的工程执行项。模型参数和世界 law 固定、有限输入明确；世界总体期望、自然任务质量和训练收敛仍由各自的实验与理论合同承担。

新 MUNI Euler adapter 另有自己的源、五组工程协议及执行门，不能用这里的成功替代它。encoder、Hepta neuron 或自然 decoder 的权重训练，也不从这次无 backbone 的检查中推断。

需要复核时，可对已归档原 ZIP 运行本目录的 `verify_original_artifact.py`，使用原 artifact ID 和新的输出目录；这只重读原证据，不提交新科学任务。
