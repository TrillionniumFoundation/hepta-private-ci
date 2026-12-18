# 经验 joint law 到总体动态 NDU：独立数学审查

状态：只读证明与接口审查；没有新增样本、拟合、模型调用、Rust 执行、旧实验重跑或 H 调用。
最终正文：POPULATION_JOINT_ENTROPIC_ZH.md，Git blob b51cea8aeb903ee71a202fc94aff217abdeb28ad，260行/17964B，SHA256 dcbdf4ce6bc637f93fe5df3deade9d85d81a643851e070b733d0a75fa7834bfb。
先完整读取原稿93f01642的259行，再将最终两处改动逆替换，得到原文逐字相同。
还实际全文读取既有一般误差账本9959c32740f3e41e7429a15c7121851f8e65da6e及Rust core c674248f084d67d5691dde8d0e8f4042ca377ee7。
结论：在正文明确的固定目标、条件采样、总体范围和共同域条件下，统计界、反例与残差传播成立。
本次只闭合条件数学及检查源的静态审查；没有把当前 numerical_error_bound / population_error_bound 的 None 改成数值。

## 1. 最终两处修订

原稿小风险极限遗漏了已定义的截断：b_H在η→0时趋于min(D,D t_N)，只有t_N≤1时才等于D t_N。
最终稿已保留该min；主式(2)与充分样本条件(4)本来正确。
一般z的各坐标误差须同时成立；最终稿明确全部坐标进入union/δ分配，并按实际范数合并半径。
按欧氏L_z使用时，e_z≤sqrt(Σ_j radius_j²)，不能直接拿一个坐标半径替代向量界。
独立文本重放核验：除这两处外，最终稿与已全文审阅原稿相同；没有实验、Rust、样本或预算变动。

## 2. 冻结payoff的置信界

固定η>0、已知总体l≤X≤u，令D=u−l、a=e^(−ηD)、Y=e^(−η(X−l))。
Y∈[a,1]的中心化log-MGF二阶导为倾斜方差，故不超过(1−a)²/4。
两次积分、条件独立相乘与Chernoff优化给每个固定函数两侧误差概率≤2exp(−2Nt²)。
对M个事前固定target union得t_N=sqrt(log(2M/δ)/(2N))；不同节点/函数也可另分配δ_j。
同一联合事件上|mhat−m|≤(1−a)t_N，而m,mhat≥a，故
max(m,mhat)/min(m,mhat)≤1+(e^(ηD)−1)t_N。
取log/η，再用两个CE都在[l,u]，即得正文b_H；没有遗漏1/2或把单侧当两侧。
截断partition区间后由−log的递减性反向映射，式(3)的两个端点方向正确。
对0<ε<D解b_H≤ε得到式(4)的充分N；这是保守充分量，不是最优样本下界。

N须是所声明联合条件law的原始有效重复次数。
样本ID、固定seed、不可变target或count/N合并不会建立独立性。
同一轨迹访问、依据outcome筛选、随机停止和反复看同一银行都不能直接套固定N的IID不等式。
共享随机数可以跨动作相关：若逐动作条件尾界各自成立，union不要求动作间独立，但不能凭展开行数增加每动作的N。
固定任务/节点后再取新样本，或给适用的统一/逐时事件，才是有效替代。

## 3. 自适应target与当前容量内的反例

无原子P与有限经验支持A_N有P(A_N)=0、Q_N(A_N)=1，所以raw TV恒为1。
它不否定固定payoff期望或W1的收敛，否定的是把连续经验表的raw TV当作逐渐变小的量。
连续例C_D=1{S∈D}的经验CE=1、总体CE=0；事后冻结digest不改变这一点。

有限反例也确实落在当前接口容量内：
真后继均匀于16,384个ID，N=1,024，r=0、η=1；
每个样本实现的原子数都≤1,024，完整continuation表也不超过16,384。
取C_seen=1、C_unseen=0，经验CE=1，真实seen质量q≤1/16；
真实partition=1−q(1−e^−1)≥15/16，所以真实CE≤log(16/15)<1/15。
因此每个实现误差都>14/15。
若错误套单个事前target的δ=1/20，log40<4与e<3给t_N<1/16、b_H<log(9/8)<1/8，产生确定反例。
0/1 metric下该类虽为1-Lipschitz，W1=TV≥15/16，所以合法运输界不会虚假给小误差。
本次没有实例化或运行这个反例。

有限预声明类union有效；sup-norm ε-net给2ε+b_H，确实要付两次ε。
正文要求整个类及net的payoff共同满足范围，避免net中心偷偷扩大D。
条件独立校准须冻结C、η、policy/generator/encoder、reward与节点语义；模型选择间接读取当前银行也须计入。
改变decoder/generator导致真实kernel改变后，旧固定P的校准不能自动转移。

## 4. 风险范围与稀有坏结果

式(5)直接由两个partition相除得到：
CE(P_0)−CE(P_p)=η^−1log[1+p(e^(ηD)−1)]。
ηD=16log2、p=1/65535时差恰为D/16；
N≤16,384的全好样本事件概率≥1−Np≥49151/65535>1/2。
确定程序若在那一份相同记录上排除真实坏分布CE，就在该分布上以至少这一概率失效。
必要N≥log(1/δ)/[−log(1−p)]只针对“全好记录上排除该值”的声明，最终稿没有扩大成所有估计器的最优下界。
未知总体尾部不能由观察到的最差样本代替；Q32表示契约也不自动界住原任务的未观测reward。

