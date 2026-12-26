# 原始 F64 四格 simplex→Hamilton Q52 的固定 18-limb 精确算法

## 范围与原来源

目标严格等于已冻 pen_dynamic_joint_v2.py（blob d3e163ff339d58d928b5a62c1298ff858e5ec310）95–143行：先把原始有限 binary64 精确解释为有理数，做四格欧氏单纯形投影，再用最大余数法量化到 Q=2^52。cell 顺序为 00/10/01/11，所有相等余数按原 cell 索引取先。此稿不更改该 Python、128/64/64 split、lambda、HEADS、候选或任何质量门。

本算法没有 raw 先 RNE 到 Q52 的步骤。因此它与旧文8f139d03所列的“未选择 i128 近似 profile”不同；本稿的新候选目标是数学上完全相同的精确 Fraction profile。没有读取 PEN、CAL 或 UJI 数据。

输入是四个原始 u64 位词。JSON 用16位小写hex表示一个数值位词；Rust入口接 [u64;4]，不是以F64或JS Number重新序列化的值。±0原词保留，但数值同为0。NaN、无穷及 |z|>2^64 拒绝。

## 1. 精确 dyadic 解码

令 E 为11位指数域，f 为52位fraction域，s为符号。取 D=2^1074。
- subnormal/zero（E=0）：k=s*f；
- normal（1≤E≤1087）：m=2^52+f，k=s*m*2^(E−1)。

证明：normal 的实值为 s*m*2^(E−1075)，乘D即得。subnormal 为 s*f*2^(-1074)，乘D亦得。normal域上界要求 E<1087，或 E=1087且f=0；等价于 |z|≤2^64。所以 z=k/D，且 |k|≤K=2^1138，包含端点等号。

原Python raw_words 是 struct.pack('<d', value).hex() 的小端字节串；本JSON用u64数值的16位hex。例如1.0的前者是000000000000f03f，后者是3ff0000000000000。未来接线必须按8个原字节作u64::from_le_bytes（或等价整数装配），保留原字节身份，不经浮点/Number重编码。

源码直接解码位词，没有F64算术、denormal flush 或RNE步骤。上游如何得到原F64词仍是独立数值合同，本 primitive 不替代上游 affine/FENV 准入。

## 2. Active set 与共同整数分母

将 k 按降序稳定排序，令 S_j 是前 j 项之和。定义
rho=max{j∈{1,2,3,4}: j*k_(j)>S_j−D}。

j=1必满足，因此rho存在。令 theta=(S_rho−D)/(rho D)。对 i≤rho，k_(i)/D>theta。若rho<4，rho+1的条件不成立，移项给 k_(rho+1)/D≤theta；更后的值同样不大于theta。

于是
A_i=max(rho*k_i−S_rho+D,0)，
p_i=A_i/(rho D)，
sum_i A_i=rho D。
这些p非负、和为1，满足欧氏投影KKT条件 p_i=max(z_i−theta,0)。目标严格凸，故它是唯一的四格simplex投影。该证明也说明active边界必须用严格大于；零坐标不算positive active。

独立 oracle 不排序求rho，而是枚举15个非空cell子集。对每个子集S直接解theta=(sum_S z−1)/|S|，检查active严格正、inactive不正、和为1；唯一满足者给同一投影。它使用独立的归约有理算术和普通大整数除法，目的仅是交叉核验，不借主算法的rho或A。

## 3. 没有大整数除法的 exact Hamilton

令 B_i=A_i<<52。需计算 floor(B_i/(rho D))。记 B_i=D*t_i+r_i，0≤r_i<D。若t_i=rho*q_i+s_i，0≤s_i<rho，则
B_i/(rho D)=q_i+s_i/rho+r_i/(rho D)，
后两项之和严格小于1。因此
q_i=floor((B_i>>1074)/rho)。
这一步仅对小整数t_i除以rho；不作多limb除法。

余数取
R_i=B_i−q_i*rho D，0≤R_i<rho D。
全部cell共有分母rho D，所以R_i的整数顺序就是Fraction小数余数的精确顺序。令h=Q−sum q_i。由sum B_i=Q*rho D可知
h=sum R_i/(rho D)∈{0,1,2,3}。
向前h个最大R、同R时最小原cell索引各加1，即与已冻Python的Hamilton结果逐整数相等。

坐标误差严格小于1/Q：未加1的误差为−R_i/(rho D Q)，绝对值<1/Q；被加1者R_i>0。最后一点由 h<正余数个数 推出，故其误差 (rho D−R_i)/(rho D Q)也严格<1/Q。这只是相对于投影提案的量化误差，不是相对于真实条件law的统计置信界。

