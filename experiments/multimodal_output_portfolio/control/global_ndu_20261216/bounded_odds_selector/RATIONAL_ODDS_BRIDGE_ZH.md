# 更窄有理 odds 的局部 Bellman 夹界与 u64 接口

## 1. 范围、来源与状态

本页只推导两个新局部 selector 的数学/整数合同，不修改、导入或执行旧 R20/R21 HIA 源，不扩充原 830 native + 830 VM 门。
无 actor、RNG、CDF、积分、oracle 病例或训练运行。
固定真实 odds 为 R*=exp(3)，源于现有 logits=1.5*tanh(raw)；只覆盖已声明的固定风险 entropic NDU 子类。

已实读的源锚：

- 既有逐状态放松证明：22d32dd71c6577bab5549bf122c6cc9559d7b5e9。
- 旧 R21 assembly：2ec8962b8140c7bd4b596119af31db8eb9828a03。
- 既有整数输入量化合同：cc8f57e164865b94dc454e368417bdab0e8abe4c。
- 原 R21 Core：653cd7216fc2fe45bb227ee6226ac2ef88cbbbee，既有静审 d4601b1d3faf3a46a6cf45faa13cf773ccd3bc27；本页不把静审称 native 通过。

拟采用公共分母 b=1000，Rlo=20085/1000，Rhi=20086/1000。
保留未约分 (a,b) 是新 ABI 的明确约定，不要求 native 执行 gcd。
旧候选/teacher 的 exp(3) policy 因子不替换成这两个数；它们只提供独立局部放松夹界。

## 2. exp(3) 的精确有理夹界

令 S12=sum(n=0..12) 3^n/n!。
全部项正，所以 S12<exp(3)。
从第13项开始，后续相邻项比值不超过3/14，故

S12 < exp(3) <= S12 + (3^13/13!)/(1-3/14) =: U12。

这里完全不依赖 libm、Decimal exp 或经验近似。
用 A0=1、An=n*A(n-1)+3^n 可得

S12 = 9620848953 / 479001600，
U12 = 1375803720801 / 68497228800。

两个端点比较可复核为整数恒等式：

1000*9620848953 - 20085*479001600 = 101817000 > 0；
20086*68497228800 - 1000*1375803720801 = 31616875800 > 0。

因此严格有 20085/1000 < exp(3) < 20086/1000。
以上是证明中的有限整数等式，未新增一次数值 gate 或声称已有新程序验收。

## 3. 有理 odds 的精确前缀公式

对 K 个合法动作，1<=K<=5，记 q_(1)<=...<=q_(K)，S=sum q_i，Sk=sum(i<=k) q_(i)。
既有线性分式证明给

T_(a/b)(q) = min(k=0..K) [b*S+(a-b)*Sk] / [b*K+(a-b)*k]。

记 Nk=b*S+(a-b)*Sk、Dk=b*K+(a-b)*k。
b>0、a>=b 保证 Dk>0。比较 Nk/Dk 不需要除法，只比较两个交叉乘。

Canonical tie 必须保留：

1. 五槽中非法动作以65536作排序 sentinel；所有原输入仍须各自是 u16，包括 inactive。
2. 只用严格大于的交换实现稳定排序，q 相同时保留原 action index 的次序。
3. 先初始化 k=0：N0=b*S、D0=b*K、highmask=0。
4. 按 k=1,...,K 顺序，只在 Nk*Dbest < Nbest*Dk 时替换；相等保留旧值。
5. highmask 记录被赋高权 a 的 prefix 动作，和输入 legal_mask 是不同字段。

k=0、k=K 都是 uniform；K=1 或全部 q 相同时，最小 k=0，highmask 可以为0。
不能因 highmask=0 把合法输出当 invalid，也不能把 N0,D0 留成旧整数 odds 的 S,K。
输出 N/D 不约分，canonical 由排序与最小 k 决定。

如需恢复局部最优概率，合法 i 在 highmask 内给 p_i=a/D，否则 p_i=b/D；非法动作概率0。
每个状态单独存在这样的最优混合，不证明它们能由同一个85维参数同时表示。

## 4. 所有合法算术的 u64 范围

新 profile 为 a∈{20085,20086}、b=1000、0<=q_i<=65535、legal_mask∈[1,31]。
以下上界取 a=20086；a=20085 更小。

