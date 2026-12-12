# 研究定位与正式发表文献

本文件把已实现的项目增量与已有方法区分，用于后续实验和论文定位。
它没有声称完成全球文献优先权检索，也没有将未执行的规模实验登记为结果。

## 1. 从 HX 继承与本轮扩展的部分

[He 与 Xiong，Journal of Finance 2012](https://www.princeton.edu/~wxiong/papers/rollover.pdf)
提供有限期限滚动债务、股权停止问题与内生违约边界。它的债务、股权和
首达量各有自己的边界条件。原违约过程吸收终止；重复发放、强制等待、
reset 和神经控制输入是本项目另外定义的过程。

本轮在固定完整现金流与生成元后，构造 matched-cost 再生值和事件数，
补齐保守参数域上的全策略最优性验证、外部成本到神经阈值的可逆
映射及完整正成本的无干预相位分类，以及可执行的单 cell 参数链。
另外推导了光滑充分域参数化、具有压缩条件的成本反馈和给定内部边界
目标时的直接参数编辑。这些推导各自标明解析与实际资格范围。
定理使用经典 renewal、ODE 分解、
随机控制验证和逆函数定理；其项目意义是消除生成元与读出不一致，不能
把这些基本数学工具本身列成首次提出的方法。

## 2. 可微 SNN 已有精确事件方法

[SparseProp，NeurIPS 2023](https://papers.neurips.cc/paper_files/paper/2023/hash/0b443d358a391166d1fbf551fb53de02-Abstract-Conference.html)
研究经典 integrate-and-fire 网络的稀疏精确事件模拟及 BPTT。
[Holberg 与 Salvi，NeurIPS 2024](https://proceedings.neurips.cc/paper_files/paper/2024/hash/3855b10f44494f5ba4c283a00079f1e2-Abstract-Conference.html)
为随机事件系统的轨迹与事件时刻参数导数给出充分条件，并提供可微求解器。
因此 hard event 在时间上的不连续并不等价于所有模型参数导数都不存在。

HCSN 的差异应通过自由边界消息、同生成元的价值/风险关系、可学习恢复
机制与真实总成本来建立。若采用总体发放流，仍要正确表示 active/age
质量与重复出生历史；单路径首达事件和初始原子不能被“连续消息”一词抹去。

## 3. 现代序列基线与算子概念

[Mamba-2，ICML 2024](https://proceedings.mlr.press/v235/dao24a.html)、
[Mamba-3，ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/8abd2043b71a074278d5f687947bff9c-Abstract-Conference.html)
和 [Gated DeltaNet，ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/4904fad153f6434a7bcf04465d4be2cc-Abstract-Conference.html)
都是应纳入后续序列任务比较的正式来源。
[FlashAttention，NeurIPS 2022](https://proceedings.neurips.cc/paper_files/paper/2022/file/67d57c32e20fd0a7a302cb81d36e40d5-Paper-Conference.pdf)
已避免将完整注意力矩阵存入 HBM，故朴素二次显存不能作为所有现代
Transformer 的实际成本。

[神经算子，JMLR 2023](https://www.jmlr.org/papers/v24/21-1524.html)
针对函数空间之间的可学习映射。一个带 PDE 背景的标量激活，并不自动
具备跨离散化泛化或函数空间算子逼近性质。本研究应分别指定初态空间、
边界输入空间、输出通量范数和数值近似族。

## 4. 权重编辑与训练替代的实验边界

[AlphaEdit，ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html)
与 [CrispEdit，ICML 2026](https://proceedings.mlr.press/v306/ikram26a.html)
提供保留能力的几何约束思路；
[Fine-tuning Done Right，ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/74b8ccb5ad21871fd436867df19c35ac-Abstract-Conference.html)
支持使用充分调参与公平预算的局部微调基线。

[DiKE，ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/835ced593e668e39f19c9ad2f4ee5683-Abstract-Conference.html)
将目标与非目标表示分解，并导出闭式 rank-one 参数更新；
[TCPE，ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/1e269abc604816c35f600ae14b354efd-Abstract-Conference.html)
使用稀疏 TransCoder 特征定位代码知识编辑。它们使“定位什么表示、
保护哪些非目标输出”成为算法的一部分，不能仅凭最后一次矩阵更新
有闭式，就把此前表示构造与目标选择视为无成本。

本轮直接 CE 比较的实证是：同一冻结特征和目标下，三种求解器全部收敛，
固定公开回归上的同格分类向量一致，两个冻结 Newton 实现的 CPU 求解
成本有约 1.12 的描述性比值。它不测量全网络表示学习或所有参数的训练。
固定首达字典的稠密性与 ridge 一次求解，是经典多项式逼近的直接推论；
其高维字典规模、条件数与实际任务收益还需实验。

下一项具有明确技术内容的工作，是在同一个已声明的状态过程上联接
完整物理参数链、可行域保持和读出消元，并与联合训练、同算法不同导数
实现比较到达相同任务质量的总成本。已通过的多个不同模型资格不能
相加为一个尚未实现的统一网络。
