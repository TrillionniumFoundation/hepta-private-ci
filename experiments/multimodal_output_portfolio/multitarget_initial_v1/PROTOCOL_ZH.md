# 单次多目标初态资格协议 v1（SOURCE_ONLY）

## 1. 输入与问题身份

输入完全由 `multitarget_control/config.py` 冻结，禁止读取训练数据、自然媒体、私有标签或历史结果来调整本轮配置。数学依据固定为研究分支 `29cba69964ba6dbbd8fc74ae1565c3d7748d966b` 的 `MULTITARGET_WATERFILL_ZH.md`、`ENCODER_INITIAL_STATE_ZH.md` 及两份 peer。原文的 SHA 和读取来源在 `SOURCE_PARENTS.json`；本地复制时意外增加的末尾 LF 已按原 SHA 机械去除，变更记在 `PROOF_COPY_RESTORATION.json`，已发表原件从未改动。

完整策略是 `q=[x,y_1,y_2,y_3,y_4]`，每行四个非负实数，四条路径分别满足 `sum(x)+sum(y_j)<=1`。这个路径约束没有把互斥 late 行当作同时花费的资源。公开初态 `z` 不出现在这些预算式中。

机器 Profile 声明 `1<=L_i<=4`、`0<alpha_i*L_i<log(2)`、`0<=z_i<=L_i-1`、目标 `[0,1]`、价格 `[0,8]`、八个正整数权重及总数不超过 `2^24`、`0<dt<=2`、`discount>utility_curvature>=0`、风险权重非负且完整单调门有正余量。四个固定主 profile 的概率分母均为 16。代码检查有限 F64 数；该检查不认证真实公开历史、物理条件 law 或全部极端 F64 参数。

law、价格、时钟、目标和状态域均固定，不随控制改变。初态可以在独立接线中来自 encoder，但本入口没有 encoder；如果 law/fee/clock/target 另依赖 z、控制或可学习参数，本次梯度不包含那条路径，不能沿用当前 envelope 或 waterfill 结论。

## 2. 主计算与独立性

候选使用可分边际的稳定闭式阈值，每行在固定上端内最多二分 48 次。选择实际浮点服务量的精确 dyadic 和不超过剩余额度的上端；这给保存 F64 控制字的预算身份，不给超越函数的区间误差证书。需求评估不用较窄的 `1-x_i` 剪裁，阈值域始终是绝对 `[0,L_i]`。

outer AFW 在五顶点 early simplex 上比较 FW 与 away 一阶增益，最多 256 outer，每条线最多 40 次二分加两次端点/选点求值。原 mass closure、drop endpoint 和固定 128 epsilon 舍入帽保留。允许 `IterationLimit`、`NumericalFailure`、截止或输出帽失败；不得把固定次数当作收敛定理。

独立参考不调用候选的 waterfill、AFW、曲线求值、隐式 root 或解析梯度。它使用 NumPy 完整 20 维模型、完整八事件的两两方差式、独立 Brent H 逆、Brent 单坐标阈值、629 顶点枚举和 SciPy SLSQP。宽 H 括区从 0 到具有解析符号余量的 far 端；近零 logcosh 使用 H5 已修式。root/SLSQP/vertex 函数原字继承，只有完整模型与阈值输入推广。

候选和参考可共享同一个已验证 Profile 数据对象；这不是共享其数值求解。独立参考的 NumPy 表达式及 pairwise risk 公式与候选 `math.fsum` 路径不同。有限差分再检查同一参考的值函数，不能以复制候选 Hessian 作为唯一交叉依据。

## 3. 全部预声明菜单

