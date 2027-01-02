# H36 权重终值族 V1：源码计量、整数与原字上界

作者SOURCE_ONLY静态推导；没有Python AST、导入或候选/测试执行。
各数为实际新Meter向原Work.take提出的非退款逻辑reservation，不是CPU指令、MAC、wall time、物理费用或现有资源配额。
旧Work上限100,000,000和300秒最大绝对deadline不改；family冻结limit/deadline_ns/started_ns，后续同对象改值也拒绝。
旧source129/96源码与32MiB/8MiB报告合同均不改。本包独立日志硬门64MiB/128件。

## 1. 公共入口、预留和最后检查

Meter先保存inputs和fresh trace，要求原Work实例，并另存entry_units_before。
每public entry先take98,304，再在该step内执行原entry完整门及<=65,536B snapshot门；另32,768覆盖有限边界/小对象bookkeeping。
work_before位于这次预留之后；不能仅以work_after-work_before冒称含入口的总费用。
每step为check→take→callback→保存实际return和completed→check。attempts与完成数分别保存。
预算不足仍保留原Work attempted_units/calls，不增加成功units；persistent deadline不被消费或退款。
stage闭集、单step<=32MiB、每Meter最多200,000次step。原quality的逐元素Work另外计数，不以粗预留替代。
family_return/cover_return各4,096，保存provisional和原Work snapshot后末check；point_return32,768涵盖完整政策tuple、目录和Work snapshot。
末check失败时returned=False，首个原异常和traceback、local return均在caller trace。新代码无文件IO/cleanup。
任意异常文字、traceback和完整Python heap不在canonical JSON字节cap范围内。

## 2. prepare源码实际take上界

| 路径 | 次数/预留 | 上界 |
| --- | --- | ---: |
| 公共entry | 98,304 | 98,304 |
| binding准入及原字hash | 32,768+16,384 | 49,152 |
| fee_clock内部匹配 | 8,192 | 8,192 |
| quality外层和原reader | 4×(4×131,072+32,768+4,885) | 2,247,764 |
| 四份quality hash | 4×131,072 | 524,288 |
| 共同target/scope | 65,536 | 65,536 |
| 两模态hex解码 | 2×131,072 | 262,144 |
| Gram元素 | (784+4,096)×128 | 624,640 |
| Gram末门/镜像 | 2×64 | 128 |
| profile+topology axis | 2×65,536 | 131,072 |
| 全节点生成/原legal | 2,478×2,048 | 5,074,944 |
| WAIT和service P256 fee | (2,478+7,844)×8 | 82,576 |
| topology末统计 | 128 | 128 |
| prepared编码和实际hash | <=2MiB | 2,097,152 |
| 完整family末返回 | 4,096 | 4,096 |
| 合计 | 已实现take之和 | 11,270,116 |

原read_evidence的4,885=4,880 pair_element+2 row+2 score_return+1 evidence_return。
topology_axis内包含2673候选排序、价格和suffix；节点2048包含有限original legality/quote/复制，P256转换另计。
失败只完成此前缀，不将上界报告成实际工作或完成值。

## 3. 完整点源码上界

原numeric tables常数4+6+16+16=42；72行各16+4+16+4=40，合2,922。
原service各sub6+2div32+interval2+intersect2=42，7,844次=329,448。
TAIL各domain4+4mul64+2sub12+interval2+intersect2=84，2,415次=202,860。
每节点begin4+policy1024+commit8=1,036，2,478次=2,567,208。
非末choice8+interval2合24,150；最后2×2,478+16=4,972。sweep合3,131,560。
复用源码仍逐step执行，不直接扣一个虚构总数。

| 新point路径 | 上界 |
| --- | ---: |
| entry | 98,304 |
| family/Work/attempt | 128 |
| weight外层512+4row64 | 768 |
| 两4×4二次型每项16 | 512 |
| 四掩码各256 | 1,024 |
| 2,478×(raw32+rational8+commit8) | 118,944 |
| 原完整numeric | 3,131,560 |
| current64+至多TAIL84+version1024 | 1,172 |
| 路径36×2,048 | 73,728 |
| terminal编码/hash | 524,288 |
| numeric编码/hash | 25,165,824 |
| result编码/hash | 524,288 |
| 末返回 | 32,768 |
| 合计 | 29,673,308 |

原numeric step<=73,512，整个point<82,000；prepare新Meter<18,000，均低于200,000帽。
cover不含point<=458,752：entry98,304+record327,680+check256+return4096+start/split1024+weights768+radius/upper768+有限bookkeeping仍小于上界。
sample_cell最多一次内部point，整体<=458,752+29,673,308；同一Work累计，不内部new Work或强行等同内外counter。
4 point/64 cover是形状上限，不承诺能在100M内全部完成。

