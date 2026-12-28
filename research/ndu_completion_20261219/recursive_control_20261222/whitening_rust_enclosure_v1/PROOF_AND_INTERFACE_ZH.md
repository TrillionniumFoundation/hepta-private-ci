# Standalone whitening：保守 binary64 整体包络 Rust 候选

## 1. 交付与适用范围

本件为 source-only 候选，未编译、未测试、未运行 rustfmt、未调用 H、模型、Reader、owner 或旧数学入口。基线固定为 main `a09f6a410113eea200c5d4651d1c61d8dc7e0fea`。原 `z_conversion.rs` 为 12,441 B / SHA256 `634634d71ec56da240fb89449705d6334cb3b78fa62a694969f6cc6872a450b1`，blob `23e9ef7089e59b5e7fdeafd1a8a8d26751deebc6`。

旧 `convert_z_to_original_q24`、旧收据、原 `maximum_absolute_quantization_error` 的“相对保存的浮点解”含义、原量化函数、原数值域及旧测试全部保留。新增独立 `enclose_z_to_original_q24`，通过私有子模块与四个显式 re-export 接线。Cargo.toml、Cargo.lock、依赖和权限均不变。新对象仅提供数值证据，不签发执行权限，不证明来源真实性、模型效能或 NDU 改善。

已读本 crate 的 Cargo.toml / lib.rs / fixed.rs 与旧 sibling tests。直接依赖仅 contracts/types；现有 fixed.rs 的 i128 乘法不是任意精度有理解算设施。本候选不新增 BigInt，不把先前固定 64/128 位参考核的能力推广到所有 f64 输入。

## 2. 问题及原反例

每行精确实数方程为 z L = s。所有 s、L 都解释为调用者给定 binary64 位模式所表示的精确实数。L 为下三角、正对角；其条目绝对值至多 10^12。原域没有最小正对角或条件数上界，维数为 driver 1..32、utility 1..8。源系数与输出域的绝对上界 M 满足 0<M<=2^29。

令 a=2^-40，r=nearest-binary64(1/3)=(2^54-1)/(3*2^54)，L=[[a,0],[1,3]]，s=[r,1]。旧反向浮点解为 [0,r]，但精确解为 [-1/(3*2^14),1/3]，所以精确第一 Q24 为 RNE(-1024/3)=-341，旧输出为 0。所有输入、旧输出、真输出均在原 maxZ=100 内。浮点零残差不能替代精确残差。

本 Rust 候选对该反例应返回 UnresolvedRounding，并保留真实包围，绝不以区间中心或旧零结果接受。先前独立有理参考及 Root 复核已证明这个反例；本候选的七个回归尚未执行。Rust 的保守未决与参考核在较高精度确定 -341 并不矛盾。

## 3. 后端前提与 subnormal / FTZ / DAZ 边界

证明的计算前提是普通标量 IEEE binary64：正常数结果按标准浮点操作正确舍入；无 fast-math 重关联、未限定的外国浮点环境或改变算术语义的编译方式。本函数不读写控制寄存器，不切舍入模式，不声称少数向量能证明任意 FFI 环境安全。未来实际部署仍需绑定同一合格编译/运行环境。

每个 whitening 算术请求先按 u64 位模式检查操作数。仅接受正常有限数和有符号零，subnormal 操作数直接返回未决。因而 DAZ 不会把一个本应非零的 subnormal 送入已接受运算。显然精确的恒等式另用位操作或返回原值：加零、减零、加相反数、相同数相减、零乘法、正分母下零除法。这些恒等式对精确实数成立，不是把“算得零”当成证明。

其余请求实际执行一次加、减、乘或除。结果非有限、subnormal、或不是上述恒等式产生的零，立即未决。后一规则覆盖 FTZ 把真非零 underflow 结果冲成零的情形。不会在这样的零周围虚构 +/-最小 subnormal 包围。对正常非零结果再用整数位模式选择一个相邻值；若所需邻居非有限或 subnormal，仍未决。正/负最小正常数在朝零方向的邻居不被接受。

