# 代理改善到真实端点：充分条件与未闭合项

## 1. 局部模型不是实际F32目标导数

原48个VJP来自CPU/F32计算图，feedback和旧Hamilton counts在提案中冻结；fine使用continuous代理。它们不含codec、F32舍入、离散Hamilton分配或公开partition切换的精确导数。本附录不把自动微分词直接宣称为某个实数函数的精确gradient。

对每个真实质量坐标j，另指定一个光滑实数代理f_j，参数顺序与原θ一致。令保存g_j的导数误差满足||∇f_j(θ0)−g_j||_*≤ε_g,j，且沿端点段Hessian范数≤L_j。设A_j为保存局部行，并有
||A_j−g_jᵀB||∞≤ε_A,j。

令实际保存F32参数的编辑dF=θF−θ0=λBc+e，其中e包含direction形成、更新加法、box及最终RNE的影响。若两个端点还满足
|Qactual_j(θ)−f_j(θ)|≤ε_actual,j(θ)，则Taylor不等式及Hölder给

\[
\begin{aligned}
 Qactual_j(\theta_F)-Q0_j\ge{}&
 \lambda A_jc-\lambda\epsilon_{A,j}\|c\|_1
 -\|g_j\|_*\|e\|-\epsilon_{g,j}\|dF\|\\
 &-\tfrac12L_j\|dF\|^2
 -\epsilon_{actual,j}(\theta_0)
 -\epsilon_{actual,j}(\theta_F).                    \tag{P1}
\end{aligned}
\]

若(P1)右端至少为原精确δ*_j=max(κ_j,Q0_j)−Q0_j，对所有96行同时成立，便是原目标质量的充分保证。它不使用表示后F64 deficit替代δ*。

证明顺序是actual−f两端误差、f的Taylor下界、gradient误差、dF分解、A收缩误差。各项不能删掉。例如冻结feedback的代理和真实新feedback有差异，属于ε_actual；F32 VJP与实数f的差异属于ε_g；旧Gram的浮点收缩属于ε_A。

当前实验未给全部ε_actual、ε_g、L的严格界。因此不能用(P1)免除任何实际codec、质量、domain、完整性或partition验收。对参数连续线段的保证也不能由两个实际端点通过推得。

## 2. 只覆盖codec量化的局部界

在相同head输入、相同有效payload形状/target和同一分配law下，设raw sample z、target y满足|z−y|≤D，codec整数sample k满足|k−z|≤ε。平方质量q=1−(sample−y)²/D²有

\[
 |q(k)-q(z)|\le {2\epsilon\over D}+{\epsilon^2\over D^2}. \tag{P2}
\]

因为两平方差为(k−z)(k+z−2y)。按样本平均保留同一界。image/video的质量span为255，audio为65535；ε要由实际codec规则及其准入域另证。无效/截断/形状变化不在(P2)的前提中。

(P2)不控制后继feedback、flow状态、策略概率、encoder或公开分组变化，也不能把text的cross-entropy代替κ=1字节门。它只是一项可加的codec误差，不能把它当整个模型代理误差。

## 3. 三种law不能只靠soft代理合并

对于相同物理机会/codec核和相同历史上的条件actor，质量φ∈[0,1]时，两种law的质量差至多其叶分布TV。五动作Hamilton给原continuous与legacy单节点TV≤3/40，fine（N=2⁶⁰）单节点TV≤33/(40N)；两阶段顺序耦合可给两倍界。这个既有解析界很松，尤其legacy，不能替换任何精确实际law门；一般质量范围长度Dφ要再乘Dφ。

这些是同一输入p、同一归一语义、同一chance及codec下的条件界。若feedback使后继核不同，要另处理后继差异，不能把两层TV乘法用于不同树后假装已验证。

旧legacy代理使用baseline counts。若新端点完整72个条件actor counts与baseline逐项相等，则该端点的allocator质量代理误差可为0，但仍须处理head/feedback/gradient误差。相同endpoint counts不证明整条参数路径都在同一个Hamilton cell。fine虽跳变小，原exact非退化门也不允许忽略它。

## 4. 保持Hamilton cell的充分条件

在单个五动作节点，写a_i=11p_i，n_i=floor(a_i)、r_i=a_i−n_i、m=11−Σn_i，原规则把余下m个名额按r_i和固定tie-break分配。假设整个待证参数段有|Δa_i|≤ε。

若所有i满足ε<min(r_i,1−r_i)，floor不变。若0<m<5，再要求选中与未选中的最小余数差>2ε，则top-m集合不变，因而全部counts不变。m=0时只需先满足floor条件。证明直接由区间夹住同一整数单元及两数差变化≤2ε。

这仅是充分条件；r_i=0或cutoff打平时该严格裕量可能为0，但沿某些单边方向仍可保留counts。不能由没有正裕量宣称原问题不可行，也不能把该算法cell条件添加为原科学门。tiny参数变化可在cutoff处交换一项Hamilton count，造成非零TV跳变，所以不存在不带cell条件的全局平滑导数。

所需uniform p变化界必须覆盖真实F32运算、feedback和新head状态，不能只给理想softmax的局部Lipschitz常数。codec舍入/selector、root和child公开key等价类还各有自己的边界。count不变并不保证public partition不变，反之亦然。

## 5. 量化停滞的判定边界

若全部实际payload字节、同一target及其decoder语义均相同，质量可从独立已验baseline继承；这要比较完整字节，不能只比较保存quality或模型t。若实际媒体不同，不执行codec的接收器应给inconclusive，而不补造新质量。

当前ROOT报告三个λ的实际Ψ与baseline相同，且CELL/PARTITION为UNCHANGED；这本身不能推出全部quality、媒体字节或全部continuous概率相同。它说明原固定菜单未找到严格恢复下降，不能证明更大步长、更大basis或原问题不可行。

后继仍按原科学门实际验收。若跨cell/partition但全部实际门通过且真实Ψ下降，可按已冻结规则保留科学进展，并清楚标记固定cell理论不适用；不把跨cell候选自动删掉，也不宣称跨越路径有局部导数保证。


