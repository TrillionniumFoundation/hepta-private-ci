# 增量 QR 第二阶段证书：独立审查与实例证据

日期：2026-12-06 America/New_York。基线源提交：840a1897148e9876e6d5a569b1a0a9426aaa0f09。

执行环境在传输前离线，本修订稿依据已保留的推导、已完成的源码回读和实际 oracle 输出重新整理。本文是新修订字节；已执行 oracle、原始输出、trace 和已编译源的 SHA256 均保持不变。没有把重写文档记为新的实验。

## 1. 数学结论

固定 Q=2^24。令 Q24 输入、目标、prior、正则项整数分别为 X_t、Y_t、P、Lambda。受控构造器产生：

G48 = Lambda Q I + sum_t X_t X_t^T
H48 = Lambda P + sum_t X_t Y_t^T

实数参考 G=G48/Q²，H=H48/Q²，lambda=Lambda/Q>0。对任意实向量 z：

z^T G z = lambda ||z||² + sum_t (x_t^T z)² >= lambda ||z||²。

故 G 对称正定，||G^-1||2<=1/lambda，每个 inverse 元素绝对值<=1/lambda，从而 ||G^-1||inf<=p/lambda。令 M=max_i sum_j abs(G48_ij)、L=Lambda Q，则精确整数条件

p M <= 1,000,000 L

是 cond_inf(G)<=10^6 的充分条件。该证明不使用任何浮点近似 inverse B，因此不再需要旧 B 证书的 ||I-GB||<1 前提。不能一面继续使用 B 的数值上界，一面删除 B 的有效性检查；本候选已把这套依赖整体替换为受控 Gram 的谱下界。

## 2. 可信构造、范围与原生源码

上述结论依赖实际 G 来自指定 Gram 构造。只检查任意注入矩阵的对称性、正对角线或大小不够。例如假称 lambda=1 而注入 diag(1,10^-12)，粗略 pM/lambda 很小，真实 condition 却约为10^12。表示、Lambda、prior、维度和样本集合必须固定；对错误样本集合算出的正确证书仍不是指定任务的证书。

已审查 Stats 的私有 gram/rhs/p/k/lambda/rows 字段、new 的 prior 验证、add 的范围和数量限制。exact() 仅返回不可变切片。当前 p<=65、k<=16、n<=256，|X|,|Y|,|P|<=8Q=2^27，1<=Lambda<=8Q，所以：

- 每个样本乘积绝对值<=2^54，256项绝对和<=2^62。
- Gram元素绝对值<=2^62+2^51=4613937818241073152。
- RHS元素绝对值<=2^62+2^54=4629700416936869888。
- M<=299905958185669754880。
- pM<=19493887282068534067200，仅75 bits。
- gate右侧<=2251799813685248000000。

因此当前受控路径的普通 i128 运算、abs、行和和gate比较不会溢出。若放宽上限或引入反序列化/任意G注入，须重证或改用checked运算，不能依赖debug溢出panic。Rust整数cast与溢出语义见 https://doc.rust-lang.org/reference/expressions/operator-expr.html 。

初次静态审查的未rustfmt工作字节SHA为：certificate.rs=294d247af57158bf78d9b3e59ecd04920917ae2d5bd4cb1de3692babae3ed9b2；ridge.rs=cf25a57ce9d9276fc19c508e1dbfaf031a787be340d1629bfd15f45f7d2eafcc。它们不是编译源SHA。

root在首次执行前rustfmt并发布源提交。本审查又直接从提交840a189回读最终certificate.rs和ridge.rs，重新检查相同构造与区间逻辑，并计算SHA确认：

- 已发布已测试 certificate.rs：b3a324c8fcc70795f29eb1782614cf33ee27c533dc67ca1712f969205cb101d5。
- 已发布已测试 ridge.rs：1b0fdd693f01ff10c12aad284a636b4b5143e4210f24c0fb9fdd4fcf75615e6d。

精确blob和URL见PUBLISHED_SOURCE_READBACK.json。root提供的已编译qualify.rs SHA为289806aff431141e81753517d5956f9476cf4ba7c519ff377649efa8d36e8e16；本轮最终提交readback对象为前述两个文件，不把未格式化harness的初次审查冒充为已编译harness回读。

## 3. 区间残差合同和已修正的问题

逐输出列检查：

r_a = ||G w_a - h_a||inf / (||G||inf ||w_a||inf + ||h_a||inf)。

W按实际有限binary64比特解释为精确实数，G/H按精确Q48整数解释。分子用上界N_up，分母必须用下界D_lo>0，向上舍入N_up/D_lo才得到r上界。真实分母为零当且仅当W列和H列都精确为零；代码直接检查原始W/H，不用舍入到零冒充这一事实。

