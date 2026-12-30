# 一手背景与本稿贡献边界

以下引用只提供研究背景和标准路线。本文公式(1)–(34)、余项界、现金域限制、jump反例及实际源码时钟辨别由正文在所列假设内独立推导。没有把文献的原模型直接等同本项目的hard codec、共享W、有限fuel和支付合同。

## 1. 连续时间组合控制

Robert C. Merton, “Optimum consumption and portfolio rules in a continuous-time model”, Journal of Economic Theory 3(4), 373–413, 1971. DOI: [10.1016/0022-0531(71)90038-X](https://doi.org/10.1016/0022-0531%2871%2990038-X)。[出版社页面](https://www.sciencedirect.com/science/article/abs/pii/002205317190038X)。

本轮实际读取出版社检索页面的题名、作者和出版信息；未读取收费全文，不援引其中未核实的具体定理。正文“Merton类”指共同噪声下的组合控制形式，不宣称已复现该论文全部问题或解。

## 2. 随机微分递归效用

Darrell Duffie and Larry G. Epstein, “Stochastic Differential Utility”, Econometrica 60(2), 353–394, 1992。[作者站点原论文PDF](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)。

本轮读取作者PDF的检索文本前325行（封面至正文早期光滑性讨论），包括摘要和递归定义背景。该论文讨论连续递归效用及相应条件下的性质和动态最优性；本稿没有声称当前平方根步长族满足其全部原假设，更没有据此推出带jump/reset的原实现收敛。全文43页未在本轮逐页审阅。

## 3. 一致格式仍需要比较与稳定

G. Barles and P. E. Souganidis, “Convergence of approximation schemes for fully nonlinear second order equations”, Asymptotic Analysis 4(3), 271–283, 1991。DOI: [10.3233/ASY-1991-4305](https://doi.org/10.3233/ASY-1991-4305)。[出版社页面](https://journals.sagepub.com/doi/10.3233/ASY-1991-4305)。

本轮读取出版社摘要和出版信息。标准路线要求单调、稳定、一致及极限方程的比较；正文只建立条件局部一致性和有限图误差，不套用这一背景来填补当前非局部jump、reset、终端和共享actor的适用性。

## 获取记录

作者PDF直接open成功；两个DOI直接open均返回工具不可访问，随后按原题名检索到上述出版社页面。没有规避付费墙、下载受限正文或把失败回执称成功。WEB_REFERENCE_METADATA.json保留精确URL、返回引用标识和实际阅读范围；不打包论文全文或大段摘录。
