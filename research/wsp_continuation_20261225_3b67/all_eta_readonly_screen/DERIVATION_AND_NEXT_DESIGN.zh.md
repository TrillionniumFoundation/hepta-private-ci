# 从既有全 eta 证据缩小共同策略问题

本文件是已经保存结果的只读推导，以及下一步的有界方法设计。没有新 LP、DP、PMF、模型调用或候选。新 `screen_saved_eta.py` 只绑定旧证书来源并逐项比较 Fraction；完整 276 项映射保存在原 `RESULT.json`。它没有重新证明或重算旧 Bellman / dual 证书。

## 1. 真 CVaR 问题怎样分解

原有限图的所有终端损失都属于 `S={fee-1,fee,fee+1}`；396 个 fee 节点去重后共有 276 个候选 eta。任意策略下的实际支持是 S 的子集。有限分布的 CVaR95 最小化表示

`CVaR_i = min_eta H_i(eta)`，`H_i(eta)=eta+20 E_i[(loss-eta)+]`

总能在某个 S 中取到最小值。因此真正全 eta 的共同策略问题，可以由 eta0/eta1 的有限对子覆盖，但这不要求实际执行笛卡尔积求解。

若一个共同策略相对两个 law 自己的根 SUBMIT_0 都有严格正 J 增益，则 primary 必须严格改善。取该策略的一个 primary 最优 eta；它在这个固定 eta 的原 primary 三预算问题中可行，固定 hinge J 等于真 J。因此任何已验证的该 eta primary 上界，都约束这项正改进。

## 2. 完整 276 项筛选与来源

旧 `ETA_RESULTS.json` 长 211708 字节，SHA256 `6e9afe587a976495c70c8731d7e5e3f6fb0266d1110f60c5153abdacb18ee026`。它保留每个 eta 的原 numerical status 和 `rigorous_upper`，不能把 status=2 单独解释为数学不可行。

原受约束源码 SHA256 `3cfd20f6e31ba7ec4f6c59f91e0f9f5eaa291ce0033e614492309ab633d7f76b` 的 run 循环明确采用：先取上游无约束 Bellman score 的 Q48 上端作为 prior_upper；若数值成功并有有限解，再取它与原 Fraction 验证的 repaired dual 上界之较小者；数值未解决则保留 prior_upper。

上游来源不是新假设。固定 support archive 内 `POLICIES.private.json` 为 311451 字节、SHA256 `86ec45ee9613cdbb31fdc0bc40a1ca8aafc12bd6f631c39f6490995f2c3bc30c`；原 `PREVIOUS_RESULT.private.json` 为 80115 字节、SHA256 `1e8455c3439b7307f9e2eec1e0e4daa2973262cef6054b0d84eb93aa9142e9df`，记录 276 项完成和 global eta 无约束最优性验证，并绑定同一个 policy family。只读脚本逐项核对 ordinal、eta、上游 score、Q48 到 Q64 的精确有理转换、旧 upper 的来源，以及源 fee 图生成的完整 S。

筛选不使用展示浮点数。对旧 upper 取其 Q64 上端 `Uceil_i/2^64`，再与本次原 Fraction 字典中的精确 primary 根基线 B0 比较；这样只会向保守方向放宽旧上界。另由 H_i(eta)>=eta，eta 超过原风险 cap 时直接不可行。

| 分类 | 数量 | 证明来源 |
|---|---:|---|
| eta 超过风险 cap | 84 | H_eta>=eta；不依赖数值 status |
| primary 上界不超过 B0 | 184 | 原未解决求解保留的 Bellman Q48 上端 |
| primary 上界不超过 B0 | 7 | 原 Fraction repaired constrained dual |
| 仍可能 primary 正改善 | 1 | ordinal 184，eta0=1 |

全部 268 项 fallback 与 8 项 repaired dual 都逐来源核对。表中 184 个数值 unresolved 条目不是丢失或假装求解成功；它们被已保留的无约束严格上界排除。完整映射还保存每项原 JSON pointer、原 upper SHA、精确差值和排除原因。

结论：任何严格正的全 eta 共同增益都必须可以选择 primary eta0=1。secondary 尚只能按同一个支持集与风险 cap 筛到 192 个 eta：184 个小于 1（最大约 0.47），一个等于 1，七个大于 1 且不超过约 1.05。后七个显示值为 1.00625、1.0125、1.025、1.0375、1.0425、1.04375、1.05；实际计算仍使用原 Fraction。

本次 U11 证书已经覆盖 (1,1)，其固定 hinge 共同 gain 上界约 1.6559e-14。其余 191 个 secondary eta 尚未重新核对新的共同 dual 或求解。由已有 primary 全 eta 证书，完整问题仍有安全区间 `[0,约0.0005254113018061092]`，不能把它提前改成约 1.66e-14。

