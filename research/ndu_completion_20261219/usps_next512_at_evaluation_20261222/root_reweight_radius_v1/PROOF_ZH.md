# 固定 USPS 三臂的根样本重加权半径补充分析

## 固定原任务与输入范围

原科学合同仍固定 old_mean 为参考、omit_at 为 primary、keep_at 为 mechanistic secondary；USPS 原行 [512,1024)，ID 4000512..4001023，原顺序、原权重、原配置和 epsilon=1/512 都不改变。本补充不选样本、策略或更有利的 epsilon，不训练、不模型调用、不新增 exp/log，也不改任何原科学源。

已全文阅读 canonical_reward_compare.py：blob 3ecfb0a4782fa83c36b89698743d69d63706de7f，9228 B，SHA256 f73961eea5684cf6fe8894d757860209d0d90b8e9be08ffcc74e600395938260。相关冻结目录索引 f5047ee8ecbff9cd5ce8f8c667678d2def0a273d，科学合同 118737f32428715618f8da4752ebccd5f6e84eea。原比较核先做同一输入的 new-old，再按同一 mu 折叠，四个硬门采用 upper<=0；raw linear MAC 另报；严格 moment 改进另报。新源码保留这些区别。

补充只处理已认证保存比较的数值。原数据与数值来源、已完成全512恢复链、源/输入/epoch身份、外域暴露台账，仍须原Owner和Root先准入；纯数学 helper 无文件I/O，也不声称自己完成了这些身份认证。未知 selector/ticket、装载、非线性定价和交付费用仍未知。7291全解码与旧首512模型暴露的历史不因半径分析消失。

## 1. 精确根支持函数

固定 n 个输入，u_i=1/n，nu 在完整 n 维概率单纯形内，且 0<=epsilon<=1：
W_epsilon={(1-epsilon)u+epsilon nu}。
对一个门令 d_i=f_new,i-f_old,i，定义 a=mean(d)，b=max_i d_i，s=b-a>=0。则
S_d(epsilon)=sup_{mu in W_epsilon} sum_i mu_i d_i
           =a+epsilon(b-a)。
证明：均匀部分给 (1-epsilon)a；余项是线性函数 epsilon nu·d，其最大值为 epsilon b，由任一最大 d_i 的单点 nu 达到。该证明没有在 new 和 old 之间更换 mu。

W_epsilon 是根上这一个固定样本分布集合。epsilon 是 mixture 系数，不是任意 TV 球的半径；其成员还满足 mu_i>=(1-epsilon)/n。epsilon=0 只有均匀分布，epsilon=1 为整个单纯形。W_epsilon 随 epsilon 嵌套，支持函数非减。

不能用 sup_mu Mnew-sup_mu Mold 替代 sup_mu(Mnew-Mold)。例如两点 Mnew=(2,0)、Mold=(0,2)：两端分别最大后的差恒0，而同mu差的支持为2epsilon。这里的零只是一个有限代数反例，不使用实际科学数据。

## 2. 严格性、margin 与可达端点

指定本门单位中的 margin m>=0。非严格门是 S_d(epsilon)<=-m，严格门是 S_d(epsilon)<-m。写 x=a+m；s=b-a 不变。

- s=0：全段的值都等于 x。若相应 <=0 或 <0 成立，可行集合是闭区间[0,1]；否则为空。
- s>0 且 x>0：均匀点已失败，整个[0,1]均失败。
- s>0 且 x=0：非严格门仅 epsilon=0 可行；严格门为空。
- s>0 且 x<0：令 r=-x/s>0。r>1 时可行集合为[0,1]；r=1 时非严格为[0,1]、严格为[0,1)；r<1 时非严格为[0,r]、严格为[0,r)。

因此输出必须区分 empty、supremum 和 attained。空集的 supremum 使用 null，不把它编码为“半径0通过”；非严格单点{0}输出 supremum=0、attained=true；严格上界r只能报告 supremum=r、attained=false，不能说在r处通过。supremum=1但attained=false也不能声称覆盖整个单纯形。

m=0时常见边界：正均值必失败；零均值与正最大值只允许非严格epsilon0；全部零允许非严格全段而严格为空；常负差允许两类门全段；负均值、最大值0的严格半径为1但端点不取。[-2,1]给 a=-1/2、s=3/2、r=1/3；添加margin1/4后r=1/6。

原四门和raw门的m始终为0、strict=false。strict_moment 是另列的诊断，不偷偷把原四门改为严格门。通用gate接口的margin属于调用者明确要求的补充问题，不能把新的margin结果冒充原primary结果。

## 3. 区间外包下的三态与半径范围

若只知道每个输入 l_i<=d_i<=h_i，令
L(epsilon)=mean(l)+epsilon(max(l)-mean(l))，
U(epsilon)=mean(h)+epsilon(max(h)-mean(h))。
所有 mu 非负，所以 L<=S_d<=U。

非严格门：
- U<=-m：certified_pass；
- L>-m：certified_failure；
- 其余：unresolved。

严格门：
- U<-m：certified_pass；
- L>=-m：certified_failure；
- 其余：unresolved。

对上端向量h使用上一节的区间算法，得到 certified；对下端向量l使用同一严格性算法，得到 not_ruled_out。真实可行集合被夹在这两个集合之间；not_ruled_out之外已证失败，中间未决。两集合的空/开/闭信息均保留，不能只打印一个数。上端均值正只说明没有已认证半径，未必证明真实均匀点失败；只有下端满足失败条件才能这样说。

