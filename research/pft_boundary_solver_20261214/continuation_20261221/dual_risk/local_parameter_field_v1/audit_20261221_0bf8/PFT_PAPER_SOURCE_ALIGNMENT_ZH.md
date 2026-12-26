# PFT 论文来源与当前参数场研究的对齐审计

## 1. 已核实的来源与修订

2026-12-21通过 GitHub connector 确认：`main` 仍为 `4ba80cae8f831747a7df2a07fedfd315ed1aeb5c`；`journal/jmlr` 仍为 `90d1b6fcc988c905336ac3ea69e6476a4bd4c8bb`。本审计直接读取论文源文件，不以目录登记替代论文审阅。

当前规范正文是 journal 分支的 [source/main.tex][current]，blob 为 `5a15f7b0cabe1bf97e8c7628677f6da544598b23`；[JMLR.tex][entry] 仅为 `input{main.tex}` 兼容入口。已比对 [9月27日历史 main.tex][original] 的模型、边界和附录假设；历史 JMLR.tex 另核对入口与标题。开发记录从 `246d0a5` 的 ICLR 成果整合，经 `f073926` 的耦合理论、`fe004b6` 的校准实测、`ba1fa98` 的共同变化状态，至该论文目录最后修改 [c0c07b17（11月18日）][latest] 的条件累积量修订。[来源说明][workspace]

**发现一处实质的版本登记滞后：**main 完整目录树不含 `papers/LLM_theory`，其[家族卡][card]仍标 `concept_only` 并引用9月旧稿；journal 新稿已有优化器定义、条件定理及模型实验。不能据旧卡片断言当前论文只有概念。

## 2. 原文边界没有承诺“两个文本唯一恢复权重”

历史模型给定参数初值 \(U_0=\phi(C_0)\)，后向终值为 \(V_T=0\)；初值不是输入文本自身，终值也不是答案标签。新版从完整训练状态 \(X=(U,M,C)\)、明确更新映射及小批量分布出发，观察场为 \([H(X)-H(\bar X)]/\sqrt h\)，后向量是未来代价，边界为 \(V_T=\Phi(X_T)\)。其离散伴随明确为 \(p_N=\nabla\Phi(X_N)\)。这些关系均须先给定动力学、目标和信息集，未提供端点识别全部未知历史权重的定理。[框架][framework]、[分析][analysis]

新版全时域唯一性针对指定的标量递归系数族，并要求 \(\kappa>0\)、有界导数及显式条件

\[
A_0>0,\qquad B_0>D_0^2/(2A_0)+E_0^2/(2\kappa).
\]

附录 B 用单调能量不等式处理固定控制的状态唯一性；这与权重辨识唯一性不同。另一个有限动作 HJB 比较定理要求有界成本等条件，也不能无条件覆盖完整交叉熵和任意神经网络。[定理与假设][analysis]、[附录 B][recursive]

## 3. shared_kernel / matched_diffusion 的准确位置

本地[共享核证明](../theory/shared_kernel_field_v2/SHARED_KERNEL_FIELD_ZH.md)固定 backbone、表示、核及完整词表目标，求最小范数 \(W(h)\)；论文的观察场主要是训练状态的损失等观测。二者不能仅凭同称“field”就视为同一个变量。

本地[匹配扩散证明](../theory/matched_diffusion_v1/MATCHED_DIFFUSION_FBSDE_ZH.md)选择积分器、二次控制成本及 \(\Sigma\Sigma^\top=\varepsilon(\Gamma\otimes I)\)，伴随终值为 \(P_T=\lambda\nabla L\)。它可嵌入论文第2节的一般控制模板，但重新选择了状态、代价和噪声，**不是已证明等同于论文的真实优化器或第3节强耦合主定理的特例**。其零伴随漂移、常扩散和凸性证明须独立成立；标签不能替代终端梯度。匹配噪声的 \(\varepsilon\) 也不能与原文动作熵温度、递归阈值宽度混同。

因此，按本地正文已声明的条件，两条研究与新版论文相容；把它们称为任意 LLM 的免训练反推算法则会产生实质不一致。论文附录 H 还要求检查投影闭合残差；它并未授权忽略隐藏参数与动量。[投影与干预空间][feedback]、[连续极限及闭合][geometry]

## 4. 实验状态及尚缺连接

