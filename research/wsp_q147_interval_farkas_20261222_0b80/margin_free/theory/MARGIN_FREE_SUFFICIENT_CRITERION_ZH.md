# 旧归一化 Farkas 见证推出零 margin 无解的保守充分判据

## 状态与结论

本注释在未读取新实际 Farkas 求解结果、λ、δ 或日志的条件下写定。仅静读原 `teacher_geometry.py` / `prepare_matrix.py` 与已审区间验证器语义；没有重新构造行、读取 ROW_AXIS、运行数值检查、LP、模型或 DP。

**结论成立：**若旧区间见证的精确下界 δ 与未经剪裁的非负乘子 λ 满足

\[
\boxed{\delta>m\sum_i\lambda_i,\qquad m=2^{-40},}
\]

则将所有 earlier-competitor 的 margin 从 m 降为 0 后，原固定教师、固定坐标方向盒内的**非严格精确仿射动作半空间系统也不可行**。这不需要知道哪些行是 earlier，也不需要保存的各行 scale 数值。判据是充分条件，未通过时不能判零 margin 系统可行。

## 1. 源码前提已核

`teacher_geometry.comparison_rows` 先从固定 parent/reference、保存 H48 和固定终点 Q 字构造 base 与 coefficients。对合法 competitor c 和固定 teacher t，其行是

\[
a_i=\operatorname{coeff}_c-\operatorname{coeff}_t,
\quad b_i^0=\operatorname{base}_t-\operatorname{base}_c,
\quad b_i^m=b_i^0-m_i,
\]

其中 \(m_i=m\) 当 c<t，否则 \(m_i=0\)。只有 RHS 减 margin；coefficients、合法 mask、teacher 均不因 margin 改变。

`solver_row` 的旧尺度为

\[
s_i=\max\{1,|b_i^m|,\max_j|a_{ij}|\}\geq1.
\]

`prepare_matrix.run` 先从固定 teacher 动作与 normalized own edges 构造其正概率支持，再生成全部合法比较行。单行 obstruction 只被记录并参与后续是否启动LP的门；不是删行条件。旧固定矩阵的行集合因此不因本次“把margin降为0”的数学比较而改变。这里不重新生成支持或行。

原变量仍是 \(u\in[0,1]^{147}\)，表示沿每个 parent→reference 参数坐标线段取值，49个Belief词保持原字。它不是整个147维范数球，也不是任意新编辑方向。

## 2. 沿用旧尺度，完整推导

记旧精确归一化系数为

\[
\bar a_i=a_i/s_i,\qquad \bar b_i^m=b_i^m/s_i.
\]

旧字的相邻F64包围给出 \(a^-_{ij}\leq\bar a_{ij}\leq a^+_{ij}\)、\(\bar b_i^m\leq b_i^+\)。乘子λ是保存F64原字所代表的精确非负有理数，不要求其和恰为1。

定义

\[
L_j=\sum_i\lambda_i a^-_{ij},\quad
U=\sum_i\lambda_i b_i^+,\quad
\delta=\sum_j\min(0,L_j)-U.
\]

因为每个 \(u_j\in[0,1]\)，对所有盒内点都有

\[
\sum_i\lambda_i(\bar a_i^Tu-\bar b_i^m)
\geq\sum_j L_j u_j-U
\geq\delta.
\]

现在仅放松 RHS，**继续使用同一旧正尺度 s_i**：

\[
\bar b_i^0=b_i^0/s_i=\bar b_i^m+m_i/s_i,
\qquad 0\leq m_i/s_i\leq m.
\]

令 \(\Lambda=\sum_i\lambda_i\)，则

\[
\begin{aligned}
\sum_i\lambda_i(\bar a_i^Tu-\bar b_i^0)
&=\sum_i\lambda_i(\bar a_i^Tu-\bar b_i^m)
  -\sum_i\lambda_i m_i/s_i\\
&\geq\delta-m\Lambda.
\end{aligned}
\]

