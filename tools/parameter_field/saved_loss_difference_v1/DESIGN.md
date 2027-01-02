# Actual saved-model NLL difference：严格有限预算验证器设计

日期：2027-01-02。状态：数学设计与小型独立有理式检查完成；尚未加入 core、尚未运行 saved-byte scale 认证、没有重训或重新执行既有科学实验。

## 结论和严格验证结果范围

可以为同一冻结数据、同一固定 gates、同一棵合法树的两个实际保存模型，构造一个严格有理区间

\[
L_\Delta\le
\Delta:=\sum_{i=1}^{N}w_i
       \log\frac{P_i^{\rm new}}{P_i^{\rm old}}
=F({\rm old})-F({\rm new})
\le U_\Delta .
\]

若严格验证 \(L_\Delta>0\)，则实际保存模型的加权训练 NLL 严格下降。这项结论不需要使用最坏 \(\delta^D\) 下降常数来上界 proxy 求解误差，也不依赖 exact proposal 的 inner gap 为零。它直接核查量化、序列化和读回之后的模型。

采用二进制缩放、正项 atanh 级数的 Horner 形式与共同 dyadic 网格，可同时得到：

- 严格向外区间，无浮点 log、exp 或普通精度库函数参与严格验证结果；
- 每个样本只保留有限长度整数，样本之间不相乘概率分母；
- series 各项不累积互素分母；
- \(\log 2\) 只计算一次，其误差按带符号指数总和的绝对值收费；
- 有限且预先可计算的工作量上界，额度不足时明确 inconclusive；
- 不改变原全局 gap 判据，不把“下降”改称为“全局 ε 最优”。

这仍是固定概率混合模型上的数值严格验证结果。它没有补齐任意 Transformer 权重可辨识性，没有解除固定 component 数量造成的表示能力限制，也不证明 HIA 或分布式实现已经获得加速。

## 1. 输入契约：认证的是哪些 bytes 和哪个损失

输入需要绑定以下身份：

1. 当前 parent 的实际 manifest 与 parameter payload。
2. 待认证 candidate 的实际 manifest 与 parameter payload。
3. 同一 tree identity、token mapping 与固定 gate/data identity。
4. 完整样本 ID 集合、样本顺序、非负权重及全部 shard 覆盖。
5. 本验证器的算术 profile、precision、series 长度、总预算和实现版本。

必须先完整 decode 两组 bytes，并验证每个节点的 exact row sum、floor、精度网格、有限值、结构及 identity。所谓 binary64 并不自动意味着 Q53；本设计的 Q53 profile 还需检查每个实际解码值的分母是至多 \(2^{53}\) 的二次幂。

若应用要求 retention、保护投影、未见子树不改动等条件，应先独立检查这些条件。损失下降不能豁免结构、保护、parent 绑定或数据覆盖约束。计算损失时不使用 candidate proposal 的内存值，也不把上一轮数据对应的统计量当成本轮证据。

定义负对数似然总和与权重：

\[
F(B)=-\sum_iw_i\log P_i(B),\qquad
W=\sum_iw_i.
\]

本设计要求 \(P_i^{\rm old},P_i^{\rm new}>0\)。节点 floor 为 \(\delta>0\)、最大深度 \(D\)、非负 gates 和为 1 时，\(P_i\ge\delta^D>0\)。如果 \(W=0\)，返回 zero_weight_no_op，不声称严格改善。

本文的主实现 profile 要求权重的输入分子位数不超过 64 bits、分母为至多 \(2^{32}\) 的二次幂，与当前 interval 权重限制一致。将全部权重提升至同一分母 \(2^{q_w}\)，\(q_w\le32\)：

\[
w_i=A_i/2^{q_w},\quad A_i\in\mathbb Z_{\ge0}.
\]

即使原始分子只有 64 bits，提升分母后的 \(A_i\) 可能需要 \(64+q_w\) bits；不能仍按 64-bit 整数估算。

## 2. 从 saved bytes 精确计算单个样本的概率

设实际保存节点值为 \(Q_{j,u,a}/2^{b_\theta}\)，其中 \(b_\theta=53\)。固定 gates 在一个共同网格上：

\[
\pi_{ij}=G_{ij}/2^{b_g},\qquad
G_{ij}\ge0,\quad\sum_jG_{ij}=2^{b_g}.
\]

