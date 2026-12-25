# 有限对偶帽、完整策略混合与同 μ 可行恢复

## 0. 范围与实际起点

本文接已发表的同 μ 训练设计 [D]，固定 P 为原 1078 个训练 ID、C 为其中已绑定的 512 个 ID、η=5、ε=1/512、FEE=5×10^-6。主目标仍为 P 上 uniform root moment；C 上 moment、负 quality、pixel、MAC 四组相对基线约束各有 512 个顶点。本文不改原 600 步实验、λ 总 L1 cap=1、步长1/512、原数据/种子/初值或任何历史结果；已曝光 USPS 不用于本方案选参。

本次完整读取实际提交 f0a3647cc71bbb0f02b30bc18d5f904a6727109d 中的 ROOT_REVIEW、README 和 MANIFEST [A]，以及既有源文本，不重读原 NPZ/轨迹、不运行模型、AD、exp/log、LP、H 或 host 程序。Root 记录的 H 为 1a2ace61f47-d253-25ef5，完整终态退出0；600次更新/反向/dual更新和602次形状检查闭合，总 forward linear MAC=2,651,998,592。

| 保存的 P1078 连续 F64 量 | 初始 | 600步最终 |
|---|---:|---:|
| root moment | 0.1802862628785541 | 0.16962308093506404 |
| quality | 0.8180171960075455 | 0.8263008472168403 |
| pixel | 0.05197252082028729 | 0.05240169401851035 |
| expected path MAC | 7238.706693099558 | 7279.253814588996 |

这张表本身不判定C512；f0a3647c历史记录保留 hard_gate=not_evaluated、physical_qplus=not_run。随后独立消费者已在6b4a55ebeecf0f040a9ed581f4c45ac210dba96b闭合 [A2]：H1a2acf93df3-d253-260d8退出0，10/10有限例通过，实际全部512顶点按保存数的精确有理值重算。本稿另读其ROOT_REVIEW、H_TERMINAL和OUTPUT_MANIFEST，并完整接收ENDPOINTS原364947 B、核全SHA；只消费其中primary与四个support最大值，没有再次重折512顶点。

| C512保存值增量 | 顶点符号计数 | 最大值的十进制显示 | 最大顶点ID |
|---|---:|---:|---:|
| moment | 512负，0零/正 | −0.011428519791846186 | 568 |
| −quality | 512负，0零/正 | −0.008992271945215246 | 568 |
| pixel | 512正，0零/负 | +0.0004188863047350484 | 428 |
| MAC/18000 | 512正，0零/负 | +0.0024014326214287485 | 1178 |
| raw MAC | 512正，0零/负 | +43.22578718571748 | 1178 |

同μ最坏CE增益的保存moment有理界约为[0.01248130669,0.01331206663]；界针对保存正moment，不认证原Torch.exp正确舍入。因而这一次目标与质量改善，但候选确实不满足pixel/MAC硬约束；执行H0与constraints_accepted=false并存。两种MAC单位均严格失败，不可用归一化舍入抹去raw违约。按本层全部四个已保存最大值，V达到于规范化MAC行；末次λ未在本稿读取，内层gap仍不填。

## 1. 固定数学问题：先区分评价层

令 f_x^0=m_x=Σ_l p(l|x)exp[-5R_l]，f_x^1=−Q_x，f_x^2=pixel_x，f_x^3=C_x/18000；R_l=quality_l−FEE·cost_l。物理成本按原物理概率平均，不能再乘 exp[-5R_l]。训练中的 MAC/18000 是固定单位；最终 raw MAC 另外保留。数学式可用于理想实数图或已经完整绑定的有限概率表，但不能把普通 F64/soft-law 表、q+ 完整轨迹表、认证 exp 区间互相认作同一对象。

θ域预先限制为符合原形状、合法信息、完整路径与预算前提的候选，所有inf取该域；FEE不替代这些前提。基线 b 固定且不反向。设 u_C=(1/512,…,1/512)，v_k=(1−ε)u_C+εe_k，Wε=conv{v_k}：
\[
 F(\theta)=|P|^{-1}\sum_{x\in P}m_x(\theta),\quad
 g_{jk}(\theta)=v_k^\top\!\left(f_C^j(\theta)-f_C^j(b)\right),
 \quad j=0,1,2,3,\ k\in C .
\tag{1}
\]
同一 μ 支持值 hε(d)=(1−ε)mean(d)+εmax(d)。因而全部2048行≤0等价于四个 hε≤0。定义
\[
 S=\{\theta:g_{jk}(\theta)\le0\ \forall j,k\},\quad
 p^\star=\inf_{\theta\in S}F(\theta),\quad
 V(\theta)=\max(0,\max_{j,k}g_{jk}(\theta)).
\tag{2}
\]
baseline 对弱相对约束可行，V(b)=0；它不是严格改善，通常也不是 Slater 严格可行点。P、C 的分离继续有效，任何结论不覆盖 C 外新 context。

