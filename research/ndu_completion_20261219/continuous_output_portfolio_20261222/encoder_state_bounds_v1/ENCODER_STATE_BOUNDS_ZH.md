# Encoder 状态充分性与 entropic 聚合误差：有限 Bellman 到两分区策略的精确边界

状态：新数学证明与固定有理数核查源码。没有新 H、模型、AD、训练、LP、SMT、宿主执行或 ref 变更。既有 dynamic_information、有限穷举、conditional12、Q32 及 encoder8 源均保持原字节。核查是否实际运行由独立 RESULT/REPLAY 文件记录，不能从本文的定理推断真实 encoder 已充分。

## 1. 本次补哪一段

旧 dynamic_information 已证明固定有限联合核下的 \((\pi,\sigma)\) 信息状态；其独立有限实验比较全部 1024 个公开历史处方、两种 Bellman 及删信息对照。[D1–D2] 本次不再枚举它，也不另建 owner，而补三个连接：

1. 一个可见 encoder 加公开账本何时可替代完整公开历史；
2. 当聚合只有可证明的近似核时，给出有限时域值误差和策略损失上界；
3. 说明已验证 conditional12 属于一次根选择的受限策略类，不能代替前两项的证书。

项目 NDU 规范允许一般递归 driver，并明确固定推理 epoch、合法动作、不同物理资源、观察时间与独立终端评价。[S1] 本文的定量常数只针对同一 \(\eta>0\) 的根 entropic 特例；实际训练/目录用 \(\eta=5\)。不把它升级为一般 FBSDE 或共享神经参数的全局最优定理。[S2]

状态聚合和风险敏感信息状态已有原始理论。[L1–L2] 本文对本仓有限合同直接给证明；文献只作背景，不替实际模型证明核、可测性或费用。

## 2. 三种已经存在但不同的接口

| 对象 | 已核范围 | 不由此推出 |
|---|---|---|
| shared_encoder 与新完成绑定 [S3–S4] | 固定请求、generation、输入/feature digest；共享不可变 features；原 execute/validator 成功后才有 completion | feature 保留所有控制相关历史、真实 encoder/MAC 已测、全部反事实动作核已知 |
| dynamic_information 有限实验 [D1–D2] | 固定有限模型上，完整历史穷举与 \((\pi,\sigma,\xi)\) Bellman 相同；隐藏相关与错误 \(\phi\) 反例均保留 | 实际媒体/生成器已满足同一受控 Markov 条件 |
| conditional12 及 Q32 源 [C1–C4] | 原请求可见 \(x[64]\) 的两格，选择七个完整策略之一；同 P1078/C512、固定全部行的有限表问题 | 此 bit 是生成过程的动态状态，或表已含真实门控/内部量化/完成费用 |

新完成绑定的原注释明确说所选有限状态仍由 admitted policy 提供；它只把 observation/input 身份与原调用相接。它没有扫描 counterfactual kernel。[S4]

conditional12 的 bit 只限制“选哪一套完整策略”的权重。选中的策略仍收到完整原请求快照；这不等于只把一位信息交给整个 generator。[C2–C3] 根一次选择和后续反复使用同一个 encoder state 是两个问题。

## 3. 一个不丢隐藏前缀的有限 Bellman 起点

