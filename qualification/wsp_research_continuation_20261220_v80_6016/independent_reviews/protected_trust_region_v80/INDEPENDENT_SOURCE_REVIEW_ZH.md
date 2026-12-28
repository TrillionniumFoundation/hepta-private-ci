# V80 保护响应信赖域：独立执行前源码审阅

审阅对象为原冻结 worker 15,466 B / `96df470b802161c6570f0ae3da8947bd09b9225a4263c6397685892a56aad4be`、wrapper 9,596 B / `8305ef39f977754013bbe5dba8dba9c9f76f0dfe159bd7eec98b47c09a528b9e`、协议 18,206 B / `84396053f7a4ba7a2dac9768bcb2cf0723af58585b105f17b4a133972a4af9d5`。七件顶层准备文件已复制到 `original_before_revision/`，保留修订前版本；62 件绑定原件共 7,925,860 B 均逐字 SHA 与绝对普通路径匹配。

本审阅未导入 NumPy、worker 或项目模块，未解码数值数组，没有 SVD、solve、模型、训练或候选生成。额外执行仅为源码阅读、字节哈希和固定矩阵形状的整数乘法计数，CPU 约 0.080 秒、wall 约 0.121 秒，记录在 `STATIC_SHAPE_AND_ORIGINAL_BINDING.json`。

## 1. 审阅结论与唯一确定协议差异

保护子空间消去、实际父中心、原层/全局预算、两次不截断 SVD、解析乘子及同球投影梯度的实现与明确的有限数值诊断范围相符。精确存储范数使用实际 F32 父权重，且四臂的固定其他层改变量全部进入各自最终全局比较，没有把 scorer.1 单层通过冒充全局通过。

发现一处确定的耐久性声明差异：原 `PROTOCOL_FROZEN.json` 的 `output.journal_fsync` 写为 `each explicit operation boundary and final close`，而新 worker 的 `MATMUL_BEGIN` 调用没有设置 `sync=True`，没有 `MATMUL_RETURN` 事件；精确项与梯度/二分的 begin/done 只更新内存计数。SVD_BEGIN/SVD_RETURN、SOLVE_BEGIN 明确同步，正常 finally 会保存 OPERATIONS 并同步最终日志，但硬终止不能声称此前每一个显式运算边界都已持久保存。

修复可以只将协议改为如实声明当前显式同步点和正常最终同步，不改数值程序或预算；也可以将具体事件同步行为与原协议对齐。这个差异需要在唯一执行前完成来源冻结，不应靠实际成功后补写“当时已同步”。正常结果的精确计算结论不受该声明差异本身影响。

## 2. 数学问题与轴绑定

原输入是 72 个已捕获样本，每个 7×768 隐藏特征。`x[32:]` 的 40 个 ACT 样本形成 280 列，`x[:32]` 的 32 个 PRICE 样本形成 224 列。绑定器逐件核对原 receipt、输入 ID、PRICE/ACT 角色和 72 个原 tap SHA；目标从已完成 norm 诊断的 4×504、scale=2^-447 原结果读取，顺序同为 ACT280、PRICE224。

目标中心是实际存储 F32 父有效权重 P。ACT 的 D_P 是已冻结的非零保护差，并非将不同算序下的理想 base+BA 与实际 P 默认为相同。保护的是这个明确的固定响应合同；它不自动等于完整部署 ACT 行为不变。

原联合 rank504 的精确来源意味着其 280 个 ACT 列独立，并且在 ACT 列空间的正交补上，224 个 PRICE 投影列独立。因此数学上完整正奇异值数量为 280 与 224。本轮只条件性承接该原秩结论，使用全谱 SVD；不重算模秩、不调截断阈值。F64 返回的正奇异值、重构误差、正交误差均记录，但这些数值检查不构成新的严格秩或区间精度保证。

## 3. ACT 保护与四臂同球

若 K_P=U_PΣ_PV_Pᵀ，则代码计算

\[
E_0=(D_PV_P)\Sigma_P^{-1}U_P^\top,
\quad Z=K_T-U_P(U_P^\top K_T),
\quad R=D_T-E_0K_T.
\]

对 Z=U_ZΣ_ZV_Zᵀ，新增自由度写成 E=E_0+C U_Zᵀ。在实数正交分解中，E_0 位于 ACT 列空间，而 U_Z 位于其正交补，故 E K_P=D_P 且 ||E||_F²=||E_0||_F²+||C||_F²。数值实现分别输出 E0 保护误差、Z 与 ACT 基的正交误差、U_Z 对 ACT 的响应，以及各臂实际 F64/F32 保护残差，没有把这些近似值称为精确保护。

四臂均共享相同固定 rho_design=(1−2^-12)rho 和剩余半径 r=sqrt(rho_design²−||E0||²)，没有按结果调整半径。protection_only 取 C=0；radial 只将无约束 C0=(RV_Z)/σ 径向缩回同一球；analytic 取 Cλ=(RV_Z)σ/(σ²+λ)；PGD 以 C=0 起步，2000 步、步长 1/σ_max²，并在每步投影到同一球。右正交坐标没有改变谱，故 PGD 没有额外得到谱预条件的优势。

