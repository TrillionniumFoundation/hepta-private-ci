# 固定路由单元、媒体导数与半步预留量：一个后继方向的静态规范

状态：静态方法和组件源码；未执行模型、VJP、Gram、LP、codec、接收器、Python import/AST/compile 或 H。原 R2 三候选仍全部拒绝，保留 5f668… 的 80/96 partial anchor，thetaF=null。本稿不是新的实验成功回执，也不启动原 UNKNOWN 请求。

## 1. 证据与本次修改的目的

完整 36 坐标诊断 v2 DELIVERY f549fb492019e7597f760e1ed7ad060bddebf84e、RESULT 0ca3c3992614c1085ffda22f84c739ce76ec43b5 和中文分析 5609f370f414eb8dad219cf61cb210d15a64e0af 保留了首次源数组比较错误及其失败。ROOT 又独立从四个原 TREE 重建：RESULT d6276600a81ff6ae28388801ed33c844b69a92b8（46,623 B，SHA256 210a9780e7eeec119ae5475d22f17712c63e66a88c5b845a3b984bc454343476），源码 0684a43002ea3833ce198e7ea4050c4547fbc4b3。ROOT 报告 127,336 检查、36,288 有理乘项；作者本稿只读取该完整原件，未重跑诊断。

context2 的三候选在 legacy video 上具有相同的概率贡献
P=-207673/409101926400。
实际媒体贡献 M 仍为负。18 个坏 candidate/node 单元均仅违反 winner_loser_3_1；不是 floor 变化。旧 video winner 的严格余数 gap 为 11/67108865 或 11/67108863，half、quarter 的相应 gap 变成 0，故较小的 image index=1 赢 tie。连续/细64的媒体 video 项也为负，路由项很小且符号不同。详数仍以完整诊断为准。

这些事实支持同时处理两个接口：原始 F32 raw 词的实际 Hamilton 单元，以及该单元内正确的媒体质量导数。它们不证明所有失效都由一项数值原因造成，也不给新方向的余项上界。

## 2. 保持的科学对象

原球心为 677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8；当前锚点为 5f668da1e0acc038aedf7448e7403b1078d058147b1d63592de144a984a1df22。全16参数块、827123词、四保护块、原全局半径1/8、box±4、原训练8 contexts、原96个κ、三law及完整媒体都不变。代理不变成真实质量，修复可行性不变成优化全局NDU。

只有一套新的48质量VJP、一个新的48列基、全2304质量收缩、一个有界LP产生一个方向。仍完整生成原 lambda=1,1/2,1/4 三点；不新增线搜索、随机候选、第二次solver或旧候选重放。三点按原完整硬质量/H/S过滤和排序；全部三点独立cold24树。原质量门全部通过并通过原其他接收条件才可能thetaF。未通过时保留partial/无候选的实际事实。

本稿给的是新提议机制。cell protection 的标志与原科学接受标志分开。实际跨cell但完整原门通过的点不能被暗改为“科学不可行”；它只是不能领取本稿的固定cell推论。

## 3. 当前真实 Hamilton 的精确整数规范

依据 neural_media_tree.py ae8ae423f7811f6b896e9da2039fe07a426b9b0f 第46–62行：先把五个正F32词精确转成Fraction，在全部五个合法动作上正规化，给每动作1个基础quota，余下 N=16-5=11 用 floor+largest-remainder，tie按较小index。

设实际 raw F32词为 w_i∈(0,1]。每个
U_i=2^149 w_i
是正整数，T=ΣU_i>0。固定 anchor 的
k_i=floor(11U_i/T)，m=11-Σk_i，W为m个最大余数winner。
必须保留 k_i≥0、0≤m≤4、|W|=m、全部五动作、所有winner–loser配对，不只保留本次出错的一对。

候选原词保持这个完整单元的充要条件是：

* U_i≥1；T=ΣU_i；
* 11U_i-k_iT≥0；
* (k_i+1)T-11U_i≥1；
* 对i∈W,j∉W：
  11(U_i-U_j)-(k_i-k_j)T≥δ_ij，
  δ_ij=1若i>j，否则为0。

