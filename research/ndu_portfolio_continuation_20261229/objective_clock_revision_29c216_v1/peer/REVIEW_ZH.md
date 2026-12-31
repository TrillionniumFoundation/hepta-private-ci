# 效用零点与等待激励：独立数学复核

## 1. 结论、唯一身份与范围

结论为 **ADMIT_CONDITIONAL_PAPER_THEOREM**。最终稿的两项已确认问题已按明确条件关闭，没有剩余确定必须修改项。本结论是纸面定理及其来源对应的审查，不是新目标的运行、训练或性能准入。

唯一正文为作者另存的 UTILITY_ORIGIN_AND_WAITING_FINAL_ZH.md：9391 字节，SHA256 4cbe8c7830f9387a19e3f95d401cb8c2a2ebcd45c45d5e8468793f13951607c7。旧正文为 8462 字节，SHA256 4b8d07586ac8988c8feeff15ee0aa00e5e64567fd2fd190362e255b48109ab58；旧文未覆盖。EXACT_PEER_REVISION.json 为 4278 字节，SHA256 fd24b1f277cac7a1cf731ddc5efd40e2c1eb1f0067df86c59695da34b03b39ed。逐字重建确认仅四处替换，其余字节相同。

本报告使用本地最终原件。作者提供的最终 Git identity 尚未通过 create/fetch；当前 Git API 限流，不能把预先计算的 identity 当作已上传原件。三份已引用父文的完整 Git 读取原文在限流前取得并随读集保留。此次没有运行数学程序、项目函数、H、云任务，没有修改作者源，也没有执行 Git 写入。

## 2. 两项发现与精确关闭

### OC-B01：动作可行性与费用相同，不足以转移续程价值

旧 §3 只要求等待前后当前 raw、信息、外生环境不变，并允许在当前执行等待后的动作策略、未来费用不更高。它没有排除内部工作状态改变未来输出，也没有保证完整条件续程 law、风险参数和终端质量的关系。

一个有限确定性反例是：当前节点 s0 的 raw=0、信息平凡，Stop 值为 0；动作 a 当下合法且免费，但到达质量 0 的终端。等待支付 1/4，进入 raw 仍为 0、信息仍平凡的 s1；内部 ready 从 0 变为 1，同名动作 a 仍免费，但此时到达质量 1。取 gamma=1、beta=0。等待后的 a→Stop 策略可以按同动作名及同未来费用映射到当前，却只有 U=0，而等待后的 V=1。当前 W=0，等待值为 3/4。有限 rank 可设为 s0:2、s1:1、终端:0；没有无限循环或未来信息偷看。

最终 §3 的第一、证明及范围三段加入 adapted 的完整条件树转移：当前信息可测；保留名义联合 law、h/beta/gamma、可见信息结构及全部可行性；终端质量不降；未来逐项费用不升，或另证相应逐层支配。ready flag 反例被显式保留为不满足条件的情形。由这些条件才能逐层推出 U_i≥V_i。**此项在最终稿关闭。**

### OC-B02：漏项的判断必须以真实参数依赖为前提

旧 §5 对遗漏 law 或 origin 梯度的表述过强。反例：p=(1/2,1/2) 为固定经验概率，beta=0，v(theta)=(theta,0)，origin 与参数无关，则 J(theta)=theta/2，完整导数为 1/2，完全由 value 路径给出；law 项本来就是零。

最终 §5 改为按实际依赖保留链式项，明确固定经验 p、独立 origin 的对应导数为零，并不把这个特例套到共享 theta 模型。**此项在最终稿关闭。**

这里需按“对应项”逐项理解：固定 p 使 law 项为零；独立 origin 只使 origin 项为零。独立 origin 本身不能消去一个仍可训练的 law。例如 beta=0、v=(1,0)、p(theta)=((1+theta)/2,(1-theta)/2)、origin 常数时，J=(1+theta)/2，导数仍有 1/2 的 law 项。最终前一句已要求保留实际依赖，因而这属于后继接口应明确的解释条件，不新增作者必修项。

