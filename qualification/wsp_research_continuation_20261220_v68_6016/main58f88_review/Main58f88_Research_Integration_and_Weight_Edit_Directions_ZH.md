# 主分支58f88e研究更新与下一步权重编辑

用户侧日期2026-12-20（America/New_York）。上游2026-12-21文件名保留为来源日期。

固定来源为hepta-private-ci/58f88e255e0531691a97c257dce6d74c1e0d5484，比上次f53bcaba多29个提交。本包保存12份原报告及Git blob：11份专项报告全文审阅，汇总稿读取相关章节。以下明确区分主分支既有事件、本线程新推导和本线程新执行；未覆盖原失败。

## 一、已有新证据如何改变编辑方向

| 对象 | 新主分支的固定结果 | 对下一步的约束 |
|---|---|---|
| X85状态表示 | 241世界、105400状态、11934重复输入类，无最优动作集合冲突，类内V*/Q*/gap相同 | 不能把输入信息遗漏当成已证明原因；h48映射和有限读出仍可能受限 |
| Pocket4同层输入 | 同child94a8…、parent52adec…已有PRICE32、ACT40及历史480原capture，含LayerNorm后输入和pooled | 可补历史输入绑定；原GPU capture与失败的新重建须区分 |
| 父子质量 | 552行PRICE选项全相同；train32均1正确、ACT40均20正确、历史480均28正确，子CE略低 | 损失下降未转化为这些输入上的决策改变 |
| 有界编辑族 | 同完整ideal-parent图，固定四行W1、任意四行、全768松弛的train32必要正确数上界为1、7、18 | 换优化器无法突破同允许族的已证上界；未排除不等于可修 |
| 联合Q | 固定241的C均值显著增加，新64仍有2个independent负根、300负状态，两law各21根CVaR95比E6差 | 平均支付不能替代全局风险目标 |

依据为本包SOURCE_PINS中的representation-alias、pocket552、any-four和confirm64专项报告。X85只在固定learned/OwnTableLaw数据上排除精确别名障碍，不证明全局状态充分。编辑上界只涵盖声明的理想图、父中心名义预算和固定ACT，不覆盖未经证明的未来F32误差或全网络任意修改。

原552尾部事件仍FAILED：1104次尾部完成后CPU边界失败，264/552的act2_input超过原NOOP门。其余张量或动作的有限一致性不能覆盖该失败。原ACT40经过parent正确性平衡选样、480已曝光，均不能解释为线上准确率或交易损益。

V65当时未找到持久同层输入的范围保留；本轮新证据另行补充。它没有自动提供保护协方差，或把失败的重建层变成合格输入。

## 二、ACT监督变化的一个精确集合结论

主分支price-semantics审计确认七类顺序、收益符号和argmax轴；七个marker共用1×768评分头。raw PRICE和固定V3校准是两个不同输出。train32 raw为1/32，固定校准为9/32；后者全选择class3。ACT监督明确是冻结parent的raw答案正确性，不是最终校准答案、买卖或Call/Put。

本线程据保存汇总推得：令原答案d、校准答案c、真值y，
\[
t_d=1[d=y],\quad t_c=1[c=y],\quad t_c-t_d=1[c=y]-1[d=y].
\]
原32行raw预测没有class3，raw正确1行；校准全选class3，真值class3有9行。两个正确集合不相交，故**恰有10/32个正确性标签改变：9个错变对、1个对变错**。

这是已有计数的逻辑推论，0新标签读取、0forward、0校准应用；不是ACT40结果。以后若ACT要判断最终答案，应明确重定义并绑定对应标签；若仍判断冻结parent raw正确性，就继续按原语义报告。不能把不同答案的正确性目标混用后归因为权重方法优劣。

## 三、Belief权重无法补出的STOP共同分量

当前固定终点结构为
\[
Q_{\rm STOP}=0,\quad Q_4=1-2p,\quad Q_5=2p-1.
\]
因此 \(\max(Q_4,Q_5)=|2p-1|\ge0\)。任意Belief权重修改都不能使STOP严格胜过两个提交动作；p=1/2只有平局，continuation还可能胜出。