在正 moment 域，g_{0k}≤0 全成立等价于每个同一 μ 的 Jμ(θ)≥Jμ(b)。所有 g_{0k}<0 才给所有同一 μ 的严格改善。最坏 CE 增量取决于 max_k Mθ(v_k)/Mb(v_k)，并非两个最坏 CE 的差；最大 moment 增量与最大 ratio 也不必在同一顶点。

## 2. 总 L1 帽的精确内层与有限训练的差别

设 ΛΓ={λ≥0:Σ_jk λ_jk≤Γ}，Γ≥0，L(θ,λ)=F(θ)+λ·g(θ)。对任意固定 θ，
\[
 \sup_{\lambda\in\Lambda_\Gamma}L(\theta,\lambda)
 =P_\Gamma(\theta):=F(\theta)+\Gamma V(\theta).
\tag{3}
\]
**证明。** λ·g≤(Σλ)max(0,max g)≤ΓV。若 max g>0，把全部 Γ 放在任一最大行取等；若 max g≤0，λ=0取等。Γ=0 也成立。正最大值并列时，可在并列行任意分配 Γ；最大值恰0时可在零行分配任意不超过 Γ 的质量。

这是一个最大正违约罚项，不是 Σ[g_jk]_+。若把每组分别限帽，会变成各组最大值的加权和，是另一问题；不能给现有总帽程序换这个解释。

实际600次投影 ascent 没有逐步执行式(3)。对完整保存端点和合法末次 λ，可以独立计算
\[
 r_{\rm inner}(\theta,\lambda)=\Gamma V(\theta)-\lambda\cdot g(\theta)\ge0.
\tag{4}
\]
它衡量该点的内层未达到量，不衡量外层全局最优。保存 F64 的 λ 还须按其确切 dyadic 值核非负和总和≤Γ；普通 reduction 的 sum≤1 不能替代该核。若超帽，分别报告精确 excess，不能悄悄重归一化后冒作旧迭代。λ 饱和不证明 cap 足够，λ 未饱和也不证明硬门可行；不读取完整 g/λ 就不填该量。若末次 λ 属于前一步或不同 ID/列顺序，式(4)不能拼接。


**这次保存点的精确二点比较。** 对[A2]的精确P均值和四个support最大值，本稿仅作有界BigInt重算，得到
\[
 P_1(\theta_{600})-F(b)
 =-\frac{10514544679816605131155}{1272677767133369385091072}
 \simeq-0.008261749322061302<0 .
\tag{4a}
\]
所以即使此点的内层sup被精确完成，Γ=1的罚目标仍把这个已知pixel/MAC违约点排在baseline之前。只让这两个固定点罚值打平的系数是
\[
 \Gamma_{\rm two}=\frac{F(b)-F(\theta_{600})}{V(\theta_{600})}
 =\frac{13570794586377778479104}{3056249906561173347949}
 \simeq4.440341922708586 .
\tag{4b}
\]
这不是全局λ*范数、不是精确罚阈值、更不是新的训练超参数建议。可能有其它可行点比两者更优，也可能有其它违规点在更大Γ仍更优；没有全局证书不能推断。当前600步并未最小化完式(3)，因此这次二点排序也不能唯一解释训练原因。重放源码含原ENDPOINTS全SHA门，独立记录4次有理运算、5次比较、最大检查整数150bit；没有新模型或LP。

进一步，d(λ)=inf_z L(z,λ) 是全局下界。只有拿到 d(λ) 的有效下界，才能把 PΓ(θ)−d(λ) 用作全局 saddle/penalty gap；一个 minibatch loss、梯度范数或600步完成记录都不是它。历史 λ 和 proposal 在采样前固定给的是线性 L 的条件无偏梯度，不是精确 max 的无偏梯度，更不保证有限600步硬可行 [D]。

行缩放 s_jk>0 不改变 S，却把固定总帽罚项改为 Γmax(0,max s_jkg_jk)。因此 λ* 的范数和充分阈值依赖原单位；本稿不借 MAC 重标或行归一化提高当前 cap 的含义。

## 3. 有限罚系数何时足够

### 3.1 有限全局乘子证书

**命题1。** 假设 S 非空、p* 有限并由 θ* 取得；存在一个有限 λ*≥0 满足 d(λ*)=p*。记 L*=||λ*||1。则 Γ≥L* 时 inf PΓ=p*；Γ>L* 时
\[
 P_\Gamma(\theta)\ge p^\star+(\Gamma-L^\star)V(\theta)
 \quad\hbox{对全部 }\theta.
\tag{5}
\]
所有 PΓ 的全局最小点此时都可行且为原问题最优点。若某点已获全局误差证书 PΓ(θ)≤p*+e，则
\[
 V(\theta)\le e/(\Gamma-L^\star),\qquad
 p^\star-L^\star V(\theta)\le F(\theta)\le p^\star+e .
\tag{6}
\]