## 3. 无操作反例与费用时序

原立即 Stop 为 S=-1-P。一次等待前费 P，等待后费 P，随后 Stop 费 P，故
W=-P+gamma(-1-2P)。
S 与 W 的精确差为
W-S=1-gamma-2gamma P。

gamma=4/5、P=1/2000 时，差为 249/1250>0。前置 P 与立即 Stop 路径的 P 在作差时抵消，结果没有漏计费用。所有 continuation 原子相同，G+ 的常数保持使 h、beta 不影响这个例子。

这是目标本身的停止时机偏好。它不等于求值器错误，也不证明质量改善。按同一费用取 gamma=1，差变为 -2P=-1/1000；改用终端质量 R=0、保留 gamma=4/5，差为 -2gamma P=-1/1250。这些是纸面有理式，不是新运行记录。

## 4. 效用常数平移的等价变换

假设图、动作、名义 law、gamma 和所有后置/Reset/Stop 费用保持相同，所有终端质量统一加 C，并令每个 Flow 的
c_pre'=c_pre-(1-gamma)C。

则对任意同节点子值 V：
T'_Flow(V+C)
=-c_pre+(1-gamma)C+gamma[G(p,V-c_post)+C]
=T_Flow(V)+C。
Stop 和 Reset 也都恰加 C。有限 rank 归纳给出每个固定策略的值平移 C；逐动作取 max 仍平移 C，所以动作排序和并列关系全部保留。固定且归一的外部 mu 下，根 setup 费不变，根目标也平移 C。

此变换可能让前置费用为负，因而不能自动继承原非负费用不变盒、资源费用语义或原输入合法性。它保留原等待偏好，不是其修复。只改变终端零点而不补偿前费通常改变最优策略；这正是新目标，需要独立身份。

可执行后继应把“非负费域内的等价性检查”和“域外负补贴拒绝检查”分开。例如原前费 P 时取小 C=P，补偿前费为 gamma P≥0，适合原非负费 schema；大 C 使前费负时，应在旧 profile 下明确拒绝，或另立允许 signed fee 的纯代数合同，不能悄然通过。

## 5. 完整可转移条件下的等待支配

最终稿的转移假设足以作有限 rank 归纳：

- Stop：转移终端质量不降，停止费不升，故转移值不低。
- Reset：转移子值不低，Reset 费用不升，故净值不低。
- Flow：同名义 law、h/beta/gamma，逐分支子值不低、后费不升，前费不升；由 G+ 保序及 gamma≥0，转移值不低。

因此对每一等待分支 i 的给定 continuation，都有当前可执行转移策略的 U_i≥V_i。令 W 为这有限组 U_i 与当前 Stop 的最大值。选择一个达到 W 的策略只使用当前信息和已确定的策略值，不能先观察真实等待分支后再选；有限动作和固定 tie rule 给出所需可测选择。维持完整可观察条件树是关键，不能把未来观察后才成立的条件 law 当作当前已经可实现的 law。

于是每个 V_i-c_post_i≤W-c_min。gamma=1 时，
V_wait≤W-c_pre-c_min。
正的费用和给出严格支配；等于零只给弱支配。

这里并未证明实际 Q4 的某个动作确实可转移；后继必须提供针对该动作和续程的映射或支配证据。原 Reset 可改变工作状态，不被此定理自动判无用。

无限策略类只能先用 sup 表述。若正裕量存在，可选择足够小 epsilon 的当前可行策略得到严格支配，但不能在未证取得时称有 exact maximizer。最终稿已说明这一限制。

## 6. gamma=1 的有限性与原 clock 接口

