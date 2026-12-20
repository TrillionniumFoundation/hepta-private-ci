# 固定 W=0 的共享策略头：三起点有界构造

状态：PREPARED_NOT_EXECUTED。SOURCE、INPUT、PROCESS 已冻结；ROOT 是唯一启动者。作者只写源、读保存数据字段并核字节，未执行/导入/AST/编译本源，未求候选、训练、采样或运行模型。

## 1. 这是共享头的真实子类

保留固定 677d 生成器、原八请求、原 32 个 κ、公开历史与 chance 核。令原 5×22 policy 矩阵 W=0，仅五个 bias 可变，则所有72个决策发生使用同一概率 q。已保存各节点 mask 四词均为1，五动作合法；不使用 context 标签选择不同策略。

对 p∈P19={p≥0,Σp=1,p_i≤19p_j ∀i≠j}，有 p_i>0。令

    q_i=(1+11p_i)/16,
    ell_i=log p_i−(log max p+log min p)/2,
    b_i=atanh(ell_i/1.5), W=0。

则 softmax(1.5 tanh b)=p。该构造满足所有原115词的实数 box4：|ell_i|≤log19/2，而 log19<3tanh4，故 |b_i|<4。无需由任意逐节点表反推共享参数，也没有把外 P21 可行误作共享头已可行。

充分界完全可用有理 Taylor 论证：e^8>Σ_{k=0}^4 8^k/k!=297>199，所以 tanh4>99/100。又 e^3>Σ_{k=0}^8 3^k/k!=89641/4480>20，且 e^{3/100}<1/(1−3/100)=100/97，因此 e^{297/100}>97/5>19。于是 log19<297/100<3tanh4。这里不以未验证的小数常数代替定理。

本程序只输出精确 q,p 与上述 bias 表达式，不计算 log/atanh、不输出假称正确的 F32 权重。实数可实现、实际 F32 权重实现、64位细票接口和实际 Torch 完整法则分别是不同验收层，后面三项仍未知。原 D16 Hamilton 也不是本次 q 的执行语义。

## 2. 四变量精确二次质量问题

取 x=(q0,q1,q2,q3)，q4=1−Σx。对每个请求，root occupancy 是 u_(0,b)=q_b；第一动作 a 的两个等机会后继各有 reach=q_a/2，因此 u_(a,±,b)=q_aq_b/2。八请求均按此同一个 q 构造完整360维 u。

将该 u 直接代入固定原 MATRICES（SHA 2e1cb8291c3f1f41fc80e581801d106eca3645c997f2d63ad281a408bdf01a79）。每个普通质量余量 F_quality u−κ 是四变量二次式；原24个 normalized A 行也成为二次式。先在 Fraction 中展开、合并、居中，再将系数转成 float 给提案器，避免对两个接近1的浮点期望相减。保存15个单项式顺序及全部32/24组精确系数。

目标只为找到可行共享头，不计算或优化 CE/NDU：最大化共同 τ，约束 A_i u(q)−d_i≥τ，其中 d_i 为固定 binary64(1e−10)/s_i 的精确有理值。原32行 κ 不变；原8个 text 行在展开后必须恰为零，多出来的正数值 margin 不施加于这些 exact-support 行。

P19 在线性 q 坐标内为20行 304q_j−16q_i−18≥0，其边界给 1/14≤q_i≤29/46。搜索使用前四坐标上述范围与 τ∈[−2,2]。有限搜索未找到不证明此子类不可行，更不能证明完整115参数类不可行。

## 3. 冻结的三个起点与数值提案

顺序固定：uniform q=(1/5,…,1/5)；保存71个节点共同票表 [3,2,2,3,6]/16；根耦合已保存精确 primal 的八个 root q 平均。第二个只是起点，不叫原完整 baseline；程序另核 P08_25 根确为 [3,2,3,2,6]/16。第三个只借保存表形成起点，不导入或重跑旧 LP。

对任何给定 q，必要时沿 uniform→q 的同一线段修入P19。设线性 slack g_k，t*=min(1,min_{g_k(q)<0}g_k(uniform)/(g_k(uniform)−g_k(q)))。若 t*<1，再乘(1−2^-40)，形成严格内移；否则 t=1。这个修补仅保证概率域，绝不假设它保持质量可行，全部32行在修补后另算。

每起点一次 scipy.optimize.minimize(method='SLSQP')，最多80迭代，ftol=1e−12，提供目标及全部44约束的解析 Jacobian；没有数值差分、autograd 或模型反传。官方接口依据为 SciPy1.17.0 文档 https://docs.scipy.org/doc/scipy-1.17.0/reference/optimize.minimize-slsqp.html 。数值 success/状态/迭代轨迹完整保留，但不作为验收依据。

源使用 q4=1−Σx 的二次多项式直接求导，包含 q4 的所有链项。二次重复指标 i,i 的导数累加两次。24个约束的 τ 导数为−1；20个 ratio 行的 τ 导数为0。搜索不引入质量均值的1/8，不把每请求约束平均弱化。

## 4. 精确后验与结果解释

三个起点及三个正常返回点共最多6个候选，顺序固定。正常返回的前四 binary64 值用其准确整数比表示，第五个由1减准确和得到，之后做上述P19修补。逐候选独立由完整360占用量核全部232E、1800条非质量F、32质量F，再比较直接矩阵计算与二次多项式值完全相同；同时核24行 scale×normalized_margin=raw_margin、scale×d=固定δ64。

分别报告 original_floor_feasible 与 exact_binary64_margin_feasible，列出全部原质量余量、归一余量和 τ。最佳索引仅按最终精确 τ 取最大；若所有候选失败，结果为有限菜单未找到，不输出不可行或全局最优证明。即使找到，仍只证明固定保存法则下的实数 W=0 子类存在；不会宣称 Torch、F32、细票抽样、部署或一般 NDU 已实现。

## 5. 有界资源与出版

CPython3.12.16、numpy2.3.5、scipy1.17.0；-I -B -u。单进程单CPU affinity、nice≥15；六个 BLAS/runtime 线程环境量在导入 numpy 前置1，不把它们称作实测线程数。无外部watchdog/cgroup。CPU工作25秒、封存28秒；RLIMIT_CPU30/31，墙工作40秒、封存43秒，45秒默认SIGALRM；AS512MiB、FSIZE1MiB、NOFILE64，继承限额只收紧。

最多3次 SLSQP、240次迭代 callback、1200次目标调用、1600次约束fun/jac合计调用；最多750000次显式 Fraction add/mul包装。后者不是全部构造、除法、比较或SciPy内部指令计数。输入值512位、合成有理值4096位、临时整数8192位；4输入总618180B，单输入≤1MiB、联合≤1MiB。

新输出仅 ADMISSION、POLYNOMIALS、NUMERICAL、CANDIDATES、RESULT、RECEIPT、MANIFEST 七件，单件≤1MiB、合计≤4MiB；exclusive创建、完整写入/fsync/读回，输入末端完整SHA后像核。任何数值、资源或出版问题保留 primary status/reason/counts 及已有前缀；完整菜单须 normal exit0 和七件闭合。没有结果预填，也不抹去先前 raw/normalized 训练及所有失败记录。
