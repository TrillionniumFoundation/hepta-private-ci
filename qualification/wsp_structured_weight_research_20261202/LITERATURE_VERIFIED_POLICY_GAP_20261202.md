# WSP 文献增量：策略验证先行工作与不可见数据边界

检索时间：2026-12-02。本增量补齐与当前 Hepta 有直接关系的原始来源；它不把较早论文称作 12 月新发表，也不把一次检索无结果解释为不存在更新工作。新的科学复现次数为 0。

## 1. Weight-Space Programming of Policies and Their Verification via Model Checking

- 作者：Dennis Gross。
- 固定版本：[arXiv:2611.11604v1](https://arxiv.org/abs/2611.11604v1)，2026-11-08 20:33:35 UTC。
- 已读原文：[官方 HTML](https://arxiv.org/html/2611.11604v1)，特别是方法、限制、实验配置。
- 作者所列代码：[LAVA-LAB/COOL-MC 的 wsp_verified 分支](https://github.com/LAVA-LAB/COOL-MC/tree/wsp_verified)。本次网页工具无法打开此分支；没有读取或执行其程序，不声称已复现。

The paper combines LLM-written small policy networks with PRISM models, PCTL requirements and Storm verification. Optional repair on optimal-action labels can improve classification while breaking the requested property; model-checking feedback can repair this mismatch. The reported setup uses Storm 1.12.0, at most five dataset-repair and five verification rounds, and a threshold within 10^-4 of the optimum to accommodate numerical error. Its limitations explicitly include deterministic memoryless policies, modeled state-space size, and the possibility that no satisfying network is found within the round limit. Verification is of the specified model and property, not of an unmodeled deployment environment. [Primary paper](https://arxiv.org/html/2611.11604v1)

**对本研究的含义（我们的推论）：** WSP 加验证反馈已有明确先行，不能将这个组合本身作为原创贡献。Hepta 的具体增量应限定为：真实固定 checkpoint 的 Q147 支持、原字节图与 source49 舍入执行绑定、共享权重约束、逐状态价值下界、完整费用分解、严格回退与可审计成本。论文的 PCTL 概率目标也不能直接替代 Hepta 当前的加性收益算子。

## 2. Generalization, Explainability and Limitation of Weight-Space Programming

- 作者：Ali Sharifi-Zarchi、Amir Bahmani。
- 当前核实版本：[arXiv:2611.37841v2](https://arxiv.org/abs/2611.37841v2)，2026-11-30 18:52:30 UTC；v1 为 11 月 27 日。
- 官方仓库：[StanfordBioinformatics/WEBench](https://github.com/StanfordBioinformatics/WEBench)，本次实际读取了仓库首页和复现说明。

WEBench covers 210 small-network tasks in 56 families. The authors report strong results when the weights determine the answer and substantially weaker performance when success depends on unseen real data behind learned weights. The v2 revision adds comparisons on 30 difficult instances using seven additional models. The repository exposes task descriptions, attempt records, runnable task instances and the evaluation harness. Recalculating released CSV tables is distinct from rerunning an agent episode or independently reproducing a weight repair. This review performs neither. [Primary v2](https://arxiv.org/abs/2611.37841v2) [Official implementation](https://github.com/StanfordBioinformatics/WEBench)

**对本研究的含义（我们的推论）：** Hepta 的解析结构适合生成可检查的局部程序，但不能据此把隐藏市场规律、状态语义或未见环境收益视为已经识别。完整参数读取、结构不变量证明、已见有限图的策略改进、未见图检验和真实市场收益应保持不同结论层级。

## 本次检索边界

使用两种检索引擎对 12 月/近期 WSP 做了补查；一般搜索未返回明确的 12 月 1–2 日新增原始论文。由此只报告上述已核实版本，不宣称穷尽全部新论文。没有调用 LLM 训练接口、安装新依赖、启动论文复现、读取 fresh128，或修改待审 GPI 源码/协议。
