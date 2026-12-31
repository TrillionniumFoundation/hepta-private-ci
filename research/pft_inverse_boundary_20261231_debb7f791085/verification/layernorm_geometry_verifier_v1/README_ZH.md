# 精确 F32 LayerNorm/head 振幅核验 v1

这是一个标准库几何核验器，并已完成一次有限合成资格。它从原始 little-endian F32 字节分别精确解码父权重和候选权重，再作 Fraction 的 new-old。它不把差值重新量化为 F32，不加载模型，也不调用优化器。

## 核验对象与适用前提

维数 1≤d≤128，编辑行数 1≤k≤8。外部合同必须证明父体与 feature 定义一致、编辑行没有未声明别名、读出 bias 未改，以及 local index 0 对应真实未编辑 outside 行。程序只拒绝明显重复的 row ID，不能凭 ID 自行证明这些模型事实。

令每行增量为 w_i，outside 的增量 w_0=0。每个 i>j 对以 v=w_i-w_j 计算：

a=|Σ_l v_l β_l|，
q=d Σ_l(γ_l v_l)^2-(Σ_lγ_lv_l)^2，
g=a+√q。

这里是 PΓv 的次序，而不是 ΓPv。q 是精确非负有理数，若内部得到负数会拒绝，不裁剪为零。该式描述结构 LayerNorm 范围上的最坏振幅；实际主体可达到的 feature 一般只是该范围的子集。

可选已有 feature L2 误差 ν 给每对增加 ν||v||；另有独立 logit oscillation 误差 η 时，再加 η。None 只表示未提供；显式 0 也不证明真实 native 误差为零。所有返回值持续标注 native_error_bound_proved=false。模型身份、别名、outside 状态和 native 误差都需要外部证据。

## 有向包围与输出语义

fractional_bits 的 0..128 是 dyadic 网格小数精度，不是有理数 numerator 的总位数限制。isqrt 从整数商得到平方根下端点，再用精确平方比较决定上端点是否增加一个网格单位。a、误差项、平方和除以 8τ² 都保持有向包围。

返回全部 k(k+1)/2 个 pair 的精确 a/q/||v||²、振幅上下端点，以及全体 pair 最大值的振幅、平方和 Hoeffding 值 R²/(8τ²)。后者是该上界公式的包围，不能把下端点解释为实际 KL 的下界。upper-endpoint-attaining pair 只是在数值上包络中取最大值的 pair；程序另给可能的实际最大 pair 集合，只有区间分离时才给唯一性。

输入 F32 最大有限值 <2^128，两个编辑增量之差 |v_l|<2^130，故 a<2^265、q<2^530、理想 g<2^266。以公共分母 2^149 表示 F32 时，q 的 numerator <2^1126、denominator≤2^596，最精细 isqrt 移位输入 <2^1382。外部 ν、η、τ 的 numerator/denominator 各≤512 bit，τ>0；Python 任意精度整数保留这些值，不用 128-bit 整数截断它们。该有限输入域给出保守 8192-bit 中间有理运算量级上限；这不是固定宽度 native 实现或 wall-time 复杂度证明。

最大一次输入 2304 个 F32、9216 字节；36 对、4608 坐标访问，每对 4d 个坐标乘法和 2 个 q 附加乘法；若 ν>0，最多 72 次 isqrt。上述计数不包括 Fraction 归一化/GCD、编码、散列和 I/O 成本。

## 一次真实有限资格

已冻结的 source/protocol 由独立审阅后，在正常 HeptaRuntime ROG 执行一次。外层 wall20 秒、MemoryMax256 MiB、CPUQuota100、nice15；子进程 CPU10/12 秒、AS128 MiB、wall15 秒、单核。监督器保留 PDEATHSIG、受控进程组清理、唯一 reap、协议外部 SHA 与源码前后校验。

24 个案例族全部通过，其中 13 次 geometry 返回、1 个独立 decoder 正例，10 个拒绝族合计 23 次拒绝。累计 52 pair、4642 坐标、53 次 isqrt，48 条 STARTED/VALIDATED 记录已 fsync。case 只覆盖声明的有限场景，不宣称形式化验证全部实现。

关键案例包括受保护端点 w=(0,-2,t) 的 g²=6+2(t+1)²：t=0 得 8，t=-1 得 6，保护和端点均精确保持；d2、γ=(1,2)、v=(1,1) 得 g=1；outside 与 edited-edited 两类最大 pair；显式误差项；最大/最小有限 F32、NaN/Inf 拒绝；1-2^-149 的精确 new-old；小数网格 0/128；最大 d128/k8；符号零和小端序。资格中没有 SOCP 求解、LLM、native、Gram 或真实 checkpoint。

实际 job 1a2ce1a0b2e-13a23-5ea4，OS/H exit0、无超时、唯一 reap、normal 输出 durable complete。RESULT.json6197字节，SHA25639971239bf5e223d5b61cf8f5a6ede5431a6f5d5c9910f96660db6b49d3a0cc5；完整 GEOMETRY_RESULTS.json101396字节，SHA2563d79253085f6bf6902a8e6c005feb3d1ccadc814924907220f5e682dbc2ca4ce。48事件ledger24477字节，SHA256da23f4532002ea0a4068d6a2c9ccf6346dd27458263001446fa78986282ebbaa。

入口记录在写 result 前的 CPU 为 0.035078199 秒、wall 为 0.083755582 秒，OS child CPU 为 0.071927 秒；监督器作用域在写终态前为 0.150209891 秒。成本作用域分别保留，不互相替代。

最初 source-only staging 的正常 API 未返回 job ID，终态保留 UNKNOWN。其固定程序只写源码、compile 和打包，没有科学入口。后续独立 create-only source reconciliation 核对相同四文件后 exit0；实际资格仅上述一次。没有以新的请求重放未知科学运行。
