# 两步正即时效用 candidate：独立静态数学复核

此文审查源码及数学接口，不是实际 Torch、神经、codec 或 provider 执行证明。
当前 v1 终值 harmonic 五部分资格与这些新文件保持独立；不修改或继承新的两步
模型尚未执行的证据。

## 已读版本

首次已读 recursive_harmonic_two_step_candidate/recursive_q_gradient_v1.py：
ed0aa120e765a5822a3c2026a49cea4c01b61f1fb74023e0452f21fb98e658db，
374 行。随后已读修订版：
bbad55f56117b6347fbac371d79c2ee4ac3e6cd2cefbc29a2a77b3917ee17af4，
416 行。第二版主要加强固定人口、树/随机长度/原文件准入、乘法失败保留，
并按独立复核意见补全三个目标的语义。

## 数学主路径

- capped_combination 使用实际 capped 长度的 \(1-\frac12\sum P_n\)，
  不是把 deterministic-J 的 \(2^{-n}\) 系数错误套入本样本 law。
  权重是 leave-one-out 乘积，合法 \(C_j=1\) 时没有除零；它们与自己的叶子
  创新条件独立，并从计算图中脱离后乘上修正项。
- tree_surrogate 精确使用
  \(\widehat C+\sum_j\operatorname{sg}(w_j)(S_j-C_j)
  +\operatorname{sg}(\widehat C)L_{\rm prefix}\)。
  prefix score 出现一次，系数是整个递归回报。没有把它替换为
  \(\sum w_jC_j\)，也没有给每个叶子重复计入。
- _draw_tree 编码一次、推进 prefix 一次，再把同一 live prefix 传给全部叶子。
  _leaf_from_prefix 的 hit log-mass 只取该次 suffix 的 aux；没有读取 prefix
  log-mass。前缀 tensors 的摘要在每次 suffix 前后及分支后保持相同。
  这些守卫检查数值状态没有被 mutation；实际 autograd 连通性仍由新资格检验。
- 全部叶子以各自独立 core/emission seed 从同一个 prefix 开始。它们没有沿
  一条连续 trajectory 串行继续，也没有复用一个有限叶缓存。
- N 由额外独立的 11 个公平 bit 决定，first-zero 及全 ones 情形正确产生
  \(\min(N,12)\)。长度分布不依赖 target；未消费叶子的地址仍被登记，
  但没有被误记为真实生成调用。
- generation_binding 复用已审 v1 的 target-free terminal generation binding，
  另加新模块身份、J 和 coin law；完整 objective condition 仍包含离线 target。
  同一 model/public/schedule/role/draw/index 改 target，应使 coin、prefix、
  全部 leaf innovations 和实际媒体保持相同，只有评分与导数可改变。
- root NORMALIZER 重新生成自己的 prefix，A/D 的 coin、prefix、所有已声明
  leaf seed 集合分离。仅叶子 RNG 分离而共享 prefix 不满足此数学条件。
- multiply_recursive_fixed12 的负号、固定 root beta \(1/2\)、None 保留、
  no-grad 乘法、正系数有限项均正确。其独立随机样本要求为十二个完整根树，
  而不是十二个条件于同一根前缀的叶子。

## 已闭合的表述问题

首稿只写 root_population 为 \(U_{0,J}=1/2+1/(2q_{0,J})\)，同时实际采用
有限 K12 梯度系数，容易把这两个目标混同。416 行版已经同时声明：

1. 精确递归 \(U_0=\frac12+\frac1{2E[2q_1/(1+q_1)]}\)；
2. 只近似内层的 \(U_{0,J}=1/2+1/(2q_{0,J})\)；
3. 有限系数 primitive \(U_{0,J,K}=1/2+\frac12\sum_{n=0}^{13}(1-q_{0,J})^n\)。

其 ideal-law 无偏声明只针对第三个的梯度，且前提是 D0,J 的估计恒等式有效。
它明确不把该 primitive 称作 normalized CE 或精确递归 operator。

外层系数相对尾 \(29/4782969\) 使用的是总体均值 \(q_{0,J}\ge2/3\)；
capped 样本的下界仍是 \(1/2+2^{-13}\)。源码没有错误地要求有限样本均值
也必须超过 \(2/3\)。

## 独立纯数学参考

recursive_harmonic_two_step_reference_v2.py 及其原执行结果已经由本代理
实际运行，source SHA 为
1069ccd4e7da8347ad8dfa51568753a24331af3449bd58fcfd0e97dc77a2dc67。
它不 import 此 Torch candidate，而以标准库 Fraction、独立 forward Dual 和
完整 outcome/score 穷举核对相同接口。共享 prefix 的切向量同时影响叶子概率
和叶子 payoff；五方向都通过，且错误的 prefix/weight/normalizer 用法被反例
识别。此参考不能替代真实 first-passage/codec 模块的运行资格。

一个应保留的边界是 J=1：把 prefix 系数换为 \(\sum w_jC_j\) 恰好只删去
常数 baseline，因此可以无偏。参考在 J>=2 的非线性情形显示偏差；任何文字
结论不应声称所有 J、所有分布下替换都必错。

## 仍需封存后的新资格覆盖

实际 Torch qualifier 应直接调用新 capped_combination/tree_surrogate 对上述
可穷举 finite law 的完整期望导数进行对照，并核对 prefix→leaf 概率和
payoff 两条路径、prefix score 只出现一次。这个小 oracle 不需要调用神经
模型或实际媒体。

真实祖先部分按新 one-case 协议检验：完整 source、原祖先 identity、新 runtime、
实际 D4/N12/target-replay1、live prefix graph、所有 source/model bytes 和 None
grad 不变、global RNG 不变、owned RNG 正常推进、实际叶子数 L、transitions
为 prefix 数加 L、媒体数为 4L。target replay 不计入独立主统计人口。

任何这些新 gate 的通过必须来自最终封存 source/profile 的原执行；不能由
已通过的终值 harmonic v1 推出。不同候选 source hash 对 RNG 的变化也须在
首次执行前冻结，不允许根据资格结果改 source 后冒称相同 population。
