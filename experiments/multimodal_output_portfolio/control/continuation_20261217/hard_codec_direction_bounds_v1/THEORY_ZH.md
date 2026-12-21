# Hard codec / F32 / Hamilton：有限方向的严格质量界

状态：静态数学与源码核对；没有模型、VJP、Gram、LP、codec、H、接收器、AST/import 或分支 ref 执行。本稿不修改已冻结的 cell-reserve producer。当前正式接收点仍为 5f668… 的 80/96 partial anchor，θF 仍为空。ROOT 新收到 R3 producer normal/selected quarter，但 cold 尚待完成；不能据此改写接收点。

## 1. 实际对象与源码

设 θa 是完整接收的公共锚点，θ0 是原 677d… 参数球心。给定冻结名义方向 D，实际候选不是实数 θa+λD，而是原程序逐词 F64 运算、box 投影、F32 ties-even 写入后的 Uλ(D)。保护四块直接复制原字，包括负零。λ 仍取 {1,1/2,1/4}。

所有结论都针对同一个 Uλ(D) 的 8 context×3 law×4 modality 共96行。门槛仍是原 κcm；没有新增 Q≥Qanchor，没有用 H/S 代替质量。概率是同一参数下完整73物理叶的 law，不能逐叶任意拟合。

numeric quality 为
    qp(z)=1−Ep(z)/Bm，Ep(z)=Σj(zj−yj)²，Bm=nm Lm²，
    (n1,L1)=(3072,255)，(n2,L2)=(16000,65535)，
    (n3,L3)=(12288,255)。

目标、长度、modality、payload索引固定。Qlc m=Σleaf P_l(leaf) q_payload(leaf,m)。这是线性期望；joint quality的min、递归cubic、Q32终端不能直接套同一线性公式。

已核源码：
- neural_media_codecs.py，Git 1e6ede5207f0a41ab642e5d551460e025e1b5f97，全文293行：155–184编码，187–236解码，239–250反馈，263–291质量/fee/Q32。
- neural_media_model.py，Git 281650ab9c84f747bf87d44b771c5837e12ae51b：79–104实际initial/policy/head/advance。
- neural_media_tree.py，Git ae8ae423f7811f6b896e9da2039fe07a426b9b0f：364–457当前text-memory路由。
- actual_ndu_assessment.py，Git 496220f29ebef58f818ae9a0331ce38c8f664295：52–125三law与73叶，129–174原实际质量/一次fee/Q32。
- fixed_cell_quality.py，Git 0b31bf90c0f0883671fee530d47bacb8834d662a：只将legacy三质量标量的叶mass detach；媒体→反馈→flow→后续head仍连接。

三个证明层次：
A. 从真实F32词/整数样本得到点态精确证书；
B. 从已经证明包含真实F32词的区间得到保守证书；
C. 从θ方向自动产生这些区间的神经算子证明。
下文闭合A/B的代数；C不能由一次VJP测试或历史residual自动获得。

## 2. 真实量化器必须保留F64中间舍入

记RN64为binary64最近偶数舍入、RNZ为整数最近偶数舍入。实际F32 head word v精确提升，−1≤v≤1。

音频：
    s16(v)=32767v，z16(v)=RNZ(s16(v))。

32767×F32在binary64中精确：有效整数最多24位，乘15位整数最多39位，指数仍在binary64正常范围。这不是忽略一次F64误差。

图像/视频：
    s8(v)=RN64(127.5 RN64(v+1))，
    z8(v)=min(255,max(0,RNZ(s8(v))))。

合法域内0≤s8≤255，所以clip不激活。该机器映射不是理想实数127.5(v+1)后直接取整。反例v=−2^−149：v+1舍为1，s8=127.5，实际z8=128；理想实数s小于127.5，理想最近整数为127。这是纸面舍入反例，没有新数值执行。

在标准RN64语义下有保守包络
    |s8(v)−127.5(v+1)|
       ≤127.5·2^−53+2^−46=511·2^−54<2^−45。

先界加法再界[0,255]乘法。该误差小不意味着整数输出相同：阈值处任意小误差也可能改变一个样本。

PNG封装、PCM WAV、固定无损AVI不增加有损重采样。前提是原emit/decode正常、长度格式完整、head有限且在域内；格式错误/缺失/非有限不是“小扰动”。

## 3. F32区间→整数事件→严格质量下界

给每一head坐标闭区间 Ij=[lj,uj]，必须已证明真实F32词属于 Ij∩F32∩[−1,1]。交集为空则拒绝该包围。取集合中最小/最大F32词vj−、vj+。两个真实量化器均单调，包括RN64/RNZ/clip，故
    zj−=zm(vj−)≤zj(actual)≤zm(vj+)=zj+。
