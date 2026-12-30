# 四模态有限树：83 子图、818 全图与可检查前沿界

状态：条件数学推导与 source-only 原件合同。未运行模型、law、solver、codec、保存读取器或 H；未改 frozen 78761df08d2668f37f2f179990d93bfb8caa6df5b41f755a0c17840827c680fb。原实现和所有新 actual 分开。本稿的完整树前提是所比较的有限转移有定义、hard quality 在声明范围；未知分支没有因此取得机器执行成功资格。

## 1. 固定同一个参数点、信息状态与费用

首先固定同一 W、输入、head、kernel、原费用词、完整历史和来源。不同 W 的实际概率、state 和值不能混用。份额固定为四个 1/4；这不是本轮连续 allocation 优化。16 原子的 law 顺序为 T,A,I,V，实际 actuator 顺序为 T,I,A,V。

节点 i 的状态必须包含当前400物理词、cache、raw/output、history、flow余量 t、reset余量 k、cash b、entry_paid、row/root身份。不能仅凭相同latent或概率合并两个history。p_i 是该完整历史下声明的条件联合律。跨分支共享 W 或共享外生变量不要求分支独立；若外生变量有持续记忆，其已知信息/后验必须进入历史，p_i 必须是相应条件律。这个有限模型定义不等于已证明真实世界的状态充分性。

写 B=1/16，P=1/2000，d_i=P·1_{t>0}，e 为原 emit 词的有理提升，f=refine+4P，r=P，ι_i=P·1_{entry未付}，α=5/4，γ=4/5。H_i∈[0,1] 为节点真实 hard_joint。完整矩形控制值满足

\[
F_i^*=-d_i+\max\left\{
H_i-e,\quad
\frac{G_{1/4,1/2}(p_i,(F_j^*)_{j\in flow(i)})-f}{\alpha}-\iota_i,\quad
F_{reset(i)}^*-r
\right\},
\]

只保留现金和fuel允许的动作。t=0只有Stop，不允许terminal reset。root公共项单独计为 V_r=F_{root,r}−c_root,r。初始

\[
U=G_{1/2,1/4}(\nu_\theta,(V_0,V_1)).
\]

在本稿同θ子图/全图比较中，ν相同。它仍是7876定义内的两请求参考权重，不是固定外部任务分布μ。

flow 后 b'=b−d_i−f−ι_i、t'=t−1；reset后 b'=b−d_i−r、k'=k−1。两者均保留后继Stop的现金。cash只约束可行性，不得在这些费用之外再扣一次。该包实际inverse是线性α=5/4，没有logcosh项；若采用 F_h=(1+hρ)y+hλlogcosh y 的记号，则此flow h=1/4下为ρ=1、λ=0。reset不乘γ，initial inverse为恒等。

## 2. 三种不同的最优值与可行类包含

全部现金允许时，节点上界满足

\[
N(0,k)=1,\quad N(t,0)=1+16N(t-1,0),\quad
N(t,1)=1+16N(t-1,1)+N(t,0).
\]

故 N(2,1)=818，flow decisions50、物理边800、reset17。现金屏蔽只会减少该上界。2t+k沿每个flow/reset严格下降；terminal禁止reset，所以逆拓扑归纳有效。

7876固定子图：root不reset；第一层16结果全部保留；仅第一原子0或15允许第二flow及reset后第二flow，其余第一层强制Stop。计数为1+16+2·16+2·(1+16)=83，flow5、物理边80、reset2。删的是动作，不能删随机事件并重新归一化概率。

定义Π_rect为所有完整可见历史上可分别选合法动作的非预见有限表策略；Π_83,rect再受上述mask限制。它们的矩形拼接性质给出Bellman等式，且Π_83,rect⊆Π_rect，因此 F_83,rect*≤F_full,rect*，U_83,rect*≤U_full,rect*。

