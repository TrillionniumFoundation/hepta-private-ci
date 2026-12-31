# 附加线性预算与上限下的 scalar risk allocator

## 状态和继承边界

SOURCE_ONLY / PAPER；本稿没有运行求解器、数学检查器或新实验。
父文 SCALAR_RISK_MULTIPLIER.original.md 为6,820 B，
SHA256 1efbafc75cfdf66b53ff43b8899b50cf997f6e3bdcae1a07562d5d935c7c975b。
父文已允许一般紧凸多面体 K 并给出分段活动面的 τ 单调证明；
本稿不把它称为新发现。这里补充免活动面求导的两参数证明、
完整退化约束枚举、原目标误差界和可实施的保存验证合同。
旧裸 simplex MF70c41、五例、15支持枚举及其实际全部不改。

## 1. 唯一目标和假设

给定 β≥0、r∈R^d、R=R^T≥ηI（η>0）、L、z0，令
\[
z(a)=z_0+La,\quad v(a)=\|z(a)\|^2,\qquad
F(a)=r^Ta-\tfrac12a^TRa-\beta(\sqrt{1+v(a)}-1). \tag{1}
\]
K 非空闭凸。正定二次项使 −F 在 K 上 coercive；
sqrt(1+||z||²) 的 Hessian 为 I/s−zzᵀ/s³（s≥1），非负。
因此 F 为 η-强凹且有唯一最大点 a*。理论不要求 K 有界。
具体分配实现登记有理多面体
\[
K=\{a:Ea=e,\ Aa\le b\}\subseteq\Delta_4. \tag{2}
\]
E 包含 sum a=1；A 保留四个 −a_i≤0，另可加上限、预算和冗余行。
要求独立有理可行点；无效可行点只证明该输入资格失败，不能凭它宣布 K 为空。
首个实现合同只支持正对角 R，η=min R_ii；完全相关 L 和非零 z0 保留。
一般 SPD R 是理论范围，不是当前代码已完成的输入资格。
不能临时加正则或改变费用来获得 η。

## 2. 两参数 VI：无需非退化活动面

对 τ≥0 定义唯一
\[
a_\tau=\arg\min_{a\in K}\{\tfrac12a^TRa-r^Ta+
              \tfrac{\tau}{2}\|z_0+La\|^2\}. \tag{3}
\]
令 0≤τ1<τ2，d=a2−a1，z_i=z(a_i)，s_i=||z_i||。
最优变分不等式为
(Ra1−r+τ1Lᵀz1)·d≥0，
(Ra2−r+τ2Lᵀz2)·d≤0。
相减得到精确符号
\[
d^TRd+(\tau_2z_2-\tau_1z_1)^T(z_2-z_1)\le0. \tag{4}
\]
由于 z1·z2≤s1s2，
\[
(s_2-s_1)(\tau_2s_2-\tau_1s_1)\le-d^TRd\le0. \tag{5}
\]
若 s2>s1，两因子均正，矛盾。所以 s2≤s1；
若 s2<s1，第二因子非负；若相等，τ2s2≥τ1s1直接成立。
故
\[
v(a_\tau)\ \text{非增},\qquad \tau\|z(a_\tau)\|\ \text{非减}. \tag{6}
\]
τ1=0、s1=0、s2=0均由同一不等式覆盖，无除以 τ 或 s。
若 s1=s2，(4)-(5)和 R>0 还强制 d=0；不需要人为指定导数。

定义 w(τ)=τ²(1+v(aτ))、f(τ)=sqrt(w(τ))−β。
则
\[
w(\tau_2)-w(\tau_1)\ge\tau_2^2-\tau_1^2>0. \tag{7}
\]
在(4)中另写出 (R+τ1LᵀL)d，可得 d≠0 时
\[
\eta\|d\|\le|\tau_2-\tau_1|\|L^Tz_2\| .
\]
结合 v(aτ)≤v(a0)，给 aτ 的连续/Lipschitz 性；d=0无需除法。
β>0 时 f(0)=−β、f(β)≥0，故唯一根 τ*∈(0,β]。
根处 τ*=β/sqrt(1+v(aτ*))，QP VI 恰为原 F 的最优条件。
反向从 a* 取同一乘子也成立。β=0单列，只解 τ=0 QP。

