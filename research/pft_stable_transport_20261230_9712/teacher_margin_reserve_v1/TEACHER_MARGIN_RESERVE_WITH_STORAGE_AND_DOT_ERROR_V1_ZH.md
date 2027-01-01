# 固定特征输出头的 teacher margin reserve：保留原 margin≥1 门的充分构造

## 1. 对象和两层合同

本稿只研究已知固定特征、固定父输出头和有限 teacher/保护前缀的线性编辑。它不改变现有候选、native88、保护阈值或科学协议；没有读取当前数值选择 reserve，没有新求解、RNE、点积、模型或工具执行实验。

令可编辑词表行集合 J 有 k≥1 行，teacher i 的目标 y_i∈J，特征 h_i∈R^d；H=[h_1,…,h_n]。保护特征 K∈R^{d×m} 已固定。父可编辑头为 P∈R^{k×d}，精确实数编辑族为

\[
\Delta(\rho)=\Delta_0+\rho\Delta_1,\qquad \rho\ge0,\qquad
V(\rho)=P+\Delta(\rho).
\]

只有 J 中的权重可变。outside 非空时，它包含全部未编辑竞争行。所有 bias、温度、隐藏状态、缓存和处理器的语义必须另外固定。本稿的原验收门是温度缩放前、两个已保存 native F32 分数的**精确实数差 ≥1**。如果门定义在温度 τ 后，须把 raw 门和所有误差统一缩放；不能把 e.g. raw 1 自动当归一化 1。若验收另计算一次浮点减法，其额外误差也须加入。

分清两层：

- 线性设计层给出 \(\Delta(\rho)K=0\) 和 teacher 理想分数。
- 存储/原生层对实际 \(\widehat V(\rho)\) 及实际 dot 提供误差上界；线性层等式不自动成为 F32 或 Torch 等式。

下文先给可复核的符号构造，再列存储/原生充分条件。所有系数都必须已知且按同版特征、父权重和图绑定；只有输入 token 和期望答案不提供这些系数。

## 2. 正确的 reserve 方向：每一前缀的 one-hot teacher 增量

把 J 按固定行序记 j_1,…,j_k。定义 \(T\in\mathbb R^{k\times n}\) 为

\[
T_{r i}=\mathbf 1\{j_r=y_i\}.
\]

要求

\[
\Delta_0K=\Delta_1K=0,\qquad
\Delta_0H=D_0,\qquad \Delta_1H=T.                 \tag{1}
\]

因此在 teacher i 上，只有目标行额外增加 \(\rho\)，其余编辑行的额外增量恰为 0，outside 也不变。**对每一个竞争行**，理想目标-竞争 margin 都增加 \(\rho\)，而不是只相对 outside 增加。

陷阱：把所有编辑行都抬高 \(\rho\)，会令任意两个编辑行之间的 margin 增量为 0。例如一维特征 h=1、两个编辑行、方向 \(\Delta_1=(1,1)^T\)，目标和编辑竞争行都增加 \(\rho\)。即使目标相对 outside 改善，也不能用后文 \(1-b\) 的斜率保证该编辑竞争对。不同 teacher 的目标可以不同；必须实现矩阵 T 的逐列合同，不能把“某行曾经是目标”当作所有前缀上都应抬高该行。

### 可达性与最小范数方向

令 \(\Pi\) 为 \(\ker K^T\) 的精确欧氏正交投影，\(\bar H=\Pi H\)，\(G=H^T\Pi H=\bar H^T\bar H\succeq0\)。则

\[
\Delta_1 K=0,\ \Delta_1H=T
\quad\Longleftrightarrow\quad
T v=0\quad\text{对每个 }v\in\ker G.              \tag{2}
\]

在条件 (2) 成立时，唯一最小 Frobenius 范数方向为

\[
\Delta_1^*=T G^\dagger H^T\Pi.                  \tag{3}
\]

