# NDU 回归结果到 Q24 的原始坐标边界

状态：静态候选，未编译、未运行；ROOT 独占应用与工程门。
审计初始 ref：f335b68b3397897336f259b0512a033628fc6702。
应用候选基线：7ff9f589df37f749516012f453e64ed727470555；两修改前像已在该真实提交重新读取。
main 观察：45f4d808197b04a6a68ba4b2ac3d6f0c80944573；对应桥与转换模块原字相同。

## 问题与实际链

1. conditional_moments.rs 估计同一声明条件层的中心化矩；source/conditioning digest 不自行认证来源或无未来信息。
2. covariance_profile.rs 明确 V1 全部使用原始驱动坐标，Increment/RatePerSecond 是协方差时间单位约定。
3. covariance.rs 的 solve_backward_regression 解 ZΣ=B；RatePerSecond 解 ZQ=B/dt；两者返回原始坐标 ZEstimateV1。
4. coefficient_profile.rs 旧 project_z_estimate_to_coefficient_q24 只核 profile/units/dimensions，仍允许 WhitenedIncrement profile 再施加一次转换。
5. z_conversion.rs 的白化方向为 m=Lξ，因而合法 Zξ=ZmL，converter 解 ZmL=Zξ；不能把已返回的 Zm 再解释为 Zξ。
6. intelligence 的 ndu_stochastic_admission.rs 真正消费投影身份与独立准入证据，不重新推导坐标；现有签名 fixture 使用 OriginalIncrement。

## 最小修复

只在 project_z_estimate_to_coefficient_q24 的现有 ProfileMismatch 分支增加 source_coordinates==OriginalIncrement 要求。
其余 expiry、authority、source digest、profile/units、dimensions、量化与输出 digest 顺序保持；坐标错误在维度检查前归 ProfileMismatch。
维持公开类型/函数签名、DENY_ALL、cfg、digest 编码、范围上限及 Cargo/BUILD 原字。
admit_ndu_coefficient_profile 与独立 convert_z_to_original_q24 仍支持已合法准入的白化系数路径。
不增加新授权、不把 public ZEstimateV1 当来源认证，不更改原 conditional identification 或 stochastic activation 门。

## 必要回归候选

两条新增 leaf，现有三条 coefficient tests 全部保留：

- solved_regression_projects_original_coordinates_for_increment_and_rate_profiles
- solved_regression_rejects_whitened_profile_without_disabling_whitened_conversion

共享 fixture 使用八个有限样本 a,b,c∈{-1,1}，x=a+b、y=a+c，增量为(x+10,y+20)，utility=3x−y+7，dt=250000μs。
手算中心矩 Σ=[[2,1],[1,2]]、B=(5,1)，故 Z=(3,−1)；rate 存储 Q=Σ/dt、右端 B/dt，解仍相同。
候选正例沿真实接口调用 estimate_conditional_moments→solve_backward_regression→project，要求 Q24=(3·2^24,−2^24)，保留 estimate evidence 与 DENY_ALL。
负例给同一真实回归结果配 L=[[2,0],[1,3]] 的白化 profile，要求 ProfileMismatch。
同一负例还直接把合法白化系数 Zξ=(5,−3) 交独立 converter，要求 Zm=(3,−1) 的相同 Q24，防止误禁正常白化路径。
这些是候选测试，不是已观测测试结果；没有执行数值例、Rust、AST、formatter 或任何科学源。
pretty_assertions 已在固定 NDU Cargo.toml dev-dependencies；只增加现有宏导入，不改依赖。

## 范围与工程交接

两 Rust 后像共 16716 B；生产模块 227 行，tests 233 行；源码差分 +94/−3，无新文件、无其它生产改动。
完整读取十二份相关源/接口/测试/Cargo 的 ledger 随包；Git 搜索只用于定位 default main，不当作固定 research 全仓不存在的证明。
正常新基线和已观察 main 的桥一致；当前已冻结 645 工程门不包含本修复，也不对它追加通过主张。
ROOT 若应用，应绑定实际新 source 后使用正常 whole codex-hepta-ndu test→scoped fix→fmt；消费者 whole intelligence 覆盖按现有工程预算另评估。
本包不自行修改既有 gate、不运行测试、不重跑旧源、不更改 refs。
原始数值回归、Q24 rounding、合法 whitened conversion 和消费者证据门均继续适用；端到端四模态真实 producer/训练部署 profile 与失败成本统计仍另待接通。