| 名称 | 固定内容 | 新入口数 |
|---|---|---:|
| `M0_asymmetric_initial` | 非对称 z、alpha、price、D/L 目标与非均匀 law | 1 solve、2 SLSQP |
| `M1_four_targets_binding` | 四个 late 目标同时非零，价格为零，绑定分配 | 1 solve、2 SLSQP |
| `M2_overshoot_stop` | z 正而全部目标为零；应保留负初态梯度、全 STOP | 1 solve、2 SLSQP |
| `M3_distinct_D_L` | 不同 D/L 向量，包含零分量与非零初态 | 1 solve、2 SLSQP |
| `initial_coordinate_0..3` | M0 的每坐标 z±2^-10；固定控制与优化值差分 | 每项 2 solve |
| `water_binding` | M1、x=0，各行绑定且存在非对角服务 | 1 reduced |
| `water_carry_zero` | M1、x=(1/4)^4；四个负向可行单侧差分 | 5 reduced |
| `water_unbound_positive` | 目标为固定 h(z+1/16)，费用零；每坐标服务 1/16 | 1 reduced |
| `absolute_threshold_boundaries` | 4 个事先声明的标量端点/内部例 | 0 solve、4 阈值比较 |

每个主 profile 还包括 16 阈值比较、一个固定完整可行内点的 20 坐标中央差分、完整梯度/初态偏导、最终完整支撑残差检查。所有固定 targets、starts 和步长完整保存，不根据本轮实际输出改选。

主/扰动 candidate 的每次调用记录 monotonic wall 与工作计数；SLSQP 逐次记录 wall。它们只用于解释本次执行，不是接受门或跨硬件基准。

## 4. 冻结接受门

candidate 最终必须满足精确 dyadic 与普通 F64 可行、完整 Gamma 在 `[-1e-12,1e-8]`、完整/代理残差接合误差不超过 `5e-11`、每行加权残差在 `[-1e-12,5e-11]`、非正层值不超过 `1e-12`。这些是 F64 观察门，允许失败。

独立值误差 `3e-12`、完整梯度和普通 20 维 FD `4e-8`、阈值/支撑 `3e-11`；20 维 FD 步长 `2e-6`。初态 ±`2^-10` 的固定控制及优化 envelope FD 容差均 `3e-4`；零 carry 单侧步长 `1e-6`、导数差 `3e-5`。较大初态步长包含截断误差，不是全域 Lipschitz 的实测替代。

每次 SLSQP 原预算为 384 次不同目标调用、100 iterations、`ftol=1e-13`。须成功返回、全部可行余量至少 `-3e-10`、独立完整 Gamma 在 `[-3e-10,8e-6]`，与候选值差不超过 `3e-8`。这两个固定 starts 不能证明任意黑箱全局收敛；本模型的实数凹性与机器 observed 门分别陈述。

比较失败记录 first_error 但可继续其余固定菜单；数值异常/截止、I/O 保存失败或源身份失败会中断后续科学入口。失败不重采样、不换 start、不增帽，不把独立参考失败当候选通过。case 的 complete 与 passed 分开：完成全部观察不等于全部门通过。

## 5. 生命周期、证据与资源

11 个运行源和 source freeze 以单链接、非符号链接、完整 hash 与 dev/ino/size/mtime/ctime/mode/uid/gid/nlink 前后绑定。所有输出在不存在的新目录 create-only 创建；失败保留已完成 prefix、当前未完成 query、candidate 摘要计数、主异常及 cleanup。完整短写、fsync、close 均计入实际写量；保存失败不能继续下个 profile。

成功正常有 29 个固定 JSON，文件各不超过 16 MiB、总实际写量不超过 96 MiB，另留 1 MiB 最终记录空间。资源帽是真实停止条件，并不保证保存理论上限的全部巨大 trace 能装入该空间。若前缀不能持久保存，外层必须保留原错误/双流，不能伪造完整 RESULT。

`main()` 科学观察帽 480 秒，主模块之前的导入属于未来外层总帽。建议一次 ROG `/usr/bin/python3.14 -I -B`、NumPy 2.3.5/SciPy 1.16.3、CPU100%、内存2GiB、H600；不安装或获取远端数据。未来 owner 须把单次 fresh child、源前后检查、归档/双流纳入 600 秒，不把观察截止当作可提前退出遗留 child 的许可。当前仅冻结源与计划，尚未构造或派发这个新 H。

运行结束后按固定 29 名 allowlist 归档已出现的全部正常/失败文件，并明确缺项；不得只选择通过项。最终权重不在本问题中：本轮只计算控制和初态偏导，模型训练、encoder/decoder 前向反向次数均为零。
