# 条件信用分配的批内共享：保持梯度并减少重复图像前向

2026-12-22，America/New_York。本稿是根据固定实现的新增推导。参考已发布[条件信用分配源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a75fe476b8ece2461980e1443102283ccfa50cd/research/ndu_portfolio_risk_20261221/image_credit_training_20261222/conditional_credit.py)及同目录 path_math.py。本稿提出候选实现；未把下面的成本恒等式写成实测墙钟或新训练收益。

## 1. 可以共享的表达式

在同一次参数更新内，输入行 i 有 K 个已完成的 target-blind 路径。令 T_i 为根动作选 T 的 lane 集合。每个相应 correct_suffix 使用

\[
c_i=[h_i,\operatorname{onehot}(y_i),I_i^0],\qquad
I_i^*=\operatorname{sigmoid}(l_i^0+F_{\rm image}(c_i;\theta)).
\]

h_i、初始图像 I_i^0、初始 logits l_i^0 和训练标签 y_i 对同一输入行全部 lane 相同。图像精修器是两层确定性 Linear/tanh；没有 dropout、跨行 batch statistics、内部随机数或 lane 状态。因此 I_i^* 不依赖 lane、初始抽样 token、post-T actor 概率或该 lane 的文本概率。

正确 token 下的 actor feature 还读取该 lane 的 text probabilities。不能将不同 lane 的 actor 结果也据此合并；本候选只共享上式图像表达式，actor 继续按原 lane 和真实 feature 执行。

## 2. 完整梯度等价

令 L_{i,l}(theta,I) 为原条件增量的实际 surrogate，包括其 live 回报、detach 权重、prefix/suffix score 与独立 critic 合同。它可对不同 lane 有不同系数、概率或费用。对当前实际计算图声明的微分，

\[
\nabla_\theta\sum_{l\in T_i}L_{i,l}(\theta,I_i^*(\theta))
=\sum_{l\in T_i}\partial_\theta L_{i,l}
+(\partial_\theta I_i^*)^\top\sum_{l\in T_i}\partial_I L_{i,l}.
\]

原图复制同一图像子表达式后再求和，共享图则把各 lane 的 cotangent 先相加再逆传同一子表达式。两式由线性性相同，包含 encoder、初始 image head 和 image_refiner 的所有祖先；不能 detach 共享图像或其上下文。

既有 model/critic 的参数隔离、原联合奖励、部署费用、prefix score、正确 token 的 STOP 与 I 两分支全部保留。共享不增加另一个 score 项，也不把同一质量增量重复加回原采样奖励。理想分类概率与 midpoint_q_integrand 的身份维持原协议：后者仍是旧格点抽样下已声明的 p-score 积分量，不能改名为 q 目标的真梯度。

该命题是确定性实数计算图的等价。不同 batch shape 的浮点线性代数可能改变末位舍入，故须保存实际最大差异、完整梯度与选中轨迹比较；不宣称参数字节在 600 次 Adam 后必然相同。

## 3. 真实前向工作量

记 N=sum_i |T_i|，M=sum_i 1{|T_i|>0}。原每个前缀新增 actor 288 MAC 与图像 MLP 4,928 MAC，即 C_old=5,216 N。

在本批内先对 union(T_i) 的 M 个唯一行计算一次图像，再让各 lane 引用对应行：

\[
C_{\rm shared}=288N+4928M,\qquad
C_{\rm old}-C_{\rm shared}=4928(N-M)\ge0 .
\]

K=4 时 M≤N≤4M，新增信用分配前向的最大相对减少为 231/326，约70.86%；N=0 时两个新增量均为零。此上界只涉及这部分额外 Linear MAC。原选中路径、encoder/head、critic、索引与图管理、反向、优化器、保存和实际墙钟仍单列，不用它声称全训练加速70.86%。

采样路径的部署费用仍是原 STOP/T/TI/I/IT 费用；减少训练中的重复反事实前向不改变被建模的部署路径成本。matched-budget 端点以实际全训练前向库存重新确定，不能把预测节省当作已经执行了更多更新。

## 4. 批内所有权与实现约束

共享缓存只存在于一次 credit_losses 内；其所有者必须是同一 model、shared state、work 计数器、参数版本和输入/标签张量。新 batch 或 optimizer.step 后直接失效，不按外部文本标签跨输入、跨模型或跨参数复用。

所有目标盲路径仍先按原 RNG 和原菜单结束，之后才构造训练目标条件缓存。唯一行按排序索引构造；每个原 T-prefix 行必须被覆盖且只映射到自己的共享行。没有 T-prefix 时不额外调用图像精修器。真实 Work.linear 的 returned calls 与 attempted calls 都保留；不能从旧理论费用倒填执行库存。

actor 的局部概率、格点计数、prefix/suffix score 和部署路径均照原实现；共享图像只进入训练条件回报，未给部署 actor 或 sampler 注入标签。不能用缓存修改 draw_batch 中的生成转移。

## 5. 资格与后继训练

先使用固定输入和固定已记录抽样坐标比较原实现与共享实现：无 T、只有一个 T、同输入多 T、不同初始 token、多输入行、对应 actor 状态不同、实际正确 TI 等情形必须覆盖。保留原 model/critic 的全部22张量梯度与 critic 部分梯度，核原路径、RNG、概率核、损失微分及实际 N/M/调用库存；禁止只检查四个 image_refiner 张量。

这是针对重复子表达式的功能正确性验证；不重跑已经完成的原均值资格来增加次数。若实际浮点差异会改变 actor 概率或抽样路径，须先定位原因，因为本候选没有授权改变这些计算。

资格通过后，训练以原三种子、初值、batch 顺序、优化器和费用口径固定；原未共享三 fit 已保留，可复用其完整终点作为数学等价的对照，不重复跑旧方案。报告相同更新数的数值差异、相同前向预算的质量差异、全部新增工作与真实墙钟。任何正负结果都保留；共享成功只关闭冗余计算这一项。

