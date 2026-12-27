# Q24 网格误差与 cost-share profile 的最小源码接合

## 1. 审阅结论与范围

已完整读取固定提交 4360c6b04695c4ccacdfff88ecb46327f96b202c 的 RATIONAL_MARGIN_AND_GRID_TRAINING_ZH.md。
原文 blob 2eacbab49acf06391793d41e8de2e5072e58f9ca，8839 字节，SHA256 a9ed263715c90117222f4b44ab2e3830ba4089c29f2cf5a2b2310b9b1b7c0973。
在原文明确的固定系数、统一 B、真实成本正性和舍入几何前件下，第 5 节目标、梯度、凹性和 no-op 分离成立。

本增量只有三个可加载源码：原 FLOORED_CV_ARITHMETIC.js、新 GRID_PROFILED_TRAINING_VALUE.js、派生 GRID_PROFILED_FW.js。
前者原字；后两者没有执行。
warm-bracket 包 702d40b936c1ddd38b7000c73fe6c2c94f8af55e 保持原字，没有原地修改。

这里只提供模型接口、可审求解器派生和四个小解析案例提案。
没有新 checker 执行请求；尚未为网格目标运行独立资格。
这不是一次 Q24 参数更新，也没有模型、样本或 NDU 数值结果。

## 2. 原理论前件的精确作用

实际参数 theta 在 Q24 网格，原 exporter 返回同一系数；单行动作分数还经历原三次 RNE。
原 side 无 clip 改变、control bias 留在第三次 RNE 内时，量化误差每行动至多 3/2 tick。
若末端动作分数也有原 clip headroom，delta=3/Q 可用于错误指示的平方 hinge 上界。

平方正部损失是凸 C1，梯度 Lipschitz，不需要处处二阶可微。
每项光滑常数 4||phi||²/tau² 的推导正确。
对 whole-theta，D=3204，逐坐标 RNE 误差给 ||e||<=sqrt(3204)/(2Q)<57/(2Q)。

新的 eta、q 选择不能让 B 暗中变成候选相关量。
B 必须在本次所有允许 q、固定组内 law 和新 batch 上统一控制 ||Ybar||。
Rg>=sqrt(mhi) 控制当前真实梯度；源码只验证数值关系 Rg²>=mhi，不验证原统计校准事件。
eta_max 还须来自 eta B+rho 对原参数域及需要的 score headroom 的统一几何保证。

原文分析的是未投影的 theta−eta Ybar 后逐坐标 RNE。
如实际流程另加投影、裁剪参数或修正更新，须另外证明，不能只用本 rho 吸收。
源包未实现这些实际更新操作。

## 3. 固定成本与内部有理系数

新输入沿用 A、l、n、m_lower、m_upper、L、eta_max、tolerance、initial_q、limits，增加：
k0、B_bound、rho、R_g。

输入 c 明确表示每次样本的成本上界 bar c_i，不是已经加过 k0/n 的值。
内部计算 effective_c_i=bar c_i+k0/n。
由 sum q_i=1，
n*sum q_i effective_c_i = k0+n*sum q_i bar c_i。
每次 active 点核验这一恒等式，避免固定成本重复计入。

bar c_i>=0、k0>=0，派生 effective_c_i 必须严格正。
N<=4、n<=64，原外部分数字符串 24 字符与分子/分母 32 位帽不变。
所有新原始字段也使用同一个 parseInput。

r=m_lower−L*B_bound*rho、C0=R_g*rho+L*rho²/2 及 effective_c 全部由原计量有理四则运算内部产生。
不把这些派生结果转字符串重新送入外部 parseInput，不提高外部位宽。
内部仍遵守原 reduced 2048 / intermediate 4097 位和原算术/GCD帽。

L>=0；这是原文已经明确的线性退化边界。
原父 joint evaluator 只接受 L>0，因此不能直接把 L=0 塞入父 evaluator。
新模块显式处理零曲率，旧模块的准入和旧数据都不改变。

## 4. 模型恒等式与梯度

令 c=effective_c，d_i=1/c_i，B_i=A_i c_i，D=(n−1)m_upper。
H=d·t，q_i=t_i/(c_i H)，z=eta H，
F=sum B_i/t_i + D/H。

active 保守界为
Delta_grid=eta*r−L*eta²*(sum A_i/q_i+D)/(2n)−C0。
模型同时计算原 q 形式和 cost-share 形式，并精确验证
Psi_grid=Delta_grid/(k0+n*sum q_i bar c_i)。

令 a=r/n、b=L/(2n²)、kappa=C0/n。
Psi_grid=a z−b z²F−kappa H。
减去仿射项不破坏 joint concavity。
固定 z 的梯度为
g_ti=b z²(B_i/t_i²+D d_i/H²)−kappa d_i，
g_z=a−2b zF。

