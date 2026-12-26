# 固定评价器与可变 C0 系数：有限深度误差界（V2）

状态：纯推导与实现接口设计；未新增模型、C0 求解、数据读取或数值实验。V1 两文件完整保留，V1 未通过 root 的适用性审阅。本 V2 修正两点原生回归的归一化条件，以及实际节点 entropic CE 的误差传播。本文的“误差界”是条件数学命题，不是运行准入或生产认证。

## 0. 原稿问题与本稿适用对象

V1 将 Z 写成 sqrt(pq) 乘子值差，没有限定理想单位方差 increment；它又将动作层递归写成 π 加权均值。冻结 native profile 实际保留 increment 的 F64 字并计算 C/B；冻结 objective 则在每个节点调用 _ce(node.log_policy, action_values)。因此 V1 的式 (11) π 加权传播及仅由 π_Emit 下界推出的收缩因子，不能用于该 profile。V1 原文与 JSON 不覆盖、不替换，后续引用须指向 V2。

本文比较同一个 owner/输入/完整树的两种估值：一种使用该树状态产生的系数 c，另一种使用预先声明的参考系数规则产生的 bar c。两种估值共享该树的实际子支 law、increment 字、动作 log-mass、终端值和费用。候选 owner 与基线 owner 可以有不同树值、概率及状态；必须分别完成各自的成对比较，再比较共同参考评价器下的根值，不能直接用某一 owner 的局部误差界套另一个 owner。

本次核对的 objective 只开放连续终端输入研究入口；它显式拒绝 actual-hard 与 Gaussian proposal 入口。本文不把其研究结果改称真实硬媒体质量，不把保存字的实数解释等同于整个 IEEE 运算图。

## 1. 冻结源依据

三份原文均正常只读取回，并独立核 UTF-8 全文 SHA256；没有 import 或执行。共同冻结来源为 commit e139aa0fad580285bd70b843691b594236b22029，endpoint 源根：

/home/qian-qi/work/ndu-walsh-native-ndu-endpoint-29c21622-20261226-v1/source

| 引用 | 相对路径 | 字节数 | SHA256 | 关键位置 |
|---|---|---:|---|---|
| S1 | vendor_c0/research/native_weighted_adapter.py | 11039 | 8915865b13d071c65e08ba0b0fd895ef4b2593bb0fed2538508496cf50edb8f6 | 95–150 行：状态系数、原 increment、native mean/Z、cubic 和外扣费用；167–185 行：实际 VJP |
| S2 | vendor_c0/CALL_CHAIN_ZH.md | 8099 | 23c31f31d8e56bc9503baffadfa33c3a87b00276144f34d73e8990f0b59ba596 | 23–60 行：实数/原生字 profile、h=1、C 不强设为 1、系数回传与范围 |
| S3 | research/natural400_objective_walsh_native.py | 24327 | 9190d807fbf31d48a98150d7cef11ff684f954d4beacd8ec917e30b0b844cea5 | 68–92 行：节点/外层 CE；168–288 行：逆深度实际递归；340–371 行：posterior credit |

S1 第 102–105 行生成 q_word=fl(1-p_word)、x_minus=fl(-sqrt(p/q))、x_plus=fl(sqrt(q/p))，第 122–129 行消费 native 的 mean_utility 和 z，再解同一个 cubic。第 140–150 行明确 fee 在反解之后扣除。S3 第 235 行用节点 CE，第 237–238 行扣该行 root fee 后作 context CE。S3 第 347 行的反向 credit 使用 action_posteriors；不是原动作 π，也不是整树 physical reach。

S2 中 sqrt(pq) 的解释限理想、精确归一化、单位参考两点 law。它不是本稿一般保存字模型的前提。S2 的旧理想盒单调门也不能自动替代下述一般 Δx 全共同域条件。

## 2. 两个必须区分的概率层与保存字语义

对一个 refine 动作，将正的保存 raw weight 字解释为精确实数 w_minus,w_plus，并定义

q*=w_minus/(w_minus+w_plus)，p*=w_plus/(w_minus+w_plus)。

固定保存的两个 increment 实数 x_minus<x_plus，记 Δx=x_plus−x_minus>0；两个子值为 v_minus,v_plus。两点中心化的精确实数恒等式为

m=q* v_minus+p* v_plus，
C=p*q*(Δx)^2，
B=p*q*(v_plus−v_minus)Δx，
Z=B/C=(v_plus−v_minus)/Δx。                                            (1)

