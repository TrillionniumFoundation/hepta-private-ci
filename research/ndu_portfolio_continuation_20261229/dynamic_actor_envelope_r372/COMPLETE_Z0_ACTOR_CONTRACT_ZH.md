# 完整 Z₀、动态 actor 与分段 S23 实现合同

依赖同包 ACTOR_LAW_CURVATURE_ZH.md 的 A1–A7。本稿把该新 simplex 目标接到完整参数化生成图、真实 critic 误差和实际写入步长；没有把这些前件当成已经在自然全模态模型成立。

状态：SOURCE_ONLY；没有新增模型/训练/NDU 求根、原生 forward/backward 或参数更新。

## B1. actor、decoder 与风险对手分别定义

θ 包含本次要更新的 encoder、neuron/body、decoder/readout、actor 参数及真实参数 alias。β、风险时标 δ 和外层 h 的偏好参数是问题定义，在本稿中固定；自由把 β、δ 降至零不算质量提升。

在有限预算 H 的完整分支图上，节点 ν 的可观测状态为 zν(θ)，控制 aν=A(θ,zν)，名义生成 law 为 pν,i=P_i(θ,zν,aν)，孩子状态为 T_i(θ,zν,aν)。p 才是 decoder 采样分布。qν 是每个递归价值节点内的风险对手，不作为新的 decoder 采样 law。

若 actor 本身随机化有限动作，可将真实 actor 概率与条件 decoder 概率乘成同一完整名义分支 law，其 score 必须含两者。连续 portfolio 控制则由合法的 aν 映射进入 law、奖励、费用和 transition；不能沿用“p 固定时 portfolio 凹”的结论。

persistent shared latent H 需要完整 history 或充分 belief state；只保存单步 marginal laws 通常不够。每步重采样 H 与跨步固定 H 是不同模型合同。有限 latent mixture 的完整联合概率和 posterior chain 由已有 joint-law 接口提供，不能从八条 marginal 唯一恢复。

## B2. 完整初值与参数二阶交叉

z₀=I(θ,x) 必须包含整个计算初值：content embedding、body hidden/mass/age/escape、belief、预算/时钟、初始控制及其他实际状态。只给文字/图像 embedding 的 encoder Jacobian 不构成完整 Z₀。

对同一条实际参数曲线 θ(t)=θ₀+tΔ，θ'=Δ、θ''=0：

z₀'=I_θΔ，
z₀''=I_θθ[Δ,Δ]。

每节点 actor 的导数为

