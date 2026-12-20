# Full-θ Phase I 独立静态评审

## 结论

已全文审阅本轮固定的 NEGATIVE_RESULT_ZH.md、THEORY_ZH.md、IMPLEMENTATION_PLAN_ZH.md 与 SCOPE.json，并核对 TRAIN_EVIDENCE.json 的完整字节身份、结构，以及所列全部训练质量行、决策和结构字段与原 train 文件的同一性。本次没有运行模型、VJP、solver、科学接收器、项目测试或 H，也没有移动 Git ref。

在当前明确的纸面前提下，未发现推翻“共同质量恢复，再从同一可行 checkpoint 作公平两目标比较”这条路线的数学反例。原96质量门、文字上限等号、Hamilton endpoint guard、实际不回退、代理误差边界和失败状态均得到保留。本结论不认证任何恢复候选存在或可执行包已可启动；当前没有新 source/INPUT/PROCESS。

执行合同冻结前应明确以下五项。其中第一项是当前措辞的具体不一致，其余是尚待实现时作出并绑定的选择，不能留给实际结果来决定。

1. 新 trust-region 是 L∞ 半径，旧 1/8 是名义 L2 步长帽，不能只因数值相同而称“沿用原半径”。
2. 恢复后主 NDU 改善必须明确参照 θ0 还是 θF；两段收益分开报告。
3. 强 mean 对照应由完整、同预算、合格的 mean 家族决定，不能遗漏其未被 mean 分数选中的强 NDU endpoint。
4. 新质量/目标代理的精确定义、represented policy 归一化及导数路径必须写入源码合同。
5. 旧 heldout 已被本项目评估过；新选择必须只用 train，报告也不能称为新的一次未见测试。

## 1. 审阅对象与真实验收状态

本轮读取固定到以下内容，而非未来可能同名的新稿：

| 文件 | 字节 | SHA256 |
|---|---:|---|
| NEGATIVE_RESULT_ZH.md | 10510 | e719e0a8c43ff99820ef856600502339eaa28ed7bf39220039e55144715bfbf5 |
| THEORY_ZH.md | 17579 | faaa79e2a9fac835bc0027f5721bd4a2858264c412a44a9234381efa5ca0deb5 |
| IMPLEMENTATION_PLAN_ZH.md | 10267 | decf55c843905a3334479f79387476c1e02090dcc266875a2a9b6248c035a74d |
| TRAIN_EVIDENCE.json | 157333 | a7adec9c632a76af3fbd4669e703a32826f7e9579be5648bf3778b13c4714544 |
| SCOPE.json | 4199 | 77f5d690ec43fc75c0f42a57ae04cf3c9d95dfe265577c1e63c0b82f442fcac1 |

正常全文读取：00653b、d7c374、50155a、2cc5e0。完整字节身份：006aeb。TRAIN_EVIDENCE 的原文件 pins、原 κ、完整原 train 决策、三个 checkpoint 的9组全32质量行、全部所复制 profile interval/available、72节点Hamilton计数/每 checkpoint、根/子公开成员列表及 ROOT 接收 train 选择，均经 metadata-only 精确字段比较；e1d7c8 exit0，124次同一性检查。没有重新计算质量或 NDU。

三个独立接收器已由 ROOT 正常执行；本次只读取其保存结果身份：
- identity v2：134616 B，SHA ece82839237282402e9349a24adbb9402e9873fddc9b6b484a95f954fadb4859，14638906 checks；
- rational：499268 B，SHA 7a8c15198977375d46861a834ba2c454d3c5f325ab0f378e43867c1c13e4a047，632850 checks；
- media：433687 B，SHA 51b7e9c0ab4aa962dd6ca70c52b937a7b518921e49b48105c628fc881d86f128，380942 checks。

这使原 actual quality/law 负结果有独立验收支持，但不会把 selected=null 改成科学成功。本文使用的训练事实不依赖新查看 heldout 分数；只读取保存接收器的顶层状态与身份，没有用其 heldout 数值选方法。

## 2. 已确认的数学与语义

### 原 κ 与新增 baseline 不回退没有混淆