**证明。** d(λ*)=p* 给 F(θ)+λ*·g(θ)≥p*。又 λ*·g≤L*V，所以加上 ΓV 得式(5)。θ* 可行且 PΓ(θ*)=p*；余项严格正时，任何违约点不能达到 p*。式(6)直接相减，F 的下界由同一个对偶不等式得到。证明不要求 θ 域凸，但要求上述全局证书真实成立，局部 KKT 乘子不能替代它。

Γ=L* 只保证最优值相同，不保证所有罚问题最小点可行。反例：θ∈[0,1]，F=−θ，g=θ≤0。p*=0、λ*=1；Γ=1 时 PΓ恒0，所有 θ>0 都是不可行的罚问题最小点；Γ<1 更会偏向 θ=1。

### 3.2 不知道 λ* 时的可核阈值

在满足标准凸性、相对内部/Slater等资格及有限值条件时，强对偶及有限乘子的存在有适用定理 [B, §§5.2–5.3]；当前神经网络未证明这些条件。即便这些条件成立，Γ=1 是否超过 L* 仍需数值上界。

一个足够、可审的上界是：找到真实严格可行 θs，使全部 g_jk(θs)≤−σ<0，并有全局 F≥F_low。由
\[
 p^\star=d(\lambda^\star)
 \le L(\theta_s,\lambda^\star)
 \le F(\theta_s)-\sigma L^\star,\qquad p^\star\ge F_{\rm low}
\]
可得 L*≤[F(θs)−F_low]/σ。选择 Γ 严格超过这个已认证上界可应用命题1。moment 目标的 F_low=0 可作很粗的下界；缺少全行严格 θs/正 σ 时，不能据此产出阈值。V(b)=0 不满足 σ>0。

更重要的是，只有“对偶 supremum 等于 p*”仍不够。取 θ∈[0,1]、F=−θ、g=θ²≤0，唯一可行点 θ=0，p*=0；λ≥0 的 d(λ)<0 对每个有限 λ 成立，而 sup_λ d(λ)=0。当 Γ>1/2，PΓ 在 θ=1/(2Γ)>0 取 −1/(4Γ)<0；0≤Γ≤1/2 时 θ=1 已给负值。因此任何有限 Γ 都不精确。将F整体加2可得到严格正的目标，以上负值改作相对最优值的差，结论不变；这不是声称固定神经模型已经实现此抽象反例。这里缺的是有限最优乘子/线性误差界，不能用“再增大帽”消除逻辑缺口。

### 3.3 不依赖乘子的修复误差界

**命题2。** 若对域中每个 θ 有一个可行修复 Rθ∈S，且
\[
 F(R\theta)\le F(\theta)+K\,V(\theta)
\tag{7}
\]
对同一有限已知 K 成立，则 Γ>K 给 PΓ(θ)≥p*+(Γ−K)V(θ)。可行最优点存在时，其全部全局罚最小点也可行；e-近似最优的违约至多 e/(Γ−K)。

**证明。** p*≤F(Rθ)≤Fθ+KV，移项即可。这允许 R 不是参数线段。一个常见充分条件是 dist(θ,S)≤κV，且 F 在所用 θ→Rθ 上 L_F-Lipschitz，K=L_Fκ；最近点不取得时可用任意逼近并取极限。局部的误差界只覆盖它的指定域，必须保证最优化/修复都留在该域，不能提升为全局或任意局部驻点结论。

若只有 dist≤κV^a，0<a<1，则相应保证是 F+ΓV^a；通常不能改成线性 ΓV。上面的 θ² 例正是这种退化。未知 K、κ、L_F 或未知 λ* 一律保留 unknown。有限 e>0 也只给违约上界，仍不等于逐行≤0。


## 4. 完整策略 law 混合：能修复什么，不能修复什么

固定同一输入/信息结构、模型和 decoder 语义、环境转移、目标与成本计量。πb、πc 都必须是完整合法的历史依赖策略：每个正质量分支有下一步、终止输出、reward 和整条路径成本。根部抽一个与 context/未来噪声独立的 Bernoulli(α)，随后整条轨迹执行所选策略；根评价先对这次抽签平均 moment，再取 CE。抽签揭示后单独评价再平均 CE 是另一准则。

先要求两列已按同一选择/调度协议定义，并且 baseline 分量的指标确实等于原比较基线；不存在旧列遗漏的选择器费用。在这个前提下，完整条件轨迹 law 为
\[
 {\cal P}_{\alpha}(\cdot|x)=(1-\alpha){\cal P}_{b}(\cdot|x)+\alpha{\cal P}_{c}(\cdot|x),
 \quad f^j_x(\pi_\alpha)=(1-\alpha)f^j_x(\pi_b)+\alpha f^j_x(\pi_c).
\tag{8}
\]
第二式是对同一个终端可测量积分的线性性；moment 的可测量是 exp[-5R]，不是 CE。故相对 πb，
\[
 g_{jk}(\pi_\alpha)=\alpha g_{jk}(\pi_c),\qquad
 h_\epsilon(\Delta f^j_\alpha)=\alpha h_\epsilon(\Delta f^j_c),\quad 0\le\alpha\le1 .
\tag{9}
\]
任一候选支持 S_j>0 时，所有 α>0 仍违规；α=0 只是 baseline retained，不能算严格 root 改善。若候选全部弱门已可行且 F_c<F_b，则任何 α>0 都保留弱可行并改善 P 的 uniform moment；C 上严格 root 改善还需对应的全部 g_0k<0。

