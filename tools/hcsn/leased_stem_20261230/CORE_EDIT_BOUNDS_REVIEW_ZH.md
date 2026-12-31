# 同配置、同 theta 谱的核心参数编辑界：独立审阅

## 1. 已完成的数学审阅

已完整阅读理论作者通过两条消息提供的最终十节证明，并复核随后补充的合法配置及游标前提。不是仅根据摘要作出判断。随后已实际全文阅读本地 `CORE_EDIT_BOUNDS_ZH.md`（341 行），确认 LaTeX 转写及两处前提补强正确，内容 SHA-256 为 `3e8e9c38a4ef6ed42342c779898ff3d2a4c85c1faec0d2650668157656441908`。此版本第 10 节仍明确新增数值面板待验。所对应冻结 model.py 的 SHA-256 为：

`9a43c839ee50747c1157ec40f3a5eb969a3ab822f1e8d7de2ee4f64bd91f484b`。

**数学结论：显式单步参数扰动递推、共同范数、多步预算、同谱 theta 及容差域扩展均成立，未发现尚未解决的代数或逻辑错误。** 两项表述补强已由作者确认采纳：显式列明 `0 < dt_min <= dt_max < infinity`、有限正速率谱；回执游标同步还要求共同旧 cursor 等计数元数据相同。

范围只含 input projection 及各层 drive/time/gate/out 的实际存储矩阵与 bias 改变。配置、输入编码器、核心公式、r、RMS 正则量、内部时长区间、theta rates/混合权重、离散更新规则及 readout 相同。比较理想实数映射在同事件、同旧数值状态上的一步差，不授权把旧 State 改 core_id 后迁移至新版本。

选定执行环境曾离线；恢复后已实际核对原工作目录和冻结模型摘要不变。本审阅没有修改模型，也没有重跑旧 native 实验。新增脚本及数值结果的审阅状态见第 6 节。

## 2. 单步递推逐项核验

输入 x 属于 `[-1,1]^32`，旧 renewal 状态属于 `[0,1]`。矩阵无穷范数是最大绝对行和。记 `eta=rms_eps>0`，`R=sqrt(d)/sqrt(eta)`，`s=dt_max-dt_min`，Delta 表示新减旧。

### 输入与 RMS

`h_1 = ||Delta W_in||_inf + ||Delta beta_in||_inf` 正确。输入无穷范数上界是 1，矩阵行和已经包含 32 个输入坐标，不应重复乘输入维数。

RMS 满足 `||R(H)||_inf <= sqrt(d)` 以及全局差分界 `R*||Delta H||_inf`，故

`u_i = min(R*h_i, 2*sqrt(d))`。

这里归一化向量的幅度界是 sqrt(d)，不是 1。

### preactivation

对 `a in {drive,time,gate}`：

`n_i^a = min(||W_i^{a,old}||_inf, ||W_i^{a,new}||_inf)`；

`Gamma_i^a = sqrt(d)*||Delta W_i^a||_inf + ||Delta beta_i^a||_inf`；

`p_i^a = n_i^a*u_i + Gamma_i^a`。

逐站取较小原矩阵范数是合法的：使用 `W_new*Delta U + Delta W*U_old` 或 `W_old*Delta U + Delta W*U_new` 两种分解，参数差项有相同幅度界，再取较小完整上界。这个 min 不能误搬到需要覆盖两版动力学的公共 Lipschitz 常数里。

### 同旧状态的 flow、gate、mix

`t_i = s*min(1,p_i^time/4)`；

`e_i = min(1,(81/32)*p_i^drive+t_i)`；

`g_i = min(1,p_i^gate/4)`。

常数 81/32、时长速度界 1 及 sigmoid 常数 1/4 均与前一整网证明一致。两版从同一个旧层状态出发，不应再添加自身旧状态差；低层参数变化已通过 h_i 进入。min(1,...) 来自两个理想新状态均在单位盒，不是运行时修改状态。

mix 的坐标范围是 `[-9/4,15/4]`，所以

`m_i = min(6,6*e_i+(15/4)*g_i)`。

### out 与 residual

`h_{i+1} = h_i + |r|*(n_i^out*m_i + (15/4)*||Delta W_i^out||_inf + ||Delta beta_i^out||_inf)`。

恒等残差 h_i、out 矩阵自身变化项和 out bias 变化项均已保留。对 out 同样可用两种分解取较小原矩阵范数。逐层归纳给出

`D_Z(w) <= max_i(w_i*e_i)`。

