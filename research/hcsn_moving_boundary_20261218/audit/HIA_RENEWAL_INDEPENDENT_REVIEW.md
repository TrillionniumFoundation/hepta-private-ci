# HIA 数值条件与 refractory renewal：独立只读审阅

审阅对象为本轮 `HIA_NUMERICAL_CONTRACT_ZH.md` 和 `REFRACTORY_RENEWAL_CLOSURE.md`。未运行模拟、求积或计时。对应 SHA-256 见配套 JSON。

## 结论

未发现实质公式错误。建议 renewal 文明确写出初始条件 `x0>0, N0=0, rho(x,0)=delta(x-x0), R(0)=0`，并说明无穷远无概率通量。当前正文的第一事件核隐含了这个初值；仅凭“无初始 refractory mass”本身还不能单独推出总质量等于一。

## Renewal 推导核对

1. **日历时间和 reset 一致。** 活跃 margin 的漂移为 mu-b'(t)。在事件后 r 时间释放时，绝对状态设置为 b(release)+xr；因此重置后第一事件密度是 f(t;s+r,xr)，不能改写为仅依赖 t-s 的卷积，除非系数确实不随日历时间变化。释放时刻是停止时刻加固定延迟，仍为停止时刻；相应 Brownian 未来增量可应用强 Markov 性。refractory 时没有活跃扩散，后台 Brownian 的存在不改变该约定。
2. **概率通量正确。** Dirichlet 边界 rho(0,t)=0 消去边界平流项，流出率为 sigma²*rho_x(0+,t)/2。释放源 J(t-r)delta(x-xr) 使活跃质量导数为 -J(t)+J(t-r)。R(t) 的窗口积分导数与其相消。J 是期望事件强度，积分可超过一，正文正确区分于首次首达概率。
3. **非爆炸界正确。** 首次事件后每个新事件前至少经过一个长度 r 的 refractory interval，故 N_T<=1+floor(T/r)。正初始/重置 margin 使实际活跃时长严格为正；当余下活跃时长为零时，最高代的概率为零。宽松整数界仍正确。
4. **有限更新式正确。** 每次 K 消耗至少 r 日历时间；在 [0,T] 上 K 的足够高次幂为零。因此 J=sum K^n j0 是有限因果展开。若两个局部可积解之差 D=KD，迭代到消失的幂即得 D=0，不需要额外收缩率假设。
5. **r 的求导约定正确。** K_r 包括上限 t-r 和 release argument s+r 两项。上限项为 -J(t-r)f(t;t,xr)，由于 xr>0 且短时 Gaussian 首达密度以 exp[-xr²/(2sigma²h)]/h^(3/2) 趋零，其极限为零。r 对 release 日历时刻的导数不能省略。正文保留 polygon knot 处单侧/分段资格限制是合适的。
6. **常漂移参照正确。** Laplace transform exp[-(a+sqrt(a²+2q sigma²))*x/sigma²] 对距离 x 相乘；故 n 个活跃周期的和与 tau_(x0+(n-1)xr) 同分布，再加 (n-1)r。a>0 时 q->0 得 exp[-2ax/sigma²]<1，正确保留永不再发火的 defective mass。E[N] 的尾和与 E[N²] 的 (2n-1) 尾和均正确。
7. **范围没有被扩大。** 固定 forecast-origin 信息下整段确定性 boundary 可以使用此闭合；如果每次 release 用新随机信息重新预测 boundary，需要相应联合或过滤模型，不能继续称为同一冻结 deterministic renewal。

## HIA 数值条件核对

- 直接误差恒等式的 numerator 为 eF-k eG+(P-G)ek-ek eG，denominator 为 1-k-ek，符号正确。
- 在 0<=G<=P<=1 和 |ek|<1-k 下，给出的绝对误差上界成立。k=.99、三项预算4e-7得到约1.20e-4，数值量级正确；文件已明确k误差是假设而非HIA测量。
- Bq=AT+qCq、F-G=qLq 和 P=F+(AT/Cq)Lq 均由有限期限积分分部精确成立。其非负 kernel/入口通量表示正确；数值积分资格仍须另做。
- 有符号64位原始整数的Q27最大实数为2^36-2^-27，exp(32)超出该域；浮点门槛不可直接复制到该定点格式。
- 固定sigma/times/grid的矩阵缓存、量化程序字面导数与实数影子导数、旧Q27回放与本轮FP64梯度之间的区分均正确。

这些审阅结论属于公式与语义核对，未转化为已完成 renewal 数值求解或 HIA 原生执行的声明。
