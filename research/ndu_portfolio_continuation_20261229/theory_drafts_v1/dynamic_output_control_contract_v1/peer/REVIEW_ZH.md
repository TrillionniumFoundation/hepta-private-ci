# 固定图 NDU 到动态最优输出组合：独立全文数学审阅

结论：ADMIT_CONDITIONAL_PAPER_THEOREM。本结论仅绑定最终正文 Git blob 0b884591051446ee9f449b80cd91fb7641b110bb，30,719 B，SHA256 a1f3bb7f089d9516e34e245766eb39618c5f62f5eb80b671a7659ad4d88c78c9。在本文所列假设和阅读范围内，未发现剩余确定必修数学问题；must_fix=[]。没有运行数学程序、候选、模型、H、云或本地工具，没有修改 Git tree/commit/ref。actual=null。

审阅者 /root/runtime_hia。作者 /root/ndu_theory_resume。报告是独立纸面证明与字段/原文核对，不是实现、训练、物理模型、统计校准、数值误差或部署准入。

## 1. 精确读集与版本

已完整读取并保留以下 Git 返回封套与正文：

| 角色 | Git blob | 字节 | SHA256 |
|---|---|---:|---|
| 初稿 | bb65d6e0a2ae0df33054fdefbeb3e407e3e7c439 | 27851 | 5f64a213f133e4e065f6947ec60c8d730b3c4d550d9c484b94a0709f071a09b3 |
| 第一修订 | d850246daa6e4f478ce2ddadcb67ef39a7d01ec9 | 30093 | a36f6bde2d56a0d7aa94b6308cacec731235663e943a975ba56167df0639e8c7 |
| 最终修订 | 0b884591051446ee9f449b80cd91fb7641b110bb | 30719 | a1f3bb7f089d9516e34e245766eb39618c5f62f5eb80b671a7659ad4d88c78c9 |
| main V2 原理论 | ae2c7420ad67ad4a83b8a425f5cb4f118e1e786e | 22808 | 1190436ffdcf26e257107f4c28de362539901bd3e0691b0eed89c132307421fe |

前三件的完整逐行差分另存 EXACT_DELTAS.json：初稿到第一修订有 11 个机械行块，第一修订到最终版有 2 个机械行块；都用旧正文和差分完整重建为新正文后逐字核同。行块数不是作者按主题划分的修改数。最终版只替换 actor 输入类型一段，其余第一修订原字保持。

本审阅还独立推导了有限 fuel 非线性 Bellman 证明，正文 blob cbe3f190151a6fb819e8c3c9fda073affbc8859f，11,201 B，SHA256 f3cc59d6bd2e545de3eb3c2e42d6467eef94d58bdf731fa9153fa46e607b006b。该证明先于本次作者稿 closure 独立封存，未用作者稿替代证明。

只对上述正文以及本报告列出的代数与反例作结论。作者引用的完整 fc449 训练读集、main basis、统计数据、其他实际 producer/reader、后续 IMPLEMENTATION_CONTRACT 均未在本 peer 中重新逐件全文审阅；作者对这些材料的历史状态不因此新增独立准入。

## 2. 三项问题及精确关闭范围

### P1：全策略盒的费用符号

初稿只有“有限费用”不足以保证第6节 U=max(0,S_max) 的上界。纸面反例：一个状态，gamma=1/2，Stop=0，c_pre=-1，c_post=0。始终 Flow 的映射是 1+v/2，固定点 2；以旧公式给出的 [0,0] 不是该策略不变盒。

最终§2明确资源扣减与所有 setup/pre/post/stop/reset 效用费用有限非负，质量可以有界带符号。§4/6继承该条件，并保留反例。令 cF=max(c_pre+gamma c_post_i)、cR=max c_reset（空集合取0），L0=min(0,S_min,-cF/(1-gamma))、Lk=L0-k cR、U=max(0,S_max)。则：

- Flow 下界至少 gamma Lk-cF，而 (1-gamma)Lk<=-cF，故不小于 Lk；
- Flow 上界至多 gamma U<=U，因为两种费用非负；
- Reset 到 k'<k 的下界 Lk'-cR>=Lk，上界不超过 U；
- Stop 在相应区间内。