源码中的零乘法特判仅用于精确零操作数。非零乘法即使下溢到0，也继续next_down/next_up，正确保留正负minsub端点。每一步乘、加、减都向外舍入。W和最终residual端点拒绝非有限值；NaN不能绕过比较。真实零列被显式识别。阈值以向上舍入relative再向上乘精确整数10^10与1比较，保持精确十进制1/10^10门槛。

本次指出并由root在首次执行前修正：原q48缩放使用powi(2)，已改成精确常量281474976710656.0。Rust公开powi合同的精度未规定，不能把某个平台常见实现当成证明前提。官方文档：https://doc.rust-lang.org/std/primitive.f64.html#method.powi 。

q48的integer->f64->i128回转方向判定在当前有界调用域有效：浮点值是整数且远离i128饱和端。该方法不是任意i128的普遍转换器；例如i128::MAX的饱和反向cast会破坏相等判据。编译器和执行环境还须维持IEEE基本算术语义，不能启用改变语义的fast-math、FTZ/DAZ或未声明舍入模式。

## 4. 不求inverse的更紧O(p²)界

冻结实验保留原p界；下列替代只作后续预注册coverage建议。

令 B=lambda G^-1，则0<B<=I和B²<=B。对行i令d=Bii，有sum_{j!=i}Bij²<=d-d²。行绝对和<=d+sqrt((p-1)d(1-d))。设t=2d-1，Cauchy–Schwarz给出该量<=(1+sqrt(p))/2。因此：

||G^-1||inf <= (1+sqrt(p))/(2lambda)。

取整数s=ceil_sqrt(p)，可使用纯整数充分gate：

(s+1)M <= 2*10^6*L。

它不需要浮点sqrt或大Q48数值平方。直接平方的等价比较可能溢出i128，不宜机械采用。另令delta=min_i(G48_ii-sum_{j!=i}|G48_ij|)，delta>0时，从最大坐标直接推出||G48^-1||inf<=1/delta，故M<=10^6 delta也是充分gate。

还可令U=min(M,trace(G48)-(p-1)L)，由谱区间得到
||G48^-1||inf <= (1+s)/(2L) - (s-1)/(2U)。
但交叉相乘引入M*U，需要checked/约分/大整数，当前无需为更紧而增加实现风险。

## 5. residual阈值不自动推出Q24一致

若w*=G^-1h、epsilon为上述归一化残差，kappa epsilon<1且w*!=0，则

||w-w*||inf/||w*||inf <= 2 kappa epsilon/(1-kappa epsilon)。

证明由||w-w*||<=||G^-1||||Gw-h||、||h||<=||G||||w*||、||w||<=||w*||+||w-w*||移项得到。kappa<=10^6、epsilon<=10^-10只给出约2.0002e-4的最坏相对解误差，不能自动证明Q24逐值一致。

可额外用E_a=(p/lambda) N_up建真解区间[w_ja-E_a,w_ja+E_a]。如果整个区间按冻结的ties-away-from-zero规则落入同一Q24格，才获得该实例的舍入证明。这不是修改原实验gate。

## 6. 独立Fraction oracle实际运行

Mac命令和job见EXECUTION.json。执行为/usr/bin/python3，job=1a24e19141b-e37d-15926，exit0、stderr0 bytes、stdout25951 bytes，耗时239061083ns。时间为2026-12-07T01:23:16.396140Z至01:23:16.635331Z。它是oracle检查时间，不是训练benchmark。

oracle源码SHA：dc0e4838fc0b30ea0d7376e2ebb11687b1de401ed3b6febb8eef08ed9c11d857。
原始stdout SHA：bf03a601c53d5fdf31248d91fec99ea6317f9cd567c9dd903484a59cba7ab775。
原始结果位于上级目录oracle_independent_result.json；本目录不重复这25KB原始输出。

七个固定trace为p4@n16、p15@n1/16/256、p65@n1/16/256，seed7。oracle独立重建prior与deterministic fixture，G/H逐整数完全一致。七个trace共有14个输出列、488个residual分量，全部N_up>=真实分子、0<D_lo<=真实分母、relative_up>=N_up/D_lo且<=精确1/10^10。36个primitive trace全部精确包络通过，含11个精确零和4个非零但小于最小正subnormal的结果。

使用实际N_up和仍然保守的p/lambda界，488/488个系数的真解区间全部位于单一Q24舍入格。这是七个固定trace的实例级数学证书。它不覆盖root全部7392个prefix；后者的Q24一致是独立原生观测gate，不能把488个实例证明外推为全部prefix已获证。

本审查没有执行拟合、模型forward或任务效用评估。全称数学证明、源码审查、实际trace核验和性能观测是不同层次的证据，分别保留。