当前合同同时限制 Flow 层数 n 和 Reset fuel k，rank=2n+k 沿全部非 Stop 边严格下降。有限图可以直接逆拓扑求值；gamma=1 不需要压缩映射。终端 Reset 也必须降 fuel、支付真实 Reset 费用，并保持原“不额外加一次 Flow 折扣”的语义。

不能将“有限 fuel”脱离 Flow horizon 使用。一个状态、gamma=1、免费 Flow 自环、Stop=0 的 Bellman 式 V=max(0,V) 有任意 V≥0 的解；有限 Reset fuel 并不排除这种循环。最终稿先明确本项目的 rank，再拒绝无限循环的自动收敛，结论正确。

原 c76f 的 clock 是 gamma=(1+rho h)^(-1)，h=1/4、rho=1 给 gamma=4/5。若后继保持 h>0 而改 gamma=1，必须在新输入/算子中明确 rho=0，或声明新的 clock 参数关系；不能只改一个显示字段而继续沿用 rho=1 的旧合同。beta、h、物理步长和费用的其它联系也要显式固定。

## 7. 非负质量与 Stop 费判据

设 R≥0，当前可 Stop，0≤c_stop≤C_stop，因此 W≥-C_stop。可转移支配继续给出
V_wait≤-c_pre+gamma(W-c_min)。
相减并使用 0≤gamma≤1，
V_wait-W
≤-c_pre-gamma c_min-(1-gamma)W
≤-c_pre-gamma c_min+(1-gamma)C_stop。

所以作者的充分条件
c_pre+gamma c_min≥(1-gamma)C_stop
给弱支配，严格大于给严格支配，符号正确。固定 P>0、c_pre=C_stop=P、0<gamma≤1 时，仅前费已有 gamma P>0 的余量；作者只声明弱条件且强调 gamma<1 余量是保守表述，并非错误。

R 非负本身不够。R=0、Stop 费 P、等待前后费都为 0、gamma<1 时，等待仍比立即 Stop 高 (1-gamma)P。新判据排除了这个例子。

## 8. 名义质量、实际费用与风险溢价的完整分解

固定同一 own 策略、同一参数端点、完整条件名义 law p 与归一外部 mu。令 j 为事件之前已经发生的 Flow 次数。精确折扣费用应为：

- 外部 setup 费在根支付一次；
- Flow 前置费乘 gamma^j；
- 该 Flow 后置费乘 gamma^(j+1)；
- Reset 费乘 gamma^j；
- 最终 Stop 费乘 gamma^N。

Reset 不增加 N。随机后费、重复 child 必须逐原子保留费用标签；不能只按 child 合并而丢失差异。

beta=0 的递推按条件期望展开给
J_0=E[gamma^N g]-E[F_disc]。
概率约束 G+ 中名义 p 可行且风险惩罚为零，所以 G+≤名义均值。结合保序有限归纳，同一策略下 J_beta≤J_0。因而
RiskPremium=J_0-J_beta≥0，
J_beta=E[gamma^N g]-E[F_disc]-RiskPremium。
这是同策略、同端点的恒等式，不是把不同目标各自的最优策略拼接在一起。

另有适合独立 saved reader 的逐点核对式。选中 Flow 节点处令
v_i=V_beta,child_i-c_post_i，
delta_s=sum_i p_i v_i-G_beta(p,v)≥0，
D_s=V_0,s-V_beta,s。
则
D_s=gamma sum_i p_i D_child_i+gamma delta_s。
Reset 上 D 等于子 D，Stop 上 D=0，外部 setup 在差中抵消。故根风险溢价等于按名义到达概率加权的各 Flow 局部 delta，折扣为 gamma^(j+1)。这里 delta 要在 beta 自身子值上计算；用 beta0 子值会改变恒等式。到达权重是名义 p，不是风险倾斜 q。