Q_{law,c,m} 的定义是同一 checkpoint 的原物理叶质量期望，每 law 各32行。b=max(κ,Q0) 被明确列为新任务的额外不回退要求，未回写原训练资格。这个区分正确。

当前 θ0 在 continuous/fine 下均有16行原 κ 失败，不能称共同可行 seed。共同 Phase I 只按真实质量残差选择，不按 NDU 打破质量恢复平局；因此不会把某一训练目标的优势偷偷用于恢复起点。原 baseline 保留为原件，但不能回退后标注 feasible。

### 文字上限等号正确

全叶正质量且z≤1时，E[z]≥1等价于每个正质量叶z=1。所有24个 text/law 条件须保留，但不能要求严格正 slack。最小 token ID 的 argmax 规则所需严格/弱不等式方向正确；EOS普通位置与保留位置63的区别也正确。

有限 logits 下实数CE>0与F32可能loss=0已经区分。无论代理返回多少，都不替代实际UTF-8字节 equality。三个view仅为每个context的内容证明简化，未删除每树19次text实际调用。

### Elastic模型的结论范围正确

在当前接受点保持baseline nonregression、K为所写闭box/trust-region的前提下，d=0、t=Ψ∞是可行点。把t截到该已知可行值、s截到t后，变量集合紧；三层字典序问题的存在性论证成立。H正定可用于最后的唯一最小H范数方向，但它不是实际神经网络最优性证书。

t*=0只认证所写线性模型。没有a与真实质量梯度的误差界，就不能证明actual endpoint可行。文稿明确保留这条边界。真实(Ψ∞,Ψ1)严格下降接纳只证明有限已接纳序列的性质，不保证零残差可达。

### 三 law 与 Hamilton 正确保留

Hamilton floor/remainder/tie cell条件正确；固定counts是当前局部proposal的endpoint条件，不冒充覆盖原全策略类。fine64与continuous共用提案梯度可以作为明确近似，前提是各自actual截距/阈值/完整32行仍分别验收；文稿已保留。

Hamilton TV推导正确。m是0至4整数，top-m余数和s≥m²/5，故TV(H_K/K,p)≤6/(5K)。相同checkpoint/实际codec机会核下，得到动作界3/40与33/(40N)，再经最多两次动作分配得到叶law界3/20与33/(20N)。该论证不覆盖不同θ的内容/反馈变化，也不能在等号阈值上用“很接近”代替门。

### 同raw head的codec界正确且足够克制

audio乘32767对F32输入的有效位数在binary64精确乘法范围内。image/video两次binary64舍入用2^-44作绝对保守界足够；再加最终整数舍入1/2及clamp的非放大性，所写2e/D+e²/D²平方评分界有效。

这个引理比较的是同一实际raw head下的理想连续评分与实际整数评分。它没有消除frozen-feedback代理与新actual feedback路径的raw head差，文稿已明确不能把它升级为完整梯度/有限步长误差证书。

## 3. 需要明确的五项执行选择

### R1：1/8的度量确实改变了

IMPLEMENTATION第3节写“名义半径沿用原1/8”，而THEORY的K使用||d||∞≤ρ。原shared_ndu_step中的名义更新具有L2步长帽1/8；新L∞帽1/8仅保证||d||2≤sqrt(827123)/8，二者并不等价。最后H范数最小化也不会自动恢复原L2帽。

允许采用新的L∞局部模型，但请明确写“新定义rho_inf=1/8”，并记录与旧步长度量不同；或另行约束/固定缩放到原L2名义帽。若后置缩放，应重新报告缩放后的模型残差，不能沿用未缩放的t*=0。实际F32编辑范数仍单独保存，不把名义实数步长帽当成逐字舍入后的严格帽。

### R2：θ0、θF、θarm的比较基准应各自命名

THEORY第7节与IMPLEMENTATION第4节使用“原2^-32改善标准”，但尚未明确比较参照。建议保存三个不可混用的差：
- 共同恢复贡献：J(θF)−J(θ0)；
- 目标更新贡献：J(θarm)−J(θF)；
- 总贡献：J(θarm)−J(θ0)。

