# 截至 2026-12-14 的权重编辑补查

本补查使用会议官方目录、作者机构与作者代码，补充此前 ICLR/ICML 2026 的分析。方法能否移植到 HCSN 是下文的结构推论；作者模型的成绩没有作为 Hepta 的实测结果。

## 1. POME：已有学习增量的谱后处理

NeurIPS 2026 [官方目录](https://neurips.cc/Downloads/2026)列出 *POME: Post Optimization Model Edit via Muon-Style Projection*。[作者实现](https://github.com/NUS-HPC-AI-Lab/POME/blob/main/pome.py)同时读取 pretrained 与 fine-tuned 模型，形成 ΔW，使用 FP64 SVD，再截断和等幅化保留的奇异方向，最后加回 base 权重。[作者说明](https://github.com/NUS-HPC-AI-Lab/POME)将其作为无需额外训练数据和优化的后处理。

这里已经存在两个学习得到的权重端点。可借鉴的 HCSN 操作是对受控校准或任务适配所得的矩阵增量做谱筛选，再验证旧任务和状态域。它不提供从原始标签直接产生有效 ΔW 的通用解。

**本模型的额外约束：**谱处理不自动保持逐行绝对值预算，也不自动保持保留轨迹。因此候选还须满足 ‖W‖∞≤.5，并接受完整动力学复核。SVD、端点取得、验证与失败回退均计入适配成本。尚未对本轮 HCSN 运行 POME，不能申报其移植后的性能。

## 2. CRANE：有保护条件的能力增量注入

[IBM Research 的正式会议条目](https://research.ibm.com/publications/crane-constrained-reasoning-injection-for-code-agents-via-nullspace-editing)标注 NeurIPS 2026。方法从 Thinking−Instruct 权重差构造候选，再经过幅值筛选、双目标 Taylor gate 和受保护子空间投影。[作者项目页](https://rpi-nsl.github.io/CRANE/)说明目标是兼顾推理与工具格式。

必须以实际完整流程解释“training-free”：作者 [src/README](https://github.com/rpi-nsl/CRANE/blob/main/src/README.md) 明确写出两个行为校准损失的梯度，以及每个分块的两次 backward。GSP 构建另用前向特征，最终权重合并也不运行迭代训练；这些阶段不能抵消校准阶段的反向计算。

在 HCSN 中，对应对象可以是新输入下的响应目标和需要保持的旧轨迹。已有 [C1 中心曲率推导](../EDIT_GEOMETRY_THEORY_ZH.md)允许构造 J_retained 的局部保护方向；[全输入静态保持编辑](../HALF_LIFE_EDIT_ZH.md)则利用更强的精确结构。后者无需从 LLM checkpoint 迁移隐空间，也不依赖某个有限保留面板的近似零空间。两者保护的对象不同，不能混报。

## 3. 对“直接取代 BP”的具体结论

| 信息条件 | 当前可以成立的操作 | 仍需解决的内容 |
|---|---|---|
| 已有训练/微调的同构权重 | 增量筛选、谱处理与保护投影 | 增量取得、有效性、完整成本 |
| 固定 HCSN 结构与目标局部半衰期 | 两公式设置 η、κ，并精确保留静态映射 | 完整脉冲时序和动态稳定性另验证 |
| 全内部状态和实际 RK 阶段可观测 | 整张 W 与两个速率的条件最小二乘 | 观测噪声、持续激励、可观测性 |
| 原始多模态输入与语义标签 | 目前已验证 BP 与小维前向导数求解 | 全隐藏表示的无 BP 学习及同质量总时间优势 |

成本核算采用

\[
T_{\mathrm{adapt}}
=T_{\mathrm{endpoints/data}}
+T_{\mathrm{calibration}}
+T_{\mathrm{candidate}}
+T_{\mathrm{validation}}
+T_{\mathrm{rollback/retry}}.
\]

对已有且可复用的端点可以同时报告边际成本和完整取得成本，不能只报最后一次矩阵写入。已有基模型训练是沉没成本的适配场景，与“从零训练替代 BP”的成本问题不同。

## 4. 最新 SNN 线索的检索边界

NeurIPS 2026 官方目录与 [作者实验室](https://www.kohei-nakajima.com/)均列出 *Efficient Training of Deep Spiking Neural Networks with Input-Driven Derivative-Free Updates*。会议正文/OpenReview 在此次检索入口未成功取得，因此仅确认论文存在，没有依赖第三方自动摘要写入其算法细节、准确率或加速数值。

这也意味着比较研究不能把全部传统 SNN 都视为只能使用完整 BPTT。已有正式文献中的精确事件梯度、局部学习与不同时间展开方式，都应在匹配任务和硬件时分别比较；本轮实现与实验的结论以实际已取得的证据为准。
