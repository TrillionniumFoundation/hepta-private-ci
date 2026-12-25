# Q52 at 固定控制包独立审阅

## 结论与范围

对 DELIVERY_INDEX d41d8234faea2f10363d282c20fc61c895545626 所列完整包及三件原生成依赖，未发现确定的正常路径数学或源码阻断。这里审的是固定保存数据的 Q52 点验算、完整终端 law 等价和 Python 边界实现。没有运行作者 quantizer/verifier、Python unittest、模型、HIA、宿主或 H，也没有求解新的 LP。会话 JS 只执行独立保存证书代入。

本轮 16 个 Git 对象首末全文相同，共 157943 B：11 payload、SOURCE_MANIFEST、DELIVERY_INDEX 和三件原 Python。旧 LP、9 列及六 law scorer 的大原件沿此前完整核验后保有的字节复用；未称它们在本轮重新网络取回。READ_IDENTITIES.json 区分两类来源。

父 verify_mixture_leaf.js 到新 verify_q52_leaf.js 的 4 个 hunk、+6/−6，正反零模糊逐字重构相等。旧 LP/目录及原模型均未改。

## 1. 精确向上取整及完整目标

定位 quantize_at_point.js:2–16。Q=4503599627370496，k=3473414407891，E=Q−k=4500126212962605。保存点 x=(E/Q,k/Q,1,0) 满足完整 16 条 upper 行，含四个非负边界、两个桶 simplex、同 μ 四指标两顶点与独立 raw-MAC 两行。每条精确 slack 已独立代入并等于保存字段。

整数关系 (k−1)den(t)<Q num(t)≤k den(t) 确认 ceil；0≤δ=k/Q−t<1/Q，δ约1.6573261359e−16。无需浮点四舍五入。

定位 quantize_at_point.js:17–25。对沿边 x(t)=(1−t,t,1,0)，真实 uniform moment 差目标的变化为 δ(c_I_low−c_E_low)。父包的真实目标系数盒被原 exp160 相关系数组合覆盖，并已由其全部16角严格正对偶证书证明同一点为真实有限目录唯一最优；这里沿用该已经审过的前提。Q52 包的 slope 下界 c1_lo−c0_hi>0，上界 c1_hi−c0_lo 正确。因此所报约5.2911834831e−20的损失包络针对整个这个有限目录真实最优值。另一个 qGoal_hi−originalValue_lo 上界亦精确相等。没有证明 Q52 网格上的全局最优，没有推广到别的策略集合或一般递归 NDU。

独立点代入43项全部相等。相应输入 LP_INPUT/LP_RESULT 与父审计 manifest c4c336bc4426258059d5b24d860197f9d3bd580e 的绑定保留。

## 2. 640 叶与原 mean-referenced 同 μ 门

定位 verify_q52_leaf.js:18–57。两输入仍是训练 ID1059/205；reference 是原 mean600，不是 initial_baseline。两桶三点边际的乘积产生9个表权重，只有列0和列6正；每条实现路径仅遇一桶，完整终端 law 对这两个边际仿射。640 个叶的整数质量独立从原9表重建，5760个加权质量项均核相等；每输入分母为Q^5，正叶270，质量和严格1。

物理四列用原 leaf 像素、quality 和 observed_linear_mac 精确整数重折。相同 exponent argument 先合并带符号质量差，再依符号选择 exp160 上/下端；独立代入同时核实了与四方向系数盒的包含关系。绝对 moment 与差 moment 各自使用正确分母，没有用两个独立区间相减替代相关差。

定位 verify_q52_leaf.js:58–85。同一 μ 的两个顶点为(513,511)/1024、(511,513)/1024；每项先完整同权折叠，再取支持。ratio 也先折两端同 μ 的 moment，再除以严格正 baseline moment。CE 界使用 (1−r_hi)/5 与 (1−r_lo)/(5r_lo)，不是 inf J_new−inf J_base。

