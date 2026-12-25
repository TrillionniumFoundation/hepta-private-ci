# 整数 q+ 误差从节点到完整路径及根 CE 的传递

状态：数学推导与固定源码核阅；未运行新模型、训练、候选搜索或数据集评测。
依据 SOURCE_BINDINGS.json 的 S6 positive_midpoint.py、S7 exact_law.py、S4 root_acceptance.py、S8 row_metrics.py；旧连续参考审阅见 D1。
本节在每个固定参数端点分别比较实际返回 binary64 权重的精确比例律 P* 与整数 q+，不把 P* 当成理想实数网络。

## 1. 节点的保支持量化

给定有限非负 binary64 权重 u_j，和 s>0，令 p_j=u_j/s；这里比值按精确有理数解释。
正支持大小 K≤Q，N=Q−K，F_j=Σ_{i≤j}p_i。实际程序采用
\[
 B_j=\operatorname{clip}_{[0,N]}\lceil NF_j-\tfrac12\rceil,\quad
 n_j=\mathbf1_{p_j>0}+B_j-B_{j-1},\quad q_j=n_j/Q,\qquad B_0=0.
\]
源码还核验输入总质量容差、非负整数计数、Σn_j=Q 和支持一致；这些是此命题的输入合同。
因为 0≤NF_j≤N，上式 ceil 已在 [0,N]，clip 不改变它。
令 e_j=B_j−NF_j，则 −1/2≤e_j<1/2，且 e_0=e_m=0。
若 p_j>0，
\[
 n_j=Np_j+1+e_j-e_{j-1}>Np_j.
\]
若 p_j=0，F_j=F_{j-1}，因此 n_j=0。于是每个正槽至少有一个计数，零槽保持为零。
K=1 时唯一正槽计数 Q，q=p；K≥2 时又有 n_j≥1≥p_j，故令 D=max(1,Q−K) 可得
\[
 q_j\ge \rho p_j,\qquad
 \rho=\begin{cases}1&K=1,\\ D/Q&K\ge2.\end{cases} \tag{Q1}
\]
这是源码 domination 字段的数学依据；也覆盖 K=Q、N=0，不要求 N 是二的幂。
当 0≤ρ<1，q=ρp+(1−ρ)r，其中 r 是概率律，所以
\[
 \operatorname{TV}(p,q)=\tfrac12\sum_j|p_j-q_j|\le1-\rho.
\]
特别地 Q>K≥2 时，TV≤K/Q。该界无需参数变化留在同一整数分配单元内。

## 2. 自适应树与路径耦合

在同一个固定参数端点，使用完整历史 h 标识节点；两种律在相同 h 上读取同一组 u_j。
终止历史用确定性吸收转移补足有限深度。分别以 p_h、q_h 作为条件转移。
若所有相关节点都有 q_h(a)≥ρ_h p_h(a)，完整历史 ℓ 上
\[
 q(\ell)=\prod_{(h,a)\in\ell}q_h(a)
 \ge\left(\prod_{h\in\ell}\rho_h\right)P^*(\ell)
 \ge\rho_*P^*(\ell),\quad \rho_*=\min_\ell\prod_{h\in\ell}\rho_h. \tag{Q2}
\]
对 P*(ℓ)=0 的历史不需取比值；零概率历史不破坏上述逐点不等式。
于是 TV(P*,q)≤1−ρ_*。等价地可构造概率至少 ρ_* 的共同完整路径分量，其余路径任意耦合。
这不要求不同时间独立；条件概率本来允许依赖整个已生成历史。
若只知道每层节点 TV≤δ_t，则在匹配前缀上逐层作最大耦合，也得到
\[
 \operatorname{TV}(P^*,q)\le1-\prod_t(1-\delta_t)\le\sum_t\delta_t.
\]
对当前树，逐完整路径使用 (Q2) 比逐层统一最大支持更紧。

## 3. 当前 320 条历史的显式界

S7 的实际枚举最多四次选择；S6/S7 固定 Q=2^52。合法支持上限为：

| 终端路径 | 按路径顺序的非平凡支持上限 |
|---|---|
| STOP | 10, 3 |
| T、TI | 10, 3, 10, 2 |
| I | 10, 3, 2 |
| IT | 10, 3, 2, 10 |

