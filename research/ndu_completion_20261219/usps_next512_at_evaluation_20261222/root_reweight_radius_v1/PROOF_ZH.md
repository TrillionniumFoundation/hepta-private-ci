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
