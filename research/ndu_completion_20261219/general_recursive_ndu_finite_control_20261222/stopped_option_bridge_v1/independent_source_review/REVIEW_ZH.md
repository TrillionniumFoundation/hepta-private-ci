# 停止 NDU 桥接与四个固定有理例：独立限定审阅

## 结论和精确范围

最终 index 735941bc623d41ca85d25ed200afb8ca951a6021（source_revision=2）在本次完整数学/源码范围内未发现确定新增阻断。这不是四例已执行、连续 BSDE 已数值求解、生产 encoder 已充分或神经控制全局最优的结论。

最终证明 cadfdbdbff148ae84c26b043cfb9eb3f1efcfb54 共218行；新代数核977ea89477171a7ea3bca924cd383bb74dc71b71共65行；最终案例a9f9869c98584f8b49da9eaf373d5017aa247f8a共234行。完整读取原算术102行、原有限step核201行、有限方法说明182行及相关合同、计划、差分、索引。23个不同对象225977B首末全文逐字及完整SHA均相同。READ_IDENTITIES逐件区分语义审阅与导航元数据；没有把SOURCE_BINDINGS所列全部论文/旧证明/actual冒作本次独立读取。

证明澄清差分9c5ccb48…对a4ec45…独立正反精确：8hunks +14/−14。终端ξ∈L∞(Fτ)、渐进可测有界适应Picard域、统一J(0)/LJ/G边界、全部强制终端HJB条件均已补齐。Fixture refinement 7ca21686…也正反精确：案例2hunks +11/−3、PLAN3hunks +10/−6、bindings1hunk +12/−1，总6hunks +33/−10。旧未执行包ff6709…保留，最终64个检查名未改；F2四条重复值断言已换为实际不同的检查。

## 一般 filtration 的 y-only flow

正文的有限有界停时、usual filtration、forward不依赖Y、渐进driver、统一有界F(s,0)及y-Lipschitz条件支持所写的有界解论证。停止区间外driver置零，终值延至固定有限期限；确定性短片Lδ<1上的Picard压缩可逐片拼接。条件期望鞅减连续积分给出càdlàg Y；有界性提供所需鞅可积性，无需Brownian表示假设。

比较中的差商b有界，Λ=exp(∫b)连续且有限变差，因此即使M含跳也不新增跳协变项。ΔYσ=E[exp(∫σ^τb)Δξ|Fσ]给出非负终端差的比较；不要求driver本身对y单调。Tower来自同一唯一解的限制和拼接，不是冻结过去旧积分后更换未来目标。范围明确限于y-only，不扩张到任意z或jump-dependent BSDE。

Encoder充分性要求同fiber全部允许continuation值上的完整停止算子、合法菜单、正支后继和公开资源承诺一致。只有端点/时长/成本联合边际一致不够。平滑投影的充分条件依赖实际filtration下drift及完整diffusion matrix的因子化、唯一性/Markov性，且观测、控制、停止、奖励和reset均经同一状态解释；一般ReLU局部时、未建模跳、丢失的隐藏risk历史不自动覆盖。

## 选项目录、资源和 affine 接合

有限选项/分配菜单、全部正支可行、严格下降rank或终端、同一公开child witness，使单调边界和flow可按rank归纳。资源递推C=E[c+T·Cchild]、T≥0在物理law下，与各child承诺共同支持父条件预算；条件期望与路径预算不可互换。最优结论只针对固定有限目录，不能推出任意神经或连续控制最优。扩展连续目录仍需可测选择/紧致性等条件。

F=r−λY、D=exp(−∫λ)、J=k+d·v且d≥0时，算子E[D J+∫Dr]按正概率原子写成Σ(Ae+Be ve)。原step的h=1、d=0、r=Ae/pe、beta=1−Be/pe、gamma=0实现这一映射。Be不是物理概率；完整continuation box上clip不激活等原门仍需满足。零噪声维度仅表示已积分值算子，不声称物理鞅为零。

两依赖与原source_v2字节一致。新五次有限API确实调用原makeFiniteNduControlV1(...).execute，全部operation=step；没有另造step或运行旧资格/solve搜索。成本整数是四分之一toy资源，README及输出已明确。

