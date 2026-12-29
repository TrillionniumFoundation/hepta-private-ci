# 完整数值后验界：运行前协议 v1

状态：独立未编译候选，未运行科学资格；根理论和代码完成后，由独立 agent 静态审查，单独候选 just fmt 后冻结最终源码。不改变已发表 point solver、V1/V2 旧结果或 stationary 资格阈值。

原生实现分为 moment_ndu_interval.rs、moment_ndu_enclosure.rs、6 个有意义单元测试和 moment_ndu_enclosure_probe。lib 接入只增加模块及两个公开导出。enclose 函数共享一个累计工作计数，覆盖每个 atom 和全部 288 个级数循环；crate 内 enclose 入口也允许更外层累计计数。它不授权生产策略，AuthorityPosture 始终 DENY_ALL。

区间真实输入由精确计数概率和 F64 位模式代表的实数定义。参数重新通过 monotone-range-v2 构造；M≤4；旧 V1 profile 通过重新验证后保留原 profile/law digest，同时返回 validated profile digest。每次调用保留均值、方差、方程两边、残差、根和完整误差上界。数学推导及普通 IEEE 浮点环境前提在 ENCLOSURE_THEORY_ZH.md。

测试覆盖：闭式线性解与故意坏点、V1 输入重新检查和身份保持、常数/1e−9 稀有事件/subnormal、logcosh 零点及域外拒绝、零权值非法数拒绝和 M>4 拒绝、级数中途实际工作预算耗尽。未假设 log/exp/powi 的精度。

独立资格固定 Random(2983)，8 个已声明 range-V2 参数组合，每组 8 law，共64。law 依次为全零、全−M、等权两端、概率1e−9、零权 atom、近常数相邻浮点、17 atom、1024 atom。后两者随机生成且所有原输入完整保存。reward=−R*(law_index/7)，最后恰为−R。没有挑选 seed 或样本。

每 law 发两行原生输入：一行 solve 使用旧点求解器，另一行 fixed 使用预定0/−M/−M/2/−.001M之一。共128行；fixed 不调用求根器，因此会包含故意偏移点。probe 限256行、2MiB、每行≤1024atom；原生点求解和后验包围各自1秒/10万操作独立预算，输出分别计数，不冒称两阶段共享一个控制器。整批受外层1CPU affinity/512MiB/60s科学限制；probe子进程15s。

参考不使用 Rust 根初始化或复制 Rust 级数：先 Fraction 精确求均值与方差，以精确有理比较检查两个原生区间（总256次）；然后 Decimal 100位直接 exp/ln/sqrt 表达式加280次二分，求64个独立参考根。rhs=0 时直接使用由 H(0)=0 得到的精确根0。非零高精度比较容许1e−70作为参考计算/二分分辨率余量，零rhs/零point使用零余量。这些高精度对照本身不是机器化证明；区间有效性由独立逐步数学审查支持。

全部128行必须通过 mean/variance 精确有理包含、lhs/rhs/residual高精度包含、root包含、完整误差覆盖、C_up≥独立精确表达式的高精度值、固定point身份和独立操作计数门。64个solve行还要求完整误差界≤1e−9，防止空泛大界蒙混通过；fixed行只要求有效包含，不要求好解。

先限定 just test --locked -p codex-hepta-bellman-operator，再scoped just fix，仅构建probe，再执行资格。fmt/fix不改变科学源时不重复测试。任何失败保留原始stdout/stderr/exception、部分结果和冻结版本；无改样本、加时、换阈值或覆盖重跑。所有阶段记录实际源码SHA、binary SHA、工具版本、耗时、RSS和资源限制。结果及候选主要保存在ROG，避免本地共享盘满。

完整输出为 INPUTS.json、RUST_INPUT.txt、RUST_OUTPUT.tsv、RUST_STDERR.txt、PARTIAL.json、QUALIFICATION.json。模型误差、离散化误差、神经训练全局最优和自然媒体质量仍不在本阶段闭合范围。
