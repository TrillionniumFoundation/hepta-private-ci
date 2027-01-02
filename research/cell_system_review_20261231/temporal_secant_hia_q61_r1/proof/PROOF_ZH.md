# Version5 双时间常数 Q61 有限编辑：独立证明

## 1. 对象和必要条件

F=2^37，M=2^64；d为Q24整数字，|d|≤2^27，D=Fd。baseline t、candidate u各自固定在[1,T]，T=86400000000。共同transition h为[1,2^64−1]内整数。所有误差半径用Q24字单位。

必须采用同一完整drives、clock和与τ无关的fresh seed；每条前缀内t/u各自固定。合法joint checkpoint本身不认证这种来源。闭环系统中，本结论只覆盖冻结的共同输入，不覆盖改变τ后输入也变化的轨迹。

令a_t=t/(t+h)，a_u=u/(u+h)。
shadow：y_t'=a_t y_t+(1−a_t)d；y_u'=a_u y_u+(1−a_u)d。
cascade：z'=a_u z+(1−a_u)y_t'，fresh seed z_0=y_t,0=y_u,0=d_0，r=z−y_t。

## 2. 有限编辑恒等式

δ=y_u−y_t满足δ'=a_uδ+(a_u−a_t)(y_t−d)。
因a_u−a_t=h(u−t)/[(u+h)(t+h)]，y_t−y_t'=h(y_t−d)/(t+h)，得到
δ'=a_uδ+(u−t)(y_t−y_t')/(u+h)。

而r'=a_u(r+y_t−y_t')。k=(u−t)/u在整个前缀固定且u>0，所以δ与kr有同一递推及零初值。每个有限前缀精确有

δ_n=((u−t)/u)r_n。

无需小edit、恒定h或Taylor余项。t=u时有限编辑为0，同时r满足log-τ响应递推，因此r=t∂_t y_t。t≠u时它是缩放有限差响应，不能仍称同一个log-τ梯度。以上只涉及未量化shadow，不对量化程序求导。

## 3. 整数算法与联合域

S'=trunc0[(tS+hD)/(t+h)]；
H=S+R；
H'=trunc0[(uH+hS')/(u+h)]；
R'=H'−S'。

fresh seed直接令S'=H'=D、R'=0；不能把h=0机械送入第二滤波。
输入域|S|≤M、|R|≤2M、|S+R|≤M。两个滤波均为整数端点凸组合的完整值向零截断，故|S'|≤M、|H'|≤M，|R'|≤2M且S'+R'=H'，joint域闭合。

先验证S/R各自范围，再相加并检查joint；中间和幅度≤3M。每次使用安全形式target+τ(old−target)/(τ+h)，保留原whole-value toward-zero修正：
分子分别≤2tM、2uM，均≤3187597375937010519244800000000<2^102；
分母<2^65，长除法shift后余数<2^66。
原divide_102复用两次，transition共204逻辑轮，seed0轮。第二目标S'已经是Q61，不可再次乘F。不得直接在i128构造tS+hD；合法h可使中间量溢出。

## 4. 严格向外误差

e=S/F−y_t，q=R/F−r。令Q61舍入误差
η=S'−[a_tS+(1−a_t)D]，
ξ=H'−[a_uH+(1−a_u)S']；
均满足绝对值<1。精确展开得到
e'=a_t e+η/F，
q'=a_u q+a_u(1−a_t)e−a_uη/F+ξ/F。

零初值向外半径：
B_t'=a_tB_t+1/F，
B_u'=a_uB_u+1/F，
C'=a_uC+a_u(1−a_t)B_t+(a_u+1)/F。
B_u是candidate自身Q61轨道的解析误差界，不等于该轨道已实际执行。

对全合法域与任意有限前缀：
B_t≤(t+1)/F，B_u≤(u+1)/F，C≤(3u+1)/F。
B沿原标量归纳。C的不变界条件除以1−a_u后，左侧为
a_u(1−a_t)(t+1)/(1−a_u)+(a_u+1)/(1−a_u)
=u(t+1)/(t+h)+2u/h+1≤3u+1，
因为h≥1。

