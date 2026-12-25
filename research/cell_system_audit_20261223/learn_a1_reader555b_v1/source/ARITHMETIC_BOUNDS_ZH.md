# A1：逐表达式整数域、舍入及零写入合同

状态：实现期条件推导。本文件初次写入时尚未生成最终 HIA 文本、构建、调用 native、运行参考或读取公开数据。最终执行状态以外部 source manifest 与原始资格回执为准，本文不预写 PASS。

## 1. 固定对象与两种参数计数

本片使用原公开 Sequence Reader 的 n=16、d=12、Multimodal、causal、全有效行合同；坐标 x=y=0，time_i=i×160000 µs。完整 head 有 4d+1=49 个参数，query/key 的24个参数被冻结；value/local/bias共25个参数可变。不是旧两状态 eligibility ABI。

令 Q=2^24，Xmax=floor(Q/48)=349525。每个 X_ij 为有符号整数，|X_ij|≤Xmax。四个投影向量的坐标均在 [-Q,Q]，bias在 [Q/4,3Q/4]。后续科学计划实际 query/key 取 ±Q/2；本人工资格核接受的声明域略大，但固定形状、距离和舍入不变。

原 THEORY §3 的一致界精确适用于 K∩Q^(-1)Z^25 的合法 Q24 参数点。连续 surrogate 定义于整个实 box K；未给任意实 θ 的实际整数 Reader 加一个隐式量化入口。有限编辑证明两端本来就在格点上，不改变其991/2048系数。

## 2. 原 Reader 的事实算术

完整点积先累加、后 nearest-even；不能逐乘积舍入。固定量化 query/key 形成：

q_i=RNE(Σ_j Qw_j X_ij/Q)，k_i同式；
s_ik=clamp(RNE(q_i k_k/Q),-Q,Q)；
d_ik=1+floor(160000(i-k)/100000)；
W_ik=floor((Q+s_ik)/d_ik)，0≤k≤i<16。

value/local点积也完整累加后RNE。relation对非负W做完整加权和后RNE。mixed必须为trunc_toward_zero((relation+local)/2)+bias；最后16行平均再RNE。HIA eligibility不替代实际Reader的S；update的残差只在实际串联案例取真实Reader返回。

独立 signed oracle 用 Python 对负数也取floor的divmod，再显式处理余数与偶数；Fraction oracle使用精确有理数与独立rational round。native的RNE则先取有符号幅值再还原符号。三者未共享舍入函数。Rust入口直接调用原公开evaluate_sequence_heads_v3，没有复制前向实现。

## 3. 原生 eligibility 每个有界中间量

以下均为完整输入验证之后的条件界；表中包含机器乘积、累计值及除数，不仅是最终输出。

| 表达式 | 确切或保守界 | 类型/理由 |
|---|---:|---|
| 单项 Qw_j X_ij | 绝对值≤Q×Xmax | i64 checked mul |
| j个点积前缀 | 绝对值≤12QXmax<Q²/4 | 每个前缀绝对和界 |
| q_i、k_i | 绝对值≤Q/4 | RNE单调；整数端点 |
| q_i k_k | 绝对值≤Q²/16 | i64 checked mul |
| s_ik | 绝对值≤Q/16 | 原[-Q,Q] clamp不活跃 |
| i-k | 0..15 | u64；调用者保证k≤i |
| 160000(i-k) | 0..2400000 | u64 checked mul |
| d_ik | 1..25 | 严格正；固定时间profile |
| Q+s_ik | 15Q/16..17Q/16 | 正整数 |
| W_ik | floor(15Q/(16×25))..17Q/16 | 最小629145>0 |
| W前缀和 | 1..17Q | 最多16项；i64 |
| W_ik X_kj | 绝对值≤(17Q/16)Xmax | i64 checked mul |
| weighted-X前缀和 | 绝对值≤17QXmax<Q² | 所有前缀也满足 |
| μhat_ij=RNE(ΣWX/ΣW) | 绝对值≤Xmax | 非负权重、整数端点 |
| Σ_i μhat_ij或Σ_i X_ij | 绝对值≤16Xmax | 累加16项 |
| φhat_vj、φhat_lj | 绝对值≤174762 | RNE(174762.5)=174762 |
| φhat_b | Q | 固定bias信用 |

循环次数由固定n/d及内部k≤i给出，不能由未验证header改变。原Reader的V/L/R在[-Q/4,Q/4]，mixed/S在[0,Q]，±8Q clamp不活跃。原Reader保留i128；这里只证明新核的特定域使用i64足够。

本版不缓存重复权重。每次成功eligibility返回193个数值：25信用、16query、16key、136权重。约执行3568次完整12项投影和1768次权重计算；数据乘法静态计数42816+1768+1632=46216，另有索引/验证操作。这个计数不是CPU计时，不证明计算优势。外部workspace长度0也不等于内部栈、FFI、Python或Reader内存为0。eligibility的200 B只是25个逻辑信用值；完整输出1736 B。

