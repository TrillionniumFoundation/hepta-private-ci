# 全局 NDU 训练接口独立静态审阅

## 1. 结论和审阅身份

审阅对象为 N 冻结的六件静态设计包，author DELIVERY 为 3aac94cc8522e1f5103e81f055ddb6c6b4309976。正文、297 行声明接口、COMMON_PLAN、README、SOURCES、SCOPE 均已完整读取，六件合计 49398 B，身份逐项核对。

**主要数学接口和公平比较设计成立，可以作为后继实现的条件设计；它目前不是可执行训练器，也没有合格的共同 thetaF。** 目标 LP 的方向、全局 NDU 原始权重伴随和强 mean 家族比较没有发现需要撤回的数学结论。v1 的 reference capture 生命周期/计费、梯度坐标、cohort 平均、cold 证据绑定需补紧；作者已在独立 v2 中采纳，本审第8节完整附审。最小修正另见 MINIMAL_CORRECTIONS_ZH.md，原 v1 保持原字。

thetaF=null 与既有正常独立 RESULT 15ffd5caac3e08cc78a5fca72d86539a72bae335 及 ROOT 接收 42e44bf0795ce7676421c8d5e733faa2bffb031a 一致。其选中半步为 d0827d…，仍有17个原 κ 位置未满足。新设计或只读 DAG 导数检查不能改变这一事实。本审未查询或重放后来未知的作业。

本次只有文字/JSON、整数计数及完整字节身份核对，没有执行声明接口、import、AST、编译、模型、VJP、codec、LP、接收器、H 或 ref 写入。纸面公式不计作数值功能测试。

## 2. 已核对的真实链和范围

原 initial() 是四个768→4 adapter，经 tanh、mask 拼成16维 h0；不是本次在线运行或联合训练的基础 encoder。model.policy() 是 softmax(1.5*tanh(linear(...))) 的 F32 实现。from_checkpoint() 默认冻结115个 policy 词，新共享工厂必须显式开启应训练自由块，不能直接沿用这个默认值。已重读 model 1–220行。[S1]

原树先产生四份输出，最多两次 refinement；每个终点仍保留四模态。实际评估以真实 public root/child 类递归，联合质量、一次终点费用、Q32 和三分配律都是独立验收对象。公共别名不允许复制成自由独立 actor。[S2–S4]

旧 shared_ndu_step 除固定反馈，还硬钉677d baseline和七个child public groups。新 joint bundle 不能把这些 helper 当作适用于任意 thetaF 的工厂；必须从新正常 seed 的完整真实成员关系建立 GraphSpec，保留 seed、三律合法菜单和公共 actor 一致性。[S5]

原 anchored_feedback 前向保留实际 F32 字节，包括负零；backward 明确是声明的实数代理，不是硬 codec/RNE 真导数。原质量代理只有六个每-context质量输出，没有新 NDU inverse 调用；它未验证新 joint bundle、canonical alias tangent 或三目标 VJP 的完整组合。[S6,S7]

冻结设计正确保留了这些区别：基础 encoder 未训练；四保护块不改；十二自由块535203词；全局递归不等于逐模态/逐物理分支平均；若最外层 cohort 混合单列一个 GraphSpec 节点，应使用 mean/F=id，不额外增加一层 implicit。

## 3. 全局伴随的完整数学链

### 3.1 一个固定节点