**这不能直接替换为一个共享actor类Π_Θ。** 只有full类允许同一个actor加这份状态相关mask/Stop扩展，或另有实现性证明，83图策略才自动是full actor类的可行策略。如果full actor没有该mask接口，强制Stop相当于增加控制器能力；83 masked值甚至可以高于full unmasked actor类的最优值。跨状态拼接不同θ所得的表不能作为同一actor的lower。

固定W后，矩形Bellman可作为shared actor的松弛upper，但逐状态argmax不自动可实现。真正actor lower须来自同owner、同参数、完整可见输入/mask的实际推理记录或覆盖完整有限状态的严格实现证明。当前7876本身是离线hard-oracle表选择，不是该证明。

还须区分7876的own-policy区间与83 optimal区间。它按动作lower最大选自己的策略，并沿自己的child-policy组合值；此为可行表策略，但不证明true argmax。不能把这些own-policy Q.upper的最大值直接改名为83 optimal upper。若要后者，应利用全部83保存hard/law原件，另作所有动作、所有child-optimal-upper的逆拓扑backup；不需新增physical/codec，但属于明确的纯保存算术后继。

## 3. cash值盒、两种risk常数及reset域

对任意合法策略归纳有 F_i^π∈[−b_i,1]。Stop由b_i≥d_i+e和H_i≥0成立。reset有
\[
F_R-r-d_i\ge-b_R-r-d_i=-b_i.
\]
flow child现金相同，monotone/cash-additive给G≥−b'，故
\[
\frac{-b'-f}{\alpha}-\iota_i-d_i+b_i
=(b_i-d_i-\iota_i)(1-1/\alpha)\ge0.
\]
三动作upper逐项≤1。root可用cash为B−c_root，故扣公共项后仍 V_r∈K=[−1/16,1]。同一盒也适用于最优值；reset不是把lower移出K而继续假定单调。

令D=17/16。对正p与v∈K，μ=p·v，S=√(1+Var_p(v)/h)，
\[
G_0=\mu-h\beta(S-1),\qquad
q_j=\partial_{v_j}G_0=p_j[1-\beta(v_j-\mu)/S],\quad\sum_jq_j=1.
\]

|v_j−μ|≤D、S≥1；βD<1保证全盒q>0，故在此域G+=G0，monotone、cash-additive和L∞ 1-Lipschitz均可沿K内线段积分证明。

| 层 | 实际risk表达 | q_j/p_j全盒界 | 外层折扣 |
|---|---|---|---|
| flow | μ−(√(1+4Var)−1)/8 | [15/32,49/32] | γ=4/5 |
| initial | μ−(√(1+2Var)−1)/8 | [47/64,81/64] | 1 |
| reset | 后继值−P | 无risk权重 | 1 |

特别地，父消息给出的p_j[1−(v_j−μ)/(4√(1+2Var))]与47/64、81/64是**initial**的正确常数，不能用于此源的flow。原费用及α不改变该层G本身的导数，但flow输出再乘4/5。

所有被代入G0的预测/区间端点须在已证明盒中；与真实值域作交集为空应拒绝，不能强行clip不合格观测后称真。全域G+另有定理，但不能以它替代盒内G0实现的域门。

## 4. 未展开分支的可检查上下包络

partial expansion须保存full action规范、已观察节点/边以及不重叠frontier：每个未知子树有唯一parent/action/atom。未知hard/state/law均标observed=false，不填伪actual。

### 4.1 下界必须对应真正可行策略

给定π及其owner/完整动作记录，若它在frontier采用事先允许的Stop fallback，可用 l_i^π=−d_i−e≤H_i−d_i−e；有实际hard原件时替换为其合法lower。这不是宣称未生成hard已经测量。

向上只沿π的实际动作组合：Stop用hard lower，flow用G+(p,child own-policy lower)，reset用π自身reset-child lower，再扣完整费用。得到同一个π的lower，不能在分支间换actor owner。矩形类可由lower-greedy构造完整表，但Π_Θ需要额外实现性/同owner推理证据；83 mask必须已属于full可行类。

### 4.2 完整矩形upper不要求全图先实际运行

未知节点可先用u_i=1，或更紧且另有统一证明的界；lower域可用−b_i，但不能将它当某个已实现policy的actual。已观察节点的full upper必须对**全部full合法动作**取max，并使用child的full upper。已知实际p时用G+单调上包络；未知p/child时 G+(p,v)≤max v≤1，故flow动作upper为(1−f)/α−ι_i−d_i，reset为1−r−d_i。Stop有实际hard upper时用它，否则用1−e−d_i。

全部运算外向取整，并与先前合法区间及[−b_i,1]相交。逆拓扑归纳给F_full,rect*≤u_i，因而任一shared actor的值也≤u_i。这是允许更大类的upper，不是一个可共同实现actor。

### 4.3 子图/full gap与实际policy regret

在同一θ、同一ν下，root扣同一公共费再套initial G+，有
\[
L_\pi\le U_\pi\le U_{full,rect}^*\le U_{full,upper},\quad
U_{full,rect}^*-U_\pi\le U_{full,upper}-L_\pi.
\]
若L83确属Π_83,rect的可行lower，则
\[
0\le U_{full,rect}^*-U_{83,rect}^*\le U_{full,upper}-L83.
\]
另有83 optimal upper U83,upper和full可行lower Lfull时，下界可加强为max(0,Lfull−U83,upper)。对于shared actor，报告的是U_rect,upper−L_actor；不能把实现类差距叫作仅遗漏分支造成的误差。

只有upper−feasible lower≤ε才可报告该固定有限模型/参数点的ε结论。预算耗尽或区间未分离必须BUDGET_HOLD，不预填最优。当前7876没有full-upper actual，已有own upper不能换名。

## 5. 不要求分支独立的非均匀误差传播

给同一节点的两组child值x≤y，均在K，e_j=y_j−x_j≥0。固定实际p，沿线段积分q：
\[
0\le G(p,y)-G(p,x)
\le\min\{\max_j e_j,(1+\beta D)\sum_jp_je_j\}.
\]
因此
\[
T_F(e)=\frac45\min\{\max e_j,\frac{49}{32}\sum_jp_je_j\},\qquad
T_R(e)=e_R,\qquad
T_0(e)=\min\{\max(e_0,e_1),\frac{81}{64}\sum_r\nu_re_r\}.
\]
已知Stop误差为0。这里无需不同分支误差独立，也不要求每个误差同时达到最坏端点：真实兼容误差向量只是被包含在更大的确定性盒中。shared参数耦合可使界保守，但不使其失效。

单步backup有已核数值误差η_i时，单列再加η_i；reset不受flow折扣。费用/law/hard误差均单列，critic的经验MSE不能代替统一界。对多个合法动作，max的误差至多是各动作传播界的max，不能误把互斥动作全部相加。仅作启发式时可以使用更保守的叶权重总和，但它不是tight gap。

## 6. 对真实部署π的残差界：无需拼接actor

固定一个真正full可行π，F^π为原条件联合模型的own value。定义非终端
\[
r_i=\max_{a\text{ full合法}}Q_i^a(F^\pi_{children})-d_i-F_i^\pi\ge0.
\]
这是所有动作对**同一π continuation**的残差。终端只有Stop，r=0。不能让每个动作各接另一个最优actor再把结果叫作π的残差。

令E_i=F_full,rect,i*−F_i^π。由Bellman及第5节，
\[
E_i\le r_i+\max_aT_a(E_{children}).
\]
这对非矩形shared actor中的固定π也有效：只是以矩形松弛upper比较π，并未改造其实现。

若所有非终端r_i≤δ、terminal r=0，取粗界T_F≤γ||e||∞、T_R=e，逆拓扑得
\[
B_{00}=B_{01}=0,\quad B_{10}=\delta,\quad B_{20}=(1+\gamma)\delta,\quad
B_{11}=2\delta,\quad B_{21}=(2+\gamma)\delta=14\delta/5.
\]
root同一公共费不放大误差；initial G+的1-Lipschitz给initial conditional regret≤14δ/5。这是既有finite-fuel residual桥接在本合同的实例，不是连续QVI新收敛定理。

若只有own-policy保存区间，安全残差upper为
\[
\bar r_i=\max\{0,\max_aQ_i^a(upper^\pi_{children})-d_i-lower_i^\pi\}.
\]
所有未知full动作须保留第4节乐观upper，不得从max删掉。先检查这些区间确实来自同π、同θ、同原模型；否则小surrogate residual不能推出原hard residual小。

## 7. root reset的条件性支配简化

未来可能省掉root-reset的273节点子树，但须先证明一条具体数值/信息等价，不能仅凭400state复制。

假设root reset后，除cash减少d+r、fuel减少1与history标记外，所有影响未来数值的state、cache、raw/output、clock、entry与同θ条件law和原root等价；cash只约束可行性，history标记不改变未来模型/quality，更多cash/fuel不会删除动作。则任何“root reset后接k=0策略π0”，都能在原root直接执行同一个π0，产生相同条件输出过程和π0自身收费。直接执行的F值比reset路线严格多d+r。因此root reset严格被支配。

证明是策略模拟而非局部梯度：在原root保留较多cash/fuel、主动不用额外reset，逐history采取π0同一动作；上述等价使每次law和转移可耦合为同过程，且每条路径仍可行。reset路线额外支付root的d+r。root公共费相同，结论不受其影响。

此模拟引理限于Π_rect，或另已证明对该模拟封闭的实现类。若固定shared actor会因k、cash、history或mask变化而改变行为，而类内不能实现上述忽略差异的模拟控制器，则它不能用来删除该actor问题的root reset；物理状态等价本身不足。

只有真实source或原件闭合这些等价后才能去掉该动作。7876没有实际生成root reset，本稿不称已核其cache/history等价，默认full upper仍含root reset。

若条件合格，可保持full最优值而从818减少为545：去掉root-reset后273节点。其余14个第一层分支各需补direct flow16子节点、reset1节点及reset后的flow16子节点，共33；545−83=14·33=462。

## 8. 固定预算的扩展规则与target fence

### 8.1 保持7876的先生成、后target封存

日程只能使用源先定常量、可见history、实际kernel p、现金/费用、普适值盒，以及另有统一保证的target-free critic界。在当次target release前完成全部选定physical生成及原件封存。不能先读hard值再决定生成哪支，又称遵守原dual fence。

可给每个frontier一个保守影响权重：initial边为min(1,(81/64)ν_r)，flow边为γmin(1,(49/32)p_j)，reset边为1，沿唯一已知路径相乘；未知law边只用较粗γ。权重乘局部宽度是单叶影响upper。跨max动作相加仅作保守排序；真正gap仍用第4–6节递推。

预注册规则可定为“影响upper/该扩展单元事先硬成本”降序，采用有理交叉乘比较，同值按row、路径、action排序。每次flow须保留全部16原子，不做条件挑样再归一化。对选中第一层节点可扩完整direct/reset两支，或预注册更细的动作单元，但每个action的children和费用必须完整。此规则不要求hard反馈，也不承诺固定预算必达ε；未达就HOLD。

### 8.2 根据hard值自适应是另一个合同

若根据已读hard值/残差再决定下一次物理生成，这是另一个明确授权的offline oracle search profile。它仍可作有限规划，但不能沿用7876“全部生成先于target”的称号及旧读取计数。本稿没有授权或运行它。

### 8.3 界的收紧与共享actor

固定θ下，将frontier区间替换为包含真值的更窄区间，monotone/max backup的full upper不会上升。保留旧可行策略lower，只用完整新可行策略改进它，则root lower不会下降。外向区间略微变宽时，可与先前已证区间合法相交。故记录gap不增；不保证某一步严格减小。

对于共享actor，维护同owner完整policy集合的**root lower最大值**，不能按节点取各owner最佳动作。无新actor可行性证明，就只保留原actor lower并收紧矩形upper。分支共享参数、噪声或reset-origin不影响此保守性。

### 8.4 固定0/15并不保证小尾质量

纸面例：四u=1/2，固定六系数(−8,−1,−1,−1,−1,−1)/16，则p_0=p_15=51/1024；两支只占51/512，未继续的14原子质量461/512。此为公开公式的有理例，不是当前真实kernel观测；它否定“两个极端原子天然足够”的一般主张。

### 8.5 扩展的真实成本

从一个已生成第一层Stop节点补齐direct flow与reset后flow：新增33节点、2flow decisions、32物理边、512 q.step、128 active candidates、1reset，另有对应kernel/cache/record成本。

完整root-reset单元：新增273节点、17flow decisions、272物理边、4352 q.step、1088 active candidates，以及一次root reset/cache。

这些不是7876现有上限内的免费补算。每个current/trial/W图独立登记；新增实际须另版profile与审过的预算，不能在冻结代码中关闭83节点门。root-reset等价未合格时完整空间仍是818/row；无需先全量硬跑才能给安全upper，但不能假称未知分支已计算。

## 9. 非矩形可行类的严格反例

两个可区分历史L/R等概率，动作a/b的hard回报分别为(1,0)、(0,1)。shared actor类仅能“两处都a”或“两处都b”，例如可见编码别名化。矩形表选择L:a、R:b，两row值均1，initial G+=1。

任何该类actor的两row值为(1,0)或(0,1)。用本initial h0=1/2、β0=1/4、ν=(1/2,1/2)，
\[
U=\frac12-\frac18(\sqrt{3/2}-1)=\frac58-\frac{\sqrt6}{16}<1.
\]
若将b视为Stop，给R加“强制Stop”mask、L仍用always-a actor，就能得到(1,1)；但此mask不在原full actor接口中时，该masked策略不属于原类。因此83带mask的lower不能自动成为full unmasked actor类的lower。添加两策略相同固定费用不消除此差距。本例只否定无证明的拼接，不声称所有网络都受此限制。

## 10. 最小可编程原件合同

后继可以是纯保存算术处理器，或另注册的target-free展开producer；不能混称。必要输入如下。

1. 7876/39dc/原B/W的完整source和对应实际准入，固定θ/W/embedding/owner/row/head、原fee词。
2. FULL_ACTION_SPEC：所有t/k/cash/entry转移和full合法动作，不能把83的children表当全动作。
3. 已观察节点的完整typed graph、四hard列、16原权重、四kernel原始请求/返回、state/cache/raw/output/parent/ACK；未知原件明确observed=false。
4. FRONTIER：未知子树antichain、唯一parent/action/atom、cash/time/fuel、界的来源。不得伪造state或payload。
5. POLICY_OWNER及action records，区分offline矩形表、83 masked表、单个shared actor，并明确mask是否属于full类。
6. 每次有理backup的输入区间、sqrt平方夹界、完整收费、先前区间交集、full upper与own-policy lower分栏；ν同θ固定。
7. 预注册预算、扩展排序/同值规则、选择时可见信息及target seal/release顺序。

独立consumer只读原件，不跑model/codec/original law；检查完整动作全集、frontier唯一覆盖、source joins、全部有理单调backup/平方夹界、真正可行policy lower和initial区间。只有公式/来源足够而actual不足时应BOUND_INCONCLUSIVE/BUDGET_HOLD，不能转成最优通过。

退出标签：SOURCE_ONLY；EPSILON_CONDITIONAL_BOUND（注明rectangular/actor类与ε）；BUDGET_HOLD（预算或间隔不够，保留所有数据）；REJECT（来源、域、缺件、拼接、target顺序、算术或资源违规）。

若继续7876双门，ordinary paidJ必须独立完整计算，不能被新upper替代。若另采用“trial feasible lower > current full-optimal upper”，这是更强、同完整控制目标的严格改善门，但应新注册；不能把own-policy upper改名冒充full-optimal upper。所有结论只限固定有限模型、θ点、定义内initial测度和费用，不是全W最优、encoder充分性、target-free部署或一般连续HJB/QVI收敛。
