# 真实神经媒体有限树：训练、推理与费用一致性补充

状态：源码与数学静态审阅；没有 AST/import、模型、codec、积分、训练、RNG、H 或 ref 操作。
本页补齐已发布 worker 的目标解释与可验收条件，不修改四模块、旧失败回执或既有资源限额。
自然 bank 修订已发布；P/E和训练尚未运行，完整16视频与模型资产准入不能由metadata替代。

## 1. 实际读源与既有定理的分工

[S1–S4]是已发布的实际codec/model/tree/worker，[C]是其最终合同。
已有[E]给encoder fibre/条件耦合/表示差，[J]给模型与policy共同变化的比较；这里仅落实到当前字节树。
η固定1，目标是terminal媒体保真减结构费用的CE，不是一般g_y/g_z递归求值器。

| 源码对象 | 当前真实语义 | 不能由此推得 |
|---|---|---|
| model.initial | 四个768向量masked mean，拼4维mask，再经adapter得16维h0 | 信息充分或全大encoder训练 |
| head/emit/decode | 网络head产生实际媒体bytes，解码为整数与有效位 | pretrained生成或自然语义质量 |
| advance | 旧h、action、实际bytes的15块均值+valid位、remaining、mask | 完整history可由16维h恢复 |
| integer_policy | 返回F32权重精确转有理数，largest-remainder得k/16 | 连续softmax或旧85策略的同一law |
| evaluate_tree | 完整不见target的树生成后才读取固定target | actor已获得质量反馈 |
| propose | soft surrogate全树反向，产生完整参数候选 | 真实argmax/codec目标的精确或无偏梯度 |

五动作当前均合法；mask是输入模态是否存在，当前全1，不是可自行改变的action mask。
公共执行状态至少保留h、四份当前媒体buffer、remaining与mask；只保留h不足以结算terminal Q。
σ只进入head私有扰动。记录path中的σ用于积分，不能直接输入下一policy；媒体自身透露的信息合法。
当前没有cache reset/动态费用/外部STOP协议，不能把这些未实现功能默认为已被覆盖。

## 2. 逐分支费用与共同目标

每模态q_m∈[0,1]；无效UTF8/缺EOS的text仍为正概率分支且q_text=0，结构损坏/非有限值使整个求值失败。
Q=Σq_m/8+min(q_m)/2；byte编辑距离和规范整数误差给固定有理分数。
令d∈{0,1,2}为已完成refine次数，源码精确收费
\[
 f_d=(8+5d+1+\mathbf1_{d<2})/64=(10,15,19)_d/64. \tag{1}
\]
等价账本为：共同初始阶段8/64，每次实际policy调用1/64，每refine4/64，completion一次1/64。
completion是声明的terminal结算费，源码不在叶上额外重新生成或解码四个媒体。

| 终止分支 | policy次数 | refine次数 | completion次数 | 总费 |
|---|---:|---:|---:|---:|
| root STOP | 1 | 0 | 1 | 10/64 |
| refine后STOP | 2 | 1 | 1 | 15/64 |
| 两refine后forced finish | 2 | 2 | 1 | 19/64 |

四个初始媒体在第一次policy前已生成，root STOP不是零生成成本。
refine只替换所选buffer，h更新不免费重算其余媒体；末次refine后无第三次policy。
reserve只结算一次，STOP后可补零奖励吸收层，不恢复budget或重复收费。
因此R=Q−f_d∈[−19/64,54/64]，共同宽D=73/64；core的[−1,1]是较宽有效域。

(1)是结构价格，未标定CPU/energy。训练枚举224树的资源成本不等于一次推理路径费用。
bank读取不代表在线encoder免费；64forward构建成本另有账。
若新增费用是各候选共有的确定常数c，则J(R−c)=J(R)−c，pairwise差不变；
随机/依action、输出或版本的费用必须进入共同轨迹R，不能在CE外随意减平均费用。
不完整树或资源终止不当作STOP，不将完成前缀重新归一化为“成功law”。

## 3. 最小训练评价—在线推理等价性命题

固定完整checkpoint ψ（参数原字、layout.static_output_feedback及arm语义）、合法packet及encoder向量/target、固定环境和[S1–S3]语义。
待实现的在线解释器生成同四初始媒体，按k/16取动作，每refine按条件独立公平±1创新，
仅把实际codec反馈送入advance，并按表终止结算；每可达调用的F32字、bytes、k和tie规则须与枚举相同。
这是实现等价条件，不能仅由checkpoint hash/网络形状推出；当前worker只枚举，没有在线采样首跑。

