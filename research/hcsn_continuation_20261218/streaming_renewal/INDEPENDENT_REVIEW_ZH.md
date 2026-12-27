# 流式再生状态与任意终态伴随：独立推导及审阅

## 1. 审阅对象与当前结论

本次先从已发布的未修正 aggregate renewal 方程独立推导状态和反向链，再阅读新实现。参考来自提交 `665bc25d58735ef0386a850aac973df9d71dc903` 的 `aggregate_renewal/forward.py`、`aggregate_renewal/manual.py` 及其核导数依赖。旧反向只接受 J/count 上游，新接口增加暖态的 density、queue、count 和 boundary 上游。

本次逐段阅读的预资格源码 SHA256：

| 文件 | SHA256 |
|---|---|
| state.py | aa450d6f07bbd3a4c717ff7d542d1ff7314ec14093c3faedcbf029e5becfcf16 |
| transition.py | 1747a61c8b99192023216bbe8769191306063ad082ede410e2943ec7cbfedd5e |
| adjoint.py | 43a35278e858e08d7623defd8c2a5ef72737c351b9d1975d4c02c314ceb047ed |

**代数与静态接线审阅通过，未发现需要阻止固定协议资格的数学错误。** 随后从正式保存的数组、差分 stencil 和记录完成了独立复算：69 个数值记录通过，另核对 9 个拒绝回执及其测试源码；没有重跑科学面板。结果与明确限制见第 8 节。下文限定于固定有限求积、正整数延迟及守卫内部，不涵盖 cusp 修正或连续极限。

## 2. 足够的状态与释放编号

设步长 h>0、不应期 d h，d 为正整数；空间节点 y_i>0、权重 w_i>0 固定。令

\[
a_n=\mu-(b_{n+1}-b_n)/h,\qquad m_n=\rho_n\operatorname{diag}(w).
\]

K_n 是该步 killed kernel 矩阵，f_n 是空间节点在 h 的首达密度；k_r、f_r 对应 reset 点源，k_0、f_0 对应初始点源。足够的可变前向状态为

\[
s_n=(n,b_n,\rho_n,Q_n,C_n),\qquad Q_n=[J_{n-d},\ldots,J_n].
\]

负时间 J 和 J_0 恒为零。rho_n **不包含恰在 t_n 释放的原子**；该原子从队列获得，在下一步单独推进。状态还依赖固定模型合同：h、d、网格、初始/reset margin、mu、sigma 和数值配置。

设 e_n=1 当 n=0，否则为零；R_n=h Q_n[0] 当 n>=d，否则为零。更新是

\[
\rho_{n+1}=m_nK_n+R_nk_r+e_nk_0,
\qquad J_{n+1}=m_nf_n+R_nf_r+e_nf_0,
\]

\[
Q_{n+1}=[Q_n[1],\ldots,Q_n[d],J_{n+1}],\qquad
C_{n+1}=C_n+\tfrac h2(Q_n[d]+J_{n+1}).
\]

规范冷态为 rho_0=Q_0=C_0=0。首个可能非零强度 J_1 在步 n=d+1 开始时释放，首次影响 J_{d+2}。新 `advance` 的 global step 判定和 `recent_history[index]` 重建符合该编号；不会因新 chunk 的局部 offset 回到零而重复注入初始原子。

若当前状态与整窗算法一致，本步 rate、进入量和点源一致，下一 rho/J 一致；队列移位与新增梯形面积一致。归纳即给出整条有限映射的等价。旧整窗 trapezoid 与新逐步累加可能使用不同加法顺序，所以跨实现比较应允许预声明浮点舍入差。

## 3. 任意终态上游的一步 VJP

设新状态的带符号上游为 `(rho_bar+, Q_bar+, C_bar+, b_bar+)`，并允许独立的 J 输出上游 u_J。有效强度上游为

\[
\lambda=u_J+\bar Q^+[d]+\tfrac h2\bar C^+.
\]

对旧密度：

\[
\boxed{\bar\rho_i=w_i[(K_n\bar\rho^+)_i+\lambda f_{n,i}].}
\]

旧队列上游先置零，再相加：

