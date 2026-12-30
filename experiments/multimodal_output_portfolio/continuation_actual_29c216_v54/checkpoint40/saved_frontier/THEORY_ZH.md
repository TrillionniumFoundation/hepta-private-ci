# 四模态保存前沿消费者：固定 W 的完整动作上界

状态：新source-only算术消费者。数学来源为冻结93b459d4；唯一实际父来源是资源声明修正后9e731129，完整source ZIP为5813738字节、SHA256 3c6f02e4c1e5f9affb6c55e5cc722fbedefa604b86e5151c04788c3e75a2c492。原78761df0数学保留，后继仅修资源模板、命名空间和说明。这里不导入或调用父producer、父saved pipeline、物理模型、kernel、原law、codec、目标读取器、native、HIA或网络工具；未来actual尚未发生。

## 1. 三种成功不能混淆

输入必须有完整实际producer成功、完整独立saved reader成功，以及绑定两套normal、全源和全归档的根端实际准入。缺件即REJECT；failed f4前缀不接受。原完整reader负责物理、概率、codec、hard quality、W和target fence全关系，不能由本程序代替。这里全读两个ZIP及每成员CRC/SHA/EOF，再独立解码选定原typed元数据并核有理关系。

必须区分：保存关系与算术正常完成；固定W条件模型gap≤ε=1/1000；原ordinary paidJ与原新U两门接受。第一项完成但第二项未达是BUDGET_HOLD。第三项不改，没有新选步、adoption或W/head更新。源审不是actual，新上界不是hard codec输出。

## 2. 固定条件模型

每个current或实际评估trial独立分析；同一W、两个输入、head、原fee词、初始ν、完整history、cash、entry和reset origin，不能混点。份额固定四个1/4，不是连续allocation优化。

源图≤83节点/row，完整图≤818。`frontier_geometry.py`从t/k/cash/entry/history重建全部合法动作，不能复用带83mask的legal；现金允许的root reset保留，terminal t=0禁止reset。

P=1/2000，B=1/16，d=P·1_{t>0}，α=5/4，γ=4/5。e=原emit，f=原refine+4P，首flow的ι=P在折扣外，reset P不折扣，公共root fee最后单扣：

\[
F_i^*=-d_i+\max\{H_i-e,\ [G(p_i,F_{flow}^*)-f]/\alpha-\iota_i,\ F_{reset}^*-P\}.
\]

flow后b'=b-d-f-ι、t'=t-1；reset后b'=b-d-P、k'=k-1。始终预留后继Stop；cash不重复扣款。沿边2t+k严格下降，故有限逆拓扑有效。

未观察分支的定理前提是：固定扩展模型有定义、条件law正规化、H∈[0,1]、同收费与完整可见历史约定。它不是未运行机器成功的资格；未知actual state/law/payload必须null。

## 3. 值域与两层常数

任意合法策略F_i∈[-b_i,1]。Stop下界由b≥d+e；reset下界代入b_R=b-d-P；flow常数平移不变给