对样本 token \(y_i\)，其树路径长度 \(d_i\le D\)。无需展开全部词表：

\[
P_i(B)
=\sum_{j=1}^{K}\pi_{ij}
  \prod_{(u,a)\in{\rm path}(y_i)}
       \frac{Q_{j,u,a}}{2^{b_\theta}}
=\frac{C_i(B)}{2^{L}},
\quad L=b_g+Db_\theta,
\]

\[
C_i(B)
=\sum_jG_{ij}
  \left[\prod_{(u,a)\in{\rm path}(y_i)}Q_{j,u,a}\right]
  2^{b_\theta(D-d_i)}.
\]

各项均为非负整数，最终 \(0<C_i\le2^L\)。因此一个样本的 old/new ratio 精确等于

\[
r_i=C_i^{\rm new}/C_i^{\rm old}.
\]

共同概率分母已经取消，不必构造一个跨样本的巨大 rational product。

当前 50k scale 的 profile 是 \(D=4,b_\theta=53,b_g=8,K=2,N=256\)，故 \(L=220\)。这个概率整数表示的长度与 \(N\) 无关。

如果 gates 只是一般有理数，可以在每个样本内部先取 gate 分母的公倍数；若每个分母最多 \(b\) bits，则粗略长度界为 \(Db_\theta+Kb\)，仍不随 \(N\) 连乘。但它可能违反当前 4096-bit 中间值限制。因此通用有理输入必须通过每样本位数检查；不能以“有限”代替“满足当前 profile”。本文建议首先实现已经适用当前 scale 数据的 dyadic-gate 路径。

## 3. 不使用浮点的二进制归一化

对任何正有理数 \(r=a/b\)，精确找出唯一整数 \(k\) 使

\[
r=2^k m,\qquad 1\le m<2.
\]

令 \(e={\rm bitlen}(a)-{\rm bitlen}(b)\)。只需比较 \(a\) 与 \(b2^e\)，负指数时改为左移 \(a\)。比较成立取 \(k=e\)，否则取 \(k=e-1\)。再用整数移位构造 \(m\) 的分子、分母，并检查 \(1\le m<2\)。不依赖 floating log2、浮点 frexp 或近似指数判断。

于是

\[
\log r=k\log2+\log m.
\]

若 old/new 均满足 \(\delta=1/64,D=4\)，则

\[
2^{-24}\le P_i\le1,\qquad
2^{-24}\le r_i\le2^{24},\qquad |k_i|\le24.
\]

这里的 \(\delta^D\) 只用于界定指数和位宽，不作为实际下降量的下界。若已验证节点 retention \(c=1/2\)，还可得到 \(r_i\ge c^D=1/16\)，从而 \(k_i\ge-4\)；算法不依赖这个更紧下界。

所有等于 1 的 ratio 可以直接返回 log=0。所有精确的二次幂 ratio 有 \(m=1\)，无需执行 mantissa log 级数。

## 4. 正项级数、余项和共同网格

对 \(1\le m\le2\)，设

\[
z=\frac{m-1}{m+1},\quad 0\le z\le\frac13,\quad q=z^2.
\]

从几何级数积分即可得到

\[
\log m
=2\,{\rm atanh}(z)
=2\sum_{n=0}^{M-1}\frac{z^{2n+1}}{2n+1}+R_M(z).
\]

余项非负，且

\[
0\le R_M(z)
=2\sum_{n=M}^{\infty}\frac{z^{2n+1}}{2n+1}
\le\frac{2z^{2M+1}}{(2M+1)(1-z^2)}
\le T_M,
\]

\[
\boxed{T_M=\frac{9}{4(2M+1)3^{2M+1}}.}
\]

最后一个上界只用 \(z\le1/3\)。它是固定 rational，可以预先严格向上舍入，不调用任何 transcendental 函数。

选择整数 \(p\ge4\)，\(S=2^p,h=1/S\)。定义

\[
{\rm rd}_-(x)=h\lfloor x/h\rfloor,\qquad
{\rm rd}_+(x)=h\lceil x/h\rceil.
\]

所有区间状态都用整数 units 表示为 \(n/S\)。一个乘法之后立即回到同一网格；不把不同 series 项的分母逐项相乘。

先构造