本规则有意保守：即使数学真结果可精确求得，只要该路径需要 subnormal 算术或无法给有限包围，也允许 unresolved。OriginalIncrement 不做 whitening 算术；其 singleton 位模式可保留最小 subnormal 与 +/-0，随后通过精确位比较直接确定小于半个 Q24 tick 的数舍入为零。

## 4. 单步向外包围引理

设两个已接受操作数代表精确实数 x,y，真实结果 r 为 x+y、x-y、xy 或 x/y（y>0）。若命中代数恒等式，所返值恰等于 r。否则以正常 IEEE 运算得有限正常非零 f，且本方向相邻值也通过检查。

最近舍入保证 pred(f)<=r<=succ(f)；恰可表示的 r=f 也包含。下端返回 pred(f)，上端返回 succ(f)。相邻位模式对正数下端减一/上端加一，对负数下端加一/上端减一。零不用这条机械规律，而由精确恒等式处理。故每个成功的端点是正确方向的界。

结果 overflow 成无穷不进入包围；正常运算在最大有限值附近向外遇无穷也未决。除以极小正常正对角可能 overflow，仍未决；除以最小 subnormal 正对角在操作数检查阶段未决，未改变其“原 profile 数学上合法”的事实。

不使用相对误差除以接近零的量，不以条件数未知作有界相对误差承诺。区间可任意变宽，可能最终不能唯一舍入。

## 5. 三角递推与共享误差

对每个 utility 行，从 j=n-1 递减到 0。假设已保存区间 I_i 包含精确 z_i（i>j）。按 L_ij 的确切符号选端点，逐乘积、逐加法作向外包围，得到 T_j 包含 sum_{i>j} z_i L_ij。构造 N_j=[s_j-upper(T_j),s_j-lower(T_j)] 的向外端点，再除以精确正 L_jj，得到 I_j。

单步引理和区间单调性给 I_j 包含精确 z_j，倒向归纳覆盖全行。不同坐标的相关性不会损害包含关系；本候选保守地丢掉相关性，会变宽而不会缩窄真集合。源数据不被重新拟合，L 不被投影或加 ridge。

若任一端点请求失败，该坐标保持 None，已完成的更高列及早先行保留 Some([lo,hi])，随后所有尚未算的格仍 None。stopped_at=(row,column) 和两种工作计数明确记录停止位置；不自动提高精度、不重试、不改域、不以旧 f64 解回填。完整请求没有部分 Q24 输出。

## 6. 完整域检查和返回状态

数值 profile 与输入检查使用位序，避免 subnormal 在比较中被 DAZ 误当零。正数有限位序等于实数大小序；负数反向，+0/-0 在域比较上归为同一零。上三角必须是真正零位模式，正对角必须正且非零；subnormal 正对角仍合法。原上界不放宽。

错误输入仍用原 ZConversionError（shape、非有限源、超过源界、缺失 identity、错误 profile 等）。合法输入的数值未决用新增 disposition，而不是谎称 invalid / out-of-domain：

| disposition | 精确含义 |
| --- | --- |
| UniqueQ24 | 全部坐标包围在原域内，且各坐标整个闭区间只有一个 RNE 输出 |
| UnresolvedRounding | 完整有限包围在原域内，但至少一格跨过 RNE cell |
| UnresolvedDomain | 某包围与域相交且部分越界，尚未证明真值在域内或外 |
| ProvenOutOfDomain | 至少一格完整包围严格位于原闭域之外，故完整真解不合格 |
| UnresolvedArithmetic | 保守算术拒绝或工作保护停止；保留已完成坐标前缀 |

只要一格可证明在域外，整个向量即 ProvenOutOfDomain；其余格未唯一舍入不会推翻这个证明。域边界恰等于 +/-M 属于原闭域。部分越界不得截断到域内。算术 overflow 也不自动等于证明真解越界。

## 7. closed ties-even 的唯一性与整体误差