最后count_i=1+k_i+1_{i∈W}，sum count=16，所有count≥1。上界及较大index的winner侧严格不等式因整数格变成≥1；这不是给浮点预测任意加一个epsilon。

证明：前两侧固定每个floor；winner差恰是 T 乘余数差。较小index可在等号时胜，较大index必须严格大。全部winner跨loser比较加正确基数等价于largest-remainder的集合。固定集合不要求winner内部顺序不变，但固定floor/winner强于“恰好相同counts”；源码分别报告两者。

exact_cell_model.py 只从实际小端F32字解码整数，不先转float或round概率。negative/zero/非有限/大于1的输入拒绝。原流程的完整合法菜单和raw词身份必须由调用者的既有准入绑定；本模块不伪称独立完成源文件认证。

## 4. 仿射预测与真正机器端点严格分开

令 g_r(w) 为上述每个去分母的齐次线性row；使用raw权重，不假定Σw=1。把新同基切线记为 K=J_w B，提议系数c满足||c||1≤1，预测为
w_hat(lambda,c)=w_anchor+lambda Kc。

对anchor严格正的上界/winner行，约束完整预测步
g_r(w_anchor+Kc)≥g_r(w_anchor)/2>0；
对弱行约束≥0。因为g线性，且anchor自身满足，所有lambda∈[0,1]的仿射预测均保持正确严格/弱符号，尤其原三个lambda。弱tie原gap=0时不能制造正开球半径；它必须成为真实方向约束。

全部floor行还保证实数预测的T>0和各w_i≥0：sum上界=(5-m)T>0，故T>0，再用下界及k_i≥0得w_i≥0。这不能推出每个预测w_i严格正。实际F32端点仍要求U_i≥1，不用预测非负代替实际softmax严格正。

“保留一半原正gap”只证明实数预测>0，不证明预测已达到整数≥1，也不证明真实F32输出满足任何cell。K本身是声明连续lift的F64近似表示；state、codec及参数RNE的非线性余项尚无全域界。全部三个实际端点都必须用原F32 raw词重新做第3节整数证书。若未来另有严格的一侧raw-prediction误差界，才可以从预留gap推出实际cell；本稿没有这样的未来界。

## 5. 固定cell对质量的确切含义

在相同完整73物理叶索引、原STOP/两次refine/机会±1/2结构和全合法动作下，所有物理节点counts相同意味着整个legacy叶概率相同。于是
Delta Q_H=Σ_leaf p_H(anchor,leaf) Delta q_leaf=M0，
概率贡献P=0，cross=0。

这里必须使用M0（旧概率下媒体项），不能用M=Σp_new Delta q替代；旧M包含cross。公开分区UNCHANGED本身不能证明counts不变。反过来，物理counts固定可证明无条件模态Q的概率项0，但不能免除实际公共alias合法性与递归NDU的重新分组/域检查。本稿不把无条件Q恒等式扩展为任意递归NDU相同。

## 6. 必须同步修正 legacy 质量代理

原 joint_ndu_bundle.py 629c309072f0d4a79d86c4131af92b53462667b6 的466–479行使用
qH_lift(theta)=qH(anchor)+qC(theta)-qC(anchor)；
其553–567行由这些actor的乘积形成legacy_proxy质量。故旧legacy VJP含路由lift导数。不能在新cell固定条件下仍把它称为纯媒体导数。

本方法唯一新quality-only接口：原builder先完成相同76head、8advance、9policy、canonical共享、原F32词与references捕获；然后仅对3个legacy质量scalar使用
Qtilde_H,m(theta)=Q_H,m(anchor)+
 Σ_leaf p_H(anchor,leaf)[qtilde_leaf,m(theta)-qtilde_leaf,m(anchor)]。

