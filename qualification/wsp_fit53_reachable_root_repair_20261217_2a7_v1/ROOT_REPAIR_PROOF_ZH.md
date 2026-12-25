# 可达反例到共享权重：精确充分条件与失败分类

## 固定参考值下的根恒等式

每个世界和每套law是冻结的有限DAG。概率是原二进制64概率词除以该行精确有理数总和，费用和终止奖励保留原词的精确有理数。固定完整教师策略b的值V_b，定义A_b(s,a)=r(s,a)+ΣP(s'|s,a)V_b(s')−V_b(s)。continuation的r是负费用；终止动作没有后继。

两策略差满足 V_C(s)−V_b(s)=A_b(s,C(s))+ΣP(s'|s,C(s))[V_C(s')−V_b(s')]。有限DAG展开得到 V_C(root)−V_b(root)=Σ_s d_C(s)A_b(s,C(s))。d_C必须属于当前候选自己，前一候选的访问集或占用权重不能为下一候选提供证书。Boolean正边传播找出d_C>0的集合；完整精确DP另直接核验根值。

当前所有可达状态的教师优势非负，足以根值不降，但不是必要条件。控制例中根优势−1、后继+2而总差+1。实际根门通过时停止，不因仍有局部负优势继续修改。

## 两个固定教师臂

A每world/law在root选parent或initial robust中值较大者，tie选robust，随后整world固定该同一策略的完整V；并非逐state取max包络。教师根恰为F=max(V_parent(root),V_robust(root))。不同law可能选不同教师，逐state共同safe空只说明此充分约束失败。

B新128复用已冻结共同gate，旧33复用固定robust。先对完整保存值逐项Bellman代入，并核根值≥F。共同教师动作保证逐state双law safe非空，不保证不同state相同可见输入组的交集非空，更不保证共享196头能实现。

在两law候选可达集合的并集同时施加两套优势非负，又比只对各law实际可达集施加更保守。最终门只要求322个根达到F；未访问状态及其他非根状态的下降完整报告。

## 语义到凸内近似

固定robust的F32 W1/b1，hidden49由原Actor同一单状态表达式抽取，末位bias=1。原分数包含3个线性continuation、同一logit的相反Call/Put、STOP=0，没有额外state解析score偏置。只有hidden49字节和legal mask相同，才强制相同first-legal argmax。

累计state按完整键分组并对safe求交。空交证明这些累计要求在该表示下无法同时实现；root可行新策略可能避开某state，不代表root目标无解。同组新state可能改变safe/witness，故语义约束累积，具体凸内近似行不宣称嵌套。

witness取initial robust分数最大允许动作，tie按最小action编号。唯一结构排除是STOP无法以正margin同时胜过两个unsafe terminal：q0=0、q4+q5=0，q0−q4≥m与q0−q5≥m相加得0≥2m。若无其他safe witness，记录margin≤0证书并停止。z=0时first-index tie仍可选STOP，所以不代表无余量策略不可行。

复用严格tanh区间/曲率，trust |delta logit|≤1、head更新L2≤4，解算margin2^-14。目标仅为到initial robust的最小head距离。parent=reference=center时，通用字段reference_objective_not_exceeded_exact对非零修改自然为false；此字段未参与门控。固定witness/trust/radius使内近似不完备；SLSQP失败不是精确不可行证书。

## F32词与实际算术

连续头每词绝对值<8、cast误差≤2^-22，hidden49各绝对值≤1。线性Q误差≤49ε，±tanh(z/2)误差≤49ε/2；任意对差统一≤98ε。因此2^-14−98×2^-22=79/2^21>2^-15。

连续与舍入后有理数曲率约束分别检查；实际原Actor还需逐状态验证score余量≥2^-15，因为理想精确点积不能替代FP64执行路径。全四张量存F32后读入原FP64 Actor，不称全F32算术。

## 有限停止与解释

每臂最多4次科学solve，总8次；失败占用次数，不改阈值重试。连续/rounded证书失败不追加Actor，根质量未知；实际Actor margin失败时，已完成的根值独立保存。首个根门与编辑证书同时通过者停止该臂。未通过时选择完整parent4324词回退，保障仅父值，不满足本轮max(parent,robust)门，也未执行生产/native恢复。

旧33的父值最初是FP64父策略缓存；同时保存的F32父动作与之全部相同，再对F32动作逐state精确Bellman代入，建立该缓存亦为F32策略值的链。不声称这些值最初就是F32执行产生。

原public36已含全部6slot未来price/delay/duration/reliability，43再加drive/prior。同due付费错误不是“输入没给未来价格”的证据；hidden是否保留相关区别、共享head能否排序，是另外的问题。本实验不以单步同due比较代替pending/budget/charges及完整后继路径。

全部161world已经曝光；alpha0、无新熵/世界、无未知环境law保证、无live HeptaTrader/NDU部署资格。本实验处理固定有限模型效用，不能把约束或训练失败扩展成真实市场能力上限。