| 量 | 统一上界 |
| --- | ---: |
| K | 5 |
| S、Sk | 327675 |
| a-b | 19086 |
| Dk | 100430 < 2^17 |
| Nk | 6581680050 < 2^33 |
| 任意两个候选的 Nk*Dj | 660998127421500 < 2^50 |

理由为 Nk<=Dk*65535，Dk<=5a；于是交叉乘<=65535*(5a)^2。
直线展开中即使计算了 k>K 的未选候选，rank padding 的 q 为0，仍有 Sk=S、Dk<=100430，所以上表继续成立；其 take-prefix 必须由 k<=K 屏蔽。
排序 sentinel 只用于比较，在参与 prefix sum 前按合法 rank 置零，不能把65536加入 S。

这里的无溢出证明只针对合法域。
旧源码对非法 u64 输入仍可能先执行 wrap 算术，最后由 input_invalid 选择0；因为没有除法、访问内存或 trapping arithmetic，这与拒绝输出相容。
不应把这些非法路径也写成“所有中间值均未 wrap”。

## 5. 新 packed word 与无损 host 边界

定义新格式

packed = N*2^22 + D*32 + highmask。

0<=highmask<=31，D<=100430<2^17，所以 D*32+highmask<2^22。
N<2^33，故 packed<2^55<2^64；字段不重叠。
合法输出 D>=1000，因而 packed>=32000>0；invalid 仍可用0表示。

精确 host 解码：

highmask = packed mod32；
D = floor(packed/32) mod2^17；
N = floor(packed/2^22)。

这些除法只发生于有任意精度整数的 host 解码；native selector 本体仍只需乘法、加法、比较、选择与位操作。

新格式必须有新版本标识。旧格式使用 N*4096+D*32+mask，旧解码器不能读取新字。
特别是 packed 可能超过2^53，不能经过 JavaScript Number 或 binary64 再恢复整数。
可接受原始 u64 bytes、原始 JSON bytes 配合无损整数解析，或十进制字符串/BigInt；若只收到已舍入浮点，必须拒绝，不能靠后续 cast 修复。

一个合法、可手核的反例为 K5、q=(65534,65534,65535,65535,65535)、Rhi。
最优 prefix 为 k=2，N=2829236848、D=43172、highmask=3；
packed=11866679429895299，是大于2^53的奇数，binary64 不能精确表示。
这说明 host 无损要求不是仅由保守最大值产生的假设风险。

## 6. Sharp 局部 odds 差距

令1<Rlo<Rhi，W=maxlegal(q)-minlegal(q)。
取 Rhi 的一个最优 high prefix H，大小为k；用同一H构造Rlo可行分布。
由最小化定义，

0<=T_Rlo(q)-T_Rhi(q)
<= E_(p_Rlo,H)[q]-E_(p_Rhi,H)[q]
<= W * TV(p_Rlo,H,p_Rhi,H)。

当k=0或K，两分布均uniform，差为0。
其余情况下 high 与 low 两组的概率差方向相反，精确有

此处 TV=(1/2)sum_i|p_Rlo,H(i)-p_Rhi,H(i)|。精确式为

TV = k(K-k)(Rhi-Rlo) /
     [(K+(Rlo-1)k)(K+(Rhi-1)k)]。

置 r=(K-k)/k。K<=5给0<r<=4，TV=(Rhi-Rlo)*r/[(Rlo+r)(Rhi+r)]。
函数 r/[(Rlo+r)(Rhi+r)] 的导数分子为 Rlo*Rhi-r^2；本profile满足 Rlo*Rhi>16，所以该函数在[0,4]递增。
因此本profile的最优统一常数为

C = 4*(1/1000)/[(Rlo+4)(Rhi+4)]
  = 400/58011131 < 1/145000，

0<=T_Rlo(q)-T_Rhi(q)<=C*W。

K5、q=(c,c+W,c+W,c+W,c+W)时，两R的最优high集合都是第一个动作，差恰 C*W，故常数锐利；c可以严格正。
旧R20/R21的统一常数是1/150，二者的比为58011131/60000，约966.85。
这是两个统一 worst-case odds 常数的比较，不宣称每个实际总区间都缩小966倍；输入包络和转移误差可能占主导。

## 7. 输入区间、量化和 Bellman 方向

对共同合法动作集，T_R逐坐标保序、对R非增、正齐次且supnorm 1-Lipschitz。
若真实 q 在同一有理区间 [a_i,b_i]，正尺度Delta给 l_i=floor(a_i/Delta)、u_i=ceil(b_i/Delta)，则

