# 为什么 R1 的六对 output / multilayer 结果完全相同

## 结论与范围

固定官方 demo 把原输出权重设为 128 个零；每个 proposal 都从这一原模型重新开始，并且多层分支先算 hidden 敏感度、后更新 output。因此，在这个特定初始点，hidden 的有限差分矩阵为零，hidden 更新为零，六对相同 λ / radius 的 output 与 multilayer recipe 会进入同一个输出层求解。实际保存的 13 行报告与这个推导一致：六对的 utility 和 pair_loss 都相同。

这是源码和已保存报告的只读推导，没有新 forward、fit、随机数或菜单调用。本文件不宣称已经独立解析保存 NPZ 的全部数值；那可以作为单独冻结的标准库保存数据核对。

## 1. 实际调用链

固定提交为 `limengran98/WeightLoop@cbd76b57e6ecfc0be0fda3c797146cb06e82f7be`。

1. `examples/feedback_demo.py` 生成 `z` 和 `hidden`，设置 `w = np.zeros(128)`、`bias = 0.1`，向 `choose_update` 传入 75 条 feedback。文件 SHA `469d78f973c76da8f08c064c30c96e9a6d91be513d6b82ee2c40d95a7ff85dd5`。
2. `weightloop/selection.py::choose_update` 只构造一个 `NativeMLPEditor(z, w, bias, hidden_bias, seed)`。它遍历 12 个 recipe，每个 recipe 的三个 fold 都调用 `editor.propose(...)`；前一个 recipe 的参数不写回 editor。最后选定的 recipe 再从同一个 editor 对全部 75 条 feedback 调用一次 `propose`。文件 SHA `2b4c70c108864c4308ff0228521760accda6e4fa1424cbeaaaf930cf3d5e530a`。
3. `weightloop/functional.py::NativeMLPEditor.propose` 的第一句是 `vector = self.base.copy()`。只有 scope 为 multilayer 才先执行 hidden 有限差分与 ridge；之后两类 scope 共同执行 output ridge。没有“先更新 output、再用新 output 重新估 hidden”的步骤。文件 SHA `a37b50ae22c72843767b609cd24f26448d071ebee1e7ddf476e3bbb80e694bb8`。

## 2. 零敏感度的数学原因

记原 hidden bias 为 β₀，当前可写 hidden bias 为 β，输出权重为 w，固定输入为 z。官方 forward 是

\[
f(z;w,\beta)=\operatorname{ReLU}(z+\beta-\beta_0)^T w+b.
\]

在原模型 w = 0 时，对任何使表达式有限的 β，f 都等于 b。因此不只是某种微分近似失效：这个原模型对 hidden 参数的函数响应本身就是常数。

源码多层分支对第 j 个方向 dⱼ 使用 ε = 0.1：

\[
J_{ij}=\frac{\operatorname{ReLU}(z_i+\epsilon d_j)^T w
 -\operatorname{ReLU}(z_i-\epsilon d_j)^T w}{2\epsilon}=0.
\]

随后 `G = J.T @ J / n = 0`，右端 `J.T @ residual / n = 0`。正则项为

\[
\lambda_{rel}\max(\operatorname{tr}(G)/32,10^{-12})>0,
\]

因为所有 recipe 的 λ 为 0.1、1 或 10。线性系统有唯一解 α = 0；半径缩放也保持零。于是 β = β₀，后续共同输出特征变成 `H = ReLU(z)`，与 output-only recipe 相同。输出权重的尺度 `self.ws` 同样由原零 w 得到，两个 scope 完全共享；匹配 λ 和 radius 时，输出层的矩阵、右端与求解次序也相同。

这不是“输出已经更新，所以 hidden 没用”的现象；恰好相反，hidden 分支在每个 proposal 中读取的始终是未更新的零 `self.w`，并且没有第二轮回访。

## 3. 保存报告显示了什么

