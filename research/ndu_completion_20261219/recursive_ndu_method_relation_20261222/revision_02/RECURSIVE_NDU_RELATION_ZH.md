# 有限 terminal entropic law 与递归 NDU 的精确接线

本报告不改冻结实验，不新增 H、宿主执行、模型、AD、训练或 ref。完整来源身份及语义审阅范围见 SOURCE_BINDINGS.json；相关原文证明的完整反例与必要条件见 PROOF_REVIEW_ZH.md；预印本和内部版本关系见 PAPER_SOURCE_AUDIT_ZH.md。

## 1. 三层实现必须分开

η=5 的有限 terminal entropic law 可以成为明确声明的递归效用 profile：同一实际联合律、信息流、风险参数、全部收益/费用、正可积指数矩及合法 continuation 状态固定后，条件指数矩具有 tower。连续时间对应还需 joint martingale representation 或正交补、适定性及控制/极限条件。这不是当前三种接口已经相同的证明。

| 固定接口 | 实际对象 | 未提供的桥 |
|---|---|---|
| main recursive.rs | 外供有限事件的 Q32 反向乘加/clip 折叠 | 无联合概率核、η、风险聚合或一般 BSDE 求解 |
| research generation_control/completion | 有限 state/budget/horizon，Expected 或配置 η 的嵌套 DP，正质量后继的合法完成门 | η 不是自动固定 5；真实 kernel、状态充分性、策略可实施性需另证 |
| digit portfolio model / saved law | 五路线320叶，soft 训练律及另行 Q52 保存律，η=5 terminal reward moment | 不是任意 recursive driver；保存全树不证明单路径字级一致或完整费用 |

main group-control CLI 显式保留 production owner 未集成、一般 FBSDE 未解状态。main 单路径 fold 与 research finite DP 不能因同名 NDU 而互换。Expected 与 Entropic 配置也不能静默改成此次实验的 η5。

## 2. 原文定义与生成系统的对应

固定 NF 内部稿的 NDU 为
\[
du_t=h_{\vartheta_t}(u_t,c_t)dt+\sigma^h_{\vartheta_t}(u_t,c_t)d\mathcal Z^h_t,\quad u_0=\phi(c_0),
\]
\[
dV_t=-[f_{\vartheta_t}(c_t,u_t,V_t)-\lambda_{\rm adj}\mathcal L(u_t,\vartheta_t)]dt
+\sigma_t\,d\mathcal Z^V_t,\quad V_T=0.
\]
\(\vartheta_t\) 是在线适应控制，\(u_t\) 是偏好状态，\(c_t\) 是消费过程。原 driver 不以 \(Z\) 为参数。UPA 修订稿、OR 内部稿各自另给 additive/affine driver、联合状态与受限适定性条件，不能把不同版本拼成更强的无条件定理。

| 原文对象 | 生成合同必须明示的对应物 |
|---|---|
| 外生信息 \(c_t\) | 已观察请求、环境反馈及资源观测；推理前未公开的标签不能作控制特征 |
| 初值 \(\phi(c_0)\) | 固定且已计费的 encoder 初值及模型/输入身份 |
| 偏好/信息状态 \(u_t\) | encoder、生成缓存、阶段；只有充分性证明才能替代完整历史 |
| 控制 \(\vartheta_t,a_t\) | 当前合法动作与获准的在线偏好调整；离线权重另记 \(\psi\) |
| utility/终端值 | 明确收益、终止效用、全部费用；MAC 不能无说明充当全部经济成本 |
| 噪声/联合律 | 条件 root coin、内部票、环境随机性与共享前缀相关性 |
| 约束 | 逐路径硬帽、合法完成/reset、另行定义的期望或同 μ 约束 |

论文 forward/backward 是随机状态与价值方程，不等于 Torch forward/backward 自动实现该 FBSDE。当前离线 Adam 更新 \(\psi\)，也不等于单个请求内最优选择 \(\vartheta_t\)。

## 3. 有限 entropic flow 与 Bellman

固定公开历史过滤 \(\mathcal G_n\)、完整策略和实际联合律，令
\[
R=A_N+G,\quad A_{n+1}=A_n+r_{n+1},\quad
m_n=E[e^{-\eta(R-A_n)}\mid\mathcal G_n]>0,\quad
v_n=-\eta^{-1}\log m_n.
\]
假定指数矩有限、\(A_n\) 已观察、\(r_{n+1}\) 在下一历史中可测，则
\[
m_n=E[e^{-\eta r_{n+1}}m_{n+1}\mid\mathcal G_n],\qquad
v_n=-\eta^{-1}\log E[e^{-\eta(r_{n+1}+v_{n+1})}\mid\mathcal G_n].
\tag{1}
\]
证明把本步乘子从下一条件期望提出再用 tower；不要求各步独立。共享前缀条件化一次，不能为后续分支重新独立采样。

