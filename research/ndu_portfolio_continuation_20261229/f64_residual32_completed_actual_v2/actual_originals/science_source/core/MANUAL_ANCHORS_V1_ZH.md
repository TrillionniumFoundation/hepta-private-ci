# F64 residual 固定案例与手算锚 V1

状态 SOURCE_ONLY。以下计算是纸面恒等式，不是运行 fixture、候选、原生求解器或参考程序得到的数据。
配套 fixtures/fixed_cases.py 只定义未来 factory；本次没有导入它。全部位字以十六进制整数写死，禁止经 host float 重建。
当前固定 10 个正例、22 个拒绝例；若未来某固定合法例在 5 秒内未完成，保留实际失败，不换例、改帽或隐藏该覆盖缺口。

## 1. 公共设置与检查口径

未另写时，δ=ρ=M=1，λ=β=R=r=0。
这里 v 是预先给定的待核点，不是本次调用原生求解器产生的点；native_origin 始终 null。
对于 λ=β=0，H(u)=(1+δρ)u，u*=(μ+δr)/(1+δρ)，候选给出的误差上下端必须都等于该解析误差。
输出 root_interval 使用对称误差界与盒交，通常不是退化为解析根的单点，不得错误地要求它等于 [u*,u*]。
每例须独立核 source_words 原字节、20 坐标顺序、wire 完整结尾和可空 sqrt/log 字段，且不能使用候选自报浮点残差。

## 2. 十个正例

### P01_min_scales_zero_root

δ=M=d_min，ρ=1；原子 (0,−M)、(1,0)，v=+0。
μ=V=r=0，u*=0，真实残差与绝对误差均为0；误差向上位字必须为正零。
这是 M<1 的 correction 分支、两种最小 scale 字、零计数仍在盒内的正例。不是“忽略零计数的非法值”例。

### P02_exact_linear_reward_root

R=1/2，r=−1/2，单原子 Y=−1/2，v=−1/2。
μ=−1/2，V=0，q=−1，H(v)=−1，u*=−1/2，误差为0。
root_interval=[−1/2,−1/2]；β=0 的 sqrt 字段与 λ=0 的 log 字段均为 None。

### P03_four_atoms_exact_error

计数 (1,2,3,4)，值 (−1,−1/2,−1/4,−0)，v=−1/8。
N=10，μ=−11/40，E[Y²]=27/160，V=149/1600。
u*=−11/80，R(v)=1/40，真实误差=1/80。
error_interval=[1/80,1/80]，root_interval=[−11/80,−9/80]。
原第四原子的负零位字不能被 source_words 改写成正零。

### P04_subnormal_positive_error

计数 (1,1)，值 (−2^-1074,0)，v=−0。
μ=−2^-1075，V=2^-2150，u*=−2^-1076。
R(v)=2^-1075，error_interval=[2^-1076,2^-1076]，
root_interval=[−2^-1076,0]。向上误差 F64 字必须恰为1。
这是精确有理误差小于最小正 F64 的例子，不可向下报0。source_words 保留待核点的负零。

### P05_rare_count_linear_root

计数 (1,999999999)，值 (−1,0)，v=0。
μ=−1/10^9，V=999999999/10^18，u*=−1/(2·10^9)。
误差上下端均为1/(2·10^9)，root_interval=[−1/(2·10^9),0]。
这只核实际输入 count-law 的稀有正概率，不给任何自然样本置信声明。

### P06_sqrt5_synthetic_nonzero_error

β=1/2，计数 (1,1)，值 (−1,0)，v=−1/4。
μ=−1/2，V=1/4，q=−sqrt5/4，u*=−sqrt5/8。
真实残差=(sqrt5−2)/4，真实误差 e=(sqrt5−2)/8>0。
无需浮点 sqrt：若候选给误差端点 l,u，独立整数/有理验证
0≤l≤u，(8l+2)²≤5≤(8u+2)²，即可证明 l≤e≤u。
同理对所给 sqrt_interval 两端直接平方，核其包住5/4。
这个点不是某次原生输出，不能被写成已发现原生失败；它用于拒绝把“自报残差很小”当证明的错误路线。

### P07_small_log_threshold

