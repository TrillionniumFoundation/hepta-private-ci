# HCSN 新数学报告：模型组合措辞的独立复核

审阅日期：2026-12-09。审阅对象为当前全仓审计报告、六物理参数理论及 variable-projection 下一步说明。以下是可直接用于总报告的模型边界说明，不修改父任务的工作文件。

## 1. 两个通过验证的模块并非同一个随机控制问题

| 对象 | 完整 HX price v3 | moving-corridor renewal physical tangent |
|---|---|---|
| 状态过程 | GBM 的 log-state，常参数 Brownian generator | 实空间 additive Brownian，规定的移动 corridor |
| 空间域 | default 下界以上的半线 | 两个移动吸收壁之间的有限区间 |
| 下壁事件 | default 后股权终止 | 经过连续 refractory delay 后重置到固定物理 a |
| 上侧条件 | 排除增长过快齐次模态的远场条件 | upper exit 永久逃逸 |
| reward/价值 | 有限债务期限 m、coupon/rollover cash、equity 折现 r | 新代码求完整 typed exit flux/count，没有指定同一金融 cash/value |
| 边界 | 由金融参数确定的 smooth-fit b | prescribed \(b(t)\)，金融内生边界尚未自动接入 |
| 已实现导数 | 九金融参数及固定 x/fixed-V 输入 | 六常物理参数及完整 regenerated birth sensitivity |

仅让 mu 等于金融 log drift、sigma 数值相同，仍不能消除空间域、upper-exit 条件、reset/intervention、reward 与 horizon 的不同。旧 HX equity 不能因此直接称为 corridor renewal 过程的相同价值函数。

## 2. 可以怎样连接

**作为显式特征组合可以连接。** 可定义某个金融价格函数作为神经状态的可微 feature，再把这个 feature 的分布均值送给读出；这是一种新的模型定义，需要相应 active/age/state/readout 导数，但不要求该 feature 是实际 generator 的价值函数。

**若要求同一生成元的价值解释，需要重新对齐方程。** 必须给出实际空间域、reward、terminal/upper-exit payoff、reset/intervention matching、期限状态与边界控制。重建后的 backward equation 可能有新解析族或数值求解，不能继续直接援引原 A7。

两种连接都需要将参数映射明确写出。若金融 theta 改变了 b、drift、sigma，而 controller 又决定 b(t)，必须把这些路径及 readout release-interface 项连接起来。分别验证两个模块的导数，不等于已经验证了整个连接图。

## 3. 对现有总报告措辞的意见

当前总报告对“规定边界下完整 flux”以及“控制器和 readout 参数导数尚需加入”的限定是准确的。建议在价格 v3 与物理通量章节之间加入上表或一个同等明确的段落，避免读者把两项资格相加理解为同一个完整 HX 再生网络已经训练就绪。

variable-projection 文档中的 envelope 和隐式验证损失公式本身正确。第 1 段的“把它们连接”宜明确：

> 先选定同一个实际状态演化、参数映射及读出特征 \(X(\alpha)\)，然后再使用其真实导数与内层 CE 求解器。不同价格/flux 模型的公式不能在未定义连接图时直接拼接。

在这个前提下，训练目标的 envelope derivative、验证目标的 implicit Hessian solve，以及 forward/reverse 模式的成本比较均可保留。该路径仍是明确可执行的下一实验设计，不是已完成的全网闭式或免梯度训练。