证明：中心化后的两点偏差分别为 −p*Δx 与 q*Δx，utility 偏差分别为 −p*Δv 与 q*Δv；代入 population covariance/cross-moment 即得。正质量及 Δx>0 不可省略。零质量或重合 increment 的 C=0 情形不属于本稿满秩接口。

若另行假定完全精确的单位参考构造
x_minus=−sqrt(p*/q*)、x_plus=sqrt(q*/p*)，
则 Δx=(p*+q*)/sqrt(p*q*)=1/sqrt(p*q*)，故 Z=sqrt(p*q*)Δv。实际 sqrt、除法和 raw q 的 F64 字不必满足这个等式；native 还会进行有限精度缩放、中心化、求解。本稿 (1) 是保存字归一化实数 law 的表达，不是 native 字节恒等式，也不把实际 C 强制写成 1。

动作层另有保存 log-mass ell_ha。为直接贴合 S3，主公式使用

C_eta,ell(Q)=−eta^−1 log[Σ_a exp(ell_a−eta Q_a)]，eta>0。                (2)

至少一个 ell 有限，其他可为负无穷。固定 ell 的总质量不必恰等于 1，(2) 仍单调、平移等变、对 Q 的无穷范数 1-Lipschitz。若要解释为标准归一化动作 law，令 Z_ell=Σexp(ell_a)、π_a=exp(ell_a)/Z_ell，则 C_eta,ell=C_eta,π−log(Z_ell)/eta。保存 log-mass 与归一化动作 law 是两个明确 profile；不能在整个非线性递归里悄悄删掉这些节点偏移。以下成对比较固定相同 ell，使用哪一种 profile 必须预先声明并在两边保持一致。

这一区分同时防止将实际 log_policy、重新取 log 的 F64 policy 和理想归一化 π 混作同一组字。硬收益的路径 law 及 context law 若作为概率测度使用，也须另声明其归一化。

## 3. 一个隐式 C0 节点

固定 c=(rho,kappa,A)，定义 H_c(v_minus,v_plus)=u 为唯一选定根：

F_c(u)=(1+rho)u+kappa u^3=m−A tanh²(Z)。                              (3)

当前 refine fee f 不进入反解，动作值为 Q_c=H_c−f。Emit 值为 E=G−e，不经过 H。root fee 单独在根聚合前扣除。本文不将 current fee、根入口费或停止收益挪入 cubic；已在子值内的费用不能重复扣。[S1:122–150；S3:188–238]

假设有共同子值矩形 K，包含两套递归产生的子值及证明需要的混合比较点。对实际系数和参考系数，所有隐式根及二根之间都落在 [−U,U]，并有

D_c(u)=1+rho+3kappa u² ≥ d_min>0。                                    (4)

例如 rho≥rho_min≥0、kappa≥0 时可取 d_min=1+rho_min；更大的下界必须有独立依据。根的存在、唯一性、共同域和界 U 都是前提，不能由本稿文字替代实际核验。

令 tau(z)=2 tanh(z) sech²(z)。在 law/increment 固定、只对两个 child value 求偏导时，

∂H_c/∂v_minus = [q*+A tau(Z)/Δx]/D_c(u)，
∂H_c/∂v_plus  = [p*−A tau(Z)/Δx]/D_c(u)。                             (5)

两偏导和恒为 1/D_c(u)。若在整个共同矩形上两个分子均非负，则 H_c 坐标单调，且

|H_c(v)−H_c(w)| ≤ L_c ||v−w||_∞，L_c≤1/d_min。                       (6)

证明沿连接 v,w 的线段积分梯度；非负梯度的 l1 范数就是两偏导和。只在已保存端点检查正导数不足以推出整矩形 (6)。可用准确分子条件，或明确保守的 A/Δx 和 Z 范围来验证；本稿不无条件沿用理想 C=1 门。

若单调条件不成立，单节点系数误差的下一节仍可在 (4) 下成立，但 (6) 及单调端点包围不能继续使用。可另取 sup_K (|q*+A tau/Δx|+|p*−A tau/Δx|)/D 作为一般 Lipschitz 常数；它未必小于 1，不支持本稿单调收缩结论。若 p、increment、子值 law 也改变，则须另加对应误差项，不能塞入系数漂移 b。

## 4. 同一 child pair 的系数漂移