## 5. W1、维度与统一量词

对共同metric中全局L_X-Lipschitz、共同范围D的X，f=e^(−η(X−l))的Lipschitz常数≤ηL_X。
任意coupling给|Pf−Qf|≤ηL_X Eρ；取inf再用partition下界a，即得正文b_W。
整类共同的范围/L常数使同一个law事件覆盖事后选择的C，这一步无需再逐C union。
StableId本身不提供metric、完整支持或未见状态的C，保留这些接口缺口是必要的。

固定K个cell的TV是2^K个子集上正差的最大值；单侧union已包含互补集合，不必再添第二个2。
同cell共同质量1−TV的成本≤r，其余质量成本≤B；
故先得r(1−TV)+B TV，再放松为r+B TV，并与B取min。不存在漏算一个必须的2r。
事后择网格需另付选择代价；m≥2/ε与N≥2(Klog2+log(1/δ))/ε²确实使两项各≤ε/2。

对[0,1]^d均匀law，任意至多N个支持点半径r=1/[2(2N)^(1/d)]的l_infinity球覆盖体积≤1/2；
剩余质量至少1/2、运输距离至少r，故W1≥1/[4(2N)^(1/d)]。
N≤2^14、d≥16时(2N)^(1/d)<2，所以下界严格>1/8。
这是允许law的几何反例，不是本项目latent内在维数的测量，也不否定单个payoff的Hoeffding路线。
另实际读取[F]原文pp.1–3的定义、Theorems1–2及维数/矩条件；没有据论文名称填入未知自然常数，未声称全篇独审。

## 6. 真闭环与一般NDU的边界

固定η的CE对continuation单调且sup-norm 1-Lipschitz。
action lottery使用联合action/outcome law求CE，一般不等于各action CE的线性平均。
逐action partition的共同乘法夹界经相同正权混合仍成立，所以有限动作共同误差覆盖对应彩票；改变物理allocation的kernel不由此覆盖。
对可按状态拼接的真实合法集合取sup保留1-Lipschitz。
用本次固定C的e_k、Bellman残差b_k和真正actor的τ_k，绝对误差反向归纳得到
E_k=E_{k+1}+e_k+b_k，V_0^*−V_0^π≤2E_0+Στ_k。
不要求近似q自身单调，也没有把共享网络替换为未实现的逐点最优控制。
共享类的2E+ε_opt结论还要求全类统一评价误差与经验目标的全局近优；局部驻点不足。
两候选评价残差给J_1−J_0≥C_0^1−C_0^0−E_0^1−E_0^0；只有联合事件上的严格正下界才支持真实改善。
固定η、费用仅记一次且终端展开已证明时，独立完整rollout可校准根CE；一般递归NDU不自动满足该展开。

g_z所需联合函数是XW/Δ，不能由两个边缘或仅(r,S')补造。
各坐标统计项按范数及联合置信预算合并，W=√ΔU时保留Δ^−1/2放大。
Gaussian无界创新、Gram逆、中心化、随机持有时长、STOP/reset和负权Euler的比较问题仍须分别处理。
一般L_k必须属于真正参照算子；E_k=L_kE_{k+1}+e_k+b_k、τ的前缀乘积与既有误差账本一致。
正倾斜有限solver也还需校准numerator/normalizer、正分母下界及scheme偏差，不能复用未经证明的bounded Hoeffding。

## 7. 配套检查源的实际静读范围

完整读取check_population_bounds.py：eecbaa5daee6b12c2f8e8740ba7d08780d9eb0a6，112行；
计划61c2137d912c16028aa7312f1cfdcb94c195c165，39行；来源范围eebbc6e3853453af7d6cf86de4696232b5992c9c，68行。
脚本只含Fraction常数比较与三组既定η的100/160位Decimal诊断，没有样本、网络、RNG、模型或旧门导入。
W1幂比较、rare-bad余量、log40<4的有理充分条件及grid饱和条件与正文相符。
两精度一致、相同ceil与点值代回只是精度诊断，不是有向区间证明，输出四项总体/接受字段保持false。
输出用xb、不覆盖既有文件、报告上限64KiB；CPU/wall/内存建议须由真正执行父监督落实，脚本本身没有实施这些上限。
本审查没有AST/import/执行该候选；其尚未运行的状态不能被这里的静态通过替代。

## 8. 本次闭合与剩余实际输入

闭合：三个统计路线、必要反例、共同域残差递推、两项窄修与检查源范围的条件审查。
未闭合：自然任务采样/IID设计、总体range/metric/支持、完整continuation、uniform节点覆盖、严格浮点界、
真实actor τ或policy-evaluation残差、根改善正下界，以及一般NDU创新/时钟/比较/连续一致性项。
经验配对通过、Rust编译通过或有限checkpoint复核均不能代替这些量。
没有据本次解析推导将自然总体guarantee或accepted改成true。

[H] Hoeffding (1963)，https://doi.org/10.1080/01621459.1963.10500830 。本审查直接复核MGF/Chernoff推导；没有冒称完整扫描OCR审阅。
[F] Fournier–Guillin，https://arxiv.org/pdf/1312.2128 ，实际阅读范围如第5节所列。
