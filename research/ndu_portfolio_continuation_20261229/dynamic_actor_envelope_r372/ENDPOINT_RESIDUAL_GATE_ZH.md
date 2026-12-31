# 动态 actor 的端点 residual gate：不以 θ 整段 Hessian 为必要条件

本稿把 Root 提出的名义 p 凸性端点界与有限图的单调 Bellman 比较接合。它是既有凸性/强凸性和 residual 比较的具体实现合同，不另称新的最优控制原理。前两份曲率稿保留；本路线用于实际全 body 曲率界过大时的另一种合法接受条件。

状态：SOURCE_ONLY；未执行新模型、训练、求根、native forward 或参数更新。

## C1. 固定 Y 时的名义概率凸性

p,q 都在归一概率单纯形，p_i>0。χ_p(q)=Σq_i²/p_i−1 对 (p,q) 联合凸。函数 Ψ(D)=βδ[1−sqrt(1−D/(β²δ))] 在 0≤D≤β²δ 上凸且单调，域外取 +∞。合成后对同一个固定 simplex q 作部分极小，故 F̃(p,Y) 对名义 p 凸。

β=0 单列 F̃=p·Y。β>0 时旧点的切向梯度 b_i=−κu_i²/2 因而给

F̃(p₁,Y)−F̃(p₀,Y)≥b₀·(p₁−p₀)。

这一步不要求 θ→p 的线段光滑，也不要求把 p-only 的二次余项加回来。p₀,p₁ 必须是同一真实归一 law 的合法端点；只换 logits、只换 marginal 或用未归一概率不能直接套用。凸性只针对固定 Y 的内层 F̃；outer h^{-1} 和递归 continuation 不因此自动对全部名义概率凸。

若完整 simplex 都可达、Y 固定且没有另加费用/熵/校准/质量限制，最大化这个凸函数可取顶点。这是随机化输出 law 的性质，不是同场景 portfolio 权重 a 的分散结论；神经网络可达 law 一般也不是整个 simplex。

## C2. 联合 law 与 payoff 的端点下界

写 dY=Y₁−Y₀、dp=p₁−p₀。先换 p，再在固定 p₁ 下换 Y：

F̃(p₁,Y₁)−F̃(p₀,Y₀)
≥b₀·dp+q*(p₁,Y₀)·dY−β Var_{p₁}(dY)/2。          (C2)

这是 p 的全局支撑平面与已证固定-p 强凸对偶更新界相加。若用可行 qhat 代替中间 q*，且其真实内层 gap≤ε，则额外减 sqrt(2βε Var_{p₁}(dY))。ε 必须是 primal_U−L，不能拿最优值区间宽 U−L 代替。

若 b₀ 只知 b̂_i±e_bi，再减 Σe_bi|dp_i|。实际 dY 的误差、nominal p 误差、outer h、费用及机器端点差还要明确进入本地 backup 区间。这里不把 root/VJP 间隔误差设为零，也不要求对求根迭代反传。

取中间 (p₁,Y₀) 需要合法值/概率接口，通常有一次新的风险原语评估；本稿没有执行它。它不产生新的 oracle 训练标签，只是对声明模型的值计算。

## C3. 解析根上括号

在真实最优点，H₁(t*)≥t*−μ，κ=1/H₁；A2 已证 κ≥β/sqrt(1+v/δ)。因此

t*≤μ+1/κ≤μ+sqrt(1+v/δ)/β。

有理 sqrt 上包围可提供确定右端，不必扩张 maxY+1 直到过根。β>0 必要，β=0 无此根接口。此为后继算法选项，不改动或重播原 40 例求解器。

## C4. 用任意明确 baseline u 做新图 residual 认证

先固定新的真实有限无环生成/控制图，包含其完整输入初值、状态、控制、费用、terminal/STOP 和联合 law。每个节点给一个有限 baseline 数 uν，可来自旧 critic、旧表或其他已声明来源；不要求它本身已等于新真值，也不把 critic AD 当真梯度。

对 STOP 节点，认证 δν≤gν−uν。对 continue 节点，令

Bν(u)=Fν(F̃ν(pν, rν,i+γν,i uchild_i)−cν)，

认证 δν≤Bν(u)−uν。γν,i≥0 可分支不同。Fν 是声明的 outer inverse；在所需 scalar 输入区间有 0≤aν≤Fν'≤Aν。其 domain 须覆盖 baseline backup 及下面的移位值，不只是未知真值。

所有 δν 必须是对总体/精确新模型的合法下界。有限 Monte Carlo visited 点 residual 不能替代完整图或 uniform reachable-domain 的界。

## C5. 单侧有号 residual 递推

定义 φν(m)=aν m（m≥0），φν(m)=Aν m（m<0）。按孩子先于父节点的顺序计算

