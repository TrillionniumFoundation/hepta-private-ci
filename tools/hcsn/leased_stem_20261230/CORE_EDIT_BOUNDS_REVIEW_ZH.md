# 同配置、同 theta 谱的核心参数编辑界：独立审阅

## 1. 已完成的数学审阅

已完整阅读理论作者通过两条消息提供的最终十节证明，并复核随后补充的合法配置及游标前提。不是仅根据摘要作出判断。随后已实际全文阅读本地 `CORE_EDIT_BOUNDS_ZH.md`（341 行），确认 LaTeX 转写及两处前提补强正确，内容 SHA-256 为 `3e8e9c38a4ef6ed42342c779898ff3d2a4c85c1faec0d2650668157656441908`。初次审阅的该版本第 10 节记为待验；后续真实执行与更新稿见第 6 节。所对应冻结 model.py 的 SHA-256 为：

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

## 6. 最终实现与真实结果审阅

已全文读取最终 core_edit_bounds.py（275行），SHA-256为 `caf2ccd5c5582d5af56124e9167dac494f315d64e4e15668951b2671d9719c87`。完整解析 CORE_EDIT_BOUNDS.json（145638字节），SHA-256为 `84489f0d1730c4f81f66baee449b58f28a9d6a324128024ad352e1630226c269`，检查全部5个profile、25对样本、6组显式输入/旧状态、theta逐模式数据、共同范数、实存参数变化、版本身份及13项源文件摘要。13项摘要均与本地固定源码匹配；重新汇总全部25对残差比较均在记录的1e-11诊断容差内，样本输入/状态/elapsed均在声明域内。本审阅没有重新调用模型forward。

另独立调用HeptaRuntime权威process_status确认 desktop job `1a2c9d0f3d5-13a23-2c4` 为 succeeded、exit_code=0、output_complete/output_durable=true、terminal_publication_confirmed=true，无超时或取消。故本项已从最初离线待验，推进到真实执行的有限面板。

环境为Python3.12.3、NumPy1.26.4、SciPy1.17.0、x86_64，共50次真实Stem.step。实际runtime为 `bbb2c364cfd59bd5c2943387a8b9c80496a61577617849f0220a7d57d3903506`，基准model为 `94682b1ca318d7478693736781bbe53e66cece471ca3b3a57002ab3568871c23`，基准core为 `9b25debdb6117eee32d0ce80c65195a9a1d6c7fa8c6acbc2ba126a13a83a4f84`。这些是新环境独立身份，没有冒用旧NumPy2.3.5运行记录。

### 源码审阅发现与修复

初稿误给out站点记录RMS式preactivation_drift，虽然主D递推已正确使用mix。审阅指出out输入为mix而不是归一化U；作者已删除不适用字段，并记录正确的 `branch_drift_bound=n_out*mix+(15/4)*delta_W+delta_bias`。最终源码已实读确认修复，主公式没有被改坏，此项不再待办。

same_domain明确固定config、编码器、backend、theta rates/weights及readout，并将此面板限定到关闭exact_receipt。实存F32变化另有materialized_delta记录；随机种子只生成合法测试状态/输入，不生成赋权或拟合D。共同L取两版逐项最大，D传播用逐项较小原矩阵范数，两种用途没有混淆。theta按每模式gain单独比较，没有把zero elapsed误报为联合严格收缩。

### 实际数值与解释

| profile | 共同加权D公式值 | 样本最大加权renewal差 | 样本最大普通renewal差 |
| --- | ---: | ---: | ---: |
| unchanged | 0 | 0 | 0 |
| micro 1e-8 | 0.0009556163591550818 | 5.9871896496e-8 | 6.9897679034e-8 |
| micro 1e-6 | 0.07669371347940591 | 5.9869047512e-6 | 6.9900837666e-6 |
| authored core only | 1 | 0.3050145441 | 0.3050145441 |
| last out bias only | 0 | 0 | 0 |

每行内部采用其同一公共范数；不同行权重可能不同，不能直接比较D数字评价方法质量。五个汇总检查均为true。两个微小编辑第二层e均被域上限截到1；对应普通max长期表达式约7963.58和639123.66，均远超单位盒直径，不能据此声称已获得实用小漂移预算。authored大编辑的未截断加权D约58.7858，截断后为1，主要是盒直径信息。

末层out.bias负对照的连续状态实际差为0，hidden差为0.08838834764831845，readout差为0.014513150063803939。这是在完整consumer上执行的状态/输出范围区分，不只是代数例子。

### 更新后的证明文件与完成边界

已复核 CORE_EDIT_BOUNDS_ZH.md 更新后的第10节，其383行版本SHA为 `1333578e1100efacb4397fb27796863933abda5f04b5c0b1ceeff8374b30224d`。新增环境、身份、结果、保守性说明与实际JSON一致。JSON仍绑定运行时的原数学正文SHA `3e8e9c38a4ef6ed42342c779898ff3d2a4c85c1faec0d2650668157656441908`；随后只更新证据状态和术语，文档已说明这一时间关系。

结论：显式实数D推导、对应实现和有限真实forward检查可合入。该执行不构成IEEE全域舍入认证，不是多步经验恢复时间测试，也不证明所有旧任务或输出保持。此次面板尚未采用后来讨论的更紧RMS常数，不能将该改进算作本面板已验证结果。