若 \(\delta-m\Lambda>0\)，该和对所有盒内点都严格正。然而任何满足零margin所有行的点都使每项 \(\bar a_i^Tu-\bar b_i^0\leq0\)，非负加权和只能≤0，矛盾。因此零margin系统为空。

这个论证使用旧区间下界δ，不把它冒称真实精确最小分离量。即使旧包围很松，只要这个更保守下界仍超过mΛ，结论成立。

## 3. s_i 依赖旧 RHS 不构成问题

正行缩放不改变不等式可行集。放松后的原始行 \(a_i^Tu\leq b_i^0\) 可以合法地除以旧 s_i，不必重新调用 `solver_row` 选新尺度。故 s_i 中使用了 \(|b_i^m|\) 没有循环依赖，也不会改变上述比较。

若另行重新归一化，新存储矩阵、浮点包围和乘子坐标会不同；本判据没有做那件事，也没有把原λ直接当作某个重新编码系统的λ。放松后的 \(b_i^0/s_i\) 甚至可能略大于1；它只在这里作为精确数学 RHS 使用，未重新送入要求旧存储绝对值≤1的解码器。

不知道 earlier 行与尺度时，把每行放松量都用 m 上界是保守的。若实际λ落在later行或s_i较大，判据会更保守，但不会产生假阳性。不读取 ROW_AXIS 的代价是可能错过本来可证明的实例，不能据失败要求重算或另选λ。

## 4. 预先固定的判读规则

只在原实际事件完整成功、原 source/matrix/λ 字身份及区间见证成立之后，才允许使用其已有精确 Fraction 输出 `delta_lower` 与 `lambda_sum_exact` 做一次另行授权的保存结果判读；本文件没有执行该判读。

| 未来原结果条件 | 允许的结论 |
|---|---|
| 原事件失败、缺字段、负λ或来源未闭合 | 不应用本推论，保持原失败/未知 |
| \(\delta\leq0\) | 原margin见证也未通过；无可行/不可行结论 |
| \(0<\delta\leq m\Lambda\) | 只保留原正margin不可行结论；零margin仍未知 |
| \(\delta>m\Lambda\) | 零margin非严格精确仿射系统不可行 |

比较必须是精确有理数，m固定为1/1099511627776；不能用显示float、solver objective或“λ通常归一为1”代替。等号不通过。非负λ且Λ=0时所有λ为0，δ也为0，无法触发该判据。

这只是利用同一已保存见证的加强推论，不新增求解、不修改见证、不缩小样本、不选择第二个teacher，也不回填原验证器的执行结果。

## 5. 能关闭和不能关闭的缺口

若加强判据通过，零margin允许teacher与所有合法竞争者平局，是实际**精确实数**first-legal teacher匹配的更大集合。它仍为空，因此在这个固定方向盒和固定teacher支持上，不能仅靠把2^-40改成更小的非负margin来获得精确实数teacher动作实现。earlier competitor需要严格胜出的真实first-legal条件是该空集合的子集。

以下边界仍保留：

- 分数使用固定存储字的精确仿射点积，不能自动外推到实际F64 48-dot+bias、sigmoid及舍入/tie；浮点误差仍可能改变机器argmax。
- 坐标盒仅覆盖父到既定reference的各坐标线段，不是任意147参数、任意同球编辑或上游表示改变。
- 条件只要求在已固定teacher正概率支持的比较行上实现该teacher；其他政策、相同根收益、其他teacher或更优NDU不因此被排除。
- 不产生任何市场收益、风险或未见世界结论。原强/弱系统都使用相同已曝光177世界的既有约束，没有新验证数据。
- 原正确舍入、仅省略精确零、禁止非零下溢以及来源链仍是区间覆盖的信任前提；本推论不会消除它们。

报告若将来使用本判据，应同时保存原δ、Λ、精确mΛ及δ−mΛ，分开记录原执行与后续保存结果推论；不得只写“原LP status2已经证明所有权重都无解”。