半整数边界必须保留ties-even，不能一律floor(x+1/2)。

平方误差凸，故
    Ep(actual)≤Σj max{(zj−−yj)²,(zj+−yj)²}，
    qp(actual)≥1−Σj max{(zj−−yj)²,(zj+−yj)²}/Bm=:qp−。       (1)

这是相关shared-head可达集合上的保守下界，不声称坐标盒端点可同时达到。整数端点均在合法采样域时0≤qp−≤1。

对锚点z0，令rj=z0j−yj，候选增量δzj∈[aj,bj]∩Z：
    Δqp≥−Σj max{2rj aj+aj²,2rj bj+bj²}/Bm。                 (2)
若a/b不是整数先ceil/floor并核非空。只有独立盒可达才可把右边称真实最小值；一般只称lower bound。单点区间贡献精确。

单事件σ∈{−1,+1}：
    Δqp=−(2σr+1)/Bm。                                       (3)
必须按残差符号判断收益；跨阈值本身不等于改善，不能删去δz²。

legacy law的叶概率是count/1024。令Cp为该行使用payload p的叶count之和，则Cp非负整数、ΣpCp=1024：
    QH=1−ΣpCpEp/(1024Bm)。
同一Hamilton cell内Cp固定，原κ门等价于
    ΣpCpEp≤floor(1024Bm(1−κ))。                              (4)
不假设κ本身在该格上；floor处理一般有理门槛。这是任意经验Ê之外的精确整数SSE覆盖目标。

结构性必要条件：若该行所有计分payload整数都不变且legacy叶law不变，则QH严格不变。原本QH<κ的行不可能在这个子集中恢复。缩步可避免坏路由跳变，也可能完全停止所需媒体事件；这只排除该子集，不证明原非线性问题不可行。

## 4. 由payload界得到三law的共同质量界

定义占用 πl,p=Σleaf:payload(leaf,m)=p P_l(leaf)。π非负且Σpπ=1。若实际law已知，
    Ql(actual)≥Σpπl,p(actual) qp−。                         (5)
它使用同时成立的下界，不能叠加各payload独立的“最好情况”。

只知锚点law P0及物理叶TV上界εP时，对逐叶下界向量f，
    Ql(actual)≥P0·f−osc(f) εP，osc(f)=max f−min f。          (6)
证明：实际q≥f，概率非负；再用同总质量signed measure的TV不等式。可与合法域下界0取较大者，收紧的是证明界，不改变实际质量。

对一个节点正raw w，S=Σw、p=w/S；候选w+δw，S'=S+δS>0：
    p'−p=(δw−pδS)/S'。
