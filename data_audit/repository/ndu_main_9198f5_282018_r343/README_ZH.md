# Hepta 全模态 NDU 输出组合：固定版本审计与实现进度

## 判断

encoder 把观测变成后续生成过程的初态，再由全局递归 NDU 选择生成、延续、分配与终止动作，在数学和工程上可以建立一致的训练/推理框架。仓库已经具备可验证的有限控制模型、初态梯度、概率梯度和部分 HIA 数值原语。下一步的关键是把这些部件接成同一次实际 forward，再用真实模态任务验证收益和计算成本。

当前成果支持一条明确的实现路线：观测 → 有任务信息的状态/初值 → 受预算约束的生成动力学 → 递归效用 → 动态组合选择 → 对实际生成参数求导。全模态 foundation model 的质量、泛化和资源优势仍需要端到端证据。

## 审计版本与覆盖

本次增量固定为 main `31d260c8bfb49391f11be8cf73d928e331c7e391` 到 `9198f5afa9c35bb820e5c515b35ebae1a8277c2a`。实际 Git tree 递归比较得到 550 条路径：538 新增、12 修改、0 删除；读取 116 个树对象，访问 94 对不同子树，并按相同对象身份剪去 471 个未变子树。队列已清空，读取错误为零。

GitHub compare 的 300 文件上限不足以表示这次增量。相邻的两个 PATHS JSONL 文件保存全部 550 条路径及旧/新 blob 身份。这里的“全树增量盘点”与逐行语义审阅是不同覆盖项；文件清单本身不被算作 550 个文件全部审阅通过。

相关实现与原始结果的语义审阅集中于 NDU、Hepta neuron/cell、HCSN、自然输入实验、Rust moment operator 和本研究分支的控制/梯度/HIA 链路。现有 489409 版本的 32 个 neuron 源文件审阅需要按当前 main 的文件身份继承或补读，不能直接把旧版本的完成状态套到新 main。

## main 中的实际证据

### Rust 递归 moment NDU

[QUALIFICATION.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9198f5afa9c35bb820e5c515b35ebae1a8277c2a/research/ndu_portfolio_continuation_20261229/rust_moment_ndu/results/QUALIFICATION.json) 的完整原文为 246,008 字节，SHA-256 为 b10b2a0558a814105409a3746777c5b642244eeb3dded9888c875112dab8c04c。

256 个有限分布产生 832 行 Rust 结果，192 项导数比较完成。最大根差 1.1957218526946478e-14、隐式残差 2.220446049250313e-16、导数差 1.6325732432598272e-11；记录的训练步数为零，完整舍入误差上界字段为空。这验证了具体数值实现与固定对照，尚需接入训练调用者和全程数值误差分析。

### 自然图像

[图像 AGGREGATE.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9198f5afa9c35bb820e5c515b35ebae1a8277c2a/research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/actual_rog_v1/results/AGGREGATE.json) 使用固定 Fashion-MNIST 子集，100 步、batch 32、seed 2953。

| 测试重建 | MSE |
|---|---:|
| HCSN | 0.06473535679038946 |
| MLP | 0.07458502915154615 |
| 训练集均值图像 | 0.08733330662204718 |

HCSN 的平均测试误差较低；其状态错配后 MSE 为 0.09983931666273507，清零后为 0.19221541693188776，说明该设置的输出使用了输入状态。第 8 类仍是反向结果：HCSN 为 0.09900309782303746，MLP 为 0.09244824680846753，原始分组结果保留。

此设置的 HCSN 每样本 MAC 为 312,832，MLP 为 65,969；已有结果不属于同等运算量比较，也尚未由动态 NDU 组合进行训练。

### 自然语音

[语音 AGGREGATE.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9198f5afa9c35bb820e5c515b35ebae1a8277c2a/research/ndu_portfolio_continuation_20261229/natural_inputs/speech_reconstruction/actual_rog_v2/results/AGGREGATE.json) 使用 FSDD 的有界前缀波形，固定说话人划分，100 步、batch 16、seed 2963。

| 测试重建 | MSE |
|---|---:|
| 静音基线 | 0.0001556248335939075 |
| 训练集均值波形 | 0.00018208515302734618 |
| HCSN | 0.00022295950237362691 |
| MLP | 0.0002595081310141871 |

两个神经模型仍高于简单基线。HCSN 状态错配后的 MSE 为 0.00022295736101103349，略低于正常状态；MLP 的错配值也略低。由此不能把“网络能生成 PCM”当作已学到有用的语音条件生成。后续应直接改善并检验输入依赖、频谱/感知质量和成本，并保留现有失败比较。

V1 的缓存访问错误在进入有效训练前发生，V2 修复了访问方式；这两种失败类型分别保留。

### 跨书本有用记忆

[RESULT_SUMMARY.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9198f5afa9c35bb820e5c515b35ebae1a8277c2a/research/ndu_portfolio_continuation_20261229/useful_memory/results_rog_v1/RESULT_SUMMARY.json) 保存 3 seeds × 4 架构、每组 100 步的固定比较，全部选定 checkpoint 在确认读取前封存，确认窗口与训练章节的完全重合数为零。

Bigram 的确认 NLL 为 2.337201612329482 nats/byte，12 个神经模型均更高。三个 seed 的 hybrid 相对 fast NLL 差为 +0.05813474169392663、+0.019088491329458446、+0.02451629360403551，三个预设退化门均失败，长时滞平均收益也未得到支持。早先不同书本/步数的结果应保持自己的适用范围。

