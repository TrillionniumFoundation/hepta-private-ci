# 有限联合动态控制实现合同 V1

状态：SOURCE_ONLY_UNRUN。新候选尚未调用风险求解、isqrt、H 逆、native、模型、训练或 provider；没有更改已有六个静态 portfolio 算例及其实际结果。

## I1. 冻结对象与完整状态

本参考冻结一个有限模型，不从旧边际或训练损失反推联合 law。状态为 State(context, progress, budget, remaining)：固定任务标签、各模态有限整数进展、整数物理预算、真实剩余决策 tick。完整笛卡尔积状态全部枚举且有明确 STOP 值，最多 4096 个状态。

真实文字/声音/图像/视频 encoder 要接这里，必须证明映入同一状态的所有完整历史，对每个合法动作的下一状态、随机费用、终止和预算更新具有相同联合 law，或给主证明 F8 的统一误差界。digest、特征维度、当前访问样本或分类准确率都不证明充分性。本版本不实现真实 encoder，不把未知模型误差填为零。

连续动作 a 在完整 simplex 中分配资源。每步 fresh shared latent H 有冻结权重；给定 H 后所有模态成功事件条件独立且同时生成，最多 2×2^4=32 个联合事件。这不是按 a 随机只选一个模态。成功概率为 base+rate*a_m；已完成模态的本步成功概率为零。

同一事件产生下一 progress、整数 physical_charge、下一 budget、下一 remaining，以及相关的 utility_cost。物理 charge 不随连续动作产生连续预算；utility_cost 可为动作仿射函数且与输出相关。继续要求预算覆盖全事件表最大 charge，所以合法域是整个 simplex 或空集，不借当前零概率事件偷减物理保证。一般动作相关可行域需要另给可行网格；本包不适用于任意薄面多面体。

源没有 age、reset 或 first-passage 随机时间，不能据此宣称旧 HCSN 触边过程满足合同。persistent hidden latent 若不把完整公共 belief 放入状态，通常也不能使用本有限状态模型。

## I2. 目标、时钟与费用

事件内 Y=gamma*W(next_state)−cost；先对完整联合 P 求 \bar F，再加 delta*reward，最后经过 H^{-1}。H(u)=(1+delta*rho)u+delta*lambda*logcosh(u)。STOP 和 remaining=0 直接取 stop_values[state]，不多过一层 H。

Profile 为所有状态共享的冻结参数。本实现允许 beta=0、lambda=0、gamma=0，要求 delta>0、lambda>=0、m=1+delta*(rho−lambda)>gamma>=0、reward<=0。全部 STOP 在 [−B,0]，0<=B<=8，且
(m−gamma)B>=Cmax−delta*reward。
这保证同一完整不变盒。B<=8 是有界 logcosh 参考的实现范围，不是主理论限制。有限时域可以放宽收缩前提，本版本保留较窄公共盒条件。

目标是对每个初始条件分别递归后，按固定非负初始权重取均值；不是对整个 episode 终端 law 一次求风险。详见 OBJECTIVE_IDENTITY_ZH.md。内层 q 是风险对手，不是生成概率 P、资源动作 a 或执行时要采样的分布。

预声明 utility cost 是模型定义的费用单位，不是假装已测得的 MAC/秒/硬件费用。在线规划、setup、失败和重试的现实费用仍需独立接入同一目标。输出明确 actual_planning_cost 未测量/未纳入；它不能直接宣称真实部署净收益。

## I3. 源模块与完整计算

finite_joint_kernel.py 验证精确 int/Fraction 元组、全部概率顶点、非负费用、物理整数预算及所有转移仍属于固定状态空间；生成完整 simplex 网格和统一 action TV/cost 常数。

simplex_reference.py 保持已审原字节：8690 B，SHA256 0045a3b3df2e31ba2161b18caf85257308f825071db402f16f82e67ac876838a，来自完整 source packet 1bef117e6d1493a7deac94bfad6e0e05528515df。它仅解决固定 law 的内层 q，不是外层资源最优算法。

interval_h.py 用正项 cosh 级数、atanh 对数级数和严格尾界包围 H，再用 m 下界包围逆。有限预算未达到明确宽度则抛错，不把浮点点值或未收敛区间当准确根。

finite_backup.py 的公共完整入口为 plan。它先验证完整状态/STOP/初值表，再逐 remaining 递推所有网格动作与 STOP。底层 backup 只供这条已验证调用链使用。每次记录 full P、真实 next_state、同事件 cost、上下 continuation、两个完整风险原件、H 包围及结果；不代用 a·V。

所选动作按最大下界，完全相等时先 STOP，再按冻结网格序。另用该策略自己的后继值完整递推一次；selected_with_optimal_continuation 与 fixed_policy_value 明确区分。不能把前者当已实现的策略价值。

## I4. 连续动作与全局意义

对完整 continuation 盒，D=gamma*B+Cmax，
K_D=D+beta*D^2/2。
固定表给
L_P=max_m sum_h w_h*abs(rate_hm)，
L_C=max abs(fee_rate)，
L_Q=(K_D*L_P+L_C)/m。
这里 reward 不依动作，故 L_r=0。TV 使用半 L1 约定。

