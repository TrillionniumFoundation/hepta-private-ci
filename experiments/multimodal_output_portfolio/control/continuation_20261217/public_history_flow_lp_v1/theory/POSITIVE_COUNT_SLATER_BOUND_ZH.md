# 严格可行质量余量下的正计数组合近似界

本页接续已发布概率流推导4ef0d8b8fd43e93c0803b8e4fe1d1bb6729f2717，补足“收紧质量下限会损失多少”的一个有条件上界。当前可执行接口仍固定count/16；本页没有改变旧实验、九个解析例或生产格式。

## 1. 同一固定生成问题

固定生成器、encoder、完整公开历史、chance law、终端净收益与费用。公开历史含自身动作，动作随机源满足原条件独立性；终态及失败叶均保留。收益跨度≤W，η>0：
\[
P(\pi)=E_\pi e^{-\eta(R-R_{\min})}\in[e^{-\eta W},1],\qquad
J(\pi)=R_{\min}-\eta^{-1}\log P(\pi).
\]
质量约束为同一law下 \(E_\pi Q_m\ge\kappa_m\)，已知每轴值域宽度 \(w_m=\sup Q_m-\inf Q_m\le1\)。固定初态或population必须沿用同一floor_scope。

假设已有实际可行连续流 \(x^s\)，且
\[
E_sQ_m\ge\kappa_m+s_m,\quad s_m>0\quad\text{对所有 }w_m>0.
\]
若w_m=0，先核其恒定质量达到κ；该轴无需正余量。这个严格可行流须有证据，不能凭Slater名称假设存在。

## 2. 正概率菜单与路径舍入

每个历史有K个合法动作，K≤D，连续菜单p_i≥1/D，最终正整数count总和D。原Hamilton证明把16换为D：
\[
\delta_{K,D}={\lfloor K^2/4\rfloor\over KD},\qquad
\operatorname{TV}(p,\operatorname{round}_D p)\le\delta_{K,D}.
\]
以每步所有匹配history的统一δ_t，最多H步（STOP吸收补齐）时
\[
\tau_D=1-\prod_{t=0}^{H-1}(1-\delta_t)
\]
控制完整联合路径law的TV。因此质量轴m损失≤w_mτ_D，partition变化≤(1−e^{-ηW})τ_D。不要求逐步误差独立，也不对已生成模态单独归一。

## 3. 可行流混合给出收紧损失界

设 \(x^*\) 是当前连续菜单、原κ的最优可行流，并令
\[
a=\tau_D\max_{m:w_m>0}w_m/s_m\le1
\]
（空集合取a=0）。取 \(x^a=(1-a)x^*+a x^s\)。

**命题。** 从x^a反构完整公共history行为策略并做上述正计数舍入，整数策略π_D满足原四质量约束，且
\[
0\le J_{\rm cont}^*(\kappa)-J(\pi_D)
\le\eta^{-1}\log[1+(a+\tau_D)(e^{\eta W}-1)]. \tag{1}
\]
它不声称π_D是最优整数策略。

证明：流等式、非负性及u_ha≥x_h/D均线性，故混合流合法并能反构行为核。质量至少κ_m+a s_m≥κ_m+w_mτ_D，舍入后仍达到κ_m；恒定质量轴没有舍入损失。
终端partition对同一流线性，所以
\[
P(x^a)-P(x^*)=a[P(x^s)-P(x^*)]\le a(1-e^{-\eta W}).
\]
加上舍入的最多τ_D倍跨度，得P(π_D)≤P(x^*)+(a+τ_D)(1−e^{-ηW})。用P(x^*)≥e^{-ηW}取比、log得(1)。整数策略是该连续可行类的一员，故左端非负。直接从混合occupancy反构p=u/x，无需向神经策略提供一个未观察全局coin。□

若只有原κ下可行流x，且独立核验 \(P(x)-P^*_{\rm cont}\le\varepsilon_P\)，则同一构造给
\[
J_{\rm cont}^*-J(\pi_D)
\le\eta^{-1}\log[1+e^{\eta W}(1-a)\varepsilon_P
 +(a+\tau_D)(e^{\eta W}-1)]. \tag{2}
\]
ε_P的单位为partition，不是CE；solver success不能替代有向原/对偶界。实际整数策略仍按原forest核质量和partition，实际L/U界可比统一最坏界紧得多。

## 4. 分母选择与允许零概率的目标类

若活动轴w_m≤1、s_m≥s>0，可取a=τ_D/s。当W>0时，希望(1)≤ε的一个充分条件是
\[
\tau_D\le\min\{s,\;(e^{\eta\varepsilon}-1)/[(1+1/s)(e^{\eta W}-1)]\}.
\]
若W=0，所有可行策略的NDU相同，无需上述含e^{ηW}−1分母的条件；只需满足质量可行性条件，例如保留τ_D≤s。每步K≤K_max时，τ_D≤H C_K/D，其中C_K=floor(K_max²/4)/K_max，故可据此选择充分大的整数D。
例K_max=5、H=2：D=16的统一τ界231/1600，D=256为3831/409600。这是误差界，不是实验质量成绩；余量不足只表示此界不给保证，不能据此判不可行。

若目标连续类允许零概率，可先逐history令
\[
\widetilde p_i=D^{-1}+(1-K/D)p_i,
\]
再Hamilton舍入。第一步TV≤(K−1)/D，故单步总界为
\[
\delta^{(0)}_{K,D}=(K-1)/D+\lfloor K^2/4\rfloor/(KD).
\]
用min(1,δ^(0))构造路径τ，先在允许零概率的同一流域按该τ混合x*与x^s，再对混合流反构的p做正概率平滑和Hamilton舍入，得到(1)。零流history可补任意合法行为核；实际正流history的latent posterior和固定chance核K不变，行为核本身则被平滑改变。此扩展要求对应的零下限连续流问题，不能把当前count/16最优值当成该问题最优值。

## 5. 当前实现边界

固定有限生成问题、明确严格质量余量且求解误差受控时，正计数portfolio获得随D增长而收敛的可行性与NDU缺口界。流变量数不随D按菜单组合数增长；这不是具体solver时间、内存或稳定性证明。
当前格式仍为D=16；更大D需要明确的新格式、整数范围、溢出与部署验证。本页未扩大现有作业资源。

严格可行生成能力是实质前提：若某轴在完整合法支持上恒0而κ_m>0，则不存在x^s或任何可行portfolio，调度不能创造缺失decoder能力。这个结论须有完整合法支持证据，不能由有限样本均值或部分prefix探针单独推出。

混合流及count表可能超出共享NN actor的表示类，蒸馏与部署误差仍须计算；一般y/z依赖NDU、输入provenance、质量泛化与外层权重最优性不由本命题自动获得。