λ=1/2，M=2，单原子 Y=0，v=−2^-24。
q=0，唯一根 u*=0，真实误差=2^-24。
log 区间必须精确等于 [2^-49−2^-96/12,2^-49]。
sqrt 字段为 None；root_interval.upper=0；error_interval 必须含该精确误差。
该例正好命中小分支的闭端点，不是阈值附近的浮点近似判断。

### P08_large_log_first_word

同 P07 参数，v 位字固定为0xbe70000000000001，即 v=−(2^-24+2^-76)。
根仍为0，真实误差=2^-24+2^-76，root_interval.upper=0。
该原字严格大于阈值，必须走大分支；后续资格可按 work 的 binade/series 记录核路径，但不能用记录替代值界。
此例测试大分支允许的最宽 dyadic 分母附近；若实际耗时超帽，不得替换成较便宜的点。

### P09_large_log_bound_endpoint

λ=1/2，M=4，Y=0，v=−4。
q=0，唯一根0，真实误差4。由有效上界且 E≤M，可推出 E 必须恰等于4；
error_interval.upper=4，root_interval=[−4,0]，向上误差字恰为4的原正位字0x4010000000000000。
该例核最大 |v|、非零 λ 和 log2 多倍项，不声称区间紧。

### P10_joint_sqrt_log

δ=ρ=1，λ=1/2，β=1/4，M=4，R=r=0；
计数 (1,1)，值 (−2,0)，v=−1。μ=−1，V=1，βM=1 恰在单调域边界。
真实残差为 −1+(log(cosh1))/2+(sqrt2−1)/4。
7/5≤sqrt2≤3/2，5/12≤log(cosh1)≤1/2 给出
−83/120≤R(v)≤−5/8<0，所以 v<u*，且真实误差位于[1/4,83/180]。
这个粗界只能作为符号/尺度独立锚：候选区间与它相容并不单独证明全部高精度端点正确。
完整可靠性仍须本文方法证明、独立源码审阅，以及未来预声明的原件/平方不等式/有理区间关系检查。
不声称已做额外 transcendental oracle 或新求根。

## 3. 二十二个首拒路径

| 案例 | 变异 | 确切预期 code |
|---|---|---|
| R01 | problem=True | PROBLEM_TYPE |
| R02 | atoms 改 list | ATOMS_SHAPE |
| R03 | 空 atoms | ATOMS_SHAPE |
| R04 | 五个 atoms | ATOMS_SHAPE |
| R05 | Boolean count | COUNT_WORD |
| R06 | count=2^32 | COUNT_WORD |
| R07 | 总计数0 | COUNT_TOTAL |
| R08 | 总计数10^9+1 | COUNT_TOTAL |
| R09 | Boolean δ word | F64_WORD |
| R10 | δ word=2^64 | F64_WORD |
| R11 | ρ=+∞ word | F64_NONFINITE |
| R12 | candidate=quiet NaN word | F64_NONFINITE |
| R13 | β=−1 word | PROFILE_NONNEGATIVE |
| R14 | δ=0 | DELTA_DOMAIN |
| R15 | M=8 | BOUND_DOMAIN |
| R16 | ρ=λ=1 | RHO_LAMBDA |
| R17 | βM=2 | BETA_BOUND |
| R18 | R=ρM=1, λ=0，充分容量等号 | REAL_RANGE_CAPACITY |
| R19 | 零计数 atom 的值=+1 | CONTINUATION_DOMAIN |
| R20 | candidate=+1 | CANDIDATE_DOMAIN |
| R21 | operation_limit=1 | OPERATION_LIMIT |
| R22 | deadline_ns=0 | DEADLINE |

R01–R20 使用普通5秒/4096帽；R21 仅把 operation_limit 改为1，R22 仅把 deadline_ns 改为0。
R21 的实际目标为 attempts=2、completed=1；R22 为 attempts=1、completed=0。
预期普通错误的确切类型是 ResidualError；R22 确切类型为 ResidualDeadline。不能把任意异常算预期通过。
失败必须保留原异常和实际 work；不保造 residual 或半个成功结果。
未覆盖的首拒分支（例如单独坏 profile/atom 名义类型、reward 域和资源参数类型）如实留为未独立案例覆盖；不因 source 有检查就称这些负例已运行。