若 V≥sup_{τ≥0}v(aτ)，则
\[
f(\tau_2)-f(\tau_1)\ge
(\tau_2-\tau_1)/\sqrt{1+V}. \tag{8}
\]
证明：w增量至少为τ2²−τ1²，而两平方根之和至多
(τ2+τ1)sqrt(1+V)。τ1=0也成立。
可用 V=v(a0)，但先求 a0 是新增一次 QP，须计数。
对 K⊆simplex 可直接用
\[
V=\max_i\|z_0+Le_i\|^2 \tag{9}
\]
作外部上界；不要求 e_i 本身满足附加预算。
有理 bracket [β/(1+V),β] 有效；每步只算
τ²(1+v(aτ))−β² 的精确符号，搜索无 sqrt。
64步不是无条件精度保证；最终误差界不足仍 HOLD。

## 3. 旧15支持枚举的适用边界

裸 simplex 源只把某些 a_i 设零，对非空支持 S 解最多5阶系统。
预算面 cᵀa=B 或正上限 a_i=u_i 不能靠这种置零表示。
反例：β=0、r=(1,1/2,0,−1/2)、R=I。
裸 simplex 最优(3/4,1/4,0,0)；增加 a0≤1/2 后该点不可行，
新唯一最优为(1/2,1/2,0,0)，原 F=1/2。
clip/renormalize 不能代替预算 KKT；本后继不复用原15项作为穷尽证明。

## 4. 完整独立约束基枚举

用精确有理消元将 E 变为独立行基，rank(E)=r_E。
完整原 E/e、变换矩阵和不一致行均保留；不一致等式拒绝。
不要求 Slater，不要求所有紧约束线性独立。
按固定顺序枚举
\[
J\subseteq\{0,\ldots,m_A-1\},\quad |J|\le d-r_E,\quad
C_J=\begin{bmatrix}E\\A_J\end{bmatrix}\ \text{满行秩}. \tag{10}
\]
包括 J=空集。每个独立基解
\[
\begin{bmatrix}H_\tau&C_J^T\\C_J&0\end{bmatrix}
\begin{bmatrix}a\\y\\\lambda_J\end{bmatrix}
=
\begin{bmatrix}r-\tau L^Tz_0\\e\\b_J\end{bmatrix},\quad
H_\tau=R+\tau L^TL. \tag{11}
\]
全部原 Ea=e、Aa≤b和λ_J≥0必须成立；y可为任意符号，
J外乘子为0。完整KKT残差精确为0，互补关系完整核。
非奇异性：齐次解满足 C_Jx=0，内积得 xᵀHτx=0，所以x=0；
再由 C_Jᵀu=0和满行秩得u=0。

**穷尽性证明。**
在多面体极小点，负目标梯度属于 row(E)+cone{紧约束法向量}。
若无此表示，有限维锥分离给 Ed=0、紧行 A_i d≤0且目标严格下降的方向；
所有非紧行在足够小正步仍满足，从而矛盾。
在 R^d/row(E) 的商空间选正系数最少的法向量表示。
若所选投影线性相关，取非零依赖系数 c，必要时换号使有 c_i>0；
以 min_{c_i>0} λ_i/c_i 倍该依赖作消去，所有系数仍非负且少一个正项，
等式乘子吸收 row(E) 分量，矛盾。
所以存在(10)内的独立基，至多d−r_E项。
这也覆盖不等式隐含等式、重复/对向约束与零乘子情形。

多个基可以通过，但其完整a必须完全相同（严格凸唯一性）。
规范选择为登记顺序中第一个通过基；其余记录不得丢弃。
独立基的数量不是完整紧约束数量；后者可以超过d−r_E。

## 5. 退化处理与失败分类

- λ=0合法；不在J中的约束也可以紧。不能强制严格互补。
- 零行、平行、重复及被E隐含的行保留原index；完整约束仍逐项核。
- rank-dependent J保存非零左零向量 c，cᵀC_J=0，不能凭“数值不稳定”跳过。
- 独立J可保存有理右逆W，C_JW=I；saved只核乘积，不需再求rank。
- 已独立的KKT解算失败/超字长/超预算是 FAILED/HOLD；
  不能伪装成该基不可行并继续作穷尽最优声明。