故TV(p',p)=Σ|δwi−piδS|/(2S')。若||δw||1≤ε<S，则
    TV(p',p)≤ε/(S−ε)。
continuous actor q=(1+11p)/16，TV缩放11/16。只有实际raw-word包围或真实δw才能代入；Kc或F64 VJP不自动给此包围。

当前两层树，根actor TV为ε0、八后继为εn时，
    TV(P',P0)≤ε0+Σn=0..7(q0,n//2/2) εn+1。                 (7)
可按相反替换顺序使用新根占用，取两个合法界中较小者。STOP是吸收分支；八后继不是连续执行八步。

fine64的latent Nf=2^60、最终分母2^64。源码每节点TV(fine,continuous)≤33/(40Nf)，所以同一点两层law满足
    TV(PF,PC)≤33/(20Nf)，QF≥QC−33/(20Nf)。                  (8)
quality范围为[0,1]；可再用振幅收紧。严格连续下界足够宽时可覆盖fine，而不要求极细fine cell固定。恰好卡κ时仍需实际fine64精确门。

legacy不是fine64的小误差版本。固定完整counts时可用原exact mass；未固定时必须用新counts或完整包围。PARTITION_UNCHANGED不能推出counts不变。

## 5. Hamilton机器cell与可信方向余量

五合法动作的residual quota N=11。对实际正F32 raw，Ui=2^149 wi∈Z≥1，T=ΣUi。固定非负floors ki和winner set W，要求|W|=11−Σki∈{0,…,4}。最小index赢tie。完整条件为
    11Ui−kiT≥0，
    (ki+1)T−11Ui≥1，
    11(Ui−Uj)−(ki−kj)T≥δij  (i∈W,j∉W)，
    δij=1当i>j，否则0。                                    (9)
还须全部Ui≥1、原五动作合法、counts=1+ki+1{i∈W}且总和16。必须核所有floor及winner–loser行，不能只保留历史最坏行。

将一行写为g·U≥δ。真实整数包围Lj≤Uj≤Rj给出
    min_box g·U=Σgj≥0 gjLj+Σgj<0 gjRj。                     (10)
若该值≥δ，实际必过。对相关可达集合仍仅是保守充分条件。

若用raw实数单位，门是g·w≥δ2^−149。预测w~及已证明误差|wj−w~j|≤εj满足
    g·w~−Σ|gj|εj≥δ2^−149                                  (11)
即可认证机器行。可先收紧到F32网格再用(10)，避免F64混算极小整数格门槛。

锚点弱tie gap=0时，负directional slack不能由任意正缩放修好。双侧误差下预测0也不自动足够；需一侧误差符号、结构性精确零或严格正校正余量。half-gap只认证formal affine行的符号，没有(10)/(11)或真实词不能称机器cell保持。

参数写入也属误差来源：区间须覆盖原Uλ(D)的F64乘/加、box和F32RNE。仍逐词核θcandidate−θ0的原半径，不改球心。三λ全报告，存在性只需同一个λ满足全部96行，不要求三点全部可行，也不能每行各选λ。

## 6. 用严格界替代经验reserve的正确量词

把当前保存ai=(Ac)i仅看成exact represented有理数。若对固定D、λ已经证明真实质量下界Li(D,λ)，定义
    Ecert_i(D,λ)=max{0,Qanchor_i+λai−Li(D,λ)}。              (12)
则无须假定ai是hard-map导数，就有
    Qactual_i−Qanchor_i−λai≥−Ecert_i(D,λ)。                  (13)
λai≥bi+Ecert_i、bi=κi−Qanchor_i，足以推出原门。

Li不是免费输入；式(12)首先适用于有限实际方向的点态认证。若想提前将E放进LP的固定RHS，必须证明同一方向集合C上
    ∀D∈C：Qactual_i(Uλ(D))−Qanchor_i−λai(D)≥−Ei,λ。
历史max(−R)只覆盖旧样本；新媒体校正Ê仍不满足该uniform量词。

不依赖Taylor的替代：先固定少量整数输出区间模式，用(1)/(5)/(9)计算其严格质量和路由条件，再找一个方向使真实F32输出包围落入这些模式。这是共享参数的可达性问题，不等于任意逐样本拟合。本稿没有执行模式搜索。

## 7. 现有F64伴随验证没有自动闭合的部分

primal32_adjoint64.py，Git6072b1074c5e68543b494dda9a62709d829f7ca4的forward仍是原F32 TF.linear/tanh/softmax；backward定义F64 continuous lift。216/960/24通过是该lift的有限数值一致性，不能当Torch全域误差界或hard-map导数。

_Tanh32使用保存F32输出的1−y²；policy使用声明的正规化Jacobian/F64 slope；feedback为实际常量加soft−reference；alias在锚点共享tensor。由此不能直接写“原函数C²，所以R≤L||D||²/2”。

若用Taylor，需要另定义与本地lift相容的光滑extension、证明整个区域的二阶界，并另界codec/kernel/F32/alias变化。仅锚点值/Jacobian相等不提供邻域结论。

可以闭合的两级：
1. 已有真实词/解码整数：点态计算上述式子，没有新forward，也没有未来uniform声称。
2. 新的sound interval组件：每个实际算子须有enclosure，包含参数写入、underflow/FTZ/库近似和实际CPython反馈。当前缺此证明时应返回“包围未认证”，不能用猜测1ulp补洞。

codec/路由的整数代数已明确；普遍θ→实际F32输出包围和共享输出模式可达性仍是实质阻塞。

## 8. R3目前实际证据的限定纳入

ROOT正常取得producer RESULT bfa6e250081be1c7578ef82c01c37eb29d55d5ad、decision 5b1705cf1757267ec7a4025137e4e67ff26047ab、manifest 5e5dd84a47936cf3a9e2133d5787686f2ee9dcd3，本稿逐字读取了RESULT/decision，未重算科学数据。

保存decision显示：all_exact_predictive_guard_rows_pass=true，zero_gap_failure_ordinals=[]；三实际端点均CELL_EXIT且partition UNCHANGED。half与quarter通过原actual filter，quarter排序优先；无点通过原96共同κ，θF=null。cold尚待ROOT独立接收，故不得把producer选择直接当新adoption。

这些事实说明本次预测guard通过并未在三个真实端点保持cell；它们不定位具体是K数值、非线性/反馈、参数写入还是F32 routing-word舍入。要辨别，需要对应完整raw预测/实际word及局部guard行；本稿没有凭总布尔归因，也没有要求改变原接受规则。本稿的新(10)/(11)明确补的是“预测→真实词”之间尚未认证的误差余量。