T 后禁止再次 T，I 后禁止再次 I，所以后续 actor 的正支持最多 2；浮点下溢只会缩小这里的实际正支持。
因此两种四步路径有相同乘积下界，其他路径的下界更大：
\[
 \underline\rho=(1-10/Q)^2(1-3/Q)(1-2/Q)\le\rho_*,\quad
 \delta_{\rm tree}=1-\underline\rho,\quad
 \operatorname{TV}(P^*,q)\le\delta_{\rm tree}\le25/Q. \tag{Q3}
\]
精确表达为 δ_tree=25/Q−206/Q²+620/Q³−600/Q⁴；应使用该有理数，避免通过浮点数 1 减去接近 1 的乘积来计算这个小量。
25/Q 约为 5.55×10^−15；这是固定模型端点的量化分布界，不是编辑前后两种模型的 TV。

对任何固定输入律 μ，在不相交的 (x,ℓ) 空间，
\[
 \operatorname{TV}(\mu_xP_x^*,\mu_xq_x)
 =\sum_x\mu_x\operatorname{TV}(P_x^*,q_x)
 \le\delta_{\rm tree}. \tag{Q4}
\]
故均匀 512 输入的根混合不会再乘 512。μ 发生变化时需另计输入律误差。
同一确定性输出映射的推前不会增大 TV；编辑导致输出映射本身变化，不能由这个推前结论消去奖励漂移。

## 4. 从路径律到根部风险敏感目标

令 η>0，CE_η(P,R)=−η^−1 log E_P exp(−ηR)。R 必须在全部 (x,ℓ) 上具有共同范围 [a,b]，S=b−a。
若 TV(P,q)≤δ，同一 R 下设 M=e^−ηa、m=e^−ηb，则
\[
 |E_qe^{-\eta R}-E_Pe^{-\eta R}|\le\delta(M-m),\qquad
 |\mathrm{CE}_\eta(q,R)-\mathrm{CE}_\eta(P,R)|
 \le \eta^{-1}\log[1+\delta(e^{\eta S}-1)]. \tag{Q5}
\]
证明：有界函数期望差不超过 TV 乘振幅；两个正指数矩都至少 m，其较大者与较小者之比至多 1+δ(M−m)/m。
若还知道 q≥ρP，则较细的非对称界为
\[
 -\eta^{-1}\log[1+(1-\rho)(e^{\eta S}-1)]
 \le \mathrm{CE}_\eta(q,R)-\mathrm{CE}_\eta(P,R)
 \le-\eta^{-1}\log[\rho+(1-\rho)e^{-\eta S}]. \tag{Q6}
\]
证明：ρ=1 时两律相等；ρ<1 时写 q=ρP+(1−ρ)r，利用 m≤E_re^−ηR,E_Pe^−ηR≤M 控制指数矩比。
实际另用 R'，且 ||R'−R||∞≤e_R 时，两式的相应端点再放宽 e_R，因为 CE 对奖励 sup 范数是 1-Lipschitz。
质量、像素误差对应
\[
 |E_qG'-E_PG|\le e_G+\delta\,\operatorname{osc}(G),\quad
 |E_qE'-E_PE|\le e_E+\delta\,\operatorname{osc}(E).
\]
根 CE 中的 S 是跨全部输入与历史的范围，逐输入各自较小的 span 不能直接替代。
例如只有在已另外证明共同 ηS<6、η=5 时，e<3 与 log(1+t)≤t 才给 (Q5)<728δ/5≤3640/Q。
这条条件示例不是本次新验证的奖励范围，也不是当前收益的数值误差结论。

## 5. 与连续参考及编辑增益的正确衔接

令 P^ideal 是理想网络律，P^batch 是参考批图返回值归一化的律，P* 是实际逐前缀权重的精确比例律。
(Q3) 只给 P*→q+；还必须分别建立 P^ideal→P^batch、P^batch→P* 的误差及奖励误差。
若实际节点原始向量 u 的和为 s，而 p 是目标概率向量，则
\[
 \operatorname{TV}(p,u/s)\le\tfrac12\|p-u\|_1+\tfrac12|1-s|.
\]
输入总质量容差仅约束第二项，不能替代第一项；总和等于 1 的概率向量也可能完全错误。
固定正支持和 (Q3) 不提供梯度误差，也不使分段常数的计数映射拥有连续参考的 score 导数。
对于参数端点 b 与 b+s，若所有来源合并后有 |A_i−F_i|≤d_i^old、d_i^new，
\[
 \Delta A_i\ge\Delta F_i-d_i^{old}-d_i^{new}. \tag{Q7}
\]
不能只扣一个端点误差；不能把 q+ 自身的端点精确/区间验收，替换为未经误差预算的连续 Taylor 推断。
当前真实 q+ 三门的判定仍由完整端点数据直接给出；保守的 (Q5) 无法分辨某个微小增益，不会反过来否定直接端点判定。
本节闭合的是量化节点到根部目标的一段数学链，未给一般递归 NDU、全模型或多模态动态控制的全局最优性证明。