去掉所有域 cap 仍是合法但更松上界，应分别记录。若 w_1=1、其余 w_i<=1，盒直径已经给 D<=1；饱和 1 时没有优于该通用直径的状态预算。相同参数使递推全零。

## 3. 公共范数与多步预算

两版分别使用已有 A/B/T/V 公式计算 L，逐项取 `L*=max(L_old,L_new)`，再由同一个 `K*=max row_sum(L*)`、`rho=exp(-dt_min/2)` 生成一套 epsilon、w、q。这同时覆盖两版。先取各站矩阵范数最大值再构造 L 也安全但更松。

两个固定核心、相同外部事件序列、同一范数下：

`d_n <= q^n*d_0 + (1-q^n)*D_bar/(1-q)`。

同初态时 `D_bar <= (1-q)*B` 是加权状态预算 B 的充分条件。普通 max 预算 B_inf 则须保留权重最小值：

`D_bar <= (1-q)*w_min*B_inf`。

极小 w_min 会使该预算非常保守，不能把加权数值直接称作普通状态坐标的实际容限。

多版本仅在整个相关版本族共用同一 w/q 时可使用几何卷积。若逐轮重算 epsilon，范数已变；转换至少计入 `max_i(w_new_i/w_old_i)`。逐版分别收缩不等于无限编辑自动共享同一预算。

## 4. Theta、离散字段和输出范围

同谱、同旧 Q、同 elapsed 下，旧记忆项抵消：

`e_theta <= gamma(elapsed)*e_L`，

`gamma(elapsed)=max_j(1-exp(-rate_j*elapsed))`。

全允许时长上界 Emax 可用 `gamma_bar=1-exp(-rate_max*Emax)`。elapsed=0 合法且该次 theta 编辑差为零。若 theta 权重不大于末层权重，联合单步 D 不超过同一套权重下的 renewal D。

联合逐事件 q<1 仍需要外部 elapsed 统一正下界。追加 theta 块并重选联合权重后，须用新权重重算 D；内部 dt_min 正下界不能替代外部时长条件。

main 的 replayed-feature 示例还将 memory rates 乘 1.3，明确不在本次同谱定理适用域。本审阅不扩展到 rate 编辑。

相同旧离散状态、计数元数据及同一事件下，core 参数编辑不产生新的 receipt 或 receipt_cursor 差。这不等于不同 receipt 初态可收缩。身份字段仍不同，Owner 的版本、重放和事务规则仍适用。

D 只度量 renewal/可选 theta 连续状态。只改末层 out、out bias 或 gate 时，所有 e_i 可以为零，状态 D 为零，但最终 hidden/readout 可能改变。最后 hidden 不反馈下一事件，这不是遗漏项；不能把该 D 写成输出或任务保持预算。

## 5. 容差与真实数值边界

扩大盒 `[-zeta,1+zeta]` 上：

`C_zeta=max(81/64+9*zeta/64,3*(1+zeta)/4)`；

`time_speed=1+1.5*zeta`；

`e_i=min(1+2*zeta,2*C_zeta*p_i^drive+time_speed*t_i)`；

`M_zeta=15/4+6*zeta`；

`m_i=min(6+12*zeta,6*e_i+M_zeta*g_i)`。

out 参数差的幅度系数同步改为 M_zeta，RMS/preactivation 界不变。公共 A/B 也需用对应 zeta 公式，重新生成 L、w、q。只修改 D、沿用单位盒的交叉常数不足以证明扩大盒的多步结论；作者最终稿已经同步处理。

符号不等式不等于普通 F64 计算的每个数都是向外舍入认证上界，有限样本也不能证明全域 D。若两版分别有认证单步实现误差 eta_0、eta_1，且共同域等前提成立，实现差可用 `D_bar+eta_0+eta_1`；当前没有宣称这些误差预算已认证。

## 6. 实现与结果审阅状态

数学完整十节及两项补强已审阅通过。最初本地执行通道离线时，core_edit_bounds.py 与 CORE_EDIT_BOUNDS.json 尚未落盘或执行，实现人员已明确确认。随后 root 核验了 HeptaRuntime 另一个配置执行入口，并委派在隔离目录恢复固定源码、生成实现和运行少量 CPU 探针。

截至本记录初稿，尚未读取新增实现或实际结果；不能将计划写成执行，也不沿用旧环境的 model/runtime 身份冒充新环境身份。待实际文件就绪，将补记准确读取范围、源码与结果摘要、数值检查及剩余限制。本审阅不重复实现人员的 CPU 探针。
