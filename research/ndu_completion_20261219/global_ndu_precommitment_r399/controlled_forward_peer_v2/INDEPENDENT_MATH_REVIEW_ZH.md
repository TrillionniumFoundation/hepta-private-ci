# Controlled forward process：独立数学审阅与两项显式修订

状态：SOURCE_ONLY，修订后条件接受。仅全文文本审阅及原件保存；0 AST、import、候选、H、模型、provider、solver、旧资格调用；0 普通 Git ref 修改。本文不是实际连续控制或真实多模态部署的验收。

## 1. 原件与修订身份

- 原稿 CONTROLLED_FORWARD_PROCESS_ZH.md：blob a91a88ceda6e2d1cd3bf0ebcaf532b106fa10c6f，7452 B / SHA256 6c022ec16f673bbc0ba97ef926189e6126f198d0246cef3e960f825112bef893，151 行。
- 原发布 commit 78e01432ac5f446e1892a0843750f9baaf215655；本次从后继 cf3f7f36a683f34def57db6a0d65e95582837177 的 research/ndu_completion_20261219/global_ndu_precommitment_r399/ 完整定位、读取。同字针脚与 root 给定值一致。
- 修订稿：blob 4e6a9bb650f86109ba8002cd6faaffa8b74bed37，8526 B / SHA256 b95b64a4f2ef47d53786be434d1ea955fcd3be3f2868416b567da440b5756e9d，167 行。
- 连读相邻 TWO_PARAMETER_CONTROL_ZH.md：blob 50c5386b331588564dcd4dbe11c048cd33dadb6b，11613 B / SHA256 e0e38a1f948e3fdb29cbad8fdefb5e7be2a05f571c43f804a1d2fe6b0779cc40。

原稿完整保留。修订只用三个精确文本替换落实两项前件：确定初态公式的限定与总体初态期望；reset 次数余额及 n→n−1 算子。HJB、两参数目标和残差公式没有改动。

## 2. 两参数 Bellman 接合

以实际净流量 r 和终端联合评分 g 定义 Y=r_tau+g。资源余额 b 约束可行性，不重复从效用扣同一费用。固定共同 eta、lambda 后，
u(y)=y−beta(y−eta)^2/(2lambda)，G=E[u(Y)]+c_lambda，
且
J−G=beta/(2lambda)[delta(lambda−lambda*)²+(eta−mu)²]，
lambda*=sqrt(1+Var(Y)/delta)。

在公共终值支持、beta>=0、delta>0 以及共同可行策略类 Pi 下，该恒等式和参数范围给同一笛卡尔积上的上确界交换。没有 max/min 交换。有限时域期望 Bellman 对延续函数保序且 sup 范数下为 1-Lipschitz；它只用概率权重及相同动作集，不要求 beta(U−L)<=1。即使 u 对 y 非单调，这一延续函数性质仍成立。不能据此声称直接一步方差 F 在任意盒上也保序。

Pi 对可观测历史的可行拼接闭合、增广状态充分、所取可测选择属于 Pi，是得到同一策略类内层值的必要接口。原文已经明确这一点及共享 NN 放松边界。若上确界不取到，应使用 epsilon-最优选择；验证段的“沿达到等号规则取得”只在该规则存在且属于 Pi 时使用。

## 3. 随机初始输入：共同外参数不能逐输入重选

原单状态式 V0(s0,r0,b0)+c_lambda 对确定初态或明确条件于固定 context 的目标正确。若初始输入分布也属于总体 J 的随机性，修订稿加入
sup_pi J(pi)
= sup_(eta,lambda) [ E_nu0 V0^(eta,lambda)(S0,R0,B0)+c_lambda ]。
nu0 是固定输入分布经过同一 encoder 版本后得到的共同初态 law。共同参数位于期望之外；内层策略仍可使用实际已观察初态。

精确反例：无控制，S 公平取 −1,+1，Y=S，beta=delta=1。总体 mu=0、Var=1，故 J=1−sqrt(2)<0。逐输入条件分布却确定，若各自取 eta=S、lambda=1，条件 J=S，平均为0。错误不是条件公式本身，而是把平均条件目标当作总体方差目标。新公式排除了这种偷换。

本例只用代数和 sqrt(2)>1，不需要新平方根或模型运算。它与既有 per-input/population 区分一致，不计作新的连续模型验证。

## 4. reset 次数必须成为可执行状态

仅声明“至多 N 次”不足以约束一个从不读取次数的干预算子。修订稿显式令 b=(b_phys,n)，连续段次数余额不变，干预后进入 n−1；n=0 时禁止 reset。也可等价采用 V^n 与 I V^n= sup V^(n−1)。

