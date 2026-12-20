# 共享头根耦合：单个严格余量外松弛

## 范围与必要界

本提案固定原677d生成器、8个保存根状态和原95899的32个条件期望底线。仅考察原115个actor参数在逐词box[-4,4]内的精确实数语义。保存F32特征作为精确二进制有理输入；没有给Torch浮点求值的统一误差界。已有P21逐根可行点、已完成span排除和训练负结果均保留。

令 a(f)=Wf+b、ell=1.5tanh(a)、p=softmax(ell)、q=(1+11p)/16。对任意同一组共享参数和两个特征，逐行box给 ||a(f)-a(g)||∞≤4||f-g||1；tanh为1-Lipschitz，故logit差≤6||f-g||1。softmax第j坐标的梯度L1范数是2p_j(1-p_j)≤1/2。沿两个logit之间线段积分得到

    |q_j(f)-q_j(g)| ≤ (11/16)(1/2)6||f-g||1 = (33/16)||f-g||1.

八个根的remaining/mask六个词相同，所以右侧只需h16差。根reach=1，q_j=u_root,j。因此每对根c<d、每动作j有两条线性必要行：

    u_cj-u_dj ≥ -L_cd， u_dj-u_cj ≥ -L_cd， L_cd=(33/16)||h_c-h_d||1。

共28×5×2=280行。此处没有利用hidden context标签给策略额外输入。相同公开/actor输入的既有alias义务仍全部保留。

子节点reach r_s,r_t由根动作占用决定。它们的正确必要式是 |u_sj/r_s-u_tj/r_t|≤L_st；正reach时清分母为 |r_t u_sj-r_s u_tj|≤L_st r_s r_t，通常双线性。不能把它改成根式的占用差约束。本提案不增加这种未经证明的子节点线性行。

## 已保存数据给出的理由

SAVED_ROOT_COUPLING_INSPECTION.json只从固定FEATURE_CONDITIONS与已完成v3 GLOBAL_CERTIFICATE提取JSON，以独立BigInt分数作28对、140坐标比较。28个L的最小值约0.11541392985054699、最大值约0.32115029436135956，均严格小于P21坐标最大差242/425；现有逐根LP见证有31个绝对坐标差超过L。完整有理数保存在JSON，以上小数仅显示。它们只证明该见证被必要界排除，不证明新可行域为空。该检查没有运行任何solver、模型、exp或log，也未重做39,681项旧数据核。

原baseline的根分布最多相差1/16，低于上述最小界；所以baseline仍满足所有新增行。源码还会在完整原矩阵和新行上精确复核这一点。原32κ可行性与正δ64数值门继续分开。

## 最小新求解

新源只按SHA加载已冻结ef915的函数定义，旧main、one_root和旧8次求解均不调用。准备函数复用原实际矩阵准入及原quality预条件。单个新LP有360个非负occupancy和1个自由τ；232条E、2112条F（原1832加280）、24条A。只求同一binary64_margin_counterpart，原κ、δ64、s与归一化均不改。

目标仍max τ，Eu=b，Fu≥f，Au-τ≥d。新增行耦合八根，所以不再取八个独立最优值的min，更没有1/8平均质量。一次SciPy1.17.0 highs-ds，time_limit25秒、maxiter10000、线程1、parallel=false、原1e-9数值容差；不重试或调参。浮点status仅提案。

Primal先在每根用20个自由坐标重建全部flow/alias，然后对全360向量采用同一个baseline混合系数t，并同时检查360个非负项、全部2112行F。分别按根混合不能保证跨根新增行，因此没有沿用逐根选点。t可能为0。最后τ=min24(Au-d)，只有全部精确门通过才作为下界。

对偶采用y自由、z和lambda非负、sum24lambda=1，w=E^T y-F^T z-A^T lambda≥0；上界B=b·y-f·z-d·lambda。原quality预条件(F_q-κW_c)/s回原行时，z_q=z_tilde/s，对该根9个flow y各加κz_q。数值三个marginal均变号，clip后全部y/z/lambda共同归一。

新增280行按F格式保存，其rhs为-L；因此对偶目标贡献为+Lz，不应误写为负。每根取epsilon_c=max(0,-min该根45个w)，rootflow加2epsilon_c、8childflow各加epsilon_c。它不改变新F；所有列增加[1,1,1,1,2,1,...,1]epsilon_c，上界精确增加2sum_c epsilon_c。源码在全360列和目标上复验，不只引用推导。

输出primal/dual导出向量逐项512bit；全局B允许既有4096bit内部界，因为不同根range分母求和不再有单根512bit保证。临时整数8192bit、受控分数操作1,000,000门保持。上界本身在4096bit门内；超限UNKNOWN，不借数值状态补结果。

## 执行与解释

单进程沿原CPython3.12.16、numpy2.3.5、scipy1.17.0、单CPU affinity、nice≥15、CPU工作35秒、RLIMIT软40/硬41秒、wall工作50秒/默认OS alarm58秒、AS512MiB。没有cgroup或额外外部watchdog声明。8输出、单件1MiB、联合8MiB；完整输入/输出SHA和namespace回读，primary诊断在publication失败后仍保存。作者只准备与只读分析，未import/AST/运行新旧solver。

若精确下界≥0，只证明这个更紧外松弛有正门可行表，仍不证明共享115参数存在。若精确上界<0，则排除该固定feature/box的精确实数共享头满足当前exact δ64门；实际浮点门还需其误差界，不能直接套用。若只有负下界或正上界则保UNKNOWN。上下界相等才报告该外LP闭合。P19内点或真正共享拟合属于后续独立方法，本次不执行、不预设成功。