**命题1。** 在上述条件下，在线路径law恰为build_tree的73叶count/1024，费用及奖励逐叶相同。
证明：root STOP概率k_S/16=64k_S/1024；
首action a、创新σ、再STOP概率(k_a/16)(1/2)(l_S/16)=2k_a l_S/1024；
两refine及两创新概率(k_a/16)(1/2)(l_b/16)(1/2)=k_a l_b/1024。
σ可经实际bytes影响l，相同公共history共用同一行；三类叶互斥穷尽且count和1024。
buffer替换与费用(1)逐叶一致，所以任意叶函数期望相同。证毕。

八packet预定等权混合得到584个正整数atom/8192，而非8192个采样观测：
\[
 Z_\psi={1\over8192}\sum_{i,\ell}n_{i\ell}e^{-R_{i\ell}},\qquad J_\psi=-\log Z_\psi. \tag{2}
\]
先混合partition再取log；平均packet CE通常是另一个目标。
online改用原连续softmax、非公平σ、丢无效text，或仅输出概率最高代表叶，均不满足命题。
代表媒体只是展示；源码按概率/source-order选代表，不据target选，代表质量不等于(2)。

另有直接的递归账本核对。记T(Y)=exp(1/64−Q(Y))，Y'为实际更新后的四buffer，
\[
 P_1=e^{1/64}\{\pi_S T(Y)+\sum_a\pi_a e^{4/64}E_\sigma T(Y')\},
\quad
 P_2=e^{1/64}\{\pi_S T(Y)+\sum_a\pi_a e^{4/64}E_\sigma P_1(h',Y')\}. \tag{3}
\]
根Z为exp(8/64)乘八packet的P2均值。展开(3)恰给(1)(2)，无漏policy或重复completion。
这是固定policy求值，可以先按packet计算；不能让actor看target或在隐藏packet条件下先各自取最优。
−log形式是固定η、同单位同目标的条件CE。当前无隐藏的随机past reward；若以后引入，
普通成员平均不自动替代既有risk-filter的未归一化风险质量。

## 4. 哪个训练改善由严格门保证

令J为(2)的reward尚未Q32量化的离散codec目标，J32为逐叶最近Q32后的目标，δ=2^-33。
逐叶误差≤δ与CE单调/平移性给|J−J32|≤δ。若冻结core给L≤J32≤U且
\[
 L_{\rm new}-U_{\rm old}>2\delta=2^{-32}, \tag{4}
\]
则J_new−J_old≥L_new−U_old−2δ>0。允许adapter、flow、heads、policy同时改变，
因为新checkpoint重建完整联合law，没有用旧Q、旧状态或旧转移冒充新候选。

joint_gated/static_gated/factorized_gated每次提交受(4)控制；hold保旧checkpoint。
joint_ungated无条件提交，但也保存真实gate结果，不能替它宣称单调。
soft text质量、soft反馈与连续policy不同于实际byte/argmax/k/16 law；其反向只产生proposal。
梯度不准确不破坏(4)，但(4)不证明其为真实梯度、SGD可达最优或完整encoder训练。
各arm四轮、同初值、全部16proposal预定；eval不用于更新、挑seed或追加候选。
初始interval_input SHA检查证明同一Q32有限law；若声明reward尚未Q32量化的初始law完全同，
接收器还须比较对应count/有理R，不能只比Q32原字。
(4)只控制固定八个train packet；八eval的pairwise区间需独立判正/负/不确定。
没有有效抽样/覆盖和适应选择控制时，participant隔离本身不产生自然总体近优界。

## 5. 固定decoder树内的“全局”边界

固定该checkpoint的adapter/flow/heads/codec；放松policy，使每个同公共history可独立取正整数k、Σk=16。
这个矩形类包括当前NN产生的行，也可能包括bounded-logit NN不能表达的行。
动作partition为q_a时，节点精确最小值
\[
 T_{16}(q)=(\sum_{a=1}^{5}q_a+11\min_a q_a)/16. \tag{5}
\]
证明：每动作先给一单位，剩余11单位的线性目标全交最小q动作；共享参数没有这种逐history自由。

oracle按同h0/mask合并root，按同首action及实际payload bytes合并第二菜单，
不以target、packet ID或私有σ分菜单。同root的action概率相同而在条件化后消去；
context等权/σ公平且同depth过去费用相同，故源码的条件成员平均有效。
若以后隐藏收费、context权或创新law改变，必须重推这一步，不直接复用平均公式。
该oracle可按完整自身输出bytes区分history，实际NN仅读15均值+valid摘要，所以它还可能放松观测压缩。
只有部署合同允许完整bytes信息时，才可称相同观测域的最优反馈；否则仍是更有信息的乐观下界，
(6)作为更保守regret上界有效，但其argmin不因此可部署。

单调端点传播给放松最小partition下界L与候选上界U，共同exp(−1)缩放抵消：
\[
 J^*_{\rm public,16}(\omega)-J_{\omega,\theta}\le\log(U/L)+2^{-32}. \tag{6}
\]
这是保守上界，不说明下端可由共享NN实现，也不是已经执行的oracle部署policy。
固定ω时，若同费用/同dyadic菜单下允许的完整raw-input/history策略类Π_raw包含Π_public，
则有恒等分账
\[
 J^*_{\rm raw}(\omega)-J_{\omega,\theta}
 =[J^*_{\rm raw}-J^*_{\rm public,16}]
  +[J^*_{\rm public,16}-J_{\omega,\theta}]. \tag{7}
\]
第一项仅是合法raw-input到所选完整bytes公共history的额外信息差；第二项还含bytes→反馈→h压缩、
共享参数与输出行限制，并受(6)控制。
Π_raw只能读合法输入与观测，不能读clean target；额外信息若另需费用，不可不计费用就断言类包含。
外层sup_ω J*、自然总体与不同物理allocation菜单不在(6)内；非凸共享训练的全类优化误差仍未知。
动作随机选哪个模态refine，四终态媒体共同评分；policy概率不是同时执行的物理混合权重。
全部proposal hold不与这些命题冲突；factorized proposal的成功/失败仍以同一joint目标验收。

## 6. 冻结encoder需要什么真实可测证据

分开三层：damaged媒体→固定encoder bank；bank→masked-mean/adapter h0；公共history→16维h。
64个真实forward原字、输入/模型/processor/runtime身份可建立本cohort执行对应，不证明后两层信息充分。
冻结bank使有限目标确定，不消除表示差；当前梯度只训练小adapter/flow/heads/policy。
同h0共用root actor；同h0/首action/实际bytes共用下个actor。这是非预见性，不是无信息损失的证明。
有限16个h0逐字不同只说明该有限表能区分，不能推出全域充分；h0及后续h都是16维F32字，
其实际相等可检查，但近似距离、无初始碰撞或相同维数不能排除后续压缩/离散投影损失。

**命题2（可由既有原件核查的有限结论）。** 固定一个batch的八个合法初始输入X与checkpoint，
若h0与mask的相等类不合并两个不同X，且完整合法后续信息恰为action/自身输出bytes/预算，
则在这个有限support上存在X=f(h0,mask)。任意依X及完整history的策略可先应用f而转换为bytes-history策略，
两者每history动作law和(2)相同；在同菜单/费用且允许这些可测策略的放松类中，初始信息差为0。
证明就是有限表的逆映射，再按历史逐步耦合。它不要求训练出f，也不证明原共享NN能表达f或保留history。
一个直接的充分收件谓词是该batch八个root key各不相同；允许相同X时可核完整input bytes的fibre包含关系。
此结论仅限所列有限support与完整bytes观测；不会给自然输入域覆盖、近似稳定性或下一新视频的界。

应保留各层原字、合法菜单及条件联合(next public state,reward,fees,done)，并固定同history分组。
[E]的fibre界需要对相关fibre内所有允许续策一致控制，不能用当前访问点的平均重构误差替代。
若已有有效逐条件joint误差ε_k、成功匹配时总reward差δ，则可复用既有
\[
 \epsilon_{\rm path}=1-\prod_k(1-\epsilon_k),\quad
 |J-\widehat J|\le\Psi_1(\epsilon_{\rm path},\delta,D),\quad D=73/64, \tag{8}
\]
其中δ*=min(δ,D)，Ψ_1=δ*+log[1+ε(expm1(D−δ*))]；k也包括需要比较的初始输入阶段。
实际policy行差须计入ε_k；新旧encoder坐标提升到共同history，非假定相同维度就是同状态。
结合[E]的代表状态2e+τ界才能论有限fibre决策损失；当前总体条件半径仍unknown。
连续真law与有限经验law的TV通常不能靠频率表变小；需[P]指定的payoff类/W1/独立验证条件。

**反例1（融合不充分）。** 在合法向量形状域取四个不同坐标的单位向量(e1,e2,e3,e4)，交换前两模态。
它们F32求和/除4均精确，masked mean相同，任何后续adapter都得相同h0。
若合法任务需按哪个模态含e1取不同动作且无额外观测，h0策略不能同时最优。
这是表示结构反例，不声称冻结encoder实得这些向量或本16packet发生碰撞，更不是target可见oracle。

**反例2（连续距离不保离散policy行）。** 对归一化权重p=(.2+t,.2−t,.2,.2,.2)，
t=0的稳定tie把最后余单位给action0；任意充分小t<0转给action1，两行k/16的TV=1/16。
连续投影没有跨tie的统一Lipschitz界；实际F32字是离散集，不声称其字间距可任意小。
实际行差可从原count精确核TV=Σ|k−k'|/32；head argmax/bytes阈值也需独立误差界。
embedding cosine/L2或unit norm单独不能替代这些可测对象。

## 7. 对应实际记录的验收条件与收件边界

以下是确定性收件规则，不新设手算常量实验；实际执行/资源仍由ROOT冻结。
1. 绑定[S1–S4]/[C]/原core、17完整checkpoint、外部准入BANK_MANIFEST与源前后字节；失败和hold不删。
2. 每树9行k/73叶/76payload，按F32原字精确重算largest-remainder、路径count和1024；
   由对应4个payload的有理q复核Q、深度费(1)、R、ties-even Q32；八树重建584/8192原core输入与SHA。
3. 旧/提议/保留checkpoint链精确；三个gated arm iff(4)，ungated例外明确；4×4proposal和17原参数完整。
4. 同public_history的h/p/count一致，remaining/action路径和STOP/forced费正确；σ/target/ID无额外actor输入。
5. 核固定16participant、8/8隔离、damaged/target规则及64原forward的输入/tower/向量。
   worker仅验forward_record_sha256形状，未读原forward记录或认证producer，必须由bank的外部准入补齐。
6. 核oracle公共分组、条件权、T16端点、同checkpoint的L/U和Q32补偿，只报告(6)。
7. 核完整结束、224树/28严格batch/4oracle/16proposal与真实CPU/RSS/wall；资源失败保留前缀，不称科学完成。

这些规则能复核数值记录之间的一致性，但不是从hash独立再现全部执行。
全部prefix payload及gradient数组未保存，只有hash、反馈/score和必要摘要；
因此不能由当前包独立重算所有codec质量、public_key的原bytes framing、神经forward或实际梯度/update。
完整checkpoint建立参数身份/链，hash不证明训练来源；代表128媒体不补齐17024prefix。
严格区间需绑定原core与实际求值原件，不能仅见非零hash就信任浮点声明。
若要求更强独立重算，须另批准所需原件/资源方案，不把现96MiB合同称作完整轨迹可重建。
没有完整原件时，更强谓词应保持unknown，而不是降低标准自动pass。

## 8. 运输与未完成条件

自然bank最终media/prepare已恢复原PTS、center-nearest、音频插值及32767 PCM合同。[B]
P仍要求其固定全16 GET成功原件；旧GET的3完整/6partial/7未尝试不能组成bank。
未来分段+assembly需独立schema：绑定旧失败、各复用prefix/新segment、16固定ID/URL/长度/MD5、
完整最终SHA和正常结束；不改变旧failed，也不把3个视频代替16个。
新prefix验证只证明一次读盘，不能提供未来持续lease；本页不修改P接纳尚未完成的assembly。
当前结论是有条件方法与可核谓词，非自然实验成功、部署接受或无条件全局最优。

## 9. 精确来源

[S1] neural_media_codecs.py：7f2c83f45169bc53bdc63029402d00bc070f9ceb，194行。
[S2] neural_media_model.py：ba632fa504946c2a1f5d90898bc90dbe1fe1b085，198行。
[S3] neural_media_tree.py：15d0c6b38aeb922751cbaf5d9e2ab8a167adfa16，259行。
[S4] neural_media_worker.py：2e63e87a3420cf9753f15137d477eae175240d0f，450行。
[C] 合同fafa1786d333438fdb7765fc7aa5c10f915070ce，105行；core e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40。
[D] 神经媒体设计V2：bbdca2aee9000bda89f6cbca948b7da17751f135，149行。
[E] encoder决策价值：13639851a146174d1f89eb4f69e32acee5f28fb0，207行。
[J] 联合模型/policy：6925356adbc596d4a3f064b65b810f79d42e5338，190行。
[P] 总体joint误差：b51cea8aeb903ee71a202fc94aff217abdeb28ad，260行。
[B] 最终bank DELIVERY：4c8982a2981cabc1e078a6207bb7f0c875acf599；原目标2e045f18b4221908e2aed324526cf4a88316e720。
源码本次从Git四件全字重取，确认与已读store仅结尾换行差；现有合同与关键理论全文/所述段落复核。
没有将“下载全文”冒称已重新逐行审完所有历史理论。