## 4. RNE helper 的有符号安全性

所有调用的 |n|≤Q²=2^48，d>0，d≤17Q。load.u64→i64采用明确twos-complement wrap；所有输入域比较在对数据做取负、乘法或累计之前完成。非法 i64::MIN只参与范围比较，绝不会进入RNE。

设a=|n|，q=floor(a/d)，r=a mod d。native计算two_r=2r，若two_r>d或(two_r=d且q为奇数)，令q'=q+1，否则q'=q；最后恢复n的符号。这给出正负对称的nearest-even，包括负半整数与负零的整数表示0。

|n|、-n都在i64内；a≤2^48；q≤2^48；q+1<2^49；0≤r<17Q；2r<34Q<2^30。除零、MIN/-1及取负溢出均被已证明的调用域排除。bit.and只用于非负q的最低位。所有checked加/减/乘的界包含其每个前缀，而非假定最终抵消后安全。

## 5. Update 的逐表达式界和准确投影

每批固定16条。score∈[0,Q]，label只可0或Q。每条phi的前24维在[-174762,174762]，第25维严格为Q。每条record的head身份必须与header current-head相同，完整源/eligibility身份非零；这仍不等于kernel已验证这些身份的外部来源。

| 表达式 | 绝对值上界 |
|---|---:|
| residual=score-label | Q |
| residual×phi_j | Q²（bias达到等号） |
| per-example RNE(product/Q) | Q；非bias≤174762 |
| 16项product-RNE前缀和 | 16Q=2^28 |
| RNE(batch_sum/16) | Q |
| θ_j-θ_ref,j | 2Q；bias≤Q/2 |
| RNE((θ_j-θ_ref,j)/1024) | 32768；bias≤8192 |
| ĝ_j=batch+regularizer | Q+32768；非bias更紧为207530 |
| 2θ_j-ĝ_j | 3Q+32768<2^26 |
| 未clip的RNE((2θ_j-ĝ_j)/2) | <2^25 |
| 新θ前24维 | Q |
| 新bias | [Q/4,3Q/4] |

λ=1/1024通过对θ−θref除1024后RNE实现，不先用窄整数形成Q³乘积。乘积RNE→批均值RNE→正则RNE→相加的顺序与旧理论相同。

最近格点更新必须计算 RNE((2θ−ĝ)/2)，再clip到box。不能写成θ−RNE(ĝ/2)：例如整数θ为奇数而ĝ=1，前式对θ−0.5按最终坐标奇偶数舍入，后式错误地固定不动。因为box端点都是整数，先RNE后clip仍是与θ−ĝ/2最近的可行格点；ties保留偶数。保守下降证明使用lattice competitor系数1/(2η)，未套用连续投影的更强系数。

## 6. Buffer与输出前的阶段边界

eligibility输入265 words=2120 B，输出217 words=1736 B；update输入698 words=5584 B，输出74 words=592 B。二者均要求workspace长度0。索引仅来自固定循环：eligibility最大输入word264，update最大697；最后一次word load分别止于2120/5584。最大output word216/73，恰止于声明输出长度。

f0依次验证源长度/workspace长度、输出容量、全部header和完整参数/记录域。所有正常拒绝路径在第一条output store之前返回。随后全部数值及header拷贝先计算为SSA，最后才写完整成功frame。输入已验证和上述逐表达式界使合法域中没有预期的后续trap或输出域拒绝；输出数值闭合来自这些代码条件，而不是对错误值进行silent clamp修复。唯一clip是算法定义的参数投影。

Host在使用成功材料前另核完整extent、原输入bytes绑定和完整结果。资格器再对两个独立oracle核全部数字，并读原Rust Reader输出。kernel只做输入域/record-head一致性验证与opaque身份回显，不在内部重新计算SHA，也不授予来源真实性或生产使用权限。

“零写”只指声明ABI错误码的正常拒绝；它不承诺非法指针、source/output重叠、并发修改、机器故障、进程被杀或断电时的原子性。假定live、私有、互不重叠的实际buffer及可信冻结compiler/runtime。异常进程保留intent/partial artifacts，未有完整返回证据的调用不能写成0次或自动重试。

## 7. 资格能与不能支持的结论

固定人工案例检查各舍入阶段的正负偶/奇ties、mixed toward-zero、参数端点、完整n16/d12输入、最远距离、零写拒绝、实际candidate→普通Reader数值及相反评估标签的效用变化。所有原件均保留；没有挑选完成seed或隐藏下降失败。

有限资格不证明整个输入域的机器码形式化正确性；机器级信任仍包括原B3编译器、CPU ABI、Rust实现和宿主。上述是明确域内的源级算术证明。A1没有调用R1/CURRENT，没有生产owner提交，没有训练公开T/V/E，也没有两代自动采纳或RSI结论；这些仍需A2–A4的真实消费与独立科学实验。