a'=A_θΔ+A_z z'，
a''=A_θθ[Δ,Δ]+2A_θz[Δ,z']+A_zz[z',z']+A_z z''。

孩子状态必须完整传播

z_i'=T_θΔ+T_z z'+T_a a'，

z_i''=T_z z''+T_a a''
 +T_θθ[Δ,Δ]+2T_θz[Δ,z']+2T_θa[Δ,a']
 +T_zz[z',z']+2T_za[z',a']+T_aa[a',a']。

令 ξ=(θ,z,a)。奖励/费用/terminal 的二阶项为 f''=D²f[ξ',ξ']+Df·ξ''。名义 law 的相对导数必须是

s_i=D log P_i·ξ'，
c_i=(D log P_i·ξ')²+D²log P_i[ξ',ξ']+Dlog P_i·ξ''。

这同时覆盖共享参数、encoder Hessian、actor/body 交叉和 law credit。所有界覆盖整段全部可达分支，不能用采样访问点或单个 directional 2-jet 代替。

## B3. finite-horizon 真实递归值

固定一个在整段共同可行的控制模板及其 STOP 路由；这里不求导最优策略 sup。若模板内部的硬 STOP 随 θ 穿越，其不光滑仍须另审，simplex 定理没有替它消除。

STOP/terminal 节点直接取声明的终值 Vν=gν(θ)，单独给 Gν≥|gν'|、Lν≥|gν''|；不自动经过 continuation 的 h^{-1}。

continue 节点按同一真实 stage 合同定义

Yν,i=rν,i(θ)+γν Vchild_i(θ)，
Bν=F̃ν(pν,Yν)−cν(θ)，
Vν=Fν(Bν)，Fν=hν^{-1}。

γν 在本稿固定且非负；有限 H 可 γν=1，不人为添加折现。cν 是另列确定费用，若费用已在 r 中则不重复扣除。setup 依项目声明作为独立层；若它是 implicit 层，必须按同一递推实现，不能擅自改为免费或线性扣除。

在整段真 Bν 范围上有 0≤Fν'≤αν、|Fν''|≤ην。令 R₁,R₂ 控制 reward 导数，C₁,C₂cost 控制 c 导数，则

Dν=R₁+γν max_child G，
Eν=R₂+γν max_child L，

M₁ν=Dν+A₁ν+C₁，
Gν=αν M₁ν，

Lν=αν[Eν+Kν(Dν)+C₂cost]+ην M₁ν²。

A₁ν、Kν 由 A3/A5（β=0 用 A6）产生。节点的 true payoff span Wν、law Sν/C₂ν 都须先有整段证书。这个逆拓扑递推不循环、不借未知真梯度回填常数，包含 outer inverse 曲率。

若实际 profile h(u)=(1+ρδ)u+λδ logcosh u，应从实际 h 的单调区间给 α、η；不能把 identity-h 参数直接移用。若 h、γ、β、δ 本身随 θ 变化，需新增它们的完整交叉项，本版不覆盖。

## B4. 训练分布与初态 law

固定非负训练权重 ρ_x、Σρ_x=1 时，本稿的训练目标是 J=Σρ_x Vroot(x)，及声明的独立 setup 层。这是 mean conditional NDU，不是对混合 input/output law 一次套风险算子；两者不可互换。

固定 ρ 时 G_J≤ΣρG_x、L_J≤ΣρL_x。若 ρ=ρθ 且 |ρ'/ρ|≤S₀、|ρ''/ρ|≤C₀，真实 root value 的跨度≤W_V，则额外需要

|J''|≤max L_x+2(max G_x)S₀+W_V C₀/2。

初态 encoder 的全部 θ 依赖已在 B2 中；ρθ 的变化是另一项，不得遗漏或重复计算。

## B5. critic 的真实非零误差与完整 encoder credit

在一个 actor 基点，child 的 e₀/e₁ 必须相对真实 V/V' 已认证。由它们形成 eY₀、eY₁。A7 给风险梯度误差

eRisk₁≤eY₁+(β Dhat+Q_p)eY₀+εprimitive₁；

风险值误差可用 eRisk₀≤eY₀+εprimitive₀。εprimitive 包含真实 law/JVP 实现、内层 VJP 区间和其他数值误差，不能因为 critic AD 存在而设为零。

对近似外层输入 Bhat 和导数 Bhat'，若 |B−Bhat|≤eB₀、|B'−Bhat'|≤eB₁，则

eValue≤α eB₀+εouter₀，
eCredit≤α eB₁+η eB₀ |Bhat'|+εouter₁。

如果训练 critic 输出与这份近似 backup 的残差为 δ₀、δ₁，再分别加 δ₀、δ₁；统计采样的 population backup 误差须另外加，不得把经验 residual 当总体 residual。STOP/terminal 的误差单独启动逆拓扑递推。

若 critic 使用分开的显式参数梯度 G 和 spatial 梯度 K，则完整初值梯度为 G+K J₀。用估计 Ghat、Khat、Jhat₀，且误差 eG,eK,eJ₀，可用

eFull≤eG+eK||Jhat₀||+(||Khat||+eK)eJ₀。

K 与 J₀ 必须覆盖整个 z₀；直接参数与初值路径的共享参数照常同时出现。B2 已经采用总导数时，不再把这条分解重复相加。

这些 e 是基点真实梯度误差，不作为整段 critic 误差；整段曲率来自真目标 B2–B3。有限同批无偏、adaptive 轮次与概率事件仍按既有资格合同处理：必须是同一个有效事件，或显式 union/conditional coverage，不能复用过期导数。

## B6. 不要求处处 Hessian 的实际写入改善

设实际写入后的参数差 Δ=θ₁−θ₀ 已由原/新机器字提升为精确实数；不能以计划步长替代实际 Δ。基点真实梯度落在 ghat_j±e_j 中。沿该同一实际曲线 J' 绝对连续，且 J''(t)≥hlo(t) 几乎处处，则

J(θ₁)−J(θ₀)
≥ghat·Δ−Σe_j|Δ_j|+∫₀¹(1−t)hlo(t)dt。       (B6)

证明为两次微积分积分；不要求 active simplex face 固定或经典 Hessian 在每一点存在。使用 A5/B3 的 |J''|≤MΔ 时，积分项为 −MΔ/2。MΔ 是该已缩放方向曲率，不自动等于 operator Hessian bound。

真实机器端点若与 real-lift 值相差 ε₀、ε₁，比较机器读数需再减 ε₀+ε₁。浮点程序本身不当作 C²。约束质量同样可分别应用 B6 并核真实阈值；共同可行性、预算和 STOP 条件还须保留。

已有 retained-policy 定理在需要最优值比较时再减合法旧策略 gap；实际 actor 改善本身不证明全局最优，也不授权把风险 q 换成部署策略。

## B7. 有号分段积分可替代一个全局绝对 sup

取 0=t₀<…<t_M=1。每段给同一真实曲线的已认证下界 J''≥h_k，则积分下界为

Σ_k w_k h_k，
w_k=(t_{k+1}−t_k)[1−(t_k+t_{k+1})/2]≥0，Σw_k=1/2。

正的 h_k 保留正贡献，后段大负曲率权重较小。若只有 |J''|≤L_k，则取 h_k=−L_k；它仍可能优于 −max L_k/2。仅有点处 jet，或段中心的有限差分，不满足此合同。

可实施的后续 certificate 算法是：冻结实际 Δ 和分段菜单；在每个参数 slab 上从同一完整 encoder 初值传播 state 的有向区间/仿射包围及 0/1/2 jets；保留 gain、mass/head 与 law 项的符号；覆盖所有真实可达分支；用完整 joint law 和 simplex 原语包围 J''，最后按上述精确权重合成。不能在 slab 中随意重置 body 状态，也不能用单点导数作为 interval radius。

simplex 交界可用几乎处处界 A5，或对所有可能活动面取严格联合包围；只有有证据的面才能排除。encoder/HCSN reset/first passage 若跨不光滑事件，须有独立事件导数/分支证书，否则该 slab 拒绝。

本包实现精确权重及 acceptance 算术，不伪造尚不存在的 native slab 证书。分段只有在实际包围收紧时才有改善，不能宣称增加段数自动解决反馈放大。

## B8. 已有实际量级与仍未闭合项

Root 已保存 SAVED_BOUND_REDUCTION.json：267505 B，SHA256 1e012a0714b348fb02f58aef539fb4c1372caf1fac378c016b785afc3f7e5df9；路径 /workspace/scratch/282018167c22/ndu_r372_bridge_review/。

Root 对该原件的报告为：signed trained_raw_0 的新中心化 NDU 界最大约 intended 1.14004380e20、frozen 7.30634711e19；old/new 逐 curve 中位比约 2.89e9/2.90e9。anchored signed 最大仍约 1.7–2.7e19；teacher 两 base 新最大约 0.64–0.66。本子任务未重跑 evaluator 或独立重算该投影。

数量级改善是真实已保存桥接工作的进展，巨大 body 界仍不足以直接宣布一个实际 S23 更新成功。本稿不以条件定理替代这个剩余障碍。

当前仍缺：实际完整 dynamic decoder/actor 图与对应全状态初值合同；真实 reachable-domain 的 neural/body/law 整段证书；真实 critic 的非零完整 credit 资格；机器端点桥；有用的已认证实际 Δ；自然全模态 joint quality/约束验证。现有 40/32 个有理原语与 784 条保存桥接不自动闭合这些项。
