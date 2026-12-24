# 直接调用 HCSN

[模块](hepta_flow.py) · [逐通道独立复算和梯度测试](check_flow.py) · [CPU 结果](flow_cpu.json) · [群体方程](COHORT.md) · [连续可微插值](SMOOTH.md) · [可学习合约](CONTRACT.md)

从本目录启动 Python，安装[数值依赖](REPRODUCE.md)。基础接口使用 PyTorch 张量和标准自动微分，首次初始化用 NumPy 和 SciPy 生成解析矩表。在线循环不调用编译器。下面是双层、每层 24 个单元、输入每帧 13 维、四种类别的例子。

```python
import torch
from hepta_flow import BoundaryFlow, HeptaContinuousSpiking

torch.manual_seed(303)
torch.set_num_threads(1)
model = HeptaContinuousSpiking(13, 4)
x = torch.randn(7, 8, 13)
label = torch.randint(4, (7,))
optimizer = torch.optim.AdamW(model.parameters(), lr=.004)
optimizer.zero_grad(set_to_none=True)
loss = torch.nn.functional.cross_entropy(model(x), label)
loss.backward()
optimizer.step()

with torch.no_grad():
    left = model.stream(x[:, :3])
    right = model.stream(x[:, 3:], tuple(layer.state for layer in left))
    z = torch.cat([left[-1].message, right[-1].message], dim=1)
    torch.testing.assert_close(model.head(z.flatten(1)), model(x))
    print(left[0].first_passage.shape, right[-1].boundary.shape)
```

## 接口的含义

| 调用或字段 | 数据 | 用途 |
|---|---|---|
| `BoundaryFlow()(drive, logits, state)` | 驱动形状为批量 × 帧数 × 单元数，合约原始参数为单元数 × 2 | 单独使用一个群体层。省略参数即用基准合约，省略状态即复位 |
| `model.stream(x, states)` | 每层一份 `Trace`，每个时序字段只包含本次输入的帧 | 下一次用每层的 `state` 续算，保留前缀的梯度 |
| `boundary` | 对数边界位移 $b$ | 实际边界为 $B\exp b$，基准 $B$ 随单元合约改变 |
| `message` | 对 $b$ 的固定下三角仿射校正 | 唯一传给下一层的量。使用 `whiten=False` 可直接发送 $b$ |
| `call`、`put` | 各活跃批次加权股权矩与组合债损矩，后者含不应期质量 | 直接进入边界反馈。使用各合约自己的静息参照 |
| `first_passage` | 当前时间步进入不应期的期望质量 | 群体发放强度的步积分。无需阈值代理导数 |
| `active`、`refractory` | 本步释放前的存活量、不可用质量 | 两者合计为一。独立检查将当步及前两步首达量与活跃量相加 |
| `model.encode(x)` | 批量 × 帧数 × 末层单元数 | 用作编码器，按需接任务头。`model(x)` 的默认分类头读取完整八帧 |

**窗口约定。** 单个窗口支持 1 到 8 帧，可拆成任意正长度的块。批次顺序、设备、合约和权重必须保持相同。一次参数更新后应从新窗口开始。在一个窗口内累积损失后统一反传。状态不会自动脱离梯度图。超过八帧的调用抛出异常，避免静默截断。另有[长时谱递推](LONG.md)，两种状态不互换。

**数值约定。** 初始化时传入 `dtype=torch.float64` 可保留双精度表。默认使用 FP32，先生成单精度后再转双精度无法挽回丢失位数。`state_dict()` 保存权重、校正和合约参数。大表按代码重新生成，跨环境复现需固定本目录版本。按 `learn_contract=False` 构造可以冻结合约。将模型与输入一起移到目标设备，使用匹配的 FP32 或 FP64。无有限值保护的任意外部状态不在数学假设之内。

**小幅输入。** 对弱驱动下的舍入误差敏感时，可用[差量递推](PRECISION.md)。它与现有模型共享权重，使用默认因果校正、FP32 和完整窗口。需要分块或中间字段时保留本页的接口。

## 两种实现的核对

[保存的复测](flow_cpu.json)覆盖 9 个合约，每份取 52×35 个节点与静息点，三个场单独对照从原始合约重定价的结果。存活量、股权和损失的最大误差分别低于 $3.34\times10^{-16}$、$1.04\times10^{-14}$、$2.45\times10^{-15}$。对双精度边界、两个独立通道和首达量同时进行驱动与合约坐标的有限差分核对。

随机三层模型分别整窗和按 1、2、2、3 帧续算。最初的 FP32 矩阵分块使输出分数相差约 .00013。改成逐帧相同形状的仿射变换和固定顺序的因果求和后，分数一致。直接以样条权重乘绝对表值时，分块梯度最大相对差约 .00167。利用权重和为一，将每轴内插改成中心值加左右相邻差，复测最大相对差为 $6.30\times10^{-6}$。FP64 为 $1.74\times10^{-14}$。另检查后四帧扰动不改变前四帧，保存再加载后分数一致，非法长度、不同步状态和错误合约形状均被拒绝。

与独立的融合 CPU 核共享两层权重及非零合约，比较网络输入、合约、每层仿射权重和分类器的向量雅可比乘积。FP64 最大分数差 $2.19\times10^{-13}$、最大相对梯度差 $1.81\times10^{-12}$。FP32 分别为 .000168 和 .000994 以内。两条实现的求和顺序不同。T4 上的吞吐数据来自[融合实现](CONTRACT_T4.md)，本接口优先提供逐通道可见性，尚无同等吞吐测量。

```bash
python check_flow.py
python check_flow.py --native
```

第二条需要 C++17 工具链，临时构建对照内核。
