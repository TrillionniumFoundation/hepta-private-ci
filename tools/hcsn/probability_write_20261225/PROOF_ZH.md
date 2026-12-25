# 完整概率目标多面体

## 坐标、残差和非空条件

配对正交变换为
\[
a_j=(p_{j,+}+p_{j,-})/\sqrt2,\quad d_j=(p_{j,+}-p_{j,-})/\sqrt2.
\]
逆变换 \(p_{j,\pm}=(a_j\pm d_j)/\sqrt2\) 保持欧氏范数，概率单纯形恰为
\[
a_j\ge|d_j|,\qquad\sum_ja_j=s=1/\sqrt2.
\]
原箱体约束残差 T，而绝对目标是 \(B+T=(a,d)\)，其中 \(B=XW_0\)。完整集合
\[
\mathcal C=\{T:l\le T\le u,\ B_a+T_a\ge|B_d+T_d|,\
\sum_j(B_{a,j}+T_{a,j})=s\}
\]
是一个紧凸多面体。不能把约束直接施加于残差。

残差投影 Y 可变换为绝对投影 B+Y，箱体同时变为 B+l、B+u，求解后减 B。线性 oracle 的代价向量不变，因为平移只改变常数。以下 l、u 均指绝对箱体。

给定 a，d 区间是 \([\max(l_d,-a),\min(u_d,a)]\)。在原箱体 l≤u 下，整个集合非空的充要条件为
\[
L_j=\max(l_{a,j},0,l_{d,j},-u_{d,j})\le U_j=u_{a,j},\quad
\sum_jL_j\le s\le\sum_jU_j.
\]
必要性来自两个 d 区间相交；充分性来自各 a 区间的和覆盖 [ΣL,ΣU]，再逐对选取 d。代码拒绝空集。

## 欧氏投影与真正的平台

一对的拉格朗日目标
\[
\tfrac12(a-y_a)^2+\tfrac12(d-y_d)^2+\nu a
\]
在固定 a 时取 \(d(a)=\operatorname{clip}(z,-a,a)\)，其中
\(z=\operatorname{clip}(y_d,l_d,u_d)\)、c=|z|。二次代价中仍然保留原 y_d；用 z 替代会改变问题。

令 b=sign(z)y_d。a<c 时导数为 \(2a-y_a-b+\nu\)，a>c 时为 \(a-y_a+\nu\)。若 L<c<U，可行性保证 b≥c，故
\[
a(\nu)=\operatorname{clip}_{[L,U]}
\begin{cases}
y_a-\nu,&\nu<y_a-c,\\
c,&y_a-c\le\nu\le y_a+b-2c,\\
(y_a+b-\nu)/2,&\nu>y_a+b-2c.
\end{cases}
\]
平台宽 b−c；y_d 已在箱体内时宽度为零。若 y_d 位于箱体远端外，平台可以很宽。若 c≤L，则 d=z 对整个可行区间成立，只需 a=clip(y_a−ν,L,U)；若 c≥U 且 L<U，只需 a=clip((y_a+b−ν)/2,L,U)；L=U 时固定 a。尤其正 d-box 左侧的 y_d 可能产生 b<c，此时必属 c≤L，不能使用伪负平台。

内部平台的四个折点是
\[
y_a-U,\quad y_a-c,\quad y_a+b-2c,\quad y_a+b-2L.
\]
其他非固定分支只有两个折点。A(ν)=Σa_j(ν) 连续、单调不增、分段仿射。排序至多 4k 个折点，在有限索引列表上二分查找夹住 s 的相邻折点，然后一次线性插值得到乘子。没有容差停止的连续根求解。平台可能导致乘子不唯一，投影点仍因目标严格凸而唯一。

排序 O(k log k)，索引二分 O(log k) 次、每次行和计算 O(k)，所以总时间 O(k log k)、额外空间 O(k)。n 行为 O(nk log k)。浮点代码将平台右端写为 (y_a−c)+(b−c)，避免 b=c 时不同运算顺序制造伪负宽度；最后只修复有界的求和舍入残差，重新计算 d 并验证全部约束。

概率可行点还满足每个 a、|d|≤s。因此实现进一步使用 U=min(u_a,s)，并把守恒/非负的浮点容限只按 max(1,|s|) 缩放，不随冗余巨大箱体边界扩大。此前使用箱体幅度的容限可错误接受零总质量；独立审阅给出反例后已修复并回归。绝对目标减去巨大 base 再加回若消掉概率质量，必须拒绝，不能通过扩大容限掩盖。

## 线性 oracle

固定线性系数 \((g_a,g_d)\)，g_d>0 时选 d=max(l_d,−a)，g_d<0 时选 d=min(u_d,a)，g_d=0 时任选可行 d。折点 h=−l_d（正 g_d）或 h=u_d（负 g_d），截断到 [L,U]。每对代价至多两段，边际斜率依次为
\[
g_a-|g_d|,\qquad g_a.
\]
从 a=L 开始，将剩余质量 s−ΣL 按至多 2k 段的成本升序填充。每对边际斜率不下降，保证先填第一段；浮点成本相同时以 phase 索引保序。若存在已用的高成本段和可用的低成本段，交换质量会降低目标，故该贪心给出全局最优解。时间 O(k log k)、空间 O(k)。

这是标准凸可分资源分配结构的具体应用，没有声称新的通用优化定理。

## 同一个 minimax 定理

