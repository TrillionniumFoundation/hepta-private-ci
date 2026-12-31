# 四坐标有限控制与共享参数方向：数学实现说明

本包状态为 SOURCE_ONLY。作者只写源码、阅读完整父原件，并做 AST、JSON、SHA、ZIP 元数据操作；没有导入任何候选模块、构图、求值、求根、运行 reader 或训练。本文中的计数是固定程序结构，所有 actual 均为 null。实际工作由根代理在独立审阅后启动。

## 1. 对象与来源

唯一目标为 ndu.output-control.finite-h-fuel.Gplus-gamma.fixed-mu.v1。完整模型由独立作者的 physical 源定义：

- primitive MF：3d477e16ae8261a53f49a5b3281acbce60d112ad261742ab3c7a738ce25a0fc8；
- physical_model.py：2885a606e296a17a05374e79a583d623f19d99c79784abf48fa8ee5ee5dc97fb；
- FIXED_INPUTS.json：5c141e42e468e8ddc73dde52c5b51bdeb3cdd79db1d8edcf52cfb3ad09df0901；
- 合同 Git c76f2cf94c78097c98bd444b81e77aac9eee6761，正支持证明 Git 115b006ff244a1fc960443049a5fc3444a7d87e8。

这里 T/I/A/V 是四个合成有理坐标，没有调用文本、图像、音频、视频模型或硬 codec。实际条件概率与 exposure 均改变该合成图的真实转移；这不等于已接自然多模态生成过程。

风险实现完整复用 c441/497e 的六份逐字原核：as2_exact、as2_support、asr_exact、asr_support、gplus_kernel、verify_gplus。它们的旧资格不转移成本包 actual。新的物理图、值层、梯度层和两次本地进程各有独立来源与结果。

## 2. 真正的概率约束 Gplus

对 h>0、beta>=0、有限归一化 p>=0，采用概率约束平方根风险算子。beta=0 时恰为均值。beta>0 时可写为

\[
 G^+_{h,\beta}(p,v)=
 \min_{\substack{q\ge0,\ \sum q_i=1,\ q_i=0\ (p_i=0)\\
                  d_p(q)\le h\beta^2}}
 \left\{q\cdot v+h\beta-h\sqrt{\beta^2-d_p(q)/h}\right\},
 \qquad
 d_p(q)=\sum_{p_i>0}(q_i-p_i)^2/p_i .
\]

对固定 p，所有可行 q 都是概率，故该函数在 v 上全域单调、现金可加、凹、sup 范数 1-Lipschitz。将每个 v_i 用闭区间 [l_i,u_i] 包住，立即有
Gplus(p,l)<=Gplus(p,v)<=Gplus(p,u)。
这条全域关系用于递归根值，不将有号 G0 冒充全域算子。

正 nominal 支持按 v 升序排成完整 tie 组。对一段候选支持 S，定义

\[
 P=\sum_Sp,\quad m=P^{-1}\sum_Spv,\quad
 C=\sum_Sp(v-m)^2,\quad r=(1-P)/P,\quad
 M=h\beta^2-r,\quad H=h+C .
\]

M>0 时 tau=sqrt(M/H)，候选 q_i=p_i[1/P-tau(v_i-m)]，S 外为0，且 Gplus=m+h beta-sqrt(MH)。有效支持要求 S 内严格正、S 外非正阈值；等值组不能拆开。核保留全部 prefix、原始矩与中心矩、全部坐标不等式。对 sqrt(MH) 只构造一个 Q96 根见证，故点值宽度最多 2^-96。reader 不求根，只验证原方程、相邻 Q96 端点及平方不等式。

原核支持零 p 的完整索引映射和 beta=0 分支。本主物理图所有 p>0；本轮没有新增零 nominal 概率的物理图资格。

## 3. 有限图、费用与值域

固定 n0=2、k0=1、b0=8，h=1/4、gamma=4/5、P_price=1/2000。两个请求外部 mu=(1/2,1/2)。Stop、Reset、Flow 依次是

