# 新 E6／三偏置 holdout：信息、混合分布与确认门

状态：源码／理论准备，未导入 NumPy、未产生熵或 world、未调用 Actor、未读取旧 TEST、未计算新 PMF 或统计结果。候选和 seed 身份均为空。本文不授执行或生产采纳权。

## 1. 唯一策略比较与两种固定评价 law

本研究比较原完整 E6 与唯一预先固定的三偏置候选。后者保持原第四个 belief 偏置、W1/W2、其余偏置和神经元 core 不变。实际候选必须先完成完整 Actor 字节／动作／prefix 核验及可信终态；不能仅凭事件投影或 host 生成的参数文件进入 holdout。

模型函数只接原 public 和原 physical state。原 state 中的 F64 charges 保留；精确收益 fee 轴只进入评价器，不传给模型。law-ID、独立 law 的 posterior、未来到期标签和 teacher 特征均不进入模型输入。动作缓存使用 `(模型字身份, public, physical state, 原源码与数值profile)`；同一 world 的缓存不以 law 或精确 fee 为键，且绝不能只用跨 world 的整数 physical index 复用。

评价 law 固定为原 source-bound learned transition tables 和原保存的独立 CTMC transition tables。后者来自原 evaluation asset；这是评价环境定义，不能交给模型选动作。旧 TEST 世界、seed、PMF、预测和结果均不属于输入闭包。独立 law 的源码仅选定义，预存表替代该类的构造和 transition；不执行 SciPy expm，也不改变原 teacher 或观察合同。

原 159 维 residual 解码器与完整 E6 不相同。因此本轮不把旧 159 Direct／Adam 当作同三偏置目标或同原 E6 控制器的公平求解器基线。既有结果可按其真实目标另行报告；本轮没有新增 BP。

## 2. 新样本与独立单位

固定 1,024 个 index block。每个 block 各有一个 IID 和 OOD world。总共一次取得 32,768 字节熵，先持久保存原字；每个 world 使用不重叠的 16 字节 seed，按原 PCG64 与原六次 `choice` proposal 产生 public。只选原 generator 的 proposal 定义，不运行其历史 blacklist／拒绝采样逻辑。重复 world 保留，不因动作或质量重抽。

独立性依赖熵块独立与固定 generator 的外部假设，哈希只能证明保存身份。IID／OOD 两成员允许按同一 index 成为一个统计 block；不同 index 独立。每个 cohort 的置信样本数是 1,024，pooled 也不是 2,048 个单独样本。两个 arm 和两个 law 共用原 world；条件环境的 terminal atoms 不当作独立样本。

所有源、候选、采样数量、统计规则和资源必须在熵取得前固定。启动后失败或 UNKNOWN 保留原 intent；不改 key 重抽、不换 candidate、不丢失败 world、不按结果追加样本。此前 source-only 设计中“建议 bootstrap”尚未执行；最终可执行协议必须明确是否包含它以及固定重复数和独立熵。

## 3. 完整条件 PMF

每个 world／law／arm 从 root 质量 1 作七层前向流传播。每个实际可达 physical state 通过完整原 Actor 得出六动作分数，用原 mask 与最低索引 tie 选择动作。原 outcomes 的每个有限 F64 概率先精确转成 Fraction，再以该行 Fraction 总和归一；原 successor 的 charges 差用原 F64 减法的保存值转成精确 fee。零概率分支排除，正概率全部保留。

STOP 的 payoff 为 −fee；CALL／PUT 按该 law 的终端条件概率得到 ±1−fee。终止调用数为 `tick+1`，所以 joint `(X,N)` 同时给出 payoff marginal、均值和 calls。每个 world 的 joint 单位质量、payoff marginal、`sum N p` 与前向决策占用和必须精确一致。

新 world 上不假定候选是原策略前缀。两 arm 各自扩展所有正概率可达状态；没有使用 TRAIN 的 hidden、阈值、action 或 PMF。按计划总共 2,048×2×2 = 8,192 个条件 PMF；实际完整前向数取决于缓存 miss，单独计数。原 per-world physical 5,461、augmented 32,768 与七 tick 是有限边界；达到总时间／内存／输出上限返回未完成，不改变样本集。

## 4. 先 pool 再取 CVaR

固定 cohort C。记每个 world 的损失分布为 μ_w，均匀混合 μ_C=(1/n)Σμ_w。指标为

    M_C=−E_μC L，C_C=CVaR_.95(μ_C)，
    J_C=M_C−C_C/4−E_C[N]/100。

pooled cohort 对 IID／OOD 各赋一半权重。`empirical.py` 从每个完整条件 PMF 的所有 atoms 汇入同一池；不会先计算 per-world CVaR 后平均，也不会平均 IID／OOD 两个 CVaR 代替 pooled CVaR。

不同 world 的精确条件概率分母可能不同。为避免把全部分母直接相加导致无界膨胀，数值摘要固定使用 Q=2^96。对每个 atom 概率 p 保存 `floor(Qp)`，池的共同分母为 nQ。得到非负 subprobability μ⁻≤μ_C，总缺失质量 ρ 精确已知。实际遗漏测度 ν=μ_C−μ⁻ 满足质量 ρ、支持在原政策无关的 [−1,U]。

令 μ_lo=μ⁻+ρδ_{−1}，μ_hi=μ⁻+ρδ_U。两者均为单位质量，且在一阶随机序上

    μ_lo ≤ μ_C ≤ μ_hi。

CVaR 对这一序单调，故两端最差 5% tail integral 给出真正 pooled CVaR 的严格数值上下界。均值由同一固定部分及遗漏端点得到包络；calls 在每个 world 上单独 Q96 向下／向上舍入后平均。J 的上下界按系数符号组合。尾质量在整数单位不足一个格点时仍用 Fraction 精确截断，不以 F64 排序误差替代。

