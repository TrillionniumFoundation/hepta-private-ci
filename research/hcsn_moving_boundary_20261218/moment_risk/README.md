# q≥0 停止时刻矩风险通道

本目录单独实现 `P = F_flux + (A/C_q) L_q`，其中
`L_q = E[psi_q(tau) 1(tau <= T)]`、`psi_0(t)=t`。
它不修改已冻结的 `smooth_risk.py`，也不沿用旧 q>0 资格作为 q=0 的证据。
理论见 [THEORY_ZH.md](THEORY_ZH.md)，冻结科学输入和判据见
[protocol_v1.json](protocol_v1.json)。正式结果发布前，不把静态检查视为数值资格。

## API

从研究根目录导入：

```python
from moment_risk.numpy_channel import MomentRiskChannel

channel = MomentRiskChannel(
    [0, 0.25, 0.5, 0.75, 1],
    [0.1, 0.13, 0.15, 0.11, 0.1],
    drift=0.02,
    sigma=0.3,
    discount=0,
    nodes=192,
    time_nodes=32,
)
result = channel.evaluate(0.18)  # 初始 margin，已扣 b(0)
```

NumPy 构造时复制并绑定完整路径、漂移和扩散参数，预计算归一化。
段缓存数组只读，重复更换 margin 可以复用这些计算。

```python
import torch
from moment_risk.torch_channel import TorchMomentRiskChannel

module = TorchMomentRiskChannel([0, 0.25, 0.5, 0.75, 1], discount=0)
boundary = torch.tensor(
    [0.1, 0.13, 0.15, 0.11, 0.1], dtype=torch.float64, requires_grad=True
)
initial = torch.tensor(0.28, dtype=torch.float64, requires_grad=True)
drift = torch.tensor(0.02, dtype=torch.float64, requires_grad=True)
sigma = torch.tensor(0.3, dtype=torch.float64, requires_grad=True)
result = module.evaluate(boundary, initial, drift, sigma)
derivatives = torch.autograd.grad(result.value, (boundary, initial, drift, sigma))
```

Torch 输入使用绝对初始位置；所有物理 Tensor 必须为 CPU FP64。
边界最后一维对应节点，其余维度与 initial/drift/sigma 广播。
固定时间、q、求积节点和数值门槛不能训练。完整 `A/C_q` 链参与反传。

| 结果字段 | 含义 |
| --- | --- |
| `value` | 原始有限求积 P，不裁剪 |
| `first_hit_probability` | 原累计首达通量 `F_flux` |
| `survival_probability` | 末端存活概率 S |
| `stopping_moment` | L_q，按日历时间累加 |
| `normalization.survival_slope` | A，正入口传播得到 |
| `normalization.moment_slope` | C_q，正入口奖励得到 |
| `normalization.contact_residual` | 有限网格右导数预测 r0 |
| `normalization.entry_signed_mass_jumps` | 每折点投影前质量减去网格质量 |
| `unallocated_mass` | `1-F_flux-S`，保留符号 |
| `local_diagnostics` | 实际修正比例、条件数、Qflat/Mflat 等 |

停止条件 `initial <= b0` 下，P=F=1，L=S=0，Torch 这些值的物理梯度为零。
NumPy 的归一化在构造时已计算，停止结果保留 `evaluated=True` 和真实 A/C；
Torch 跳过停止行未来计算，归一化为 `evaluated=False` 的零哨兵。
两种语义均显式记录，零哨兵不作为真实归一化数值比较。

## 数值范围与接触限定

局部 M 使用解析平直矩加固定时间求积修正，保留局部真实二阶接触项。
这避免 `F-G` 除以 q，也避免 q→0 时的 `1-k` 相消。
修正项非正，代码分别报告其实际比例 α 与 `(1+α)/(1-α)`；
不能把实现中的每个求和都描述成正积分。

默认每个被计算的源点均检查
`(a²/(2σ²)+q)h <= 2`、`|a*x/σ²| <= 32`、`α <= 0.9`，
并要求 Mflat、M、A、C 为正且有限、`C/(T*A) >= 1e-8`。
空间门检查入口投影质量和 F/S 质量；局部/全局停止矩均检查上界。
不满足时明确拒绝；远尾 Mflat 下溢不会静默返回零。
这些有限数值门不构成整个实参数域的统一误差保证。

`F_flux` 未替换为 `1-S`。有限空间质量亏损可使 r0 非零，
所以停止分支的零梯度与局部解析二阶项不能证明整个离散算子精确 C1。
协议同时保留原始接触商、含 r0/x 的预测与消去已知线性残差后的诊断商；
校正仅用于诊断，不改变 P。

## 固定配置和检查点

每次公开 evaluate/normalization 校验全部固定 buffers 为 CPU FP64、
不可训练且与权威 `MomentProfile` 相同。
`extra_state` 绑定 q、时间、节点、截断和门槛。
直接载入与嵌入父模块后的递归载入都允许相同配置；
不同配置或损坏 buffer 在本子模块复制前拒绝。
这不承诺整个父模块跨其他子模块的事务性回滚。
如需改变 q/时间/profile，应按新配置重新构造模块。

## 冻结资格与证据

完整冻结清单为 `frozen_sources_v1.json`。发布后只运行一次：

```bash
python -B moment_risk/qualify.py \
  --source-commit PUBLISHED_40_CHARACTER_COMMIT \
  --output-dir moment_risk/results/qualification_v1
```

启动器先原子创建新目录；已有目录或文件直接拒绝。
212 个阶段包括 6 个单位契约检查组成的单阶段、36 个独立仿射参考、
20 个路径/q 组合的 2×2 前向精化、272 个坐标/1360 个组件有限差分、
粗细两级右接触诊断，以及批量、停止、配置、数值域和故障注入检查。
每阶段原始结果、失败、partial 索引、控制台、前后源哈希和退出收据均保留。
100/140 位参考由独立 mpmath 闭式计算，不调用 FP64 生产核。
运行时间仅作过程收据；本面板不产生速度或完整网络训练优势结论。
