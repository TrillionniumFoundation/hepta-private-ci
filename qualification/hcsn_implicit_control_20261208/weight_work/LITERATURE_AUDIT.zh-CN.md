# 权重空间研究核对：2026-12-08

本表只使用作者网站、论文原文、正式会议论文页或官方代码。这里区分已查阅的研究结果与本轮实际执行的 Hepta 条件控制器实验；没有把外部论文的全部实验称为已复现。

| 原始来源 | 已核对版本 | 对 Hepta 的直接意义 |
|---|---|---|
| [Sparks of Weight-Space Programming](https://rikiyat.github.io/blog/weight-space-programming/) | 作者文章，2026-11-02 | 展示读权重、编写小网络及修复大一些网络的实例。Qwen3.5-0.8B 的突出增益来自解除推理循环；同文中不常循环的 Gemma 3 270M 数学编辑没有可靠大幅提升。应该优先定位机制性缺陷，而不能据此推导通用从零训练替代。 |
| [WeightCode](https://arxiv.org/html/2611.25476v2)；[官方代码](https://github.com/Gen-Verse/WeightCode) | arXiv v2，2026-11-26；尚未据此核实正式会议录用 | 把可重复执行的编辑程序本身作为产物，迁移到新网络时重新测量并构造坐标相关修改。任务知识、少量示例、前向探测与保留门仍是实际信息来源。其协议中保持旧能力、目标条件增益和其他分布上的变化是不同指标。 |
| [FWSP v4](https://arxiv.org/html/2611.34612v4) | 2026-12-07 17:24 UTC，取代既有报告引用的 v3 | 将规划与确定性数值编译分开；本版本扩展为五套基准、35 个模型。论文明确定位于已有 checkpoint 的适配，并分析特征纠缠、固定表示空间和需要交还梯度法的情形。它支持为 Rust 提供可靠算子后端，并不支持“所有 BP 已被替代”的结论。 |
| [Qwen 配置预注册重验](https://arxiv.org/abs/2612.05890) | 2026-12-03 | 在指定配置下复现 thinking-on 编辑差距，同时说明 non-thinking 基线恢复了其中大部分。模型配置、token 数量和最终推理成本必须进入权重改动比较。不能把跨配置差异都归因于参数修改。 |
| [AWE-bench](https://arxiv.org/abs/2612.06726) | 2026-12-04 | 对多编辑器、多次运行检验成功率及旧能力保留。严格合规判定使用 LLM panel，不能当作数学真值。对 Hepta 应采用可执行的条件、原始数值记录和可重放失败，而不只保留一次成功示范。 |
| [AlphaEdit](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html) | ICLR 2025 | 参数扰动投影到保留 keys 的零空间提供局部保留机制；所保留的是给定表示的作用，不自动等于完整循环动力系统的长期行为不变。 |
| [EMMET / A Unified Framework for Model Editing](https://aclanthology.org/2024.findings-emnlp.903/) | Findings of EMNLP 2024 | 给出等式记忆目标与保留目标的闭式统一。闭式权重求解不等于连目标表示的取得都无需优化；使用到 Hepta 时应明确改的是控制映射、值函数还是 decoder。 |
| [EventProp](https://www.nature.com/articles/s41598-021-91786-z) | Scientific Reports，2021 | 硬阈值 SNN 已有对离散事件处理导数跳跃的精确梯度方法。Hepta 的贡献应是自由边界、值算子、完整概率状态和可编辑控制结构，而不能声称首次使 SNN 能使用 BP。 |
| [Closed-form continuous-time neural networks](https://www.nature.com/articles/s42256-022-00556-7) | Nature Machine Intelligence，2022 | CfC 是合理的连续时间基线；其构造依据近似闭式表示，不能与任意金融解析函数替换做概念性优劣判断。 |
| [Transformers are SSMs / Mamba-2](https://proceedings.mlr.press/v235/dao24a.html) | ICML 2024 | 若 Hepta 用递归固定状态获得线性序列成本，应与状态空间模型比较。该复杂度优势来自状态组织与计算路径，不能直接归因于金融函数。 |

## 对当前原生编译器的核查

阅读了 `codex-rs/hepta-neuron/src/weight_edit.rs` 的实数最小范数逻辑、两次重正交化、数值秩门、完整原输出复验、实际浮点参数差预算、事件 decoder 组合和来源摘要拼接。未发现可复现的正确性缺陷；没有为制造工作量而宣称修复了不存在的问题。其边界表述本身较清楚：它编译冻结特征 affine mapping，binding 是调用者提供的身份，不是外部 checkpoint 真实性验证。生产消费方仍应校验实际模型和 decoder，并用编辑后的完整过程验证任务效果。

本轮新增 `closed_loop_compiler.py` 在明确的新 implicit controller 中，编译实际进入隐藏生成元的反馈权重，并对其完整自主轨迹给出条件可实现性和有限时域扰动界。它不是重新命名已有线性 head，也不是声称已覆盖现有模型所有参数。

## 原生实现应保留的最小对象

建议把任务规划、数值编译和实际应用分开。规划器提供目标及其来源；编译器只输出有限、满足声明参数族与预算的候选；运行时重新核对源模型、时钟、状态索引、reset law 和目标身份，再执行实际输出与旧任务保留检查。在线回滚需要恢复受到候选影响的循环状态，不能只把参数文件换回去后继续沿用已被改变的状态。

参数、源项和局部值场是不同对象。把原权益字段放进新的 generator 后，必须重新核对源项、边界和时钟；把局部固定-control C/J 作为反馈特征，也不意味着它们已经成为未来整网策略的全局 NDU value。条件编译可以给定目标后省去部分拟合，目标形成与任务最优性仍须单独论证与测量。

## 浏览引用标识（供主线程重新打开后引用）

- Sparks：`turn942770814view0` / `turn135046016view0`。
- WeightCode：`turn942770814view1` / `turn135046016view1`。
- FWSP v4：`turn975461186view0` / `turn975461186view1`。
- 配置重验：`turn585012914view1`。
- AWE-bench：`turn585012914view2`。
- AlphaEdit：`turn350716341view3`。
- EMMET：`turn724966768search0`。
- EventProp：`turn396133437search0`。
- CfC：`turn396133437search2`。
- Mamba-2：`turn724966768search2`。

单篇来源的外部结果在最终答复中应保持精炼；大量新增公式与本轮代码结果来自自己的条件推导和执行，不应伪装成这些论文已经证明的结论。