\[
(-b'-f)/\alpha-\iota-d+b=(b-d-\iota)(1-1/\alpha)\ge0.
\]

三动作upper≤1。root扣c_root后V∈K=[-1/16,1]。新全动作区间与[-b,1]、row/initial与K合法相交，空交集拒绝，不能强制clip矛盾结果。原own区间原字保留，另列cash交集。

\[
G_F=\mu-\tfrac18(\sqrt{1+4Var}-1),\qquad
G_I=\mu-\tfrac18(\sqrt{1+2Var}-1).
\]

q_j=p_j[1-β(v_j-μ)/S]。K的span17/16，所以flow β=1/2的比例在[15/32,49/32]，initial β=1/4在[47/64,81/64]。q>0且和1；盒内正支持公式等于G+，单调、cash-additive、L∞非扩张。每个新G端点先准入K。

## 4. 原保存接口

只解generation row index、original/new fees、bound hard return、complete node value、complete row value、actual initial law、complete initial value七标签。完整entry、所用CAS、原INDEX及选择映射都保全；GraphView/字/long-tuple仅inert解码，不构造模型。

逐node核identity、hard、全部child own-value ACK、16p、原费用、tie、controller/root费用与同ν。JSON保留Python大整数，float保全原word，不经JS舍入。p来自该实际node风险记录；完整父reader已将其与四kernel及16law原字连接。本程序必须有那个reader实际全档PASS，并再次核p/child/层参数；不重建law。缺失flow的p为unknown，不能借别node/W。

原策略按Q.lower最大选择，同值Stop→Flow→Reset。本程序平方核原72位证据和原外向格点，再核Q与own continuation。own upper不是83 optimal upper；后者本版null。

## 5. 全动作包络

逆拓扑处理完整几何。已观察Stop用原H，未知Stop用[0,1]。已知p的flow在child全动作lower/upper向量分别评价G；未知p则用min child lower≤G+≤max child upper。此时law也未知，不能只用γmax(child_width)：即便child精确但不同，未知p仍造成不确定性。reset减P且不折扣。

动作区间[l_a,u_a]给节点区间

\[
[-d+\max_a l_a,\ -d+\max_a u_a]\cap[-b,1].
\]

证明逐层用child包络、G单调或常数min/max界、正α和完整max动作集，最后相交真值盒。两row再扣公共fee并用同ν做initial。由此得full rectangular optimum upper，也上界包含其中的actor类，不声称该upper由同actor实现。未知节点只有几何，818是结构上限；最多2row×3endpoint=4908几何节点，实际新增物理节点0。

## 6. 外向有理平方证据

R=1+Var/h，n=floor(2^96 sqrt R)，L=n/2^96；若L²=R则U=L，否则U=(n+1)/2^96。输入和中间Fraction上限16384位。n可用stdlib isqrt，但证明/读回只须L²≤R≤U²、0≤U-L≤2^-96；G lower=μ+hβ(1-U)、upper=μ+hβ(1-L)，再相交[min(v),max(v)]。这不是原科学求解器调用。

原72位证据只平方验证，不重新求根。新root数≤6row×5flow×2+3initial×2=66，保护帽256不授权扩大问题。

## 7. 宽度传播必须含未知law

对已知p、child宽度e_j，G真实宽度≤min{max e,(49/32)Σp_je_j}，flow再乘γ=4/5。两个square夹界新增宽度分别加入；reset宽度不折扣。未知law改用γ(max child upper-min child lower)，记录unknown_law_and_child_width，不冒用加权常数。

max动作区间宽度≤最大动作宽度；initial用81/64，并另加两次向外平方夹界误差。代码检查每项不等式。这是full值包络宽度，不自动等于own-policy regret。

## 8. 真正own下界与shared actor边界

源83图已选π在可达16事件上完整定义，扩展未知history为Stop即可得到full rectangular table，且原值不变：π不选被禁止动作，随机事件没有删掉/重归一化。因此同W、ν、fees下

\[
L_\pi\le U_\pi\le U_{83,rect}^*\le U_{full,rect}^*\le U_{full}^{up}.
\]

actual-own regret区间为[max(0,L_full^*-U_π^up), U_full^up-L_π]；83/full差距的安全区间为[0,U_full^up-L_π]。这不证明83策略最优，不能将own Q.upper改名。

shared actor未必实现状态mask或离线表。本版不接受bool替代实现证明：shared_actor_feasible_lower与shared_actor_regret_bound始终null。另有同owner实际推理或全有限状态实现证明，才可在新后继加入。本下界限定离线hard-oracle有限表，不是target-free部署质量结论。

gap≤1/1000时仅EPSILON_CONDITIONAL_RECTANGULAR_BOUND，否则BUDGET_HOLD。新physical预算0，HOLD不触发重跑；未观察模型有定义的条件性不会因gap小而消失。

## 9. 前沿完整覆盖与下一步排序

第一次由observed进入unknown的节点组成antichain。缺失flow将全部16child同组，缺失reset保留唯一child；各组未知后代恰好覆盖full-observed，不重叠。全现金允许时735=818-83，其中root-reset完整273节点不删。

可复核优先级沿已知路径用initial min(1,81ν/64)、flow γmin(1,49p/32)、reset1，未知law边用粗γ。缺失动作区间只含H∈[0,1]、费用和几何，不含unknown实际hard。比值精确交叉乘排序，同值按row/parent key/action；正分母proxy=1+q步数+active数+kernel数+reset数，不能称真实CPU价格或效用费用。

每个未来flow16边、256 q.step、64 active、4 kernel，reset另列；这些是预算推导，不是实际调用。下一producer必须在新target release前定好日程并封存生成，再独立准入预算。当前消费者不沿旧fence补算，也不保证一次展开严格缩gap。

## 10. 未闭合事项与失败含义

全读两档/source并逐成员核字节，但只重核本任务选定typed语义；其他全图语义必须已有完整父reader actual。源身份只接受9e731129，兼容实现不替代它。所有normal/receipt/PROCESS/source before-after不可缺。

仍待：父producer/reader实际成功；新消费者完整源审/实际/独立新结果checker；未知分支实际数值成功；shared actor实现；外部任务固定测度和真实encoder充分性；全W最优；一般连续QVI收敛。这里未关闭这些条件。

来源、域、sqrt、资源、原件稳定性或保全错误是失败，不是HOLD。硬关闭只保证之前fsync的前缀；完整bundle可能不存在。根最终须核exit0、完整stdout与file receipt语义一致、零preservation errors、完整archive与结果。