\[
 S=g(raw)-P_{\rm price},\qquad
 R=V_{\rm child}-P_{\rm price},\qquad
 F_a=-P_{\rm price}+\gamma G^+(p_a,V_{{\rm child},i}-r_iP_{\rm price}),
 \quad r=(1,1,1,2).
\]

Reset 的折扣为1，k减少1，n、clock、既付账不回退；工作 z 回同 theta 的 origin，raw 继续 carry。终端 n=0 的 Reset 仍在全动作表中。Flow 的 atom 后费必须在风险内；未折扣预算与效用费用分栏，不再重复扣现金账。

每个非 Stop 边严格下降 rank=2n+k。完整递推给每请求282节点，两请求564节点、814动作、146 Reset、104 Flow、416 atoms、562条非 Stop 边。值层按 rank 升序计算，不把生成 preorder 当值顺序。

对每个固定策略及完整 Bellman 最优值，逐 rank 归纳：

\[
 -1-bP_{\rm price}\le V_s\le0.
\]

Stop 因 g∈[-1,0] 成立。Reset child 的预算为 b-1，减一次 P 恰给同层下界。Flow child 预算 b-1-r_i，因此净 child 不低于 -1-(b-1)P；全域 Gplus 单调且保常数，随后乘 gamma∈[0,1] 再扣 P 仍不低于 -1-bP。所有动作上界都不大于0。此处证明的是逐动作不变域，未只用 max 来掩盖坏 policy 出盒。

原 Gplus 有向值包络与该已证明现金域取交集只收紧数值误差，不改变目标或 clip policy。若交集为空，程序拒绝。

最大净 child 振幅不超过 D=1+7P=2007/2000。主 beta=1/2，令 m=sum p_i v_i，S=sqrt(1+Var_p(v)/h)，则

\[
 q_i=p_i\left(1-\frac{\beta(v_i-m)}S\right),\quad
 q_i/p_i\ge1-\beta D\ge1993/4000>0.
\]

又 p_i>=23/128，故 q_i>=45839/512000。于是本主图整个 theta 盒上，概率约束 Gplus 与全支持平方根闭式相等；固定历史策略不存在风险支持切换。值仍由完整 Gplus 核计算，导数路径在核对实际净 child 包络符合上述域后才用闭式。

## 4. Own、最优与可执行的选择

每一 own 表的所有动作都接同一 own 表的 children，包括该策略不选择的动作。OPTIMAL 表以各动作有向包络的最大 lower/最大 upper 构造最优值包络。

OPTIMAL.chosen_action 只是 first-max-lower 展示标签，不能被称为精确最优反馈。程序取其全部564个标签组成一个合法完整 policy，重新用该 policy 自己的 children 求 SELECTED_OWN。实际可行 lower 由这次 own 评价提供。主 Q4 固定历史 policy 与 selected policy 不混用。

Q4 policy 为每请求 root=A；root/A/e0=B；root/A/e3=Reset；该 Reset child=B；其余 Stop。完整564个选择都保存；真正可达28节点，其中20 Stop、2 Reset、6 Flow、24 atoms。可达按名义 p 判定，不因 q 小而删分支。该显式历史规则不使用未来质量，但不等于已证明某共享线性或神经 actor 可表示它。

## 5. 两条导数路径与不双计

physical 原件中的 dz、draw、dp、dquality 全部是固定离散历史下、对共享 theta 三个坐标基方向的总导数。它们已包括 origin、先前 physical state 和 exposure 传播。本文采用 scalar NDU 图加这些 total primitive JVP；不再沿 physical parent 额外回传一次。

对固定 h、beta，净 child v_i=V_i-c_post,i，

\[
 dm=\sum_i(dp_i v_i+p_i\,dv_i),\quad
 dM_2=\sum_i(dp_i v_i^2+2p_i v_i\,dv_i),\quad
 d{\rm Var}=dM_2-2m\,dm,
\]
\[
 dG=dm-\frac{\beta}{2S}d{\rm Var}.
\]

q4_directions.moment_jvp 使用这个原始矩路线。它保存每个节点的 own 值、全部 primitive 方向、dm/dM2/dVar/dG 和根平方见证；没有调用 reverse 的 q/psi 公式。