这些真实模态结果指明了实验优先级：图像可继续做同预算与 NDU 接线；语音和长记忆需要先解决相对简单基线的有效性。

## 本研究分支已经完成的增量

| 部件 | 实际进展 | 适用范围 |
|---|---|---|
| Scalar 控制求解 | 80 cases、1,233 固定检查；完整梯度和独立优化对照 | 固定四模态有限控制 |
| 接缝导数 | 37 项补充检查，解释并修复 C1 接缝下原中央差分偏差 | 保留原 101/102 失败结果 |
| 异质控制与 H5 对照 | 原始 240/242；单独根区间修复后 10/10 | 原 candidate 未重跑或改阈值 |
| 多目标与非零初态 | 12 cases、308/308；full 20D gap、初态 FD、独立 SLSQP | 具有显式目标与预算的生成函数 |
| 概率/直接参数 VJP | 128/128、75 FD、两棵共享参数递归树 | local NDU 与 synthetic law |
| HIA 残差/斜率/缩放 | 96 原生用例和 5 个契约检查 | 原生数值叶子 |
| HIA 直接除法 | 118 原生用例和 2 个契约检查 | direct binary64 RNE division |
| 共享 encoder | 已冻结 80 参数网络、2 seeds × 4 arms × 4 步的新实验 | 源码接线中，尚未记作训练结果 |
| 实际 forward HIA 桥接 | 绑定 law、driver、root、残差、slope 与 VJP 的新实现 | 源码接线中，尚未记作运行通过 |

具体原始结果分别位于 `data_audit/qualification/` 下的 scalar、seam、multitarget、H5 repair、local law VJP 和 HIA 目录。源码位于 `experiments/multimodal_output_portfolio/`。各阶段失败和修复结果分开存储。

## Merton 类比应该怎样落地

Merton 提供连续时间动态控制的建模方式：状态、资源演化、可选组合、继续价值和最优性方程。多模态生成要具体定义这些量：

- 状态包含 encoder 初态、已生成内容、剩余计算/时限和必要的不确定性。
- 控制包含不同模态/分支的生成投入、延续、精修、信息获取和停止。
- 动力学描述每种生成动作怎样改变内容状态与可实现质量。
- 全局递归 NDU 对实际结果、跨模态一致性、时延、成本和风险进行一致评价。
- 优化器在每个状态更新策略，训练梯度沿同一次 forward 返回 encoder/生成器。

股票权重是可交易财富份额；文字、语音、图像、视频的生成动作与损失没有自动相同的计量单位。组合约束需要从真实生成成本和任务效用建立，不能直接把金融解析比例当作模态比例。

递归随机效用与动态最优控制的经典来源为 Merton (1971), *Journal of Economic Theory* 3, 373–413，以及 Duffie and Epstein (1992), *Econometrica* 60(2), 353–394。可核对[原始 Merton 论文](https://www.sfu.ca/~kkasa/Merton_71.pdf)与[原始递归效用论文](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)。本项目的 moment/log-cosh NDU、有限生成动力学和 HIA 实现需要各自的假设与证明。

## 训练与推理的接线重点

固定真实 law、目标、成本和效用参数时，精确内层最优控制允许 envelope/Danskin 梯度。近似内层解需要把完整控制差距传到梯度误差；只看减少维度后的局部残差会漏掉预算重新分配。

本轮新推导已给出同时涵盖初态 z 和质量曲线 alpha 的显式混合 Hessian 常数以及强凹常数，待独立审阅后接入规范。归一化分母的 alpha 导数必须保留。共享 trunk 下的“只传 z 梯度”和“只传 alpha 梯度”是梯度路径消融，两个实际输出仍可能同时变化。

若概率是预测值，预测 NDU 变大可能仅表示模型把坏事件预测得更少。已运行的二原子例子对此给出反例。预测 law 的 proper-score 校准与真实生成效用需要分别接线；共享 backbone 的全部概率路径也必须受到对应梯度规则约束。

HIA 可承担经过审阅的残差、导数、除法和 VJP 叶子，以及有明确数据依赖的运行时调用。当前 transcendental、moment 和完整 implicit-root 管理仍在 host；把新 opcode 或几个 native 用例通过计作全模型 HIA 原生完成，会丢失真实实现边界。

## 持续工作的具体完成标准

1. 完成同一 forward 的 z/alpha partial 接口，运行固定共享 encoder 训练，保留全部参数、梯度、控制解与正负收益。
2. 运行 HIA 真实 forward 桥接，证明实际根接受、斜率、除法和 VJP 使用同一份内容；完整 owner 失败必须保留首错和已执行前缀。
3. 将观测 F64 gap 升级为有数值误差包围的上界，并据此计算可应用的近似 envelope 误差。
4. 在真实模态任务上按同数据、同物理工作量比较 NDU 控制与固定分配、直接训练等基线，解决当前语音与长记忆的失败。
5. 补齐生成质量、状态充分性、概率校准、跨模态一致性和生产调用证据，再判断是否具备全模态 foundation model 的训练/推理优势。

源码、证明、单次有限实验、自然任务效果和生产接线分别记录完成状态。持续推进以新推导、实际运行和可回读 Git 提交为单位，耗时本身不作为完成标准。
