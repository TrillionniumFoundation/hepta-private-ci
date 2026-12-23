# raw8 的局部尺度不可辨识方向

本注记是对已绑定原 `joint_kernel.py`、`joint_model.py` 的纯解析推导，0 参数扫描、0 Jacobian 数值计算、0 新模型。它不加入本轮 12 表区间验证的科学门，不改变那一协议。

## 1. 当前实际边界是否可学习

原 `Policy.__init__` 的 renewal 分支调用 `DifferentiableRenewalCell(raw=nominal_raw(fit), n_grid=n_grid)`，没有传 `learn_boundary`。该类的默认值为 True。`physical()` 在 True 分支把 `boundary_raw=None` 传给 `physical_from_raw`，后者因此使用当前 `self.raw[0]`。完整训练源没有修改这个开关。

所以实际训练及导出使用学习后的 raw0。`fixed_boundary_raw` buffer 初始化于最初的 nominal raw0；它通常与训练后 raw0 不同，不能凭名称声称二者相同，但 True 分支不读取该 buffer。实际 cce6 的物理核已与该原训练模型逐字绑定。

## 2. 有限 CTMC 的七个有效组合

31 个 active 格点的格距为 dx=b/16。对 drive d 的漂移为 bias+gain*d。故内部跳率可写成

\[
r_\pm(d)=128(\sigma/b)^2\ \pm\ 8\{bias/b+(gain/b)d\}.
\]

归一化 grid 和 bin edges 是固定的。reset 高斯区间的标准化端点只依赖 reset_minus/b、reset_plus/b、sd/b；恢复行还依赖 gamma。因此，全部三个理想实数 generator 只依赖

\[
(\sigma/b,\ gain/b,\ bias/b,\ reset_-/b,\ reset_+/b,\ sd/b,\gamma).
\]

对任意 c>0，同时将 b、sigma、gain、bias、reset_minus、reset_plus、sd 乘 c，而 gamma 不变，三个 Q 完全不变。所有时间的矩阵指数及完整多次 reset 过程也不变。

这给出“至多七个局部独立物理组合”，不证明这七个组合在实际数据上都可辨识。额外对称、有限观测或有限公共调度仍可能减少有效秩。

## 3. 该尺度轨道可在原 raw 参数化内实现

设各常量为原源码实际 binary64 常量的精确实数解释。用 a_b=.8、c_b=.4、a_sigma=.35、c_sigma=.45、c_gain=.9、c_bias=.2 记原映射。对严格内部点，在 c=1 附近定义

\[
\begin{aligned}
raw'_0&=\operatorname{logit}((cb-a_b)/c_b),\\
raw'_1&=\operatorname{logit}((c\sigma-a_\sigma)/c_\sigma),\\
raw'_2&=\operatorname{atanh}(c\,gain/c_{gain}),\\
raw'_3&=\operatorname{atanh}(c\,bias/c_{bias}).
\end{aligned}
\]

保持 raw4、raw5、raw6、raw7 不变。因为 reset±=.6*b*tanh(raw4/5)，sd=b*(.06+.06*sigmoid(raw7))，改变 b 会自动按 c 缩放两个 reset 均值及 sd，而 gamma 保持原值。只要上述 logit/atanh 自变量仍在各自开定义域且原 physical 验证范围保持，就得到同一个 Q 的非平凡局部轨道。严格内部条件下存在包含 c=1 的开区间；这里不声称可以任意放大 c。

令 c=exp(s)，在 s=0 对该轨道求导，原 raw0..3 的一个零效应切向量为

\[
\left(
\frac{b}{c_b\,s_0(1-s_0)},
\frac{\sigma}{c_\sigma\,s_1(1-s_1)},
\frac{gain}{c_{gain}(1-t_2^2)},
\frac{bias}{c_{bias}(1-t_3^2)},0,0,0,0
\right),
\]

其中 s_i=sigmoid(raw_i)，t_i=tanh(raw_i)。分母在严格内部点为正；gain 或 bias 为零时相应切向分量可以为零。理想 generator 对该方向的方向导数为零，不需要为了发现它再训练网络。

## 4. 它对实际模型意味着什么

当前研究模型的 prior、观测 sign、threshold bank 和公共状态使用归一化坐标。Policy 的物理演化通过 Q/tables 进入 33 维质量，再得到 9 维预测 bank；原 network 不直接接收这八个 raw 数字。因此，在理想实数语义、固定其余模型参数及相同输入下，该轨道不改变 X85 的动态部分、H49、输出或固定策略的价值。尺度不会改变 sign 标签，归一化阈值也随定义保持相同。

该结论没有把所有系统都变成尺度无关：固定绝对价格 strike、绝对坐标 payoff、未同时缩放的物理输入、任意另一任务或一般 NDU 递归都可能破坏它。训练若包含 raw 参数本身的 weight decay 或其他正则项，正则项也未必沿轨道不变。

F64 中的 raw 序列化、非线性算子和 generator 构造会产生舍入差异。这里没有证明浮点 Jacobian 严格零、没有构造一对逐字相同的 F64 table，也没有把小舍入差异引起的动作变化当成物理能力提升。若将来编辑 core，仍应对具体存储字执行独立的全部 gate。

## 5. 对 Weight-Space Programming 的有限建议

Agent 在诊断或规划 raw 物理核编辑时，可以先明确使用七个有效组合或固定一个局部尺度约定，避免把沿不可辨识方向移动参数当成修复。由该定理不能推断当前 NDU 负收益主要由尺度方向造成；目前没有这样的因果实验。现行 Q147 研究保持完整 core 不变，本注记不授权 core 编辑、不增加候选、也不调整正在审查的 12 表方法。