独立1389项代入全相等。全部 mean-relative 支持上端严格负，近似展示：
- moment −3.412772104789251e−5；
- −quality −1.736484848494978e−6；
- pixel −3.740959635211839e−19；
- raw linear MAC −0.15318796610329963；
- normalized linear MAC −8.510442561294423e−6。

这些数的严格判定来自分数符号。约3.741e−19的像素余量不得当作未知数值差的许可，约0.153原线性MAC余量不得当作总物理费用余量。两个已观测训练输入不提供 P1078/C512、未观察输入或外部域结论。

## 3. 200 at 节点与终端 law 等价

定位 verify_q52_node_law.js:3–33。每份原 mean law 是141节点、320叶；真实 at 节点恰100个，prefix=[i,1,j]，其中 i,j∈0..9。低桶改为[E,0,k]，高桶为[Q,0,0]；其余41节点严格继承。审计另核唯一 prefix、原每节点计数和Q、at的 name/actor/索引、叶顺序和路径深度，不以保存常数字段代替结构核验。

独立从所有原叶 choices 逐边相乘，2500 次计数乘法得640个叶质量；各自严格等于保存 root 混合整数质量除以Q，且总和Q^4。原root表的随机标签不是生成终端law所必需，最多仍4个内部票。40条保存 JS 边界逐一代入相等。节点审核4598断言全通过。

成立条件是 at 票在实际到达的完整 prefix 条件下均匀，并与所需过去信息相容；不是只要求无条件均匀。这不证明 RNG，不保持未访问表标签的联合分布，不比较依赖表标签的运行成本，也不自动保持一般非线性递归聚合的值。

## 4. Python 接口和生成器边界

定位 at_q52_control.py:14–27。type(x) is int 明确拒 bool；token需0≤j<10，ticket需0≤u<Q。合法输入仅当 j<5 且 u≥E 时选I=2，否则Emit=0。高桶没有零宽I误选。decision_record保留profile、真实token、票和两种计数，original_at_forward_required=true，physical_selector_cost=None。

test_at_q52_control.py:8–34 共4方法：40合法边界、计数和/非法中项、七种坏token、七种坏ticket。源码断言适配这些具体错误。没有执行 Python 测试，亦不能把已保存 JS40条当 Python 或真实生成资格。

原 single_path_generate.py:99–119 的T路径先取pt/j，再ctx_t、at forward，然后消耗第4张票并决定T或TI；I分支actor依赖原p0/i的实现保持原件。原 positive_midpoint.py:73–80 的 select_cell 只接受该编译器未改表。未来不能把 fixed counts 填回旧compiled结构后冒充原概率编译产物；需显式新节点profile，原编译表/诊断与实际控制counts分列。

本包仍保留原at forward及其编译费用，T9568/TI14496/common6080仅是原线性MAC。new_exp=0/new_log=0表示没有新增效用矩exp/log，不表示神经softmax/sigmoid没有费用。selector、票源、装载/驻留、decoder及总物理成本未闭合；作者后续keep_at/omit_at新profile不在本审范围。

## 5. 工作帽、失败和可重放证据

quantizer caps1000 rational/100000 gcd/16 rows/8192bit；leaf verifier caps640 rows/5760 terms/10000 rational/500000 gcd/300000 integer/2 vertices/16384bit。固定正常保存工作未超帽。node verifier的固定规模由已绑定的完整两原law及末计数核约束；它不是面向任意未受信输入的新通用解析器。quantizer/node未统一catch，异常应保留并阻止后继，不把未返回字段补成通过；leaf有首错及部分work返回。

本审计独立代入合计6030断言（43+1389+4598）；未调用任一候选入口。helper的rational/gcd/bit计数只描述审计辅助运算，不是作者或模型的总成本。AUDIT_SUBSTITUTION.js是把本轮实际执行的三个函数体和同一helper事后封装，函数体逐字保留；封装文件本身未作为一次新候选执行。结果在READ_IDENTITIES.json完整保存。

明确状态：source_review=complete；saved_certificate_substitution=passed；Python/HIA/model/physical_execution=not_run_by_reviewer；unknown physical cost仍null。没有修改冻结源码或旧实际。