令 bar c=(bar rho,bar kappa,bar A)，u=H_c(v)、bar u=H_bar c(v)，并令 delta rho=rho−bar rho 等。m、Z 在这个比较中完全相同。由 (3)，

F_c(u)−F_c(bar u)
=−bar u delta rho−bar u³ delta kappa−delta A tanh²(Z)。

在二根之间用中值定理和 (4)，得到

|H_c(v)−H_bar c(v)|
≤ b_c := [U|delta rho|+U³|delta kappa|+|delta A|]/d_min。                (7)

也可保留 |tanh²Z| 或已知 |bar u| 的更紧数值界，但必须在看见新结果之前固定所用规则。若两个动作的 fee 相同，Q 的该项误差仍为 b；若 fee 不同须明确再加 |delta f|。本稿主合同使每个 owner 的成对估值费用完全相同。

反例说明固定源码 psi(state) 不等于已固定偏好：取同一正的确定性 child y>0、Z=0、kappa=A=0，则 H_rho=y/(1+rho)。仅减小 rho 就能提高继续动作值而不改变任何叶输出。若该动作有正权重，节点 CE 对它严格递增，故整树内部 NDU 也可增加。这是存在性反例，不声称当前任意 owner 都能独立实现这种状态变化，也不声称已经观测到此类套利。

## 5. 有限树的正确递归：节点 CE

固定一个 owner θ 的树。实际系数 c_h,a 与参考系数 bar c_h,a 生成两套值 V_h、bar V_h：

Q_h,E=bar Q_h,E=G_h−e_h；
Q_h,a=H_c_h,a(V_h,a,minus,V_h,a,plus)−f_h,a；
bar Q_h,a=H_bar c_h,a(bar V_h,a,minus,bar V_h,a,plus)−f_h,a；
V_h=C_eta,ell_h(Q_h)，bar V_h=C_eta,ell_h(bar Q_h)。                   (8)

深度上限处只有 Emit 支持；源中其余零列只是未使用占位。所有内部路径仍保留完整状态/可见一致性合同。若公共状态相同，参考规则也不得借隐藏 path ID 给不同可控偏好；具体参数索引合法性须由所选 evaluator 合同说明。

假设 child 误差已满足 |V_child−bar V_child|≤B_child。用实际 H 的 (6) 与同一 bar child pair 上的 (7) 分解：

|Q_h,a−bar Q_h,a|
≤ d_h,a := b_h,a + L_h,a max_s B_h,a,s，d_h,E=0。                     (9)

注意每次 (7) 和 (6) 使用的混合点也必须在共同域内。设 L、b 逐节点选定而非由未核的单个导数估计，则逆深度得到最简单的有效界：

B_leaf=0；
B_h=max_{a:ell_h,a有限} d_h,a。                                       (10)

理由是节点 CE 的 1-Lipschitz 性。它不是 Σπ_a d_h,a。统一 b_max,L_max 下，最多 D 层继续动作给出

B_root≤b_max Σ_{j=0}^{D−1} L_max^j。                                  (11)

L_max=1 时为 D b_max；即使 prior Emit 有正下界，也不能直接把 L_max 改成 (1−π_Emit)L_max。

### 更紧且贴合现有日志的 CE 区间

保留实际参考 action values，而不是只保存标量 B：

lower_h=C_eta,ell_h(bar Q_h−d_h)，
upper_h=C_eta,ell_h(bar Q_h+d_h)。                                    (12)

CE 的坐标单调性给 lower_h≤V_h≤upper_h。可取
B_h=max(bar V_h−lower_h,upper_h−bar V_h)，并保留不对称误差
a_h=lower_h−bar V_h、b_h^+=upper_h−bar V_h。
Emit 的 d=0，因此 (12) 自动利用它的实际相对价值。此式在给定 reference Q 和已经成立的 child 界后有效；参考求值、区间求值都是新计算，不能把旧日志中没有的数值说成已保存结果。

另一种严格端点实现是：从 child 的有效上下界开始，分别经同一实际 H_c 与节点 CE 传播上下端点；仅在完整共同矩形已证明单调时使用。它同样不以 fixed base posterior 代替当前 CE，也不把普通 F64 计算自动当作向外数值包围。

## 6. 为什么动作 prior floor 不够；何时可再缩紧

对于固定 ell，

omega_a(Q)=exp(ell_a−eta Q_a)/Σ_b exp(ell_b−eta Q_b)，
∂C_eta,ell/∂Q_a=omega_a(Q)。                                         (13)

