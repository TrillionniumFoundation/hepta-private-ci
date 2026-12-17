# 自然 caption→image-feature 的 FINISH 策略训练合同

本补遗把固定生成环境上的停止策略接到可检验的外部质量目标。它给出数学与接口合同，没有采集自然数据、更新模型参数或执行新科学试验。当前 FINISH 模块只计算 supplied worlds 上的条件动作期望；自然 MUNI adapter、可见 features、资产与数据 split 仍需独立准入。与本文件配套的前瞻协议以 Git blob 346d936301804ac93115fb7c56d07f1e48c316ab 为准。

## 1. 固定环境、可见信息与实际完成

固定 caption encoder、MUNI text posterior、flow、normalization、外部 scorer、风险和费用；仅训练停止控制器参数 \(\theta\)。令 \(x\) 为 caption，\(\omega\) 为该 caption 下的完整环境世界，包括预声明 posterior/flow base noise，以及只供外部评分的配对目标。生成器和控制器不能读取目标。

在固定网格 \(0=u_0<\cdots<u_S=1\) 上，唯一 CONTINUE 前缀为

\[
z_{k+1}=z_k+(u_{k+1}-u_k)v(z_k,u_k,c_x),\qquad
y_k=z_k+(1-u_k)v(z_k,u_k,c_x).
\tag{1}
\]

\(y_k\) 是实际支付 field 后完成剩余区间的 FINISH 输出；\(z_k\) 本身不是完整输出。式(1)采用已声明的 noise_scale=1、v prediction、CFG=4、rescale=0、Euler 语义。CFG field 包含 conditional/unconditional 两次 backbone forward。所有输出变换仍须实际执行。

下一小步已到 \(u=1\) 时，CONTINUE 与 FINISH 相同，强制完成且不调用 policy；预算 guard 也不产生虚构 action factor。已到 \(u=1\) 的调用由 adapter 单独终点 guard 处理，不能重复 field。费用账本先扣 init，并 reserve terminal field 与输出变换；每次真实 decision 支付 policy，CONTINUE 另付 field，FINISH 将 reserve 消费一次。

自然 features \(\phi_k(x,\omega)\) 只能使用当时已付费取得的 caption 条件、当前 prefix、时间与预算。它们在本层对 \(\theta\) 固定。离线收齐所有 \(y_k\) 或质量 \(Q_k\) 供 loss，并不让这些未来信息成为 policy 输入。若希望把当前 field 加入 features，就必须在 decision 前真实付费并重新冻结调用账本，不能套现有先决策后 field 的成本。

同一次已计算 \(v(z_k,u_k,c_x)\) 可代数构造 CONTINUE 与 FINISH，但只有实际 cache/counter 验证过的 adapter 才能记共用。离线 full-prefix bank 采集、外部评分和训练反向的成本，与在线只执行一条路径的成本分别报告。1/7/25 个完整固定 Euler plans 的网格不同，不能从一个 25-step prefix 冒取所有对照。

## 2. 外部回报与动作概率

外部 scorer 在训练中固定。一个候选 primary 是反标准化 feature 与配对 CLIP image feature 的
\(Q=(1+\cos)/2\in[0,1]\)；它衡量 paired feature fidelity，不是像素生成质量。零范数、非 finite、失败输出及费用必须有预声明规则。norm guard 或其他复合目标只能在独立选择/冻结后成为新的 objective，不可事后改 primary。

以 \(K\) 表示真实可决策位置数，末位 \(K\) 为 forced FINISH。终端回报

\[
R_k(x,\omega)=Q_k(x,\omega)-C_k,\qquad R_k\in[L,U]
\tag{2}
\]

计入该路径所有 init、policy、field、output 费用。\(C_k\) 是固定价格下的效用费用；整数 work units、NFE、实测时间/能耗另记，不能互称实际 FLOPs。自然研究的价格与范围尚未冻结。现工程模块的 \(Q\in[0,1]\)、费用至多 1、\(R\in[-1,1]\) 只属于其已声明 profile。

