# Temporal V2 原生 log-τ 响应：独立数学审查

## 1. 结论及对象

支持 root 的独立 version4 / namespace_r1 候选：保存原 Q61 状态 S，并通过 H=S+G 的第二次完整 Q61 滤波得到 G。它与 version3 的 G 直接向零截断是两个不同的整数算法，必须保留独立身份。两者都逼近固定输入、固定时钟、固定初始化的未量化 implicit-Euler shadow 的 log-τ 响应；都不是量化程序的导数。

原标量 kernel：
typed_credit/hia_temporal_r1/kernel/temporal_q61_scalar.hepta，
SHA256 0d3aad0516afcd6f15dedb3a89029ed5929cf7d1c0f2f41bcf6a3b16b9332362。
原 PROOF_ZH.md SHA256 760b5d2009e87a2cf20ab65ad42ab8e9382364fc909d6ef43b195bb12b948393。
此审查没有改动这些文件或复用原 R1 执行身份。

令 F=2^37，d 为 Q24 整数字，D=Fd，M=2^64，|D|≤M。用 y 表示 Q24 字单位的 shadow，g=τ∂τy，Y=Fy，Γ=Fg。τ∈[1,86400000000]，transition h∈[1,2^64−1]。a=τ/(τ+h)，b=1−a。首事件直接 S=D、G=0。

## 2. shadow 恒等式

τ∂τa=ab，因此 Γ'=aΓ+ab(Y−D)。
由 Y'=aY+bD 得 Y−Y'=b(Y−D)，故

Γ'=a(Γ+Y−Y')。

令 U=Y+Γ，则 U'=aU+bY'。这两个恒等式都只属于未量化 shadow，且要求输入、时钟与 seed 不随 τ 改变。若这些条件变化，还存在它们自己的参数响应，不能隐去。

## 3. Version3：宽独立 G 域与 103 轮

S'=trunc0[aS+bD]；
G3'=trunc0[a(G+S−S')]。

假设 |S|≤M、|D|≤M、|G|≤4M。记 η=S'−(aS+bD)，则 |η|<1，S−S'=b(S−D)−η。因此

|a(G+S−S')| < 4Ma+2Mab+a
             =4M−2Mb(2−a)+a
             <4M+1。

G3' 是整数，所以 |G3'|≤4M；S' 也留在 [-M,M]。闭合结论不是对截断求导。

宽域只可保证 |G+S−S'|≤6M。因此
6·86400000000·M
=9562792127811031557734400000000 <2^103，
而 102 轮确实不足。精确有限查错取得反例：
τ=86399999999、h=1、S=D=−M、G=−4M；
分子 −6375194751800234062194761793536 为 103 位。
102 轮所得绝对商 15099448505640236761，
正确绝对商 73786976293984190534。
这是 version3 合法宽输入，且不满足 version4 的 joint 域。
故 version3 trace102+response103=205 是该候选的逻辑循环数。

额外可证明 |G|≤2M 的独立坐标域也闭合；但它仍不强制 |S+G|≤M，不能仅凭这个更小的单字段范围把除法降为102。

## 4. Version4：joint 域、完整值舍入、204 轮

输入联合域：
|S|≤M，|G|≤2M，|H=S+G|≤M。

算法改为：
S'=trunc0[(τS+hD)/(τ+h)]；
H'=trunc0[(τH+hS')/(τ+h)]；
G4'=H'−S'。

两个滤波都在两个整数端点的闭区间内，故 |S'|≤M、|H'|≤M。随后 |G4'|≤2M，并且 S'+G4'=H'，joint 域闭合。

每次滤波用原安全形式 target+τ(old−target)/(τ+h)，保留原完整值向零修正。两个差值均≤2M，分子均≤
2·86400000000·M
=3187597375937010519244800000000 <2^102。

原 divide_102 可用于这两个非负幅值商；第二次 target 是完整 Q61 的 S'，不能再次经过 Q24 drive_state 缩放。把 integrate_state(old128,target128,tau,h) 抽成共用底层，原 integrate_q61 只负责 drive→Q61 后调用，符合这个证明。两次各102轮，总204；这不是已经测量的 native 时间或 NDU 成本。

首事件必须直接令 H'=S'=D、G'=0。不能在 h=0 的 genesis 上机械调用第二滤波，否则 oldH=0 会产生 H'=0、G'=−D。

全部 i128 边界：
- denominator τ+h≤18446744160109551615<2^65；
- version4 的 S/H/target 均≤M，G≤2M，计算 joint 时先验证 S/G 字段范围；
- version4 分子绝对值<2^102，version3分子<2^103，远小于 signed i128 上限；
- 原状态若直接构造 τS+hD，合法 h 可导致 i128 溢出，必须继续用原安全代数；
- 102/103轮长除法每步余数<denominator，shift后<2·denominator<2^66，128位足够；
- version4 G 的只读 Q24 投影幅度≤2^28；version3宽G投影≤2^29。它们不是原有±2^27的输入/预测字段。