## 3. 首选：复用现有 dual 作一个无 LP 的精确筛选

这是一项待另行冻结的后续计算方案，本文件没有运行它。

保留 U11 原已验证的完整 dual、原 1469 列 slack、所有源概率和五个终端残差。primary eta 固定为 1，仅把 secondary eta 从 1 改成 t。设 secondary risk dual 为 w_R、secondary gain dual 为 w_G，二者非负。令

`c=20*w_R+5*w_G`，`k=w_R+w_G/4`。

对终端 state-action j，令 `h_j(t)=E_1[(loss-t)+ | state,action]`，continuation 的 h 为 0。原 U11 的 x 列 slack 精确变化为

`Delta s_x = c*rho(state)*(h_j(t)-h_j(1))`；

五个缺陷叶子的 z 列变化为

`Delta s_z = -c*g_leaf*(h_j(t)-h_j(1))`。

其余系数不变。risk RHS 改动为 -(t-1)，gain RHS 改动为 -(t-1)/4，所以 dual RHS 总改动为 `-k*(t-1)`。自由 tau 列仍精确等于 1。

将修改后的每个 x/z slack 全部精确重算，令 `r_t=max(0,-min slack)`，向原 `sum(x,z)<=8` dual 再加 r_t。重新核全列后得到

`U(1,t) = U11 - k*(t-1) + 8*r_t`。

这是一个可直接审计的 upper 构造，不使用数值优化，也不生成 policy。它可能很松；不能因结果不理想改 dual 后隐瞒先前值。对 192 个已曝光 t 预声明单次完整扫描，记录每个原来源、修改量、r_t 和 upper。再与已知 primary gain upper 取 min。若某上界不超过 0，可排除该对子对严格正增益的贡献；若所有对子上界都很小，才可形成真正全 eta 的共同 gap。未排除项继续保留。

候选资源建议：一个 CPU、原 65536-bit Fraction 上限、60 CPU / 90 wall 秒、最多 192 次 retained-dual 证书变换、0 LP/DP/PMF/policy。该预算需在实施源码和协议完成后另审；不能把本设计视作已经通过全部 eta。

## 4. 分位数 cuts 能排除不相关的固定 eta policy

只有 eta 真正最小化 CVaR 表示时，才需要它覆盖全 eta 最优策略。必要且充分的次梯度条件为

`P(loss>eta) <= 1/20 <= P(loss>=eta)`。

这些尾事件的概率对终端占用是线性的：primary 使用 x，secondary 使用 `rho*x-g*z`。因真实共同 policy 能提升成原 z=t*pi，给外放松加上两个 law 各自的这两条条件不会丢失真正全 eta 最优策略。不能用这些 cuts 声称任意外放松 z 已经是共同 policy。

primary 必须 eta0=1。对 secondary，若 t<1 的最小值提供了超过本次 (1,1) 上界的增益，必有 1 不是它的 minimizer；对应 `P1(loss>=1)<1/20`。t>1 分支则有 `P1(loss>1)>1/20`。用于外上界时可将严格号放宽为 <= 或 >=，得到两个封闭的尾概率分支。等号或平坦 VaR 区间不能被错误排除。

若 retained-dual 筛选仍留下区间，先检查这些尾分支能否与 primary 分位数条件、三预算及 primary 改善相容。任何新 LP 都应是根据已保留的严格 upper 排序、有限预算的上界精化，而不是默认执行剩余 192 项。每个未处理对子必须继续带着原安全 upper；总体 upper 是全部未排除对子上界的最大值。

## 5. 区间版参数上界和候选修复的限制

对一段 secondary eta 区间 [lo,hi]，h_j(t) 单调不增。因 c>=0，x 列 slack 最小值在 hi，z 列 slack 最小值在 lo；dual RHS `U11-k*(t-1)` 的最大值在 lo。因此可用这两个端点的最坏列 deficit 构造整个区间的一个安全 mass repair，不必逐对子重建全部大矩阵。这个 bound 是上包围，宽区间可能很松；对子或区间划分须覆盖完整已筛支持集，不能丢掉失败/未处理项。

后续若确需新候选，不能直接照搬本次固定 eta1 的 root lambda 修复。q0 的真实 CVaR=1，但在 t<1 时 H_q0(t) 可能超过风险 cap；原“基线在固定 hinge 预算下可行”的前提此时不成立。一个合法后续方案是先固定唯一候选、各算一次原 law PMF，再在其与 q0 的解析混合上按完整有限损失支持枚举 CVaR 的分段线性区间，精确求预算可行 lambda 集。这需要独立证明、次数与选择规则冻结；本轮既没有实现也没有运行。

无论采用哪条路线，均不修改原 law、不将 tiny residual 置零、不新增可观测 law 标签，不把单世界结果当跨世界或真实 checkpoint 的质量结论。