本次[A2]的pixel和MAC所有顶点为正，所以在保存表定义的两列期望层、满足式(8)的完整law/成本前提时，任何正baseline混合仍违反这两门。这不是物理q+资格，也不把不同generator两列误作共享tree；当前未闭合的机器/完整列来源须另验。

下面四种操作不能套式(9)：

| 操作 | 正确变化 | 必须另证的事项 |
|---|---|---|
| 按已观察 context 选择 α_x | Δf_x=α_xΔf_x，不再能提出统一 α | 选择器只用合法公开信息；target/label不进入策略；逐顶点重新核，并计选择器成本 |
| 每个决策重新随机选控制器 | 通常产生原两策略之外的交叉轨迹 | 只有保存根 latent 选择或严格等价的历史后验实现才保持原 law |
| 参数插值 θb+α(θc−θb) | generator、概率、reward 全部可非线性变化 | 全段一阶误差/余项、F64回写及 q+ 检验；旧96维界不外推18数组 joint 更新 |
| 输出像素/文本拼接 | 生成新的输出及decoder、质量和成本 | 平方误差的凸性不等于完整策略 moment/成本的线性；须形成新的完整列 |

例如二context d=(1,−1) 时 hε(d)=ε>0，任意正常数混合仍违规；合法 context-dependent α=(0,1) 却给 d'=(0,−1)，hε(d')=−(1−ε)/2<0。这说明它是更大的策略类，不说明当前 caller 已实现它。参数例 f(θ)=θ²、θb=−1、θc=1，law 平均的标量值始终1，参数中点值为0，两者也不相同。

新增固定选择器费用 κ>0 不能漏掉：若候选相对基线成本为 −1，正混合使用新选择器后的成本差可为 κ−α；α<κ 反而违规。若κ计入同一FEE净回报，moment还变为 exp(5·FEE·κ)[(1−α)M_b+αM_c]，不能只修成本列。含包装的两列仍可线性混合，但它们相对旧baseline的增量一般是 o_b+α(Δ_o)，不再是αΔ。因此“所有更小 α 可行”只适用于式(8)的原成本绑定。按本实验只计线性 MAC 的指标，纯类别抽签可以没有新 linear MAC；RNG、内存、CPU与墙钟仍须独立记账，不能称整个选择器免费。



## 5. 什么时候确实得到有限列 LP

固定 generator 及其全部权重、输入 ID、节点概率/物理采样规则、完整可观察历史、decoder、叶 reward 和费用；冻结有限完整策略目录 π0=baseline,π1,…,πK。各列都按同一评价层给出 P 上 m_xa 和 C 上四个 f^j_xa。固定 generator 是本后继的充分复用条件；更一般的不同 generator 随机完整策略也可在共同环境定义混合，但必须携带完整策略身份、全部加载/执行成本和重新评价，不能直接拼接现有不同权重端点的表。

令 c_a=mean_P(m_·a)，G_(jk),a=v_k·(f^j_·a−f^j_·0)。选择常数根抽签权重 w∈Δ_(K+1)，则原 uniform-root 与全部同 μ 四指标组合问题正好是
\[
 \begin{array}{ll}
 \text{minimize}&c^\top w\\
 \text{subject to}&Gw\le0,\quad w\ge0,\quad {\bf1}^\top w=1.
 \end{array}
\tag{10}
\]
这是2048个同 μ 行加 simplex 的有限 LP；不是 min_θ 神经网络问题，也不是最坏绝对 moment 的替代目标。c>0 时，最小化 c·w 等价于该 uniform P 的最大 CE。即使每列有320叶，优化变量仍是根策略权重，不是随意分配跨历史的叶质量。独立选叶权重可能违反节点因果/信息约束，不能当合法策略列。

**可行及达到。** 在式(8)的同一基线/无遗漏包装费用条件下，baseline 列 G_·0=0，所以 e0 可行；有限系数使可行域为紧 simplex 的闭子集，目标取得。若使用不含 baseline 的目录，必须另做可行性阶段，不能以数值求解器状态代替证明。