设共同分量 \(c=(Q_4+Q_5)/2=0\)，差分 \(d=(Q_5-Q_4)/2=2p-1\)。Belief只能改d。若目标需要有间隔的风险弃权，表示必须允许 \(c+|d|<0\)，且continuation同时低于STOP。这是结构要求，不是允许随意增加惩罚追逐开发分数。

对固定根CVaR约束，完整支付R、损失L=-R，全局固定\(\eta\in\mathbb R,\lambda\ge0\)的拉格朗日终点项为
\[
R-\frac{\lambda}{1-\alpha}(L-\eta)_+,
\]
根部另加常数\(\lambda(r-\eta)\)。累计费用进入R/L；局部任意选惩罚不能替代全局求解，静态CVaR不等于一般递归NDU。主分支全DAG方法已通过16主合成例及6预算中止例的独立枚举对照，未执行真实305世界。以上表示推导没有新增模型计算。

## 四、同目标比较必须绑定真实producer

196-head v1在教师、Gram和候选生成前因父输出原字不同而停止。后续首368状态诊断中，原NumPy矩阵乘法逐字复现历史out4/out8；checked显式归约有362行末位不同，动作均相同。前241与后64缓存算序不同，共同库版本不等于共同AST。

已有精确二次目标最优性误差公式和12项合成检查，尚无真实A/g验证。不得把理论或合成资格计为真实模型质量胜出。本线程Q147原矩阵、RHS及O/E/D行集仍冻结，不借新资料改题。

## 五、HIA本线程新增实际结果

在原9,093个真实cut保存输入上，新独立整数公式的M/T/C/N/D五槽各9093全匹配；完整544B输出和1040B工作区也各9093全匹配。实际27279次F64解码、9093次midpoint加法、192次bias减法；0新native/编译/投影/模型/训练。所有此次解码都是normal，不增加零/次正规实际覆盖。

child+parent CPU为1.364135846秒，终末保存前wall1.371796894秒，旧native成本另列。原19成员ZIP为15066377B，SHA256 d2c874d5ca0c1d0a82865cdeaafc3985c2b28d3099ca38ccd46154fbb903f5a6。源码、协议、原件与报告已推runtime研究提交[d88c1a2](https://github.com/TrillionniumFoundation/hepta-runtime/commit/d88c1a2ff3cfe3772d49c4ebe2634851c14064a4)。

这关闭保存cut中间态独立语义这一项，不替代全局规划、模型质量、价格和生产采用证据。主分支另外新增的375个F64基础函数输入、750次native和750次VM资格属于原事件，未由本线程重跑。

## 六、当前后继已经具体化

1. Q147：一次归一化D层对偶LP、正支持≤148，再精确重建及独立O/E/D判断；按真实world/state/box定位，不把solver状态当证明。
2. River：在任何新H2之前，已选同一ridge目标、固定λ=2^-10，比较8维精确直接解与warm Adam200。两个末点先封存，再按相同已曝光dev评价；训练分类门独立报告。QP/CE不同目标草案保留SOURCE_ONLY且不执行。
3. Pocket4：绑定同checkpoint原capture，区分原始同层输入与失败重建，确认新旧LoRA功能保护实际需要的数据。

六臂新64已曝光，后续不能再叫未见验证。另一真实风险预检的Colab UNKNOWN请求与本线程已COLLECTED并释放的rowspace任务不同，不混写。研究自行冻结的全状态/逐根不退化门也不冒充用户NDU定义；正式目标仍需UtilityProfile、风险上限和资源价格。

未创建周期续研任务，未宣称连续20小时或全部blocker闭合。

## 来源入口

全部12个固定文件的完整URL、Git blob及阅读范围见SOURCE_PINS.json；原文在sources/保留。可直接查看[固定主分支研究目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/58f88e255e0531691a97c257dce6d74c1e0d5484/research)和[专项price-semantics报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/58f88e255e0531691a97c257dce6d74c1e0d5484/research/hepta-wsp-pocket-price-semantics-20261221-0b80-r1/README.zh.md)。