这些区间是当前有限样本真实混合分布的数值包络，不是 population 置信区间。若每个 world 的两 arm payoff PMF 都逐项精确相同，则其 pooled risk 和 mean 差直接为零；calls 同理。该恒等分支必须核全体原件，不能从近似摘要相同推断。

## 5. 一个比较的 paired 有限样本确认门

复用原已冻结 `numeric_core/intervals.py`、`alphabet.py` 与政策无关源字母表。它们不是旧 TEST 观测。原 5 比较 wrapper 只窄化为 candidate 对 E6：两个 law、三个 cohort 的同一比较；旧 159 参数和其结果不参与。

定义 q=1/20，world functional

    F_{π,w}(η)=η+(1/q)E[(L−η)+|w,π]。

本版确认门固定候选 η_c=1，与原研究相同；这个数字在新熵之前确定，不用 holdout 调整，也不宣称它是候选最优 VaR。父策略 η 遍历原完整政策无关 grid G_C。对每一 g∈G_C，定义成对 world 变量

    Y_w(g)=F_{E6,w}(g)−F_{candidate,w}(1)。

固定 η_c 给 `CVaR(candidate)≤E F_candidate(1)`。原源字母表证明对每个可能 loss atom 都有位于其右侧、距离不超过 ε=2^-38 的 grid point；对最优 VaR 取该点，hinge 随 η 增加不增，因此

    CVaR(E6) ≤ min_g E F_E6(g) ≤ CVaR(E6)+ε。

这使用右侧覆盖，不是把最大网格间距误当 ε，也没有把 `F` 的全域绝对 Lipschitz 常数误写成 1。于是

    CVaR(E6)−CVaR(candidate)
       ≥ min_g E[Y(g)]−ε。

对所有 g 同时取得下置信界 l_g 后，risk 改善的保守界就是 `min_g l_g−ε`。mean 和 calls 用同一 world 两策略之差。pooled 的单个观测是同 index 的 IID／OOD functional 在同一个 pooled η 上取平均；必须对这个平均后的实际变量求平方，保留交叉项。

## 6. 同时性、方差与数值包络

旧源 grid 数量为 IID 480、OOD 300、pooled 729，每组再加 mean／calls 两坐标。两个 law 的一个比较共有

    M=2[(480+2)+(300+2)+(729+2)]=3,030

个单侧坐标。统一失败预算 α=1/20。对每个坐标的反号、平移、尺度变换应用 Maurer–Pontil (2009) Theorem 4 的经验 Bernstein 界，再 union bound。若观测范围宽 W，所用下界为

    mean_lower−sqrt_upper(2 variance_upper ℓ/n)−7Wℓ/[3(n−1)]。

取 ℓ=12 足够覆盖 `ln(2M/α)`：`exp(3)>Σ_{k=0}^8 3^k/k!>20`，所以 `exp(12)>20^4=160000>121200=2M/α`。代码也保留固定有理级数下界核验。无需给每个 metric、law 或 cohort 假定独立；只有各 index 样本需要独立。

原 interval core 以向外舍入构造每个 paired variable 的 F64 区间，再用固定 Q32 整数端点累计和、上界平方和。对和区间取平方的最小值，得到样本方差上界；整数双字平方和及样本上限保证不溢出。根号用有理上界。必须在原合格 FE_RNE、无 FTZ／DAZ、原 NumPy profile 下执行，不能把这些数值步骤默认为所有后端都等价。

每个 law 的 pooled 主确认门为 mean／risk／calls 改善下界均非负，并且

    J_lower=mean_lower+risk_lower/4+calls_lower/100 > 0。

全部六组诊断同时报告；主结论不按观察结果挑选 IID／OOD 或其中一个 law。数值 component 自身仍返回 `current_population_qualification=false`，外层必须另外核完整采样、candidate-before-entropy、真实 PMF、来源／环境 after 和可信终态。严格界可能保守甚至无力检出真实改善；此时报告 INCONCLUSIVE，不替换成名义 bootstrap 通过。

## 7. Bootstrap 与独立理论接口

若最终协议包含 percentile bootstrap，它只作为近似不确定性描述；离散 VaR、原子和 ties 处不声称严格有限样本覆盖。重采样必须以 paired world index 为单位，同一 index 同时作用于两 arm 和两 law。每个 replicate 必须重新 pool 完整 PMF 再求 risk/J，不能重采样已算好的 per-world CVaR。重复数、随机生成器、熵来源和零方差分支须在首次查看新结果前固定；本准备稿未生成 bootstrap seed 或执行 replicate。

根代理正在准备的固定 η、paired NDU utility 与同时 Hoeffding/Lipschitz 网格推导，可作为独立解释或额外严格确认接口。它不能绕过同一采样／数值／来源门，也不能在看到新数据后替换失败的预注册主门。

## 8. 原始参考与解释限度

主要概率不等式原始来源：Andreas Maurer 与 Massimiliano Pontil, *Empirical Bernstein Bounds and Sample Variance Penalization*, COLT 2009，Theorem 4；[作者会议论文](https://www.learningtheory.org/colt2009/papers/012.pdf)、[arXiv:0907.3740](https://arxiv.org/abs/0907.3740)。本文只使用其有界 i.i.d. 均值界，paired CVaR functional、source grid、Q96 pooled 包络和原程序绑定均须由这里的独立合同负责。

新样本结果只对应固定有限环境 law、原 public 分布和信息合同。它不是实际市场获利保证，不赋生产采纳权，也不把源码准备、合成资格或完整 Actor 训练支持核验冒称新 holdout 已完成。
