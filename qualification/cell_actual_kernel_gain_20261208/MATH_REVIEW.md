# GRU 与 diagonal SSM 增益研究：独立数学审阅
日期：2026-12-08。审阅性质：推导与源码只读复核；未运行训练或新数值实验。
原始源码：[bd244 的 Model._step / sigmoid](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bd2442cc15755eb5c79178181706693a638e3a9d/scripts/hepta_pred1/models.py)。
本文将真实数数学定理、原 float64 参数的精确解释、有限浮点 probe 分开。

## 1. 状态、域与矩阵方向

固定输入 x、有限参数，隐藏状态 h∈D=[−1,1]^H，按源码行向量右乘：
z(h)=σ(xWz+hUz+bz)，r(h)=σ(xWr+hUr+br)，
n(h)=tanh(xWn+(r(h)⊙h)Un+bn)，F(h)=(1−z(h))⊙h+z(h)⊙n(h)。
由于 n∈[−1,1]^H 且 0<z<1，逐坐标凸组合保证真实数映射 F(D)⊆D。
D 在任意正权 weighted maximum norm 下是完备的，满足固定点定理所需域条件。
这不证明浮点运算不会 overflow/越界；原 observe 仅核 state 的 shape，未核 finite/D。
对行向量 h@U，maximum norm 的矩阵增益是 max_j Σ_i |U[i,j]|，即列绝对和。

## 2. 标量充分界

假设下列界对所有 h∈D 成立，而不是只对已观察轨迹成立：
zmin≤z_j(h)≤zmax，r_j(h)≤rmax，Lz/Lr/Ln 分别为 Uz/Ur/Un 的最大列绝对和。
取 g,h∈D，精确分解
F(h)−F(g)=(1−z(h))⊙(h−g)+z(h)⊙(n(h)−n(g))+(z(h)−z(g))⊙(n(g)−g)。
σ 的导数≤1/4，tanh 的导数≤1，且 |n_j(g)−g_j|≤2。
因此 Lip(n)≤Ln(rmax+Lr/4)，
Lip(F)≤κ=(1−zmin)+Lz/2+zmax Ln(rmax+Lr/4)。
若 κ<1，则在这个固定输入与域上有唯一固定点及 weighted/unweighted 相应收敛结论。
κ≥1 仅表示这个充分证书未成立，不证明实际映射不稳定或不收敛。
一般采用 zmin=0,zmax=rmax=1 时，界必含单位矩阵，所有正权证书都不能得到 κ<1。

## 3. 更紧的逐坐标非负增益矩阵

令 zj−/zj+ 是第 j 个 update gate 的统一下/上界，ri+ 为 reset gate 上界。
令 czj/crk 分别为相应 gate 在该域的导数绝对上界；普遍可取 1/4。
定义 A 的“行 j=输出坐标，列 i=输入坐标”；特别注意原 U 的索引转置：
A[j,i]=(1−zj−)δji+2 czj |Uz[i,j]|
        +zj+ (ri+ |Un[i,j]|+Σ_k crk |Ur[i,k]| |Un[k,j]|)。
其由 |r_k(h)h_k−r_k(g)g_k|≤rk+|h_k−g_k|+|r_k(h)−r_k(g)| 推出。
于是逐坐标 |F(h)−F(g)|≤A|h−g|。
若存在 v>0 和 κ<1 满足 Av≤κv，定义 ‖d‖v=max_i |d_i|/v_i，即得 Lip_v(F)≤κ。
原参数为 float64 时用 Fraction.from_float(float(value)) 或等价二进制解释。
不要用 Fraction(str(value)) 把十进制打印近似误作原参数的精确值。
需要有限值/shape 检查，并保留提取的原参数字节及完整 source/parameter hash。
若 gate 界来自 sigmoid 计算，必须用已证明的向外有理区间；普通 float 值转 Fraction 不构成保守界。
本轮选择精确常门正控与一般 0..1 弱界是合法范围，不应把弱界不通过解释成初始化失败。