**正步恢复的充要形式。** 给非baseline目录上的 β∈Δ_K，w(t)=(1−t)e0+tβ：
\[
 Gw(t)=tG\beta,\qquad c^\top w(t)-c_0=t(c^\top\beta-c_0).
\tag{11}
\]
存在正 t 的弱可行、严格 uniform 改善，当且仅当存在 β 满足 Gβ≤0 且 c·β<c0。若一个非baseline可行 w 有 w0<1，取 t=1−w0、β=w_nonbaseline/t 即得反向。t=0不算成功；t>0只证明非baseline标签有正质量，若该列与baseline law完全相同也不是真正更新，严格目标改善须另验。多个坏列可以互补：两列某 hard 增量分别为 (1,−1)、(−1,1)，各自支持 ε>0，而等混合支持0；若两列 moment 均为 baseline 的9/10且其他 hard量不变，则等混合满足全部弱门并严格改善 root。单条坏列加 baseline 的失败不排除这种多列恢复。这是矩阵层的有限例子，不声称这些系数已由当前模型产出。

**严格同 μ root 阶段。** 弱 LP 最优可只改善 P 外于 C 的部分，而全部 C moment 增量为0。若要求每个同 μ 的 strict root，再独立检查
\[
 \max_{w,\tau}\ \tau,\quad 0\le\tau\le1,\quad
 G_{0k}w\le-\tau\ (\forall k),\quad G_{jk}w\le0\ (j=1,2,3),\quad w\in\Delta .
\tag{12}
\]
τ*>0 当且仅当目录内存在这项严格 root 改善。τ≤1仅使阶段有界，不改变正性存在。原 c·w 主目标不被该阶段替换；可固定一个已认证正 τ 后回到式(10)，且仍单独核 P 主目标是否改善。式(12)不会自动给 P 外于 C 的结果。



### 5.1 不存在目录内正改善的证书

对任意 λ≥0 和标量 z，只要逐列精确满足
\[
 c+G^\top\lambda\ge z{\bf1},
\tag{13}
\]
每个可行 w 都有 c·w≥z。证明：左式乘 w 得 c·w+λ·Gw≥z，而 λ·Gw≤0，所以 c·w≥z。baseline c0 是可行上界；若找到 z=c0，则不存在该完整目录的严格 uniform 改善。这个有限 LP 的强对偶/达到条件在有限可行有界情形成立 [B, Proposition 5.2.1]，因此精确无改善时存在相应对偶证书。不能将目录证书扩成所有神经网络/策略的无改善结论。

一个最小证书：c=(1,1/2)，唯一非零 hard 行 G=(0,1)，取 λ=1/2，c+Gᵀλ=(1,1)，z=1。便宜候选严格违规，baseline最优。它与式(3)中的训练 cap 不同：独立LP对偶证书不应强行限于训练 Γ，除非同时报告受限下界变松。

还可直接证明“连非baseline弱可行混合也没有”。若某 λ≥0 满足 min_(a>0)(Gᵀλ)_a>0，则任意 β∈Δ_K 都有 λ·Gβ>0，故 Gβ≤0 不可能。严格分离有限凸包 conv{G_·a:a>0} 与负正交锥给该形式；若缺证书，只能说尚未证明，不把未完成求解算无正步。

### 5.2 区间和字格不自动给 exact optimum

若所有列值仅有包含区间 [cL,cU]、[GL,GU]，w≥0使 GUw≤0 成为真实可行的充分条件；cU·w<cL_0 才充分证明 strict uniform 改善。保留 baseline 差向量恒等为0的共同来源，可避免独立减区间把已知 e0 伪成不可行；这不允许别的未知误差置0。

相反，真实可行集包含于 {w:GLw≤0}；在这个乐观可行域最小化 cL给真实最优下界。它的精确对偶只证明下界，不证明保守LP的浮点 optimum 或真实最优点。若 lower≥cU_0，可排除真实 strict uniform 改善；也可直接对共同来源的相对目标 e_a=c_a−c0 做区间，保留 e0=0，乐观下界≥0 即足够。正 gap应保存为未闭合。同源相关性可合法收紧区间，但不能把逐项区间同时当作可独立实现的叶世界。

根抽签若只支持固定整数计数/字格，连续LP解必须另行投影成可实现权重，再对全部2048行与目标复核。非空连续可行域不保证格点有正改善；相切边界尤其如此。原128位exact入口的拒绝门和160位interval输入不可静默互换；使用现有interval consumer时仍按其显式整数/操作帽和独立原始系数检验，失败保留incomplete。

### 5.3 当前两列的证书与下一列必须满足的条件

[A2]的保存系数给出一个具体两列证书：只在最大规范化MAC行置 λ=Γ_two，其他乘子置0，z=F(b)。由式(4b)，baseline和当前候选两列均满足 c_a+λ·G_·a=z，所以式(13)认证这两个保存列的凸包没有严格uniform改善；任意正候选权重还直接违反pixel/MAC。这是表层两列的显式证书，不是原非凸问题的λ*，也不认证新增调度后的旧列仍相同。

