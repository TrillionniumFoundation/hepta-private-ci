# 三预算 NDU 占用流规划

真实输入固定为既有 E6 第一世界396节点、437边、833个精确概率标量。策略域是完整state+fee上的随机Markov策略，不能称为159权重可实现。旧global_eta是无约束J最优，support_safe是更强支持域；本实验解决原mean/CVaR/calls预算。

## 一、阈值覆盖

合法状态动作占用流x满足Bx=e_root、x≥0；B每列在源节点为1、在后继节点为负转移概率。r为终止收益期望系数，h_eta为终止时max(-R-eta,0)的期望系数，非终止动作两系数为零。因此mean=rᵀx、calls=1ᵀx。

固定eta解max (r−5h_eta−.01·1)ᵀx−eta/4，约束−rᵀx≤−m0、20h_etaᵀx≤c0−eta、1ᵀx≤n0=7及流守恒、非负性。CVaR95(L)=min_eta[eta+20E(L−eta)+]；有限分布至少在一个损失原子取最小值。92个费用产生276个不同端点{f−1,f,f+1}，覆盖所有策略支持。

任一固定eta可行策略满足原预算，其LP目标≤真实J。任一原预算可行策略在其CVaR最优端点对应LP中可行，目标恰为J。因此276个LP最优值的最大值就是该随机策略域的原三预算最优值。可行域是阈值多面体的并。数值infeasible不能作证明；仅eta>c0可由hinge≥0严格排除。

## 二、精确对偶上界

令A=(−r;20h_eta;1)、d=(−m0,c0−eta,n0)、c=r−5h_eta−.01·1。最大化对偶为min y_root+dᵀz−eta/4，y自由、z≥0、Bᵀy+Aᵀz≥c。将求解器对偶的实际binary64值精确转Fraction并clip z≥0，计算epsilon=max_j[c_j−(Bᵀy+Aᵀz)_j]+。

调用预算整行为1，因此把z_calls加epsilon即逐列精确dual可行。严格上界为y_root−m0*z_mean+(c0−eta)*z_risk+n0*(z_calls+epsilon)−eta/4。这针对原精确系数，不信任solver tolerance或成功标签。

无对偶项保留旧固定无约束Q48上端点，成功项可与它取min。该继承依赖明确为可信旧证据，不是本轮独立重证。旧global_driver.py逐eta调用scalar_oracle.solve_eta，以完整精确Fraction Bellman递推得到answer.root，再保存score=answer.root−eta/4。其POLICIES.private.json被本轮727420字节SUPPORT_INPUT整个SHA绑定。新代码核276eta顺序；不重跑旧DP。全域上界取所有未严格排除项的上界最大值。

## 三、精确候选重建

精确基本占用流的正动作数≤正访问状态数+3，否则存在保留流及活动预算等式的双向非零扰动，违背极点性。非负转移保证正访问集合外的流行不再限制正列。因此每状态取一个默认动作后，基本解至多有三个额外正动作自由度。实际数值支持先检查k≤3，不假定浮点输出必满足。

把k个额外动作流作为变量，按DAG传播；默认动作流=总流入−其余动作流，所有x成为k变量的精确仿射函数。枚举k个活动预算，解至多3×3有理系统。逐项检查x非负和全部预算，奇异或不可行则拒绝。

导出pi(a|s)=x_sa/sum_a x_sa，零访问节点补STOP；独立从该实际概率策略前向重算完整(R,N)PMF，检查占用流与重建值逐项有理相等，再重算mean、CVaR、calls、J。终止tick=t对应N=t+1；每条输入边都核tick严格加一。

另一个预先固定的Q40概率舍入候选也经过完整精确PMF门。它不保证至多3个随机自由度；该上限仅属于基本解定理和精确活动预算重建。任何预算违例都拒绝，包括小于一个浮点ulp的违例。

## 四、执行与结论

276eta各提交一次LP。按严格上界排序最多资格32eta；若剩余成功项上界距已有可行下界≤1e−8，可停止资格。未资格或未决项仍进入全域上界。报告L≤J*≤U与gap；只有精确U=L才允许严格最优结论。若旧support-safe仍最佳，明确复用而不冒称新改善。

候选完整策略先持久化并核身份，之后才数值读取归档independent law；不重选，此law不是新留出。旧E6/global_eta/support_safe PMF只读复用，不重跑DP或Actor。记录实际Python/NumPy/SciPy/HiGHS版本；固定highs-ds算法，执行云端合成接口资格并独立Fraction核验，不在结果后选择版本。

仍需独立完成159参数可实现性、跨世界与总体风险、Pocket4质量、完整HIA执行。求解器接口依据：https://docs.scipy.org/doc/scipy/reference/optimize.linprog-highs-ds.html 。SciPy minimization marginals先取负，再由合成资格和精确对偶检查验证方向。