实现把完整73叶legacy_mass.detach()，不detach叶质量，也不detachhead→反馈→flow→后续head链。C质量仍沿原同一个tensor完整路由图，fine64提议仍用C梯度且实际fine64质量独立检查。原joint module及global objective API原字不改；新的wrapper拒绝purpose!=quality及VJP已开始的对象。它检查重新形成的三个scalar与原已保存前向字逐字相等。

实际旧builder的raw edge/objective graph仍在对象中，但新quality-only调用不对它求VJP。global递归NDU训练/推理的旧接口不被这个恢复代理重定义。固定质量输出后，policy_w/b对legacy质量应结构性未使用；源码检查其原生F64返回为完整zero blocks，而非事后投影。flow/head的legacy梯度继续存在。每context仍6次native VJP，总48次；每条16块完整F64保存。不沿用旧legacy A/梯度。

新quality wrapper额外做3×73×8=1752个scalar乘积和相同数量级的求和，不新增神经forward。这些不是免费工作，计入预算。

## 7. 新 K 必须经过完整 state 链，不能由原48质量梯度冒充

raw_policy_tangent.py 消费同一已计费quality图的trace和每个新represented basis列。adapter与text-head四块的方向严格为0，因此h0和first-head private input的方向为0。对六个非文字first views：

delta raw = (1-raw_anchor^2) (delta W_head private_anchor + delta b_head)。
audio反馈用32767/32768再分15组mean；image/video反馈为原尺度mean；有效标志的方向为0。text反馈的方向为0，但text分支后的flow/policy仍可变化。

对每个真实canonical public group，先按原固定rho合并feedback切线，再沿原flow1/flow2求delta h。flow1必须包含delta W*x和W*delta observation两项；flow2必须包含delta W*mid和W*delta mid。政策层delta z也同时包含delta W*x、delta b、W*delta h。

raw policy的声明lift精确按原6072b1074c5e68543b494dda9a62709d829f7ca4保存的F64斜率a及raw词w定义：
J_* = diag(w)-ww^T/S，S=Σw；
delta w = J_* diag(a) delta z。
用十个unordered pairs中心化。这里是已有F32 primal/F64 adjoint formal lift，不是硬F32映射的经典导数。Σw并不被强行置1。所有别名先复用同一canonical state/actor切线，再展开到72个物理节点；不把重复物理节点当独立政策参数。

真正第2次refine后的head不再影响任何下游policy，因原max2 horizon没有第3次动作。故只收first nontext heads不是漏链；它不意味着质量VJP可以省略其余head。48完整质量VJP仍包括原76head路径。

新K为72×5×48=17,280个F64词。手工组合切线的源审和保存矩阵验证不会冒称全部神经Jacobian已被独立重证。实际cell整数证书不依赖K正确才有其有限端点含义。若K有实现错误，提议可能失败；不得用模型预测替代原硬门。

## 8. 一个固定、明确标注启发性的媒体 reserve 菜单

记旧R2 nominal D的原完整F64文件SHA：
e74b55fd14c67fcfabfd37e7f0342b5908407c5ca8128ce6f10ab881c4d0968f，6,616,984 B，827123词。它来自已冷验拒绝的原R2，读取该文件不生成旧候选。

只新增3个数值收缩：
z_m = dot_F64(g_new_fixed_cell[context2,m], D_old)，m=1,2,3。
固定新native行号13/15/17；按原202个parameter block、最后3827词累加，完整旧D hash/所有finite词及新gradient身份都保留。它是新增3×827123=2,481,369个F64乘项，不是metadata，也不新增VJP/forward/LP/codec。统计、父子CPU及读字节都单列。

对这3个legacy坐标，消费现有36诊断的完整M0：
Ehat_m=max(0,max_{旧lambda=1,1/2,1/4}[lambda z_m-M0_m,lambda])。

这把旧方向上的新媒体线性化与旧真实媒体变化进行同尺度对照，不把旧Hamilton routing jump、cross、旧legacy路由lift斜率混入该3行校准。M0来自完整保存叶值，未来调用不重解码；新z只能在ROOT统一的新数值菜单内实际计算。