r>0 且 L*F>0 时，
z*=min(eta_max H, rn/(L F))。
L*F=0 时选择上 cap，不除以零。
profile 梯度仍为 g_t+eta_max*d*g_z；interior 的 g_z=0，cap 切换点也连续。

模块对 r<=0 的 active profile 另外使用下边界 z=0，梯度为 g_t，不错误地加负的 cap multiplier。
派生 solver 在完整输入验证后可直接选择 no-op，因此正常这条捷径不需要求 active profile。

## 5. 独立 no-op 是真实语义，不是数值修补

active 公式在 eta=0 时通常为 −C0 H/n。
这只是用统一 rho 得到的保守非零更新公式；不能冒作原参数完全不动的真实值。
真实 no-op 不采样、不改变参数，其已知改善下界是 0。

源码 baseline 的 evaluation 为 exact_no_op，decision 为 no_op。
它可以携带初始 q/t 的审计描述，但没有给该 t 上的 active(z=0) 指派 0 值。
只有严格更好的正 active 值才替换 no-op；相等时保留 no-op。

当 r<=0 时，所有 active 项非正，故并入 no-op 后的最优保证恰为 0。
返回的 analytic_no_op 记录是代数证明分支，profile_attempts 为 0，history 不伪造一个已评价点。
结论仅是这个保守界未证明正下降，不代表实际任务不能学习。

即使 r>0，舍入常数也可能使 active 最大值为负。
linearOracle 同时返回 active_upper 和 max(0,active_upper)。
只有后者是并入 no-op 的全局上界；父代码的 active upper>=0 断言不能移植。

这里的负 active 比值只是搜索代理值：用成本上界作分母成为实际每成本下降下界，需要 Delta_grid>=0。
严格正 incumbent 才可作为更新提案；no-op 保证最终下界非负。输出的上界只包围该代理保证的最优值，不上界真实任务可获得的改善。

## 6. 求解器最小派生

GRID_PROFILED_FW.js 从已封 warm 版本派生，只改：

- 入口、schema、错误类与工厂名称；
- 输出明确 grid-corrected conservative guarantee scope；
- r<=0 的完整准入后 no-op 证明分支；
- 保存 active_upper，同时累计与 no-op 合并的 upper；
- incumbent 只在严格更优时替换，避免零 active 值替换真实 no-op。

lineSearch、同点同方向缓存、原比较顺序、标准 gamma=2/(k+2)、8 次更新、12 次二分、失败前缀和所有原算术帽原字。
缓存 objective key 现在来自完整新 publicInput，包含 rho、B、Rg、k0 和所有派生系数。
不同网格目标不能误用父缓存；缓存仍只存在于本次 solve 内。

当前点可以有负 active 值，它不等于已选择的 no-op 值。
候选 lower 至少 0；upper 为所有已接纳 union upper 的最小值。
若 upper-lower<=tolerance，得到的是保守保证最优的包围，不是真实训练或 NDU 的最优性。

## 7. 四个小解析案例

PROPOSED_ANALYTIC_CASES.json 的四个输入和期望是手推提案，尚无执行：

1. 非零 rho、active cap、固定 k0：单分支 r=61/16、C0=65/512、eta=1/4，full cost=2，最大保证 359/1024。
2. r<0：r=−1/8、C0=17/128，active 最大值 −17/128，独立 no-op 为 0。
3. r>0 但舍入惩罚占优：active eta=1/2 的最大值 −1/2；active eta=0 为 −5/8；no-op 仍为 0。
4. L=0、两个不同成本、非最优初点：profile 为 H/4，梯度为 (1/4,1/12)，初值 1/8，最优 q=(9/10,1/10)、eta=1/2、值 5/24。

第四例检验仿射成本惩罚的跨坐标梯度，避免所有检查都只有单分支而漏掉该项。
这些 rho 是可解析的保守半径示例，不是实际 3204 个新参数测得的舍入误差。
rho=0,k0=0 的父目标退化是公式恒等式；本次没有重跑父九个案例来生成重复实际。

后续独立 checker 应从 q/eta 形式验证值、导数、成本、no-op 分离、全局上下界和所有返回前缀。
现有 warm checker 不能不改语义直接验本目标：它把每个候选都当 active profiled 点，尚不识别 no-op 与负 active upper。
本包没有把这部分未实现接口标成已通过。

## 8. 执行前必须保留的真实边界

同轮系数已经固定、pilot 与新 batch 分离、whole-theta 梯度无偏/二阶矩与成本上界有效，都是外部统计合同。
源码只优化给定有理系数，coefficient_bounds_verified 固定 false。

实际成本必须正；一个正的成本上界本身不能证明实际成本非零。
no-op 作为单独已知 0 改善选择处理，不能把 0/0 成本比值当成经过验证的随机效率。

实际参数的原 C、clip headroom、8个typed Reader、selector、风险和递归 NDU 仍需实际接合。
这些操作在本包为 0；actual_parameter_rounding_verified 固定 false。
本包无执行请求、无重试、无新参数拟合、无原实验重放。
