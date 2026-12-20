# 独立 exact-real Phase II v2 执行合同

状态：READY_FOR_ROOT_REVIEW_NOT_EXECUTED。ROOT 是唯一科学 launcher 与 Git ref writer。本分支明确独立于未知 H stage，不覆盖或替代原 v1。

## 源与固定输入

optimize_two_stage_ndu.py 为655行、34,321 B，SHA256 e18a59e375bac7a386f5ea7351b0f321ccb157599fbe9789d5e602f678ac717a。首8,999 B等于冻结原伴随定义。INPUT.json已绑定7份存在的保存输入：原ZIP、原index3候选、原质量多项式、独立核验REPORT与FINAL、原80-bit R、保存catalog reader。所有身份已由作者静态原字校对；作者未导入候选、运行AST、compile、求解器或模型。

catalog reader只调用unpack_bundle、admit_catalog、masses。其保存原ZIP、73叶support、32κ、Q32净终值、费用、7组公开filtration与Hamilton整数基线均重新准入。不调用reader的main、Torch import、forward、encoder、generator、BP或采样。

## 固定菜单与验收

原index3是唯一初值。mean随后implicit各一次SLSQP，每次maxiter80、ftol1e−12；两者共享整个进程25 CPU秒/40 wall秒总预算。第三profile recursive_mean_variance只评估，不对三个profile平均优化。

根/子各4个log(p_i/p_STOP)，总8自由度。数值提案softmax合法；P15按latent p约束，不能用q ratio替代。返回点精确归一、必要时uniform→q射线修复，再考察固定13个index3→proposal的λ=1到1/4096。每个完整前缀对全部32原κ行与24追加实施缓冲行核端点及凸二次内部顶点；不是只核端点。

γ=原index3 τ/16，δ64为原binary64 1e−10的精确值。强化约束只用于本次搜索，原κ不变。TV缓冲推论须对每个context分别成立且quality support固定。不能将8输入混合TV界当成逐context界。

每个profile从index3和合格菜单按binary64目标选择一次；随后精确包围，不因区间不分离再换候选。4策略为index3实数law、固定原Hamilton16 law及两profile候选；12个精确profile cohort、96个root、768次原R.aggregate。mean/MV精确有理递归，implicit沿用原80-bit二分与单调包围。候选J下端超过参考J上端才有严格改进。

Hamilton16只是固定参考law；v2不推断整个Hamilton执行类属于box4连续类。F32、fine64、部署接受均未闭合。未来upper只覆盖固定核box4精确连续类，使用原κ必要矩阵，禁止含δ64、γ或tau附加行。

## 资源与输出

Linux CPython3.12.16，-I -B -u，NumPy2.3.5、SciPy1.17.0。与v1相同工作CPU25s/wall40s、封口CPU28s/wall43s、RLIMIT_CPU30/31s、AS512MiB、FSIZE1MiB、NOFILE64、CORE0、alarm45s、单核affinity、nice≥15、六线程环境1。没有cgroup或独立watchdog。START在stdlib imports后，非解释器出生时刻；R.START只设该START一次，原R100秒守卫不改。

最多900个numeric cohort、57,600次局部binary64 R、1,200个fun/jac调用、2,400个constraint调用、160次callback、26条射线；精确12cohort/768 R。固定两方向×两步长×两profile梯度检查，共8条。CHECKS/工作计数不等于科学样本量或全部native操作。

stdin≤32KiB、单输入≤2MiB、联合≤6MiB。8输出单件≤1MiB、联合≤4MiB，exclusive写、fsync、全文读回、postimage及exact namespace检查。MANIFEST不含自身。只有ROOT实际正常exit0且8件完整才可报告完成；准备件不是成功结果。

错误保留原prefix和primary状态，未知资源结果不当作数学否定；不换起点、不增预算、不删除负结果。PROCESS.json提供具体exec_command_request，INPUT.json已完整；作者不执行它。原v1字节、未知H作业身份及其尚未提交的science状态不被修改。
