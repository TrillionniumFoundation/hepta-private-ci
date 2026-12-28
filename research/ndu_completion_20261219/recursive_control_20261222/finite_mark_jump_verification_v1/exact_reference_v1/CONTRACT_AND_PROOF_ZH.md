# Jump / Riccati 一次性参考：独立真值与执行合同

状态：source-only。6个固定数学案例、一个固定入口；未执行。
原生产canonical、Head概率、owner、模型law及所有旧参考均不变。
本程序不是jump BSDE求解器或生产profile准入实现。

## 1. 父件、对象及一次性规则

Jump父证明：
061edce3691eea3d7a41c8bfc4fc525fd26e5ba6，45,293 B，
SHA256 2ebb3550046cf4294e53e3897a7c84705f3353f84e7cffdb93dd0412e8fe2211。
主文20,910 B / b9edf98a3a42a31744721fde6e16bfd1e132a1cb5e37f303b75e5a563668ef79。
四设计原文件仍完整保留，不将本源结果回写成父件已执行。

Riccati/Möbius原稿：
b395096799d3ecd0ddafd9981b2d39e366a4fb72，8,968 B，
SHA256 bbc4ee1b8602a9f32dceade0a8eed212a75062ba717dd6110b7349c70b09da95。
同行包2bfeaf3daee37e7c6e69b6f5f8d4f46ca629fb23已提出两处文字修正；
本参考采用共同价值不必为0的正确κ=0语义，原10式不改。

输入和独立真值在两个单独JSON中，并逐字语义嵌入入口的INPUT/TRUTH常量。
没有外部数据或可适配参数。Root审完后只调用一次new Function(source)()。
失败也保存完整返回及原输入/源码；不改预算、期望或参数后重演。
不调用原18条/201/585或任何别的fixture。

## 2. 符号与指数核

Laurent式为有限项sum c_(p,q) E^p z^q，系数是精确有理数。
A/B中E=exp(1)、z=exp(t)，故：
- 对t求导逐项乘q；
- t=0令z=1，t=1令z=E；
- q不为0时，积分0至1为c E^p(E^q-1)/q；
- q=0时只乘区间长度1。
合并同幂、删除零系数和精确约分给可复核的多项式恒等式。
它不通过离散模拟另建一个相似BSDE递推。

C中改用E=exp(theta)、z=exp(theta*t)。
不得把非零z幂送进上述unit-rate积分器，也不把其t导数当theta导数。
源码只在z幂全部消去后对长度1的常量积分；
theta微分仅作用于t=0、无z项的E^p，系数乘p。
最后theta=2用E_base^(2p)表达，再以唯一exp(1)包围求值。

唯一指数数值核采用sum_(k=0)^24 1/k!作下端。
首遗漏t25，余下项比率<=1/26，故尾界t25/(1-1/26)。
上端为下端加该有理尾界。没有Math.exp/log/sqrt或随机。
倒数要求正下端并交换端点；负系数和乘积取四角有理极值。
因此exp(-1)、exp(-2)及所有展示区间均向外，不用中心值冒充真值。

## 3. A：两个独立来源相交核验

lambda=1，f=lambda K，Done G=0、timeout G=-1、T=1。
真实pending值v=-exp(-2)exp(2t)由
v_t-2v=0、v(1)=-1唯一确定，初值J=-exp(-2)。

候选恒-1，R=0，Done边界误差-1。
第一Done密度exp(-t)，Gamma_D=2exp(-t)，
故边界期待integral_0^1 -2exp(-2t)dt=exp(-2)-1。
源码分别求ODE/终值、候选直接差和密度积分再比较；
不是两个同源递推互证。错误连续乘子所得exp(-1)-1严格不同。
另核timeout贡献exp(-2)加Done的Gamma期望恰为1。
此K线性driver只属于声明数学反例，不新增生产K效用。

## 4. B：理论应拒绝，但反例自身可以核算

f=-2lambda K，jump factor=-1违反正乘子前件。
高终值Done0/timeout-1逐路径不低于恒-1，
但pending ODE v_t+v=0给高终值初值-exp(1)<-1。
程序核两个终端顺序、ODE、终值和区间严格反序，
并记录profile_admitted:false。
overall complete不表示该坏driver通过了比较定理准入。

## 5. C：强度导数、score与平均Done错误

lambda(theta)=theta，T=1、f=0，Done0、timeout-1。
真实timeout概率exp(-theta)独立给J=-exp(-theta)、J'=exp(-theta)。
冻结canonical路径的终值显式导数为0，不能代替这个law导数。

pending K=exp(-theta(1-t))；乘survival=exp(-theta t)后
compensator积分的被积函数恒exp(-theta)，积分长度1。
score为1_Done/theta-min(D,1)。
Done支付0，timeout时G=-1、score=-1，故E[G score]=exp(-theta)。
三者来自概率导数、补偿积分、score的不同解析表示，源码逐项核同。