在充分状态 \(s\) 上，若合法策略对观察后拼接封闭、菜单可测且允许所需选择，则有限树倒序归纳给
\[
m_n^*(s)=\min_{a\in\mathcal A(s)}
E[e^{-\eta r(s,a,S')}m_{n+1}^*(S')\mid s,a].
\tag{2}
\]
CE 对应最大化。连续状态还需可测选择、适定性/比较和可积性。固定共享神经参数类未必对逐节点拼接封闭；自由树 DP 只可能是参考界，不是共享网络已实现的最优。

Root coin 选择完整策略后，策略身份必须留在状态，后续不能无代价地换列。固定 actor 的 soft law 是承诺策略评价，不是 (2) 的逐节点自由优化。

初始输入揭示前后的值也不同：正确初值为 \(E[e^{-\eta R}\mid\mathcal G_0]\)。只有初始信息平凡或已固定时才可省条件。平均输入条件 CE 一般不等于先聚合 moment 再取 root CE。

## 4. 风险变换与非等价边界

任意固定严格单调 \(\phi\)，在逆域合法时，\(\phi^{-1}(E[\phi(Z)\mid\mathcal G_n])\) 对同一终端 \(Z\) 有 tower。非指数不等于不时间一致；指数另外提供现金平移与加法收益的乘法闭合。

每层更换 η 或不相容 \(\phi\) 时，一个 moment 不足。若 \(e^{-\eta R}\) 恒为1，或各半概率为 \(1/2,3/2\)，两者 η-moment 都为1，\(2\eta\)-moment 却为1与 \(5/4\)。同一 scalar 不能支持两种风险评价。

若 root 折现收益用确定 \(d(t)\)，当前单位 continuation 的风险系数为 \(\eta_t=\eta_0d(t)\)；缩放单位却保持局部 η 不变会改变目标。也可始终用 root 单位，须明确合同。

main clip 折叠也不是同一 terminal entropic law：取 clip 到 \([-1,1]\)、终端0、三个按时间排列的 instant 为 \((-1,1,1)\)、discount 全为1。每项都通过原 instant 范围门；反向计算给 \(U_2=1,U_1=1,U_0=0\)，而确定总收益为1的任何 η-CE 都等于1。因此 clip、事件划分、顺序都是该接口的一部分。

## 5. 隐藏信息需要 \((\pi,\sigma)\)

当 \(D=e^{-\eta A}\) 或 latent state 不可见，不能把 \(E[D\mid\mathcal G]\) 当成实际已知 \(D\)。对有限隐藏 \(X\)，保留
\[
\pi(x)=P(X=x\mid\mathcal G),\qquad \sigma(x)=E[D1_{\{X=x\}}\mid\mathcal G].
\]
令 \(P_a^o(x,x')\) 为下一隐藏状态/公开观测的物理联合核，
\[
Q_a^o(x,x')=E[e^{-\eta r}1_{\{X'=x',O=o\}}\mid X=x,\mathcal G,a].
\]
需该联合条件律对更早隐藏 \(D\) 在给定所存状态后封闭，否则扩充状态。正质量支 \(\ell_o=\pi P_a^o{\bf1}\) 的更新为
\[
\pi'=\pi P_a^o/\ell_o,\qquad \sigma'=\sigma Q_a^o/\ell_o.
\tag{3}
\]
令 \(d=\sigma{\bf1}>0,\rho=\sigma/d,\xi=\lambda/d,r_o=\rho Q_a^o{\bf1}\)，则
\[
d'=dr_o/\ell_o,\qquad \rho'=\rho Q_a^o/r_o,\qquad \xi'=\xi\ell_o/r_o.
\tag{4}
\]
这里 \(\lambda\) 仅是 additive 物理期望成本的 moment 单位乘子，不是 sameμ2048 乘子的无标识替代。菜单对正缩放不变时，
\[
w=\min_a\{\xi^\top\pi c_a+\sum_{o:\ell_o>0}r_o w'(s',\pi',\rho',\xi\ell_o/r_o)\}.
\tag{5}
\]
成本用 \(\pi c_a\)，不是 \(\sigma c_a\)。风险质量 \(r_o\) 不必和为1。严格正有限乘子下 \(\pi,\sigma\) 同支持；零质量支不除法。公开 \(D,q\) 时退回 \(\xi'=\xi/q\)。

既有有限历史穷举只认证固定有限核；没有证明真实 encoder 自动编码这些分布。

## 6. 可实施的 continuation 状态

建议显式保留
\[
S=(t,x,h,L,b,A,D,I,K;\mathrm{epoch},\psi),
\]
分别为时间/秩、已观察请求、encoder/偏好状态、生成缓存与模态阶段、资源余额、收益及风险账本、信息状态、完整策略承诺、数值/模型身份。冗余项只能在证据支持下省略。

| 事件 | 更新 | 验收条件 |
|---|---|---|
| 请求开始 | 校验 epoch；付费计算 \(h_0=E_\psi(x)\)；初始化账本 | 不用未公开 gold；实际 encoder 费用计入 |
| Root coin | 按可见状态规则和外供 uint32 票固定 \(K\) | 类型不证明条件均匀性；探针/选择费用单列 |
| 内部节点 | 只算所需网络层的全部合法概率；Q52 reserve-one 分配；uint52 票选支 | 不先 full-tree 再宣称单路径省量；票的联合条件律另证 |
| 动作/观察 | 更新 \(L,b,A,D\)，必要时更新 (3) | 前缀付一次，不能按未来分支摊薄；物理成本不风险加权 |
| STOP | validator、decoder、序列化和终端 \(G\) | 完成条件、失败出口和终端费用明确 |
| reset/forced hit | 原 joint kernel 更新、保持优先级与账本 | 清缓存不清历史支出、累计风险或已揭示信息 |
| 参数/runtime 变化 | 新 epoch 与来源 | 旧 kernel、表、误差界和充分性证书不自动继承 |

硬帽必须逐个正概率路径成立。期望成本、风险倾斜成本、有限 λcap 都不能代替。reset 的次数/秩需单独界；non-Zeno 不给全策略统一次数矩界。

## 7. 当前五路线的真实变量接线

固定 model.py 为18参数、mean/scale/costs三 buffer、float64。draft 算 \(h,t\ell,i\ell,p_0,y_0\)。按原线性算子 MAC：encoder4608，heads1184，BASE5792；actor288；text3200；image4928。

| 路线 | 所需 continuation | 原 linear MAC |
|---|---|---:|
| STOP | 初始 token \(i\)、\(y_0\)、初始 actor | 6080 |
| T | ctx(h,i,y0)→text correction→\(p_t\)→\(j\)→actor T，图像仍 \(y_0\) | 9568 |
| TI | T 后 ctx(h,j,y0)→image correction，加原 \(i\ell\) skip | 14496 |
| I | ctx(h,i,y0)→image correction→\(y_i\)→actor I | 11296 |
| IT | I 后 ctx(h,i,yi)→text correction，加原 \(t\ell\) skip→\(j\) | 14496 |

actor raw feature 是 \(h\)、onehot、当前64像素、used、剩余预算比例、selected probability、max、top-two gap。actor T 用 \(p_t(i,\cdot)\) 与 \(j\)；actor I 用原 \(p_0,i\)，不能替成 \(p_{it}\)。原 spent 为5792/9280/11008。单路径缓存必须保留 skip logits，不能用更改后当前 logits 替换。

上表不是完整物理费用。激活、softmax、sort、Q52 整数运算、票、copy、selector、decoder、validator 等仍需实际费用合同。旧 costs buffer 不会因为新实现存在就自动变成新计费表。

## 8. 训练与推理的实际更新链

| 阶段 | 已有更新链 | 边界 |
|---|---|---|
| mean/full-root | soft320叶→quality/cost→mean utility 或 mean M→梯度→Adam→新 \(\psi\) | 非仅一次物理轨迹，也不是已证明最优在线 \(\vartheta_t\) |
| selected/CV | 本批前冻结 proposal/baseline→指定叶采样→p与reward两通路→Adam | 无偏不保证600步同值；CV不保证减梯度方差 |
| sameμ | begin旧λ/proposal→抽样→估计→backward/Adam→下一λ | noisy argmax 不冒充无偏全局 support；有限 cap 不保证硬约束 |
| 推理 | 固定模型/完整策略→实际内部节点→selected算子→终止验收 | 无Adam，无 gold 选路；付费 reference 不计成推理节省 |

目标
\[
M_\psi=\sum_x\mu_x\sum_\ell p_\psi(\ell\mid x)
e^{-5(Q_\psi(x,\ell)-C_\ell/200000)}.
\]
固定叶成本的梯度为
\[
\nabla M=\sum_{x,\ell}\mu_xe^{-5R}(\nabla p-5p\nabla Q).
\]
固定 \(C_\ell\) 无直接参数导数，但期望成本仍有 \(C_\ell\nabla p\)。soft law AD 不等于整数 Q52 law 的导数。部署 law、输出和完整成本必须另验。

## 9. 一般 driver 与可线性化条件

一般合同可写
\[
dY=-f(t,S,Y,Z,a)dt+Z^\top dB+dN,\qquad Y_T=G,
\]
\(N\) 为必要时的正交真鞅。相容区间上的唯一适定解给 nonlinear flow；优化需比较、可测选择、策略拼接和充分状态。一般 flow 不要求固定 \(\phi\)。

以下匹配式仅限连续 Brownian 完整表示：\(N=0\)，或所有连续鞅噪声已并入联合 Brownian，且 \(Z\) 与范数相应扩张。一般正交 \(N\) 还贡献 \(\frac12\phi''d[N]^c\)（以及非强正交时的交叉 bracket）；跳项还贡献 \(\sum[\phi(Y)-\phi(Y_-)-\phi'(Y_-)\Delta Y]\)。这些项未处理前，式(6)不能作为一般合同线性化的充分条件。

若要求 \(U=\phi(Y)\) 满足线性 driver \(dU=-(\alpha U+\beta)dt+\phi'(Y)Z^\top dB\)，在 \(\phi\in C^2,\phi'\ne0\) 下 Itô 匹配的必要充分式为
\[
f=\frac{\alpha\phi(Y)+\beta}{\phi'(Y)}
+\frac{\phi''(Y)}{2\phi'(Y)}\|Z\|^2.
\tag{6}
\]
还须逆域、积分可积、鞅表示；不同动作的变换不相容时不能只留一份统一 moment。符号匹配不证明 fully coupled 系统适定，也不验证神经选择子的全局 Lipschitz 或小耦合常数。

独立证明审计给出三处需补的步骤：指定价值鞅的表示条件；driver 依赖 \(V\) 时替换 continuation 必须重解前缀；projected Picard 的输入向量在子空间不代表输入信息过滤或输出也在子空间。另指出 Hamiltonian 凹性不推出包含控制变量的系数图凸性。都不扩大为整体框架不成立。

## 10. η5 的充分 profile 与 HJB

固定策略和全部收费后的 \(R=A_T+G\)，令
\[
N_t=E[e^{-5R}\mid\mathcal F_t]>0,\qquad
Y_t=-\tfrac15\log N_t-A_t,\qquad A_t=\int_0^t r_sds.
\]
在真实鞅/可积与联合表示条件下，
\[
dY_t=-[r_t-\tfrac52\|Z_t\|^2]dt+Z_t^\top dB_t,\qquad Y_T=G.
\tag{7}
\]
这就是 η5 terminal law 的明确递归 driver。跳、隐藏 \(A\)、停止/reset 各要增加相应 jump 补偿、信息状态和终止事件；符号推导见证明文件。

NF 字面 \(f(c,u,V),V_T=0\) 没有 (7) 的 \(Z\) 二次项和非零终端。要称为其特例，须声明扩展的 driver/terminal profile，或改用 moment 坐标并把 terminal payment 放到显式终止事件；不能静默更换变量和风险结构。

充分 Markov 状态 \(dS=b^adt+\Sigma^adB\)、reward 仅有限变差，且 DPP/比较/正则性成立时，
\[
v_t+\sup_a\{b^a\!\cdot\nabla v+\tfrac12\operatorname{tr}(\Sigma^a\Sigma^{a\top}D^2v)
+r^a-\tfrac52|\Sigma^{a\top}\nabla v|^2\}=0,\quad v(T,s)=G(s).
\tag{8}
\]
随机 reward、共同噪声和 jump 必须用完整 joint generator 重推。有限生成事件不自动是此 HJB 的数值方案；连续极限的一致性/稳定性仍需证明。

## 11. 公共费用不能跨输入自动抵消

对同一输入、两策略都额外付确定 \(c(x)\)，收费系数 \(\tau\)，有 \(\widetilde m_j(x)=k(x)m_j(x)\)，\(k=e^{5\tau c}>0\)。该输入的条件 CE 同时平移 \(-\tau c(x)\)，差值不变。

跨输入 root 则满足
\[
\frac{\mu\cdot(km_1)}{\mu\cdot(km_0)}
=\frac{\mu^k\cdot m_1}{\mu^k\cdot m_0},\quad
\mu_x^k=\mu_xk(x)/(\mu\cdot k).
\tag{9}
\]
输入依赖费用改变风险权重，甚至把 \(\mu^k\) 移出已认证的不确定性集合。

精确反例：uniform 两输入，\(m_0=(1,1),m_1=(9/10,109/100)\)。原 ratio \(199/200=0.995\)，且 \(\varepsilon=1/512\) 时
\[
h_\varepsilon(m_1-m_0)=(511/512)(-1/200)+(1/512)(9/100)
=-493/102400<0.
\]
共同乘 \(k=(1,2)\) 后 uniform ratio 为
\[
(9/10+2\cdot109/100)/(1+2)=77/75>1.
\]
这是合法非负公共费用产生的反转；重加权 uniform 为 \((1/3,2/3)\)，不在原两点 ε-neighborhood 内。

允许保留原比较的充分条件是：全输入/路径同一确定因子；或逐输入改善且两策略确有同一条件因子；或原证书覆盖全部实际重加权 \(\mu^k\)；或按完整费用重建列再验原门。严格改善另需正权重落在严格点。随机且路径相关费用连单个 \(k(x)\) 因式分解也未必成立。

三层须分开：每输入条件效用可平移；跨输入根风险权重会变；绝对逐路径资源帽永远记账。因此约45旧 linear-MAC 余量不是已证明的完整成本优势。

## 12. Encoder 充分性及误差

同一 encoder/账本状态的所有合法历史若具有同菜单/终止、同即时收益/费用、同下一商状态 joint kernel，并保留风险/承诺，有限 rank 归纳给同 Bellman。只核当前 action、当前值、单模态边际或行为策略不够。

对 entropic 特例，continuation 共同跨度 \(S\)，核 TV 不超过 \(\delta\)，则
\[
|\rho_p(V)-\rho_q(V)|
\le\eta^{-1}\log[1+\delta(e^{\eta S}-1)].
\tag{10}
\]
证明将 \(e^{-\eta V}\) 限于 \([m,M]\)，用 TV 界矩差 \(\delta(M-m)\) 与分母至少 \(m\)。\(\eta\to0\) 为 \(\delta S\)。全合法历史/动作的统一即时误差、终端误差、相同菜单和合法策略回拉成立时可逐期累加，再得两倍误差的策略损失界。改变硬帽/可行集合时不可直接使用。

它不是任意 recursive driver 的通用界，也不是两条轨迹 ULP 自动给出的核误差。

## 13. 实际字级失败与后继标准

Root 已完整读取唯一一次30路径 H：30条完成且结构/token/leaf全同，严格仅8条；Q52路径概率5条不同，图像/feature/节点概率/soft mass均出现差异。无执行错误。原始负例已发布 ref a6ad4baf1faf6abfd69644a462a44cc2eb580297；接收范围与 pins 见来源表。本代理未把摘要当成自己重新全文读了实际 originals。

固定训练输入1059/205不是 saved pixel 最坏输入446。不能用这两输入的最大ULP认证约 \(2\times10^{-13}\) 的全域像素余量。batch/单行的归约形状是需分析的实现边界；现有端点不能唯一归因 BLAS，更不能说仅 probability 有差。

最小方法修正是：
1. 按固定 single-path 算子语义构造所有真实节点、输出、联合 law 和完整费用，再按原门重验；或者
2. 对固定 dtype/算子/权重/全输入证明严格误差包络，带显式余量认证。

固定归一 target 权重且两图像在 \([0,1]\) 时，\(\|\Delta y\|_\infty\le e_y\) 给 weighted pixel 差不超过 \(2e_y\)；还须加 law TV 与 scorer 浮点差。未知 \(e_y\)、library 函数误差、law差不能填零；不假定 Torch/libm 正确舍入。不用 allclose、换样本、事后改阈值或同批重跑掩盖旧失败。

## 14. Merton 类比与最小后继

Merton 可启发状态、预算、风险和 continuation 的组织；具体资产组合公式仍要求可交易资产、价格过程、自融资约束、市场信息及必要的完备性/可积性。生成 token、模态或网络权重不自动满足这些条件，不能直接当资产收益率代入。

后继保留三份 profile：原 main Q32 fold；声明实际 joint-law/cost 的 finite entropic-eta5 continuation；一般 recursive driver 的条件化合同。优先闭合真实单路径 law/费用与保存表之间的桥；一般线补鞅表示、充分状态与 Picard 过滤闭合。不得以增加包装资格或宣称神经全局最优替代这些前提。
