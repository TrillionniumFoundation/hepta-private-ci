# 真实随机STOP递归NDU：独立科学源码审查

审查范围为列出的五个候选文件，另只读原sealed stopped theory和原budget收费定义以核对接口。源尚未封、没有执行神经资格。本记录为0神经路径、0梯度调用、0更新；不代替runner、原路径parity和全部实物收集的后续验证。

| 文件 | 审查SHA-256 |
|---|---|
| tree.py | 54689774f124dd57e8f46d062c9b43779e33de4d1b981ebc6275fcefaf27008f |
| scalar_tree.py | 97fef8897e216c22a345cbac78ed406143a97bd383081a8d8c423e0a33a06a78 |
| objective.py | b0984e5bcbfa5ef5355796205669b6f9038fce7f98465ea6ef285039d3d4ab1e |
| valuation.py | 50bab3025b89d756e01676c3f901b5731abbfcbdfc51130a1dc032887d9f1821 |
| PROTOCOL.json | 17c8952c25460d10593e62c3e3f6f77f14081bff2fc7bd51c87f4d3e854eebcd |

## 结论

本次范围未发现科学公式或核心接线阻断。递归目标、随机拓扑score、整个受影响child baseline、四首簇law风险及有限树到population值区间相互一致。完整源码和协议仍需在封存前由作者完成runner/计数/正常资格门，实质修改应追加审查。

## 偏好时点和随机STOP

每个active predecision node在抽child行动之前具有固定c和beta；该节点先对child值取均值，再应用harmonic函数。STOP是child抽样的合法行动，真实执行后交付完整输出；已交付leaf只带identity偏好，不再生成后代或获得未来收入。第三个非STOP行动后按原horizon补forced STOP，那个forced事件概率为1，不加入actor score。

这里的后STOP identity是这个动态停止profile的定义。另一独立数值失败吸收方案保留固定三信息时钟的剩余偏好，二者不能在将来的接线中不声明目标就合并。正c仍只是当前资格偏好，没有被证明是有用计算的激励。

## 实际状态和actor分数

完整state通过tensor.clone及原state_from_tensors复制，未detach；父state/public hash在每个子行动和每轮兄弟后核对。actor读取原已资格live features、public控制信息及合法预算，private target在生成中未传入。每个真实stochastic action，包括选择STOP，恰有一个log probability因子；动作离散选取后不假装存在hard-action pathwise梯度。

在固定generator下，当前actor参数对状态只通过离散行动选择起作用；tree的概率对actor的导数由全部实际actor因子之和给出。完整随机拓扑已经包括在这个likelihood中，无须给未生成的节点补score。hard mask按冻结generator和已发生历史确定；需要维持已声明的合法行动正概率及ideal law的可微/积分条件。

objective只请求4块actor梯度，59块requires_grad保留原forward语义。原生payoff的有理区间中点作为注册数值primal，不对媒体或generator额外求梯度。每个实际logit的解析partial检查采用系数乘(one_hot-prob)，与实现一致。数学梯度是有限随机树J_(4,2,2)的首阶身份；一次当前primal误差门不证明全域浮点score梯度误差或population W梯度接近。

## 合法baseline

scalar_tree.value在检查child status和后继偏好之前识别replacement地址，并用固定child-envelope midpoint替换整棵受影响child。该操作同时移除本行动、core/STOP、后续随机行动、媒体、随机叶数和后继偏好对baseline的依赖。ancestor和兄弟子树保持原样。

因而在给定被抽action前的prefix及独立兄弟信息后，baseline不依赖该action及其创新，条件score均值为0。实现没有只换一个terminal leaf而留下行动所决定的后继收入。构造native映射时读取后来不参与baseline的元素，不改变其最终函数的这个不变性。

## 含STOP的有界区间和Jensen偏差

active child可以是未变换终值g∈[1/2,1]，或尚未停止的continuation。代码用child_lower[d]=min(1/2,active_lower[d])，upper=1；并要求每层active_upper=f_d(1)≤1。当前beta=1,c=1/16满足。

对child包络[m,M]，L=beta/(beta+c m)^2，A=beta c/(beta+c m)^3是Lipschitz和半曲率上界。独立child样本均值方差≤(M-m)^2/(4n)，所以

B_d=L_d B_(d+1)+A_d(M-m)^2/(4n_d)

给population W−E finite_tree的非负上界。STOP分枝的未来偏差为0，continuation至多B_(d+1)，因此这个uniform递推仍正确。随机停止不能误用仅active节点的更小child上界。

valuation使用每层向外Q64和单调harmonic传播，末值采用完整Q的E[1/(1+k)]。每input仅8个PRIMARY整根进入固定单次Hoeffding；两侧使用alpha1/60，三个固定输入union≤1/20。只给J区间上端增加Jensen bias，再交population包络、反向取倒数，方向正确。旧parity和forced controls排除。

## 四首簇输出律和完整风险

terminal_weights沿每个active node乘1/n，STOP后不再分枝，单树及每首层child测度严格归一。即使叶数依行动和中态变化，这些测度的期望仍为原完整路径输出律；直接平铺所有终叶则一般不成立。固定child0路径的guard不根据target、值或后继长度选择，每个首簇各一条，所以四条路径条件独立。