Q=2^24。RNE_Q 是实数 x 映到最近的整数 Qx、半单位恰好取偶，具有单调性。整数 k 的 cell 边界为 (k-1/2)/Q、(k+1/2)/Q；k 偶数时两端都属于该 cell，k 奇数时两端都不属于它。

因此对闭区间 [lo,hi]，RNE_Q(lo)=RNE_Q(hi)=k 当且仅当整段都输出 k。候选严格比较两个端点的整数结果，不增加 epsilon，不把“中心值相同”或“区间很窄”当成通过。端点恰好半单位时调用原 ties-even 规则，奇偶性不能放宽。

|value|<1/(2Q) 由位序直接返 0，包括最小 subnormal。其余端点在原 |value|<=2^29 域内，乘 Q 是不溢出的精确二进制移位，|scaled|<=2^53。原 floor / fractional part / parity 规则因此仍适用；在这一区间中计算 fractional part 不产生需要 subnormal 算术的小量。此处没有重定义原量化器。

UniqueQ24 时对方程的精确真解有 max_j |z_j-k_j/Q|<=1/(2Q)。新增 maximum_absolute_total_error_upper=Some(1/(2Q)) 包含整个坐标变换误差；其他 disposition 全为 None 且 q24_raw=None。旧收据的 quantization-only 字段未改名、未扩大含义。

## 8. 有界工作、内存与文件边界

每个行维数 n，非对角项数 n(n-1)/2。每项需要两次乘积端点及两次加法端点，共 4 请求；每个坐标另有两次减法端点、两次除法端点。总请求数 2*n*(n+1)，m 行最多 2*8*32*33=16,896。

endpoint_requests 计包含拒绝和精确恒等式的请求；floating_operations 只计实际端点 +,-,*,/，不计恒等式、验证、量化、整数位比较或分配。两者不是总 CPU 指令计数。公共入口从 0 开始且结构上不能超过上述帽。没有不受限循环、外部 I/O、动态精度或重求解；内存 O(mn+n^2)，新结果最大 256 个坐标，原 L 最大 1024 个系数。

两个新 Rust 文件分别低于 500 行；薄接线只增加私有模块及四个显式公共符号。当前 diff 小于 800 变更行，未运行 formatter，最终格式化结果必须在后续真实门中保存。代码由现有根 forbid(unsafe_code) 约束，没有新增 unsafe 或环境修改。

## 9. 固定七个回归与待执行门

固定七个 sibling tests 不调用旧数学 fixture：

1. 原两维 cancellation：保存旧 raw [0,5592405]；新未决且区间覆盖真负值并跨零。
2. 非 dyadic 中间解导致的四个 signed half 边界：不允许用包围中心接受。
3. OriginalIncrement 的 +/-半单位、+/-三半单位、+0/-0、+/-最小 subnormal：原字 singleton、raw [0,0,2,-2,0,0,0,0]、零求解工作。
4. maxZ 边界部分越域与完整越域状态不同，不 clipping。
5. 大对角、零对角拒绝、最小 subnormal 对角的未决与已完成坐标前缀。
6. 正常最小对角导致 overflow；MIN_POSITIVE*0.5 的 underflow 返回未决，不切换浮点环境。
7. shape、NaN、源超界、缺失 source identity 的错误边界。

这些都是候选测试，尚无编译或 PASS 声称。未触碰当前 Riccati checkout/target。Root 与 Rust 代理先审完整源/patch，再决定新的隔离 checkout 和正常 just test -> just fix -> just fmt 门；fix/fmt 后不自动重跑测试。任何首错保留，不能改输入或降低门槛掩盖失败。

## 10. 审阅结论的实际边界

新增 API 解决的是“整体坐标变换能否安全唯一量化”的证据缺口。它可以诚实未决，既不表示原问题数学上无解，也不表示真值一定跨边界。不同于旧单个浮点解，它不会把 cancellation 错误伪装为半个 Q24 tick 以内的整体误差。

原有有理参考与已完成 Root 独立复核仍是独立证据，不是本 Rust 源已运行的替代。后续实际使用还须固定输入来源、编译环境及调用侧行为；本件没有 owner 接线、生产部署或模型改进结果。
