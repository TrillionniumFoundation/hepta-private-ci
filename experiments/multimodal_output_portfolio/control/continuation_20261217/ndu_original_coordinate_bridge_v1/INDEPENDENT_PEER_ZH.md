# Z 回归结果到 Q24 的坐标边界：独立静态审阅

结论：在下述源码、调用者和测试范围内，最终两源候选没有剩余静态阻断。新增门检查修复了真实的数值语义错位；独立白化系数的正常转换继续保留。候选未编译、未运行，工程通过仍待 ROOT 绑定新 source 后实际观察。

## 1. 精确对象与独立核对

应用基线：7ff9f589df37f749516012f453e64ed727470555。
审包：374ce5ba34fe32683d130460921743cb83310ab3；合同：f419ce699ccac50ac69c7e71fa380cf8ec196654。

| 文件 | 原 blob | 最终 blob | 最终大小 |
|---|---|---|---|
| coefficient_profile.rs | 6643f52aee0c689142323d967f976b76395c7c8b | 8bd0abef9adf60d42a0b03606479f965b0462aec | 227 行，8,118 B |
| coefficient_profile_tests.rs | 274029ed1b0d86e4f3ff172e57db56b6d6d9e8a3 | 6faa47601f833b8a93227847410c22cafb70b776 | 233 行，8,598 B |

两前像、covariance、conditional_moments、covariance_profile、z_conversion、lib 和 Cargo 已重新从上述实际基线读取并逐字核同。
六处替换及一个 append 独立正反重放完全一致；unified patch 的两个文件、六个 hunk 也独立正反重放，合计 +94/−3。
精确 delta 为 1c788f6ca290f1af903323c1477a7d4a5b1d36e5，patch 为 8d98ef4f2b57f3d1d02b64fda5866b52faeb10ae。
独立身份、读取范围和核对记录：ed14a04193cc1043b33558700424364fa1796b76；其中没有候选执行结果。

## 2. 原回归返回什么坐标

这里以列向量 m 表示驱动增量，以行矩阵 Z 表示 utility × driver 系数；定义中心矩
\[
\Gamma:=\Sigma=E[\bar m\bar m^\top],\qquad B=E[\bar U\bar m^\top].
\]
本节 Γ 仅指增量协方差，不是其他 BSDE 证明中的随机指数权重。
covariance_profile.rs 明文限定 V1 使用原驱动坐标；ZEstimateV1.z 也声明 original increment coordinates。
对应原件为 4c288a14e6f1763515a325d9d7bf21deb7a0c12a 与 985df3333fc8b7664ac867c53a9f7111e6dd999f。

conditional_moments.rs（b0ab72d328508013f07aa915e7ab258924d43d7e）使用除以 n 的中心矩。
令 c=1 对应 Increment，c=Δt 对应 RatePerSecond；保存的协方差 C=Σ/c，而 cross_moment 始终保存 B。
solver 取 s=max diagonal(C)，对 M=C/s 作 F Fᵀ=M 分解，再以 B/(cs) 为右端完成两次三角求解。
理想精确算术中，结果满足 M Zᵀ=(B/(cs))ᵀ，因此 Z(cC)=B，即两种时间约定都解 ZΣ=B。
机器实现仍有 F64 近似和既有 residual/condition/range 门；这些数值误差不改变返回值所属的原坐标约定。
第一次前代的中间结果不是返回的 Z。RatePerSecond 的 Δt 缩放也没有把原坐标改成白化坐标。

## 3. 独立白化转换的方向

z_conversion.rs（23e9ef7089e59b5e7fdeafd1a8a8d26751deebc6）规定 m=Lξ，L 为下三角、正对角。
保持线性或鞅配对要求
\[
Z_m m=Z_mL\xi=Z_\xi\xi,\qquad Z_\xi=Z_mL.
\]
故白化输入应求解 Z_mL=Z_ξ，等价于 LᵀZ_mᵀ=Z_ξᵀ；源码倒序遍历列 j 的 row solve 正是此方向。
把 covariance solver 已返回的 Z_m 再交给 WhitenedIncrement 分支，会得到 Z_m L^{-1}，通常与原系数不同。
只有已明确处于 ξ 坐标的独立 learned/shadow head 才应走这一转换一次。
要把同一个递归模型整体换坐标，driver 也须满足 g_ξ(t,x,y,Z_ξ)=g_m(t,x,y,Z_ξL^{-1})，并保持同一增量关系；仅改标签不能保持 g 的含义。

## 4. 非单位有理例：会改变 driver 数值与排序

以下是手工推导，没有运行 Rust、求解器或数值脚本。
取
\[
L=\begin{pmatrix}2&0\\1&1\end{pmatrix},\quad
\Sigma=LL^\top=\begin{pmatrix}4&2\\2&2\end{pmatrix},\quad
Z_m=(1,2),\quad B=Z_m\Sigma=(8,6).
\]
可令 ξ 在四个 (±1,±1) 上等权，m=Lξ，U=m_1+2m_2；这些有限样本恰有上述中心矩。
回归的目标是 Z_m=(1,2)；合法白化 head 为 Z_ξ=(4,2)，一次正确转换回到 (1,2)。
旧桥若把已解出的 (1,2) 声明为白化输入，则 z_2=2、z_1=(1−2)/2=−1/2，输出变成 (−1/2,2)。
所有展示值都能精确表示为 Q24，故这个差异在量化之前已经存在。