## 四个案例手核

| 案例 | 手核值 | 实际适用范围 |
| --- | --- | --- |
| F1 | 时长均值均2；D=3/4，R=11/16，差1/16；原step同值 | 预算2下正概率时长3支由原pathwise_budget拒绝，不能以平均时长替换整个停止law |
| F2 | early=2/3，late=4/7，差2/21；firstQuarter=8/15，两quarter合成4/7 | 相同端点/时长/成本不等于相同过滤信息，非线性例未伪装成affine step |
| F3 | EE/ER/RE/RR形式值3/16、7/32、1/4、9/32；仅EE/RE合法，RE最优1/4 | ER/RR仅保存counterfactual_extension_value，实际value=null；晚Refine时刻4、成本17/4越过3与13/4 |
| F4 | root最坏511/1024；错误独立条件化511/1026；差511/525312 | 拼接后最小坐标511/2052小于原Wε下界511/2048，原集合不具该条件矩形闭包 |

F2新检查有独立内容：quadratic(1,1)=2恰到clip边界且整段不越界；晚揭示的终端跳为(−1/2,1/2)，早揭示跳为(−2/3,2/3)，各按公平物理概率均值0。早跳取揭示后continuation值(0,4/3)减揭示前2/3，不是将终端X减旧值。原quadratic(2,1/2)的闭式域拒绝不变。64唯一名称是库存计数，不宣称64条全逻辑独立。

F3 reset保留clock和资源，公开状态分别(t,remaining)=(1,2)、(2,1)。RE完整期望成本11/4，最大13/4。原root step即时成本是7个quarter，后续child成本另计，未混成一数。同缓存必须选同动作时可行最好EE=3/16，改进1/16。

F4两个条件最差顶点是0、2；诚实root混合仍为511/1024、两组质量各1/2，不等于错误条件拼接。ε固定1/512，四点均合成有理对象，没有填真实实验值或改primary ε。

## HJB、费用与失败边界

上界验证的方向v_t+L v+F≤0、终端/重置v≥实际终值正确；所选feedback和实际边界取等且原适定条件成立才得取到。截止/failure/其它强制终端现均明确。没有据形式HJB声称粘性解存在唯一、数值PDE或生产闭环已成立。

静态逐调用手核与最终PLAN一致：affine15、quadratic7、clock_multiplications31、weighted_atoms57、branch_gates6、policy_maps4、root_vertices4、posterior_ratios8、checks64、designated_rejections2、finite_api5。F2相对旧版增加1次quadratic及4个weighted atoms，原帽不变。

五次原step预期4 complete/1指定pathwise_budget拒绝；完成actions4/atoms6、neural_units=q32_products=0。另1拒绝是quadratic闭式域门。原正概率/概率和/每正支预算/边界/clip/系数/费用门保持。新源码无exp/log/model/training/host/network/旧资格入口调用。

主有理账与每次原step采用原reduce-only caps。总上界integer_ops300000/gcd_steps150000/rational_ops45000/comparisons15000/input_rationals3584/actions5/atoms10；整数4096bit、输入256bit。结构/JSON/有理账分列，不冒CPU指令/MAC。262144 ASCII字节是输出合同，不是硬墙钟或RSS证明。

源码直接核固定fixture/check/API及有限工作库存；完整structural expected与实际返回work的逐项对照是PLAN明确要求的Root外层验收，不能因status=complete省掉。异常保留已完成fixture/check/finite请求响应前缀与已有工作账。本次未运行候选，未实测耗时/返回长度。

## 尚待实际

4例/64检查/实际work/输出pin仍待Root唯一原V8调用，所有new actual仍null。旧科学结果不重放，原source_v2不改。真实encoder停止law、资源来源、连续solver、生产可拼接控制和终端成本仍是独立未闭接口。

审阅动作仅为Git全文读取、纯JS文本/JSON/hash及精确patch重建、数学手核和审阅blob保存。候选parse/import/eval/执行0，H/host/model/ref操作0。SOURCE_BINDINGS中未列为本报告READ_IDENTITIES语义对象的论文、旧证明和actual，均未冒称已独立全文重审。