\[
Z^-={\rm rd}_-(z),\quad Z^+={\rm rd}_+(z),
\]

\[
Q^-={\rm rd}_-((Z^-)^2),\quad
Q^+={\rm rd}_+((Z^+)^2).
\]

这里刻意对已包围的 dyadic \(Z^\pm\) 平方。不要先精确平方一个可能有数百位分母的原始 \(z\)；后者会无必要地扩大临时位宽。由于各量非负，上述运算保持 \(Q^-\le q\le Q^+\)。

系数预先一次性包围：

\[
a_n^-={\rm rd}_-\left(\frac1{2n+1}\right),\qquad
a_n^+={\rm rd}_+\left(\frac1{2n+1}\right).
\]

它们在所有样本和 log2 计算之间共享。

## 5. Horner 形式的严格区间算法

设真正的有限多项式为

\[
H_{M-1}=\frac1{2M-1},\qquad
H_n=\frac1{2n+1}+qH_{n+1},
\]

因此截断 log 为 \(2zH_0\)。

区间递推：

\[
H_{M-1}^-=a_{M-1}^-,\quad
H_{M-1}^+=a_{M-1}^+,
\]

\[
H_n^-=a_n^-+{\rm rd}_-(Q^-H_{n+1}^-),
\]

\[
H_n^+=a_n^++{\rm rd}_+(Q^+H_{n+1}^+).
\]

最后

\[
V^-={\rm rd}_-(Z^-H_0^-),\quad
V^+={\rm rd}_+(Z^+H_0^+),\quad
\widehat T_M={\rm rd}_+(T_M),
\]

\[
\boxed{\ell(m)=2V^-,\qquad u(m)=2V^++\widehat T_M.}
\]

所有变量非负；乘法对每个输入单调，因此逐层归纳得到

\[
\ell(m)\le\log m\le u(m).
\]

对于 \(m=1\)，直接定义 \([\ell,u]=[0,0]\)。对于共享常数 \(\log2\)，使用完全相同的程序，输入 \(m=2\)。

### 不依赖 series 长度的舍入宽度界

以下给出一个保守、便于实现审核的界。记区间宽度为 \(w(\cdot)\)。

因 \(p\ge4\)，

\[
w(Z)\le h,\quad Z^+\le\frac13+h<\frac12,
\]

\[
w(Q)\le(Z^++Z^-)w(Z)+2h<3h,
\]

\[
Q^+\le(1/3+1/16)^2+1/16
=\frac{505}{2304}<\frac14.
\]

真正的 Horner 状态满足

\[
0\le H_n\le\sum_{r\ge0}q^r\le\frac98.
\]

一对有向乘法端点的宽度至多为真实输入区间乘积宽度加 \(2h\)。因而

\[
w(H_n)
\le\frac14w(H_{n+1})
   +\frac98\cdot3h+2h+h
=\frac14w(H_{n+1})+\frac{51}{8}h.
\]

初始宽度至多 \(h\)，归纳得

\[
w(H_n)\le\frac{17}{2}h.
\]

最终乘法满足

\[
w(V)\le
 Z^+w(H_0)+H_0^-w(Z)+2h
\le\frac12\frac{17}{2}h+\frac98h+2h
=\frac{59}{8}h.
\]

加上余项向上舍入：

\[
u(m)-\ell(m)
\le\frac{59}{4}h+T_M+h
<16h+T_M.
\]

所以可登记统一 log 误差预算

\[
\boxed{E_{\log}(p,M)=16\,2^{-p}+T_M.}
\]

这个界与样本数 \(N\) 无关，也没有线性乘上 \(M\) 的舍入误差。series 越长仍增加运算数，但 Horner 递推的 \(Q^+\le1/4\) 收缩防止舍入宽度随层数无限累积。

### 简单确定的 series 长度

使用

\[
\boxed{M=\lceil p/3\rceil}
\]

即可保证 \(T_M\le2^{-p}\)，因为 \(9^M\ge8^M=2^{3M}\)，且

\[
T_M=\frac{3}{4(2M+1)9^M}\le2^{-3M}\le2^{-p}.
\]

因此可以直接用更简单的

\[
\boxed{E_{\log}\le17\,2^{-p}}
\]

做预先预算。算法仍可用更紧的 exact \(T_M\) 输出实际端点。

