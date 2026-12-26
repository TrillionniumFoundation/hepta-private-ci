# 固定文本位置的精确替换距离与全八行候选

状态：源码与固定纯资格草案；没有导入、AST、DP、exp、银行、模型或新资格执行。本文不是自然样本的接受结果。已有模型、银行、源与结果均不修改。

## 1. 本片目标和固定来源

自然400现有文本输出形状为64×257。实际输入复制器只在 observed Memory.missing 的 byte offsets 消费对应行ASCII33:127这94个logit；np.argmax的相等值取最前索引，因而为最小ASCII。它没有在此接口使用EOS logit来重新决定输出长度。其余原观测字节逐字复制，输出UTF-8有效且不超过63 bytes。

本片只考虑一个在读取目标之前已固定的字节位置j，以及同一个ASCII a∈{33,…,126}作用于八个训练样本。候选菜单为incumbent加94个共享字符，共95项。不能把每行分别最好的a拼成一个已可实现共享头，也不在目标或eval上搜索j。

原源码依据为仓库TrillionniumFoundation/hepta-private-ci：
- constant-code父包f4a4d79a9faa2ed5ec63d4e5c243cc42740f49a1中的natural400_heads.py、natural400_media.py、memory_codec.py、neural_media_codecs.py；精确逐文件身份见SOURCE_PROVENANCE.json。
- 原direct-head固定提交d18b298bc82db76ccda8ea39f41f9d538eaee702及包cadf5970e912d23ed1fbd6fdee7bc4f6925b1d81。原37资格不重复。

根根据已暴露开发结果提出text方向；本片没有重新读取那八行输出，也不把本轮有限源码检查写成这些实际数据的独立复核。

## 2. 编辑网格分割定理

令X为长度n≥1的字节串，Y长度m≥0，0≤j<n。X^(a)只把X_j这一字节替换为a。Lev为单位插入、删除、替换距离，不是Unicode code-point距离。

定义
P_k=Lev(X[:j],Y[:k])，S_k=Lev(X[j+1:],Y[k:])，0≤k≤m。
任一编辑路径是从(0,0)到(n,m)的单调网格路径。它恰好一次跨越源行j到j+1。该边只有两类：
1. 删除边(j,k)→(j+1,k)，费用1；
2. 对角边(j,k)→(j+1,k+1)，k<m，费用[a≠Y_k]。

水平插入边不增加源坐标，可以属于跨越之前或之后的段；无需另加第三类跨越边。任一全路径的前段费用至少P_k、后段至少相应S，故其费用不小于下面右侧。反之，分别拼接最短前段、该跨越边和最短后段，就是一个合法完整编辑路径。上下界相同，得到精确恒等式：

d(a)=Lev(X^(a),Y)
=min( min_{0≤k≤m}(P_k+1+S_k),
      min_{0≤k<m}(P_k+[a≠Y_k]+S_{k+1}) ).

令A=min_k(P_k+1+S_k)，B_k=P_k+S_{k+1}，
B=min_{k<m}B_k，B_a=min_{k<m:Y_k=a}B_k。空集合最小值为+∞。
则

d(a)=min(A,1+B,B_a).

说明1+B可以包含Y_k=a的k并不破坏等式：该额外的B_k+1项严格大于同一k已有的B_a候选，不能降低最终最小值。反过来，若B的最小位置不匹配a，则1+B就是一个真实替换候选；匹配时由B_a支配。重复字符需要对所有匹配k取最小，不能只取第一次出现。

## 3. 边界与两次行DP

m=0时P_0=j，S_0=n-j-1，所以A=n；B和所有B_a不存在，d(a)=n。源码用None表示+∞，没有猜测的有限大常数。n=0没有合法被替换位置，必须拒绝。j=0或j=n-1分别允许空前缀或空后缀，公式不变。

一次last-row DP计算X[:j]对Y各前缀的距离，得到全部P。
对reverse(X[j+1:])和reverse(Y)做另一次last-row DP；把结果反序即得到全部S。编辑距离在同时反转两个串时不变，这是编辑路径反向重标号的结果。

