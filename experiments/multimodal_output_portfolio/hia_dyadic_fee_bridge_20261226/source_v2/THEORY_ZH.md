# 精确 dyadic exp 到既有 HIA 风险门：有限数据合同

状态：源码与纯证明，未运行本桥的 exp、资格、SMT 或原生。旧科学与旧程序原字保留。本文既不把 Python 大整数算术称为 HIA 浮点能力，也不声称已经连接完整400状态模型。

## 1. 要闭合的准确假设

既有 risk_budget_general 接收五个原 u32：

|位置|字段|含义|
|---|---|---|
|0|P=n+512d|可见后继事件1的概率 n/d；0<=n<=d<=256,d>0|
|1|F=fn+65536fd|正有理费用上界 fn/fd；两个正 u16|
|2|q0|事件0的向上量化子风险矩|
|3|q1|事件1的向上量化子风险矩|
|4|qP|向下量化父承诺|

旧核判定 fn[nq1+(d-n)q0] <= fd*d*qP，返回1接受、0预算拒绝、2非法域。旧代码没有 exp；旧实际结果明确把 fn/fd >= exp(eta*c) 留给调用者。本桥补该数值输入来源，其他语义前提没有消失。

在固定可见历史 h 与动作 a 下，本片假设共同确定费用 c=c(h,a)，eta=4，真实后继概率 p=n/d。令 m0,m1 为真实条件风险矩的已认证上界，B为该历史的父预算。目标是一致的
exp(4c)[(1-p)m0+p m1] <= B。
本片不从 target posterior 自动构造可见事件概率，不认证 law 校准、目标、owner、一次性 promise 消费或条件矩的来源。随机/隐藏且与事件相关的费用不能用平均 c 代替；需要另有共同逐路径费用上界或不同的联合倾斜合同。

## 2. 新 profile 的小范围

profile: hia.exact-exp-to-risk-budget.eta4.v1。

- cost 必须是原 Fraction，0<=c<=1，原分子/正分母均<=128 bit；不接F64、bool或先舍入的 x。
- n,d 必须是原 int，0<=n<=d<=256,d>0。允许概率0与1。
- child0,child1,parent 必须是原非负 Fraction，各<=256，分子/分母均<=128 bit。
- eta固定4；原 producer 实参 x=4c∈[0,4]，最大原字位长<=130，落在其256 bit输入域。
- exp scale S=2^128、32项原源码完全不改。128指小数尺度位数，并不表示 U 只占128 bit。
- 费用分母 f_d=1024；预算公共尺度 S_q=2^20。
- 原料不满足范围立即拒绝，不 saturation、不 modulo、不静默扩域。

c=0、1/2000、15/2000、16/2000、34/2000、52/2000、1只是固定对照输入。它们不是本片新增收费表；费用来源仍须由上层固定。旧39/40等模型收费合同不被本片替换。

## 3. 原定向 exp 的上界和完整误差

继承已资格的 image_coordinate_exact_gate.exp_enclosure 原字。它先以完整整数得到
x_l=floor(Sx), x_u=ceil(Sx)。对当前非负域，a=x_u/S<=4。
上项递推 t_0=S, t_k=ceil(t_{k-1}a/k)，k=1..32。下项向下取整；从第33项开始用几何尾向上包围。这些已有 soundness 推导并未改写。

这里另证明量化所需的统一 U<55S，而不是错误地由 exp(4)<55直接推任何包络 U<55S。

令 e_k=t_k-S a^k/k!。由 ceil 的误差，
0<=e_k< (a/k)e_{k-1}+1。
展开，下降阶乘乘积至少为相应 r!，故
e_k < sum_{r=0}^{k-1}4^r/r! < exp(4) <55。
32个正项总舍入误差小于1760个 S 分子单位。

向上第33项相对 S a^33/33! 的误差小于
(4/33)*55+1<8。
尾上界的乘数为34/(34-a)<=34/30；再一次 ceil 的累计误差小于
8*(34/30)+1<11。
所以完整 U 相对“32阶部分和+几何尾”的额外整数误差<1771。

另一方面，4^8/8!<2；从9至33的25个比率4/k<=1/2，故
a^33/33!/(1-a/34) < 2^-23。
无需把该几何尾误当成真实尾的等式；它只是足够宽的正上界。

用 exp(1)<=65/24+(1/120)/(1-1/6)=65/24+1/100<68/25，
得到
U/S < (68/25)^4 + 2^-23 +1771/2^128 <55。
例如后两项合计小于1/128，而55-(68/25)^4=102999/390625>1/128。
这是全输入域的代数界，不是本次运行的测量或对固定样本的数值拟合。

同时原向上算法保持 U/S>=exp(x)>=1。因此
S<=U<55S，且U<2^134。仍在实际源码检查此域，不能用证明删除准入门。

## 4. 128小数位到两个 u16 的合法缩放

定义
fn=ceil(1024*U/S), fd=1024。
这是先在 Python 大整数中做完整乘法与 divmod，再检查商。禁止先把U或1024U转成u64，禁止取低64/32位，禁止把右移的floor误当ceil。

记录完整 numerator=1024U、denominator=S、quotient、remainder与是否向上加1。只有商通过范围检查后才形成 F。

由上节：
1024<=fn<=55*1024=56320<65536，
且fn/fd>=U/S>=exp(4c)。
费用word=fn+65536*1024<2^27，原五字均可无损用JSON整数传输。producer的U和分子不能这样传给只保53bit的JSON消费者；精确记录以规范十进制typed integer/fraction保存。

费用商量化所引入的额外保守误差小于1/1024（若余数为0则为0）。这不是该估计相对exp的完整误差；其前面还有原包络宽度。完整请求保留原上下界，因此不丢掉这个信息。

