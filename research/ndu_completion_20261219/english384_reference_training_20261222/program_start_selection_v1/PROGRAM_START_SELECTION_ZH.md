# 程序起点选择：最小同law扩展

状态：source-only；0候选/模型/fit/H/宿主/Git。既存失败与质量门不变。依据已全文阅读的clock bf34e57af52475651c9aeaa2fc2d869c0c061fd4（18142B/SHA7d846af8c44807b65ebc9185abc0c7034b2476107347d1daf61f13d9ceafeeed）219–360、397–400行，及oracle188ea6db…和接口b4ca5b20…。runtime replacement已清空旧raw cache；本稿依据本轮已读正文和对话保留文本，不声称完整旧cache仍在。

Root提供近似差：queried相对cheap约−0.0899408233，scalar oracle-policy gap约0.09748970295，差额约+0.00754888；cheap风险预算(10,11)/64。未读取新actual，不把小数当认证区间。

## P1 三种选择语义

C为原cheap fixed_LR_emit；A为原queried族。原new_state明确program在观察episode之前固定。源码profile中C是prefix2+Refine2+head2，共6服务、费520/4096；queried root action0先付router，共7服务、费521/4096；最长adaptive LR为11服务、525/4096。此为逻辑profile，非新实测/物理价格。

训练/部署阶段预承诺C或某个A，没有新增在线selector。若任务还计离线选型成本，须另计，不能称整个选型免费。非恒定I0 selector则必须具有真实输入、算术/时间/资源和失败合同；σ(I0)-可测不表示计算免费，prefix embedding虽由文本确定，也不能在编码前使用。

付费gate之后运行C后缀是charged-C，不是原C。原root action0正是这种情况。另加query占用原router+critic≤3、post-prefix deadline9；不能保留最长旧suffix却隐去新增时间。复用原router/ABI时仍属于原charged族。

## P2 全局预承诺并集的最小实现

先要求C与A绑定同一law、I0 partition、EP11范围、任务/费用单位、terminal错误定义、两风险预算。相同I0的support/质量及起始clock/P/ledger必须吻合。目录为{C}∪A_B，A_B只含满足共同根预算的完整paid策略。

无需重建图。cheap认证区间[Clo,Chi]且有真实可行完整见证；paid输出上界U及可选可行见证下界L。并集区间为：
L_union=max(Clo,L若存在)；
U_union=max(Chi,U若paid仍可能可行)。
paid已证infeasible则仅cheap；work-limit的upper仅条件于可行也仍可用于并集上界，不能据此造见证。未准入且无合法upper则U_union为unknown。可报告达到lower的完整程序见证，并列优先cheap；这是数学lower证书，不等于采用批准。实际切换还须paid见证风险合格、实现lift/完整费用合格且L_paid>Chi，否则部署仍保留cheap。所有receipt/风险/费用保持各自程序原件，不能拼字段或路径。

证明：完整程序集合的sup为两个sup的max；lower来自其中真实见证，upper分别覆盖其集合。风险用同一根质量，baseline是确切可行元素。这个合成不新增oracle/model调用；若实际执行合成器，其小量控制工作仍须记录。

等价图证明：每个I0 cell增加C/A配置choice，所有新choice共用同一常量key，roots只指新choice。全表在各cell只能选同一程序，因此恰好是上述并集。key不能含I0/gid/support/label。零时节点仅表示before-episode配置，不是免费的在线gate。这个构造会使兼容搜索更大，实际优先用外层max，不改现有oracle。

## P3 何时足以排除仅改critic

令U_A真正上界原同图/同law/同完整费用/同公开信息合同的所有paid策略，C有区间[Clo,Chi]。可以只放松两风险或同key一致性来得上界；不能更换过滤/conditional operator后仅凭“信息更多”断言上界。

因为A_B是A子集，
sup_{π∈A_B}(Vπ−VC)≤U_A−Clo。
包含C的预承诺并集最大改善≤max(0,U_A−Clo)，C自身差为严格0。U_A≤Clo足以排除仅改critic的严格收益；更紧风险oracle U_AB≤Clo同样足够。A_B已证空时只有C。