若已有目录的无改善证书为(λ,z=c0)，新完整列a必须至少打破一项旧列证书，才可能让扩充目录严格改善：
\[
 \operatorname{rc}_a:=c_a+\lambda^\top G_{\cdot a}-c_0<0
 \quad\hbox{对至少一个新增列成立。}
\tag{13a}
\]
否则原λ逐列继续可行，原下界c0不变。负reduced cost只是必要条件，不是硬可行的充分条件。例：旧c=(1,1/2)、G=(0,1)、λ=1/2；新增c=9/10、G=1/10给rc=−1/20，却所有非baseline列仍严格违反该行，baseline仍是唯一可行权重。

若还要求旧违规列保持正权重，则对其每个正违约行，必须有另一正权重列在该行严格负以抵消；零slack列不够。若允许彻底替换旧列，每行有某个非baseline非正列仍只是必要条件，跨行可能相互冲突，需完整LP/Farkas证书决定。

后继候选生成因此可以是固定generator下的完整策略pricing：对冻结的λ，降低c_a+λ·G_·a，同时严格保持合法信息、完整路径/预算和输入绑定。λ/proposal在本批之前固定；沿用已证明的条件加权梯度时不得换成同批noisy max。该pricing是新的候选生成目标，master仍保留原uniform F与硬门；神经pricing找不到负列不证明全策略无解，找到负列也必须回master完整验收。任何新forward/pilot/反向单列费用，不能以旧λ证书称免费oracle。

## 6. 完整成本与模型类别的限制

一条物理生成轨迹只执行被选策略的实际可达路径；不能把两个完整前向都做完后再选择，却仍按一次物理生成收费。本模型固定初始 encoder/heads=5792 linear MAC，控制器每次288，T增量3200，I增量4928 [S]：

| 路线 | 完整路径 linear MAC |
|---|---:|
| STOP | 5792+288=6080 |
| T | 5792+288+3200+288=9568 |
| TI | 5792+288+3200+288+4928=14496 |
| I | 5792+288+4928+288=11296 |
| IT | 5792+288+4928+288+3200=14496 |

对混合策略，期望路径成本才是列成本的凸组合；逐路径18000帽要求每个正混合权重列的每条正概率路径都符合。平均成本≤18000不推出逐路径满足：两条成本10000、26000的等概率路径平均18000，却含超预算路径。若根选择器或模型加载新增本计量内成本，表中必须加它并重算净回报 moment 和 hard 行；此时含选择器的baseline列也未必相对旧baseline为零。原样保留baseline应作为不启用新协议的外部分支，不能伪称这个有新增费用的激活LP仍必非空。

离线枚举多列与真实生成不同。共享 prefix 只有在同一模型/输入/已观察历史/实际张量身份下计算一次并复用时才能扣除；“相同标签”或相同期望值不够。原 full tree 每context 646432 MAC 已包括共享前缀，不应按320条独立路径简单求和。后继若共用一次完整 tree、同叶 reward/cost 和 exp，额外列只做 law/fold；这个复用需新源证明，并记录算子、exp、标量、读写、内存和失败费用。

固定 generator 是把列系数视为常数的条件。更新 encoder、head、refiner 或 actor 的连续参数会改变系数和可达 law；对它再取最小仍是外层非凸问题。LP最优只是该有限目录的最优。一般递归 NDU 若没有同一个可线性化 root aggregator、恰当信息时序和完整策略闭包，不可写成“平均终端 CE”的LP；随机化的揭示时刻改变了问题时，须重新定义评价。

本次 joint600改了18数组；baseline与终点不是同一固定generator的两列。它们可以作为各自完整策略在共同环境下另立根抽签实验，但不能利用固定generator的共享tree成本/叶表复用，也不能以神经网络权重平均冒充该实验。



## 7. 最小后继：先消费当前表，再做固定六列恢复

这是下一份可实现候选的设计，当前没有新训练、列求值、优化器或物理执行。两步应分别命名，不能把保存表诊断与新列实验混作同一次已通过的实验。

**第一步：保留已经闭合的保存值验收，再补有限dual诊断。** [A2]已经用9-buffer消费者对相同P/C IDs和初末四列表核完512×4顶点、P uniform目标、最大同 μ moment ratio及raw MAC差；无需重跑它。另需原末次dual时，显式多读并认证对应dual_terminal或601记录末项，才计算式(4)；不能把9.8MB轨迹读入当免费，也不以 λ 饱和来代替 V。这一阶段不新增模型/AD/exp/log，不识别未知全局 λ*，不单凭 g>0 区分 cap 太小、有限随机误差或非凸优化停滞。既有保存诊断/参数恢复草稿 [E] 已覆盖逐步日志和条件余项，本稿不另写其运行器。