## 6. 每样本收费与共享 log2：必须先累加带符号指数

对各样本，写 \(\log r_i=k_i\log2+\log m_i\)，并计算

\[
[\ell_i,u_i]\ni\log m_i,\qquad
[\ell_2,u_2]\ni\log2.
\]

定义 exact dyadic 累加量：

\[
B^-=\sum_iw_i\ell_i,\quad
B^+=\sum_iw_i u_i,\quad
\alpha=\sum_iw_i k_i.
\]

对 \(\alpha\ge0\)：

\[
L_\Delta=B^-+\alpha\ell_2,\quad
U_\Delta=B^++\alpha u_2.
\]

对 \(\alpha<0\)：

\[
L_\Delta=B^-+\alpha u_2,\quad
U_\Delta=B^++\alpha\ell_2.
\]

符号交换不可省略。权重非负，所以样本 mantissa 误差按其真实权重收费：

\[
U_\Delta-L_\Delta
=\sum_iw_i(u_i-\ell_i)+|\alpha|(u_2-\ell_2).
\]

由统一界得到

\[
\boxed{
U_\Delta-L_\Delta
\le W E_{\log}+|\alpha|E_2
\le(W+|\alpha|)E_{\log}
\le W(1+J)E_{\log},
}
\]

其中 \(J=\max_i|k_i|\)，\(E_2\le E_{\log}\)。

这里有三个容易混淆的点：

1. log2 虽然只计算一次，误差不能仅收费一次 \(E_2\)；正确系数是 \(|\alpha|\)。
2. 逐样本收费 \(\sum_iw_i|k_i|E_2\) 也是严格的，但通常较松；先汇总带符号 \(\alpha\) 可以保留抵消。
3. 不得在已经使用上述全局收费后，再额外加一次相同的 log2 误差。

例如两个等权 ratio 为 2 与 1/2，mantissa 均为 1，\(\alpha=1-1=0\)。算法应精确得到 \([L_\Delta,U_\Delta]=[0,0]\)，不因共享 log2 的近似制造正下降或负下降。

## 7. 为什么不会产生随 N 连乘的分母

mantissa 与 log2 端点都是 \(n/2^p\)，权重都是 \(A_i/2^{q_w}\)。因此 \(B^\pm\)、\(\alpha\ell_2\)、\(\alpha u_2\) 都位于同一个网格

\[
2^{-(p+q_w)}\mathbb Z.
\]

所有跨样本合并都等价于整数加法。样本数只增加累计分子的 \(\lceil\log_2N\rceil\) 位，不增加分母的独立因子。

若输出 mean loss difference，可最后做一次除以 \(W\)：

\[
[L_\Delta/W,U_\Delta/W].
\]

这一步只引入总权重这个单独整数，不是 \(N\) 个概率分母的乘积。严格下降判定本身只需检查 raw lower 的整数 units 是否大于零，无需执行这次除法。

分片验证器可以返回 \(B_s^-,B_s^+,\alpha_s,W_s\) 的整数 units，以及精确样本覆盖。协调端先精确合并 \(\alpha=\sum_s\alpha_s\)，再使用同一 log2 区间，避免因 shard 边界重复收费。共同 precision、coefficient table 和 tail bound 的身份必须一致。

远端签名或 hash 只证明消息身份；它不会把未经重算的远端结果变为可信数学计算。需要受信运行环境、完整重算或另行设计的可验证计算机制。本设计不为远端执行诚实性提供新结论。

## 8. 位宽建议与窄 HIA profile 的接口

以固定 \(D\le4,\delta=1/64,b_\theta=53,N\le2^{17}\)，权重输入限制如前为例：

