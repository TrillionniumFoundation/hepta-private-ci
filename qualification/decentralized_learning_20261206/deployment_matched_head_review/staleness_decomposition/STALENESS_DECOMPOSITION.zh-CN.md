# 陈旧消息误差的事后代数分解

这是对第二轮 deployment-matched calibration 的固定 fresh 预测所作的描述性诊断，不是新模型、不包含拟合，也没有将 fresh 统计量用于 head 或候选更新。全部240个原始预测文件的 SHA256 已核对，未修改预测。

对同一个 template/distribution/method，将 stride=1 的误差记为 `e1=p1-y`，较大 stride 的预测变化记为 `delta=ps-p1`。逐样本恒有：

\[
\mathrm{MSE}_s-\mathrm{MSE}_1
=2\,\mathbb E[e_1\delta]+\mathbb E[\delta^2],
\quad
\mathbb E[\delta^2]=(\mathbb E[\delta])^2+\mathrm{Var}(\delta).
\]

对180个消息陈旧度比较，分别计算全部query、A分支和B分支，共540项恒等式；全部在固定 `1e-10*(1+abs(stale_MSE))` 数值容忍下闭合。原始每行、分支计数、cross term、二阶矩、均值平方、方差和恒等式残差均保留。

## 分支均值漂移占据大部分扰动能量

下面的比例是每个 method/stride 下24个分支（6模板×2分布×A/B）的 `sum(n*mean(delta)^2) / sum(n*mean(delta^2))`。它先在每个query分支内计算均值，避免两个分支相反方向的偏移互相抵消。

| 方法 | stride 2 | stride 4 | stride 8 |
|---|---:|---:|---:|
| original_frozen | 98.1334% | 99.8233% | 99.9430% |
| matched_frozen | 99.6881% | 99.9525% | 99.9606% |
| program16 缓存池 | 99.7375% | 99.9525% | 99.9069% |
| random16 缓存池 | 99.6987% | 99.9358% | 99.8049% |
| adjoint16 缓存池 | 99.7477% | 99.9669% | 99.9345% |

所以，在这些已保存的固定预测上，陈旧消息所引起的大幅变化主要表现为 query 分支内的均值漂移。巨大的 MSE 本身不能证明 source 信息全部消失，也不能仅凭概率状态归一化就判断 readout 仍处于正确数值工作区。

这些比例不证明去掉一个截距就足以恢复原质量：原始误差和delta之间还有cross term，delta的绝对方差也可能显著。这里没有把减去fresh均值后的预测作为新模型评价，没有创建oracle修正分数，更没有修改任何训练或fresh选择。

这项事后诊断为已独立冻结的通信步幅匹配head实验提供解释背景。真正判断训练时按stride校准能否改善，需要只用development数据拟合，并用另一组fresh样本评价；不能直接把这里的fresh均值搬进模型。

输入绑定：第二轮fit发布 `a110273fcac49b3cf68551689c8ac6844043878e`；EVALUATION.json SHA256 `a8bf5eb47f00ec37434ea3429d31c0306578dd1e07dfcbfdd458fd81d5550cc1`。程序0模型forward、0head solve、0参数更新。`DECOMPOSITION.json`、`decomposition.csv`、`summaries.csv`保存全部540项与来源hash。