- r_E=d时只有空J，若可行则K为单点；风险仍影响值，不影响可选份额。
- 若均分点不满足预算，不能称其为可部署baseline。登记的可行a_ref用于有效比较；
  uniform可保留“不可行”结果，不能自动clip修复。
- 输入必须先过明确可行见证。没有通过基与算法/资源失败需区分，
  不将一个有限前缀的“暂未找到”宣称为数学不可行。

## 6. 原 F 的误差界：exact QP 情形

在通过exact KKT的 a=aτ 处，记
\[
z=z_0+La,\quad u=L^Tz,\quad t_F=\beta/\sqrt{1+\|z\|^2}.
\]
QP最大化梯度 \(g_\tau=r-Ra-\tau u\) 满足
gτᵀ(b−a)≤0，对全部 b∈K。
原梯度为 gF=gτ+(τ−tF)u；η-强凹给
\[
F(b)-F(a)\le(\tau-t_F)u^T(b-a)-\tfrac{\eta}{2}\|b-a\|^2
          \le\frac{(\tau-t_F)^2\|u\|^2}{2\eta}. \tag{12}
\]
最后一步在整个R^d对增量完成平方；K上的上界自然成立。
若有理δ≥|τ−tF|，则
\[
0\le F(a^*)-F(a)\le
\mathcal E=\delta^2\|L^Tz\|^2/(2\eta),\qquad
\|a-a^*\|^2\le2\mathcal E/\eta. \tag{13}
\]
距离界使用最优a*的VI及F强凹。
这是约束KKT加风险乘子偏差，不是普通梯度范数；边界最优gF通常不为0。
β=0且τ=0给误差界0；L=0也给误差界0，但非零z0风险常数与原值仍须外包。
不能用QP surrogate值替代原F。

## 7. 近似KKT不能直接套exact公式

可行a和λ≥0仍是前提。给任意y，定义
\[
n=E^Ty+A^T\lambda,\quad r_{\rm stat}=(r-Ra-\tau u)-n,\quad
\sigma=\lambda^T(b-Aa)\ge0 .
\]
对任意可行b'，nᵀ(b'−a)≤σ，因此
\[
F(a^*)-F(a)\le
\sigma+\frac{\|r_{\rm stat}+(\tau-t_F)u\|^2}{2\eta}. \tag{14}
\]
若 tF∈[tL,tU]，令cL=τ−tU、cU=τ−tL。
范数平方关于标量c凸，故有理上界
\[
E_{\rm approx}=\sigma+
\frac{\max\{\|r_{\rm stat}+c_Lu\|^2,\|r_{\rm stat}+c_Uu\|^2\}}{2\eta}. \tag{15}
\]
仍有距离平方≤2Eapprox/η。
负λ、不可行a或未验证η都不能以“残差小”替代。
最小实现合同首先要求exact KKT；(14)-(15)仅给将来近似实现明确边界，
不自动准入当前浮点求解器或硬件。

## 8. 最终Q96根与原值

对有理 x=1+||z||²≥1，令k为 floor(sqrt(floor(2^192 x)))，
sL=k/2^96；当k²=2^192x时sU=sL，否则sU=(k+1)/2^96。
保存完整x的分子/分母、k、scale和上下平方关系。
saved仅核整数平方，不isqrt。sL≥1，所以
\[
t_F\in[\beta/s_U,\beta/s_L],\quad
\delta=\max\{|\tau-\beta/s_U|,|\tau-\beta/s_L|\}. \tag{16}
\]
所有除法均有正分母。原F上下界为
\[
F_L=r^Ta-\tfrac12a^TRa-\beta(s_U-1),\quad
F_U=r^Ta-\tfrac12a^TRa-\beta(s_L-1). \tag{17}
\]
完整gradient逐坐标按u_i的符号外包，不把同一tF的相关性当独立数据真值。
(13)直接利用共同标量δ，避免额外LP。
对独立登记的可行a_ref算完整(17)，gain区间为
[FL(a)−FU(ref),FU(a)−FL(ref)]。
达到最优gap目标与严格优于baseline是两个不同门。