这是每个动作的自映射证明，不只证明 max 后的最优值不出域。补贴/退款模型仍需新盒。P1 已关闭，旧初稿不追认通过。

### P2：main V2 的 h 身份

初稿将本文任意 h 与已读 main V2 的原 h=1 公式混合。原 V2 正文明确 Phi=m-beta(sqrt(1+Var)-1)，H(u)=(1+rho)u+lambda logcosh(u)，rho>lambda>=0，故 H'(u)>=1+rho-lambda，kappa=(1+rho-lambda)^(-1)。

最终§11保留这组原公式；只有另定义 H_h=(1+h rho)u+h lambda logcosh(u) 后才得到 [1+h(rho-lambda)]^(-1)，且风险、费用时钟与目标身份也必须另定义。clip 内部导数1、饱和区0、边界方向条件单列。原 V2 全文支持这一修正。P2 已关闭。

### P3：actor 是否真的读取合法 mask

第一修订把按 (phi,mask) 分组的查表条件写成 phi 可测策略，条件不足。反例为同 phi 的两个状态，合法集合分别 {Stop,a}、{Stop,b}，各自 a/b 值1、Stop值0。能读 mask 的查表可同时最优；严格 phi-only 必须输出共同合法动作，只能 Stop，不能同时最优。

最终§7准确区分：

1. 实际输入是 (phi,mask)：同一 pair 类必须有共同最优动作；
2. mask 已是 phi 的函数：可简称 phi 输入；
3. 严格 phi-only：按 phi 自身分组，要求共同动作在全部 mask 内合法且最优；
4. 共享 masked logits：仍需完整有限不等式可行性，不能继承任意查表的可表示性。

最终正文完整保存反例，未把 mask 作为不可见信息偷偷送入策略。P3 已关闭。仅初始最优不必满足全状态最优条件的限定也正确保留。

## 3. 概率约束 Gplus：存在、边界和基本性质

式(1)的名义 p 是概率向量，p_i=0 强制 q_i=0；约束 d_p(q)+h tau^2<=h beta^2，q 为概率，tau>=0。beta=0 时只有 q=p、tau=0，Gplus=p·v。beta>0 时可行集紧非空。

最优 tau>0 的论证成立：若 tau=0 且 d_p(q)<h beta^2，可直接增大 tau；若在球边界，将 q 向 p 混合 epsilon，会释放一阶半径余量，允许 tau 增加 O(sqrt(epsilon))，而线性 q·v 只变 O(epsilon)，因此原点不可能最优。消去 tau 后严格凸惩罚给唯一 q。单点名义支持也满足这些结论。

每个可行 q 都为概率，因此对 v 的单调、现金平移、凹性和 sup 1-Lipschitz 都在全空间成立。惩罚 h(beta-tau)>=0 给 min v 下界，取 q=p,tau=beta 给 p·v 上界。beta D<=1 是 signed moment 权重合法的充分条件，不是 Gplus 的定义域限制。

这部分没有把 signed G0 在非法支持处当成单调算子；新 Gplus-gamma 目标与旧 pooled H / clip-H 目标明确分开。

## 4. 完整状态、时序和有限 DAG

状态需包含未来合法动作、条件结果、费用与质量所需的历史/预算/时钟/已提交前缀；固定 vartheta 的有限完整历史树确实是有限的，即使张量本身不是量化状态。这不推出任意新请求或压缩 latent 是有限充分状态。

rank=n(K+1)+k 对每条 Flow 和严格降 fuel 的 Reset 都下降。n=0 删除 Flow，但本文允许剩余 terminal Reset，再 Stop；k=0 删除 Reset。有限动作、原子和 rank 使归纳成立。若真实 profile 禁止 terminal Reset，必须删动作并更换身份。

费用位置核对正确：c_pre 在折扣外，c_post 在同一 atom 的风险输入内，Reset 即时无 Flow 折扣，Stop/setup 各付一次。一般不能把随机 c_post 的期望移到 Gplus 外；所有 atom 的同常数费用才可用现金平移，但仍保留 gamma。