两次DP合计实际单元数j*m+(n-j-1)*m=(n-1)m。随后只需m+1个删除候选、m个对角基础值以及94个常数时间查询。不需要对94个候选各重做n*m矩阵。八行n,m≤63时，DP单元上限为8×62×63=31248；这是该距离子任务的静态上界，不是完整模型/codec或总训练时间保证。

生产核同时返回原字X/Y、P/S、所有删除/对角项、A/B/B_a、94个距离、incumbent距离与实际循环计数。公开字典不构成数据来源或owner认证。

## 4. byte mask、UTF-8与目标长度

自然Memory.admit按observed的Unicode字符序号生成损坏mask：奇数序号的非空白字符必须为下划线。随后用每字符UTF-8长度累计，得到byte offset。这个mask只依赖observed，不依赖目标。

当前head在每个missing offset写一个ASCII字节，因此本片还必须验证：
- current与observed具有相同byte extent；
- 所有非missing字节完全相同；
- 每个missing位置的current字节属于33..126；
- j在八行的input-only missing集合中；
- observed/current/target均UTF-8有效且≤63 bytes。

故被替换的current span确实恰为一个byte。不能把任意多字节Unicode字符的起始offset当成单byte替换；该更一般编辑不是本接口。

目标可能在损坏前含多字节字符。例如目标中的一个“é”被观测损坏成单字节“_”，于是目标长度与输出长度可以不同。源码独立使用n和m，并在post-generation阶段复核原corruption函数；不把Y_j当成一个天然对齐字符。评分分母仍为max(1,n,m)。可见多字节字符保持原字，任一ASCII替换不会破坏其UTF-8 span。

该准入不证明targets实际在生成之后才被打开。未来真实适配器必须以已保存的完整N8生成返回、原owner、原Bank顺序门建立这一事实；本片Row不替代该门。

## 5. 全八行联合质量和费用

对第i行，旧文本与目标已保存，其他三个模态质量固定为精确Fraction。每个a的文本质量是
q_text,i(a)=1-d_i(a)/max(1,n_i,m_i)。
四模态gross质量按原codec定义为
G_i(a)=(q_text,i(a)+q_image,i+q_audio,i+q_video,i)/8
       + min(q_text,i(a),q_image,i,q_audio,i,q_video,i)/2。

每个候选都重新计算min。即使原记录text为最弱模态，编辑后最弱项也可能改变。不能固定旧active-min、只优化某一行，或把平均文本质量改善当成全八行CE改善。

给定原完整静态费用F_i，
M(a)=(1/8)Σ_i exp(-4(G_i(a)-F_i))，
CE(a)=-(1/4)log M(a)。
F_i必须来自实际原static15费用记录，包含operation、setup和visible-copy；不以15/2000替代完整费用。observed、复制范围、输出extent和原固定静态路径不变，所以该有限提案比较中F_i不随a变化。

如果在精确实数上选全95项的最小M，incumbent在集合中意味着最优M不增、CE不降。现代码只用所绑定实际F64 exp与fsum进行提案：每项八个exp、一个fsum，95项共760exp和95fsum，未调用log。incumbent优先，随后ASCII升序解F64相等值。此实现只保证保存的F64 moments上选取最小，不声称理想实数argmin或历史B门已通过。

每个exp/fsum的实际请求、返回、F64 hex和累计attempt/return都先交retainer，再检查有限/正值。所有95项完成并保全后才排名；途中失败禁止从部分菜单挑选。保全器故障、整体执行失败不等于普通候选拒绝，也不授权部署临时结果。

## 6. 94类共享头可达性

每个有效类有16个feature权重和1个bias。某一固定位置完整有效子块为94×17=1598个词，而不是17。全text块仍为64×257，其他163个未消费logit以及所有其他位置、模态、encoder/body/actor/kernel都不因此允许变化。

只更新选中类的一行17词并非总能让它胜出。例如feature第一坐标1、其余0；一个ASCII更早的竞争类在第一权重4、bias4时logit为8。选中较晚类在同盒[-4,4]内的最大值也为8，因此连tie都输，更不可能达到正margin。

