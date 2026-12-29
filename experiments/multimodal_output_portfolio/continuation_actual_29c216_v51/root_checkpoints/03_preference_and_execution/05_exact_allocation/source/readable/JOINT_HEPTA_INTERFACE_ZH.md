# J1：共同事件、两个真实联合 child 的最小桥接设计

本文件是下一代码片的具体接口设计，**J1尚未实现或执行**。本包可执行入口只做六个合成有理方程。旧max2、GC、三臂、迭代J和FULL94源不改变；不得用本包有理核验PASS替代J1接线资格。

## 1. 现有代码已经做到什么

`S2_ld_current.original.py:physics_after_event`从当前parent的四个400状态数组复制出初态，在选定mode/sign上调用旧`_drive`，真实走16次`q.step`并重建cache。`carried_parent`把前一raw/output原对象带到新物理cache；`adopt_flow`再接实际ActiveStep返回。它不是每步reset到最初root.state。这条真实continuation值得直接复用。

但该入口的physics identity、path和validate均只认一个mode/sign；`S9_am_step.original.py`虽支持一个cache上多active候选，旧调用仍先由单mode决定整个物理child。`S12_modal_native_adapter.original.py:forward`还明确要求path为空、action属于1..4。给多个旧action的C0求和既没有产生一个共同物理状态，也没有定义共享噪声的联合风险，不能充当J1。

原`modal_execution._drive`的实际公式是

\[
o_m^\epsilon=\mathrm{OFFSET}\tanh(d_m+\epsilon\mathrm{DELTA}),
\qquad D_m^\epsilon=e+o_m^\epsilon,
\tag{J1.1}
\]

其中e为固定encoded五维输入，d为owner的四个drive_raw向量。原事件模板为(1,1,2,2)。J1首版不把四个不同p事后平均；它预先固定一个共同模板1，在当前parent的同一actor特征上调用一次原kernel得到一个p。这个选择建立了新的共同事件模型，不能冒称旧四action联合分布的估计。

## 2. 最小控制与forward ABI

建议首个可资格片固定mask=15、duration=1、同一已准入parent/owner，控制为四个raw-flow gain兼drive权重r。域明确为原ActiveStep允许的 \([1/64,63/64]^4\)，另可加 \(\sum r_i\le1\) 的控制幅度约束。六个合成案的0/1边界不直接传入这个API。后续真skip需要独立mask枚举和整块费用；不能把正active且趋零的r视为免费skip。

新的joint drive定义为

\[
D^\epsilon=e+\sum_{m=0}^3r_mo_m^\epsilon,
\quad \epsilon\in\{-1,+1\}.
\tag{J1.2}
\]

因此encoded只加一次。它不是四个物理末态平均，也不是相加四个旧净收益。每个sign都从**同一个当前parent状态**独立走16次q.step，得到一个物理state和一个composed cache。该sign的四个candidate都从这一个cache生成，随后原ActiveStep以gains=r、duration=1进行四raw/output流；inactive扩展仍需raw/output两类identity carry。两个sign组成一个joint two-child。

在同一parent下p固定，drive的精确条件协方差是
\(pq\,[\sum_m r_m(o_m^+-o_m^-)] [\sum_m r_m(o_m^+-o_m^-)]^\top\)，
包含跨模态交叉项且秩至多1。这是共享事件带来的真实耦合；经过非线性物理/codec后，
不能据此把最终Hamiltonian自动认作凹二次，也不能把这个两原子参考时钟改称Brownian极限。

新接口必须是独立版本，例如 `JointSharedEventStep.forward`，以下字段是拟定的新契约，绝不声称旧源码已有这个函数：

| 输入/返回 | 必须完整绑定的字段 |
|---|---|
| fixed owners | base/actuator/kernel/critic、packet、encoded输入及其F ticket、来源MF |
| current parent | physical四数组、composed cache、四raw、四output、path/depth、前驱ACK与identity |
| control | mask=15、r四词、duration词、共同law_template=1、gain域、幅度预算 |
| resource state | 已付prefix、剩余whole-candidate/q-step/标量等计数、剩余现金、剩余决定数；不能用gain缩小实际计算量 |
| common law | actor完整返回、kernel原返回、p及q词、两个increment词、shared-event schema与conditioning digest |
| each child | sign、四offset和joint-drive返回、16step完整trace、末state/cache、原parent carry、四candidate/flow、完整输出与durable ACK |
| joint return | 两child顺序、parent/control/law关联、实际保全计数、每项收费位置、native新handle或明确未求C0 |

先保全joint请求，再计算actor/law；为每个sign保全完整输入和返回。两child不能共享被突变的q.State；两者的initial完整词必须同一parent。旧`validate_physics`不能靠改label直接接纳joint，需新validator核(J1.2)及共同law身份，并保留原trace/cache完整逐字门。

## 3. 一个C0，不是四个C0相加

给定两联合child的合法续值 \(u_-,u_+\)，沿原单位参考时钟定义