ℓν=δν，                                      STOP；

mν=min_i{γν,i ℓchild_i}，
ℓν=δν+φν(mν)，                               CONTINUE。       (C5)

则真实新值满足 Vν−uν≥ℓν。

证明：终端直接成立。孩子下界给真实 continuation payoff 逐坐标至少为 baseline payoff+mν。F̃ 全域单调且平移等变，所以内层真值至少是 baseline 风险值+mν。Fν 单调，把它代入；导数积分在正 m 用下界 aν，在负 m 用上界 Aν，得到 φν(mν)。加上本地 residual 下界完成归纳。

这一步是符号敏感的：负 child residual 不能乘较小的 aν，否则会虚报下界。若只能证明 Fν'≥0，仍可取 aν=0，但正 child 改善可能无法传上来。STOP 不经过这个 Fν。

β=0 也适用。finite H 不需要收缩 γ<1；误差放大通过实际 γ 和 A 显式传播。原未截断 NDU 若无单调资格，不能直接继承 C5。

## C6. 完整参数编辑的接受条件

固定训练 context 权重 ρ_x 后，新真值下界为 J₁^lo=Σρ_x(u_root_x+ℓ_root_x)，连同原目标声明的 setup 层。旧真实目标有已认证上界 J₀^up 时，

J₁−J₀≥J₁^lo−J₀^up。

机器端点各有绝对值差 ε₀、ε₁，则机器比较再减 ε₀+ε₁。如果目标本身明确就是从两端已捕获 native f64 输出、按固定精确 link 定义的实现目标，可直接认证该目标的端点，不需要假定浮点程序在中间 C²；这不能冒充另一条 analytic real-lift 目标的无误差等价。

C5/C6 不需要真 actor 梯度或 θ 整段 Hessian。候选方向仍可用已审梯度/优化器提出，但其好坏由实际端点接受门确认。它不证明参数空间全局最优；若还比较最优策略值，必须另接既有可行性与 policy gap 合同。

初始 encoder 改变已经体现在新完整图的真实 z₀。硬 reset/STOP 可以在两端不同，但必须有新图完整语义和 baseline；不能只沿用旧 visited 子图。若需要用 C2 从旧 backup 运输 δν，还必须有两端节点/分支的完整对齐，真实 dY 包含奖励、γ、baseline 子值、transition/状态及费用的全部变化。

在连续状态实现里，u 是完整状态函数时，要认证新 reachable-domain 的 residual，而不仅是旧输入处的 e₀。有限图按全部新节点认证时，这个门不依赖未知的 critic 真实值误差：residual 归纳本身给出后验值界。稀疏采样不能冒充这个条件。

## C7. 如何复用旧 residual 与 C2

若同一 baseline 向量 u 和完整对应图已明确，则可用 C2 得到新旧 inner backup 差的下界 bν，再扣真实费用差。外层 F 固定时：

新 backup−uν
≥旧 backup−uν+φν(bν−dcν)。

把旧 backup residual 的合法下界代入，得到 C5 所需的新 δν。这里 bν 的 Y₀/Y₁ 都是完整 baseline continuation 输入，不是训练 residual 或 critic AD。原偏好/时钟改变时不能仍用同一 F、β、δ 的公式。

直接认证新的 Bν(u) 区间与此运输方案都可使用；应选择可产生实际更紧下界的已有证据。没有强制以巨大的 θ 全段 Hessian 作为任何候选编辑的必要条件。

## C8. 实际剩余距离与可审实现

本包 endpoint_residual.py 实现 C5/C6 的精确有理递推，并拒绝缺孩子、重复节点、非拓扑顺序、非法 γ/outer slope 和未归一 context 权重。它不评估任何 decoder、原生 body 或风险求根。

输入的 residual 下界、old upper 和 endpoint error 必须由真实模型/数据证据提供；代码将结果明确标为 conditional，不能把随手填写的 δ 当模型资格。费用、完整 Z₀、joint law、同 context 目标及自然质量约束仍是实际接线前件。

Root 报告的 trained_raw/anchored 全 body 曲率界仍约 1e19–1e20。这正是保留 endpoint 路线的实际理由：曲率界巨大意味着原 S23 充分条件可能无用，不意味着每一个真实参数编辑都不可能通过端点值证书。本稿尚未产生一条真实 body 参数编辑或自然质量改进。

本文所证是明确的新 F̃ profile。若要把结果记到原未截断 NDU，必须另证真实递归节点上原优化器非负、或其他足以保证两 profile 相同的全节点合同，并保持同一费用/h。只有 baseline 处的一个 original_feasible flag 不保证未知真 continuation 上也相同；F̃ 的改善不能自动转写为原 NDU 的改善。