完整96行的reserve固定如下：

| 坐标 | 提议reserve | 证据限度 |
|---|---|---|
| 24个text坐标 | 0 | 需anchor Q=κ=1、四块保护与实际text精确门；不是从“恒定”单独推b=0 |
| C/fine64非text48行 | 原R2对应max(-R,0) | 同类旧连续代理上的三个点；不证明新方向覆盖 |
| legacy/context2/nontext3行 | 上述新z与旧M0的3点校准 | 只在旧方向上观察到的媒体余项 |
| 其余legacy非text21行 | 0，状态unestimated | 没有余项上界，也没有“误差为0”的断言 |

新旧梯度的源身份、语义、坐标、原Q/κ均需绑定。旧全部96负R表仍完整引用，不被改写。本方法没有把后验最大值提升成uniform E。即使旧方向校准结果为0，也不意味着任何新方向无不利余项；真实96门始终必要。

## 9. 一个LP方向，固定目标半步

令新A为同一48列基上完整96质量行，b_i=κ_i-Q_i(anchor)保留符号。lambda*=1/2在新运行前固定，不由候选得分选。提议模型：

min t，
(1/2) A_i c + t >= b_i+Ehat_i，全部96行；
C_r c >= d_r，全部raw-cell full-step预测行；
||c||1<=1，0<=t<=t0_E。

其中C_r为g_r K，d_r=threshold_r-g_r(w_anchor)，t0_E=max(0,max_i(b_i+Ehat_i))。c=0、t=t0_E确是表示模型的可行参考，因为原cell本身满足所有guard。它不表示anchor实际96κ可行。使用c=cplus-cminus得到97变量；显式96质量+96非负+L1+两t边界+最多1152cell行，总最多1347行。保留全部原质量坐标和零行审计，不把冗余删除隐含成改门。

这个模型解决旧full-step预测过门而half提议先天不足的问题，但不保证存在t=0，也不保证实际half过门。旧quarter/full仍须完整评估：对quality，lambda缩放没有统一单调可行结论；对cell，只有仿射预测的符号闭包成立。

新的数值子进程必须从exact represented rows编译自己的明确scaled矩阵。可用t=gamma tau，gamma为ceil-power-of-two(t0_E)，t0_E=0时用1；各行再用正dyadic尺度。正行缩放不改善精确算法的primal轨迹，只改变数值表示范围；变量换元会改变有限solver轨迹。原HiGHS固定单次与time/iteration limits保留，完整小项丢弃名单含新增cell行和tau列。任何F64编译舍入都必须留下原exact row与提交word的差，不能因row缩放就声称无误差。

现有exact_cell_model.py输出的是原单位有理行，不调用SciPy，也不自动证明转换后的solver矩阵。后继child必须独立复算原单位primal：exact represented L1、所有cell行、target-half t_required、原/缓冲两套t。cleanup后重验，不能用solver status代替。这是完整可执行包尚须接入的一项明确工作。

若报告弱dual，可对quality权重w>=0、sum w<=1和cell权重z>=0写
LB=w·(b+Ehat)+z·d-||(1/2)A^T w+C^T z||infty；
t>=0给该式为lower bound。允许只用z=0的弱证据，但须说明忽略guard导致松界。原无reserve模型/原96非线性科学约束的可行性不能由这个有elasticity的模型推出。t>0或正lower bound只描述本轮固定基、保护行和经验reserve的表示问题。

## 10. 只有条件命题，没有把经验预留量当保证

对某个同一个lambda，写
Q_i(actual)-κ_i=lambda a_i-b_i+R_i。
若真的已知每行R_i>=-E_i，并且同一个lambda对全部96行满足lambda a_i>=b_i+E_i，则全部实际κ成立。量词为“存在同一lambda，使全部行成立”；不能每行各挑lambda。

本稿Ehat是启发式，不是该命题的已证E。实际端点返回后逐行保存proposal slack=lambda a-b-Ehat、coverage slack=R+Ehat及actual margin，两slack之和等于actual margin。若coverage<0或proposal<0，原事实完整保留，不据此调整当前候选/当前门。模型和actual失败均不能推出原非线性问题不可行。