PP仅跨四个独立首簇积分，unordered簇对系数1/6；每簇PQ系数−1/2；QQ完整保留。对簇均值feature v_i，||v_i||≤1且pair inner product非负，因此原U4 Hilbert展开仍给−1/4下界，即使簇不是单atom、其对角范数不等于1。上界2与代码相交合法。同簇PP被排除，没有将最多16叶声称为16个独立样本。

## 计数与余下条件

实际fork费用按完整行动图相加，父prefix费用只算一次；终叶补真实delivery50，STOP5由边fee或forced额外fee承担。每path的65基础费用+真实非STOP行动符合原ServiceBudget，≤190。完整输出、STOP、decoder、emission数量逐项相等；原fixed-tree128叶/424因子计数没有被套用。

协议96个minimum stochastic actor draws目前是primary的保守下界；如果字段意在给包含全部references的可达到最小值，3条parity和3条reference在初态各至少一次随机actor，应改为102。max690已经包含这些路径。已向作者提醒；这不影响当前数学统计界，但最终operation ledger应明确其计数口径。

本版仍是原numerical-v5 total/IID law条件下的资格，没有数值失败payoff。错误中止、实物prefix保留和不替换seed规则必须维持。32次encode、24个PRIMARY树与48个actor梯度是预定人口，不等于已完成实测；所有actual拓扑、正常媒体、完整梯度和失败分母须从真实执行收集后核对。


## 封前提取、实物保存和完整入口补审

已核minactor改102，原计数提醒闭合。scalar_tree.proper_risk_terms仅抽出原四首簇PP系数1/6、PQ系数−1/2和完整QQ；valuation通过tuple地址与target hash区分两类键，正负系数的区间方向保持。objective新增保存每个已计算的actor-logit partial到NPZ，没有重算或改变梯度公式。原始partial因此可独立复核。

另只读qualify/case_runner/parity/admission/plan的完整科学入口：全部29个case顺序预登记，24个primary/两个forced/三个111parity清晰分离；每树全叶交付后才取完整Q，guard固定四个不同首簇child0链。三个parity各真实新执行原whole path，比较encoder、全部actor/行动/core/verify/STOP、decoder、emission、RNG、完整原生媒体及预算，不拿旧receipt替代新parity。真实same-backend18path/6actorgrad门绑定父v5/CV/dynamic/actor来源、祖先模型和四actor空Adam恢复。

每case结束核完整model/buffers/59块forward contract和无累积.grad；48个四actor完整向量、26次target读取、32次encode与所有已返回操作计数闭合；failure保留当前模型与实际prefix、不换seed、不汇报完整人口。最终moments/值证书只收每input八个预定PRIMARY。全局RNG、源码与模型在尾部再次核对。有限哈希seed唯一性明确不充当IID证明。

COMPONENTS_LOCAL.json记录作者已完成3468个原理论世界到新scalar函数的映射和81个四簇风险世界，本轮只读该结果与相关源码，没有重复神经或梯度计算。未发现新的科学入口阻断。尚未执行的真实parity/NN资格仍应按原gate完成。

| 文件 | 补审SHA-256 |
|---|---|
| scalar_tree.py | 97fef8897e216c22a345cbac78ed406143a97bd383081a8d8c423e0a33a06a78 |
| valuation.py | 50bab3025b89d756e01676c3f901b5731abbfcbdfc51130a1dc032887d9f1821 |
| objective.py | 6e8ba3f045bcaa2f77d3fd7b73bda5aa95147a8541e1a33d7e65f00ed2464b8c |
| PROTOCOL.json | 88a6c8c282d7624dcd1209a7bf0e390330aa5978f5a5130bae8fe47fe3648c82 |
| qualify.py | a1fe6280f4cfd9d3c8784c89a053831ce9cfb68b01cc930b8fd723a40d7b7ea9 |
| case_runner.py | 9b9d87a284ddd3a33591f0ec30ff43894465fe8a1d28a00ba5ae3cb3469336ef |
| parity.py | 60a59f345576358af798dcb47939e254b9493147e6dc68b869f22028b054aa7d |
| admission.py | 58a8f595a886d80638f1a95975696d31b776f312358ccc5abfa53ecd3993f45c |
| plan.py | f766881368dd43d0fa4e68129af2be2b25dc342ccbf9719a9905ca623714a007 |
| COMPONENTS_LOCAL.json | 3c66d35ffecc7d69f48d2347ed90956cd3c2097aaec6e67ded8f9d2695a282f3 |


## 最终封版关联

作者后续明确加入J64/exact finite J/population W三个层次，以及pure gate与冻结COMPONENTS_LOCAL逐结构相等的要求。本方只读核验最终SOURCE_MANIFEST SHA-256为 9d23f742a15e65c48064800f6b6124b7b7ba22a29d78b389c59c6971da659feb，其所有列出成员hash相符。该关联保留前述分阶段审查记录，不把早期核心五文件审查追溯改写成当时已读完整入口。实际NN资格仍未由本次审查执行。