- 权重提升后的 units \(A_i<2^{96}\)。
- 总权重 units \(\sum_iA_i<2^{113}\)。
- \(|\alpha_{\rm units}|\le24\sum_iA_i<2^{118}\)。
- Horner 状态 \(H^\pm<2\)，\(Z^+<1/2,Q^+<1/4\)。
- series 状态的乘法临时值至多约 \(2p+2\) bits；\(p\le128\) 时 u512 足够。根据各状态的紧界，主要乘法通常可放入 u256，但实现应逐个检查溢出条件。
- 当前 scale 的 \(b_g=8\) 使概率整数至多 221 bits；归一化和构造 \(z\) 的整数粗略至多 246 bits。计算 Qp 的 z 包围需要将分子左移 \(p\)，至多 374 bits（\(p=128\)）。
- 如果窄 HIA profile 使用 gate Q96，则 \(L=308\)，同样步骤粗略至多 \(334+128=462\) bits，仍可用 u512。
- 对这个 Q96 gate profile，如果先精确平方原始 \(z\) 的分子分母，可能需要约 668 bits；本设计通过先包围 z、再对 Qp units 平方，避免这项溢出。
- 取保守的单 log 端点幅值小于 3，聚合端点 units 的幅值小于
  \(3(1+24)2^{p+113}<2^{p+120}\)。
  \(p\le128\) 时幅值小于 \(2^{248}\)（至多 248 bits），带符号 i256 足够。

这些是指定窄 profile 的位宽推导，不是现有 Python API 全域兼容性声明。binary64 的一般指数范围、一般 rational gates、超过上述深度/权重/样本数的输入必须重新计算界或拒绝。每次乘法和移位仍应保留运行时 overflow/admission 检查。

## 9. 有限 work、累计预算与可复现 profile

### 9.1 运算结构

除完整 codec/identity/admission 外，验证计算的复杂度为

\[
O(NKD+NM+M).
\]

第一项是两个模型的观测 token 路径概率，第二项是每样本 log mantissa，最后一项是共享 log2/coefficient/tail。无需为每个样本扫描全部 50k 叶子。

但整个流程仍需读取、校验和绑定完整保存模型，成本为 \(O(K|E|)\) 量级，不能把这部分成本藏在“与词表无关”的结论中。保护或未见子树检查也可能要求遍历全部行。

### 9.2 一个可供实现冻结的保守 primitive 上界

建议把固定宽度整数 add/sub/mul/divmod/compare/shift 都作为计费 primitive；所有操作都有前述位宽上界。初始化、读取、哈希和序列化另列 wall/CPU/bytes，不宣称零成本。

在这个明确定义的新 primitive 口径下，参考实现可以预留：

\[
C_{\rm prob,row}\le2K(D+4),
\]

\[
C_{\rm log,row}\le16M+96,
\]

\[
C_{\rm shared}\le24M+128.
\]

依据是每个 Horner 层仅有两次端点乘法及有向移位、两次系数相加；上式还留有 normalization、z 包围、最终乘法、符号处理、权重累加和检查的余量。实现必须明确每个 helper 的计费并使其不超过这个预留值；如果 wrapper 或额外验证超出预留，就按实际扩大的静态界拒绝或更新事先冻结的 profile。

因此可使用

\[
\boxed{
C_{\rm eval}\le
N[\,2K(D+4)+16M+96\,]+24M+128
}
\]

作为拟议 eval 上界。它不含完整模型 admission/quantize/save/readback 的成本，也不等同于旧代码已测量的 Budget.op 次数。旧 Budget.op 没有逐项单列整数移位和整除，不能将这两个口径无说明地相加后声称通过原实验预算。

在 \(N=256,K=2,D=4\) 下：

| p | M=ceil(p/3) | 拟议 eval primitive 预留 |
|---:|---:|---:|
| 64 | 22 | 123,536 |
| 96 | 32 | 164,736 |
| 128 | 43 | 210,056 |

这些数字是静态预算建议，不是新实验结果或实测性能。整数乘除在有界 \(B\) bits 时可用普通学校算法给出有限 \(O(B^2)\) bit-work 上界；不能把一个任意精度操作当成与位宽无关的硬件周期。

### 9.3 只用一个全任务计数器

验证器不能在每个样本、每个 shard、每轮 precision 升级或每个保存步骤重新创建 Budget。

实现需要事先冻结能够覆盖新整数内核的计费口径，使用整个任务同一累计预算，并在调用前预留剩余额度。若 quantization、实际字节读回、保护检查或本 verifier 的合计预算不足，明确返回 inconclusive_budget，保留此前计数，不缩小数据集来获得成功。

已经完成的旧 scale run 是另一个冻结协议，其 stages 明确没有 saved-byte 认证。不能把本设计追加为“旧 run 当时就已经认证”。后续执行应有新的 continuation/profile identity，并清楚关联原 run、原始累计账本及新增工作。