**已有六arm只先做来源可比较性筛选。** 对mean600、full-root600、raw-selected600、CV-n1/n2与sameμ600，可先由其保存初末ID/四列表核是否同P/C、同起点、同评价层和成本定义；本稿不声称这些列已全部接齐。若完整表足够，可在另名的保存表目录中加baseline作七列LP，不新增forward。各终点generator不同，不能享用下面固定G的共享tree费用；soft-F64表层可行也不能代替完整q+/decoder/调度列的认证。缺失C512值、实际叶/路径或选择开销时明确返回缺件，而非补零。该既有列筛选由独立诊断工作接续，不改任何六arm训练或按USPS挑选子集。

**第二步：固定初始generator的六个完整策略。** 预先固定原1103初值的 generator、原 initial actor、同1078 ID与原C512；不看USPS选列，也不把当前600步终点generator混入固定G目录。目录只有baseline与五个预定路线偏好策略。动作表如下，三个位置分别是初节点、已T节点、已I节点；均为合法动作，任一泄漏分支也有完整后继：

| 列 | 初节点偏好 | 已T偏好 | 已I偏好 |
|---|---|---|---|
| S | STOP | STOP | STOP |
| T | T | STOP | STOP |
| TI | T | I | STOP |
| I | I | STOP | STOP |
| IT | I | STOP | T |

三合法动作的节点预先固定偏好概率1/2、另两个各1/4；两合法动作的节点固定偏好3/4、另一项1/4。这些简单常数未用端点/USPS数值优化。所有原合法动作仍有正质量；实际仍经过原canonical q+计数接口，禁止把理想概率直接当实际整数law。若该接口/完整来源尚不支持这个新明示profile，则返回Unsupported，不暗改reserve-one/合法集。原actor仍在实际访问的节点调用，再用冻结概率覆盖选择，保留原路径费用；额外概率赋值/抽签操作另计。

在固定原tree中，p0(i|x)、pt(j|x,i)、pit(j|x,i)为完整token分布；动作概率记a0、aT、aI。五个路线块的叶质量严格是
\[
 p0\,a0_S;\quad p0\,a0_T\,pt\,aT_S;\quad
 p0\,a0_T\,pt\,aT_I;\quad p0\,a0_I\,aI_S;\quad
 p0\,a0_I\,aI_T\,pit .
\tag{14}
\]
各块使用image0、image0、image_ti、image_i、image_i和原末token，全部正质量叶均保留。I/IT的已观察第二节点特征仍来自原p0与初token，不能误换pit。此因子式须与完整策略递推及实际整数计数逐项对照；不能把baseline的某个终端route block除以总route概率，因为原动作概率依赖已观察token，条件化整条路线会改变token law。

源上复用同一次完整tree、全部叶reward/pixel和净回报exp，新增五列law与fold，不调用fulltree六遍。该复用是后继须独立验证的实现条件，未写成已发生的节省。若复用门未闭合，不得继续按一遍账运行。

| 预定新求值范围 | 明确的费用/限制 |
|---|---|
| 一个固定G、P1078一次完整tree | 1078×646432=696853696 forward linear MAC；0反向、0更新 |
| 固定320叶净reward的exp | 最多344960个新叶exp；同叶键可缓存，但实际attempted/returned分列 |
| 五列新增四指标点积 | 每列每context按320乘+319加的四个点积，加−Q和MAC/18000两标量，最多5×1078×2558=13787620个标量；law构造、质量核、数组/IO另列 |
| C512约束 | 从同1078真ID表抽取，不再forward；每列完整4×512个顶点 |
| 根权重 | 6个常数权重、baseline恒等零列、2048原约束；主目标仍uniform P |
| 终态 | 候选可行/严格改善、证书无改善、或incomplete/unknown，三者分别保存 |

上表是算子级设计账，不是已冻结 whole-API 时间/整数/输出帽。认证 exp 的区间内部操作、全部law算术、SHA/读写、求解器 proposal和独立 primal/dual 检验，都要复用原预算器逐项封入实际请求；未完成资格或预算推导前不派发。新 exp 是必要成本，不能拿旧已付600步的exp免费替代这些新完整列。



**评价层必须显式命名。** 首个小资格可在理想有限树与保存F64表上核完整列公式；这不能认证 Torch/libm 正确舍入。要声称实际root/硬门，则完整列生产者必须绑定原q+计数法则、实际路径/decoder、同一叶F64 reward、raw MAC和认证exp包含区间，并独立重折全部正质量叶。若这些来源只有action-Q、局部路径或未认证soft概率，返回Unsupported/incomplete，不向LP填一份伪完整列。该要求不借新的producer资格追认既有600步物理通过。

**求解与验收。** 在完整有限列到齐后，可数值提案w，但只用原始有理/区间系数逐行验收；需要实现的根抽签计数也重新验。原始式(10)与可选严格阶段(12)分开。若只取得baseline或无改善对偶证书，结论限定该六列；若发现正改善，再单独实际执行对应完整混合，核主目标、全部同μ四指标、完整路径/预算/completion。旧96位参考p/4不是根抽签变量上已经定义的Armijo门；若沿用要求它的原九门接口，缺少对应同域参考预测时该门保持not_evaluated，不可豁免成passed。根混合是明确新模式，不改旧九门或旧点的判定，也不把LP期望当有限随机输出的逐样本保证。所有失败与旧actual保持。

