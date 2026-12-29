# Population sensitivity 最小实现合同

## 1. 已存在的原生接口直接复用

| 层 | 现有类型/函数 | 本片要求 |
|---|---|---|
| 条件原子 | ConditionalMomentSampleV1；FiniteConditionalLawAtomV1 | 相同 conditioning_digest、duration_micros、有序真实质量、increment、utility；不把非等权支持当 iid 均值 |
| 求矩 | estimate_finite_conditional_law_moments_v1 | population C/B；旧原字补丁不变；数值 scaling 不改变理想概率合同 |
| 数值域 | AdmittedCovarianceProfileV1 | 既有维数、finite、样本界、条件数、increment eigenvalue、residual 门保留 |
| 回归 | solve_backward_regression | primal Z；Rate 存 C/h，但 B 在 increment 单位，RHS=B/h |
| 坐标/精度 | convert_z_to_original_q24 | 先明确 original/whitened 坐标，再原 Q24 round；不是连续训练导数 |
| 部署与运行 | 现有 RunStart、admission、artifact consumer | 本片不加字段、不注册新 consumer、不启用任何 production authority |

当前这些类型没有提供 p/x/y 对参数的 tangent，也没有证明来源条件化正确。不能根据一张原子表或一个 digest 自动推断 dp、dx、dy。

条件 law 概率 p_i 与输出资源配置 π_out/α 不同。FiniteConditionalLawAtomV1.weight 只代表事件质量，不能被当成四模态工作量；资源控制通过真实 p_i(π_out)、x_i(π_out)、y_i(π_out)、费用和时长的 Jacobian 回传。actor 的 π_route 另列。

## 2. 后续原生增量应限制在纯数值层

建议的研究函数语义，而非本片已实现 Rust API：

- finite_law_moments_jvp(atoms, atom_directions, admitted_profile)：返回 dot μ、dot ν、dot C、dot B，并绑定同一个 primal law/顺序/单位。每原子方向包含 raw_weight、increment、utility 的导数；实数时钟方向独立列出，不能把 integer duration_micros 当连续变量。
- regression_jvp(primal_moments, primal_Z, moment_direction)：解 dot Z C=dot B−Z dot C。Rate 先按同一 h 恢复 increment 语义，或同时对 C/h 与 B/h 求导。
- regression_vjp(primal_moments, primal_Z, bar_Z, bar_mean_increment, bar_mean_utility)：解 D C=bar_Z，bar_C=−sym(Z^T D)，再回传原子质量、增量、utility。

现有 Cholesky factor_solve 是内部函数。若复用 factor，需在原数值模块内受控提取/共享分解；不把梯度 RHS 填入伪造的 ConditionalMomentsV1 然后声称它来自新的物理 law。本片只给独立 Fraction reference，不改现有生产模块。

导数准入至少要求：primal 已通过、参数邻域共同支撑合法、真实 tangent 来源明确、C 在邻域保持满秩、有界 tangent、全部返回有限。正常 finite/rank/refusal 分支不是可微函数；不能在门边界保证统一连续导数。两个正质量原子只支持最多一个 innovation 方向。

## 3. 回接当前 C0

已读原 HcsnWeightedAdapter：features 从全 400 state 的前 8 boundary 经固定映射取得；coefficients_from_features 是固定偏好映射；child 已含各自后续费用；current_fee 在反解外扣。

当前 scalar 两点 h=1 可直接复用已有 C0 children/probability/features/current_fee 的 VJP，新的 population 推导用于核实和推广其 law 链，不能再把一份相同 p 或 state cotangent 重复加入。若未来用一般 Z 输入的 driver，则先通过真实 moments JVP/VJP 获得 bar w/bar x/bar y，再接回物理 graph。当前 scalar tanh² driver 不自动定义 r×d 矩阵 Z 的一般风险函数；该风险函数须另行指定，不能把 Frobenius norm 当默认新偏好。

当前本层 Q=u−k 的局部 cotangent：
bar ν=t/D；bar z=−t A φ'(z)/D；
bar ρ=−t u/D；bar κ=−t u³/D；bar A=−t φ(z)/D；bar k=−t。
D=1+ρ+3κu²，φ=tanh²。
把 bar ν 与 bar z 合并后再求原子 VJP；费用 y_i=v_i−c_i 给 bar v_i=bar y_i、bar c_i=−bar y_i，当前 k 另外按其真实位置回传。

## 4. 全局 NDU 和风险约束

递归 action CE、创新 kernel、physical state/initial/held input、Bayes posterior、C0 state coefficients、leaf conditional moment 都要用同一冻结 graph 的实际依赖。固定 context 先验下，外层 CE tilt 只乘一次。

外部 CE 使用物理终止路径的完整 joint reward/target law，与递归 C0 分开。固定 baseline 与 eta 下，可用 M≤exp(−eta B) 的数值约束形式形成候选，但所有 hard payload 与实际 cohort 接受门独立。仅局部参数导数，不保证共享网络全局最优、不产生新部署选项。

这些限制继续适用：
- 两点创新 p 不是 actor action π；
- driver dimension 不是物理 state400 的同义词；
- 原生 rate_covariance 的单位转换不等于重新定义偏好时钟；
- 学习 coefficient preference raw 会改变目标尺度，不能与固定偏好下的收益混称；
- hard argmax/round、Q24 和整数 clock 不能由本片变成处处可微；
- 已有 Gaussian finite-sample proposal 的偏差声明不变。

## 5. 本片实际可运行边界

四个 Python 文件只读取内嵌有理多项式常数；没有数据路径、银行、目标、模型或 network 参数。exact_sensitivity.py 给中心化切向与反向；independent_polynomial.py 从 raw 多项式矩和 quotient rule 给独立参考；fixed_examples.py 固定两个例子；verify_exact.py 只执行协议中的七个数学块。

独立性是“不同代数计算路径”，不是独立实验数据：参考不调用 centered tangent、regression_tangent 或 reverse。二者共享 Python Fraction 的精确整数算术库。验证不构成 F64 实现的差分资格，也不重跑已完成的 25 项原生测试。

每次命名计算的请求先保存；实际完成返回立即完整写入、fsync 和读回，之后才检查其数学断言。失败保留已完成 prefix 和异常。预算只覆盖此固定小例，不作可扩展求解器承诺；计数是包装器 add/sub/mul/div，不冒称 Fraction 内部全部 bit operations。

## 6. 可用于下一步代码审阅的成功含义

若实际七块通过，只能声明：
1. 冻结有理例的 centered JVP 与独立 raw polynomial quotient 完全相同；
2. scalar 四路径和矩阵 VJP 的转置、质量中心化、duration 双侧转换在这些例子上精确一致；
3. rank 与 coordinate-transform 的具体负对照按预期成立。

完整定理的效力来自正文证明。实际通过不会启用 native RunStart、不会认证真实 p 的统计正确性，也不会证明当前 hard 输出训练已经取得收益。