代码要求 ||E0||² 严格小于设计球平方。若这里失败，应解释为“没有满足本版内缩设计和正剩余半径的后继求解条件”；这不证明原未内缩球必然不可行，也不否定恰在边界只取 E0 的数学情形。四臂及预设步数是有限代理比较，2000 步不能在未知条件数下自动称为已经充分收敛的全网络训练。

## 4. 解析乘子、双值和数值边界

在活动球约束下，||Cλ||² 单调下降，且 λ_hi=||RV_ZΣ_Z||_F/r 在实数中给出上括号，因为它等于 ||RZᵀ||_F/r。代码最多做固定 80 次二分，不存在无界扩大括号、改目标或搜索半径。若无约束解已经在球内，则 λ=0，不做二分。最终选择数值上括号 hi。

对偶数值

\[
\tfrac12\|R\|_F^2-
\tfrac12\sum_j\frac{\|(RV_Z)_j\|_2^2\sigma_j^2}{\sigma_j^2+\lambda}
-\tfrac12\lambda r^2
\]

和 primal 使用同一目标量纲。`loss` 包含数值右空间外残差项；在此满列秩情形，它在精确数学中为零，实际记录可能保留浮点残差。代码只保存 signed primal−dual 数值差，明确 `rigorous_interval_gap_claimed=False`；不能据一次普通浮点上括号或负的小 gap 宣称严格最优性。F64 投影、根近似、因子映射和存储舍入的误差分别保留。

## 5. 全局预算及实际因子存储

原层/global 半径平方来自已完成 norm 原件。先计算固定 scorer.3 与 act_head.2 的两种完整改变量：理想 F32 字值所代表的 base+BA，以及当前 NumPy F32 matmul/add 得到的有效矩阵，相对同一实际父权重。取两种合计平方范数的较大者作预留，可以同时覆盖这两个明确的算术版本。它不声称覆盖任意混合算序或 Pocket4 ROCm。

全局剩余平方≤0 时返回 `BLOCKED_FIXED_OTHER_BUDGET`，SVD/solve/candidate 为零；返回文本限定为这套保守两算术包络没有正剩余空间。其余情况使用 `min(layer_sq, remaining_global_sq)`，四臂最终分别比较：本臂 ideal + 固定 ideal，和本臂 CPU + 固定 CPU，均对原 global_sq。没有仅检查局部球后跳过实际总量。

F32 字 I149 代表真实值 I·2^-149；BA 乘积与 base−parent 对齐为 I·2^-298，平方和分母为 2^596；实际 CPU F32 差的平方和分母为 2^298。两个整数尺度实现正确。未参与适配的行/张量仍使用原 manifest 限定的相同基座与支持；scorer.1 的完整父层范数分母由既有原矩阵结果提供。

B_join 是固定 4×4 方阵，一次 solve 求逆后将 P+E−base 映射为 A64，再舍入为 A32。baseline rank4 包来自此前固定 current/parent B 拼接；原绑定检查 parent/current 的 B 秩及 join 满秩来源。每臂只替换 A[4,768] 的 12,288 字节，头及其他五张量前后字节逐一保持。rank4 仍是隔离诊断工件，不等于原生产 rank2 loader 已接纳。

## 6. 静态成本和实际资源来源

对所有固定调用形状作源码整数计数，完整数值分支共有 **51 次显式 matmul、441,770,688 个标量乘积项**，低于 80 次 / 500,000,000 上限。两个 SVD 内部、标量/归约、2000 步逐元素计算、转换与哈希不混入该 matmul 计数，实际时间仍计入总 CPU/wall。

精确整数项闭合为：固定其他层 3,456 项；每臂 12,288 个 BA 乘积 + 3,072 个 ideal 平方 + 3,072 个 CPU 平方，四臂 73,728 项；合计 **77,184**。矩阵维度表与逐项合计保存为机器可读记录，没有重算任何真实矩阵。

wrapper 先设置 CPU45/46、AS1GiB、FSIZE4MiB、NOFILE64、CORE0、单核及 nice≥15；合作 CPU40/wall55、alarm60，外层 TERM65/KILL+2。输出 create-only，普通文件最多 48 件 / 16MiB，journal 另有 1MiB / 2048 条上限。受保护的 runtime 在 import NumPy 之前禁网络/新进程；runtime 来源清单和 before/after 文件摘要在实际运行时产生，不伪装成此前云映像。

Runtime 审计允许精确 task_paths、实际 runtime 文件及自有 output_root 的读写。新 norm 结果、目标原件、head 字节和 worker 在 62 件 bound_files 内；输出收尾 readback 同属自有 output_root，不存在 V75 早期那类输出只写不能回读的确定性拒绝。原输入及全部冻结源在 finally 再读回，旧业务状态不写入。

最终解读必须继续保留：固定已保存隐藏表示、PRICE 局部校准、ACT 代理保护、无新数据和完整模型前向、无生产权重更新、无 HIA 质量认证。算法性能与真实任务收益是不同结论；数值及预算通过也不能自动升级 `quality_qualified=False`。