最少资格反例应先覆盖：baseline恒等0、Γ等阈值的非法并列最小点、无有限阈值、同μ差与两worst之差、恒α无法修复正支持、context-dependent区别、互补两坏列、完整LP对偶无改善、P改善而C全零、选择器费用、字格/区间未决、逐路径超帽但平均达帽。本文附16个小有理手算已在会话JS内实际核完（136次有理运算、53次比较，最大检查整数24bit），只检验公式/矩阵例；另有式(4a/b)保存字段重放。两者都不是模型/LP或未来路线producer资格。实际路线producer与预算仍须源级资格，未把矩阵例当当前模型真实策略。

## 8. 可以支持的结论与尚缺证据

当前可以严格说：[A2]保存表的root/quality改善与pixel/MAC全顶点违约同时成立；总L1帽对应最大正违约罚项；有限全局乘子或已认证修复误差界能给充分阈值；只有乘子suprema相等、某个局部乘子或600步完成不够。对同一完整策略law的常数根混合，正支持违约具有正齐次性，单纯掺baseline无正步修复；有限互补策略目录则可能恢复，且有精确LP和目录内无改善证书。

当前不能说：Γ=1已超过未知阈值；当前终点满足全部C512硬门；已有完整同G六列表；已有全模型/q+桥；根抽签权重已实现；一般递归NDU、outer encoder或所有策略已被LP求解。后继如取得实际数据，应追加独立记录，不回写本稿的 source-only/unknown 状态。

## 9. 来源和引用

[A] 固定实际提交 [f0a3647cc71bbb0f02b30bc18d5f904a6727109d / ROOT_REVIEW.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f0a3647cc71bbb0f02b30bc18d5f904a6727109d/research/ndu_completion_20261219/same_mu_fixed_training_20261222/actual_v1/ROOT_REVIEW.json)，及同目录README_ZH.md、MANIFEST.json。本次全文读三件；不冒称全文读其清单内18个payload。原H/源/初末14库等事实引用Root已发布核收，不是本稿重复实验。

[A2] 固定实际提交 [6b4a55ebeecf0f040a9ed581f4c45ac210dba96b / ROOT_REVIEW.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b4a55ebeecf0f040a9ed581f4c45ac210dba96b/research/ndu_completion_20261219/same_mu_fixed_training_20261222/saved_endpoint_execution_v1/actual_v1/ROOT_REVIEW.json)，及同目录H_TERMINAL.json、OUTPUT_MANIFEST.json；本稿全文读三件并完整接收核SHA的ENDPOINTS.json，后者只消费六个primary/support字段作式(4a/b)。512行的完整复算是其已发表实际执行/Root核收事实，非本稿再次运行。

[D] 已发表 [SAME_MU_ROBUST_TRAINING_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/29f122b9737f3fcc13534880e932488f11a42631/research/ndu_completion_20261219/root_moment_eta5_training_20261222/same_mu_robust_training_design_v1/SAME_MU_ROBUST_TRAINING_ZH.md)，immutable blob705d4b584e40e472d6cec5724e31d9c06eddd010。本稿保留它的P/C、目标、ε/η、信息和预算边界，只补阈值/混合/有限列证明。

[S] 本次全文复读既有 model.py、full_metrics.py、SAME_MU_PROFILE.json、WORK_PLAN.json；精确blob/bytes/SHA另附SOURCE_BINDINGS。cost、320叶因子式、fulltree账和真实cap/metric顺序均直接来自这些源，不从端点数值反推。

[E] repository 独立保存诊断与条件恢复稿，DIAGNOSTIC_DESIGN_ZH.md blob56c649b56d69fc3ccb073ff77cd88a3aea76b91a、FEASIBLE_RECOVERY_ZH.md blob80eaf9503c866cbcb75893cc077e6281629452ef，manifest dc0d08742cde32a966400b05c52682bb195a7d66。本次全文读取这三件；没有把它们的 source-only 状态提升为后处理或恢复实际通过。本稿补充它们未提供的完整罚阈值/有限列对偶证明，复用其日志诊断范围。

[B] D. P. Bertsekas, Convex Optimization Theory: A Summary，作者托管 [MIT原文件](https://web.mit.edu/dimitrib/OldFiles/www/convexdualitycondenced.pdf)，§5.2 Proposition5.2.1及§5.3 Proposition5.3.1；S. Boyd/L. Vandenberghe, [Convex Optimization](https://web.stanford.edu/~boyd/cvxbook/bv_cvxbook.pdf)，§5.2.3–5.3。只援引有限LP对偶与凸资格的标准范围。本文式(3)、(5)–(13)的适用条件与证明在正文给出，不以引用代替当前模型的前提验证。