\[
\bar Q[1:d+1]\mathrel{+}=\bar Q^+[0:d],\qquad
\bar Q[d]\mathrel{+}=\tfrac h2\bar C^+,
\]

\[
\boxed{\bar Q[0]\mathrel{+}=h[k_r\cdot\bar\rho^++\lambda f_r]}
\quad(n\ge d),\qquad \bar C=\bar C^+.
\]

当 R_n=0 时，reset 物理参数链为零，但 queue[0] 的上游仍可非零。新反向在释放允许的步上先构造 queue 上游，再按非零释放量决定物理参数链，正确保留了这个区别。

对 p=a 或 sigma，令

\[
B_p=(m_n\partial_pK_n)\cdot\bar\rho^++\lambda m_n\partial_pf_n
+R_n[(\partial_pk_r)\cdot\bar\rho^++\lambda\partial_pf_r]
+e_n[(\partial_pk_0)\cdot\bar\rho^++\lambda\partial_pf_0].
\]

有 bar a=B_a、bar sigma=B_sigma。reset margin 的上游为

\[
\bar x_r=R_n[(\partial_{x_r}k_r)\cdot\bar\rho^++\lambda\partial_{x_r}f_r],
\]

初始 margin 将 R_n、x_r 换成 e_n、x_0。新实现同时保留核与首达密度两条链。其 `_atom_vjp` 参数顺序为 rate、sigma、distance，与实际累加位置一致。

把下一边界高度记为 beta，输出状态边界就是 beta，则

\[
\boxed{\bar b_n=\bar a/h,\quad
\bar\beta=\bar b^+-\bar a/h,\quad
\bar\mu=\bar a.}
\]

新实现以长度 k+1 的边界上游数组累加相邻两端，最后拆分 seam 与 new knots；这与上式相符。底层 initial_margin 独立于绝对边界。上层若用 x0=A0-b0，需另加负号链。

## 4. 规范冷态、固定零前缀与暖态

`make_state` 拒绝非规范冷态和非零的负时间/J0 队列前缀。前缀长度 `max(0,d+1-step)` 正确：n=d 时只有 J0 必须为零，n=d+1 时队列从 J1 开始。

反向最后清除固定零前缀上游，冷态同时清除 density/count 上游。这是对合法状态切空间的限制，不能把这些零解读为任意非零初态的环境导数。对应的 finite difference 应选择合法暖态，或只沿合法约束方向扰动。暖态 queue 在 n>=d+1 后不再包含固定零项；仍要避免将很小的正值扰动成负值。

## 5. 跨 chunk 链与存储

后缀反向必须返回对 seam 状态所有分量的上游；前缀反向使用该完整上游，并与后缀的共享物理参数梯度相加。checkpoint 状态足够继续前向，却不保存过去全部参数导数。前缀梯度仍需要保留或重新计算前缀 tape。

新实现由初始队列和 chunk 强度序列重建每步 queue，没有保存 L 份完整队列。可变前向状态为 O(M+d)；反向记录为 O(LM+L+d)，局部核工作区为 O(M²)。它没有因此获得恒定空间的全历史 BP。

对只读取 rho/J/count 的目标，全边界平移给出边界梯度和为零。同步执行 `mu+=kappa, b_n+=kappa*t_n` 还给出

\[
\bar\mu+\sum_n t_n\bar b_n=0.
\]

若目标包含 u_b*b_N，这两个右端分别为 u_b 和 u_b*t_N；任意终态边界上游不能与零不变性门混用。

## 6. checkpoint 与数组预算审阅

checkpoint 使用完整 binary64 值的 JSON roundtrip、固定字段集合、重复键拒绝、内容散列、模型身份及源/运行库版本身份。restore 不执行状态推进；校验后重建只读数组。源身份包括 state/transition 及前向核依赖；它没有绑定反向代码，因此属于前向恢复合同。

`execution_id` 当前绑定 Python、NumPy、SciPy 版本与源文件，不包含硬件、BLAS 实现或线程配置。它不能被描述为跨任意硬件的逐位执行保证。内容散列也不是来源认证或可达状态证明。