固定原坐标 driver g(z)=z_1，正确值为 1，错误值为 −1/2。
在同一有限一步递归 Y_0=E[U]+Δt·g(Z)、Δt=1/4 下，E[U]=0，得到 1/4 与 −1/8；相对于同 driver 下 U=0 的零基线，排序翻转。
这个具体有限算子也可写为正权平均：正确算子的四个权重为 (1,1+Δt,1−Δt,1)/4。
因此例子不依赖负概率。它说明 API 错位足以改变递归价值，并不声称当前生产已执行这个 driver 或已经观察到策略排序失败。

## 5. 最小修复及类型、错误顺序

新代码仅在 project_z_estimate_to_coefficient_q24 的既有 ProfileMismatch 分支加入 source_coordinates==OriginalIncrement。
Expiry、Authority、MissingDigest 仍先检查；坐标拒绝位于 dimensions 之前，错误仍为现有 ProfileMismatch。
其余公开签名、类型、digest framing、Q24 rounding、系数上限和 DENY_ALL 均原字保持。
admit_ndu_coefficient_profile 仍可接合法白化 conversion profile；convert_z_to_original_q24 本身完全未改。
因此新增门只约束 ZEstimateV1 的这条原坐标桥，不把独立白化 head 一概禁用。

AdmittedCovarianceProfileV1.specification 是 pub(crate)，新增同 crate 子模块测试可合法读取并替换 convention。
新增类型及函数已由未改的 lib 导出；ZCoordinateConventionV1 支持相等比较。
实际 Cargo d92d388b0c5bd29552ed0b2719551af973b5cfc4 已包含 pretty_assertions dev-dependency，没有新增依赖或 BUILD 改动。
本次静态阅读未发现 Rust 可见性、所有权移动或宏依赖阻断；这不代替编译。

## 6. 必要回归及消费者兼容

两条新 leaf 为 solved_regression_projects_original_coordinates_for_increment_and_rate_profiles 和 solved_regression_rejects_whitened_profile_without_disabling_whitened_conversion。
八样本 fixture 的 x=a+b、y=a+c，加入增量偏移 (10,20) 与 utility 偏移 7，实际调用 moments→regression→projection。
手算中心矩为 Σ=[[2,1],[1,2]]、B=(5,1)，故 Z=(3,−1)；Δt=1/4 的 rate 存储仍给同解。
正例覆盖 Increment/RatePerSecond，并要求相同 Q24、estimate evidence 和 DENY_ALL。
负例要求同一已解结果配白化 profile 时拒绝，同时直接验证合法 Z_ξ=(5,−3)、L=[[2,0],[1,3]] 仍转换为 (3,−1)。
三个旧 coefficient leaf 的正文全部保留，旧独立 whitened conversion 测试也不变；以上均是未运行的测试设计。

真实跨 crate 消费者 ndu_stochastic_admission.rs（64ce0c612f4212fa0465177a74036b1cf3667e22）及其 549 行测试（b59bde57c494c2f4990e82d1250f0b28a8f8eec4）已全文读，并从固定 f335b68b3397897336f259b0512a033628fc6702 重取核同。
它组合当前 artifact、projection/profile、独立 evaluator 等身份，没有重新推导坐标；其签名 fixture 明确使用 OriginalIncrement，新增拒绝条件不改变该输入。
相关 SNGR affine shadow/回归测试已全文读；现有 recursive.rs（e471d92e69c160f9f5c82727e1ce6b7a1be0ed2d）是明确的 deterministic zero-noise 路径，不能拿它声称本次已经接通一般 g(Z)。

## 7. 读取范围与结论边界

独立全文读 15 份原始源码/测试/Cargo 以及两份候选和合同；详细身份在核对记录中。
另从固定 f335 取得 NDU src 与 bin 的 54 份 Rust 原字，共 532,549 B，核身份后作八个相关符号的字面扫描；命中八文件均全文读。
其余文件只作原字/符号扫描，不冒称全仓语义审阅。跨 crate 搜索仅用于 default-main 定位，再对已定位消费者取固定 ref 原字；不证明外部或未来调用者不存在。
public ZEstimateV1、public projection 和非零 digest 本身不认证训练来源、条件独立性、无未来泄漏或权重部署权限。原 admission/currentness/evaluator 门继续负责其各自范围。
本补丁处理坐标一致性，未给出统计误差、条件识别、模型全局近优或端到端四模态部署结论。
当前已冻结 645 工程事件不覆盖新候选；后续应以 ROOT 实际应用的新 source 运行正常门，保留两新增 leaf 与现有整个包的测试结果。
本审阅没有候选 AST/import、编译、测试、数值实验、RNG、H 调用或 tree/commit/ref 修改。