本片给出一个独立充分构造：该位置全部94类权重设为0；选中a的bias设+4，其余93类bias设-4。它属于盒，所有有限特征下实数logit margin为8，所以同一字符可以同时作用于八行。text_replace_head_plan只返回这1598词的描述，未构造真实owner、未执行head、也不声称是最小权重改动。

原direct-head的text_qp已经可表示八行×93个线性margin约束与盒约束。但原专门text_zero_anchor求解器只覆盖单行、零anchor、特定非binding子类；不能借其资格冒称一般多行QP已求解。本片不重复实现或扩张那个solver。

未来若采用上述充分常字符构造，必须先绑定原owner，逐字核只有允许的1598词变化，并实际调用原head/compose。保留可见字节、其他模态与完整N8硬质量验收不可省略。这里比较的是常字符有限子类，不是94^8任意逐行字符串，也不是所有共享头的全局最优。

## 7. 与旧37资格的差异

原固定d18b/cadf源已经包含：
- 1598变量文本margin builder；
- 单行零anchor投影；
- margin0仅necessary、tie、相同feature目标冲突、Farkas等小用例；
- 两个合成feature行上的原head/四模态compose检查。

它没有本片的prefix/suffix编辑距离缓存，没有固定位置95项全八行joint/CE菜单，也没有真实自然N8配对证明。本片纯资格不重跑旧37，不把其通过结论搬成新source通过。

## 8. 固定纯资格草案

qualify_text_replace.run(retain)尚未执行，必须由未来冻结的实际监督器提供同步保全、来源/环境准入和期限。没有本轮自然bank/模型CLI。

G01：源字母表{33,65}、长度1..3，所有位置；目标同字母表长度0..3。共有510个表，每表用{33,65,66}三个替换与独立二维DP核对，1530项比较。
G02：4个固定边界串，覆盖空目标、重复字节、左右端点、插入和保留多字节可见前缀；每个检查94个ASCII，共376项比较。
G03：8个完全合成行，包含隐藏目标多字节、不同其他模态最小项。一次完整95项提案；760个候选行与独立二维DP和原joint公式核对；8个原文本质量也由独立DP建立。760exp、95fsum全保存。
G04：3个纯ordering tie实例，不做exp。
G05：2个1598词描述检查，不做head。
G06：20个固定输入/合同拒绝。旧quality不匹配用例先保存返回表再拒绝。
G07：1个纯callback失败，完整首表已交外层sink后抛出，不得继续产生候选。它不是实际文件系统故障资格。

计划合计生产表返回524，含2个预期失败前缀；每表94项，共49256个ASCII距离返回和524个incumbent查询。独立二维DP返回2674，其中1530+376+760=2666项直接比较，另8项建立合成旧质量。20个普通拒绝和1个预设sink失败单列。完整源码/计划在首次执行前固定，不据结果改计数、阈值、位置或候选菜单。

## 9. 真实接线前仍缺的具体条件

本片不读取新bank，不选择实际j。真实阶段必须另行固定：
1. 成功的当前owner与训练N8原输出/score来源，历史静态B及同owner incumbent；
2. 只用observed准入并预封存单一j，若不是全八行missing则拒绝，不能看targets/eval换位；
3. 完整N8生成保存后才打开targets，按本片原corruption和score一致性验收；
4. 所有95项提案计算与1598词候选构造的训练工作单列；
5. 同一候选owner实际完整static8 head/compose/score，原硬CE/历史B与本次incumbent比较；需要严格实数判断时另接已冻结的向外区间门，不能用本片F64排名充当它；
6. 普通候选不合格回退incumbent；执行或封口失败不发布新owner；
7. 若后续部署dynamic，另做同generator完整动态/C0与静态菜单评价，不能把static8纯预测当作动态收益。

train8/eval8已经暴露，不称独立泛化。本片禁止eval参与位置、字符或owner选择。即使纯资格全部通过，结论也仅是所述有限算法与合同接线，不是新自然模型性能优势。