此处“最大可认证”是相对于所供逐坐标外包的完整矩形信息：h向量本身给最坏支持，所以仅凭这些信息不能保证更大的集合。它不等于真实模型最大可行半径；原共享exp/共同输入的进一步等式、相关区间或更紧证明可能扩大认证集合，但本核不会从区间重叠猜出相等或擅自加上相关性。not_ruled_out也不声称一定存在满足全部真实相关关系的模型。

例如两行都为[-1,1]：certified为空，not_ruled_out=[0,1]，整个半径域未决。若l=(-3,1)、h=(-2,2)，certified={0}，not_ruled_out=[0,1/2]；(0,1/2]未决，(1/2,1]已证失败。

## 4. 四门、raw与两候选

固定列顺序：moment、negative_quality、pixel、normalized_linear_mac、raw_linear_mac。每一列都使用 new-old；质量列是-Q，不能把Q增加当作违约。原四门范围是前4个 certified 区间的交；全部五门范围另把raw区间加入。任一门为空则交集为空；否则取最小上端。同一最小上端上的开端点优先，只要有一门不包含该端点，交集就不包含。

not_ruled_out按相同规则交集，仅表示原逐门区间信息尚未排除。不同门可以由不同顶点达到最坏值；要求forall mu、forall gate允许逐门取支持，再取交集，不需要伪造一个同时让所有门最坏的mu。new/old在每个门内必须是同一mu。

raw与normalized单独计算并核回原保存状态。原精确成本归一关系是raw=18000*normalized；若没有向外格化误差且margin也按18000缩放，它们的可行半径相同。原比较核分别向160格取floor/ceil，保守边界可以不同，因此不从一列推另一列。

keep_at和omit_at分别对同一个old_mean作两套分析，不互相合成、取较好者或改变primary。实际入口要求原final-comparisons的两个标签、顺序、完成账及固定512 IDs，返回固定候选名的独立结果。

moment M_x来自正的exp(-5r)。对任何同mu，根J=-log(mu·M)/5严格下降于moment：严格S_moment<0足以保证每个同mu下Jnew>Jold；非严格S<=0只保证不下降。margin是moment单位，不直接等于CE单位。原epsilon处的CE比值外包仍按原比较核保留，本补充不新增log或把两端各自worst CE相减。

## 5. 从原512顶点无损反解，不新增科学读取

原比较核已经保存每列上/下端的所有整数顶点分子。设G=2^160，x_i为一个端点的逐行格整数，S=sum_i x_i，n=512。原分子为
V_i=511*S+n*x_i，统一分母512*n*G。
所以
sum_i V_i=512*n*S，
S=sum_i V_i/(512*n)，
x_i=(V_i-511*S)/n。

适配器对上下端、全部5列独立做这些整除检查，重建x_i/G；不是有损反演。然后核回原max分子/分母、原五门status和四门bool。固定epsilon必须仍为1/512，原顶点分母、512标签和ID顺序全部严格检查。原外包不能伪造一个不能整除的向量，也不能把原另一批输入换进来。

这允许Root直接传已认证且已持有的ALL512_COMPARISONS对象，不用再读512份SCORE、重跑quantizer、exp或模型。helper自身没有文件接口。缺原完整顶点、来源身份或完成账时应拒绝/等待，不从summary推回缺失数据。

## 6. 源码、独立参考和有限用例

reweight_radius.js为显式函数表达式，构造后提供gate/evaluate/intersect/canonical/twoCandidates。所有有理数是两个canonical十进制字符串；内部只用BigInt约分和精确运算，无Number近似、floor取样或浮点二分。每个非空返回区间从0起，supremum与attained共同定义开闭。

两个整数域限制：规范化分子/正分母不超过512bit；暂存不超过2048bit。每个kernel固定最多512行、64 gate调用、1000000已登记算术单位、20000000 gcd余数步；超限抛错并可读取部分work。这些是显式登记单位，不冒充CPU指令数。正常canonical输入来自160格且固定n512，原顶点系数远低于该整数域；不宣称任意巨大有理输入都可完成。

独立vertex_reference.js不调用上述半径公式：对每个顶点明确形成mu并点乘，在epsilon0和1获得每个半空间，独立处理正/负/零斜率及开闭区间后求交；evaluate也显式枚举所有顶点。该参考只用于最多16行的固定代数资格，不拿它启动额外512科学计算。它有独立有理数实现、100000有理算术/1000000余数步/20000点乘门。

fixed_cases.js固定16个新代数案例，预期156断言和5个指定拒绝；不会重跑历史科学资格。前11个用直接顶点参考同时核半径和epsilon=0、1/512、1/3、1/2、1。第12个核原四门/raw交集、严格端点及候选独立；第13个为全合成512顶点可逆接口，r=255/511并保留原primary -130049/262144；另一个全常负合成候选r=1。末三例覆盖倒置区间、负margin、ID错配、不能整除的原格以及候选标签交换。

所有用例输入是源码内固定有理常数，未使用真实新USPS指标。当前仅源码/逐项符号与计数核验，16例尚未执行；Root全文审阅后才可作唯一纯JS资格。没有新增H、模型、科学数据读取或ref写入。

## 7. 解释边界

这是固定样本、固定完整策略和冻结saved-word/linear-MAC指标在根分布下的敏感度。它不提供总体泛化、统计置信度、未见样本保证、真实全费用可行性，亦不是按每个历史节点可独立选择的条件ambiguity集合。它没有证明时间一致的递归风险或预算Bellman原理，也不把重加权半径变成部署策略搜索规则。

最终可以报告“在本批既定输入及已给区间证据下，最大已认证epsilon上确界为r，端点是否被包含”，同时列primary1/512结果、已证失败域和未决域。不能据r事后改primary、删样本、选择keep替代omit或把原未决结果重标为成功。