它是随 Q 改变的 entropic posterior。沿 Q 与 bar Q 的线段积分，误差涉及整条线段上的 omega，不是 π，也不是两端任一保存的 posterior。[S3:76–86、340–371]

即使标准 prior 的 π_E=e>0，取一个继续动作 Q_C=0、Emit Q_E=R>0，则
omega_C=(1−e)/[(1−e)+e exp(−eta R)]，
随 R 增大趋近 1。故仅有 π_E≥e 不足以给出 (1−e)L 的继续影响上界。这一反例说明逻辑缺口；实际有界 Q 域可能给更弱、正确的折扣。

若在完整比较 Q 盒中，Q_E∈[l_E,u_E]，继续动作 Q_a∈[l_a,u_a]，且 Emit 有正支持，则

omega_E(Q)≥omega_E,min
=exp(ell_E−eta u_E)/
 [exp(ell_E−eta u_E)+Σ_continue exp(ell_a−eta l_a)]>0。                (14)

若只知归一化 prior π_E≥e、任一 Q_E−Q_a≤W，则可用
omega_E,min≥ e exp(−eta W)/[e exp(−eta W)+1−e]。
该界要求 W、完整比较盒、eta 与 law 都已固定且有效；不能靠单个运行点 posterior 推出。

在这种额外条件下，令 M_h=max_continue,s B_child，则从 (9)、(13) 可得例如
B_h≤(1−omega_E,min)[b_max,h+L_max,h M_h]。                             (15)
更精细可对 Σ_continue omega_a b_a 与 Σ_continue omega_a L_a 各取全盒上确界。式 (15) 是有效的粗界，不声明最紧；若 (14) 未核，则退回 (10)/(12)。

## 7. context CE、费用与候选改善区间

设行 i 的根值为 V_i，固定该 owner 的 row fee r_i；共同外层权重的 log-mass 为 ell^ctx。定义

J=C_eta,ell^ctx((V_i−r_i)_i)，
bar J=C_eta,ell^ctx((bar V_i−r_i)_i)。                                 (16)

同一 ell^ctx 下的 CE 单调且平移等变，所以
|J−bar J|≤max_i B_i。
若保留行区间 a_i≤V_i−bar V_i≤b_i，则还可直接算
C_eta,ell^ctx(bar V−r+a)≤J≤C_eta,ell^ctx(bar V−r+b)；
或用 min_i a_i≤J−bar J≤max_i b_i 的粗界。
已包含在 row fee 或 child value 的费用不可重复扣。若改变计费合同，费用差应另入界，不能称系数漂移收益。

对候选 θ 与基线 0 分别建立
a_theta≤J_theta−bar J_theta≤b_theta，
a_0≤J_0−bar J_0≤b_0，
记内部报告改善 Delta=J_theta−J_0，则

Delta−b_theta+a_0 ≤ bar J_theta−bar J_0 ≤ Delta−a_theta+b_0。           (17)

对称形式为 Delta±(B_theta+B_0)。只有左端严格大于预注册改善门，才由这些前提推出共同参考评价器下的改善。若基线使用的系数恰等于该参考表，且两边数值语义也相同，则基线项可为 0；不能因为它叫 baseline 就将 b_0 设 0。

候选与基线可有不同实际 policy/law；(17) 不要求这两 owner 完全相同，它要求每个 owner 内部的“可变系数/参考系数”成对计算共享自己的完整 tree、law、叶和费用，并且两 owner 使用同一预先规定的参考规则。若只知道同一个 policy 函数而不知道实际状态输入和概率，不能假定概率已固定。

## 8. 外部硬收益 CE 的独立角色

标准外部 CE_eta(X)=−eta^−1 log E[exp(−eta X)]，在固定归一化 law 下同样单调、平移等变、1-Lipschitz：若 ||X−Y||_∞≤epsilon，则 |CE(X)−CE(Y)|≤epsilon。证明由 X−epsilon≤Y≤X+epsilon 及单调/平移得到，不需要小扰动。

仅更换 C0 系数、不改变已保存硬 payoff、路径 law 或费用时，外部 CE 完全不变；但内部递归 NDU 可以变化，如第 4 节反例。因此硬 CE 底线可约束外部风险，不自动保证两个不同内部评价尺的 NDU 改善可比。候选若改变 law，就不能只援引固定 law 的 1-Lipschitz；须单独控制 measure/mass 变化或直接完整重算其外部矩。