当 g=R-C 时，作者的 -C Delta E[gamma^N] 项正确。它是目标变化的一个分量，不代表总目标必升。N 的均值不能代替 E[gamma^N]：旧 N恒1，新 P(N=0)=9/20、P(N=2)=11/20，在 gamma=4/5 时新 EN=11/10 大于旧 1，但新 E[gamma^N]=401/500 反而大于旧 4/5。应保存完整有限 N 分布或直接精确 E[gamma^N]。该例仅说明统计量区别，不声称是当前 Q4 的实际分布。

改变 clock、origin、policy 或目标后必须重算相应 G+、风险溢价和区间，不能沿用旧结果的数值标签。未折扣质量上升、折扣目标上升及风险/费用折中应分别报告。

## 9. 与三份原始依据的连接

已完整读取固定 c76f 合同、115b 正支持证明、d09c own oracle，完整原字及原 Git 返回封套随本报告保留。

固定合同使用外部 mu=(1/2,1/2)、固定 13 参数点、同一物理图和 own Q4 策略。gamma=4/5、h=1/4、rho=1、beta=1/2、P=1/2000；Flow/Reset/Stop 费用在原发生位置支付。theta 对 origin、条件 sampler 与 exposure 的路径不同，不能把共享 theta 下的 law 路径当固定经验概率消去。Reset 的 origin 随同 theta，而 raw/history/budget/n 按原合同继承。

全盒正支持证明的某些不等式使用 0<gamma≤1，因此可为 gamma=1 后继重新写相同形式的源级界；它不自动授予新目标数值、实际 source identity 或梯度资格。own oracle 仍绑定原 clock；不能仅换名字引用为新目标 oracle。

本文讨论的是目标设计，不能升级成 hard max 并列处的普通可微性、真实 encoder 的全局最优或预测 law 已校准。固定 p 情形的 value-only 训练合法；预测器 p 可训练时，最大化 utility 也不替代独立数据校准。

## 10. 可执行后继建议（未执行）

建议先做一份小型精确语义合同，然后再接大图的新目标身份。

第一阶段只需独立保存有理输入和完整预期关系：原正等待反例；gamma=1 的付费弱/严格支配；非负质量与 Stop 判据；免费等待加正 Stop 费的失败边界；域内常数补偿等价；负补贴在旧 schema 的拒绝；ready flag 和新增信息使 transfer 不成立的反例；beta0 名义分解；非恒定风险行的根差与局部风险累积一致性。负例不得只留摘要。没有为这份建议执行程序，也没有分配预算或填 actual。

第二阶段另立 gamma=1/rho=0 的完整 operator identity，保留原物理 source、13 点、请求权重、策略与费用。旧 gamma=4/5 目标作为明确的另一个比较对象，不能混用 acceptance。新目标应保存：

1. 每端点、每策略的参数、clock、目标零点、费用语义与来源 pins；
2. 全 own 值及独立区间、需要时的 optimal 包络；
3. nominal 未折扣/折扣质量、按类分项的未折扣/折扣费用；
4. N 的完整分布或 E[gamma^N]、J0、Jbeta、RiskPremium 与逐点 delta；
5. 同新目标下 lower(new own)>upper(current own) 的严格门；
6. 物理质量改善的独立区间或 UNKNOWN，不能用 paid objective 改善替代；
7. 若计算梯度，明确所有实际参数路径、branch 条件与不同数学计算路径的核对，不把 FD 当真梯度定义。

当前 oracle 表也不能自动称在线无 target 的 actor。上述建议不修改现有 c76f 或八图实际，不重新执行旧实验。

## 11. 完整保存与审查边界

本包保存旧稿、最终稿、四处精确替换原件、三份完整父文、全部已有工具原返回、读集、反例、后继草案与元数据核验。元数据脚本只检查文本长度/hash、替换关系、ZIP 成员 CRC/EOF 和原件完整性，不运行候选数学。

两处最初发现及旧稿保持原字；最终结论只绑定本报告列出的 SHA256。最终文本已读取、增量已核实，不意味着最终 Git blob 已上传。新目标 actual=null，root execution approval=null。