令 \(h_{\theta,k}\) 为 FINISH 概率，

\[
s_0=1,\quad s_{k+1}=s_k(1-h_k),\quad
p_k=s_kh_k\ (k<K),\quad p_K=s_K.
\tag{3}
\]

则 \(p_k\ge0,\ \sum_{k=0}^Kp_k=1\)。forced 末位没有 \(h_K\)。完整 terminal-\(k\) score 是此前所有 CONTINUE 的 log probability 加本次 voluntary FINISH 的 log probability；forced 末位只有此前 CONTINUE。随机终止时刻不另加一份 score。

固定 center \(c\) 与 \(\eta\ge0\)，定义

\[
u_\eta(r-c)=
\begin{cases}
-\operatorname{expm1}[-\eta(r-c)]/\eta,&\eta>0,\\
r-c,&\eta=0.
\end{cases}
\tag{4}
\]

当前实现只接 neutral 和 eta3、center=0；一般 \(\eta\) 不是该工程验收范围。极小正 \(\eta\) 使用既有显式误差预算，不能由 F64 下溢暗改为风险中性。

## 3. 可直接训练的条件动作期望与梯度

对完整 fixed world 取动作条件期望：

\[
F_\theta(x,\omega)=\sum_{k=0}^Kp_{\theta,k}\,u_\eta(R_k-c).
\tag{5}
\]

这里完整 world 只用于分析/离线 loss；部署决策仍只看合法 \(\phi_k\)。world 必须与 action 随机流独立，或由同一声明联合模型给出该条件动作 law。若还存在 dropout 等 policy 随机性，必须明确关闭或纳入 world/条件分布，不能遗漏。

设 \(b_k=u_\eta(R_k-c)\)，反向计算

\[
W_K=b_K,\qquad W_k=h_kb_k+(1-h_k)W_{k+1}.
\]

直接求导得到

\[
\frac{\partial F}{\partial h_j}=s_j(b_j-W_{j+1}),\qquad
\nabla_\theta F=\sum_{j<K}s_jh_j(1-h_j)
(b_j-W_{j+1})\nabla_\theta(\ell_{F,j}-\ell_{C,j}).
\tag{6}
\]

证明由 \(F=W_0\) 展开：前 \(j\) 个 CONTINUE 将当前导数乘 \(s_j\)，当前混合的导数为 \(b_j-W_{j+1}\)，softmax 的两 logit 导数互为相反数。对每个 terminal 完整 score 求和同样得到
\(\nabla F=\sum_kp_k b_k\nabla\log p_k\)；两式是同一个导数的两种计算，不能相加两遍。

式(6)就是 finish_hazard 的直接 policy-only 训练接口。decoder/scorer 不需可微，但 \(R,\phi\) 必须对本层 \(\theta\) 固定。不能把 Hepta reset score 加到没有 reset law 的 MUNI ODE 上，也不能把 detached loss 当作联合 encoder/flow 的梯度。

若 \(K=0\)，\(F=b_0\)，梯度结构为零；这不是训练失败。若 \(b_j\le W_{j+1}\)，提高当前 FINISH 概率不提高该 world 条件目标，反之亦然；总体共享策略须对合法 features 所诱导的条件世界平均，不可读取每个 world 的最优 \(k\) 作为部署 oracle。

为交换 \(\nabla\) 与世界期望，需要可微性和可积支配。例如固定有限 \(K\)、有界 \(b_k\)、当前 \(A\tanh(W\phi+b)\) 控制器、\(E\sum_k(1+\|\phi_k\|)<\infty\) 已给一阶导数的可积包络。梯度二阶矩另需相应二阶 feature 矩。仅有 bounded logits 不证明任意深网络完整 Jacobian 有界。

## 4. 两种训练目标必须分别实现

### 4.1 联合根 CE：现模块可直接估计的目标

将 prompt 也作为根分布的一部分，使用全局固定 \(c,\eta,L,U\)：