不可移植v4的C≤2m/F。t=1、u=T、h=1连续两次后
F C_2=33592320000388800000001/7464960000172800000001>4=2m。
这只反驳“新向外半径递推满足旧界”，不声称实际误差必然超过4/F。

## 5. 实际Q24输出差

目标Δ_Q=trunc0(S_u/F)−trunc0(S/F)。精确有理估计E=((u−t)R)/(uF)满足
|Δ_Q−E|≤ρ，
ρ=B_t+B_u+2+|u−t|C/u。

两次Q24投影各贡献不足1字；shadow差误差贡献|u−t|C/u。若再把E投影为整数，须再增加不足1字；保留N/D没有这次投影。

代入全域常数：
ρ≤2+[t+u+2+3|u−t|+|u−t|/u]/F。
u≥t时括号=4u−2t+3−t/u≤4T+1−1/T；
t≥u时括号=4t−2u+1+t/u≤5T−1。
故全域
ρ≤2+(5T−1)/F=706877906943/137438953472≈5.143213689319964个Q24字。
最大常数在t=T,u=1取得。这是解析外包，不是经验最大误差。E−ρ>0或E+ρ<0可确认输出差符号；覆盖零的区间不能称确定改善。t=u时同一整数轨道直接给Δ_Q=0。

## 6. Version5 ABI与比值计算

请求88B：沿v4前80B布局，version=5；offset16是base t，offset80追加candidate u。两个τ各自验证1..T，然后验证S/R，再joint。
回复192B：echo88；S128@88、R128@104；S_Q24@120、R_Q24@128、error@136、active@144、rounds@152；N128@160、D128@176。所有字为little-endian，S/R/N是signed128，D是正signed128；Q24读数用signed64的two's-complement位模式。

N=(u−t)R、D=Fu，精确比值E=N/D。
|N|≤2(T−1)M=3187597375900117031097380896768<2^102；
0<D≤TF=11874725579980800000000<2^74。
无需第三次除法。D不可用单u64的左移承载；用原drive_state(u)双limb移位，u≤T<2^63保证其magnitude解释为正。N使用|u−t|乘R的128位幅值，两个符号异或；高limb乘数和进位均在u64内。u−t本身在signed64内。u=t时N=0、D仍正。

合法joint但无fresh-prefix来源时，E的整数部分未必在signed64内，不得未经证明缩窄。新namespace必须绑定两τ及完整前缀。204是源码逻辑循环数，不是实测指令或NDU。R投影是辅助有限响应，t≠u时不能作为原v4 log-τ梯度使用。

## 7. 失效条件反例

candidate中途改变：base t=1，seed0，drives=[0,1,0]、h=[1,1]，candidate依次用u=[2,3]。终点shadow实际差0；套最终k=2/3乘cascade r却得−1/24。

drives不同：seed0，t=1,u=2,h=1，base输入0、candidate输入1。实际差1/3，而由base构造的r为0。

因此不能只检查请求数字范围，也不能复用原τ checkpoint冒充新候选完整响应。

## 8. 实际有限查错和证据范围

独立Python Fraction检查真实exit0，耗时6704702100ns：
31488小域闭合、15680真尺度边界、441完整历史、5684前缀/5243转移；历史乘积权重闭式另核对11368个shadow值；812个t=u前缀核对log-τ响应。所有整数Q24输出差落在上述半径内。计数有包含关系，不能相加为独立样本。

此为新纯数学检查：0native、0Rust、0旧R1实验、0任务样本。checker SHA256 8b32aa79202f2ff8e7f4edb19be7afb64fbab460df2f06d91bee2d63d8025373。源码和完整打印摘要已保全。原RESULT_R0.json的441条逐历史结果在/tmp重置后丢失；没有重造该结果身份。现保存的stdout包含完整计数、边界、反例和最差观测。需要完整逐历史结果应以新执行身份重跑，不能改写本次记录。

没有重跑先前2016-edit面板，不能宣称该面板的实测改善率。此方法消除Taylor余项，不证明比直接candidate重放更省计算。新HIA源码的编译/native、checkpoint、owner、成本和credit资格独立记录；本证明不是这些接线已经完成的证据。