固定 profile、合法节点，设
\[
W=\sum_iw_i>0,\quad p_i=w_i/W,\quad
\mu=\sum_ip_ix_i,\quad
v=\sum_ip_i(x_i-\mu)^2,\quad
F(U)=\mu-\alpha v.
\]
当前 implicit profile 的 \(D=F'(U)=9/8+3U^2/64>0\)。微分得
\[
a_i:=\partial_{x_i}U
=\frac{p_i[1-2\alpha(x_i-\mu)]}{D},
\quad
b_i:=\partial_{w_i}U
=\frac{(x_i-\mu)-\alpha[(x_i-\mu)^2-v]}{WD}.
\]
其中 \(d\mu/dw_i=(x_i-\mu)/W\)，\(dv/dw_i=((x_i-\mu)^2-v)/W\)。不能丢 W 或中心化项；且
\(\sum_iw_ib_i=0\)，对应全部 raw weights 同比例变化的不变性。当前 x∈[0,1]、α=1/4 时 \(a_i\ge0\)。

已全文审读的 recursive_ndu_adjoint 和 neural_ndu_bridge 按这类条件化原始权重计算，并累加所有父边；bridge 明确其 raw-weight 导数不是 floor-mixture 的 softmax-logit 导数。[S8,S9]

### 3.2 group mass 的外层路径不能漏

对固定 root class r，含 n_r 个 context，物理叶权重为
\(\omega_i=P_\theta(\ell_i\mid c_i)/n_r\)，全 class 权重和为1。对 child public class G：
\[
W_G=\sum_{i\in G}\omega_i,\qquad
U_G=R_G((\phi_i)_{i\in G},(\omega_i)_{i\in G}).
\]
根 R_r 的子值包括所有直接 STOP 终值及 U_G；对应 raw weights 为 STOP 的 \(\omega_i\) 和各 W_G。全局
\(J=\sum_r\pi_rR_r,\ \pi_r=n_r/8\)，固定成员下 \(\pi_r\) 不变。

用 \(a_{r,G},b_{r,G}\) 表示根对 child value/raw mass 的局部导数，\(a_{G,i},b_{G,i}\) 表示组内导数，则 i∈G 时
\[
\partial_{\phi_i}J=\pi_r a_{r,G}a_{G,i},
\quad
\partial_{\omega_i}J
=\pi_r[b_{r,G}+a_{r,G}b_{G,i}].
\tag{1}
\]
第一项来自物理叶权重同时改变外层 W_G；只回传组内条件化会漏掉它。对直接 STOP，两项分别为 \(\pi_ra_{r,i}\)、\(\pi_rb_{r,i}\)。当前完整五动作正配额使相关组质量为正；一般零质量分支须单列边界，不能直接使用 W>0 的除法公式。

一般有限 DAG 以根 incoming adjoint 为1，反向累加全部父边，固定 profile/拓扑下
\[
dJ=\sum_\ell\bar\phi_\ell\,d\phi_\ell+
\sum_e\bar w_e\,dw_e.
\tag{2}
\]
最后通过同一个 θ 的 terminal/raw-weight Jacobian 作 VJP。节点重用、共享 head/flow/policy、重复入边都参与求和。只读实际 DAG 检查可以验证这个数据层链；不因此证明神经 VJP、fresh Gram 或新 bundle 已正确。

### 3.3 公共 actor 先聚合，再过概率链

actor alias 类 A 的各物理出现 n 使用同一个五维 q_A。先从物理概率链得到各出现的 sensitivity，再聚合
\(s_{A,k}=\sum_{n\in A}\partial J/\partial q^{(n)}_k\)。

若声明的实数坐标为 \(p=\operatorname{softmax}(\ell)\)，\(q_k=(1+11p_k)/16\)，则
\[
\partial_{\ell_k}J
=\frac{11}{16}p_k(s_{A,k}-\sum_jp_js_{A,j}).
\tag{3}
\]
不允许为同一公共 actor 的物理出现独立更新 logits。

也可在保存的正概率 p^F 上显式定义 formal-logit 族
\(p_k(z)=p^F_ke^{z_k}/\sum_jp^F_je^{z_j}\)，在 z=0 使用 (3)。这不是宣称保存的 F32 softmax 与无限精度 softmax 逐字相同，也不是原 θ 的硬离散导数。

若输入是未归一化正词 r，p=r/\(\sum r\)，则
\[
\partial_{r_k}J
=\frac{11}{16\sum_jr_j}(s_{A,k}-\sum_jp_js_{A,j}).
\tag{4}
\]
再接模型 logits 时必须声明 normalization、F32/F64和实数代理约定。原模型还经过 \(1.5\tanh(u)\)，对 u 的链包含 \(1.5(1-\tanh^2u)\)，再到共享 policy 参数、h、flow、feedback/head。不得把 (3) 当作已包含这些步骤。

### 3.4 cohort 平均只能做一次

计划只在确认八个 root 各自不同后允许24个每-context目标 VJP。每个 VJP 应对应未乘 cohort 权重的 context 根 J_c，最终
\[
\nabla_\theta J=\tfrac18\sum_{c=0}^7\nabla_\theta J_c.
\tag{5}
\]
若已构造包含 mean 虚拟根的全 cohort GraphSpec，其 cotangents 已带1/8，不能再次除8。v1 的 Literal["mean"] 字段不足以单独防止实现双重平均；作者 v2 已补 normalization scope，见第8节。

### 3.5 Joint min 的 tie 与文本链

\(g(q)=\sum q/8+\min q/2\) 的选定超梯度是 \(1/8+\xi_m/2\)，ξ非负、和1、只支撑最弱模态，可以作预声明代理 cotangent。tie 时真正一侧方向导数为
\[
Dg(q;\dot q)=\tfrac18\sum_m\dot q_m+
\tfrac12\min_{m\in\arg\min q}\dot q_m.
\]
任取 tie 超梯度与方向做内积，一般不是该方向导数，也不保证上升。例：两项最弱质量为 a+t、a−t，另两项固定大于a；在0选一个 active 分支可给正代理斜率，实际 min 却沿任一非零小方向下降。全部真实端点与 seed fallback 必须保留；tie 处不能用普通中心差分宣称存在唯一真梯度。

“四保护块/文字反馈为常数”只让相应 encoder/text-head 和文字 feedback 项的导数为零。文字动作后的 flow、policy、后续非文字 head 仍依赖自由 θ。正文“text class 导数为0”应限定为 feedback 项，而不是整个 class/actor。

## 4. 目标 LP 与恢复 LP 的区别

真正thetaF上，原有理d=κ−Q(thetaF)逐项非正。共同48列B、保存质量矩阵A、某臂目标系数v给出
\[
P=\max_{\|c\|_1\le1,\ Ac\ge d}v^\top c.
\tag{6}
\]
原点可行，可行集非空、闭、有界，连续目标取得最优值。text零行/等号使strict Slater不成立，不破坏这些事实；B不必满秩，这也不是整个535203维自由参数空间的最优性。

任意有理z≥0和可行c满足
\[
v^\top c=(v+A^\top z)^\top c-z^\top Ac
\le(v+A^\top z)^\top c-z^\top d
\le\|v+A^\top z\|_\infty-z^\top d.
\tag{7}
\]
故文稿UB符号正确。保存的精确可行点给LB=v·c，原点也给LB=0；有理核验LB≤P≤UB，不依赖solver的optimal状态、删小项或tolerance。

目标问题没有恢复LP的弹性变量t，不能搬用min t的目标/dual单位。这里z只需非负，不要求sum z≤1；后者属于另一问题。把z归一仍可给合法但可能较弱的上界，不能因此声称保留原求解器dual。行/目标缩放及marginal回原单位的公式须在实现中另冻。4秒/10000迭代、同规格单次求解不等于已证明收敛。

对已满足L1≤1的c，若质量行失败，可在精确实数层令
\[
0\le\lambda\le
\min\left(1,\min_{i:(Ac)_i<0}\frac{d_i}{(Ac)_i}\right).
\]
因为d≤0，比值非负；Ac_i≥0行对λ≥0自动合格。若d_i=0而Ac_i<0，必须λ=0。F64写回会再次舍入，故对保存的48词必须重核L1、96行及v·c；失败按预先规则零回退并保留原记录。这仅认证保存线性问题，不认证硬codec/分配量化或实际θ可行性。proxy不替代actual门，也不额外否决实际合格端点。

## 5. Alias 新代理和离散性边界

固定class G使用共同feedback
\[
\widetilde o_G=o_G^F+
\sum_{n\in G}\rho_n^F(s_n(\theta)-s_n(\theta_F)),
\quad\rho_n^F\ge0,\quad\sum_n\rho_n^F=1
\]
并令所有出现消费同一张量，是明确的共享tangent约定，解决“前向相同、物理创新导数不同”的歧义；它仍不是硬observation导数。

实现须先收齐class的soft成员。原76-head流程按物理分支交错生成；若先生成八个首refine head再处理后继，须按原payload index核commitment，不能沿用旧调用cursor假装顺序不变。每head恰计算一次可保持76/context，但新顺序和alias组合须独立功能验证。

实际F32 actor归一化后叫“continuous law”，不使F32 θ→序列化输出映射可微。应分开 \(q^{C,\mathrm{proxy}}\) 和 \(q^{C,\mathrm{actual}}\)。式(3)只认证声明的概率坐标层，完整模型链仍待验证。当前Q32、Hamilton/fine离散配额、public分组变化和真实codec都继续原样验收，不用代理导数暗改。

## 6. 公平性、选角与历史保存

本版正确固定：一个共同正常thetaF；共同48个质量方向、同一box和原theta0半径；每臂一次同规格目标LP；三步长；九checkpoint在新actual评分前冻结；每个家族含seed；九候选全warm/cold；heldout只在推荐冻结后使用，旧eval不被称全新未见。

primary=legacy_hamilton16/implicit cubic1/64是未来任务的明定选择，不重解释当前恢复。M与N使用相同Q32联合净收益。R用mean下19/64−fee，仅在此仿射mean情形等价于最小期望费用，不能替代完整mean强基线。

\[
L(J_N(\theta_N))>\max_{\theta\in\mathcal F_M}U(J_N(\theta))
\tag{8}
\]
足以证明N候选严格胜过所有合格mean家族成员及seed。不能只取较弱mean推荐比较；区间重叠报未分离，N自身家族重叠时也不宣称推荐是精确最大。重复checkpoint保留角色/菜单。

旧full86/half79的H/S排序和selected保持不变。有限partial archive不会使partial成为thetaF，也不允许改写历史预算/选择。原677d总F32半径不得重置到seed；保护块含负零逐字保持。reserve=0只说明本提案不能移动，不证明原可行集无方向。

## 7. 计数是条件算术，reference生命周期需明确

静态metadata首批56项检查覆盖六件身份、未准入状态、布局及计数：16图→1216 head、144 policy、128 advance；48质量+24目标VJP；2304+144收缩；九warm/九cold各72 tree和5472 head/codec；864新质量+seed96；90个cohort/law/profile结果。

前提是capture没有额外forward、八root仍distinct、每物理head仅一次，而且质量和目标图分开。已有feedback primitive每图最多6次backward；若6质量+3目标VJP放在同一图，不能继续称原callback合同未变。

仅72份native F32 VJP、三份F64平均目标梯度、九份checkpoint，字节下界就有287838804 B，尚未含媒体、引用、JSON/profile/传输。这是整数计数，不是内存/耗时测量。计划正确把整体CPU/wall/内存/output/H request留为未绑定。

v1缺项是capture(seed)先于build(...refs...)返回完整固定references，但普通seed档案只含离散payload/feedback和head commitment，不保证有新thetaF未量化soft-head参考。不能从head SHA或旧anchor参考恢复它们。最小方案是archive准入无forward；在已计费quality forward捕获detached SoftReferences；另一个已计费objective graph复用常量。额外capture forward则必须增加菜单；FD不能在扰动点recapture。

## 8. 已完整附审的最小v2补充

作者随后独立冻结补充DEL 8bb93ee33eb21577928655a89e910c0341cf4903，保留v1原字。本审已正常完整读取三件：
- INTERFACE_SPEC_v2.py：69391f956c6592d944d7b23086e32caa21639ea0，331行10879B；
- ERRATUM_ZH.md：ec67ad66e5afd52ffe04877b48cc2869df392670，2488B；
- COMMON_PLAN_v2.json：7b345ebe6b0d081e8d45991821e17e2fadb02142，8806B。

v2将archive准入与已计费quality capture分开；objective复用同一refs；bundle/adjoint/native gradient明确未平均context语义，proposal只平均目标梯度一次，quality不平均；ActualCandidate/FrozenSelection/receive/select显式带完整cold收据；勘误明确formal logits、text只feedback零及min tie边界；cold三角色旧名称改为完整九候选。没有改变三臂、96门、原点半径、保护块、72 VJP或2448收缩，没有补造thetaF或H请求。

这些最小合同修正与本次意见对齐，未发现新的静态阻断。Protocol/dataclass仍须未来实现实际检查；多了Pin字段不等于收据已经验证，文字声明也不算功能测试通过。新alias首refine-head顺序和payload-index映射仍需独立功能验收。

## 9. 仍未闭合的实际工作

顺序应是真正thetaF及原96门/公共类/domain准入；实现capture与alias tangent、完整terminal/rawweights joint bundle；独立验收声明实数坐标、tie/边界和真实F32前向字节；fresh72 VJP/2448收缩/目标LP原单位证书和全部端点；绑定九候选cold后从含seed完整家族选择。推理还需原信息集内的rollout、可选critic及Runtime/MP1加载互操作。

只读当前partial的DAG/概率/伴随检查可以先做，不必把partial称thetaF，也不需新模型；其通过范围只是保存DAG接口。Rust/Runtime/HIA表是固定源映射，不是全仓缺失证明，新managed discovery也不是NDU native执行。本审没有重做整个Rust或HIA运行链。

## 10. 源码证据索引

S1 model 281650ab9c84f747bf87d44b771c5837e12ae51b，重读1–220。
S2 tree ae8ae423f7811f6b896e9da2039fe07a426b9b0f，继承本会话已读364–457。
S3 codec 1e6ede5207f0a41ab642e5d551460e025e1b5f97，继承已读277–293。
S4 assessment 496220f29ebef58f818ae9a0331ce38c8f664295，继承已读129–283。
S5 shared step bcdbd667b56a6ae5ea01c13283308801ca33bbc1，重读62–285及310–461。
S6 feedback da83ea30476329cf4bb751005b7e6295ee08c425，全文107行。
S7 proxy db4d5a2a4f00264b5a5f7417f05dfa40134e2832，全文287行。
S8 adjoint 12d44ff17840810bf24348e1d89343cb5563cf9f，全文229行。
S9 bridge 9ec11c09d1b2016801296f6d8518a77df92aaa7b，全文176行。

新设计全文审阅不把部分源记为新增全文件覆盖，本次不增加仓库审计覆盖计数。SOURCE_READSET逐项保留身份、全文或分段范围及未执行边界。
