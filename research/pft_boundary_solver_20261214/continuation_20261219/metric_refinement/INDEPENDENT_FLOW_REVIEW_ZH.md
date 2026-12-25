# 固定 Q refinement 的独立流程审阅

日期：2026-12-19（America/New_York）。审阅者：inverse_theory。本文记录对已冻结实现的静态审阅与文件身份核对；没有修改执行源码，没有启动真实缓存实验，也没有读取真实 refinement 结果。已有合成测试由实现代理执行，本次没有将其转述成第二次独立执行。

## 1. 结论和版本

在下列固定源码、协议及依赖下，未发现应阻止已登记缓存实验的实现问题。数学判断限于固定特征、固定128×846可写输出头、固定父模型全词表胜者约束。这里的 gap 是普通浮点诊断，不是严格舍入包络。

| 文件 | SHA256 |
|---|---|
| refine_cache.py | 9863891f0fe89f3e427095afbf9c96c41156528f903e22c817bb9d07975f0281 |
| PROTOCOL.json | 7c5fb2a5229e09cabb4e020f5a63ff04bb97faba898642a7fb9d458f7a380e2e |
| SOURCE_FREEZE.json | 99d26a16d2fa07dd0669e83a941d05eb5c24880a2ebc2f0ae8229d05f3f75614 |
| test_refinement.py | 68e1ab2dad1eb586946a1bf2481e47c918a86e4463f0f3bf1edc53769d874697 |

SOURCE_FREEZE 中的8个源码／协议条目均与当前本地字节一致，协议内6个依赖 SHA 与 manifest 相同。审阅还读取了被调用的缓存输入、目标、梯度、Q 构造、父权重读取及产物写入辅助函数。冻结的 CE 射线、曲率 gap 和结构化投影沿用各自先前的数学与数值审阅；本次检查它们之间的参数、状态及失败语义。

## 2. 输入准入与来源边界

执行器要求输出目录是新建的绝对路径。输入须为绝对正规文件，路径及祖先中的符号链接会被拒绝。它核对 manifest 的外部给定 SHA、精确源码条目集合、所有源码字节、协议登记的5个输入 SHA 和大小，并检查历史结果的协议、完成标记及 Q 候选产物 SHA。

初始 NPZ 必须恰有 delta、classes、installed_delta、installed_rows 四项。初值只取 ideal F64 delta；历史已舍入的 installed_delta 不会进入迭代。TRAIN／CALIBRATION 的键、维度、有限数值、完整词表标签、可写类别顺序、父 NLL 与父梯度都会检查。当前固定输入的完整类别数是50,304；未写类别仍留在 CE 分母和保持约束中。

源码模块在 execute 之前导入。因此，进程内 manifest 校验不能单独证明实际已导入模块来自已登记字节。README 和协议明确要求外部 launcher 在解释器启动前核对 manifest 与全部源码，使用新建且没有旧字节码的 bundle。本次审阅没有独立检查远端 launcher 的运行记录；该外部准入记录应与真实实验结果一起核对。进程结束前的输入／源码复查可以发现运行期间文件变化，但不替代这个前置要求。

最终复查遍历已准入的全部身份条目，重新计算 SHA；发生变化会进入失败路径。源文件和数据的冻结身份使本次运行不能无声改用不同缓存或重新挑选 Q 初值。

## 3. 同一实际参数点上的目标和约束

完整正则化 CE 的梯度使用原 TRAIN hidden、完整分母和原 protected_training；Q=λI+βPᵀP/M 的 P 不是校准保护面板。初始化时计算并复用 proposal 的 Cholesky 因子。目标步为 V=E−Q⁻¹g(E)，协议固定 η=1。

约束始终使用原 protection calibration logits 的唯一父胜者及 γ=2ε+τ=1e−8。没有按新状态更换胜者，没有放松 margin。不可写竞争者的常数约束由 PreservationRows 构造时检查；可写部分在真实矩阵 R@E 上检查。实际负 slack 不会被截成零。

若 V 可行，投影解就是 V，QP gap 为零，非负乘子重置为零。若需结构化投影，只用经过检查的严格零 anchor 或严格当前 E；无法满足这一额外前提时显式失败，不声称一般边界初值都可执行该数值修复。

投影返回的乘子已经乘过 ADMM penalty，runner 没有再次缩放。每次 CE gap 都重新计算当前 E 的完整 g(E)、实际 slack s(E) 及固定约束的 adjoint。对于任何非负 μ，所用上界为

\[
F(E)-\min_{X\in C}F(X)
\leq \tfrac12\operatorname{tr}[(g(E)+A^*\mu)^TQ^{-1}(g(E)+A^*\mu)]
+\langle\mu,s(E)\rangle.
\]

runner 同时计算零乘子与最新投影乘子的界，按预先固定规则取较小者，并保存两者。因为任意非负 μ 均可用于这个界，旧投影产生的 μ 可以复用；必须更新的是梯度、slack 和实际参数点，它们确实更新了。活动边界处原始 g(E) 非零不会被误判成未最优。

## 4. 拒绝、停步与失败

