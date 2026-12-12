# HX v4 独立只读复核：高精度几何与价格梯度的一致性

2026-12-09（America/New_York）。复核源码、固定protocol、conditioning推导、资格程序与已保存138案例结果。没有修改冻结源、另选case、重跑candidate或放宽门。

## 审阅结论

v4 对已明确暴露的 fixed-V 超近边界病态提供了正确的数值修复：高精度计算 b 与全部九个 b_θ，在高精度中构造 margin 和其 tangent，然后把一致的 b/b_θ 同步提供给原平滑价格程序。原84个输入不变，新增54个预声明压力点，138个案例均通过各自固定门；这支持所测范围内的修复，不能扩大成任意参数域或所有机器精度下的保证。

## 1. 关键依赖链逐项核对

`high_precision_boundary` 的cache key包含全部九个按固定顺序组成的binary64参数，入口先验证有限域。参数变化会改变key，未发现只按maturity等少数字段错误复用。64/96位分别在独立mpmath context中运行同一forward-dual边界求值，梯度由单位方向传播；实现没有finite difference或mpmath.diff求导。near-zero J使用可去极限moment展开并传播该展开的dual值；其余分支直接微分CDF闭式组合。

fixed-V入口执行顺序正确：

1. 把实际V的binary64值精确转入96位context；
2. 使用尚未round的高精度b计算 `log1p((V−b)/b)`；
3. 同样在高精度计算九个 `−b_θ/b` 与输入导数 `1/V`；
4. 最后才将x及其tangent转换为F64，并进入原v3局部GL/closed/blend图。

返回的F64边界只用于显示与价格系数，不用于重构极小margin。因而没有重新引入v3最主要的精度损失。

v4构造PriceProgram后覆盖 `program.boundary`（value和九梯度），并重新计算 `program.recovery`。这一步不可省略，实际源码已经完成。`cash`每次动态读取新boundary/recovery；`closed`也读取新boundary以及新的recovery−amortized系数。width、roots、cutoff、coupon、face、terminal、fixed_cash和overhead均不依赖b，保留其原F64计算不会遗留一个旧边界依赖项。所有九参数名称与v3 Dual维度一致；边界最后的输入方向为0，x最后方向为1/V。

显式x入口继续直接调用冻结v3。它与fixed-V在API中明确区分，未把fixed-V的导数偷换为fixed-x导数。fixed-V始终走HP几何，不存在按margin阈值切换两种坐标计算而形成的新拼接。负margin使用原stopping extension，真实负continuation没有被clip。

## 2. 条件数推导正确

smooth-fit局部解满足 `E=A x²+O(x³)`，其中 `A=−f0/σ²`。固定V、边界扰动Δb时，`Δx≈−Δb/b`；价格相对误差的主项是 `2Δx/x+ΔA/A`。因此超近边界的放大率约为2/|x|，不能靠把closed公式自身算得稍准就解决。

参数梯度在非退化A、κ_j=b_j/b下满足 `g_j≈−2Aκ_j x`，其相对误差同时依赖A、κ_j和x。故只提高b而不同时携带b_j及−b_j/b无法修复训练导数。v4对三者一致处理符合该推导。文档也明确在A或g_j为零时不能继续套相对一阶式；最坏v3点的Δx/x并不很小，应以平方比解释约92%的价格误差，而非强行用一次线性近似。

## 3. 保存结果与身份复核

五个v4源、五个冻结v3源与原v3结果的SHA都与v4结果记录匹配。138个固定case由66个原main、56个正margin stress、16个stop-side组成，共1242个参数比较。原84case逐个作为对照保留，新增nearest-binary64-boundary的左右相邻输入也保留正确停止侧。

| 已保存指标 | 数值 |
|---|---:|
| 主case最大normalized价格误差 | 9.35156424875774e−12 |
| 主case最大normalized参数误差 | 1.6982787602715836e−9 |
| 全部positive stress最大价格相对误差 | 5.139544451062446e−14 |
| 全部positive stress最大参数相对误差 | 1.2242531401967608e−12 |
| 全部positive stress最大输入导数相对误差 | 5.1188770446948345e−14 |
| 原18压力点v3价格最大相对误差 | 0.9236317967836958 |
| 原18压力点v4价格最大相对误差 | 3.798636208865451e−15 |
| 原18压力点v3参数最大相对误差 | 0.38695053869438223 |
| 原18压力点v4参数最大相对误差 | 4.014210951635177e−15 |

17个真实负continuation均保留正确符号。16个停止侧case为精确零并与80位oracle侧别一致。不能把138/138概括成所有case均使用相同的相对门：原66main沿用normalized绝对门，positive stress采用新1e−8相对门，stop侧采用零值/侧别检查。

边界及九梯度对80位独立原公式的最大normalized差约4.204e−80；很多方向记录为0。这表示在该oracle计算精度内一致，并非已经证明真实数学误差小于4.204e−80。64/96位自洽检查同样不是interval enclosure，两个精度层共同的系统误差仍需独立oracle与数学分析识别。

## 4. 成本与实现范围

三轮warm-cache的完整84-query混合输入包：v3 wall中位数0.078667864秒，v4为0.103172832秒，约增加31.15%。该包同时包含显式x与fixed-V，不能把这个百分比当作每个fixed-V查询、每个神经元或训练迭代的通用成本。

18个cold-boundary样本的中位数约6.56976ms，范围约5.64208–61.64414ms；所有原始样本都已保留，不能只引用最小值。真实训练每次改变金融参数通常使cache miss，因此必须另测批量更新下的完整成本。当前依赖mpmath及scalar Python，未形成GPU kernel或大模型吞吐证据。

固定V的非零margin小于1e−30被明确拒绝；这与qualification中新增的显式x=1e−24不是同一输入限制。六个参数配置不覆盖所有极端r/δ/σ/m或所有J求值分支。该修复闭合的是原已观察fixed-V贴边坐标/梯度精度缺口，不是金融最优停止可容许性、生成元组合一致性或全网学习问题。