Delta*T_Rhi(l) <= T_exp(3)(q) <= Delta*T_Rlo(u)。

两端分别排序自身输入，不假定未知 q 的排序。
取完全相同的 l,u,Delta 时，新两端嵌套于旧R21/R20夹界：下界不降低、上界不升高。

混合区间宽度可保守控制为

Delta*[T_Rlo(u)-T_Rhi(l)]
<= Delta*maxlegal(u-l) + Delta*C*spanlegal(l)。

若每项原输入都是点值，则 max(u-l)<=1；又u16域给span(l)<=65535，
因此新混合宽度 <= Delta*(1+65535*C) < 3*Delta/2。
这个总界不是锐常数，且不覆盖有原始区间宽度的情形。
原输入区间、评分/law误差、浮点实现误差仍要单独有效，u64正确不会自动证明它们。

完整、可拼接 statewise 类的 partition 满足
Z_Rhi <= Z_exp(3),statewise <= Z_Rlo。
原 shared85 最优 partition 只保证 Z_Rhi<=Z_85*；Z_Rlo和Z_85*没有一般排序。
所以若另有同一目标候选上界 Ucandidate 和0<Lrelax<=Z_Rhi，仍是

CE_85* - CE_candidate <= log(Ucandidate/Lrelax)/eta。

不能把Rlo的逐状态selector当成一个已实现的shared85候选上界。
固定129项候选聚合、原一次SGD结果和原旧native门均不改变。

费用势归一化若另外已严格证明，可以把局部C*span(q)接入其正核误差递推；
否则Bellman对子值的放大仍含费用指数，不能只凭局部1-Lipschitz宣称整个控制非扩张或统一全局误差。

## 8. 精确 HIA 改造要求：仅要求，未实施

保留现有 hia-asm.v1 / hepta.hia.program.v6 语言接口和六个u64输入；为两个有理profile使用新program/export名称及新packed-layout标记。
a、b都是程序内冻结常数，不增加运行时可变分母参数。

对旧R21直线展开，最小改造应同时完成：

1. 原 extra constant20 改为 a-b，分别19085和19086；增加常数1000。
2. 新增 base_num=1000*S、base_den=1000*K 两个乘法，作为k0完整候选。
3. 每个Nk=base_num+(a-b)*Sk；Dk从base_den开始逐次加a-b。
4. 第一次cross和未替换best都使用新的base_num/base_den；其余严格cross fold及legal-rank屏蔽保留。
5. packed numerator multiplier由4096改为4194304；D仍乘32，尾字段仍highmask。
6. 原五个u16检查、mask1..31、sentinel、稳定排序、非法最终0全部保留。

不能只换旧constant20而漏乘基础S/K；那会实现错误的odds。
按旧170操作展开，仅增加一个constant和两个multiply预计为173操作；真正新源仍须静核其实际数目、全部定义/使用及语言版本。
不引入新的opcode、float、divide、shift、call、memory或loop。
这仍超出既有64操作的独立Safe Core上限；不扩大该上限、不借用其证明。普通native与VM仍须分别做新版本准入。

宿主元数据必须保存精确a、b、Delta、legal_mask、lower/upper角色和layout(22,17,5)。
原 quantization helper 的 lower_r21/upper_r20命名、原packed decoder、原corner oracle若只接整数R，都不能不改版本就当新接口。
新native返回必须与独立exact Fraction参考比较完整u64，不仅比较近似N/D；原始传输不得先丢失低位。

## 9. 后续验收需要覆盖的性质，未执行

- K1、全零和全相同q：k0、highmask0、D=1000K；合法word非0。
- 合法最大值和inactive非法值；全部五输入的u16拒绝合同不变。
- 非均匀canonical tie：对每个a，q=(0,1000,1000,1000,a+1000)、mask31。
  k=1,...,4的值都恰1000，k0/k5更大，故必须保留k1、highmask1。
- §5的合法odd packed>2^53案例：端到端必须逐位保存，不接受Number转换。
- mask置换、同值稳定排序、完整prefix覆盖与k>K屏蔽。
- 端点量化仍向外；两R的角色和返回Delta*N/D单位正确。
- 未执行新源码前，所有这些只是预先可审的数学预期，不是新gate结果。

本页关闭的是更精细odds夹界及整数可表示性。它不证明自然任务质量、全域action-value producer、shared神经可表达性或训练全局最优。