+0.00754888只表示旧paid族可能剩余的窄窗口，不证明风险可行或critic可学。Root所报旧candidate两风险各多1/64，它不能作为A_B的可行lower；但相减诊断本身不要求该candidate可行。利用它须有完整可执行、风险可行的见证π，且Lπ>Chi。蒸馏成critic后另核输入/动作lift、同费用和风险；joint objective下降、平均MSE或scalar regret都不自动给风险可行性。若证实同任务执行损失≤ε，见证优势δ只能转为δ−ε；成本需在原J中或经正确comparison界进入ε。

## P4 该全局差额不能界新的I0条件程序

两公开I0 cell等权，C完整值为(−1/2,−1/2)，A为(−1/4,−3/4)，两程序风险均0。全局A−C=0，但逐cell选A/C的未收费relaxation为−3/8，比C高1/8。故仅凭旧scalar全局gap，不能排除或上界新的条件hybrid；这个例子不是给免费selector执行授权。

真正条件程序须把gate放在实际公开阶段：若用raw I0，可在prefix前；若用encoder packet，必须先完成原两prefix。gate服务先reserve、保持held P、付时间和完整运算，成功只返回合法标记，再进入实际continuation。按原公共key给同cell同动作，不带world/label或未算字段。

post-prefix共享时两prefix只发生一次，branch从同一个真实clock/ledger/cache出发；不能重新new_state抹掉gate和prefix费用，也不能restore已完成/失败session。若gate fail，已耗费用及原失败/缺输出规则保留，不能自动声称返回一份从未运行的cheap pair。

要保持原cheap可行，应在更外层保留预承诺C，与完整gate程序并列。gate的C分支本身不能继承原cheap值。任何“免费I0选择”的联合图只能明确作上界relaxation，不能作为可执行lower见证。

两风险仍是根Σ_i m_i e_{ij}≤(10,11)，不是强迫每cell都≤该cell的cheap风险，也不能各节点独立换最坏law。新conditional族应在完整同law图、全公共binding和真实gate费用下求upper；现有old-paid上界不代替它。

## P5 选择成本不能直接从NDU值减名义fee

当前flow R_{a,d}(y)=4Ey/[4+(1−E)y]，E=exp(4ad)，y∈[−4,0]。令x=−y，则新增不揭示信息的同P时段损失为
y−R(y)=(E−1)x(4−x)/[4+(E−1)x]≥0。
在0与−4处损失为0，因此仅用全盒不能给统一正时间罚金；不能宣称“一次query必吃掉0.00755”。

如果真实entry值有更窄认证盒，可用原exp区间和上述公式求损失界。多个已公开I0 cell必须逐cell做正确gate/flow再根聚合，不能直接R(全局平均upper)冒作upper；R严格凸，这个偷换方向不安全。

额外终端fee c也不是现金平移：R(y−c)通常不等于R(y)−c。应把费用放入完整terminal再走原backup，或使用已证明的同law comparison。固定policy且G、G−c都留在盒中时，R'∈[E^{-1},E]，可沿实际路径和条件均值运输费用；例如同图总时间≤T、a≤a_max、c≥c_min≥0时，可得费用效用损失≥exp(−4a_max T)c_min。它要求同一policy/时序/边界和合法费用放置，不能直接套到改变菜单/信息/失败law的gate。任何已认证不可避免的净损失κ若使U_A−κ≤Clo，就可进一步排除该映射后的paid族；κ不得猜测。

## P6 同μ与实际接合边界

当前结论固定一个law。若以后有多law集合，比较应保持同一μ：Δπ(μ)=Vπ^μ−VC^μ，风险也同μ。不能用两个独立min之差代替共同μ改善，也不能把逐节点最坏μ拼成矩形新law。一个排除robust严格改善的上界是inf_μ[U_A(μ)−Clo(μ)]≤0，但每个U须覆盖同一个允许策略类；各μ选出的不同见证不能拼成一张策略。

本增量没有改原门或原负结果。它给出最小的全局配置证书合成，以及必须另收费/另准入的条件gate接口；不宣称新多模态、物理价格、HIA指令、训练改善或总体统计泛化。
