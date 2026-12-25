# Selected-only 语义坐标 LHS：目标、偏差与比较合同

状态：SOURCE ONLY；未 import、未生成uniforms、未加载数组/模型、未运行资格或训练。旧六fit的坐标β₀下降不能代替全参数trace下降，本方案不预设降低方差或提升CE。
固定基源：source_review/baseline_9；OCE、模型、critic、费用、固定标准化坐标不改。新增采样合同、无额外score baseline适配及可选choice计时；训练/资格另行冻结。

## 1. 随机化合同与边际

K∈{1,2,4,8,16,32,64}，正式候选K=4；Q=2^52，N个输入。语义坐标c依次是initial_token、actor_step0、唯一text_refinement、actor_step1。
对每个(input,c)独立均匀排列π_{input,c}∈S_K，对每个lane独立jitter J∈{0,…,Q/K−1}：
\[
C_{i,k,c}=\pi_{i,c}(k)(Q/K)+J_{i,k,c},\qquad U_{i,k,c}=(C_{i,k,c}+1/2)/Q.
\]
iid_grid直接独立均匀C∈{0,…,Q−1}。LHS对任一固定lane，π(k)均匀于K层且与J独立，所以C恰均匀于全部Q格；不同语义坐标使用独立随机化，该lane的坐标联合law与iid_grid相同。lane之间相关，绝不是K个iid路径。
真实PRNG为固定Torch CPU Generator；数学均匀/独立性是该随机算法理想随机原语的合同，不是有限抽查或安全性结论。每input/coordinate都实际生成自己的randperm，不能重复一张表。
公共输入和参数固定，网络无跨lane归一化、共享dropout或隐藏随机性；每条路径只依赖自己的四坐标及当前公共状态。沿所选历史归纳，单lane路径边际相同。共享确定encoder图只累加相同函数的梯度，不引入随机依赖。
early STOP丢弃未用坐标；T在step0或step1都读取坐标2，actor第二次总读坐标3。不得按实际调用次数、活动行压缩次序或路由重新编号，否则可破坏条件law。
rollout仅新增uniforms[N,4]。uniform模式要求mode=sample，禁止generator/forced/greedy并存；使用原始input row索引取坐标。旧sample、forced、greedy的概率和RNG调用顺序保留。

## 2. OCE部分梯度原样保留；LHS禁用iid LOO

令θ包含encoder/generator/actor，c为更新前独立critic槽，γ=5，R为完整费用后的原reward，ℓ为原token+actor logp。
\[
w=e^{-\gamma(R-c)},\quad A=(1-w)/\gamma,\quad
G_\theta=w\,D_\theta R+A\,D_\theta\ell .
\]
所有state/confidence/cache链仍live；w/A在model surrogate中停止梯度。critic目标仍是c−expm1(−γ(R−c))/γ，R对critic停止梯度。两个loss完成求导之后才更新参数。
即使lane相关，均值的期望仍为单lane期望；不要求iid。但原iid leave-one-out baseline依赖当前lane，所以不得搬入LHS。
实现把reward/logp[N,K] reshape[NK,1]，critic.repeat_interleave(K)，再调用原oce_from_paths。K轴变1使额外score baseline严格为0；平均仍是1/(NK)，原direct/score与critic部分梯度都保留。不把偏导误称共享live critic复合目标总导数。
反例：K2，Bernoulli p=1/2，LHS使两lane结果相反，score为−2/+2，OCE score系数为0/1/2。零baseline均值恒为1/2；把另一lane系数当LOO后两项都为1，均值1，已经有偏。系数可由γ1、固定奖励c与c+log2实现。
原selected_iid_loo继续用旧torch.multinomial+原iid LOO，作为强基线；主因果比较是iid_grid_zero与lhs_grid_zero，二者只有跨draw耦合不同，不声称与旧multinomial逐路径或RNG一致。

## 3. 有限格点及浮点边界

所有(c+1/2)/2^52中点均可由binary64精确表示，严格落在(0,1)。这只说明中点构造，不说明它等于连续uniform。
quantile_choose使用p.detach().cumsum，再除最后累计值，按计数U>=CDF选择首个CDF>U的类别，返回原log_softmax的选中logp。非法mask的p=0不能被选中；正概率CDF区间舍入为0、NaN/Inf或非法U必须失败，无floor。
API接受有限U∈[0,1)以测试CDF边界；uniform_table实际只产生上述严格开区间中点。该API不自动证明任意调用者提供的uniforms服从声明law。
两个grid臂单lane有限格点law相同，但一般不同于原categorical p。正CDF宽度也可能没有任何中点；例如第一类概率2^-54，小于最小中点2^-53，实际grid无法抽到它。不能把“正区间未消失”说成有限格点全支持。
给定精确实数CDF，某一类别的格点质量误差≤1/Q；m类的TV可保守界为m/(2Q)。四次顺序选择总单lane误差可用各条件核TV和界，但实际F64归一化/CDF舍入另有误差，没有建立统一界就不填成0。
原logp保留意味着只声称理想连续uniform+精确CDF下的OCE无偏公式；有限格点/F64实现不是原law精确无偏，也不是这个分段常数格点law的精确解析score梯度。forced replay资格只核同一实际叶的数值/梯度链，不抹去上述区别。

## 4. 方差不能从边际推出

\[
\operatorname{Cov}(\bar G)=K^{-2}\sum_{k,l}\operatorname{Cov}(G_k,G_l).
\]
边际相同只固定k=l项，交叉协方差可正可负。K2、两坐标各分半，令h=“两坐标落在同一半区”的指示。LHS的第二lane同时翻转两坐标，所以h₂=h₁，Var(mean)=1/4；iid2为1/8。这是明确的方差上升反例。
不能由某β坐标、scalar reward或仅对角线外推全参数trace/PSD改善；Adam的更新/收敛还依赖历史状态。实际训练结果全量保留，主比较不预设成功。

## 5. 资格与后继训练草案

独立Fraction资格拟枚举Q4、K2、两坐标：LHS每坐标2排列×2² jitter=8种，联合64；iid四格点变量共256种。分别枚举单lane边际、条件相关、相关LOO偏差及上述方差阴性例，不调用Torch sampler构造答案。
Torch资格应检查尺寸/允许K/精确中点/每input每coordinate分层、实际Generator状态恢复、CDF左右边界、非法值及正支持区间消失；保留有限grid缺陷反例。
模型资格只执行所选路径，不调用tree：target-blind生成后才score；实际选叶转换为forced历史，在独立同参数模型/critic重放，比较全部model/critic梯度及费用。另对旧38测试做必要公共路径回归。具体有限数量/容差在执行前另冻结。
拟9fit：seeds7103/8207/9301，3arms=selected_iid_loo、iid_grid_zero、lhs_grid_zero；600步、同512训练输入、batch32、K4、同初态和每seed批次，lr保持θ1e−4/actor3e−4/critic1e−3。合计5400更新、691200部署路径，训练encoder共享次数/真实调用另计。
uniform表生成和每次multinomial/quantile选择分别计时；forward其余、backward、gradient checks/Adam、日志/保存及整loop单列。choice计时是可选观测，不改变选择；额外调度和计时开销也留在总wall。
完整初末CE/quality/OCE gap用原冻结evaluate离线诊断，其tree成本不能藏进稀疏训练收益；无新holdout。checkpoint保留参数、Adam时钟/矩、sampling RNG、完整批次与cursor，负差、较慢或未降方差均报告。
以上仍是候选，资格/训练均须根代理审阅、发布、精确回读及单独授权；本阶段没有科学执行。

