# 仿射联合观察下界的有限整数实现 V1

状态：SOURCE_ONLY，待独立源码审阅和固定资格执行。新手写实现共414行，两个入口属于同一小型实现组；9件旧依赖逐字复制自已审Dyadic包，未修改其源码。

## 1. 两个入口

`joint_observation_floor(FloorRequest, deadline_ns=..., operation_limit=8192)` 接受明确的计数端点，返回完整分支系数、基本/改进下界、共同分母指数、支持分类及原数值JSON字节。

`request_from_quantized_bridge(QuantizedBridge, deadline_ns=..., operation_limit=8192)` 接受原包名义类，从原base_grid/end_grid构造请求，并精确验证这些计数与backend的belief/kernel基点、方向和半径对应。它只返回请求和独立工作记录，不调用量化器或下界入口；调用方随后显式执行一次下界入口。

适配器未读取或重建上游source/evidence wire全文，original_wire_bytes_verified=false；其来源摘要是声明引用，不能当成来源认证。原件须由外层已有Dyadic原件包保存和核验。critic数值、上游误差、物理校准和原执行成功不由此适配器证明。

两个入口均无模型、训练、NDU求根、旧quantize_endpoints或directional_moments调用。依赖初始化会导入原类和函数定义，但不会执行这些科学函数。

## 2. 数值域

N/Y均为1至4；1≤q≤61，0≤r≤60，q+r+3≤64，Q=2^q。参数段为0≤s≤2^-r。输入必须为确切tuple/int，bool不算计数；两端完整belief行及kernel的完整j,y行均恰为Q。行和先核坐标及余额再扣减，所有准入完成后才编码或计算，不修补非法概率。

每分支a=ΣB0L0、c=ΣB1L1、s=Σ(B0L1+B1L0)。a,c≤Q²≤2^122，s≤2Q²≤2^123，所有非负前缀亦满足。每个i,j迭代后核界，末尾再核128位上限。基本分子min(a,c)，改进分子max(min(a,c),min(2a,s,2c))，共同分母2^(2q+1)。数值2^123的bit_length是124，不是123；u128也不是单字u64。

一观察退化通过一般公式返回精确1。恒零、出生、消失及仅内部可见的分支返回0下界和准确类别。all_branches_positive仅说明所有声明观察在该仿射模型闭段正值。

适配器先核Fraction确切类、整数内部字段、分子幅值≤64位、0<分母≤Q，再核分母整除Q。基点恢复值n·(Q/d)须等于计数，方向恢复值须等于(end−base)·2^r。未通过比较的带符号中间幅值仍小于2^125；这是与核心非负u128系数不同的表示义务。该入口不新建Fraction、不运行gcd或再次舍入。

## 3. 工作与时间

复用原Work、BridgeError、BridgeDeadline、WorkSnapshot。有效终点是调用者deadline与启动后5秒的较早者；operation_limit限定1至8192。无效顶层deadline/limit在建Work前抛错，不能伪造工作快照。

N=Y=4且有两项上游身份时，按源码图保守计数：下界入口至多1117个Work attempts，适配器至多1439个。每个require、整数操作、命名effect各计一次；Python对象、哈希字节、内存分配和完整宿主成本不由这个逻辑计数覆盖。系数乘法恰4N²Y次，另一次Q²乘法。全部循环受N/Y、固定字段及64字符上限约束，没有按Q或外部日志大小枚举。

每个Work操作、wire、finish及最终返回均检查时钟。耗尽或超时传播原类型，不返回半结果。原Work.require在条件失败时已完成该次require；不能机械要求所有拒绝的attempt/completed均相差1。

## 4. 数值字节和容量

source/evidence为ASCII JSON，固定sort_keys、无空格分隔、ensure_ascii、禁止NaN。计数与系数均为确切十进制字符串。domain、轴顺序、来源、q/r和分类进入原字节；SHA只绑定字节，不提供认证。

source最多136个19位计数字符串，含引号/分隔不超过2992B。容器、4个32字符标签、9个摘要、最多64字符innovation的最坏ASCII转义、两个上游身份及固定键/域合计采用5199B保守余量，完整source≤8191B。evidence最多4分支，每个5个至多39位整数、标签和支持类别，加固定字段保守≤4096B。两者各自硬帽16384B；编码前界来自准入尺寸，编码后核实际长度。这不是进程内存或序列化峰值内存的证明。

两种wire分别返回原bytes、长度和SHA。work/time不混入数值身份；相同数值SHA不能推断相同实际成本。外层资格仍须保留完整输入/输出/异常，再运行独立检查器。

## 5. 范围与下一份资格

true_joint_law_floor、physical_calibration、full_host_cost固定None，execution_authority固定DENY_ALL。未知δ没有参与算式；真实q_*另需全段共同误差及明确位宽的减法比较。

建议下一份资格固定28次直接调用（10返回、18拒绝）及7次适配器调用（2返回、5拒绝）。这是待独立写定的设计；最终案例和调用上限须在首次执行前冻结，当前实际调用为0。

直接正例覆盖单观察、常数两观察、中点降至端点一半、内部出生、单端出生/消失、恒零、q=61、最小单位联合支持、N=Y=4、非恒定Bernstein改进。拒绝覆盖类型、尺寸、位宽、行和、来源字段、预算、deadline和顶层前置错误。

适配器正例须明确为合成接口fixture或真实已收取Dyadic原件，不能将手工名义类冒称真实量化结果。至少拒绝错误基点、方向、半径、非网格分母和缺原身份。资格不重跑旧24+8，不追改旧q_floor_verified=false，不触碰UNKNOWN。

当前未运行AST、候选、参考、编译、provider、native或Git refs。SOURCE_ONLY不代表已完成运行资格。