有限归纳对完整历史策略给上界，再选每点 argmax 实现等号。压缩状态须先证明信息充分性；离线可见 target/未来 child 不能借此成为在线输入。真实预算合法性须覆盖全部正概率后继及可达 Stop，且模型/参数变化时仍绑定同一注册合法动作类。

逐行 q 对手解释是矩形 valuation 博弈：控制者先选动作，对手再选该行 (q,tau)，惩罚保留。它不是物理采样 p。若真实不确定参数跨行耦合，逐行独立最小只是放宽后的保守模型；正文已说明。

## 5. 循环 Bellman：加权收缩与更紧 posterior 界

在固定非空有限动作、动作不依赖正在求值的数组、每动作都保留同一闭长方体 D、Flow 单调且 sup-Lipschitz<=kappa<1、Reset unit 严格降层、Stop 常量下，取 c=1/(1-kappa)、w_i=f_i+c、C=K+c。

对 x,y∈D，M=max_i|x_i-y_i|/w_i。Flow 只读取本层或较低层，故动作差<=kappa w_i M<=(w_i-1)M；Reset 差<=w_j M<=(w_i-1)M；Stop 为0。max 的差由最大动作差控制，所以 T 和每 Tpi 的 weighted sup 常数不超过 alpha=1-1/C。D 完备给存在唯一；不需要裸 unweighted 收缩，也没有对 Reset 强加不存在的 Flow 折扣。

更强的 C epsilon 界不能只靠一次普通范数换算。直接取误差最大 ratio 的坐标 i：
w_i M<=epsilon+(w_i-1)M，
所以 M<=epsilon，且 |V_i-v_i|<=w_i epsilon。这个证明只比较 D 内的 v,V，完全不使用可能出域的 v±epsilon w。作者逐 fuel 的证明等价；即使 Flow 读取更低层，kappa e_<k<=e_<k，原递推仍成立。空层可略过或最大误差取0。

对 sigma-greedy 策略，真 own 残差<=epsilon+sigma；分别使用真 Bellman 和 own 的 C 界得到 0<=V*-Vpi<=C(2epsilon+sigma)。这要求选中 policy 有相同域内的值；作者用 action-wise invariance 保证。该不等式不证明近似 greedy 的每次更新都改善。

最优 max 自映射不自动保证每个 policy 自映射，正文 D=[0,1]、Stop0、Flow(v)=v/2-1 的反例正确。我的独立证明另给更弱但未强加给作者的情形：若已有 Vpi∈D，精确改进 Tpi'Vpi>=Vpi，则区间 [Vpi,V*] 自身不变，可以在这个区间构造新 policy 值。作者采用更强的统一 action-wise 条件没有错误。

注意实现连接：作者理论允许 lower-fuel Flow，而当前 matrix_free_adjoint.py 的冻结实现只准同 fuel Flow，跨层只准 unit Reset。值定理较宽，不代表该实现已支持更宽图。weighted Reset、clip Reset 或其他权重需另证，不属于 unit Reset 原 ABI。

## 6. 无限期目标与最优反馈：不只是一组数组

分层不变盒给全部 policy 的有限宽度 W。任意尚未 Stop 的 m 次决策中最多 K 次 Reset，故至少 max(m-K,0) 次 Flow。两种终端值影响最多 W gamma^max(m-K,0)，对所有历史 policy 和逐行对手一致。

还需比较 m 与 m+r 截断：后 r 次的 own 值仍留在同一盒，可作为 m 次截断的另一个终端数组。因此同一尾界对任意 r 适用，截断值为 Cauchy，极限与终端无关。有限前缀的最优支配和这一统一尾界允许取极限并与 policy 上确界比较。最后选 Tpi V*=V* 的反馈，其 own 极限由唯一性等于 V*。

这补齐了“方程解是明确控制目标”的步骤。它不证明每条物理路径有限时退出，也不证明真实连续时间 HJB 或无界状态系统；固定 h 的无限 Flow 被嵌套折扣极限定义。Reset 有限 fuel 排除即时 Zeno，不恢复已付预算。

## 7. Policy improvement 与表示能力

从精确 own 值 Vpi 开始，精确 greedy 给 Tpi'Vpi>=Vpi，单调收缩迭代得到 Vpi'>=Vpi。若某坐标 Bellman 余量严格正，第一次迭代已严格增大，极限保持该严格差。