有正价值费用的精确反例：无连续运动，z∈{0,1,2}；初态(z,r)=(0,0)，终值 r+z；z<2 时 reset 令 z增加1、r减少1/4，真实策略最多允许一次。合法最优值为3/4。如果同一个 V 和 Xi(t,z,b) 完全不记录剩余次数，V>=IV 会把(0,0)接到(1,−1/4)，再接到(2,−1/2)，迫出3/2。第二次动作不属于原策略类。正价值收费不会自动执行次数限制。

修订后 n=1 只可接到 n=0，第二次 reset 被动作集排除；完整原费用未删除。另一分支——有限预算加每次严格正资源消耗下界——也可界住干预次数，但须逐次实际扣减并保持预算非负。两种机制不能只写在文档中而与动作接口脱节。

## 5. 连续生成元与 QVI 验证方向

原文连续表示令 R、B 为有限变差过程。因此
L^u V=b_theta·grad_z V+(q_theta−c_theta)V_r−k_theta·grad_b V
+1/2 tr(Sigma_theta Sigma_theta^T Dzz V)
正确。真实成本或资源若另有扩散/跳跃，需要扩展相应协方差或跳跃生成元；本文没有宣称所写模型已覆盖它们。

最大化 QVI
max{h−V,V_t+sup_u L^u V,IV−V}=0
给出 V>=h、V>=IV、V_t+L^u V<=0。对每个合法策略，连续段 Itô 取期望给超鞅方向；reset 后价值不增；停止/终端实际收益不超过 V。只要过程留在已定义可行域，局部鞅可取期望，停止/干预次数受控，就可逐段相加得到上界。达到各处等号的可测合法规则给相等。

这是原文明确的光滑条件验证，不是一般粘性解的存在/比较/数值收敛定理。终端是否允许 reset 必须与动作边界一致：若允许，终端障碍要兼容；若不允许，终端关闭该动作。预算边界亦须由真实可行过程和动作集实施。原文“V满足终值及QVI”没有给这些未知边界自动赋值。

修订稿的 n−1 接线让固定次数机制符合上述逐次验证。共同随机性须保留完整协方差；不能只用各模态对角方差替代联合模型。

## 6. 2e_T+(2epsilon+gamma)T 的逐式复核

仅在原文明确限定的无 STOP、无干预、固定确定时域 [0,T] 特例审查。真实内层终值 phi=u(Y)，假定
|V(T)−phi|<=e_T，
|V_t+sup_u L^u V|<=epsilon，
sup_u L^u V−L^pi V<=gamma。
所有界必须覆盖同一真实生成元下全部相关可达域。e_T 的单位是变换后终值 u 的单位，不是未经转换的输出或质量单位。

任意合法策略 a 有 V_t+L^a V<=epsilon；Itô 取期望加末端误差给
E phi^a<=V(0)+epsilon*T+e_T。
选中 pi 有 V_t+L^pi V>=−epsilon−gamma；故
E phi^pi>=V(0)−(epsilon+gamma)*T−e_T。
对第一式在同一 Pi 上取上确界并相减：
sup_a E phi^a−E phi^pi<=2e_T+(2epsilon+gamma)T。

共同 c_lambda 对同参数的策略差抵消。原系数无需修正。若后来加入 STOP/impulse，需要另计障碍/干预残差及实际访问次数，不能把本式直接移植。有限 collocation 点小残差也不能代替全域真生成元前件。没有把近似 kernel、encoder 或机器 FP 误差设为0。

## 7. 外层误差、单位和实现边界

含端点网格的最近参数距离分别至多半个最大网格间距，由间隙恒等式和 lambda>=1，
E_outer<=beta(h_eta²+delta h_lambda²)/8。
同一候选族上，每个内层对原 Pi 的误差<=epsilon_inner，估值误差同时有效且<=E_eval，则投影、求解、两次估值转换给
E_outer+epsilon_inner+2E_eval。
仅有选中点的残差不满足该同时前件；模型变化、未知成本或参数换代也不能继承旧误差。

若实际可部署策略受共享 NN 限制，自由 HJB/DP 的误差不是该受限类的 epsilon_inner。另经公共 H^-1 读出时，argmax 相同并不保证价值误差同单位；仍须共同像域及正斜率下界。

§5 中 training_updates.update、dyadic 门与当前训练模式的实现事实有独立源谱系。本次没有重新读取其完整调用闭包，只审数学接口及其明确限制，未将该段当作真实多模态部署准入。书目是原文背景；本审公式均由上列自给推导复核，不冒称论文已证明本仓实现。

## 8. 最终判定

两项已获 root 接受的修订已直接进入完整正文，而不是只追加免责声明。原151行稿、后继167行稿、三个精确替换和统一差分全部保留。限定范围内没有剩余确定数学阻断。该接受是 SOURCE_ONLY 条件数学接受；没有启动原33/133/full54/embedding资格，亦没有产生新的模型、策略或连续过程实际 PASS。
