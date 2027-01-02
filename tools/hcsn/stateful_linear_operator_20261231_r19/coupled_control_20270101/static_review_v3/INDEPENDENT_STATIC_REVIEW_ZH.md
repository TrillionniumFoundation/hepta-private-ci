# 精确计数费用修复：独立静态复核

## 结论

coupled 修复源码、388 行 driver 与 12 案扩展在下列固定身份上未发现阻断，可进入一次冻结资格。树 334 行源码的同项修复也通过静态复核，但本报告未审尚未交付的树资格 driver。科学执行为 0；已知反例的代码层修复不等于实际资格已经完成。原 coupled 86fb1dbf、树 950d6c13、历史 3002 项运行和静态失败证据继续保留。

固定来源：

- count_potential.py：57887b5d5ddcb8d1883021ad6c45e7f41c926f52314c6f4b2156a6acd7bb9e66，88 行。
- coupled_entropy_control.py：a3bf6590288fe73051e5eb2ea03a4d4818feaa77cb31f9540b3bbaad84973578，213 行。
- tree_entropy_control.py：6b531029170c183b4517bcaa32fd6e4db59d318a6a2554918c2152319c1eb23f，334 行。
- qualify_coupled_control.py：27587fc3615971cb907f914d7789b5018aea72befedc95ce37f81c046d164a7a，388 行。
- COUPLED_QUALIFICATION_PROTOCOL_V3.json：ccf0ce905ee319fb8fd3322de3c1cb83ca40c52a155ec1088c01f95b11b46a62。
- EXACT_COUNT_POTENTIAL_ZH.md：5ba18742bab144a3b1576b437e431dcce5972e49e074d2de00f61dd3ebb1eef1。

## 费用准备与已知反例

输入先按接口接受的 binary64 值转为 Fraction，再计算 barκ_i = κ_i + Σ_j J_ij n_j。整数历史乘法、完整 ΔC、ΔC/λ 和树 min/max 都在同一精确有理域内形成；未先将每个 Jn 浮点舍入。对 J=9007199254740991、n=63、κ=−567453553048682432，整数恒等式给出 barκ=1。K=(1,0) 的完整未来成本因而为 [0,1]，不再成为 [0,0]。

有限联合表先形成每行精确增量和精确跨度；条件有效费用为 barκ_i + Σ_j J_ij m_j，精确求和后只在单细胞调用边界舍入。对应权重保留去掉当前细胞后的完整常数项。新例中活跃细胞有效费用恰为可表示的 1，年龄细胞无未来事件，仍返回当前 u=Z=0。

树的 complete/support 两次 extrema 递推均使用 Fraction；子树给定父计数的 min/max 归纳成立，最终范围没有丢失跨边历史项。完整域包含零未来计数，精确跨度门依旧约束完整未来成本而非任意绝对历史总费用。消息仅在交给指数与 log 运算前转为浮点，未生成完整联合网格。

baseline/objective 的费用均值改为精确行费用加权，或以精确 barκ 和边系数对已计算的矩作加权。它消除了原 κ×mean 与 Jn×mean 分开形成巨大浮点项后再相消的路径。概率、矩及最终标量仍为浮点近似，文档明确保留该边界。

## 拒绝与预算语义

非有限输入拒绝，温度须为正常正 binary64；非零精确成本量或温度比在输出时舍入为零或溢出则拒绝。物理核、正联合/边缘质量、条件权重和严格正熵的原有拒绝未被撤销。数学上允许但数值不可表示的中间量仍可能导致保守拒绝。

CountPotential 是已验证候选入口内部的费用准备层。其输入维数、历史计数、未来计数及 binary64 标量限制，使本次内部有理运算的长度有界；它不把任意外部传入 Fraction 的 weighted_exact 公开调用提升为独立无条件资源合同。原 pair-visit 计数只计列明的树状态对访问，未计 Fraction 整数位运算、所有标量准备、底层物理函数和整个进程成本。EXACT_COUNT_POTENTIAL 文档已将有理原语复杂度与位运算成本区分。

## 独立扩展与门槛保持

coupled_history_extension_v1 的 9 件 manifest 文件逐件核验；前 11 案与 BASE_CASES_11 精确相等，原参考源码 016a392d 未变。tree_history_extension_v1 的 11 件文件也逐件核验；前 20 案不变，参考 5cdf5e20 与 016a392d 原字节保留。协议递归差量仅包含版本、来源身份、案例数量、追加 case 的结构掩码与新断言，普通、rare、tiny、PDE 及旧结构门没有放宽。

新增 history_integer_cancellation 与原静态反例采用相同的精确 J、κ、n=63；新增案例的物理输入是另行冻结的非退化变体，不把它称作原 STATIC_CASE 文件的逐字重复。其解析关系为 Ψ=1−p+p/e、baseline=g+p、optimal_mean=p/e/Ψ，且 active u>0、age u=Z=0。成本 [0,1]、树范围 [0,1]/span=1、J 梯度为 63 倍 κ0 梯度、κ1 梯度为零均与模型一致。

## coupled driver 与外合同

driver 核验 10 个角色及完整字节身份，新增 cost 角色在导入 candidate 前加载；外协议绑定八个非 driver/protocol 输入 SHA。12 案输入和独立 API 顺序绑定，原 27 个拒绝案例未替换或重排。第 12 案的 exact cost rows、完整 counts、解析 Ψ/价值/baseline/mean、正控制、年龄零控制和既有计数/费用梯度均有显式断言。

所有联合行、完整与真实支持、Hessian 两个混合方向、物理偏导、当前相位空值和不变输入仍检查。普通字段先过原门，再应用 rare 非零相对门；两条 PDE 分别按自己方程项尺度检查。原 kernel hooks 与实际调用计数仍绑定，包括 density 调用不超过 derivative_terms 的零时长区别。

CHECKS 与 CALLS 流式刷新，参考和候选完整结果先保存后做后续检查；失败写明 entered/failed 和已完成前缀，finally 保存结果。进程被强杀、磁盘写失败或 provisioning 的终态仍需外层回执；driver 不单独证明这些外层状态。外合同明确本轮是保留云预检未决状态后的 local fallback，未冒称云端已经执行。

## 后续状态

可冻结所列 coupled 源及 12 案协议后进行一次资格，保留其真实成功或失败。树的源层修复没有新阻断，但须另审其 driver、冻结 21 案后执行。静态数学核对不能替代新运行，也不关闭 owner/native 接入、真实任务收益或全部参数域的统一误差证明。