固定有限公开历史树 \(\mathcal H_t\)、非空有限合法菜单 \(A_t(h)\)、动作干预下的真实条件核 \(P_t(h'|h,a)\)、最大剩余事件数 \(T\)，以及单次 epoch。所有历史均按原公开揭示顺序形成，包括已选动作；隐藏真值不能改名为公开字段。STOP/forced/reset 保持原优先级并严格降低剩余 rank。

令 \(Z\) 为完整终端净支付，包含原定义的质量、效用费用与失败结果。所有物理成本仍另记；这里把费用计入 Z 不代表物理约束被软化。假设 \(Z\) 有共同有界范围。终端若仍有隐藏结算量，定义可由模型计算的
\[
G_T(h)= -\eta^{-1}\log E[e^{-\eta Z}\mid h].
\tag{1}
\]
这不是让 actor 读取未来标签；它是终端条件评价。也可把结算扩成无控制末节点。

对同一总 Z，条件 entropic CE 的 tower 给出
\[
V_T^*=G_T,\qquad
V_t^*(h)=\max_{a\in A_t(h)}
 \rho_{\eta,P_t(\cdot|h,a)}(V_{t+1}^*),
\quad
\rho_{\eta,p}(v)=-\eta^{-1}\log\sum p\,e^{-\eta v}.
\tag{2}
\]
证明：先变换 \(M=e^{-\eta V}\)。固定策略的 M 是同一个正终端变量的条件期望；有限 rank 后退时，各公开分支的 continuation 可拼接，故最小 M 等于 \(\min_a\sum P M'\)。再取负对数。有限菜单按最小索引破平局即可得到公开可实施选择。若原策略类是共享固定权重或根目录承诺，不允许这种逐支拼接，式 (2) 只描述更大的允许类，不能冒称原受限类的值。

根期望预算或跨 context 同 μ 约束若尚未通过分支承诺等方式建立可拼接控制类，也不能直接使用这个逐节点最优式。

式 (2) 将全部原支付放在终端，因而不偷偷删去隐藏累计收益。若改用局部 \(r_t+\) continuation，须先证明该支付分解与同一根 Z 相容；过去累计 r 公开时可用现金平移。隐藏时仍要旧稿的 \(\sigma(x)=E[D1_X\mid h]\)，\(D=e^{-\eta A_{\rm past}}\)，或者等价的完整终端条件评价。[D1]

## 4. 精确 encoder 充分性定理

令 \(z_t=\mathcal E_t(h)\) 是只读合法公开历史的编码，并显式携带必要账本。对每个相同 z 的全部可达 h，要求：

- 相同 epoch、剩余 rank、终止/forced 优先级和合法菜单；动作身份相同；
- 终端 \(G_T(h)=\bar G_T(z)\)；
- 对每个合法干预 a，推前核
  \(P_t(\mathcal E_{t+1}^{-1}(z')\mid h,a)=\bar P_t(z'|z,a)\) 不依赖该类中的 h。

则存在只读 z 的最优策略，其根值等于全部合法公开历史策略的值。证明从终端开始，若 \(V_{t+1}^*=\bar V_{t+1}^*\circ\mathcal E_{t+1}\)，式 (2) 的各动作值只取决于 z；有限最大值和选择也只取决于 z。归纳完成。这是足够条件，不声称必要或最小。

若要同时保存物理期望费用、逐路径预算、输出承诺、缓存及时间语义，账本与核还必须保存相应物理联合转移；只保留一个终端效用标量不够。用更细的
\(\mathcal L(r,c,\Delta t,\mathrm{failure},\mathcal E_{t+1}(h')\mid h,a)\)
逐类等式可保证该接口，但仍必须核合法菜单和支持上的余额/完成条件。风险中性文献中相等的期望 reward 不能直接代替 entropic 下的完整 reward 联合律。[L1]

重建 \((s,\pi,\sigma,\mathrm{ledger},\mathrm{epoch})\) 是旧有限核下的一个具体充分实现。[D1] 仅 feature 长度、两个端点预测相等、当前最优动作相同、某个行为策略上的下一步拟合，均不满足上述全动作量词。

**行为覆盖反例。** 两个公开历史各半，encoder 都输出同一 z。动作 A 的收益均为 0；动作 B 在两历史分别给 \(+1,-1\)。只观察 A 时完全不能区分。完整历史选第一支 B、第二支 A，根 moment 为 \((1+e^{-\eta})/2<1\)；只用 z 的最优常数动作是 A，moment 为 1。允许常数随机化也不能改善，因为根 moment 是两常数动作 moment 的线性组合。行为数据上的零误差没有认证 B 的核。

## 5. Entropic 的精确 TV 模量

采用 \(TV(p,q)=\sup_A|p(A)-q(A)|=\frac12\|p-q\|_1\)。p、q 定义在同一有限原子空间，允许个别原子概率为零；v 在其共同定义域上有跨度至多 S。对 \(0\le\delta\le1\)、\(TV(p,q)\le\delta\)：
\[
|\rho_{\eta,p}(v)-\rho_{\eta,q}(v)|
\le \Psi_\eta(S,\delta)
:=\frac{\log(1+\delta(e^{\eta S}-1))}{\eta}.
\tag{3}
\]

**证明。** 令 \(f=e^{-\eta v}\)，则 \(0<m\le f\le M\)，\(M/m\le e^{\eta S}\)。有
\(|p f-q f|\le\delta(M-m)\)：把 \(f-m\) 除以 \(M-m\) 后在 [0,1]，用 TV 的定义；S=0 单独给零。若 \(p f\ge q f\)，则
\[
1\le \frac{p f}{q f}
=1+\frac{p f-q f}{q f}
\le1+\delta(M/m-1).
\]
取对数，再交换 p、q，得 (3)。

这是对值跨度的界，不要求 v 非负，不需要 Torch/libm 正确舍入。若 f 取 m、M，p 全在 m、q 将 δ 质量移到 M，则等号成立。要求两原子都有严格正概率时，界仍成立；这组等号构型在该更窄域中只能作极限，不能伪称严格正支持内处处取到。

边界为 \(\Psi_\eta(S,0)=\Psi_\eta(0,\delta)=0\)，\(\Psi_\eta(S,1)=S\)。由指数/对数在零处展开或求导，
\[
\lim_{\eta\downarrow0}\Psi_\eta(S,\delta)=\delta S.
\tag{4}
\]
该极限固定 S、δ；若 S 随 η 无界变化，不能照用。大 \(\eta S\) 时不能把有限 η 的界直接写成 \(\delta S\)。

另有现金平移、单调性和
\[
|\rho_{\eta,p}(v)-\rho_{\eta,p}(w)|\le\|v-w\|_\infty.
\tag{5}
\]
因为 \(w-\epsilon\le v\le w+\epsilon\)，对 e 的次序、期望和负对数依次应用即可。式 (3) 与 (5) 是后面全部定量传播的依据。

## 6. 有限时域误差与实际可用策略

保留第 3 节的有限受控树和相同合法菜单。选一个冻结抽象模型 \(\bar P,\bar G\)，要求每个合法 h,a（不是仅当前数据所见者）满足：
\[
|G_T(h)-\bar G_T(\mathcal E_T(h))|\le\epsilon_T,\qquad
TV(P_t\circ \mathcal E_{t+1}^{-1},\bar P_t)\le\delta_t.
\tag{6}
\]
设所有随后比较的抽象策略 continuation 的跨度有共同已证上界 \(S_{t+1}\)；精确最优回拉只需最优 continuation 的界，后文带 \(\tau\) 的情形还要覆盖所用近似策略。纯终端表示取 \(e_t=\Psi_\eta(S_{t+1},\delta_t)\)。定义
\[
E_T=\epsilon_T,\qquad E_t=e_t+E_{t+1}.
\tag{7}
\]
则
\[
|V_t^*(h)-\bar V_t^*(\mathcal E_t(h))|\le E_t,\qquad
0\le V_t^*(h)-V_t^{\widehat\gamma}(h)\le 2E_t,
\tag{8}
\]
其中 \(\widehat\gamma\) 是抽象最优策略在真实历史上的回拉，\(\mathcal E_t\) 是编码映射，\(E_t\) 是标量误差上界。

**证明。** 真实与抽象各动作值的差分先用 (5) 扣除后续值误差 \(E_{t+1}\)，再对同一个抽象 continuation 用 (3)。最大值的差不超过逐动作差上界，得到第一式。固定回拉策略时同样归纳，其抽象策略值正是 \(\bar V^*\)，故真实回拉值离该值也至多 \(E_t\)。两次三角不等式给 \(2E_t\)，非负性来自其属于真实合法策略类。若只有抽象根策略缺口 \(\tau\)，对应结论为 \(2E_0+\tau\)，不能把未完成优化默认为 \(\tau=0\)。

式 (6)–(8) 的标量误差界由事前证明的输入计算，不用当前观测反向挑选。对给定初始信息使用条件值。若初始信息随机且同一误差上界逐初态成立，在同一物理根分布上由 (5) 保持根界；不能平均条件 CE 来代替根 CE。

有界终端纯表示中可用 \(\sup\bar G-\inf\bar G\) 同时上界所有 \(S_t\)，无需假造局部模型常数。若实际这些跨度或 δ 不可证，应返回 unknown；把极粗界代入得到没有用的上界，也不等于学得的 encoder 已通过。

## 7. 即时 reward、物理成本与联合核

若已经证明原支付允许局部递推
\[
T_h^a v=\rho_{\eta,P_h^a}\!\left(r(h,a,\omega)+v(\mathcal E_{t+1}(h'))\right),
\tag{9}
\]
可在式 (7) 加入相应单步误差。最简单的充分条件是 \(\bar r(z,a)\) 为已知常数，所有物理结果上
\(|r(h,a,\omega)-\bar r(z,a)|\le\epsilon_t^r\)，且下一 z 核的 TV ≤δ。此时
\(e_t=\epsilon_t^r+\Psi_\eta(S_{t+1},\delta_t)\)。

更一般地用共同完整事件原子 \(\omega\)，比较真实/抽象的 **joint** kernel，并逐原子有 reward 误差 ≤ε。若 \(\bar r(\omega)+\bar V_{t+1}(\bar z')\) 的跨度 ≤\(L_t\)，则
\[
e_t=\epsilon_t^r+\Psi_\eta(L_t,\delta_t).
\tag{10}
\]
不同 reward/next state 边际各自接近不保证 (10)。例如两者各取 0 与 \(\log2/\eta\) 各半；完全同向时总支付 moment 为 5/8，完全反向时为 1/2。边际差为零，CE 仍差 \(\log(5/4)/\eta\)。共享 prefix 与停止/reset 必须保留这类相关性。

对已注册线性效用费用 \(r=q-\sum_j b_jc_j\)，固定价格 b 时，逐原子质量/物理成本误差给
\(\epsilon_t^r\le\epsilon_t^q+\sum_j|b_j|\epsilon_{t,j}^c\)。这只改变效用误差，物理资源门仍独立。初始化 encoder、门控、调度、重用前缀、decoder、失败/Emit 都按实际边界计一次；不能从“共享一个 Arc”推导费用为零。新增费用若进入 r，还改变指数 moment，不是只改 MAC 表尾列。[S1–S4]

若使用旧 \(M+\lambda C\) 而不是 CE 净支付目标，物理即时项仍为 \(\lambda^\top\pi c\)，不可换成 \(\lambda^\top\sigma c\)。归一化后的 \(\xi=\lambda/d\) 与 \(\xi'=\xi\ell/r_o\) 沿 [D1]，不能把该混合目标直接套 (9) 或把 λ 当作同一 CE 价格。

## 8. 隐藏 D 的误差不能只看普通 posterior

旧精确反例中 \(\pi=(1/2,1/2)\) 和 \(d=5/8\) 完全相同，但两个 \(\sigma\) 为 \((1/2,1/8)\) 与交换。归一化风险后验的 TV 是 3/5；完整历史 moment 3/8，擦除后 15/32。[D1] 因此仅 \(\pi\) 的 TV=0 不能给本问题的零效用误差。

一个可用但有条件的桥是：若同一个原子变量 u 的两分布 P、Q 满足 TV≤δ，且同一个权重 \(w(u)\in[m,M]\)、m>0，则令 \(P^w=wP/Pw\)，有
\[
TV(P^w,Q^w)\le\min(1,(M/m)\delta).
\tag{11}
\]
对任意事件 A，取 \(t=Q^w(A)\)。函数 \(w(1_A-t)\) 的跨度至多 M，且 Q 对其期望为零，所以
\(|P^w(A)-Q^w(A)|=|(P-Q)[w(1_A-t)]|/(Pw)\le M\delta/m\)。
同时
\[
|\log Pw-\log Qw|
\le\log(1+\delta(M/m-1)).
\tag{12}
\]
第二式是第 5 节同一证明。用 \(u=(X,D)\)、w=D 时得到风险 posterior 与前缀尺度的误差候选；这要求 **联合** (X,D) 误差和正上下界，不能以 X 边际替代。

这也没有自动给每个观察后的误差。两个联合模型仅在概率 \(1/1000\) 的观察支上把隐藏 X=0 换成 X=1，其 joint TV=1/1000，该观察条件下 posterior TV 却为 1。要得到式 (6) 的逐历史 δ，须有相应条件核证据，或另用正观察概率下界证明过滤误差传播；不能从有限行为样本的平均拟合误差跳到统一 δ。

在纯 moment 情形，旧风险分支质量 \(r_o\) 的和可大于 1。若需要用 (3)，应先按其总质量归一，并把该质量的 \(-\log/\eta\) 项保留；不得直接把 \(r_o\) 当物理概率。物理费用和合法菜单仍使用 \(\pi\)，不是该风险分布。

## 9. 值近似不能放宽硬预算

式 (8) 是合法策略类内部的值界，先决是同一菜单及合法回拉。小 TV 本身不能保证逐路径资源安全：原模型成本恒 0；新模型以 \(1/1024\) 概率消耗 2，其余为 0，路径帽 1。TV 仅 1/1024，物理期望成本为 1/512<1，仍有正概率越界。没有“忽略小概率”的精确 hard 结论。

因此合法路径证书须保留真实余额、支持上的费用上界、必要完成保留量与时间/终止优先级；若隐藏余额影响菜单，须纳入隐藏状态并对全部可能状态合法。状态商不能通过删掉稀有支使菜单变宽。

期望预算是另一命题。对一个固定回拉策略，若即时 **物理期望** 费用误差 ≤εc，物理后继核 TV≤δ，抽象未来物理总费用跨度 ≤C，则后退误差满足
\[
B_T=\epsilon_T^c,\qquad
B_t=\epsilon_t^c+\delta_t C_{t+1}+B_{t+1}.
\tag{13}
\]
这是线性期望与 TV 界，不使用指数倾斜。只有抽象期望预算还留出 \(B_0\) 的真实余量，才推出对应根期望可行；不推出逐路径可行。该结论对固定政策成立，不能把未知费用界填零。

## 10. Conditional12 的连接：受限一次选择，不是动态充分性

令 \(b(x)\in\{0,1\}\) 是原请求的公开 visibility bit，a 是七个固定完整策略。实际保存表使用
\[
F(w)=\frac1{1078}\sum_x\sum_a w_{b(x),a}M_{x,a},
\quad w_{r,a}\ge0,\quad\sum_a w_{r,a}=1.
\tag{14}
\]
C512 每一指标 j、每个顶点 k 的同 μ 约束为
\[
\frac{511\sum_{i=1}^{512}\Delta_{j,i}(w)+512\Delta_{j,k}(w)}{512^2}\le0.
\tag{15}
\]
原 normalized MAC 与 raw MAC 门分别保留，baseline 不更换。[C1–C2] 这是固定表上的线性问题；消去两组 baseline 坐标后是 12 维。它不需要同一 bit 内所有 x 的条件输出律相同，因为每一个 x 的原列系数都参与了式 (14)–(15)，并没有把整格替换成某个代表 x。

完整表语义要成立，必须使用原信息时序、同输入、同 baseline、每列完整 policy law 与已声明的选择/执行费用。当前表证书与 Q32 源没有补齐真实门控成本或内部执行律，因此只按其原范围引用。[C3–C4]

一次根分区 \(r\mapsto a\) 的随机选择也可看作全部确定映射的凸包：给定各格权重 w，取 \(\alpha_b=\prod_r w_{r,b(r)}\)，则 \(\sum_b\alpha_b=1\)，各格边际恰为 w。常数目录只含相同动作跨格的对角映射。这个有限凸包恒等式不允许后续每一步分别重新选择完整列；那会成为不同的策略类和费用协议。

若同一粗 encoder 被多次使用，动作影响后续占用率，则约束同状态共用行动概率会引入 \(y_{h,a}d_g=y_{g,a}d_h\) 一类乘积关系。完整 history-flow 的线性松弛不能据此宣称共享 coarse gate 或神经网络最优。旧根 \(W_\epsilon\) 也不是每步可独立重选的矩形不确定集合；本文不为它换成逐节点 adversary。

## 11. 从现有代码到可检验证书的最小缺件

无需新 owner。沿现有固定核与保存事件格式，对一个预先指定有限子类提供：

1. 原公开历史到 encoder/账本的映射；时间、rank、合法菜单、epoch 和输出/预算责任不能隐藏。
2. 对同类历史的全部合法动作列出完整 joint kernel 或认证区间；未覆盖动作明确 unknown。
3. 分别检查 terminal 总支付/费用、推前核以及支持上的硬资源条件；若不相等，提供统一 ε、δ、跨度及来源。
4. 用上述定理报告抽象值、合法回拉政策值界和 \(2E+\tau\)，同时保留核未知、表示类缺口、舍入/数值误差与额外执行费用。

若实际值求解只有区间，须把经证明的统一算子误差加进 \(e_t\)，不能以机器输出替换精确 \(\rho\)。特征的 Q24 距离或某些坐标相等，本身不给 kernel TV；需要另证从该特征到完整受控联合律的定量联系。换模型、encoder、任务评分、观察或调度 epoch 后必须重新证明或提供有效迁移。

停止/reset 只有在原事件优先级、明确终值与有限 rank 下进入本归纳。连续 HJB、首达核、无限重置的存在性，以及真实多模态联合律仍分别开放。一般递归 NDU 只有在自身适定/比较/拼接与单步 Lipschitz 常数 \(L_t\) 另获证明后，才能写 \(E_t\le e_t+L_tE_{t+1}\)；本稿的 \(L_t=1\) 与 \(\Psi_\eta\) 不适用于任意 driver。旧非同 \(\phi\) 反例保留，不能把一个 tilted moment 宣称通用。

## 12. 本次有限检查与来源

新十二例只验证预定有理数比值、边界、两项旧反例的独立小代数、相关性/稀有支/路径预算反例与有限误差乘积。没有求 exp/log；当写 \(e^{\eta S}=4\) 等时，核算的是等价精确 moment 比值。原十手算、1024 策略穷举、conditional12 与 Q32 资格均未重跑。算术前缀逐字复用旧十手算，仅函数名改变；固定帽、结果与首错另存。

[D1] DYNAMIC_INFORMATION_STATE_ZH.md，normal ref 40c982d3a63e7c0fac9ab334931efd145ffbc8ce，blob d7277f5c3f29d733da9b6dc81162e1f9e1ba47a0。
[D2] dynamic_information_finite_v1/EXPERIMENT_REPORT_ZH.md，normal ref d446ff58e2e3ad04997b7deb83fa400a92ad41ff，blob f412d9e3a0683fdc28a58af1c340d39e469beaed；旧实际结果与 POLICY_TABLES 仅作已经发表的范围，不重求值。
[S1] docs/learning/NDU_FBSDE_SPEC.md，blob d7ecc62df03eb1cf9456787b5cc7d916c414b258。
[S2] CONTINUOUS_MODEL_ZH.md，blob b28060c30ad86fa71e508533844dfa37d9752be8。
[S3] codex-rs/hepta-neuron/src/shared_encoder.rs，blob de693d7e60bbee25ce132f63c6c93d643e65f5a7。
[S4] model_worker_encoder_completion.rs，固定生产 commit 827cd3a77d3be909db1d25acd3a10969b98ecbbd；具体 blob、SHA、只读范围在 SOURCE_BINDINGS.json。
[C1] visibility12_builder.js，blob 6d60dfb36b4b05f377b11ed35301cba23e3fd99d。
[C2] visibility12_packet.js，blob ee9f3fe405c922c314e4f13b0fdc274995b80575。
[C3] 原 conditional12 实际 RESULT，normal ref d3099e89bafb2556159be05a16d3f5c0d82f97e7，blob 8adf1acb20b44f3489c851974d643c7820c24d8d；本次读完整字节并核身份，只读状态/范围投影，不重放 certificate 或 67KB 数值表。
[C4] Q32 PROOF_AND_SCOPE_ZH.md，blob 4ed1c513329985586a074bd7a237360ba87b6cde；它冻结时仍 source-only，不用新后继实际状态改写原文。
[L1] L. Li, T. J. Walsh, M. L. Littman, Towards a Unified Theory of State Abstraction for MDPs (2006)，§3.3 Definition 3 的全动作 model-irrelevance；作者版 https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/camera-ready-9.pdf 。其风险中性 reward 条件不自动适用本文的 entropic joint kernel。
[L2] N. Bäuerle, U. Rieder, Partially Observable Risk-Sensitive Markov Decision Processes，作者预印本 v3 §4.4、(4.2)、Remark 4.3，https://arxiv.org/pdf/1504.03530 。只借信息状态背景，本文有限误差证明独立给出。