若需要 precision 升级，可预先固定有限列表 64→96→128，每次仍用同一累计预算；不设无限 while 循环。上表三次 eval 预留相加为 498,328 primitives，尚需完整 admission 等费用。默认建议直接采用 p=96、M=32，并只在事先剩余预算允许时追加 p=128、M=43。

\(N\le2^{17}\) 只用于位宽界，不代表原 2,000,000-operation 预算能运行这个最大样本数。例如 K=8、D=4、p=96 的大 N eval 预留已经超过九千万 primitives，必须在 admission 阶段拒绝或另行事先声明足够预算。

## 10. 当前 scale 参数的误差预算建议

由 \(|k_i|\le24\)，以及 \(M=\lceil p/3\rceil\)：

\[
\boxed{
\frac{U_\Delta-L_\Delta}{W}
\le425\,2^{-p}.
}
\]

精确算式 \(25(16\,2^{-p}+T_M)\) 通常略紧。以下是保守公式的十进制展示；实际门应继续用有理数比较：

| p | M | Mean difference interval width 上界 | W≤2304 时 raw width 上界 |
|---:|---:|---:|---:|
| 64 | 22 | \(2.304\times10^{-17}\) | \(5.309\times10^{-14}\) |
| 96 | 32 | \(5.365\times10^{-27}\) | \(1.236\times10^{-23}\) |
| 128 | 43 | \(1.249\times10^{-36}\) | \(2.878\times10^{-33}\) |

W≤2304 只用了当前 scale 的 256 个样本和每样本权重≤9，没有运行或重新评估 candidate。

因此，如果实际 mean NLL 改善量大于上述 width 界，严格 lower 必为正。反之，若本次 lower≤0≤upper，应报告 inconclusive，不能以“预计改善应较大”代替严格验证结果。固定 precision 和固定预算不保证认证所有正但任意接近零的改善量。

## 11. 判定、保护和原有限停止定理的边界

建议明确区分状态：

- certified_saved_loss_decrease：所有前置合法性/保护条件通过，且 \(L_\Delta>0\)。
- certified_saved_loss_increase：\(U_\Delta<0\)，不采纳。
- exact_zero_change：例如全部 ratio=1，或得到严格区间 [0,0]；不声称严格下降。
- inconclusive_precision：区间跨过零，当前冻结 precision 列表已用尽。
- inconclusive_budget：剩余工作/位宽额度不足。
- invalid_artifact_or_binding：bytes、parent、data、tree、retention 或保护检查失败。

只有前述第一个状态证明训练损失严格下降。它不能直接重用原 accepted_update 标签并暗示同一 η+τ 门已经通过。原来的全局 gap 仍需基于当前模型及完整数据单独计算；epsilon_optimal 只能由其合法上界≤Wε获得。

严格下降也不推出有限步到达全局 ε 最优。例如在 [0,1] 上最小化 f(x)=x，序列

\[
x_t=\frac12+2^{-(t+1)}
\]

每步都严格下降，却收敛到 1/2，且 Frank–Wolfe gap 为 \(x_t\ge1/2\)。因此它不会达到任意 ε<1/2 的 gap 门。

若额外要求一个事先指定的正下降下界 \(L_\Delta/W\ge\rho>0\)，则由于 NLL 有下界，最多有有限次这种更新；这仅证明更新次数有界，并不保证之后已有 ε 最优候选。若希望接回原有限停止证明，需要重新证明：在每个未达 ε 的合法状态，算法总能找到一个通过相应统一下降门的 saved candidate，并且算术/工作预算覆盖全部过程。本设计不声称已证明这项存在性和全程预算。

对于固定真实 \(\Delta>0\)，在允许提高 p、M 的数学极限中，区间宽度趋零，最终可认证；这项点态事实也不能替代固定总预算保证。

## 12. 最小独立测试清单

实现后应至少覆盖：