固定 X、保护投影 P、λ>0，沿用
\[
L=PX^\top(XPX^\top+\lambda I)^{-1},\quad H=XL.
\]
完整概率残差集合非空、紧、凸，故 conserved_write 的 saddle 证明直接给出
\[
\max_{M\Delta=0}\min_{T\in\mathcal C}
[2\langle T,X\Delta\rangle-\|X\Delta\|^2-\lambda\|\Delta\|^2]
=\min_{T\in\mathcal C}\langle T,HT\rangle.
\]
对任意可行 z，Δ=Lz；令 \(T_-=\arg\min_{\mathcal C}\langle Hz,T\rangle\)，则
\[
U=\langle z,Hz\rangle,\quad
L_{\rm bound}=2\langle T_-,Hz\rangle-U,\quad
gap=2\langle Hz,z-T_-\rangle.
\]
新模块复用 evaluate_set，在新文件中执行通用集合的加速投影梯度；没有修改 Guard 或 ConservedGuard。

同 X、同保护、同残差箱体、同 λ 下，
\(\mathcal C_{\rm prob}\subseteq\mathcal C_{\rm sum}\subseteq\mathcal C_{\rm box}\)，
故精确 minimax 值依次不下降。有限迭代须同时比较上下界差，不能只比较二次目标。

## 两个反例与未闭合的输出约束

取一个 pair、X=1、无保护、λ=1/4，base=(s,2)，残差箱体 \(T_a=0,T_d\in[-3,0]\)。row-sum 允许 T=0，box 和 row-sum 最优保证均为零；其绝对目标仍含负概率。完整集合要求 \(|2+T_d|\le s\)，故
\[
T^*=(0,s-2),\quad\Delta^*=\tfrac45T^*,\quad
value=\tfrac45(2-1/\sqrt2)^2.
\]
但更新后 d 为 \(2+\tfrac45(s-2)>s\)，最小预测概率为
\[
\tfrac1{10}-\tfrac{\sqrt2}{5}<0.
\]
因此未知目标的可行性不意味着更新后线性预测可行。若还要保证输出，应在 Δ 上加入仿射概率约束或明确另行输出投影；不能继续直接使用不带该约束的闭式 gain。此次没有把输出可行性算作闭合。

另将同样 base 的残差箱体收紧为 T=0，row-sum 仍非空，但完整概率集合为空。只检查行和会漏掉这一矛盾。

## 后续问题：严格输出可行性的受约束内层

若要求更新后输出也合法，必须定义另一个可行集合
\[
\mathcal K=\{\Delta:M\Delta=0,\ B+X\Delta\in\text{paired probability simplex}\}.
\]
其行和与非负要求在 Δ 上都是仿射等式或不等式。每个目标残差可行，不表示同一个受保护 Δ 能同时实现所有行的输出约束；K 可能为空。例如全部参数方向被保护冻结、而 B 含负概率时，唯一允许的 Δ=0 不在 K。

设 K 非空，Q 为 ker(M) 的正交基，写 Δ=QU、
\[
X_f=XQ,\quad A=X_f^\top X_f+\lambda I,\quad U_0(T)=A^{-1}X_f^\top T.
\]
给定 T 的问题严格凹，唯一最优点为
\[
\widehat U(T)=\arg\min_{U:QU\in\mathcal K}
\operatorname{tr}[(U-U_0(T))^\top A(U-U_0(T))].
\]
这是 A 度量下的仿射约束 QP 投影，不再是对所有 T 都相同的线性 gain。配方得到
\[
\phi(T)=\max_{\Delta\in\mathcal K}J(\Delta,T)
=\langle T,HT\rangle-
\min_{U:QU\in\mathcal K}\|U-U_0(T)\|_A^2.
\]
φ 作为一族仿射函数的上确界是凸函数；唯一内层最优点给出 Danskin 梯度
\[
\nabla_T\phi(T)=2XQ\widehat U(T)=2X\widehat\Delta(T).
\]
紧目标集合保证外层极小点存在。其凸一阶条件与固定 T 的内层最优性再次给出 saddle，因此 minimax 可改写成 min φ(T)。这保留了凸结构，却没有保留原固定 H 的二次目标或原闭式求解器。

K 非空并不保证 0∈K。如果 base 不合法，零更新回退违反输出约束，也不再有原来的非负最坏改进保证。前述一-pair 例中，严格输出约束要求 \(\Delta_a=0,\Delta_d\in[-2-s,s-2]\)。对负 Δ_d，最坏目标为 \(T_d=s-2\)，故
\[
\max_{\Delta\in\mathcal K}\min_{T\in\mathcal C}J
=\max_{\Delta_d\in[-2-s,s-2]}
\{2(s-2)\Delta_d-(1+\lambda)\Delta_d^2\}
=(1-\lambda)(2-s)^2.
\]
最优 Δ_d=s−2；λ>1 时该值严格为负。正则代价可能超过任何允许改进，不能将缩小目标集合 C 与缩小更新集合 K 混为同一单调保证。如果 base 本已合法，0∈K，非负最坏值才由零更新重新得到。

本节只是精确描述后续问题。此次没有实现 K 的可行性判定、QP 求解、外层收敛验收或受约束回退，不能把严格输出可行性列为已闭合项。

## 独立验收与范围

check_geometry 对 54 个两-pair 四维案例枚举所有独立活动面作为投影参考，用 HiGHS LP 核对 linear oracle；另对 16 个十-pair 二十维案例用独立 LP 验证投影变分不等式 min_w〈z−y,w−z〉≥0。该充要条件不复用本模块的 oracle。

check 使用相同合成数据比较 box / sum / full，记录 lower、upper、gap、目标负概率、保护漂移、耗时，并核对解析反例。小规模 CPU 计时不能证明预训练加速。

范围限定 CPU FP64、1 至 32 个 pair。有限段算法在实数下精确；浮点测量不是有向舍入证明。没有 GPU kernel、反向可微接口、低精度或大词表保证。概率约束也不能自动套用到未经归一化的金融 value channels。