另一条路线使用

\[
 q_i=p_i[1-\beta(v_i-m)/S],\qquad
 \psi_i=v_i-\beta(v_i-m)^2/(2S),\qquad
 \bar\psi_i=\psi_i-\sum_jp_j\psi_j .
\]

sum dp=0，因此 sum psi dp=sum barpsi dp。每个 root 的标量种子为固定 mu；Flow 给 child 的种子为 omega gamma q，Reset 为 omega，Stop 无 child。多个进入边逐条加和并保存 before/incoming/after。总参数方向是

\[
 DJ=\sum_{\rm Stop}\omega\,Dg+
       \sum_{\rm Flow}\omega\gamma\sum_i\bar\psi_i\,Dp_i
       -\sum_{\rm pre,Stop,Reset}\omega\,Dc
       -\sum_{\rm Flow}\omega\gamma\sum_iq_i\,Dc_{{\rm post},i}
       -\sum_x\mu_x Dc_{{\rm setup},x}.
\]

本例费用与 mu 的导数为0，公式及字段仍完整保留。theta2 不直接改固定 atom 历史的 z，并不意味着目标 law 方向为0。

reverse 通过独立的 pairwise 方差 Var=sum_{i<j}p_i p_j(v_i-v_j)^2 构造自己的 S 包络。moment 与 reverse 分别按有理外向区间运算给真实方向包络，两者可取非空交集。证明依据是每条公式与真 Gplus 的正支持等价；不能只因为两组数值相交就称梯度正确。

beta=0 分支定义 q=p、psi=v，且不虚构 S=1。本次 Q2执行值对照；本次完整方向比较针对主 beta=1/2。对最优 max、离散 policy 切换、真实 hard codec、F32/F64、HIA、foundation tower 的普通梯度均无新增宣称。

## 6. 保存 reader 的独立范围

reader 不导入 physical_model、q4_control、q4_directions、q4_suite、as2_* 或 gplus_kernel。它从全部原件核：

1. 原始参数、完整 history/key/action/mask、资源与 clock、origin/raw Reset 桥；
2. 以 z+alpha(e-z) 与其局部代数式核每个保存物理返回及三方向 JVP；
3. 全部名义 p、dp、完整 child 引用和字段类型；
4. 全 prefix 和平方端点，再核全动作值与 own/optimal 两种递推；
5. raw-moment JVP、pairwise-variance seeds、每条 reverse 累加、全参数各项；
6. 完整原始文件、source before/after、独立进程 REQUEST/退出码/全日志。

这是同作者的两条数学实现路线，复用不同作者的 parent producer/reader 算术核；不是两个完全无共同依赖的定理证明。root 另一路闭式/三阶 jet oracle 不在本包实现或批准范围中。

## 7. 全动作残差与 hint 缺口

令 w_s=k+sum_{j=0}^n gamma^j，C=max w=86/25。Flow 有 gamma w_child<=w_s-1，Reset 恰为 w_child=w_s-1，Stop 没有续值。所有比较在上述逐动作不变域中。

真实 own 值的 Bellman 残差为 max_a T_a Vpi-Vpi>=0。保存表为其每个动作差提供区间，取 epsilon=max_s max(0,max_a Qpi_upper-Vpi_lower)，于是 0<=Vstar-Vpi<=w epsilon。证明可在各节点按 rank 归纳：若 child gap<=w_child epsilon，单调/1-Lipschitz 性给 Flow 的差<=gamma max_child_gap+epsilon<=w_s epsilon；Reset 用单位权重和严格下降 fuel；Stop 用终端缺口。无需将本来不在域内的扰动数组代入。

root gap 同时由 optimal.upper-own.lower 与 C epsilon 约束，取二者较小值。全部动作与所有状态均参与，不只选中可达路径。

对 OPTIMAL 包络给出的 max-lower hint，还保存 sigma=max_s(max_a Qstar_upper-Qstar_selected_lower)。真实 selected policy 满足 Vstar-Tselected Vstar<=sigma，故 Vstar-Vselected<=w sigma；程序同样与重新评价的 root gap 上界取小。sigma 不是保证每次神经更新改善的常数。

