# 整条路径概率下限的固定输出头凸求解器

工程稿实现：在固定隐藏特征 H、父 logits Z、保持特征 P、SPD 能量度量 Q 和包含全部目标的真可写子集 S 下，求满足整条目标路径概率至少 0.95 的最小能量输出头更新。

与指定每个位置全部可写相对赔率相比，这里只添加一条完整路径 CE 总和约束。冻结词表通过 logsumexp 精确合并；归一化概率仍随更新变化。白化、保护零空间和目标行空间把变量约化到 rank(H C^{-T}N)×|S|。内解仍联合优化所有可写列，并使用有界 L-BFGS-B 解析梯度迭代；外层对一个非负乘子倍增及二分。

## 文件与状态

- `path_probability_floor.py`：数组接口、约化、稳定 CE、解析梯度、有界求解与原坐标终检。
- `THEORY_ZH.md`：约化等价、强凸下界、对偶搜索、greedy 条件推论及 exact-q 能量关系。
- `PROTOCOL.json`：固定 rho、搜索上限、数值门槛、计数含义和拒绝语义。
- `test_path_probability_floor.py`：纯合成检查，包含两个从零初始化的独立原坐标 SLSQP 参考。
- `SYNTHETIC_CHECKS.json` 与 `SYNTHETIC_TEST_OUTPUT.txt`：检查结果及对应源码摘要。

目录未创建 `SOURCE_FREEZE.json`。它等待 root 独立审阅与冻结；尚未读取任何真实候选、checkpoint、缓存隐藏特征或模型数据，也没有实际案例、模型前向或远程 owner 作业。

## 接口

```python
from path_probability_floor import solve_probability_floor

update, result = solve_probability_floor(
    hidden=H, logits=Z, targets=targets, writable=S,
    protection=P, metric=Q, rho=0.95,
)
```

返回的 `update` 形状为 d×|S|。只有通过最终原坐标门槛才返回数组，否则为 `None` 并附拒绝记录。输入不满足形状、有限性、token、SPD 或选项要求时抛出 `ValueError`。接口保留一般 rho∈(0,1) 参数；本工程协议与全部合成求解固定为 0.95，任何真实实验仍需单独注册。

`result` 保存完整内解 trace、乘子、普通 F64 下界诊断、完整词表 CE、PU、能量恒等误差、切空间 stationarity、相对 gap 和计数。SciPy 的 success 标志单独保留，不替代数值门槛。硬函数评估上限会在真实 CE/梯度计算前阻止多余评估，同时保留被拒绝的请求数。

默认最多 101 次内解、404,000 次 L-BFGS-B 目标与解析梯度评估；另计每次内解后的一次下界诊断，以及初始、最终完整词表评估。每一次迭代仍有真实矩阵运算成本，未测量低层 BLAS FLOPs。测试命令为：

```bash
python -B -m unittest -v test_path_probability_floor
```

## 结论的范围

在精确算术和相同 H/P/S/Z/Q 下，最优能量不超过任何满足相同路径下限的 exact-q 可行候选。当前只验证合成算例，没有提前比较真实 exact-q 结果。

精确路径概率≥0.95 意味着每个目标的条件概率≥0.95>0.5。在确定性冻结 backbone、正确目标前缀特征和仅改 untied head 的前提下，这可归纳推出目标 greedy 路径；EOS 必须包含在要求停止的目标里。F64 数组检查不替代 F32 字值安装、完整模型前向、实际生成和保持验证。

数值下界只是 ordinary-F64 diagnostic。搜索拒绝并不判定一般不可行；数值零秩状态也明确局限于注册的数值空间。该方法不是新一般算法，不恢复未知全模型历史权重，也不构成全网络训练反向传播的替代。