也可加FW上界，但一般K的精确FWgap不是 max_i g_i−g·a。
K⊆simplex时旧式仍是合法外部上界，只可能偏松。
若提供中心梯度 \(\tilde g=E^Ty+A^T\lambda,\lambda\ge0\)，
则LP对偶给 \(\sup_K\tilde g^T(b'-a)\le e^Ty+b^T\lambda-\tilde g^Ta\)；
若梯度半宽ε_i，且坐标界[l_i,u_i]已验证，再加
Σ ε_i max(|l_i−a_i|,|u_i−a_i|)。
只可对逐项已验证的上界取min；本最小实现不要求额外LP。

## 9. 有限源接口与保存关系

首个后继合同固定 d=4、1≤rank(E)≤4、1≤rows(L)≤4、
正对角R、m_A≤12（包含四个非负行）。每τ最多
\[
\sum_{j=0}^{3}{12\choose j}=299 \tag{18}
\]
个基记录；rank-dependent也保留。KKT最多8阶。
原15/5、203/3045、210文件、128MiB、owner120/30/150
均不得直接作为新多面体实现的运行资格。

采用(9)时，β>0最多67个τ：
两个端点、64中点、一个最后中点；精确零可提前停止。
所以每问题最多20,033个基记录。β=0只一个τ。
最终候选与可行baseline各一个Q96根；搜索阶段零sqrt。
这里是结构计数，不是CPU、内存或磁盘实际容量证明。
未来实现必须新登记每个完整记录/全流字节帽、字长和操作帽、
不可退款写入、异常前缀、work/close/absolute及独立进程。
不能把更多基偷偷塞入原210文件或截断后仍称完整枚举。

拟API分三层：
- qualify(problem)：严格Fraction；保存全部原E/A顺序、独立等式变换、
  正η、明确可行a_ref、完整input与source身份；不改变目标。
- solve_tau(problem,τ,retain)：按基大小再lex顺序枚举全部J，给完整独立/依赖
  验证数据及(11)全部operands；保存所有primal slack、λ、tight index、
  拒绝理由与唯一完整a。
- solve_registered / verify_saved：有界搜索/独立保存关系核验。
  verifier不导入producer、不重新解QP/消元/优化、不isqrt；
  全部基索引、线性残差、可行性、乘子、两个variance表达式、
  bracket/sign、Q96平方和原F误差界逐项核。

等式消元可保存满秩行基及其从原E的线性组合，反向每条原等式也由
该基表示；两方向同时核rhs，从而证明可行集合没变。
rank-dependent基给非零左零向量，独立基给右逆，均为保存方程验证。
对于独立KKT候选，注册拒绝只能是完整原不等式违反或λ负值；
错误KKT残差/类型/秩数据是整个保存记录失败，不是合法候选拒绝。
完整可行点KKT本身足以证明其QP最优，但不能替代“全部登记基已执行/
全部失败原件保留”的执行范围；结果分别报告。

本包只给完整证明、可实施算法和源合同，不虚构新general-K实现、
saved运行或owner。机器合同中的future source/normal/actual均为null。
后继可按上述接口写新源，不改当前裸simplex库。

## 10. 有限资格建议与研究边界

未来输入须新登记，不能把以下纸面值称为actual：
1. 把旧裸simplex五例以E/A语法表达，比同一原F及完整a，
   不要求不同枚举顺序的过程原字相同。
2. §3的a0≤1/2例：旧解明确不可行，新a=(1/2,1/2,0,0)、F=1/2。
3. 同β0/r/R加预算2a0+a1≤1：
   a=(1/3,1/3,1/3,0)、F=1/3；
   KKT可取sum约束乘子−1/3、预算乘子1/2。
4. 加a0≤0及重复约束：a=(0,3/4,1/4,0)、F=1/16。
   对向非负/上限意味着无严格Slater，不能因此拒绝正确解。
5. 全部a_i≤1/4的单点K：四上限都紧，但只需商空间独立基。
6. 相关L、非零z0、面切换/多个零乘子；不一致等式、无效可行点、
   负λ、漏预算、漏基、坏rank数据、线性残差、根/δ错误、
   把不可行uniform当可部署参考的完整负例。

除新增K外，r/R/L/z0/β均须同一个冻结状态/profile；不得利用预算修正
悄悄更改费用、risk时钟、初始μ或encoder。
这仍是逐状态有限维内层。其正确性不等于神经网络全局训练、HJB/QVI
全局最优、真实多模态输入或HIA/native资格。