本次读了正文实验、`scale_control/SUMMARY.json`、全部24行配对评估 CSV 及两份云回执。归档含14M完整块和后续合格70M作业；首轮70M下载失败仍保留。两个模型各四条独立评估路径，全部可训练参数组参与更新；所报 myopic-minus-rolling 目标均值分别为约 `+7.947818`、`−1.046675`，后者不支持普遍获益。区间明确是描述性比较，没有同时正效应声明。这些已有实验不能被本轮固定 backbone 的33步编辑抹掉，也不能计成本轮新增运行。[配对记录][pairs]、[汇总][summary]、[原回执][receipt14]、[后续回执][receipt70]

论文仍明确保留全 backbone 表示形成及长程、跨尺度、同质量计算收益问题。[剩余科学问题][gaps] 本地要与之接通，应逐项建立同一参数空间、场映射、优化器和代价的对应，测投影残差及实际噪声协方差与匹配矩阵的差，再做等质量总成本比较。

覆盖边界：已读相关定义、定理条件、附录段落及上述实验记录；未独立复核全部证明、ICLR 谱系的每份祖先、PDF 编译或大型原始数组，也没有重跑实验。未修改论文或冻结研究文件。

[current]: https://github.com/TrillionniumFoundation/hepta-papers/blob/90d1b6fcc988c905336ac3ea69e6476a4bd4c8bb/papers/LLM_theory/source/main.tex
[entry]: https://github.com/TrillionniumFoundation/hepta-papers/blob/90d1b6fcc988c905336ac3ea69e6476a4bd4c8bb/papers/LLM_theory/source/JMLR.tex
[original]: https://github.com/TrillionniumFoundation/hepta-papers/blob/dee656b7b4042edfcc254c541f87fe10a4248d2f/papers/LLM_theory/source/main.tex
[latest]: https://github.com/TrillionniumFoundation/hepta-papers/commit/c0c07b17e1a386e6e0571dfe69a8f2a30a06d63e
[workspace]: https://github.com/TrillionniumFoundation/hepta-papers/blob/90d1b6fcc988c905336ac3ea69e6476a4bd4c8bb/papers/LLM_theory/WORKSPACE.md
[card]: https://github.com/TrillionniumFoundation/hepta-papers/blob/4ba80cae8f831747a7df2a07fedfd315ed1aeb5c/docs/research-families/current/family_89c1844666.md
[framework]: https://github.com/TrillionniumFoundation/hepta-papers/blob/90d1b6fcc988c905336ac3ea69e6476a4bd4c8bb/papers/LLM_theory/source/sections/02_framework.tex
[analysis]: https://github.com/TrillionniumFoundation/hepta-papers/blob/90d1b6fcc988c905336ac3ea69e6476a4bd4c8bb/papers/LLM_theory/source/sections/03_analysis.tex
[recursive]: https://github.com/TrillionniumFoundation/hepta-papers/blob/90d1b6fcc988c905336ac3ea69e6476a4bd4c8bb/papers/LLM_theory/source/appendix/02_inherited_theory.tex
[feedback]: https://github.com/TrillionniumFoundation/hepta-papers/blob/90d1b6fcc988c905336ac3ea69e6476a4bd4c8bb/papers/LLM_theory/source/sections/05_feedback_control.tex
[geometry]: https://github.com/TrillionniumFoundation/hepta-papers/blob/90d1b6fcc988c905336ac3ea69e6476a4bd4c8bb/papers/LLM_theory/source/appendix/08_field_estimation_geometry.tex
[pairs]: https://github.com/TrillionniumFoundation/hepta-papers/blob/90d1b6fcc988c905336ac3ea69e6476a4bd4c8bb/papers/LLM_theory/experiments/scale_control/paired_paths.csv
[summary]: https://github.com/TrillionniumFoundation/hepta-papers/blob/90d1b6fcc988c905336ac3ea69e6476a4bd4c8bb/papers/LLM_theory/experiments/scale_control/SUMMARY.json
[receipt14]: https://github.com/TrillionniumFoundation/hepta-papers/blob/90d1b6fcc988c905336ac3ea69e6476a4bd4c8bb/papers/LLM_theory/experiments/scale_control/CLOUD_RECEIPT.json
[receipt70]: https://github.com/TrillionniumFoundation/hepta-papers/blob/90d1b6fcc988c905336ac3ea69e6476a4bd4c8bb/papers/LLM_theory/experiments/scale_control/continuation70m_qualified/CLOUD_RECEIPT.json
[gaps]: https://github.com/TrillionniumFoundation/hepta-papers/blob/90d1b6fcc988c905336ac3ea69e6476a4bd4c8bb/papers/LLM_theory/review/remaining_scientific_gaps.txt