`advance` 在创建大历史和核前检查按 M、d、L 计算的命名数组估计；没有在 inference 模式保存 density history。输入 heights 的复制、checkpoint 文本解析、解释器/库缓存及调用者同时保留的其他 tapes 不受该命名数组预算约束，代码的预算说明已经排除了后一类。不得把预算解释为进程 RSS 的硬上限。

## 7. 守恒和因果范围

当前映射保持原未修正 aggregate 的局部吸收/存活分解、空间截断与非负检查；端点通量梯形 count 和密度总量不是连续过程的精确全局概率分解。不能由本工作宣称 active+refractory 逐步精确为 1。

状态没有保存 cusp 历史，不能直接恢复 sparse-cusp profile。延迟 d、dt、节点、权重和接受/拒绝分支不参与本次导数。

若下一步边界由全部单元当前状态生成，再同步推进，得到明确因果离散反馈。若边界依赖同一步尚未计算的 J，则需联合隐式求解。分布状态反馈也不自动等于带相关噪声的内生边界样本路径 SDE。

## 8. 正式资格结果的独立复算

复算脚本 `independent_recompute.py` 只读取已保存数据并做数组/标量计算，没有导入被测求解器，没有重新生成轨迹。记录保存在 `INDEPENDENT_NUMERICAL_REVIEW.json`。原运行前后 14 个冻结源/协议文件摘要一致，当前文件也匹配这些摘要；保存协议与原协议逐字节相同。

| 检查对象 | 原记录数量 | 独立复算结果 |
|---|---:|---|
| 与旧 aggregate 的 J、density、count 一致性 | 4 | 最大绝对差 1.11023e-16 |
| 恢复切点、队列历史与继续推进 | 19 | 所保存 seam 状态及拼接 J/count 的最大差 1.11023e-16 |
| 冷态全部物理及边界坐标差分 | 8 | 120 个标量比较，最大差 7.84155e-10 |
| 合法暖态与参数的混合方向差分 | 8 | 最大差 9.63818e-11 |
| 完整状态上游跨 chunk 累加 | 19 | 最大差 4.44089e-16 |
| 平移及 drift/slope 恒等式 | 4 | 均达到冻结阈值 |
| 与旧 J/count VJP 的兼容性 | 4 | 最大差 4.44089e-16 |
| 队列/梯度删除负对照 | 3 | 均明显偏离正确结果 |
| 接口拒绝回执 | 9 | 异常类别、消息及测试源码一致 |

上述共 78 条原记录，其中 69 条属于可从存储数组或差分 stencil 复算的数值记录。9 个拒绝项只核对已保存回执与已阅读源码，没有将其描述为再次独立执行的拒绝测试。

checkpoint 复算额外按旧全窗的原始密度、J 历史和逐段梯形面积检查了每个切点的状态，逐个核对内容摘要。原资格代码的 `array_equal` 检查数值相等；本复算还对 19 个保存状态的 JSON 重新序列化/解析，按 `uint64` 位模式核对全部 binary64 字段，均一致。恢复后终态 density/queue 未单独存原始数组，其一致性仍依赖原运行保存的误差记录；没有声称从缺失数组重新构造了该部分证据。

负对照分别得到：擦除前向 queue 后 count 差 0.208010；跨 chunk 删除 density 上游后最大梯度差 1.18924；删除 queue 上游后最大梯度差 2.02495。这证明仅保存当前边界或只传边界梯度会改变本次有限映射；不能据此推断任何给定任务的最终误差。

正式资格覆盖 flat、hump、alternating 及不应期超过观察窗口四个固定案例，首次释放附近的 d、d+1、d+2 seam 被覆盖。暖态方向采用相对于正密度/队列的扰动，保持合法状态约束；冷态固定零前缀没有当成独立自由坐标差分。任意终态线性泛函的普适性来自第 3 节逐步链式法则，有限面板是实现检验。

结论：本次固定有限求积的状态恢复与全状态伴随证据可以采用。全历史常量空间 BP、连续极限正确性、全局概率质量守恒、cusp 重启、内生随机边界网络与实际任务加速仍未由本资格解决。