容差1/1000只用于报告有限 policy gap；未满足即 BUDGET_HOLD，不改图或阈值。FD 点与候选 own 值不被用于宣称全参数盒最优。

## 8. 质量、现金与风险分别报告

对一个固定 policy，以名义 p 递推折扣质量 Q、折扣费用 C、未折扣质量 UQ、真实现金费用 UC。局部风险 premium=m-Gplus>=0，因为 q=p 是对偶可行点；累积风险扣减 R 满足 V=Q-C-R。所有等式用保存净 child 值和有向根核，风险与值域交集为空即拒绝。UC按未折扣费用递推，且UC<=bP。

折扣作用于负质量时，无质量改进的等待也可能提高目标。例如确定同值 Flow、post费0、Stop S<0，其一步增益为(gamma-1)S-c_pre。这是已登记目标的含义，不能称为输出质量提升。本包因此输出质量、现金、风险四栏；不更换固定 gamma 或原费用以追求更好结果。

## 9. 13点、有限差分与另列补充输入

登记 baseline及每坐标±1/64、±1/128，恰13个完整物理图。三方向在一次 moment pass 中传播，一次 reverse 独立累计。12个位移分别以相同 policy、外部 mu、费用与算子和 baseline 比较；gain lower>0才标该点 ACCEPT，其余 HOLD，但不执行训练更新。

中心 FD 由两端真 own 值区间构造。没有三阶余项合同前，它不等于 baseline 真导数，二者甚至不必相交。记录 overlap 仅供有限差分相容诊断；相交不是充分的梯度证明，本包不凭它批准训练。严格方向包络来自第5节两条有向代数链。

Q6固定两 law：pminus=(1,3,3,1)/8，pplus=(3,1,1,3)/8；v=(-1,-1/2,-1/2,0)。完整 bit marginals和均值相同，方差1/16与3/16，beta>0时风险值严格不同。

另列 h=1,beta=2,p=(1/2,1/2),v=(-3,0)：唯一有效支持为低值原子，tau=sqrt3，q=(1,0)，Gplus=-1-sqrt3。复用同一个 sqrt3 见证给 law gauge ell=(-2/tau,0)，高值 softmax-logit 导数=1/(2tau)>0；q_high=0不能代替 law 导数。此行不使用主图正支持假设，也不新增一次求根。

随机后费补充行为 h=1/4,beta=1/2,p半半，child=(0,0),post=(0,1)。完整 risk 内值严格小于风险外扣平均费。完整原件与真 Gplus 条件都保留。

## 10. 16个完整拒绝输入

MUTATIONS.json固定16项：外部mu、Reset raw/原点JVP/时钟、law导数符号、atom返回、quarter exposure、合法动作遗漏、optimal child借入own、随机post费、Reset折扣、重复参数链、q与psi替换、Flow折扣遗漏、Reset余切折扣、Q96端点移动。

每项保留完整合法base、固定定位、完整mutated对象及donor pin；producer和reader各自证明非no-op，reader独立重建完整变异。程序只接受登记verifier抛出的asr_exact.Rejected，并完整保存其code/path/message；其他异常不能记作拒绝成功。本版未预登记每例允许的code/path集合，所以它并不自动证明拒绝恰在作者预期的那一条关系。最终root必须逐例核保存的code/path与固定变异相符。缺文件、只改digest或省略负例均不能通过。

N09在 x0/root 的 Reset 动作把 own child 换成 optimal child。own在 root/reset 选择Stop，值为-3/4-P。该状态的可行“一次A然后Stop”有 mean净质量=-11/16-71P/32，振幅<1/4；beta=1/2时风险扣减<=1/256。因此其值至少-177/320-111P/40，比 own Stop 高至少63/320-71P/40，远大于Q96误差。故这项固定变异不是依实际结果挑选的偶然 no-op。

本轮不宣称覆盖整个原合同Q8可见actor表示性、零p物理激活、真实law校准或训练世代。它们仍需独立接口；以前实际成果不改写为本包新实际。