基点theta=2，邻域[3/2,5/2]保持共同正support。
平均Done时间1/2<T，但真实仍有exp(-2)的timeout质量；
用确定平均时间替换会给0，真实J=-exp(-2)，区间可严格分开。

## 6. D：公共动作及完整mark费用

总hazard=1，两个公开mark各1/2。predictable动作只有1/2，
无其他Stop选择。gross匹配mark为0，否则-1；
mark1收费0、mark2收费1，费用不依附所选动作。

按gross-C一次扣费的两个动作行分别是(0,-2)与(-1,-1)，
各Done条件均值-1。任何合法predictable选择的条件均值仍为-1，
所以J_legal=-1-exp(-1)。
非法读取未来mark后选择动作，只取表的对角(0,-1)，
值为-1/2-3exp(-1)/2，非法优势(1-exp(-1))/2。

在已扣fee的terminal上再扣一次会把合法值改成
-3/2-exp(-1)/2；损失等于原期望fee=(1-exp(-1))/2。
源码从gross/fee矩阵独立构造净值与重复扣费矩阵，
不预填计算后的净值作为输入。真值JSON另给手推分数/多项式。
它没有遍历无限可行控制类；两个行均值相同的条件论证承担这一扩展。
隐藏row不被作为可独立选动作的公开节点。

## 7. 两个Möbius分数反例

正速率：E=4是声明的exp(kappa T)，不是生产一tick时长。
终值-1/-3各半，合法夹界：
R_4(-2)=-16/5，mean(R_4(-1),R_4(-3))=-272/91。
q(y)=y/(4+y)，mean q(G)=-5/3。
漏Ito项的q^-1(4 mean q(G))=-80/23，
低于合法下界32/115，故不能是真实BSDE值。
程序只算夹界与错误替代，不求或伪报真实正速率U0。

零速率数学边界：E=1、f=0，真实U0=E G=-2。
错误q^-1(mean q(G))=-5/2；需要的q修正为
q(-2)-mean q(G)=2/3。上下估值都是-2，宽度0而非估值0。
程序不模拟Z或测量二次变差，2/3是恒等式要求的解析修正量。
这也不是把生产正速率改为0。

## 8. 零强度等价类

K的唯一性是L²(lambda dt dP)等价类意义。
在lambda=0的集合，K可任取代表而不改变补偿积分和BSDE；
driver也须在该坐标独立于K。不能声称每一点K都有唯一数值。
共同support参数族中还要求lambda_dot=0于共同零集，
不得从任选的K代表制造新support梯度。
本例first-Done后停止、lambda=0；约定代表0只是记号，不是额外识别。
C的正邻域避免了从0创造新hazard的未覆盖问题。

## 9. 资源、舍入和返回语义

q_attempts计构造请求，q_completed只计成功约分完成；
integer_attempts计加/负/乘/商/余数wrapper，gcd_attempts计Euclid步骤；
comparisons及polynomial_calls另计，不能把q数冒所有原语或真实费用。
初始分数最多256字符，转换所得BigInt仍核位宽。
加/乘先按操作数位数保守预检，再检查实际结果；比较交叉积也走这些wrapper。
预检可能拒绝本可抵消的表达式，这是保守budget_exhausted，不是假精确通过。
max_observed_bits覆盖所有这些形成的算术结果；
max_preflight_bits是保守可能位数，二者不可混称。
绝对值/位数字符串、数组排序、计数等有限bookkeeping不计进integer_attempts。

固定帽：q 20,000、整数wrapper 200,000、GCD 200,000、
比较10,000、4096 bits、poly调用2,000、保留项16/输入项64、幂绝对值8、
exp调用1/项24、检查96、案例6。
所有循环受这些固定数量控制，不导入任意精度或外部计算。
attempt在拒绝时可能记录cap+1，表示那次请求已拒，未执行对应工作。

Date.now的10秒为协作式检查，遇时钟回退也拒绝；
它不是OS强制CPU截止、训练性能或utility成本。
Root还须保留调用外部观测时间，不能用该数宣称模型速度。

失败返回complete:false、首错、phase、已完成checks/cases、当前已保留prefix及work。
不承诺保存每个临时BigInt操作数。错误文本最多1024字符，
若截断会明确标记，不冒作完整无限错误字符串。
每case/current-prefix最多4096个JSON字符，检查名不超过96字符，
所以固定ASCII输出结构有明确容量界；请求方仍核64KiB捕获上限。
若超出或发生异常，保留首次返回，不改帽再跑。

## 10. 当前真实状态

只做源码组装、INPUT/TRUTH字节语义join及Function构造语法检查。
函数没有被调用，所有expected均来自上述手推而非候选运行结果。
没有H/native/Rust/模型/随机/旧fixture，实际结果为null。
Root全文审与输入/预算接纳之后，方可进行唯一入口。