\[
J_\eta(\theta)=E_{x,\omega}F_\theta(x,\omega),\quad
Z_c=E_{x,\omega,k}e^{-\eta(R_k-c)}=1-\eta J_\eta.
\]

对 \(\eta>0\)，真实联合根 \(\mathrm{CE}=c-\eta^{-1}\log Z_c\)，故

\[
\nabla J_\eta=Z_c\nabla\mathrm{CE},\qquad Z_c>0.
\tag{7}
\]

它们在同一可行策略类中的总体排序和 argmax 相同；梯度尺度不同。每次在当前 \(\theta\) 冻结后抽新 IID 完整 worlds，平均式(5)/(6)是该 \(J_\eta\) 值/梯度的无偏估计。固定 bank 上重复更新是在优化明确的经验目标；不能把适应同一 bank 后的梯度称为新鲜总体无偏。

若 center 改成 prompt-dependent \(c_x\)，平均 \(J\) 的指数权重会被乘 \(e^{\eta c_x}\)，一般改变联合根目标。相同 backbone 不意味着这种改动无害。

### 4.2 平均 prompt 条件 CE：需要每个 prompt 的归一化

若真正目标为
\(\mathcal C(\theta)=E_x[\mathrm{CE}_\eta(R\mid x)]\)，令

\[
H_\theta(x,\omega)=\sum_kp_{\theta,k}e^{-\eta(R_k-c)},\quad
Z_x=E_\omega H_\theta(x,\omega),\quad G_x=E_\omega\nabla_\theta H_\theta(x,\omega).
\]

则

\[
\nabla\mathcal C=-\eta^{-1}E_x[G_x/Z_x],\qquad
\nabla E_xJ_\eta(x)=E_x[Z_x\nabla\mathrm{CE}_\eta(R\mid x)].
\tag{8}
\]

不能把随 prompt 变化的 \(Z_x\) 提到期望外。共享参数使不同 prompt 的改进相互耦合；既有两 prompt 反例已经证明最优排序可反转。

有限 \(M\) 的 \(-\log \bar H_M/\eta\) 是一个可明示的 plug-in 经验目标，但不是无偏真实 CE。由 Jensen，
\(E[-\log\bar H_M/\eta]\ge-\log Z_x/\eta\)；梯度 \(-\bar G_M/(\eta\bar H_M)\) 一般也有有限样本偏差。独立估计分子和分母并不能消掉倒数的偏差。先对每个 world 取 \(-\log H\) 再平均更换了目标，哪怕动作已经精确枚举。

若 \(a\le H\le b\)、\(a>0\)，固定 \(\theta,x\) 下同时有
\(|\bar H-Z_x|\le\epsilon_Z,\ \|\bar G-G_x\|\le\epsilon_G,\ \|G_x\|\le K_G\)，则有可核验的点值梯度误差

\[
\|\widehat{\nabla\mathrm{CE}}-\nabla\mathrm{CE}\|
\le\eta^{-1}(\epsilon_G/a+K_G\epsilon_Z/a^2).
\tag{9}
\]

这不是 uniform policy regret，也不证明这些误差界已由自然数据满足。

### 4.3 接现有 distinct-index 核的条件 CE 路线

令 \(m=(L+U)/2,\ t=\eta(U-L)/2,\ C=\cosh t,\ r=\tanh t<1\)。对同一个 prompt 的 \(M\ge d\) 个独立完整 worlds，

\[
Y_i=C^{-1}\sum_kp_{\theta,k}e^{-\eta(R_k-m)}-1\in[-r,r],\quad
\mu_x=E Y_i.
\]

定义 \(c_0=m-\log C/\eta,\ c_j=(-1)^j/(\eta j)\)，并令 \(\widehat U_j\) 为 distinct-index 的 \(j\) 阶乘积平均，则

\[
\widehat P_d=c_0+\sum_{j=1}^dc_j\widehat U_j,\quad
E\widehat P_d=P_d(\mu_x),\quad
\nabla\widehat P_d=\sum_iw_i\nabla Y_i.
\tag{10}
\]

