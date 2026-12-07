# Neuron 原生 opt-in 区间资格接口：独立静态审查

审查冻结候选：b78f8a7f0892d269dd06e0aca14d30aff5faa570（TrillionniumFoundation/hepta-private-ci）。
审查对象是实际 Rust 接口和整数统计来源，不是把 standalone 实验当原生集成。
本审查未重新运行 Nextest；主代理报告 run 2a38b0e5-01bf-4cfc-93a7-0e8c6a9ed770 的 441/441 通过、0 skipped，须以其原始日志独立绑定受验树。后续 fmt/fix 字节不能自动视为受验字节。

## 结论与边界

在私有构造域、正常 IEEE binary64 渐进下溢和无 fast-math 的前提下，没有发现证书接受不健全、任意 Gram 注入、减去非原子集、回退输入被污染或预算只覆盖成功路径的问题。新 API 显式使用独立 profile，返回 IntervalCertified 或 OriginalSolverFallback。证书验证实际归一化、已舍入 A/h 的条件数与 normal-equation residual；不自动证明未舍入 ridge 目标、Q24 舍入结果与精确解相同、训练质量、数据授权、奖励或采用。

## 1. Gram 来源与整数范围

CellHeadRidgeStatisticsV1 的 parent/rows/Gram/RHS 均私有，没有反序列化、任意矩阵或外部权重入口。from_samples 经 validate_samples_for_targets 验证非空、最多 256 行、唯一非零 row_id、固定 parent/encoder/generation/feature ABI，再由单位权重 z z^T 构造。parent 输入宽度最多 64，故含 bias 的 p<=65；动作最多 16，加 value 得 k<=17。

对已承诺 |z_j|,|target|<=8*2^24，每项积绝对值<=2^54，最多 256 项，故每个 Gram/RHS 元素绝对值<=2^62。i128 累加有充分余量。Q48→f64 转换后再转 i128 判断方向，处于远离 i128 饱和的范围；包络端点除以精确常数 2^48 不发生下溢或新的非精确二进制缩放。

merge 要求同 parent/objective、行 ID 不交且合并后<=256，checked_add 后保留真实行集之和。subtract 要求 contribution 每个 RowIdentity 在原行集中完全相同（含内容/feature/source/label 承诺）；非空严格递增且父模型/目标一致；全删检查数组相同并返回 None。部分删除 checked_sub 对应保留行集的真实 Gram，仍 PSD。这里使用内容摘要绑定假设，不把 row_id 或摘要当作数据真实来源/同意的证据。若未来开放序列化、任意矩阵、负权重或绕开私有构造，必须重新建立 PSD/范围契约。

## 2. 条件数与残差证明

令 S 是受控精确整数 Gram/2^48，lambda 是传入的实际有限正 binary64 实数点，scale 是 proposal 实际得到的有限正 binary64 实数点。B=(S+lambda I)/scale 是 SPD，且 ||B^-1||inf <= p*scale/lambda。逐项包络必须包含整数转换、对角加 lambda、除以该 scale 三步，然后与实际 A 比较；现实现满足。

取 K>=p*scale/lambda，epsilon>=||A-B||inf，alpha>=K*epsilon<1，则 Neumann 扰动界给 ||A^-1||inf<=K/(1-alpha)。A 不必恰好对称。实现的上舍入 K/alpha、下舍入 1-alpha、上舍入除法与条件数乘积方向正确。条件数使用 ||A||inf 的上界；残差分母使用同一 norm 的下界，未混用上界。

每个输出列的 r=||Aw-h||inf/(||A||inf*||w||inf+||h||inf)。所有 dot/sub 的真实值在 outward interval 内，分子取上界、正分母取下界再上舍入，故所得 r_upper 保守。阈值以 (r_upper*1e10).next_up()<=1 检查，避免将十进制 1e-10 的近似常数当精确门限。零列仅在 w=h=0 时略过，真实残差也为零。

非有限 W/A/h、非法 lambda/scale、逆界溢出、alpha 不足以证明<1、非正/非有限分母和残差阈值失败均给 None，转原 solver。区间 mul 只有乘数本来为零时返回 exact zero；非零乘积下溢为零仍 next_down/up 包络。matrix_norm 初值下界 0 以及 max 运算保守；极小 lambda 导致不确定时回退，不宣称覆盖全部正 f64 成功。

## 3. 回退与调用链