若要称目标更新带来实际NDU改善，应对第二个差使用原有理区间下端及2^-32误差裕量。若仍要求相对原实验起点改善，应另外验第三个差。可以采用明确的其他验收组合，但不能在结果出来后换参照。Phase I本身只按质量选点，故θF的J可能下降；其可行性成功与目标改善必须分列。

### R3：强mean对照应有可执行选角规则

“mean更强时如实保留”方向正确。冻结时还应明确完整候选池、原失败候选的报告身份、当前共同seed的资格、各endpoint合格性与并列规则。

当用主NDU比较训练目标时，至少保留同预算、实际合格的整个mean家族在主NDU上的最强值，不能只拿mean指标推荐的一项当唯一对照。旧失败候选可以作诊断分数对照，不能混入可接纳家族而伪装已通过。候选列表完整保存不等于允许NDU臂从mean家族取最优后宣称“NDU训练胜出”。

### R4：新proxy及normalization链不能留隐式

新非text codec-aligned内容代理、text常量1、原soft_quality，以及mean/NDU两臂使用哪个terminal代理，需明确命名并绑定；不能把新proxy的VJP叫作原冻结proxy的重跑。所有实际目标/门保持不变。

原softforward在policy后先p=p.double()，再p/p.sum()，然后q=(1+11p)/16。这条归一化仍附着在梯度图内。represented F32五个word之和不能被当作精确1。新quality_proxy_outputs应保留归一化的导数，并包括根reach与child law的乘积法则。其实际有限精度计算还只是proxy导数，不能冒充精确有理actual law的导数。

48个unique质量VJP是当前代理共享定义下的上界，不是96行被删减；fine行复用gradient但保留不同截距/b/门。若matrix-free反复调用同一VJP/JVP，实际调用数必须单列，不能仍只报48。

若未来把严格Hamilton/text不等式真正加入solver，命题2的闭集紧性不能直接照搬到带开面的可行集。可保持它们为actual endpoint guard，或显式选闭子集/固定margin并证明当前可行点与残差条件；不能用未声明容差把严格比较改成通过。

### R5：train-only新选择与旧heldout曝光分开说明

当前文稿记录曾读到含多个split的截断回包，并改用显式train提取，没有声称从未见过该文件，这一点正确。后继新源码仍应在完整训练候选和TRAIN_DECISION_FROZEN写出前不载入新heldout评分。

但旧原实验已经评估过同一heldout。本轮只能称同一固定heldout的描述性后继复核或事先冻结的检查，不能重新称为从未使用过的独立新测试。无论选中候选heldout是否失败，都不能回传修改恢复方向、超参数或训练选择；失败保留。无需为本次静态评审另采数据或另跑实验。

## 4. 实现接入时的窄检查项

恢复anchor应同时绑定θ字节、actual树、96个Q0、原κ、b、canonical 72-node counts、root/child成员与文字target。对后继多round要区分不可变θ0/Q0与当前θk；不能每轮悄悄把baseline不回退参照降低成上轮值。

actual endpoint必须以新codec反馈重新建树，再核counts与成员；只在旧feedback代理图上测cell不够。即使分组成员相同，public key字节、actor/state与输出仍需真实同历史一致性验证，文稿的职责划分正确。

所有候选在实际F32 RNE后验门。多个λ得到相同字节时，可合并pure-data验收结果，但若减少原先承诺的模型调用，应在菜单冻结前明确，不可事后少算或虚计forward。当前草案要求三者都完成菜单，未授权运行时偷偷跳过。

具体solver、dtype/缩放、字典序容差、最大迭代/算子调用、内存/输出/CPU预算仍未冻结；文稿如实标记。它不是尚未发现的科学成功，也不是本peer可以代替的实际门。

## 5. 审阅结论的边界

纸面路线有条件通过；建议修正R1措辞并在新执行合同中逐项绑定R2–R5后，再作源码级独立审阅。没有发现需要修改原κ、codec或已冻结实验的理由。

本peer不认证共同可行θ存在、有限步恢复完成、actual序列化目标的精确梯度、全参数最优、population泛化或未来运行预算充足。ROOT已验收的原负结果、三个receiver原件和所有旧失败均应保留。