## 11. 半径、保护与原过滤

新方向仍从完整masked fresh gradient构造已有dyadic L2/headroom基，并保留所有下溢/zero/非有限分支。系数exact L1<=1给名义组合的半径/box控制；它不是F32 checkpoint词图包含证明。每个候选写入后重新逐词验相对于原677d的精确范数、四保护块原字（含-0）、完整checkpoint与原实际指标。不得把anchor到候选的小距离替代theta0到候选总半径。

实际三点全部按原H/S/filter；接受的partial仍非thetaF。counts/partition两个状态分别记录，新增整数cell证书仅解释此新方法的保护是否达成。完整三点冷加载不因proxy flags而短路。若没有一个实际候选通过原filter，唯一正常科学结论仍可为NO_ACCEPTED_RESTORATION_DIRECTION，继续保留旧80点。

## 12. 有限工作量及当前未闭合之处

保持原候选、原48 VJP、2304新质量收缩、一次solver、24真实树和另一个接收阶段的24冷树。新增工作有明确上限，不称免费：

* quality-only重新形成3×73×8=1752个scalar乘积；
* 8份原charged trace的必要片段capture，不新增neural forward；
* 48基×8context×6first非text head的tangent。按每affine bias算一个项，first head最多409,436,160项；flow最多9,191,424项；policy affine最多673,920项。合计419,301,504 affine项，另有tanh slope、反馈mean、十对中心化和finite检查；
* raw K共17,280 F64词（138,240 B）；最多1152×48=55,296 guard系数；
* 3个旧方向dot共2,481,369 F64乘项，原D完整一次6,616,984 B只读；
* exact模型编译最多286,848个有理乘项（quality半步4,608、guard gap5,760、guard系数276,480），另有9个media校准点。方向/菜单复核上界另列，不与已有metadata数字混称；
* 三个实际216 node certificates，最多3456个整数guard判定，保留正性/floor/cardinality/tie全部记录。

当前raw tangent实现按基列顺序流式消费，额外常驻tensor（first slopes/private、flow/actor常数、K和小shared weights）设计上限5MiB；旧D另6.31MiB。Python/Fraction对象和solver矩阵内存另计；不能用tensor数代替整进程RSS。512MiB产物总帽、每文件帽、1GiB cgroup、原CPU5单核、work180CPU/240wall及publication累计边界不在本稿扩大。父与LP子CPU必须按同cgroup累计。新增约4.2亿affine项会增加真实时间；没有实际测量，不能保证仍在原预算内完成。超限必须留下真实INCOMPLETE，不能重放或改门。

已写静态组件：actual整数cell证书/模型编译；quality-only wrapper；完整canonical policy tangent collector；三个旧方向收缩helper。它们尚未作为新科学合同执行。完整driver/child的LP编译与资源接线、实际INPUT/PROCESS、原源差分以及对应独立静态peer仍需完成，才可由ROOT决定一次派发。本稿没有将组件源码发布冒作整包可运行。

## 13. 与既有证明/审阅的关系

T此前仅纸面核过integer tie、半gap、仿射闭包与经验E边界；不能记为本次四源/预算全审。ROOT已独立确认integer条件并要求实际正性和基础quota。本稿自行依据固定原源核对完整chain与legacy代理差异。签名slack前置 THEORY 372a95e7c4de3e45caefd69d4ba7c32ae0a820b0及peer DEL6972e2b5e7850f097a0305c72f705cccbd59fd1e的限定继续有效：单lambda区域仅在其他域自身凸时才可称凸；精确球约束不自动是LP；text零行需要anchor已达κ；Phi严格下降限H>0。

本稿不增加heldout、NDU训练arms、基础encoder训练、HIA执行或全局最优声明。原实际通过F64共同参数链的功能结果说明的是formal lift数值一致性；它不能替代本轮完整硬质量接收。