## 5. child向上、parent向下，以及蕴含证明

q_i=ceil(S_q*m_i), i=0,1；
qP=floor(S_q*B)，S_q=2^20。
统一尺度不能按事件改变。每次保存完整整数除法的原参数、商与余数。
0<=q0,q1,qP<=256*2^20=2^28，故合法u32。
child上舍误差<1/S_q，parent下舍误差<1/S_q；端点整除无误差。

若旧核返回1，除以正的 fd*d*S_q 有
(fn/fd)[(1-p)q0/S_q+p q1/S_q] <= qP/S_q。
所有系数/矩非负，故
exp(4c)[(1-p)m0+p m1]
 <= (fn/fd)[(1-p)q0/S_q+p q1/S_q]
 <= qP/S_q <= B。
若输入m_i本身仅是真实矩的上界，再用同一单调性即得真实风险门。若某字段没有这项语义认证，整数门接受不建立真实风险保证。

返回0只说明该保守量化门没有接受，不能据此证明真实门不成立。有效producer输入不应生成return2；未来真实2、未知、异常均须停本请求，不能转成0或1。

## 6. u64中间项没有溢出

先核 n<=d，故d-n非负。旧代码在乘法之前逐字段转成u64。

原旧全ABI域：nq1+(d-n)q0<=d(2^32-1)<2^40，
两边都<= (2^16-1)*256*(2^32-1)<2^56。加权和中间两项也各受该和约束。这证明旧wrap运算在合法域等于整数运算，而不是仅验证最后结果。

本片子域更小：
weighted_sum<=256*2^28=2^36；
left<=56320*2^36<2^52；
right<=1024*256*2^28=2^46。
新分支不新增任何HIA运算，沿用同五u32 ABI与同u64算术。

Python侧费用量化乘积1024U<2^144，预算量化乘积<2^148。exp中的入参比例分子小于2^258，正项与尾的粗统一乘积界小于2^272，均远低于已继承的512bit除法输入门。常量S本身是129bit整数。这里是Python大整数范围证明，不是声称已将这些大整数实现为HIA宽整数。

## 7. 实际旧工件与本次范围

固定旧source commit 6b223bc3257f31cdfbd5a94c29ea2d3e53337ea8，
source MF 55535f4f1e96978857ab48f4ba37fe5c5da54e9214b84b013ddbc5c1e6c1f188。
旧结果commit8349f7d63cb65f3b2fe828917b3babbc9d126909。

本次完整读旧HIA、reference、native_checks、artifact_checks、actual proof、RESULT/ADMISSION与ROOT_READBACK，核源清单SHA。没有重新读取完整1152大返回数组或54MB ZIP，相关逐条核验事实明确继承原ROOT_READBACK，不冒称新重做。

旧risk实际subject：
- Core/input:911630a82ab1d384dd03cbc0d28bc64deb799be4e5518d2f71e5cce2a797d481；
- object:992a6869631ce20da7e8c4e476c720c518b2431b4587b179468eb49511a996dd；
- final ELF:8bafa1abd6c089d014e6ae5c1b161be884cf28a16ac5fce8da56f146b5c54d83；
- entry:risk_budget_general，entry_offset1440；
- linked text SHA6a4f8f250a4604a899fbbbbbbfd69135712612b7d47d55699ab8afea2281c3f2。

原proof明确：serialized receipt不授权load；原native_checks要求同次fresh proof及live binding。v2执行合同遵循该门：只对原单一risk程序同次新assemble/emit/link、取得实际五项proof返回与新live binding，然后28新请求。旧report只核历史事实和checker来源，不送作本次加载凭证。实际工件SHA由新返回决定并完整保全；本源码交付时尚未执行该资格。

旧35SMT/1152native保持历史，planned新28请求也不能当actual。未修改服务catalog、checker、ABI、载入器、旧source或成功证据。

## 8. 记录和失败边界

完整exp prefix由原算法先调用retain；bridge的callback接收独立精确clone，不能通过修改回调对象更改计算中的answer。新bridge完整除法/原返回先交retain，最后封口仍需成功，才能返回可交传输的五字。

任何deadline/类型/越界/记录异常传播，禁止交付native请求。builder不能担保外层物理存储；显式check/retain由后续冻结runner提供。两项本包fault fixture只验证抛OSError后的控制流，不冒充磁盘fsync、硬杀或transport资格。外层仍须保存真实exit、日志和已得失败prefix。

大整数与Fraction使用规范typed十进制；正denominator和gcd=1必须成立；bool与int严格区别。测试中的错误F64只按8字节词留存，不进入数学算术。记录decoder拒绝未知tag、非规范整数、非约分fraction及512bit越界。不会用F64或普通string类型混称原Fraction。

## 9. 尚未闭合的端到端接口

Python exp数据生产者 + 旧HIA整数不等式已经有可审连接定理；新源码本身尚未资格。本片不证明Python整数/解释器的机械正确性，不实现HIA exp、浮点、tensor、非线性或400状态；没有模型收益或性能宣称。

真实NDU使用还需把可见event law、两个child moment承诺、费用来源、parent owner/预算与实际状态机绑定。当前proposals只消费显式精确标量。v2已提供新的执行合同与同次fresh工件/证明/活映射入口，仍须root实际发布授权和唯一首跑；旧证明不能代替该授权。

### 9.1 当前 full400 仍需的概率桥

自然full400的innovation可返回一般F64概率。它作为精确二进制有理数的分母可能远大于256，不能未经证明塞入这里的n/d。本片不四舍五入概率，也不借posterior16的编码替换当前可见后继law。以后若做概率区间门，需要证明混合矩对概率的最坏端点方向，并另立明确合同。这里只有费用上界生产者与既有门的数据合同闭合，不能因此声称全NDU CE预算已经原生化。