proposal 只修改 gram/rhs 的克隆，原输入留给原 solver。Cholesky 和 RHS triangular solve 的算术次序与原 solver 一致；成功路径跳过的是原 inverse-column/inverse-residual 诊断，并明确替换为另一资格 profile，未声称旧诊断仍执行。

if-let 链的 Proposal 所有权绑定和临时量在整个 if 语句结束前析构，因此失败后调用 fallback 时，a/h/coefficients 不再存活。父模型与 moments 本身始终借用，不受失败修改。参数上下限、delta、generation、holdout overlap 与 DENY_ALL 仍经共同代码。新 wrapper 无转换到原 CellHeadFitV1 的公开入口；plan_digest 额外加入独立 profile tag，因此即使 artifact 字节相同，训练计划身份也不同。公开的数值 receipt 本身不是 authority。

## 4. 最坏预算逐项上界

设 C=(p^3-p)/6，T=kp+C+(p+k)p(2p-1)，对应旧声明的 dot-product/prior 工作单位；不是总 FLOPs、墙钟时间或所有机器指令。

proposal 峰值的请求 f64 向量长度至多 3p^2+3kp+p（原 G/H、克隆 G/H、factor、coefficients、单个 RHS solution）。certificate 阶段至多 2p^2+3kp；原 fallback 阶段至多 2p^2+2kp+4p，且 proposal 分配已析构。新 payload 8*(4p^2+4kp+8p+8k+16) 保守覆盖这些阶段。它不覆盖此前储存的 i128 moments、artifact、散列、分配器内部取整/元数据或进程 RSS，接口文档已说明。

proposal 的旧式 dot-product 工作<=C+kp(p-1)，原完整 fallback<=T；先验只构造一次。2T 足够覆盖两条路径相继执行的这类工作。区间新增工作即使把每次 next_up/down 也作为一个 outward 操作计数，可按：
- 误差矩阵与 norm：<=16p^2+4p；
- k 列 residual dot：<=8kp^2+4kp；
- 列分母/比值/门限以及全局标量界：<=12k+12。
合计受 16p^2(k+1)+8p(k+1)+32 覆盖，因为差至少 8kp^2+4p(k+1)-12k+20>=0（p>=1）。
这些是声明的 dot/prior/outward 算术单位；base solver 的全部除法/sqrt/比较/分配从来不属于总 FLOP 承诺，不能把它解释成总执行成本。

p=65,k=17 的最大 charge：175,936 字节，2,695,062 工作单位。u64 中间运算远不接近溢出；所有预算验证都在 Gram/RHS f64 分配之前。预算 max-1/恰好阈值的测试有意义，但本节上界由静态计数给出，不以测试通过代替证明。

## 5. 已读源码身份

以下为实际审查字节 SHA256；interval.rs 与 statistics_core.rs 另外从上述 GitHub 冻结 commit 直接读回并逐字比较相同。其余为首次读取的本地 source 字节，主代理应与冻结 manifest 核对，不把后续格式化的不同 SHA 混淆。

- cell_head_ridge_interval.rs: 70fe7bf3e941ffdfd2f7c0fcf73067598e6347ecc7f1e26e16fc2cf75d2f7364
- cell_head_ridge_interval_bounds.rs: 803217df49661d064a14010d8a182cc8296960a0a89079f429218e0edf69a495
- cell_head_ridge_interval_arithmetic.rs: b8bdb94facf7810f77f5f5aaf97aa54489ef0b901e48fc088103520b1f41948a
- cell_head_ridge_interval_tests.rs: 8fcfe89cfb239ecd7486f22738bb46b732ea5151f6f7b3a9421bd8a45ffd84ea
- cell_head_ridge_statistics_core.rs: b1caf4c82ec68aeb319c7f52bece381d591926db7dd4153a6e5e8b6e4bb442f0
- cell_head_ridge_statistics.rs: 7311e91fb5177b6e82f511d7701f13966e61991f90f550d3b18c915285b4f4af
- cell_head_ridge_solver.rs: 497212819309c8d414ea7842be8d10de93e2ddbcb67f9c4da89307d0150a96e9
- cell_head_ridge.rs（后续只读 validation/budget 文档）: 2ed2b48f7287119c760ebe58b0f70f4a7188eafbd0ce2043d3ccd03565ee5ec4

独立审查者：literature_theory；无源码修改、无共享 target 写入、无新的生产权限。