证明：\(\Delta K=0\) 等价于 \(\Delta=\Delta\Pi\)，故约束是 \(\Delta\bar H=T\)。由 \(v^TGv=\|\bar Hv\|^2\)，有 \(\ker G=\ker\bar H\)，所以 (2) 是线性方程可达的充要条件。式 (3) 满足 \(\Delta_1^*\bar H=T G^\dagger G=T\)，且每行位于 \(\operatorname{range}\bar H\)。任何其他可行方向与它之差的每行均正交于此空间，故 Pythagoras 给唯一最小范数。对 \(\Delta_0\) 同理，只需把 T 换成 D_0。

G 正定是易检验的充分条件，不是必要条件。若某个 h_i 在 span K 内，则 \(\bar h_i=0\)，非零 one-hot 列不可达。若两个相同特征要求不同的 one-hot 列，也不可达。增加 \(\rho\) 不能修复这类 range 冲突；不得把伪逆输出当作已满足原方程。

## 3. 一般原生误差定理与原 margin≥1 门

固定一份共同 parent-native 分数 \(p^N_{i,j}\)。在同一个 h_i 和同一图/环境下，定义实际新分数 \(\widehat z_{i,j}(\rho)\)。假定对编辑行已有经证明的非负系数 \(a_{i,j},b_{i,j}\)，使整个选定 \(\rho\) 范围内

\[
\left|\widehat z_{i,j}(\rho)-p^N_{i,j}
       -\Delta_j(\rho)h_i\right|
\le a_{i,j}+b_{i,j}\rho.                         \tag{4}
\]

对 outside 行，如果同 hidden、同图、同权重/bias、同环境已经证明其位值不变，可设 a=b=0；否则必须保留实际误差，不能只因没改参数就设零。

设基准理想 margin 和方向斜率为

\[
m^0_{i,j}=p^N_{i,y_i}+\Delta_{0,y_i}h_i
        -p^N_{i,j}-\Delta_{0,j}h_i,\quad
s_{i,j}=(\Delta_{1,y_i}-\Delta_{1,j})h_i,
\]

outside 的 \(\Delta_{0,j},\Delta_{1,j}\) 定义为零。由三角不等式，

\[
\widehat z_{i,y_i}-\widehat z_{i,j}
\ge m^0_{i,j}-A_{i,j}+(s_{i,j}-B_{i,j})\rho,    \tag{5}
\]
\[
A_{i,j}=a_{i,y_i}+a_{i,j},\qquad
B_{i,j}=b_{i,y_i}+b_{i,j}.
\]

所以原门成立的一个完整可检查合同是，对全部 teacher/竞争对都满足

\[
(s_{i,j}-B_{i,j})\rho
\ge 1-m^0_{i,j}+A_{i,j}.                         \tag{6}
\]

若 (1) 成立，则所有 \(s_{i,j}=1\)。再假设基准 \(m^0_{i,j}\ge1\)，取 \(A\ge\max A_{i,j}\)、\(B\ge\max B_{i,j}\) 且 \(B<1\)，就有简洁充分条件

\[
\boxed{\rho\ge A/(1-B).}                        \tag{7}
\]

这里 A 是分数差的误差常数，已经包含目标与竞争两边；不能把单行误差误代入。等号满足原“≥1”，不要求把接受门降为正 margin 或 \(1-\epsilon\)。若需严格 >1，额外留严格 reserve。

更精确时保留每个 \(m^0_{i,j}\) 的现有余量，而不统一丢弃。一般 (6) 的正斜率给下界、零斜率要求右端非正、负斜率给上界；不能总套 (7)。B≥1 或可行区间为空，仅表示此方向/此充分包围未能保证，不证明所有真实候选或所有 native 算法无解。

## 4. 权重 RNE 与条件 FP32 dot 如何产生 a+bρ

下面给一个无需扫描 \(\rho\) 的保守系数构造。它是**条件性点积合同**，不是未经验证的 Torch 全局 \(\gamma_d\) 定理。

固定一个 teacher/保护特征 h 和编辑行 j。记
\(v_0=P_j+\Delta_{0,j}\)、\(v_1=\Delta_{1,j}\)，并定义