## 5. 两种算法共有的严格向外误差

令 δ=S−Y、γ=G−Γ。状态误差为
δ'=aδ+η，|η|<1。

version3 取 ξ=G3'−a(G+S−S')。
version4 取 ξ=H'−(aH+bS')。
两者都有 |ξ|<1，且都精确满足

γ'=aγ+abδ−aη+ξ。

因此 Q24 字单位半径从 B=C=0 开始可取
B'=aB+1/F；
C'=aC+abB+(a+1)/F。

不是 aC+a(B+B') 的松散替代；上式保留了 δ' 与 δ 的代数关系。全合法 τ/h 域上，所有有限前缀：

B≤(τ+1)/F，C≤(3τ+1)/F。

证明 B 的归纳用 a≤τ/(τ+1)。对 C，将不变界条件除以 b：
a(τ+1)+(a+1)/b ≤ τ+(2τ/h+1) ≤3τ+1。
另外 m 次 transition 后 B≤m/F、C≤2m/F，因为 a(3−a)≤2。
两个上界可取较小者。τ∈任意候选区间时，用上端 τ+ 的两个常数就是全区间向外界，不能用采样替代证明。

若要 native 非负整数半径 β≥F|δ/F|=|δ|、χ≥|γ|，无需存 Fraction，可用
β'=ceil(τβ/(τ+h))+1；
u=ceil(hβ/(τ+h))；
χ'=ceil(τ(χ+u+1)/(τ+h))+1。
从0开始同样保持 β≤τ+1、χ≤3τ+1。因为 β≤τ+1 时 u≤h，ceil[a(3τ+1+h+1)]≤3τ。
这些辅助分子也在i128内；但它们是额外计算，不能把其除法免费计入204轮。若仅采用已经证明的全前缀常数或事件数界，则另行明确其计算方式。

G/F 逼近的是 g，不是 e=∂τy；e 的提示是 G/(Fτ)。若采用整数 Q24 响应投影，误差另加不足1个Q24字。固定 τ→τ+Δτ 的既有有限编辑界，还要加入 C·|Δτ|/τ 来替代精确 shadow e。若改用 log-τ Taylor 步，则须另核 log-τ 二阶界，不能直接照搬原 τ 曲率公式。

## 6. 舍入语义确实不同

最小整数例：M=1，τ=h=1，S=D=−1，G=1，H=0。
S'=−1；version3 G'=0、H'=−1；version4 H'=0、G'=1。

真实合法 Q61 前缀也出现1 LSB差异：
τ=1，从 +M seed 开始，h=1 输入−M，随后 h=2 输入+M。
第二次 transition 前 S=0、G=M/2；
S'=12297829382473034410；
version3 G'=−1024819115206086200；
version4 G'=−1024819115206086201。

另一个合法平台例：τ=86400000000、h=1、S=G=0、D=F。
S'=1，version3 G'=0，version4 G'=−1，
而 shadow Γ=−11874725579980800000000/7464960000172800000001 非零。
实际整数 trace 在 τ 的邻域可以保持不变。这直接排除了“G是量化程序普通导数”的解释。
该例若省略原完整值修正，错误的 D+trunc0[τ(S−D)/(τ+h)] 会返回2而不是1。

## 7. 实际有限查错与剩余资格

本地 executor 已offline，所以按root允许使用 functions.exec 的 JavaScript BigInt 与约分有理数；没有执行Python、Rust或HIA，也没有增加原R1 native样本。实际一次执行405ms，全部检查通过：

- 70464个小整数单步组合，含正负/零、宽G闭合及joint域；
- 20655个真实尺度边界组合；其中9435个满足version4 joint域；
- 2162次有限宽长除法对任意精度商/余数比较；
- 576次合法完整前缀transition，两个整数算法分别核对误差恒等式与外包界；
- 612个prefix用独立历史乘积权重及其log-τ导数核对shadow，不只比较两种同形递推。

这些计数是有限数学查错，彼此有包含关系，不能相加声称独立native试验总数。实际代码、完整JSON结果均在functions.store冻结。原kernel/source SHA通过保留的源字节核对。

建议 root 的新ABI实际资格覆盖：genesis S/G/dt约束；±M、±2M和S+G越界；h=1、u64max及denominator进位；两种符号的whole-value修正；上面的真实1LSB语义差异；152B完整echo及字段偏移；response projection范围；checkpoint namespace/version/τ/clock/full-prefix绑定；旧version3请求或checkpoint拒绝。此数学审查不证明新ABI已运行、输入已见证、成本已完整计量、有限编辑有净收益或生产owner已接线。