S3 的物理 CE 路径与递归 NDU 分离，而且本次冻结入口消费的是连续 qualification 的 gross/moment 输入。本文没有读取新 target，也没有把它当硬质量实证。fresh 编码器只产生公共 embedding，与本数学稿无新交叉科学调用。

## 9. 固定 psi(state) 的两种不同含义

若 state 是有外部语义、经独立校准的物理风险状态，psi 是冻结且校准后的风险规则，state 变化导致系数变化可以是评价合同的一部分。要说“同一偏好”仍须声明这个物理语义、校准范围、何种 state 改变是合法风险改善，以及可操控内部表征是否真代表同一风险量。

若 state 只是生成器可自由改变的内部坐标，固定 psi 的源代码不阻止生成器移动到惩罚更小的坐标。driver_raw 在现有系统是 QVI 输入执行器，不是直接命名的 rho/kappa/A 参数；这不排除它通过状态间接改变系数，也不证明它实际存在无代价操控方向。需要保存完整因果链并使用共同评价器或独立校准依据作区分，不能按变量名决定。

将固定 psi 在每个候选自己的可操控 state 上再算一遍，不会自动实现“冻结参考系数”的诊断。必须说明 reference provider 的输入是否与候选可操控坐标独立，或者明确承认它就是同一个 state-dependent 评价合同。全局常量或基于固定可见外部条件的规则最容易定义跨 owner 的共同尺度；按历史基线节点保存的表则需处理新/碰撞状态，不能把隐藏路径标签引入可部署策略。

## 10. 最小实现选择：离线共同评价器，不改已冻结科学源

首选另立纯研究 shadow evaluator，消费已经保全的完整 tree 输入，而不重跑 encoder、QVI、head 或 codec。它必须显式输入：

1. 完整支持顺序、相同状态/事件 law/两个 increment 原字、动作 log-mass、终端标量、所有费用；
2. 不可变 reference-provider 身份及逐节点输出的 rho/kappa/A；可部署规则必须遵守可见状态一致性；
3. 选定的 saved-word 实数或 IEEE numeric profile、eta、context law 和归一化规则；
4. 共同域、根界 U、d_min、完整矩形单调性、所用 L/b/区间规则；
5. 真实 native/C0 source 与新产生返回的身份、逐调用付费记录。

执行时分别保留原系数估值、共同参考估值和完整 action Q/CE posterior。每次新 coefficient/C0/区间求值先保全完整返回，再做判断。此前日志缺少的参考系数、根或区间不是免费读取；必须单列实际调用、算术与保存费用。失败仍保留完成前缀，不自动替换原值或旧实验状态。

这个设计仅描述下一源码接口，尚未实现、冻结或执行；本稿不授权新 C0 计算。不能复用本轮 Encoder 的执行授权来启动 shadow evaluator。预注册实现可以选：

- 常量 reference coefficients：最直接检验同一惩罚尺下变化，适用范围需与实际物理语义分开；
- 只依赖固定外部可见条件的校准 reference provider：更保留条件风险含义，但需独立数据与校准合同；
- 固定历史基线表：适用于同支持的离线归因；新状态、同状态冲突、缺行均拒绝，不称一般部署 evaluator。

## 11. 数值余项、范围与失败例

本稿给保存字的实数模型条件界。F64 求根、native centered moments、log/exp、CE 归一化、有限矩阵及 retention 不自动得到严格向外误差。若另有每个数值阶段的有效误差 eps，必须进入逐节点 d 和根比较。例如内部两 owner 报告差 D_hat 的各自数值误差为 eps_theta,eps_0，则 (17) 两端还须分别减/加 eps_theta+eps_0；参考求值和域核验误差也必须计入各自对应项，不得重复或漏计。

必须拒绝或另立范围的情形包括：零质量/C=0；Δx 或 law 在成对比较中变化；根或混合点离开共同域；单调性只在端点成立；把 π 当 posterior；对 unnormalized 保存 mass 直接声明概率恒等式；费用放入反解或重复扣；采用候选自己的 state-dependent psi 却声称参考系数固定；以硬 CE 通过替代共同内部效用尺度；将 native returned margin 的点态门冒充全 owner 可达域结论。

当前没有新增系数值、误差数值、实验优势或泛化结果。V1 的错误适用声明已经显式保留；V2 的主要改变是正确匹配原生两点 law 和节点 CE 的数学递归，未修改任何已冻结源或实际编码器任务。