\[
q=1-p,\quad x_-=-\sqrt{p/q},\quad x_+=\sqrt{q/p},\quad
\bar u=q u_-+p u_+,\quad z=(u_+-u_-)/(x_+-x_-).
\tag{J1.3}
\]

实际native仍执行原6词输入的真实归一/协方差计算，不能把算得的C强设1；实数公式只说明同一两原子law的代数。q的wire词必须是实际RN64(1−p)，p在原内点域，x跨零，u在原续值盒。保留full 13-primal/8-adjoint字段及完整同tape关联，不能伪造或reset live handle。

在原位置求一个

\[
(1+\rho)y+\kappa y^3=\bar u-A\tanh^2z,
\qquad Q_{\rm joint}=y-c_{\rm current}.
\tag{J1.4}
\]

终端费仍进入各child续值，current/dynamic费仍在逆函数外，critic费仍按明确决策入口收一次。ρ/κ/A从当前parent的原full-state偏好映射取得一次。state固定的同点r对照中这个parent映射自然相同；若后续训练W改变初态，ψ链与其偏好语义必须重新显式纳入，不能以“函数源码固定”声称外部偏好值固定。

式(J1.3)—(J1.4)说明实数模型。若执行原F64算术，`1.0+rho`的实际RN系数词、
sqrt/tanh/cubic返回及全部中间量必须照实保存；不据实数恒等式冒称所有IEEE中间词相同。

旧host adapter的root-only/action1..4 conditioning不支持joint path。新host binding需至少增加joint schema、parent identity、mask、四control词、共同law模板和实际费用/resource identity；原worker若仅消费conditioning digest，可保留其数值wire但必须声明新host来源和新digest语义。不得把mask15伪装成旧action1。数值算子资格不自动证明这个新绑定。

递归有效性仍要原ContinuationBox与whole-box单调余量等门，而非仅一个点的child bar正性。当前已准入父profile有A/ρ/续值盒和pullback正性限制，不能凭一般扩展域反例断言其原八个C0有负伴随。若新joint输出违反盒或单调门，拒绝；不扩盒、clip或把失败当旧源错误。

## 4. 完整VJP的两条r路径及只一次ψ

固定mask、固定支持、同点合法光滑部分的drive局部导数为

\[
\bar r_m^{\rm drive}=\sum_\epsilon\bar D^\epsilon\cdot o_m^\epsilon,\quad
\bar d_m=\sum_\epsilon r_m\mathrm{OFFSET}\,
\operatorname{sech}^2(d_m+\epsilon\mathrm{DELTA})\odot\bar D^\epsilon,
\quad \bar e^{\rm drive}=\bar D^-+\bar D^+.
\tag{J1.5}
\]

这些bar已含两child上游NDU权重，不能再乘一次q/p。每sign另有原raw-flow对gain r的bar，最终 \(\bar r=\bar r^{drive}+\bar r^{flow}\)。省略任一路都不是真正同图导数。

反向次序必须是：joint C0实际VJP→两个child续值seed→真实续值定义的输出端/概率路径→两ActiveStep完整raw/output反传→每sign四candidate的feature bar求和后一次readout→各16step物理trace→joint-drive→共同parent。直接physical/raw/output carry与cache链也要相加。共同law的p bar要接原kernel/actor；native原始q/p独立权重bar与increment的p导数同时沿实际adapter合成，不能只取weight_plus。最后一次把parent的完整ψ系数bar加到相同full-state入口。共享参数跨两个sign与所有active模态求和，但原一次消费tape不能反复读取作多次逆向。

hard codec/argmax没有光滑导数。三种合法范围必须分别标记：固定硬表的条件伴随仅可生成proposal；局部输出胞元不变的结构证明可支持该邻域内的条件链；真实有限输出律则需风险倾斜的概率/score项及可能的pathwise项完整相接。它们都不能仅靠重命名tape成为完整hard梯度。新owner改变后须完整新图重新生成输出和硬评分，再按预定J准则验收；H是报告项或另行声明的约束。

### 4.1 当前C0究竟何时给出凹的局部配置目标

固定同一个parent、p、increment span、a=1+ρ的选定系数语义、κ和A，并固定mask内现金费。
设 \(h(z)=\tanh^2z\)，\(C(r)=\mu(r)-Ah(z(r))\)，\(ay+\kappa y^3=C(r)\)，
\(D=a+3\kappa y^2>0\)。在确实可微的续值/输出律域内，隐式求导得

