# 同时改变策略与 learned law 的精确加性有限 DAG 值分解（NDU proxy；纯推导，0执行）

范围：当前固定策略、加性 fee/reward 的有限 DAG 评价。它不是任意非线性递归 NDU 的定理。原6875B v1另存保留，此v2仅澄清状态域、TV支持并集和适用范围。

## 与既有结果的边界
旧报告已有4世界/32 occupancy实际归因、固定law的ΔV=(I−Pnew)^−1a、鲁棒W安全集和正路径下界。本稿不把这些当新成果；新增内容是把候选own-law与固定父law的偏差完整分离，说明何时能只用保存V做后验、何时必需新law或occupancy/DP计算。

## 定义
S只包含Bellman系统中的有限DAG决策/终止行，P的行列都不包含吸收墓地；terminal行后继P=0。零值墓地只在后面的TV概率质量比较中作为辅助结果加入，不能把墓地自环加入P后仍声称nilpotency。策略π_i在law L下选中的即时奖励和后继核记r_iL、P_iL。continuation的r包含fee期望，terminal行P=0且r为原law终值；网络q/p不是评价posterior或实际奖励。原raw F64概率按既有Fraction精确归一化语义。
T_iL v=r_iL+P_iL v。P_iL^H=0，所以Z_iL=(I−P_iL)^−1=Σ_{k=0}^{H−1}P_iL^k≥0，V_iL=Z_iL r_iL。root访问权重d_iL=e_root^T Z_iL，各项≤1，总和≤H。
F是固定父law，C_i是第i个模型拟部署的own-law；不预设C_0=C_1或C_i=F。比较只在相同世界/共同状态嵌入中进行。

## 精确 law 修正及三类分解
令V_i=V_iF为将保存的固定law值。定义
E_i=(T_i,C_i−T_i,F)V_i
   =(r_i,C_i−r_i,F)+(P_i,C_i−P_i,F)V_i.
两条Bellman式相减给
(I−P_i,C_i)(V_i,C_i−V_i)=E_i，
故 V_i,C_i−V_i=Z_i,C_i E_i。
因此
V_1,C_1−V_0,C_0=(V_1−V_0)+Z_1,C_1 E_1−Z_0,C_0 E_0。 (1)

即使C_0=C_1=C，两个修正也分别含不同策略的Z和不同V，通常不会相消。“固定B/身体，所以候选own-law相同”还不足以把固定父law的收益转成部署收益。只有参照明确继续用F时，E_0=0可省。

令a=T_1,F V_0−V_0，δ=V_1−V_0=Z_1,F a。未改动作状态a=0。root差分解为：
Δdeploy(root)=d_0,F a
 +(d_1,F−d_0,F)a
 +[d_1,C_1 E_1−d_0,C_0 E_0]。 (2)
分别为旧占用上的changed-action advantage、occupancy interaction、固定父law与部署law的operator mismatch。分配采用先换策略再换law的约定，不声称唯一因果归因；改变反事实顺序会改变交互项归属，但总和不变。

还可定义只依赖保存δ的局部路由项
m=(P_1,F−P_0,F)δ。
resolvent恒等式Z_1−Z_0=Z_0(P_1−P_0)Z_1给
(d_1−d_0)a=d_0m，δ=Z_0(a+m)。 (3)
m也只在动作改变的状态非零。它是对下游既有价值变化的重新加权，不是无需occupancy就得到的root逐状态credit。

## 无新模型/DP的最小读取后验
从未来177原输出读取三臂actions、全部精确V、原raw law与固定身份；固定native−R3和Adam−R3两对，不换末点/挑世界。仅在changed-action行用保存V_0与δ计算a、m、Δr。在原root可检查
δ(s)=a(s)+Σ_jP_1(s,j)δ(j)
     =a(s)+m(s)+Σ_jP_0(s,j)δ(j)。
这是Bellman行替代，不是前向/反向传播来生成新V。未改动作但root值改变可由后继δ解释。未来如果执行这项新有理数后验，仍需单独冻结计数；当前0运行。