\[
s_0=\sum_\ell |v_{0,\ell}h_\ell|,\quad
s_1=\sum_\ell |v_{1,\ell}h_\ell|,\quad
s_P=\sum_\ell |P_{j,\ell}h_\ell|,\quad H_1=\sum_\ell|h_\ell|.
\]

假设实际权重写入为 \(\widehat v=\operatorname{RNE}_{32}(v_0+\rho v_1)\)，且有限、不溢出。取
\(u=2^{-24}\)、\(\zeta=2^{-150}\)。逐项 RNE 满足

\[
|\,\widehat v_\ell-(v_{0,\ell}+\rho v_{1,\ell})\,|
\le u|v_{0,\ell}+\rho v_{1,\ell}|+\zeta
\le e_{0,\ell}+\rho e_{1,\ell},
\]
\[
e_{0,\ell}=u|v_{0,\ell}|+\zeta,\qquad
e_{1,\ell}=u|v_{1,\ell}|.
\]

于是精确存储点积的权重舍入误差不超过
\(r_0+\rho r_1\)，其中 \(r_0=us_0+\zeta H_1,\ r_1=us_1\)。

进一步假设 parent 和 candidate 的两个真实 dot 均满足同一已验证合同

\[
|\operatorname{Dot}(w,h)-w^Th|
\le \gamma\sum_\ell|w_\ell h_\ell|+\omega.       \tag{8}
\]

例如固定128产品、最长舍入路径 \(d_{\rm round}=8\)、至多255个误差节点、IEEE RN/无overflow及既有FTZ/DAZ前提下，可取
\(\gamma=8u/(1-8u)\)、\(\omega=255\,2^{-126}/(1-8u)\)。
这里 \(d_{\rm round}\) 不是特征维数，也不能从“调用了 FP32”推断为8。采用更一般的已证明图时，只能换用其已绑定系数。

由 \(\sum|\widehat v_\ell h_\ell|\le s_0+\rho s_1+r_0+\rho r_1\)，把候选 dot、父 dot 和权重写入三项相加，式 (4) 可取

\[
\boxed{
a=(1+\gamma)r_0+\gamma(s_0+s_P)+2\omega,\qquad
b=(1+\gamma)r_1+\gamma s_1.}                    \tag{9}
\]

全部绝对值与乘积在固定数据已知后可精确或向外计算；不需要先跑多个 \(\rho\) 搜索斜率。系数必须覆盖实际参数域：若实际构造是 F64 proposal 后再 F32 cast，而不是上述 exact RNE，须另有
\(|\widetilde v-(v_0+\rho v_1)|\le t_0+\rho t_1\)。
此时在 \(e_0,e_1\) 中分别再加 \((1+u)t_0,(1+u)t_1\)，不能把 F64 设计等式冒充 exact proposal。

(8) 的适用域至少要求：

- 固定同一 h 的 F32 原字节；parent 和 candidate 都是被证明的图、精度、舍入和节点预算。
- 无 overflow；可用全部绝对和加其已证明误差小于 \(2^{127}\) 的保守 first-overflow 门，或更精确的已审门。权重 cast 本身也须有限。
- 若使用 DAZ 推论，parent/candidate/hidden 原始非零 subnormal 禁止条件必须针对选定新 \(\rho\) 再满足；旧候选的无 subnormal 记录不覆盖整个连续参数族。也可选择已验证的 DAZ=0 合同。
- 无未计入的 bias 加法、额外缩放、TF32/BF16、量化、复用 fanout 或最终分数减法。若实际存在，须增加其独立误差，不能把它们当作免费取消。
- 若 kernel/body/缓存的条件未获证据，(9) 仍只是条件系数，不是实际 native 已通过。

### 保护列在舍入后仍需单独的上界

式 (1) 保证每个保护特征 k_p 都有 \(\Delta(\rho)k_p=0\)。但同样使用 (4)/(9) 时，实际保护分数差仅被保证为