\[
\nabla y=\nabla C/D,\qquad
\nabla^2y=\nabla^2C/D-6\kappa y\,\nabla C\nabla C^\top/D^3,
\tag{J1.6}
\]
\[
\nabla^2C=\nabla^2\mu-A\{h''(z)\nabla z\nabla z^\top+h'(z)\nabla^2z\},
\quad h'=2t(1-t^2),\quad h''=2(1-t^2)(1-3t^2),\ t=\tanh z.
\tag{J1.7}
\]

所以“A非负、有共同噪声”本身不保证凹性。一个可检的充分域是：μ凹、z仿射、
\(|\tanh z|\le1/\sqrt3\)、A≥0、κ≥0、y≥0，且a>0；此时两项均负半定。
若y<0或跨越h''变号区域，要检查完整(J1.6)，不能沿用这个充分条件。
若z=0、\(\nabla^2\mu=-L\)、\(\nabla z=b\)，则局部负Hessian是
\[
M_{\rm local}=(L+2Abb^\top)/D+6\kappa y\,\nabla\mu\nabla\mu^\top/D^3.
\tag{J1.8}
\]
共同两原子risk只提供rank-one项；无L时即使再有cubic项，也至多rank-two，不能自动在
四维配置或三维活动预算切空间上严格凹。要有唯一内部joint配置，还须切向正曲率和内部KKT可行。
收益差、界限或方向不可辨识都可能使最优落到边界或退化。这直接对应本包六案覆盖的不同现象。

这里的g/M必须来自同一个真实光滑续值定义或明确代理；固定硬payoff表不会凭(J1.6)产生
缺失的generator内容导数。若只用局部Taylor代理，其全局二次最优并不等于实际C0全域最优，
必须保留余项/信赖域或完整真实端点验收。费用若在固定mask内不依赖r，其导数为0；
跨mask的整块价跳变须由外层离散选择处理，不能作为光滑零费用导数。

## 5. 费用与真正compute allocation的边界

上述r是**drive/raw-flow gain控制**。每个sign依然计算四个完整candidate；把r缩小不会减少这四次计算。原parent的准备/四root head成本已经实际发生，不能扣回；共享actor/kernel一次、32个q.step、两个composed、八whole candidate、八exp及八expm1、实际codec/保全/反向各自计数。只可按执行图证实的共享部分去重，不能把未采用的candidate tanh称未计算。

纯有理QP的 \(c^\top r\le B\) 是其方程中的线性资源约束，并不是现有MM4计算费用的硬件标定。J1应另保留实际whole-block预算和冻结规范现金账。要使r成为真正的可分配算力rate，必须新增可中止/可分片的真实生成工作单元、rate→漂移/扩散和成本的因果模型，再做完整反向与资源核验；本包没有这一实现。

一个明确可冻结的**一续步**定价选择是：沿原P=1/2000、原F64词所代表的emit费E和refine费R，
令G=`fees.static_total[15]−E`。单次critic付P；若paid，动态入口付P、共享物理refine付R、
四whole flow付4P，最终emit付E。Stop总现金G+P+E，paid路径总现金G+P+P+R+4P+E。
建议数值位置为 \(u_\epsilon=h_\epsilon-E-4P\)，joint score为
\(F^{-1}(\bar u-A\tanh^2 z)-R-P-G-P\)；Stop score为 \(h_{stop}-E-G-P\)。
这是新joint规范费用的明确选择，不把物理refine收四次，也不把四flow藏进gain比例；
各项仍需完整运行账单独统计。它不是旧四action score之和。若扩展为两paid，必须另封每步费用与末端E仅一次的递归合同，
不能对每个child再扣全历史G或在每层重复emit。本页不预先批准该扩展。

最小J1同点离线一次forward的新增主计算是两个sign、共32ticks、两个cache、8candidate；若只取J一次反向，则8candidate PB、两child各一次readout PB、两physical trace PB，以及一个C0 LINEARIZE/VJP配对。原native会话另有HELLO/CLOSE，不能在账里消失。actor/初始化/所有head及typed保全仍须从真实新caller数出完整数量，这些主项不是完整normal预算；因此这里没有J1实际normal或可启动资源承诺。

在线只生成被采样sign，离线枚举两sign的费用与wall并不相同。有限整数sampler需对准同一条件law、time/stop/event和预算状态，保留机器CDF与理想law误差；完整两child图不是惰性部署证据。动作控制从categorical mode改为联合r，也要重建可见信息策略和critic，而非仍采单mode却宣称联合portfolio。

## 6. 可检验出口与尚缺的实现

先做一个完整固定mask、固定parent、两个control点的J1源实现，再冻结真实调用/记录矩阵；校验两child同parent、真实共同drive、全数值域/费用/路径和一次反向。其源版本必须与旧single-active隔离。局部二次g/M可由显式模型假设给出，或仅作为proposal代理；若矩阵未识别，不能把合成g/M移植为真实最优配置。

后续控制改进定理需要同一真实joint动力学、固定外部效用约定、预算充分状态、可行可见信息策略、续值单调及适当Bellman条件。神经共享参数对多个状态的同时可实现性仍是额外限制。即使局部Hamiltonian精确最大，也只有在这些条件及正确值函数/误差门成立时才接近动态最优结论。本包六案只核验有限二次分配求解器，解决其中最小的可执行部件。