不能将V解码冒称已有完整d。准确root-state contribution=d(s)a(s)需要保存的合格occupancy；新传播、路径枚举或线性求解不能改名成零DP成本。旧4/32世界occupancy不能移用。没有d时明确root信用未计算。

可复用已有正路径而不搜索新路径：若固定候选保持原概率p_path>0的路径，目标a(t)>0且全部状态a≥0，则root δ≥p_path a(t)>0。未改动作a=0，只需完整changed行资格。但出现任何负优势时不能靠一条正路径忽略其损失；这是旧定理的条件性复用。

## law残差的可验证界
若逐状态E_i∈[l_i,u_i]，由Z≥0，
d_i,C_i l_i≤law_gap_i(root)≤d_i,C_i u_i。
无occupancy时，若|E_i(s)|≤ε_i且合格最大访问数H_i，
|law_gap_i(root)|≤H_i ε_i，
Δdeploy(root)≥δ(root)−H_1ε_1−H_0ε_0。 (4)
也可用Σ_s ε_i(s)，因为每状态最多访问一次。H来自已证tick递增/范围；若确证0..6则H≤7，不能只凭“看起来六步”猜测。Reset引入循环时这些DAG界失效，需有限horizon展开或transience新资格。

把两条每行分布在共同零值墓地补齐到总质量1。若
|Δr_i(s)|≤ε_r(s)，TV(P_i,C_i,P_i,F)≤τ(s)，则
|E_i(s)|≤ε_r(s)+τ(s) span{V_i(j):两条后继支持的并集∪{零值墓地}}。 (5)
证明：ΔP总和0，减去后继值区间中点，得到(||ΔP||_1/2)span(V)。Δr必须包括转移概率对fee期望的影响。terminal只有Δr；未补齐概率质量或终止语义不同时，不能套TV×span，须共同嵌入或退回||ΔP||_1||V||∞+|Δr|。

保存V的极值可纯读取；τ和ε_r必须来自实际own-law source/原字/严格误差证书。NumPy sigmoid误差或预测q误差不能自动变成环境law误差界。

零余项的最小充分资格：只针对两份已冻结策略，证明每个状态各自被选中的r/P行与F完全相同，就有E_i=0、own-law值等于保存固定值，无需新DP。未选动作不需要为这两固定策略认证，但不能泛化到将来编辑。构造own-law本身可能有成本，仍要计入。若非零余项且保守界不足，准确Z_C E传播本质上是新DP，不能隐瞒。

## 六类缺陷与必须更新的证据
1. 状态表示/alias：相同表示不同安全动作是可实现性问题；a/m揭示动作及路由影响。改body后需完整represent+Actor；旧H不再是新body证据。改状态语义先建立共同physical-state嵌入。
2. First-Passage/Reset：只改预测表时影响π和occupancy；若真实转移/terminal也改，必须加E。Reset若打破tick单调，须重新证明DAG/transience。
3. Call/Put：反对称q4/q5只约束分数；实际terminal动作与原law奖励决定r。修改settlement/payoff语义不能只核score，要核Δr与合法/同分规则。
4. Belief：p、recursive mass、评价posterior区分；B改动可能只改动作，也可能进learned-law builder。前者完整Actor，后者selected-row law或误差界。同p并不自动等于原父law。
5. Continuation Q：a给旧V下动作质量，m给对下游变化的路由交互；root动作没变仍能有价值变化。完整准确root归因还需occupancy，不能靠margin/分类正确率替代。
6. NDU：最终是rootδ加law余项、再按原声明全局权重组合。保留负state/root；临时跨cohort平均或两law端点通过，不等于候选部署或矩形鲁棒资格。

当前Q147三臂B与身体固定，仅能在同平台支持non-Q字相同；不代表已修复Belief/Reset/body。939b已有统一θ Bernstein资格属于另一候选，不能转移给这两个末点。

## 仍未完成
固定177尚未科学启动，没有新的三臂全支持V/质量结论。全部世界已曝光，Fresh6未读。部署law同一性/残差界未资格。最短后续是selected-row同一性，次之(5)+(4)的严格界；仍不足才明确新own-law/DP预算。任何global NDU加权只能使用预先声明非负权重，不把来源不同的case临时均值当同一目标。