\[
|\widehat z_{p,j}(\rho)-p^N_{p,j}|
\le a^P_{p,j}+b^P_{p,j}\rho.
\]

因此原 \(\epsilon=1/5000\) 门还要求
\(a^P_{p,j}+b^P_{p,j}\rho\le\epsilon\)。
当 \(b^P>0\) 时给 reserve 的上界 \((\epsilon-a^P)/b^P\)；当 \(b^P=0\) 时须 \(a^P\le\epsilon\)。理想保护为零不代表这个误差斜率也为零：绝对值界会丢掉保护等式中的抵消。

最小 teacher reserve 下界可能高于保护/overflow/信赖域上界。这是本构造的真实可检查冲突，不得通过降低原接受阈值消除，也不等于一般权重空间或真实 KL 约束已无解。

## 5. 与已保存旧 KL 全词表 margin 的正确连接

若使用已保存旧 KL 输出作为基准，而非直接证明 \(m^0\ge1\)，还必须把锚差计入。令旧分数为 \(z^{old}_{i,j}\)，与式 (4) **同一** parent-native 锚的旧增量为
\(q^{old}_{i,j}=z^{old}_{i,j}-p^N_{i,j}\)。
则

\[
\widehat z_{i,j}(\rho)
=z^{old}_{i,j}+\rho T_{j i}
 +e_{i,j}(\rho)
 +\bigl(D_{0,j i}-q^{old}_{i,j}\bigr).
\]

所以可把
\[
a'_{i,j}=a_{i,j}+|D_{0,j i}-q^{old}_{i,j}|
\]
代入第3节，以旧完整词表 margin 替换 \(m^0\)。outside 只有在旧/新相对同一父锚均严格不变时才可取 \(q^{old}=0,a'=b=0\)。如果旧 margin 已≥1，式 (7) 仍成立，但 A 必须采用这个含锚差的新 \(a'\)，不能省略 native old q 与理想 D_0 的差。

若 candidate 改用 h=8 图而旧 parent 来自未证明深度的 Torch 内核，不得把两边都代成 h=8。若两边分别已有合法 \((\gamma_N,\omega_N)\)、\((\gamma_P,\omega_P)\)，可改用

\[
a=(1+\gamma_N)r_0+\gamma_Ns_0+\gamma_Ps_P+\omega_N+\omega_P,
\quad b=(1+\gamma_N)r_1+\gamma_Ns_1.
\]

但缺少 parent 的合法系数时，这个条件仍未闭合。同权重、同 hidden 不保证两个不同规约内核输出逐位相同。

只要 outside 已证明不变，其竞争约束可精确压缩为一个固定最大父/旧 outside 分数，加 k−1 个编辑竞争行；若 outside 为空则删去该项。压缩保留全部竞争者，不能只验证目标相对某一个指定竞争 token。

新原生 margin≥1 蕴含唯一目标 argmax，但要由 teacher 结论推出完整 greedy/EOS 链，仍须实际生成每一步的前缀、hidden、缓存、processor 和停止规则与 teacher 合同对应，并完成规定步数。reserve 不证明 body 隐藏相等，也不替代原生 forward；它仅在这些外部条件满足时为有限链提供足够余量。

## 6. 代价、物理分块与可检查的参数区间

对固定 \(\Delta_0,\Delta_1\)，理想更新能量精确为

\[
J(\rho)=\tfrac12\|\Delta_0+\rho\Delta_1\|_F^2
=\tfrac12c_0+c_{01}\rho+\tfrac12c_1\rho^2,
\]
\[
c_0=\|\Delta_0\|_F^2,\quad
c_{01}=\langle\Delta_0,\Delta_1\rangle_F,\quad
c_1=\|\Delta_1\|_F^2.
\]

交叉项可为负，不能无条件称能量随 reserve 单调。若 \(\Delta_0,\Delta_1\) 都由同一最小范数恢复算子产生，则对每个固定 \(\rho\)，其和是该 \([0,D_0+\rho T]\) 等式 RHS 的唯一最小范数更新；这不证明它是所有满足 margin 不等式、所有 F32 权重或真实 KL 的全局最优。