## 4. 常门的真实 GRU 证书与非正规正控

当 Uz=Ur=Wz=Wr=bz=br=0 时，真实数 z=r=1/2，矩阵精确简化为 A=I/2+|Un|ᵀ/4。
因此标量界是 κ=1/2+Ln/4；H=1、Un=1 给出 κ=3/4。
更有信息量的小正控是 H=2、Un=[[0,4],[0,0]]，Wn=bn=0：
F1=h1/2，F2=h2/2+tanh(2h1)/2，A=[[1/2,0],[1,1/2]]。
最大行和为 3/2，普通 maximum norm 的这个界不通过；
但 v=(1,4) 时 Av=(1/2,3)≤(3/4)v，故真实非线性映射在 D 上 weighted 收缩。
这使“实际权重→导出的非线性增益→精确证书”可被独立核对。
它是明确人工设置的研究正控，不是训练所得能力，也不覆盖 readout/policy/router/完整 circuit。

## 5. 严格有界且双稳态的反例

令 H=1，常门 z=r=1/2，xWn+bn=0，Un=4，则 F(h)=h/2+tanh(2h)/2。
D=[−1,1] 仍不变，但 F′(0)=3/2，排除了包含零邻域上的任何一维严格收缩证书。
固定点条件为 q(h)=tanh(2h)−h=0；q 是奇函数，q(0)=0，q′(0)=1，q(1)<0。
当 h>0，q″(h)=−8 sech²(2h)tanh(2h)<0，因此正半轴严格凹，仅有一个非零正根 a。
e³>1+3+9/2>7，所以 tanh(3/2)>3/4，进而 q(3/4)>0，a∈(3/4,1)。
三个固定点恰为 −a、0、a；零是局部排斥点。
在 ±a，F′=3/2−a²∈(1/2,15/16)，故两个非零固定点局部吸引。
由于 F 严格递增且 F(h)−h=q(h)/2，正初值在 (0,1] 单调趋向 a，负初值对称趋向 −a。
实际 h=0.1 的浮点 probe 只能核对一次有限局部扩张；以上多稳态结论来自解析证明。
这种有界双稳态可以承载记忆，不应当作所有 cell 必须消除的“错误”。

## 6. Diagonal SSM 与数值边界

原实现为 F(h)=α⊙h+(1−α)⊙tanh(xWx+bx)，α=σ(decay)。
真实数中，固定的每个有限 decay 给出 0<α_i<1；κ=max_i α_i<1。
整个未限制 decay 的参数族却没有共同严格余量，因为 decay→+∞ 时 α→1。
源码 sigmoid 为 np.exp(−np.logaddexp(0,−x))；float64 的有限 decay（如 50）可以算得 α=1。
此时对应坐标实际成为 h_next=h，保留旧状态但不响应该通道新输入，不是严格收缩。
这可以是有用保留或不期望的饱和，需由任务语义判断，不能先验把所有记忆都压成收缩。
真实数 gain 不能直接证明经舍入的 NumPy 映射继承相同 Lipschitz 常数。
若另有整个相关域上已验证的数值单步误差≤η，才可用 e_next≤κe+η 及 η/(1−κ) 界。
一个或有限几个浮点轨迹并不能提供这项统一 η，也不能替代 overflow/域保持分析。

## 7. 可宣称与应停止之处

通过精确 Av≤κv 只能声明所固定参数、输入条件、域和范数内的真实数隐藏状态性质。
一般初始模型弱界不通过应报告 INCONCLUSIVE；实测短轨迹也不能改写为全局证书。
人工常门、非正规与双稳态构造要分别记录，不混为原初始化的成绩或训练改善。
有限 float probe、实际模型来源、独立代码 hash 是可复核证据；训练收益/RSI/生产全局稳定均不在本研究结论中。