## 4. 1152-bit界与唯一小除法

所有界按实际表达式次序使用：
- |k_i|≤2^1138；
- |S_j|≤4K=2^1140；
- |j*k_(j)|≤4K，|S_j−D|≤4K+D；
- |rho*k_i−S_rho+D|≤8K+D<2^1142；
- 建立simplex恒等式后，0≤A_i≤rho D≤2^1076；
- 0≤B_i≤rho D Q≤2^1128；
- 0≤B_i>>1074≤rho Q≤2^54；
- q_i≤Q，q_i*rho≤2^54，R_i<rho D。

因此所有有符号数值中间量严格落入18×u64二补码有符号范围 (−2^1151,2^1151)。不是把一个1074位右移偷偷放进i128。normal解码最大移位1086，位词组装到18limb；B固定左移52；B右移1074后只剩至多55位的非负小整数。唯一除法是这个u64数除以rho≤4，最多4次。

原Fraction profile的1200-bit结果帽也不会在上述数学域中改变结果：prefix/threshold的归约numerator至多1142bit，denominator至多1077bit，投影/余数更小，乘Q后的numerator至多1129bit。其内部归约/比较采用更宽临时值；独立oracle分别检查1200-bit归约结果和2401-bit中间数。新candidate的1152-bit profile不把oracle的宽乘积计入自身原生算法。

## 5. 源码实现与边界

projectExactQ52 是有界BigInt参考，所有原始词、k、A、floor和R前缀保留。step_limit≤4096；最终所有验证完成后才置complete。拒绝保留first_error、phase和已经完成的原件，不产生成功counts。它没有GCD或大整数除法。

Rust project_q52([u64;4],limb_limit) 使用固定 [u64;18] 二补码：
- overflowing_add逐limb进位，按输入/输出符号检查有符号溢出；
- neg是逐limb取反加1，并拒绝最小负值取反溢出；
- small multiply只做最多4次加法；
- 稳定四元素插入排序，比较由符号和高位limb决定；
- 左移52与右移1074均为显式跨limb位拼接；
- 非负R排序、small u64除法、checked计数更新；
- 不分配Vec，不依赖BigInt库，不导入F64算术。

静态上界：最多58次18-limb加法、28次neg、41次比较（每次至多18limb）、4次18-limb左移；12次from_shifted至多24limb访问，4次above1074至多8访问。故显式limb循环访问≤2390，声明的8192帽有余量。这是源码逻辑上界，未编译、未测时、未声明性能收益。其它常数指令、栈布局、编译器产物和外层费用不被说成零。

Rust源码目前仅source-only。BigInt/oracle的资格不等于Rust已编译，更不等于HIA后端已支持1152位算术。接入旧候选前还需实际编译、原F64词与native输入绑定、完整固定表逐字比较、异常前缀/调用费用和原profile接线。

## 6. 冻结边界例

26个固定输入，不生成随机样本。19个合法域例、6个非法数据域/格式例、1个预算失败例。独立oracle忽略candidate预算，故其20个数学合法输入返回、6个拒绝。固定入口共275条检查，逐合法例核手算Q52、rho、原位词、oracle active set、四个投影有理值完全相同以及仅4次small division。

覆盖：
- ±0、相同1、全部±2^64、极端单顶点和三格平局；
- 两active、active恰达边界、1的上下邻F64；
- 最小subnormal、最大subnormal、最小normal、正负subnormal；
- 非相同坐标而Hamilton余数相等；
- exact common translation；
- NaN/Inf/超±2^64/形状/非canonical词；
- step_limit=0下先保留原输入、decode尝试前缀，complete=false。

最有识别力的例：z=(0,0,2^−1074,−1)。rho=3，A=(D−1,D−1,D+2,0)。若q=floor(Q/3)，Hamilton输出(q,q,q+1,0)。把raw先RNE到Q52会把subnormal抹为0，再按平局给cell0，输出(q+1,q,q,0)，与当前精确Fraction profile不同。负subnormal例同样将应加1的位置移到cell1。

所有固定输入和期望先冻结；只许可新的固定资格入口一次。原19-call NDU参考不重跑。任何意外失败必须保存首个完整结果，不自动修改门重试。没有Python候选、训练、模型、PEN/CAL/UJI、H/宿主、HIA或普通ref操作。

Typed Rust只接[u64;4]，因此26个JSON案例中C24形状错误和C25词格式错误属于adapter-only门，不得伪称进入Rust；未来原生表是24次可表示输入，另外两例必须在适配器以0 native调用拒绝。当前仅冻结资格，未调用新candidate/oracle入口，等待Root对这一套固定源明确授权。
