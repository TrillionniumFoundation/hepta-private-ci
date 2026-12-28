# 补充跨仓审查：已有 NDU 强对照与系统状态

2026-12-20。下列是本轮重新取得的固定 GitHub 源码和研究报告，不是本轮重跑这些历史实验。组织目录盘点仍为 37 个可见仓库；增加相关入口不改变这一分母。

## NDU 已经有比较，不能写成等待首次验证

固定 `NDU@39099751efc4e050fede90886a26097509090eab` 的 [当前进展](https://github.com/TrillionniumFoundation/NDU/blob/39099751efc4e050fede90886a26097509090eab/research/ndu_weight_rl_20261214/continuation_20261216/CURRENT_PROGRESS_ZH.md)、[框架整合](https://github.com/TrillionniumFoundation/NDU/blob/39099751efc4e050fede90886a26097509090eab/research/ndu_weight_rl_20261214/continuation_20261216/FRAMEWORK_INTEGRATION_20261217_ZH.md) 和 [blocker 账本](https://github.com/TrillionniumFoundation/NDU/blob/39099751efc4e050fede90886a26097509090eab/research/ndu_weight_rl_20261214/continuation_20261216/blocker_review_20261216/BLOCKER_LEDGER_ZH.md) 均已全文读取。

| 既有研究 | 固定源报告的范围 | 对本轮设计的含义 |
| --- | --- | --- |
| matched finite | 336 项，64 个同质量配对；完整梯度/QR 时间比中位约 0.9985–1.022 | 已做过完整匹配比较，尚未得到稳定整体优势 |
| Pythia-70m 固定头 | 27 次 fit，18 个同质量比较，最大 logit 差约 6.43e-11；九项付费检验均为负下界 | 求解吻合和可接受净收益必须分别报告 |
| H2 小头计时 | 源报告累计小头比值约 16.485，包含冷启动与 Torch 导入 | 不能外推成完整 RL 训练加速倍数 |
| 32 组配对偏差研究 | paired 在八个正例均采用，普通强对照同样均采用且全部更快；O/P 中位约 0.6125 | 任务的单调结构可能允许普通方法省去 critic，必须保留强对照 |
| 生产/多 cell | 真实多轮框架、独立保持、完整训练时间和异构 cell 仍开放 | 不能由读出编辑或候选交接状态直接升级为产品结论 |

本轮未读取并重放上述每一份历史原始数组，数值属于固定报告的源审查。新增 Pythia-14M 概率、margin 和协方差实验有本轮独立原件，二者不合并为同一个模型或实验分母。

## 共同的数学与计费边界

原始 OR 的加性增广状态控制、一般递归 NDU、有限 canonical 目标和当前生产 PRICE 目标具有不同定义。BP 是求导过程；全局或局部由目标和依赖定义决定，不能把使用 BP 等同于只优化局部目标。PFT 的局部边界算子负责实现候选行为，NDU 仍需在固定任务、初始分布与资源成本下证明或测量该行为的价值。

固定表示下可缓存特征及 Gram 分解。梯度、预条件及直接求解对照都应允许使用相同已经付费的信息；父表示改变后原特征一般失效。本轮新的 L-BFGS 对照若执行，只比较同一冻结读出 log-odds 最小二乘问题，不作为首次 NDU 比较，也不代表整个 backbone 的 BP 替代。

对固定串行工作量，若 BP 可替换部分占原时间 f，新增编辑/验证开销占原时间 g，即使可替换部分趋于零，整体加速仍至多为 1/(1-f+g)。这是代数计费关系。异步场景还要分析实际瓶颈和依赖，不能把并行设备工作秒之和当成墙钟。源报告中一些验证占比约 90%–95%，只压缩小头求解因此不能自动产生数量级整体加速。

## 两个相邻仓库的实际角色

`hepta-paper@156938b3f0ddea97660409e7d3f01411839d4501` 的 README 是零字节；本轮读取根目录与 [RELEASE.md](https://github.com/TrillionniumFoundation/hepta-paper/blob/156938b3f0ddea97660409e7d3f01411839d4501/RELEASE.md)。它当前提供 Rust personal service、pre-execution gate 与 scientific worker 的发布/恢复路径，不是同名 PFT 论文工作区。其保留原请求、固定 worker 版本和未知执行状态的运行规则，可支持研究执行来源管理；本轮没有安装或更新该服务。

`HeptaKernel@3e3bc04ebbe6fb9eefb1790a3b949b354f6113ab` 的 [README](https://github.com/TrillionniumFoundation/HeptaKernel/blob/3e3bc04ebbe6fb9eefb1790a3b949b354f6113ab/README.md) 有新的 HIA owner-v2 retirement 和进程记账组件记录，同时明确整套 Linux 接受状态仍为 HOLD。组件原件与实际系统集成各有范围。本轮只复核相关主分支入口，没有重新执行 native kernel、QEMU 或完整 Linux 测试，也不将它作为本轮 PFT 模型计算的运行后端。

## 审查影响

目前有价值的增量是把具体输出边界、实际浮点安装、独立质量与完整成本连起来，并验证可汇总的分片数学接口。已有文献和仓库先例必须保留，标准最小二乘、正交投影、Gram 汇总和 L-BFGS 不单独宣称首创。通用参数识别、规模化表示学习和真实去中心化吞吐仍需要独立实证。