这里 \(w_i=\partial\widehat P_d/\partial Y_i\) 不依赖自己的 \(Y_i\)。在固定 \(\theta,x\)、上述独立性和导数可积条件下，期望梯度等于 \(\nabla P_d\)。现有 cotangent 核可避免显式储存 \(M\times P\) 参数梯度；policy-only 的 world law 固定，因此这里无额外 world-law score，动作已在 \(Y_i\) 内边缘化。不得再加一次 terminal action score。若用已有一阶 custom VJP，log-density 输入只能表达这个固定 law 的零参数导数，而不是对未知实际 sampler 概率猜测为 1。

既有截断界

\[
|\mathrm{CE}-P_d|\le B_d=
\frac{r^{d+1}}{\eta(d+1)(1-r)}
\]

若对同一策略类与全部 prompts 统一成立，则平均 \(P_d\) 的 \(\epsilon\)-最优策略具有真实平均条件 CE regret 至多 \(2B_d+\epsilon\)；uniform 估值误差再加 \(2e\)。这仍要求全类求解条件，SGD 单点梯度不提供它。固定 \(d\) 只无偏估计多项式，不是真 CE；高阶成本/方差及 F64 域另外验收。当前 finish_hazard 只实现式(5)，式(10)的组合尚未实现或运行，不借用旧核通过回执冒称新自然训练已通过。

## 5. 训练、配对与采用的执行约束

训练 bank/优化、validation 选择、fresh candidate 确认、最终 IID/OOD 报告分别冻结。自然 group 是独立单位；同图 captions、裁剪及近重复同组，一张图的多个噪声复制不变成多个独立自然样本。所有 \(\omega\) 键、模型/scorer/预处理版本、费用、数值拒绝、完整失败行和实际 bank 收集工作应保留。

共同 base noise 仅保证比较有合法边际：两臂差的方差含 \(-2\operatorname{Cov}\)，可能升或降。在同一个已声明 joint coupling、同一个“两臂完整环境 worlds”sigma-field上，对 paired utility difference 取动作条件期望才有 Rao–Blackwell 方差不增。两臂各自换 conditioning/coupling 不自动降低 paired 差方差；CRN 也不验证梯度。

对冻结联合根候选，令 utility 幅宽为 \(V_u=u_\eta(U-c)-u_\eta(L-c)\)。式(5)仍在该同一范围内，故 paired \(D_i=F_j-F_0\in[-V_u,V_u]\)。\(N\) 个 IID 独立组的双侧 Hoeffding 半径为
\(2V_u\sqrt{\log(2/\delta)/(2N)}\)；候选接受仍扣两臂数值误差并按预声明 margin/alpha-spending。若一个自然 group 内有多 world，应先形成 group 统计，再以独立 groups 计 \(N\)。

平均条件 CE 使用各固定 prompt 的 \(Z_x\) 同时置信区间转 log；不能拿上述 pooled-\(J\) 接受门代替。finite-family/adaptive/fresh-data 条件和回滚见 [联合候选评价合同](../JOINT_CANDIDATE_EVALUATION_ZH.md)。原 law 直接采样或完整合法 action 边缘化都可使用；旧 law importance ratio 没有有界/矩证明时，不能仅因 reward 有界使用 Hoeffding。

部署只走实际合法路径；若为了评价预计算所有 stop outputs，应另记离线工作。quality 或失败样本不能从分母静默删除；数值拒绝不允许自动重采样后仍称原目标。结束时报告所有预声明候选，不只 best seed/checkpoint。接收门通过说明相应置信事件下的声明目标改进，不是全局最优、全部模态改进或永久无错。

## 6. 与原始 NDU 的范围衔接

本训练式采用“加性费用与终端外部质量、动作和环境随机性共同进入风险、固定 \(\eta\)、\(\gamma=1\)”的 entropic profile。它对适应信息的加性奖励可以按条件指数矩 tower 展平；有折扣时须匹配 \(\eta_{k+1}=\beta_k\eta_k\) 并保持奖励/信息条件，见 [trajectory CE 展平](../trajectory_ce_flattening/README.md)。任意非线性递归 aggregator 没有这一恒等式。