有限矩形 policy 类、保留已有最优 tie、只在严格余量时继续，排除重访旧 policy，因此有限终止于 Bellman 解。这是精确算术/精确 policy evaluation 的定理，不是有限机器预算保证。预算不足须 HOLD。允许任意换同值 tie 时标签可循环。

共享 actor 不具逐状态独立动作自由度。最终§7的 pair-input / phi-only 修正已核。不同 feature 不自动线性可分，(-1,0,1) 上 A,B,A 的反例成立。添加可见预算/fuel标记可以修特定混叠，但不是加入最优标签或证明所有状态均可分。全状态最优和固定初始分布最优的必要条件也不同。

## 8. 有限误差、统计 law 与严格 own 改善门

有限图每节点残差 epsilon 的上界 K+sum_{j=0}^N gamma^j 正确：至多 K 次 unit Reset、N 次 Flow、一次终末误差；把 Reset 放在最早位置只会增大非负传播权。逐节点递推保留不均匀误差和早 Stop；精确 Stop 可去掉对应终末项。

模型比较须保持全部使用动作行、相同费用位置、同一可行图和固定外部 mu。law 的取值宽度作用于真实风险输入 Vhat_child-c_post，不是仅 Vhat 数组。全部局部算子误差 delta 才给 C delta 的值差，及预测模型精确 own/最优值下 C(2delta+sigma) 的真实策略 gap。若 Vhat 自身仍有数值残差 epsilon，应另加相应 2C epsilon；不能把“预测精确值”条件悄悄省掉。

main V2 原文对真实 P、预测 Q、策略及缺失质量的区分已读。正文保留 alpha+d 与 2epsilon+alpha，未把 Q 属于置信邻域改写成只有一次 epsilon。统计共同事件、自适应覆盖和模型版本变化须有各自真实证据，本 peer 没有验证任何新数据。

严格 L_new^own>U_old^own 门保留；all-action optimal upper、选中 policy own upper/lower 和受限子图最优不能互换。固定 hard payoff 的 surrogate 需另减合法 hard 漂移界或实际重评分，FD/q/psi 恒等式或拟合 loss 均不能替代同目标改善。

## 9. q、psi、零概率与稳定性

对 beta>0 的 KKT，d_i=(1-tau(v_i-a))_+、q_i=p_i d_i，sum p_i d_i=1，sum p_i(d_i-1)^2+h tau^2=h beta^2。a 在 [min v,max v]；令截断 w_i=min(v_i,a+1/tau)，有 a=E_p w 与 tau^2(1+Var_p(w)/h)=beta^2，故 beta/sqrt(1+D^2/(4h))<=tau<=beta。

对偶 psi_tau(x) 是阈值前 x-tau x^2/2、阈值后 1/(2tau)。value 种子为 q，law simplex 切向种子为 psi，有限 logits 梯度为 p_i(psi_i-E_p psi)。beta=0 用 q=p、psi=v，不除 tau；p_i=0 用可行单侧与正部密度延拓，不除 p。对偶严格可行性在正名义支持的相对空间理解，零坐标仍固定 q_i=0。

共同紧的 (a,tau) 域和唯一优化点支持 p 边界的可行单侧包络夹逼，不需要假设 q/p 在零点连续。正文未由一阶结论宣称二阶光滑。

h=1、beta=2、p=(1/2,1/2)、v=(-3,0) 的例子可纸面核得 q=(1,0)、tau=sqrt(3)，高值 logit 导数为 1/(2sqrt(3))>0，而对应 value 种子为0。不能用 q 取代 law cotangent。

psi 单调，振幅<=D+beta D^2/2；在同一紧对偶域取关于 p 的仿射函数上确界，正规化概率差由振幅×TV 控制。因此无 p_min 的 law 稳定界成立。这里是解析条件，不是已资格 native 浮点或根区间误差。

## 10. 全局梯度、同图条件和 main adapter

