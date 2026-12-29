# HCSN 二阶伴随执行方式

此目录增加两份可显式选择的实现：

- `second_order.renewal_scan(coefficients, initial)`：可对序列 VJP 再次微分的三角更新。
- `second_order_stem.SecondOrderStem`：把该更新接入完整 HCSN 输入投影、多层主干和输出头。

新类使用相同的模型参数布局，可以用 `load_state_dict` 复制结构兼容的状态。现有一阶实现保留独立的执行身份。

## 使用

```python
import torch
from tools.hcsn.direct_stem_20261227.upstream.config import HCSNConfig
from tools.hcsn.linear_work_scan_20261228.second_order_stem import SecondOrderStem

config = HCSNConfig(
    width=8, layers=2, input_dim=3,
    heads={"activity": {"dim": 2, "kind": "mse"}},
)
model = SecondOrderStem(config, dtype=torch.float64)
inputs = torch.randn(2, 5, 3, dtype=torch.float64, requires_grad=True)
outputs = model(inputs)
loss = outputs["heads"]["activity"].square().mean()
values = [inputs, *model.parameters()]
gradient = torch.autograd.grad(loss, values, create_graph=True)
direction = [torch.ones_like(value) for value in values]
product = sum((g * v).sum() for g, v in zip(gradient, direction))
hvp = torch.autograd.grad(product, values, allow_unused=True)
```

某些输入若不参与目标，`allow_unused=True` 允许其二阶结果为 `None`；调用者应根据目标语义解释这一情况。它不能用来判定一个被截断的梯度计算图仍然正确。回归测试既比较完整参数的 Hessian-vector product，也用独立有限差分检验二阶路径。

分块续算时把上一段返回的 `state` 原样传到下一段，保留其计算图。这样对整段损失求导会包含跨段状态的影响。

## 数学适用条件

同一层在一个时间步的通道系数依赖该层输入，更新为
\[
 b_t=d_{b,t}b_{t-1}+g_ta_{t-1}+r_{b,t},\qquad
 a_t=d_{a,t}a_{t-1}+r_{a,t}.
\]
输入条件化允许使用关联的仿射前缀扫描。若系数还依赖本层前一状态，必须重新推导相应算法。返回状态与原输入被保存在可微分路径上，供完整序列反向灵敏度及其再次微分使用。

计算使用反向模式自动微分。这个执行方式解决二阶路径的可用性；它没有把主干训练变成只看初始输入与最终 token 的权重反演。

### 通道接点

固定模型的 hit 通道在 \(x=0.825-\mathrm{drive\_pre}=0\) 处为 \(C^1\)，左右二阶导数分别为 \(-3/2\) 和 \(1/2\)。ready 状态的二阶跳跃为 \(2\partial_h A<0\)。因此，经典 Hessian 的解释限于光滑分支内部。自动微分在接点选择的算子导数约定不能代替不存在的经典二阶导数。put 通道以及积分计算的数值分支也须纳入使用者的正则性判断。

采用弱正则 FBSDE、广义导数或平滑后的新模型时，应分别给出其适用条件与执行身份。此实现沿用固定模型的通道函数。

## 回归与来源

从仓库根目录运行：

```sh
python -m unittest tools.hcsn.linear_work_scan_20261228.test_second_order
```

三项包回归覆盖 F32/F64 全部系数与初始状态的梯度/HVP、有限差分 gradcheck/gradgradcheck，以及完整两层主干的整段和分块续算。旧一阶 profile 的 `once_differentiable` 负控制通过第二次 `backward()` 显式遍历错误节点，避免原输入被剪枝后静默返回未使用梯度。

独立研究资格在固定 CPU F64 输入上完成 51 项检查，包含完整两层、626 个参数及输入的 HVP 和跨段状态。源代码、固定协议、原始数组、数值资格和计时原件位于 hepta-papers 的
`research/pft_fbsde_hepta/r17_risk_boundary_20261228/hcsn_second_order/`。
该研究完整结果 SHA256 为 `ea633cd4468bfcc6c665e06f5a23df416197a3768960e14809b572beff97ec7f`。

执行方式的源代码与研究副本除导入路径外 AST 相同；上游 HCSN 模型/config/原扫描文件的精确 SHA256 记录在包验证原件中。吞吐结论以各自固定形状的原始计时为准。