本次重新实读了原 NDU ECTA 定义、NDU-RL SEMANTICS、Hepta FBSDE spec 与当前 [TECHNICAL_NOTE](../TECHNICAL_NOTE_ZH.md)；范围核查和可扩展 backward/VJP 合同另列于 [NDU_SCOPE_AND_BACKUP_ZH.md](NDU_SCOPE_AND_BACKUP_ZH.md)。特别是上游 NDU-RL 的 \(\sum_a\pi_a\mathrm{CE}(X\mid a)\) 与当前 \(\mathrm{CE}(X\mid A,\xi\text{ 的混合})\) 一般不同。当前工程 gate 不能据此宣称一般 NDU 已实现。

Merton 类比中的 \(a_m\) 在这里是选择生成器/输出通道、分配计算、继续/完成等控制，不是把文字、声音、图片、视频张量相加。未来真正多模态必须先定义联合外部质量、缺失输出、跨模态一致性和共同预算，再给联合 law 与条件递归；单个 image-feature 完成任务不能代表这些已闭合。

## 7. 下一次自然运行需要的具体制品

| 制品 | 必须固定的可核内容 |
| --- | --- |
| text/model basis | EmbeddingGemma revision/tokenizer/BF16 行为、原 text stats、MUNI/CLIP 权重与源码、设备/依赖字节；CLIP text 不是合法替代 |
| data split | group 去重、caption/target 隔离、train/validation/IID/OOD 身份与访问顺序 |
| FINISH adapter | 式(1)真实场调用、CFG NFE、cache 共用、终点/预算 guard、输出变换与失败原件 |
| feature contract | 每个输入的观测时点/已付费来源、shape/dtype、数学矩或仅经验范围、目标与未来信息隔离 |
| training manifest | joint-root 或平均 conditional 目标、风险/价格、优化变量、batch/group 规则、固定更新预算、validation 选择及全部 seeds |
| adopted candidate | freeze 后 fresh actual-law 样本、paired 原行、同时置信门、完整自然质量与实际计算账本 |

FastFlow 可作为动态跳步的候选对照思想，不能把稀疏固定网格冒称其实现。官方算法的启动/零跳步/锚点/bandit carry-over/反馈费用与误差条件必须先补全；独立适配审查已给出其固定-\(x\) 偏时间导数不足以控制 secant 误差的反例。它不提供当前 MUNI 的统一质量界或运行成绩。固定完整 plans 与 cheap heuristic 仍需公平记账。

L1 没有得到正收益也可以说明固定生成器的瓶颈；这不构成禁止 L2 的门槛。L2 需重新纳入 encoder/flow/payoff path 与实际采样 law 的导数、更新后的真实分布和成本，再用同一独立外部质量合同评价。旧 detached bank 与 policy-only 回执不能替代它。

## 固定来源

- 本次自然前瞻协议：Git blob 346d936301804ac93115fb7c56d07f1e48c316ab；FINISH 方法合同 e493353c56b1aa991ed44d7fbabdbdf7d68f668c。
- finish_budget.py：a98a8f811ffd4295b7ae9dc4b674e40a09a74356；finish_hazard.py：f16ad9020b8febcf22c332ce8489efe265b051cd；fixture：54b1aecc8d094ee930c3ab6cdaf4a8bf3c4f51ec。
- [MUNI 固定官方源码](https://github.com/KAIST-Visual-AI-Group/MUNI/tree/581bcab7921f2046342c294dc4559c806d5e301c)；已读取 features.py blob 0671928b5a13723f982926d2ea6bbde3e8ce2ca3 与 data config 377b6b78870ac1043c01b237bc406924af45d24c。
- [FastFlow ICLR 2026 正式页面](https://proceedings.iclr.cc/paper_files/paper/2026/hash/d58e4a96eebe794c6ab8a96893013dee-Abstract-Conference.html)，Bajpai 等；论文思想不是本项目实现或速度证据。
