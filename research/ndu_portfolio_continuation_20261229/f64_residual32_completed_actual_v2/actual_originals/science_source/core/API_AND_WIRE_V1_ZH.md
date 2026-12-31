# F64 residual 最小接口与 wire V1

状态 SOURCE_ONLY；本文件不包含执行许可。根命名空间为 f64_moment_residual_v1，调用：
`enclose_residual(problem, *, deadline_ns, operation_limit=4096)`。
独立模块不调用 Rust/native 求解器，也不读取文件、媒体、Tensor 或 provider。

## 1. 输入

`ProfileWords(delta, rho, lam, beta, bound, reward_bound)` 的六字段是原 u64 位字。
`CountAtomWords(count, value)` 的 count 是 u32，value 是原 u64 位字。
`WordProblem(profile, atoms, reward, candidate)` 使用确切名义类型；atoms 是1–4个 atom 的 tuple。
全部word先作type-int及u64域门，随后精确解码。既有 Python float 即使数值看似相同也不是合法输入。
不把输出的 profile/law digest 当输入原件；真实上游绑定须另带保存的位字、原native版本和输入/输出关联票据。
本模块的 source_words 是独立 MNI1 格式，不声称与 Rust 原 law_digest 的哈希载荷相同。

`deadline_ns` 为非负精确 int，小于2^63且不晚于 Work 开始后5秒；正常调用方应在调用前取monotonic_ns()+5_000_000_000。
`operation_limit` 为1–4096的精确int。较小帽不自动补足或重试。
所有实数合法域与位宽证明见 METHOD_AND_BOUNDS_V1_ZH.md；M仅到4，atoms仅到4，不能扩成原Rust1024项全域已核。

## 2. 完整成功输出

ResidualEnclosure 保留输入原字节、mean、variance、sqrt_interval、risk_interval、
log_cosh_interval、h_point_interval、rhs_interval、residual_interval、root_interval、
absolute_error_interval、derivative_lower/upper、error_upper_f64_word、完整wire和work。
所有数学坐标均为精确 Fraction；interval 是 frozen dataclass，端点有序。
β=0 的 sqrt_interval=None 表示跳过；β>0且V=0时为[1,1]。
λ=0 的 log_cosh_interval=None 表示跳过，不表示 log(cosh(candidate))=0。

work 的 attempts 包含当前失败尝试，completed 仅含实际 primitive 完成项。
by_kind 是排序后的(kind,count) tuple；elapsed_ns截至finish快照，未包含其后结果对象构造/末次time_gate/调用方保留，不称完整端到端耗时，也不换成收费ticks。
native_origin、physical_cost、model_error、probability_projection_error始终None，execution_authority始终DENY_ALL。
未知外部误差不能加作0；本输出只核本次精确输入字定义的实数方程。

## 3. MNI1 输入字

固定大端：magic四字节 MNI1，版本1一字节，atom数一字节；
随后8个u64按(delta,rho,lam,beta,M,R,reward,candidate)排序；
随后按原atom顺序逐项u32 count + u64 value。
长度70+12k≤118 B，不排序/合并零计数，不规范化正负零位字。

## 4. MNE1 数学输出

magic MNE1；u16输入字节数；完整MNI1；u8坐标数20；
20个坐标后接u64向上误差字，不允许未声明尾文。
坐标次序固定为
μ,V,sqrt_L,sqrt_U,risk_L,risk_U,log_L,log_U,
H_L,H_U,rhs_L,rhs_U,residual_L,residual_U,root_L,root_U,error_L,error_U,D_-,D_+。
可空项以单字节0编码；有理数以tag1、sign一字节、u32分子字节数、无符号分子、u32分母字节数、正分母编码。
整数最短大端表示，0的分子长度为0；Fraction归一化保证分母正、分子分母互素且负零不存在。
输入正负零仍在MNI1原字中保留。独立reader必须拒绝非最短长度、未知tag、负零、有理数不规范、缺字段或尾文。

成功wire上界为2621773 B，硬帽3145728 B；它不附带任意调用方字符串、异常对象或二进制附件。
若未来资格选择Base64，完整展开上界3495700 B；不能把巨大整数转十进制JSON后再假设这个wire界仍适用。
首版不附writer/retention。未来wrapper须对输入/返回/失败提供create-only、primary保留和总容量合同，不能由此文本自动准入。

## 5. 拒绝与来源

ResidualError(code, work) 用于域/位宽/操作帽/后置条件错误；
ResidualDeadline(work) 是 TimeoutError，code固定DEADLINE。
两者均不携带半份成功enclosure。意外系统异常不被重标签成预期拒绝。
每个primitive前后检查合作deadline；不保证单个大整数原语可被硬抢占，也不保证全输入域五秒内都能成功。
本包没有调用方持久化/跨进程/资源监督实现；ROOT独审后仍须Runtime具体RUN门。
