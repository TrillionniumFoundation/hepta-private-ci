# Dynamic actor complete-root 与 root-success wrapper：独立静态审查

结论：当前两份源码的数学接线与声明范围一致，未发现阻断下一步独立 qualification 协议设计的静态问题。本审查没有执行 native、Torch、采样、媒体生成或 optimizer，不构成实际资格或训练收益结论。

| 文件 | SHA-256 |
|---|---|
| `dynamic_pair_actor_root_v1.py` | `62575c1ec89a4206675c486f8b273edbcb0305450967520ec09b6b546418d33b` |
| `dynamic_pair_root_success_v1.py` | `13613cc79eb52512c4aed578ee3ef3d54244766dda6a8105359dfa2283821bb3` |
| 复用 exact binary64 coin 的 fixed interface | `f1734a9aaae0de65b175a6b786e9f28f76a97ed607cc18a40655af9f432087d6` |
| 已 qualified canonical objective | `4886dbf2ca08d8cc6df071ed04e0206cc891882a1c335dd1e222e6092937d4b9` |

## 1. Actor 导数的完整性

φ 只含 `actor.2.weight/bias`。Encoder、Hepta core、全部 emission 参数和 actor 第一层固定；每次 core 和 emission 在 no-grad 下调用。给定已选择动作及完整前状态，后继核对 φ 没有直接参数依赖。过去动作改变当前状态的 φ 依赖由全部已选择动作的 likelihood-ratio score 捕获，所以把当前 features/hidden 作为条件常数是正确的 score 计算。

单个 root 从声明的 complete data law 抽一个 `(public,target)`，给定 public 生成两条独立完整路径。目标只在两条路径结束后进入 canonical proper-pair score，不进入 path 函数参数或任何 seed。公开输入本身含有任务允许观察的 target-derived 信息并非泄漏；禁止的是额外私有 target 依赖。

记 `S` 为两条路径全部 actor log-probability 的导数，canonical、full-text Rao–Blackwell 后的 `X` 满足已声明区间。在固定 generator 和固定 emission 参数范围内，文本积分没有漏掉 φ 的直接导数；其通过动作历史的变化由 `S` 处理。因此 `D=X S` 是理想 law 下的 reciprocal-moment 导数估计量。此论证不适用于同时开放 generator/encoder 参数；那时 core transport、原子 score、codec score 和直接 payoff 导数必须另审。

代码保存整个 path 的 state/RNG/policy/trace/media，并同时计算 autograd score 和解析 `(one_hot(a)-p) outer hidden` / bias score。参数、buffers、requires_grad、None accumulated gradients、全局 Torch RNG 的前后检查完整；解析比较的固定 tolerance 已写入源，不是在结果后选择。

## 2. 已修 ambient no-grad 问题

原 `93c86c…` 在 `_draw_path` 返回时于外部环境中 `stack(scores).sum()`，导致调用方处于 `torch.no_grad()` 时丢失图。最终 `62575c…` 把该聚合放入显式 `torch.enable_grad()`；root 的两路径聚合与 autograd 同样显式开启梯度。此次窄 diff 正确保留原数学目标。

这只是静态接线判断。实际 no-grad/普通环境 parity 与解析 score 仍待资格运行；不声称支持更强的 `torch.inference_mode()`。

## 3. Root-success law 与预算

每个完整 root 都有新 data/action/core/emission/acceptance streams。固定 stride 8 对所有合法 cap 使用同一 index 分区；输入 index 溢出和同一计划内 seed 冲突会失败，不临时换 seed。哈希派生 seed 不能证明有限 PRNG 在数学上独立，源码已保留这一限制。

对于理想 iid complete roots，独立接受 coin `Bernoulli(X)` 后成功 root 的 law 为 `X/q` 倾斜，返回 `-S` 给出 `-∇q/q=∇log H`。无需另一个 normalizer，也不等于原 `∇H`。

有限 cap `N≤8`，全未接受时返回整个 actor 参数空间的显式零向量，得到 `[1-(1-q)^N]∇log H`，即 `Σ_{n=1}^N(1-q)^n/n` 的梯度。所有计算异常都保留原 prefix 并抛出，不能改记为 cap；尚未尝试的 suffix 是已声明停止 law，不是过滤失败。成功梯度也是 detached 的完整两路径 score。

固定 `H` 个内容动作意味着每个完成 root 恰有 `2H` core transitions 和 8 个媒体文件。失败 root 全部保留并计入；不是只报成功 root 的成本。对已证明 proper global population `q≥2/3`，uncapped 期望 transitions≤`3H`，last-layer uniform score bound `B²=2(d_hidden+1)` 给二阶矩≤`3H B²`。wrapper 只把这些作为 ideal-law 上界，并另外给确定 cap `2HN` 上界。它没有据此证明单位成本优化效率、训练增益或原生二阶矩实测。

## 4. 明确范围

支持是原生 full-public actor 上的五个内容动作，固定 terminal horizon。没有 learned STOP、verify、物理成本最优控制或正流递归 NDU。ControlContext 的 unit credits 不是物理连续时钟；真实 CPU/wall 是 planner ledger 中另计的运行成本。

这是一条全局 proper-pair 目标的辅助梯度 law；成功后选择的输出分布不能替换原策略的部署输出。没有 operator/optimizer 调用，不修改既有 18-update 三臂。

下一步 qualification 可验证精确 source/env/ancestor 身份、实际完整两路径 score、no-grad ambient 接线、目标隔离与完整账本，但这些仍不能把无偏性或有限 cap 尾界当成训练效率。近常数 payoff 的方差退化应在独立方法比较中明确评估。
