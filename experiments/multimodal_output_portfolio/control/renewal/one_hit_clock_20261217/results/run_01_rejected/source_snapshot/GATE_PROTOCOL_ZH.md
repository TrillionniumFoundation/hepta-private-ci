# one-hit/clock 工程 gate：冻结前方案

状态：源码、协议和 verifier 候选；仅AST，未import候选、未运行cohort。执行需要root完成源码/独立静审后明确授权；不能先试跑再选择case、阈值或资源。

## 1. 固定来源

| 角色 | Git blob | SHA256 |
| --- | --- | --- |
| scalar kernel | 954557c8b6a0fa3f946d887f8a89c605543f194f | f764fb3b16bd764ae000ec2990a3613aeaab03932d2a578c5d138c9a8a8b908e |
| frozen bridge | 607ec103d97a4abb6fa4805a658b5abbfb5fc996 | 09195505f4d9d40155e1a52a5fff8b3ab5002c0b17ba14411269dbd9df4228ac |
| verifier | 25c6939ba32df7146e13e116b0b616df56279b0f | e19f4ecb741b30477acc44c74e219734a6e3a9eeae27f27e4bc38c0355e340e4 |
| mathematical/API contract | 26760c9f19b64635d18b77f912541d25bd74b579 | 由static receipt记录实际UTF-8字节 |

运行目录必须新建，保留源码、完整JSON、stdout/stderr、launch/started/资源receipt。verifier从同次已哈希bytes编译载入两个依赖，并在退出时重新核SHA；不import科学训练或Torch。bridge blob来自既有initial-gap工程，既有gate不是本次gate的执行证据。

## 2. 固定正例与拒绝

G1为以下6个(g,mu,sigma,h) profile各取U_time=(1/8,1/2,7/8)，恰18个quantile：

| 名称 | g | mu | sigma | h |
| --- | --- | --- | --- | --- |
| zero_drift | 1/2 | 0 | 1 | 1/2 |
| positive_drift | 3/4 | 1/2 | 3/4 | 1 |
| negative_drift | 1/2 | -1/2 | 3/4 | 1 |
| small_gap | 1/16 | 0 | 2 | 1/16 |
| rare_hit | 2 | -1 | 1/2 | 1/16 |
| near_certain | 1/16 | 1 | 1/2 | 2 |

独立参考使用Decimal 240/320位，并在每个内部计算增加40位；外部比较用360位。pi由Machin arctangent级数得到，erfc由独立erf交错级数计算，绝不调用kernel的math.erfc。独立双精度relative CDF差须<1e-100，F64 clock CDF relative差<2e-12，返回tau处的独立条件CDF残差<2e-12。这些是固定cohort的数值比较，既不是全域libm界，也不是证明true quantile位于computed bracket。

其余五组：

| 组 | 固定检查 | cases |
| --- | --- | --- |
| G2 | 3个survival：独立已知gap分别1/2、2、11/16，兼对冻结bridge逐值比较；Fraction账本 | 3 |
| G3 | 两个不同auxiliary future产生不同count但都hit；相同独立U下完整one-hit返回相同，post-state为reset | 2 |
| G4 | 普通clock的U=1命中、终端U=1不reset、终端survival、remaining=1e-12的no-hit | 4 |
| G5 | hit后换drift/sigma，用fresh bases续一段；caller另扣1/8 entry资源，不复用aux future | 1个两段序列 |
| G6 | 27个预声明域/账本/数值拒绝，包括tiny clock强制hit/CDF下溢、uniform target下溢、variance下溢和旧bridge count cap | 27 |

G2–G5公共账本：available=10、reserve=2、running resource rate=1/3、hit resource=3/2、running utility rate=-2/5、hit utility=7/4。任何改变均写在固定source中。G6 remaining=1e-20、normal=1e10强制hit再拒绝CDF下溢；不以no-hit或STOP代替。

六组全部pass才可标本次工程通过。失败必须保留当时partial数据和原错误；没有自动重试、调容差、删行、RNG种子搜索或best-case选择。正例count是确定性fixture数量，不是统计独立样本量。

## 3. 建议唯一运行资源

拟使用primary Python3.12.16 / NumPy2.3.5现有环境，依赖仅stdlib+NumPy。若该环境不可用，root须在执行前明确新环境身份；不能执行后把版本差异略去。

- 单CPU affinity，所有BLAS/OMP线程环境为1；nice15。
- address-space上限256MiB；CPU soft8s/hard9s；core-dump limit=0；外层wall10s。
- 无论leader是否退出，都检查本次拥有的process group已消失；残留组标失败后kill，cleanup最多2秒。cleanup不能把超过10秒的运行改记成功。
- Python -I -B，无-O；verifier和外层receipt均记录优化级别，非0不得通过。
- 真正启动前写launch/started；外层实际wall>10s或任何资源/进程/source/output gate失败均不得标pass。
- stdout/stderr与verification.json原字节、source前后hash、Python/NumPy版本、CPU/wall/RSS/affinity/nice/exitstatus都保存。完整原件以后由root入Git，不能用摘要重建丢失JSON。
- 首次唯一固定cohort；timeout或数值拒绝即保留失败，任何再尝试须另经root审查并分开记录。

这次只有工程级函数与独立高精度算术；random_draws=0、scientific_trials=0、模型/decoder/自然素材/HIA调用=0。报告中的Fraction费用是段模型费用，运行资源receipt是实际执行消耗，两者分别记录。

## 4. 通过后的接口含义

它证明所执行固定cohort上的源码身份、联合分支接线、priority、数值残差和资源不重复扣费。理想联合law来自README的独立数学推导；本gate不把离散bases当连续law实验，也不建立全域F64近似误差、真实time-cost enclosure、one-hit score/autograd、多neuron联合停止分布、PDE enclosure或任何自然质量改进。

进入真实控制器前还需使用该控制器声明的base生成器和数值失败策略；不得丢弃失败world。可验证partition bounds的数值项不能在libm_error_bound=null时默认为0。