RNE 后实际更新为 \(\Delta(\rho)+E(\rho)\)，存储能量包含
\(\langle\Delta,E\rangle+\|E\|^2/2\)；不能仍直接使用 J。
若需要储存范数上界，可用
\(\|\Delta+E\|_F\le\|\Delta\|_F+\|e_0\|_F+\rho\|e_1\|_F\)，或之后一次精确审计实际字节。范数信赖域、实际 word 有限门和 dot overflow 门必须与 teacher 下界、保护上界共同满足。

物理行块共享同一 Gramian 的接线为：令 \(C=[K,H]\)，按特征物理坐标无重叠、无遗漏地纵向分块 \(C=\operatorname{col}_s C_s\)，
\[
G_C=\sum_s C_s^TC_s,\quad F_0=[0,D_0],\quad F_1=[0,T].
\]
先检验两种 RHS 可达，再求任意精确共同解
\(\Lambda_0G_C=F_0,\ \Lambda_1G_C=F_1\)。
各块恢复
\[
\Delta_s(\rho)=(\Lambda_0+\rho\Lambda_1)C_s^T.
\]

同一全局 \(\Lambda\)、列序、parent 和特征身份是前提；不能让各节点各解完整目标再相加。该写法只用了欧氏 Frobenius 代价。跨块耦合的完整 SPD 代价需要对应加权共同 Gramian，不能省略其交叉项。

系数已固定后，充分参数集合是：

\[
\{\rho\ge0:\text{全部 (6)、全部保护门、存储/图适用域、能量/信赖域门成立}\}.
\]

正/零/负 teacher 斜率按 (6) 分支，保护误差常数已超阈值时拒绝这一充分构造。若采用固定 dyadic reserve 网格，可向上取整 teacher 下界，但取整后必须再次检查所有上界与严格 overflow 门，不能自动放宽精度或阈值。这里没有选择任何当前数据的 \(\rho\)。

## 7. 下一版可以据此检查什么，以及尚未得到什么

一份未来的有限构造协议至少要冻结：parent/head/hidden/行序、全部保护和 teacher RHS、one-hot T 的 range 见证、\(\Delta_0,\Delta_1\) 的原等式验证、a/b 的向外来源、候选 \(\rho\) 域、RNE 管线、两个实际 dot 的图与环境，以及全部原接受门。已暴露特征仍是开发/设计数据，不得改名为新的留出集。

数学上已给出：

1. 非零 teacher reserve 与所有保护等式同时可达的充要条件。
2. 不误抬竞争行的方向和精确最小范数恢复。
3. 有限、可向外计算的 \(a+b\rho\) 系数及原 margin≥1 的充分条件。
4. 保护、overflow、存储范数和 teacher reserve 的共同可行区间。
5. 与旧 native margin/锚、物理分块和实际成本的明确接口。

本稿没有证明新候选数值可行，没有修改当前 D、原生内核或已冻结输出，没有声称当前 Torch 满足 h=8，也没有从有限 teacher 数据推断总体保持或恢复历史全权重。一般符号结论的成立不使其前提免费：特征取得、全词表基准、range 求解、写入和原生验证都有独立成本。

### 依赖与原件范围

本稿的线性代数与三角不等式证明自包含。FP32 图误差部分明确以既有条件合同为假设：joint76_conditional_fp32_dot_bound_v1（tree e021588464251f709ecc317f355f6e5aac762e8c）和固定 h=8 推广 joint76_rounding_depth_v1（tree cf9c7521d46a8efbc4e70d631f926ee41228304f）。旧 margin 迁移接口对应 joint76_teacher_margin_transfer_v1（tree 60f9bdca2b96f14e9c00ee76bf5b8ad8e361e0c2）。本次没有重新执行或重解码其中任何结果。标准线性代数及 IEEE 条件界的工程专门化，不主张新的基础数学发现。