1. ratio=1：精确 [0,0]。
2. ratio 为 \(2^k\)，含正负 k、±24：只使用 log2 的符号正确端点。
3. 两行 ratio=2 和 1/2，等权：共享指数精确抵消为零。
4. m=2 的公共 log2 路径、m 接近 1、m 接近 2。
5. 负 alpha 和正 mantissa 项相互抵消的情形。
6. dyadic 非整数权重与提升分母后超过 64-bit 的 units。
7. q53 实际 bytes 的 floor/retention、精确 row sum、parent 绑定、未见子树约束。
8. 同一 Budget 贯穿 readback、概率、series 和合并，达到上限立即停止。
9. 重复/缺失 shard ID、错误 precision 或 coefficient identity 必须拒绝。
10. 与独立 exact rational 截断和严格余项参考比较；普通 mpmath 只能作为辅助数值核查。

本轮已经执行了第 10 项的一组纯数学检查：m∈{1,2,3/2,17/16,1+2^-20,2-2^-20}，p∈{4,16,64,96,128}，共 30 例。参考值是更长的 exact Fraction 正项级数及其 exact geometric tail，而不是浮点 log。所有本设计区间都包含整个独立参考区间；还逐项检查了 Q 的宽度与上界、Horner 状态宽度及最终 \(16h+T_M\) 界。此检查没有读取旧实验参数或数据，也没有认证 50k candidate。

下面保留可重做该检查的核心代码：

    from fractions import Fraction as F

    def ceildiv(a, b):
        return (a + b - 1) // b

    def log_interval(m, p, M):
        assert 1 <= m <= 2 and p >= 4 and M >= 1
        if m == 1:
            return F(0), F(0)
        S = 1 << p
        z = (m - 1) / (m + 1)
        zl = (S * z.numerator) // z.denominator
        zu = ceildiv(S * z.numerator, z.denominator)
        ql = zl * zl // S
        qu = ceildiv(zu * zu, S)
        assert F(qu - ql, S) <= F(3, S)
        assert F(qu, S) <= F(1, 4)
        lo = S // (2 * M - 1)
        hi = ceildiv(S, 2 * M - 1)
        for n in range(M - 2, -1, -1):
            lo = S // (2 * n + 1) + ql * lo // S
            hi = ceildiv(S, 2 * n + 1) + ceildiv(qu * hi, S)
            assert F(hi - lo, S) <= F(17, 2 * S)
        tail = F(9, 4 * (2 * M + 1) * 3 ** (2 * M + 1))
        lower = F(2 * (zl * lo // S), S)
        upper = F(2 * ceildiv(zu * hi, S)
                  + ceildiv(S * tail.numerator, tail.denominator), S)
        assert upper - lower <= F(16, S) + tail
        return lower, upper

    def exact_reference(m, R):
        z = (m - 1) / (m + 1)
        total, power = F(0), z
        for n in range(R):
            total += 2 * power / (2 * n + 1)
            power *= z * z
        tail = 2 * power / ((2 * R + 1) * (1 - z * z))
        return total, total + tail

    cases = [F(1), F(2), F(3, 2), F(17, 16),
             F((1 << 20) + 1, 1 << 20),
             F((1 << 21) - 1, 1 << 20)]
    for p in (4, 16, 64, 96, 128):
        M = (p + 2) // 3
        for m in cases:
            lo, hi = log_interval(m, p, M)
            reflo, refhi = exact_reference(m, M + 30)
            assert lo <= reflo <= refhi <= hi

这段独立参考代码为审阅用途，故意没有冒充生产 Budget adapter、codec、binding verifier 或完整 saved-loss 实现。加入 core 前仍需上述完整输入检查和计费。

## 13. 本设计读取的本地依据

数学区间、宽度、位宽和工作量部分是本文推导；标准 logarithm 展开也在第 4 节从正项几何级数给出自足证明。当前 scale 和实现 profile 的事实来自以下实际文件：

| 文件 | 本轮读取 SHA256 |
|---|---|
| implementation/tools/parameter_field/hierarchical_probability_v1/scale/scale_profile.json | 101e1fe97149adf67d52262aa7c7a85f12159cd980784bd66b8f8ddd6062b17a |
| implementation/tools/parameter_field/hierarchical_probability_v1/arithmetic.py | 3a143b72926886ac6db459761afa25c947657006dc9dfaaa9a9032c2a75f4156 |
| implementation/tools/parameter_field/hierarchical_probability_v1/interval_statistics.py | 6e7417016703ca012cd838045c24458d16f058b6491ac10dfad70f11a3813f86 |

没有修改这些文件、实验参数、冻结数据、原始结果或原执行源码。

