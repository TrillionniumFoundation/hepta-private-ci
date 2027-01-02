# 固定概率场的有理区间验收 v1：执行前规格

本增量对给定正有理 parent/candidate 矩阵进行数值不等式核验；计数来源与误差界须由外部独立建立。它不训练模型、不读取质量数据。

## 数学对象

共同 gates p 非负且和为1；存储矩阵 A_k 的行和为 s_k；理想概率定义为 R_k=(p A_k)/(p s_k)。不把逐行归一改写后的矩阵冒充原 parent。固定 parent responsibilities r_ij=p_ij A0_jy/(p A0)_y，真归一计数为 C。给定可信 ||C-Ctilde||_1<=epsilon：

L0-L1 >= sum(Ctilde log(A1/A0)) - epsilon max|log(A1/A0)| - log(max(s1)/min(s0))。

全输入逐类别保留因子为 min(A1/A0)*min(s0)/max(s1)，报告时与1取最小值。任意给定Ctilde及epsilon自身不足以证明真实训练NLL改善。非unit行和时，本规格的normalized输出不同于原pA的PDE/Z；FBSDE重绑定需采用对应分母heat场。

## 有界算术

1..256个矩阵元素；输入只能是int或显式Fraction；分子/分母各不超过512bits。逐项累加的行和与计数总量不超过1024bits，派生log比值不超过1056bits。预算超出时明确拒绝。epsilon在[0,2]且|sum(Ctilde)-1|<=epsilon。

精确写x=2^k r，1<=r<2，令z=(r-1)/(r+1)。在0<=z<=1/3上：

log((1+z)/(1-z)) = 2 sum_{n=0}^{N-1} z^(2n+1)/(2n+1) + remainder，

0<=remainder<=2 z^(2N+1)/((2N+1)(1-z^2))。

N固定32；每项以128bit定点向下/向上取整，余项向上取整。ln2使用z=1/3；负k交换乘积区间端点。计数加权和向下取整，计数误差费用和normalizer向上取整。全过程只用Python整数/Fraction，不调用libm、NumPy、SVD或QR。

## 一次冻结功能运行

1. 1、正/负2幂、3/2和7/5的log区间，与100位Decimal读数比较；区间数学保证来自上述余项推导，参考读数用于回归。
2. 单basis二分类，parent=(1/2,1/2)、candidate=(3/4,1/4)、真计数(1,0)，验证正改善界。
3. 保留同一候选，近似计数(1,0)、真计数(0,1)，epsilon=2拒绝改善；不得把统计误差改为0冒充通过。
4. 非unit行和下先混合后全局归一，验证normalizer收费、全输入floor和真实对数改善下界。
5. 多basis、零计数列，输入类型、符号、总量与预算拒绝。

记录全部check_update接受/拒绝调用、实际log/series调用、环境、墙钟及CPU。没有质量模型拟合或新标签。任何失败保留原始结果，修复后必须形成新attempt，不覆写本次输出。

## 发布与执行次序

规格、源码和测试先持久保存并发布；静态审阅后首次功能运行可通过原HeptaRuntime/Colab或可用本地解释器。不得修改矩阵、精度、项数或容差来追逐既有运行结果。与Gaussian概率拟合功能包使用各自回执，成本分别记录。

