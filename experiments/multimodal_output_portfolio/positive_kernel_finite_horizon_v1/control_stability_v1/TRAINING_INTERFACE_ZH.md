# 与当前实现的接线及建议

## 实际接口映射

| 当前接口 | 实际输入/返回含义 | 本片可用的数学条件 | 当前未获得的条件 |
| --- | --- | --- | --- |
| `visible_modal_critic.forward` | 22可见特征映射为5个预测值；显式 `uniform_error_proved=False` | 可在固定状态分析其 logits 路径 | 预测值不是事后真实 action Q；没有全域值/导数误差证书 |
| `visible_modal_critic.soft_policy` | 固定允许动作，`0<a<=4`，由预测值生成 policy/log-policy | eta=4下，只有预测值恰为同一真实Q时才可用共享Q的凸组合导数 | 不能由 `a<=4` 单独推导整条真实状态/预测/硬评分链单调 |
| `modal_finite_objective.evaluate_row` | 真正硬 gross、终端费、4个C0形成5个真实 action Q，再用原policy logs做CE | 策略固定时真实Q的CE单调1-Lipschitz | 普通F64 log-policy不自动是精确归一实数law；hard评分没有普通全梯度 |
| `strict_pullback.ce_pullback` | values bars 为 tilted，normalized logs bars 为(prior-tilted)/4；raw为-tilted/4 | 固定支持、实数表达式的解析VJP | 不认证整图IEEE导数 |
| `logsoftmax_pullback`/`finite_graph.pullback` | log-policy链加回 logits；共享输入按所有来源相加 | 一般完整双路径公式、P06/P07有限实例 | 不能用固定策略 child bars替代这一步 |
| `modal_native_adapter` | 同law二原子统计量来自fresh native；宿主求负风险cubic并把current fee置于inverse外 | 独立全盒门后child导数非负且和<=20/21 | native covariance未强制为1；仅看mean/z或几条保存值不能认证共同盒 |
| `coefficients_from_features` | 8特征经冻结映射生成rho/kappa/A | 固定映射的状态链是原目标的一部分 | 改映射权重属于偏好模型更新，不是仅改控制器 |

上述 old profile 的 coefficients 范围是源码的 binary64 `[.05,.125]`、`[.02,.0625]`、`[.10,.25]`。本片使用 `rho>=1/20` 的明确实数下界，不把十进制源码显示或F64 residual冒称完整数学/机器锁。

## 费用必须停留在原位置

| 成本 | 实际位置 | 梯度/扰动范围 |
| --- | --- | --- |
| terminal | 硬gross形成C0 child之前 | 经各条child路径回传，不能直接只减一个根fee |
| current | 当前C0 inverse之后 | 对该net值的局部bar为-1；不再乘1/D |
| dynamic_root | paid action的C0 net之后 | 进入相应action/context权重，不经过本次inverse |
| critic | 当前root action CE之后 | 该节点直接bar为-1；上层仍需链式传播 |
| context | 固定参考law做CE | 没有额外context gamma或政策优化假设 |

共同常数费用可按CE平移恒等式移到该CE外；这不允许移动到C0 inverse内，也不允许抹掉下层不同分支费用。整数资源门、支持变化及离散missing不在这里被连续化。

## 三个可执行研究选择

1. **维持现有utility，训练控制。** 冻结utility映射、eta、定价与支持合同；留存真实Q与Qhat两路全部返回，完整相加。仍用新的硬输出和原评分验收，不能把policy surrogate上涨写成hard质量提升。这最接近现有实现，不需修改目标。
2. **固定策略评价和外层改进分离。** 内层的pi_theta(s)在固定状态不随未知continuation V变，才能调用固定策略收缩。外层更新theta后重新评价。原psi状态依赖不detach。内层误差可用本片有限时域递推；外层梯度准确性和优化收敛另需证据。
3. **显式新控制目标。** 真共享Q可限制a<=eta或验证有限盒门；想研究KL-CE最优策略则先声明新prior/tau/预算，采用真正求解器与gap证书。其KKT不是旧softmax调用，不能把旧源重命名为新优化器。偏好系数学习另立校准层和新utility版本。

有限动作硬max在固定支持上单调且保持统一Lipschitz常数；tie处仅有活动分支的方向导数/广义梯度，不存在自动的唯一光滑梯度。hard codec的离散输出也不因使用soft策略而获得导数。原 `deployment_sampler_implemented=False` 保持其含义，本片没有实现在线采样或Merton求解。

## 小代码接口

`source/control_certificates.py` 只依赖标准库Fraction。输入必须为exact Fraction和有界tuple，动作<=32、时域<=128、每个有理数<=4096bits。没有文件、网络、model、native、exp/log或求根入口。

- `ce_partials`：给定有来源的prior/tilted，返回两个独立链的代数partials。
- `coupled_partials`：限定同一真实Q、固定bias，返回合并bar及局部L1范数。
- `temperature_certificate`：`a<=eta`全域门或`a*R<=1`有理充分门；失败只表示未证。
- `general_logit_lipschitz`：接调用方给出的统一Jacobian范数，不替调用方证明它。
- `finite_horizon_bound`：接显式epsilon/L/终端误差，保留 `physical_uniform_premises_verified=False`。
- `c0_coefficient_partials`、`coefficient_change_bound`：固定原根/风险与共同域的代数接口，不求解或猜这些输入。
- `kl_stationarity_targets`：只输出驻点必需的相对log-density差，不算log、不宣称给定pi已最优。
- `kl_curvature`：由精确风险指数词、概率和切向核曲率代数，区分局部阈值和全域充分阈值。

它是未来资格的小参考实现，尚未导入/执行。参数/概率的来源标志始终为false，防止把代数计算当成真实模型准入。未来若要接实际F64词，应另给其与实数表达式的归一和数值误差桥；本片没有把未知allowance填0。

## 下一固定资格范围

`source/proposed_cases.py` 固定8个语义组、12个代数请求及4个预期拒绝请求。部分Q以log2/log4表示，但待测接口只接由解析恒等式得到的有理pi/w/s，不运行任何新exp/log。KL三点例核的是驻点条件矛盾；不是运行一个优化器。该案例清单没有once runner，也没有本轮执行许可；未来root如决定运行，需先冻结完整请求/返回记录器、实际环境和一次资源合同，再计算其真实调用数（若调用两个case factory，必须另外计账），不能把本片AST计为资格通过。
