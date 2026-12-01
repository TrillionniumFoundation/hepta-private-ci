# 量化权重编辑的可迁移条件与无分布保证的边界

状态：论文与公开源码审查、独立数学推导已完成；公开检查点已取得完整字节哈希，但本节没有运行分类前向，也没有复现论文准确率。2026-12-01 的本地权重审计源码写入在 dispatch 前中止，因此新增数组解码、权重审计执行、神经网络前向均为 0。

## 1. 证据与需要分开的基线

原论文：[Can a Frontier LLM Repair a Quantized Network by Tool-Free Weight-Space Programming?](https://arxiv.org/abs/2611.33031v1)。作者公开仓库固定到 [6d5f1385a22b5f61395f4fe7a9d39f48405a6dd8](https://github.com/urbste/weight-space-programming-ptq/tree/6d5f1385a22b5f61395f4fe7a9d39f48405a6dd8)。基础方法 [SQuant](https://arxiv.org/abs/2202.07471) 是既有无梯度量化方法。以下准确率均为作者报告，不是本项目实测。

| 固定方法 | 作者测试准确率 | 实际修改范围 |
|---|---:|---|
| 原 FP32 | 81.42% | 未量化 |
| RTN int4 | 60.39% | 逐输出行固定尺度 |
| P2 保留的 LLM 修改 | 77.95% | 1,364 个卷积权重；FC 未改 |
| 确定性逐卷积核平衡 | 77.63% | 1,482 个卷积权重；FC 未改 |
| 确定性卷积核加 FC 行平衡 | 77.80% | 1,495 个权重，含 13 个 FC 权重 |
| AdaRound | 80.71% | 另用 1,024 张校准图像与梯度 |

来源：[layerwise.json](https://github.com/urbste/weight-space-programming-ptq/blob/6d5f1385a22b5f61395f4fe7a9d39f48405a6dd8/results/layerwise.json)、[reference.json](https://github.com/urbste/weight-space-programming-ptq/blob/6d5f1385a22b5f61395f4fe7a9d39f48405a6dd8/results/reference.json)、[ptq.json](https://github.com/urbste/weight-space-programming-ptq/blob/6d5f1385a22b5f61395f4fe7a9d39f48405a6dd8/results/ptq.json)、[校准实现](https://github.com/urbste/weight-space-programming-ptq/blob/6d5f1385a22b5f61395f4fe7a9d39f48405a6dd8/analysis/ptq_calibrated.py)。AdaRound 的每层 10,000 步、五层序贯梯度计算来自源码审查，未在本项目执行。它与无数据编辑的信息量和成本不同，不能只按最终准确率排名来证明优化算法优越。

这篇论文使用的是 Claude 模型。它支持将结构化修正规则作为候选的研究方向，不构成 GPT 在 Hepta 上已实现权重诊断的证据。

## 2. 公开源码暴露的实验限定

原 quant.py 的 BN 折叠在 FP64 中计算后转回 FP32；RTN 的尺度与保存权重为 FP32，舍入使用 NumPy rint；推理用 NumPy im2col/einsum。重放时须把实现和运行环境写入证据，不能把另一后端的相近准确率当成逐字数值复现。

eval_layerwise.py 对每个编号使用最后一个 BEGIN/END chunk；已保存的 P2 文本是待重放的完整产物。论文的原始生成曾中断并重新输出部分修改，所以重放最终文本不等于复现作者的 LLM 生成过程。

eval_llm.py 对非法编辑行采取跳过并计数，且 S/B 分支没有完整有限数检查。独立接收器应在应用后验证全部参数有限、范围有效，并保留非法行原文及拒绝记录，不能静默修正成期望答案。固定 P2 产物在作者结果中被报告为全 Q 编辑且无非法行；独立重放仍需核查。

reference_methods.py 的平衡规则按 FP64 的 w/s 计算残差，按增加的绝对逐权重误差选择一个单位修改，直到组残差绝对值不超过半步或不能继续改善。它与提示词中有限小数位的数字不是相同的输入表示。原 P2 的提示也告诉模型 RTN 已造成准确率下降，因而不能将 P2/P3 差异完全归因于模型是否理解权重。

本节的源码事实来自完整读取 [quant.py](https://github.com/urbste/weight-space-programming-ptq/blob/6d5f1385a22b5f61395f4fe7a9d39f48405a6dd8/quant.py)、[eval_llm.py](https://github.com/urbste/weight-space-programming-ptq/blob/6d5f1385a22b5f61395f4fe7a9d39f48405a6dd8/llm/eval_llm.py)、[eval_layerwise.py](https://github.com/urbste/weight-space-programming-ptq/blob/6d5f1385a22b5f61395f4fe7a9d39f48405a6dd8/llm/eval_layerwise.py) 和 [reference_methods.py](https://github.com/urbste/weight-space-programming-ptq/blob/6d5f1385a22b5f61395f4fe7a9d39f48405a6dd8/llm/reference_methods.py)。

## 3. 独立推导：组内残差和约束究竟保护什么

设一个线性输出的理想权重为 w，当前权重为 w+r，输入激活为 h，且二阶矩有限。精确地有

$$E[(r^T h)^2]=r^T\Sigma r+(\mu^T r)^2,\qquad \mu=E[h],\quad\Sigma=\operatorname{Cov}(h).$$

这是展开二阶矩的恒等式，不是依赖训练的近似。若同一卷积输入通道的九个位置具有相同均值，则该核的平均输出误差与九个残差之和成正比。保持组残差和可以控制这一项；它并不消除协方差项。若每个通道均值不同，逐核约束仍比仅约束整个输出行的一个总和更明确。若激活均值异质或误差相关结构不同，该约束的作用会改变。

该恒等式描述线性层的输出误差。经过 ReLU/tanh、动作选择、First-Passage 与预算反馈后，较小的平均误差不自动等价于较大的 NDU。Hepta 已有的代理 Q 损失下降但 NDU 降低结果，正要求保留这层区分。

### 无分布统一改善定理

给定两组线性输出残差 r0、r1。对所有实向量 h 都有

$$|r_1^T h|\le |r_0^T h|$$

当且仅当存在实数 lambda 满足 r1=lambda r0 且 |lambda|<=1。若 r0=0，结论解释为 r1=0。若激活允许一个以零为中心的开邻域，由齐次性得到相同结论。

证明：对所有满足 r0^T h=0 的 h，假设迫使 r1^T h=0，故 r1 属于 span(r0)。令 h=r0 得 |lambda|<=1。反向直接代入成立。等价的矩阵表述是 r1 r1^T <= r0 r0^T 的半正定序。证毕。

因此，通常会旋转残差方向的组平衡编辑不能在完全未知的激活分布上保证逐点输出误差统一改善。这个定理不假设市场分布，也不声称 Hepta 实际可达的 H49 集合等于全部向量；H49 含固定偏置，其实际可达集合必须另外分析。仅有固定偏置坐标并不足以破坏比例结论：若 h=(z,1) 而 z 遍历全部实空间，仿射残差零集仍推出同一比例条件；真正阻止无条件外推的是当前实际可达 z 集合受限。它排除的是跳过分布/可达域分析就宣称普遍保证的推理。

### 精确有理反例

取 w=(49/100,49/100)，尺度为 1。RTN 给 q0=(0,0)。为使组残差和接近零，改为 q1=(1,0)。残差和从 -98/100 缩小到 2/100。

| 激活 h | 原输出误差 | 编辑后输出误差 | 结论 |
|---|---:|---:|---|
| (1/2,1/2) | -49/100 | 1/100 | 平滑输入明显改善 |
| (1/2,-1/2) | 0 | 1/2 | 对比输入退化 |
| (1/2,0) | -49/200 | 51/200 | 即使非负输入也可能退化 |

这三行是代数代入的精确值，不是执行过的神经网络实验。该反例已足以否定“残差和更小必然更好”的无条件命题；无需为重复证明它消耗大模型算力。

## 4. 对 Hepta 原生规划器的具体要求

候选生成可使用解析结构，但必须明确它保护的量：例如某个公共状态子空间上的 A delta=0、特定动作优势的符号、First-Passage 的事件记忆，或同一已知 law 下的 NDU 下界。候选约束、状态分布、浮点执行误差与最终价值验证需要各自提供证据。

当已知一个受保护的激活子空间 U 时，令 U^T delta=0 可以精确保留该子空间上的线性输出。这是条件性结构保证，不能替代未覆盖状态的 NDU 验证。若只有有限保留激活，所得到的是有限约束保证，必须单独测量新 law/新世界上的收益与尾部损害。

联合修复应让 Agent 提出一个包含多个不重叠绝对字修改的整体候选，并让独立验证器评估最终组合。每个分支仍要绑定同一 parent、保护字段和预算。对一个单独修复暂时不涨分的情况，可以保留其假说分支；不应据此接受一个最终整体未通过验证的事务。详见 BUNDLE_REPAIR_THEORY_ZH.md。

浮点导出需要明确舍入模式、运算次序、下溢/溢出规则以及离散动作间隔。解析 Q* 的证明与实际 FP32/FP64 字节之间尚需数值误差证书；仅有权重哈希或逐点相等不能给出所有可达状态上的能力保证。

## 5. 下一阶段可审计的固定重放

公开权重机制审计预定只读取固定 float32_folded.npz、rtn_int4.npz 与 opus_int4.txt：核查 RTN 重建、P2 修改坐标和值、卷积核平衡、卷积核加 FC 平衡、全部尺度/偏置保护及原对象恢复。它可以验证作者产物和算法规则，不能测分类准确率。

分类重放若执行，应固定 FP32、RTN、P2、仅卷积核平衡、卷积核加 FC 平衡五臂，保存所有验证/测试预测和成对差异，不按重放成绩再筛选方法。应沿作者 val_idx 使用 5,000 验证样本与 10,000 测试样本，并遵循 [CIFAR 官方数据说明](https://cave.cs.toronto.edu/kriz/cifar.html)。这仍是公开产物重放，不是新 GPT 写手实验，不是 Hepta 新鲜 NDU 对照，也没有匹配 AdaRound 的信息量。

当前这两个阶段均未执行。已发生的操作仅为公开原件取得、哈希保存、源码审查与上面的独立推导。新权重审计源码的本地写入在 dispatch 前中止，未借工作环境故障重新提交任何已有科学实验。