## 4. 全域整数界

F32字32bit，无效最大有限指数解出的临时整数<2^278，域拒绝前无无界移位。
有效差量<=2^150，单平方<=2^300；4096项Gram规范分子/分母<=313bit。
D_I<2^308、D_S<=2^312，|A_ij|<=D_m。Gram半正定性来自原向量，不信caller。
原weight规范分子/分母<=128bit，先门再gcd/LCM；失败LCM临时乘积<2^256，通过后Q<2^128。
W_i>=0、ΣW_i=Q，因此任意二次型部分和绝对值<=Σ_ij W_iW_j|A_ij|<=Q²D_m<2^568。
D=Q²D_I D_S<2^876，quality tick分子<7×10^9D<2^909，加base后raw分子<2^911，rawden D*T<2^910。
所以源码1,024bit门覆盖全部合法输入；这是初稿2,048bit配方的更紧证明，不缩原域。
原P256转换只收已ceil的|tick|<=4T及分母T，乘S<2^292，旧4096bit门不变。
闭盒与fee门给全部raw action端点绝对值<6S，每个保存端点以80个ASCII字符保守覆盖。
epsilon规范分子/分母<=512bit，形成high的未约分分子<515bit、规范端点仍<=512bit。
4坐标simplex端点总和的未约分分母<=2048bit、分子<2052bit；empty证据保存一个规范有理总和及严格不等方向。
radius单坐标分母<=640bit、比较乘积<=1280bit；4项未约分累加<=2563bit，gcd前设4096bit门。
upper修正乘法<2864bit、分母正；无float/log/根/向内舍入。

## 5. 全部原件容量

硬单件cap：binding16,384，member131,072×<=4，prepared1MiB；
每point terminal262,144、numeric12MiB、result262,144；每cover163,840。
件数6+4×3+64=82；全体字节
16,384+4×131,072+1,048,576+4×(262,144+12,582,912+262,144)+64×163,840
=64,503,808 <67,108,864。日志另拒绝超过128件或累计64MiB。

numeric恰有10,259=7,844+2,415个Action，每行<=832B：
label<=17字符、child<=4digits、fee<=9digits、四endpoint pair各<=163B、child SHA<=66B、n<=2digits及有限标点。
每Node除actions的row<=1,350B：<=512B政策raw最多双转义、两80B端点、SHA、id/selected及标点。
74个P/S表及字段<=65,536B，其他<=8,192B。
832×10,259+1,350×2,478+65,536+8,192=11,954,516 <12,582,912，不裁原始raw区间。

prepared全整数topology：每node<=192B、每edge<=48B、metadata<=65,536B，
192×2,478+48×7,844+65,536=917,824<1MiB。
terminal含2,478个最多12字符tick、四有界mask原数及身份，<262,144B。
result含before<=65,536B、after<=81,920B、path<=32,768B、目录<=32,768B、其他<=8,192B，
合<=221,184<262,144；entry_units_before及snapshot阶段显式保存。
after界来自entry map有限字与<64个新短ASCII键增长，65,536+8,320<81,920；不是另加65536单件gate。
原by_kind初值<=256键，下一entry仍执行此原门；已饱和caller map可以拒绝，代码不截断/重置。
时钟/账表字段超出可序列化cap时仍原样拒绝；不得把异常或未知值补成0。

cover每当前cell四轴512bit端点、upper、标签及<=2052bit空域证据<=4,000B；
31个parent引用各<=256B，父完整bounds保存在旧原件；4个point引用各<=512B；其他<=16,384B。
32×4000+31×256+4×512+16,384=154,368<163,840。
已生成但未成功返回的pending仍属于上述唯一名字集合；源对象/异常heap不冒称被字节上界覆盖。

## 6. 预执行修订历史

原108L合同c8cb84f7…与9模块preview1f64112e…完整保留。
首次冻结前补：entry先收费、Work三元组冻结、每节点32+8+8、family/cover末snapshot、point末完整政策收费。
result由65,536改262,144；point末32,768；family/cover末4,096。
ROOT指出empty cell和字面费用两项，现保存精确empty证据并排除其upper、改用已绑定常量并核completion/cleanup。
empty证据使cover cap由131,072改163,840；新64MiB总帽仍不变，旧source129/96容量与所有actual不变。
以上均为首次实现/测试前的源码修订，实际时间、资源和真实银行/owner路径仍未知。