| 情况 | 实际处理 | 结果含义 |
|---|---|---|
| 投影达到自身 gap | 用实际返回点构造 CE 射线 | 投影数值阈值闭合不自动等于 CE 全空间目标闭合 |
| 投影未闭合 | 保留旧 E，用返回的合法乘子在旧 E 重算 CE gap，然后停步 | 仅当前点的重算界达到目标时才能报目标闭合 |
| 射线 gap 未闭合 | 拒绝候选，保留旧 E | 不沿用被拒候选的 gap 作为接受点证据 |
| 实际 E+αD 出现负 slack | 拒绝候选 | 不依赖端点凸性来忽略浮点构造误差 |
| 直接目标与射线目标差异超阈值，或目标增加超预设容差 | 拒绝候选 | 接受依据是实际矩阵上的再评价 |
| 8步耗尽且完整 gap 未闭合 | 明确 iteration_limit 和 full_gap_target_met=false | 不将固定预算耗尽写成成功 |
| 校验、求解、写入等异常 | 写 FAILED.json，保留已有状态文件名，再抛异常 | 不产生有效的顶层完成结果 |

被拒候选分支重新 evaluate(0)，此额外射线评价在冻结版本已加到 ray_objective_evaluations。随后仍在保留的旧 E 上重算并保存梯度、slack 和 CE gap。

complete=true 只表示已登记程序走到生成报告；full_gap_target_met 才表达数值科学目标是否达到。二者不能互换。输出目录检查和创建发生在 try 块之前；目录已存在或无法创建时，没有可供写入的本次 FAILED.json。try 内异常记录的 state_files_present 只证明文件存在，不证明某个中断文件已完成 exact readback。

## 5. 原始状态与费用计数

每个保存状态都包含 E、gradient、slacks、selected_multipliers 和 latest_projection_multipliers 五个 F64 数组。保存函数以独占创建方式写 NPZ，再检查键集合、dtype、shape 和完整字节。报告还给每个数组一个包含 dtype／shape 的 SHA。拒绝步与未闭合投影也保存当前实际 E，因此状态索引表达检查轮次，不等于已接受更新次数。

proposal_Q_factorizations=1 只统计复用的 proposal 因子。initial_Q_validation_cholesky_calls=1 单独列出 Q 验证；parent_oracle_gradient_evaluations=1 单列父梯度核对。逐状态完整梯度和 CE matrix-gap helper 分开计数；投影调用／迭代与射线 evaluate 次数也分开计数。被拒分支的额外 evaluate 已计入，投影 bypass 不计成一次求解。

这些字段不是所有底层 Cholesky 或所有矩阵乘法的总计。曲率 helper 和投影 helper 的内部因子化仍存在；最终 F32 诊断另外重建 Q 并验证一次，其局部 counters 只列梯度和 gap helper。协议已限定 proposal 计数口径，所有这些当前工作仍进入对应墙钟／CPU 时间。解释结果时应保留各阶段计数，不将 proposal_Q_factorizations=1 表述成整个流程只分解一次矩阵。

state_sink 位于 refinement 计时范围内，原始数组写入和回读费用包含在其中。最终总计时还覆盖输入准入、最终 F32 产物、校准面板及结束前身份复查；报告字段的采样自然发生在结果 JSON 序列化结束之前。各嵌套阶段时间不可直接相加为总墙钟。历史 Q 方向及初始射线的生成费用被明确排除，历史参考费用另列，也没有把上一轮所有比较方向的费用全部归到 Q 初始化。

## 6. 最后一次 F32 产物

迭代中没有把 E 转成 F32。最后从已登记父模型读取原 F16 head，精确提升到运行时 F32 行；唯一参数更新转换是

\[
W_{\rm stored}=\operatorname{RN}_{32}
(\operatorname{RN}_{64}(W_0^{64}+E^T)).
\]

这与原 writer 的“先 F64 相加、再存 F32”顺序一致，不先把增量转成 F32。随后从实际存储行减去父行重建 effective delta，并独立重算目标、约束和面板指标。保存的 ideal delta 与 effective delta 明确分开。

若 effective delta 可行，重新在该实际点求 CE gap；若不可行，完整约束 gap 留空，只给无约束零乘子诊断和原因。最后 F32 产物可被保存为诊断对象，但不因 ideal 目标闭合而被宣称保持约束也闭合。源码明确标记没有物理模型安装、没有模型前向，仅为缓存特征代理；参数行算术一致不等于已证模型前向一致。

## 7. 验证范围

本次复核了全部367行 runner、冻结 manifest／协议、6个现有测试的来源及辅助调用路径，并核对实际源码 SHA。现有 LOCAL_VALIDATION.json 记录6项测试通过、0失败、0错误、0.09秒；该记录对应本表源码。测试覆盖独立完整小词表目标／梯度、内点、活动边界非零原梯度、同点 gap、投影耗尽、最终一次舍入及合成准入与文件回读。

上述是实现代理已有执行记录加本次独立静态审阅，不是本次重新跑出的独立结果。没有为已经解释清楚的可逆路径扩大测试，也没有启动真实缓存、FINAL 数据或新留出评价。实际部署时仍应核对外部源码准入和最终实际输出；本审阅不提前宣告真实运行成功。