实际官方 `report.json` 为 2,527 B，SHA `9c65ab73ee01018b55bc6571dcb306208d255ff58eed5f614c9d996b674a568d`。其中六对匹配 recipe 的 utility 与 pair_loss 一一相同。最优 output recipe 先出现；后面的 multilayer counterpart 没有严格改善 pair_loss，所以不会替换它。选择器的更新条件是低于当前 best 至少 `1e-12`，相等不触发替换。

实际选择 `output_lambda0.1_radius1.0`，128 个参数改变。150 条 query 的 MSE 从 `0.00464080644959493` 降为 `0.001958806046622593`，BU20 从约零升为 `0.8476527138439386`；保存参数再重载的最大响应差为零。两种 scope 的相同结果本身不能当作多层改进成功的证据。

## 4. 能验证与不能验证的能力

该 demo 验证了固定 feedback 上的输出层求解、fold-only 选择、参数存储、同一 forward 的重载和独立 query 评分。它也实际执行了多层分支的有限差分成本，但 hidden 敏感度在该初始点退化为零。

它没有验证非零 hidden 敏感度的有效定位、多层联动的收益、跨结构稳健性、同信息 Adam 相对优势，或论文四个原生任务的复现。不能把全菜单的有限差分调用删除出成本账，也不能把成功的输出层例子扩写成成功修复隐藏电路。

对 Hepta 的启示是：权重可写、算子接口与事务正确只是执行前提。要验证状态表示、Belief 或 First-Passage/Reset 的编辑能力，测试的原模型必须对相应坐标具有非退化响应，而且端到端 NDU 门仍须独立验收。本推导不建议修改已经执行的 R1 菜单，也不触发任何新训练或测试。

## 5. 固定源码块与核对方式

以下链接都固定到同一原始 Git 提交，行号按已回收且逐 SHA 核对的原文件计；不指向可变分支。此补充只定位已有调用链，新增 forward、fit、模型加载、随机数和科学 replay 均为 0。

| 固定源码块 | 本推导使用的事实 |
|---|---|
| [feedback_demo.py:23–38](https://github.com/limengran98/WeightLoop/blob/cbd76b57e6ecfc0be0fda3c797146cb06e82f7be/examples/feedback_demo.py#L23-L38) | seed 17、225×128 输入、128 个零输出权重、75 条 feedback、保存 original / updated / feedback |
| [feedback_demo.py:39–50](https://github.com/limengran98/WeightLoop/blob/cbd76b57e6ecfc0be0fda3c797146cb06e82f7be/examples/feedback_demo.py#L39-L50) | 同一个 query forward、原更新参数与重新加载结果相等、150 条 query 的报告计算 |
| [functional.py:4–10](https://github.com/limengran98/WeightLoop/blob/cbd76b57e6ecfc0be0fda3c797146cb06e82f7be/weightloop/functional.py#L4-L10) | 先 output 后 multilayer；各自相同 3 个 λ、2 个 radius |
| [functional.py:14–38](https://github.com/limengran98/WeightLoop/blob/cbd76b57e6ecfc0be0fda3c797146cb06e82f7be/weightloop/functional.py#L14-L38) | 固定 self.w、self.beta、self.base；尺度与 32 个方向仅初始化一次 |
| [functional.py:40–62](https://github.com/limengran98/WeightLoop/blob/cbd76b57e6ecfc0be0fda3c797146cb06e82f7be/weightloop/functional.py#L40-L62) | 实际 forward、ridge 正则下界和半径裁剪 |
| [functional.py:64–92](https://github.com/limengran98/WeightLoop/blob/cbd76b57e6ecfc0be0fda3c797146cb06e82f7be/weightloop/functional.py#L64-L92) | 每个 proposal 从 base 复制，先 hidden 有限差分，后 output；hidden 使用原 self.w |
| [selection.py:72–101](https://github.com/limengran98/WeightLoop/blob/cbd76b57e6ecfc0be0fda3c797146cb06e82f7be/weightloop/selection.py#L72-L101) | 单 editor、各 fold 重建 proposal、未写回 editor、严格 1e−12 选择门、最后一次 refit |

原三个源码全文、它们的清单与实际 replay 输出都保存在原始私有归档中。公开结果中的原报告逐字保留；这里的解释不把事后推导包装成新增实验。