有限固定分支下，Flow 的 A_nm=gamma sum_{i:child(i)=m}q_ni，重复 child 必须求和；Reset 是 unit child；Stop 无边。固定外部 mu 给 root seeds，setup 费用另减一次。A 沿 rank 三角，omega=nu+A^T omega 的反向式与完整 b 的梯度式成立。

b 是固定 child scalar 的局部参数导数：费用、law、显式 primitive 参数；物理 state/encoder/reset-origin/W 路径还须进入真正计算图。若已在 b 中对完整 child 网络反向，再乘 A 传播，会双计。相同 forward 数字不是相同 Jacobian；fresh operand、同 W、buffer、mask、噪声、模式与原子序列是实际接线条件。

固定经验 p 的 value 路径完全合法。只有实际可训练条件 law 才增加 law 项；预测器 utility 优化不能代替数据校准。重参数化和 score 表示必须一致，不把同一概率变化计算两次。单路径抽样不自动产生非线性递归 cotangent 的无偏估计。

h/beta/gamma 在本稿固定。signed 合法域的 partial_h G0=-beta(S-1)^2/(2S)、partial_beta G0=-h(S-1) 正确；一般 Gplus 或可训练时钟须增加完整对应导数，不能越支持域套用。

main V2 的 clip/H 接口按 P2 已核。原 h=1 的 H' 分母、clip 分支和 cost 位置不能与新 Gplus-gamma 模型混用。未 clip 的 Reset derivative1 不能自动用于饱和 clipped Reset。需要同 operator_id/cost_clock/root_aggregation/profile 才可比较同目标改善。

## 11. Merton 型类比的全域凹子问题

最终§12新全域命题成立：固定有限 p、h>0、beta>=0，原子 Y_i(alpha) 仿射，非空紧凸 A，有限凸下半连续 c。每个可行 (q,tau) 给 alpha 的仿射函数，下确界 Gplus(p,Y(alpha)) 凹；由 1-Lipschitz 它连续，减 h c 后上半连续；紧性给最大值取得。名义 p 可含0，不要求 signed q 合法。

协方差闭式(15)是额外特例，要求整个 A 上 signed q 一致合法。仅逐点筛合法 alpha，筛后的域未必凸；离散 mask 可行面之并也未必凸。因此不能用闭式目标凹性替代约束凸性。固定共同噪声下 Q 为 Gram PSD，sqrt(1+alpha^T Q alpha) 是增广欧氏范数，风险项凹。二次近似误差 s^2/[2(sqrt(1+s)+1)^2]<=s^2/8 正确。

真实四模态 raw/decoder/commit 状态不等于可加财富；非线性 critic、law 随 alpha 变化、固定启动费或 hard action 边界不满足上述仿射固定 law 子问题。全文将这些列为条件，没有借金融类比证明真实系统的凹性或全局最优。

## 12. 条件准入的保留边界

本 peer 不提供以下升级：

- 压缩 encoder 的 Markov/信息充分性，或者在线 actor 可读离线 hidden target；
- 任意共享神经参数的全局最优、任意 masked logits 的可表示性；
- 任意 weighted/clipped Reset 或 lower-fuel Flow 已被当前同层 matrix-free 实现覆盖；
- 任意参数变动后的 action legality、atomic law calibration 或 hard quality 稳定性；
- 原始 HIA/native derivative、primitive VJP/JVP、浮点误差或统计同事件已实际资格；
- 固定 h、有限图或数组收敛自动给连续时间策略极限；
- 任意近似 greedy 都单调改善，或理论有限 policy iteration 必在现实预算完成；
- 新 producer/reader/训练/云运行已发生或通过。

后续实现应显式绑定同一目标与条件，保留真实来源、数值区间、完整 own-policy gate 和失败/HOLD。旧 bb65、d850 与全部读回封套均保留；本报告不修改任何父正文或历史 actual。

## 13. 保存方式

完整正文、机器 findings、精确差分、完整原 Git 读集、manifest 与 handoff 以 immutable Git blobs 保存，并逐件完整读回核等。当前环境离线，没有虚构本地文件或 ZIP 已生成。建议目录为 runtime_hia/dynamic_output_control_theory_peer_v1，由 root 统一组树发布。所有原文读集的内容可据 blob 独立恢复，报告结论只认最终 0b884 身份。