L_P 指共同 (h,bits) 原子空间上的概率 TV；本参考在固定原子时 T 不依动作。连续 utility cost 的变化由 L_C 单独控制，不能声称其 push-forward 联合概率 TV 也自动等于这个 L_P。若真实 T 随动作硬跳，必须另给完整转移模量或分区模型。

分母 N 的完整 simplex 网格有 L1 覆盖半径不超过 min(2,M/N)。每步覆盖 a_cover=L_Q*radius；有限 remaining 的累计误差 E_0=0，E_n=a_cover+(gamma/m)E_(n−1)。对同一完整模型，continuous_optimum<=grid_optimum+E_n。

代码分别保存网格最优包围 [L_grid,U_grid] 和所选策略真递归值包围 [L_pi,U_pi]，故
continuous_optimum−V_pi <= min(0,U_grid+E_n)−L_pi。
这是定义的有限模型内部的全局动作/反馈比较；不依赖 p(a) 下通常已失效的静态凹性，也不要求每次点处求出梯度。真实 encoder/law/cost 误差若存在，须另接主证明 F8，不能从这里的精确合成表宣称它们为零。

## I5. 预声明两例、四拒绝及实际工作计数

FIXED_MENU.json 固定两例，顺序不能更改：

1. direct_stop：同一四模态/双 latent 表，horizon=0，完整 48 状态。所有值直接 STOP；预期没有风险或 H 调用，初始值精确 −1。
2. two_tick_joint_feedback：四个 binary progress、budget 0..2、remaining 0..2，共 144 状态；64 个可继续状态。完整分母 1 simplex 网格有 4 动作，全部联合事件照常生成。最多 256 个网格 backup 加 64 个所选策略 backup，即最多 320 backup、640 风险调用。实际所选 STOP 会减少第二类调用，原计数必须真实报告。

两个案例共 192 个完整状态行。H 的 lambda=1/4，rho=delta=gamma=1，beta=1/4，reward=−1/64，B=1；概率、费用、所有输入及顺序由 finite_fixture.py 完整冻结。每次 risk 使用 32 位 radical 包围，所有状态值向外舍入到同一 dyadic 精度；不宣称这些机器精度值等于精确根。

四个拒绝只检查真实接口前提：latent 权重未归一、非整数物理 charge、不满足公共收缩盒、缺失 STOP 状态。缺失 STOP 必须在首次风险/H 前拒绝。未识别隐藏历史之类语义缺口不是可由这四个测试自动检测的输入错误。

本菜单不要求选出正提升，也不要求某个预设小 gap；粗网格可能只给很宽的全局上界。它只资格化完整受控联合核、正确递归目标和严格包围，不补跑更细网格以追求好看结果。

## I6. 此有限菜单何时也确实是原递归 NDU

固定菜单最大费用 Cmax=27/256，故完整 Y 盒宽 D=1+27/256=283/256。beta*D=283/1024<1。对整个 action simplex 和全部 W∈[−1,0]，
qfree_i/p_i >= 1−beta*D =741/1024>0
（仅在 p_i>0 的支撑上取密度）。因此所有阶段 \bar F=F_0，原 F_0 在整个公共盒单调；同样的有限递归最优控制与上界也适用于该菜单的原 square-root 风险目标。这是全盒证明，不是只看一次终点 q flag。

这并不把 beta=1/4 的新合成菜单等同于旧训练不同 profile/数据的结果，也不把递归原目标等同终端一次风险。一般 Profile 若 beta*D>1，代码只报告该充分条件未满足，仍把 \bar F 当明确的新单调目标。

## I7. 留存、失败和执行边界

入口须用 python -I -S -B run_reference.py --out /absolute/new/directory。它先逐项核 source freeze，才把唯一冻结 source 目录加入 sys.path；不移除 -I，不导入 Torch。正常 provider/进程资源 owner 尚未绑定，本包本身不派任务。

全部 BACKUP、STATE、拒绝和完成行按原顺序写入 4 MiB 上限的独立 JSONL 分片；DATA 总预留 22 MiB，最多 6 片。RESULT 另预留 2 MiB，总量最多 24 MiB。原 owner 的源/control/stdout/归档开销还须在正常资源协议里另计，不能把这 24 MiB 当完整 provider 产物预算。容量不足严格失败，不裁去已发生候选或更换菜单。

每片关闭后全文回读核同。失败保存 primary failure、收尾错误、source 前后、已完成计数及 current case；risk_started 未完成时明确 partial work unknown，不能报 0 部分 isqrt。最终 RESULT 写入/读取失败另入有界 stdout，不覆盖原失败。硬杀、整个文件系统失效、stdout 同时不可写并不在 Python 留存保证内。

只有候选成功、源前后相同、RESULT 完整回读、最终 stdout COMPLETE、正常 owner exit 0 和双 EOF/收取原件全部接合，才可报告一次实际完成。源、静态 AST 或原有不同任务的 PASS 都不是本新菜单的执行结果。
