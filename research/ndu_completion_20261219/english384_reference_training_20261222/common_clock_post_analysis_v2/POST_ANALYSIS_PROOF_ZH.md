# 同次 common-clock 结果的有界后验定位器：重建版 v2

## 1. 身份与范围

本包消费普通提交 1ad45f5d1c1d8ab9d703e610066c5884c6f02727 的同次原结果。原 H 为 rog / 1a2b57e4710-d253-38dc5，request digest 为 66fb0344a73a153bfaa158b13921c594e1efafea79f36ca1783a8250debb9ef2。原冻结科学 INDEX 为 f44d4f337d67d60df303bd69b281f68073bdac78。它完成了200次更新、8个typed head及44个文件；技术完成并不表示质量提升。原 Root review 明确 quality_improved=false。

这是遗失未封 V8 草稿后的新源码。旧草稿的哈希不被用来标识这些新字节。原科学源、权重、teacher、执行策略、数据分割及费用规则完全不写。本包没有执行过候选；所有新 H、结果和 Root 接受槽为空。

固定读取9件原科学输出，共13333395 B：GRAPH、TEACHER、POLICY_DP、WITNESS、DESIGN、QUANTIZED_FIT_SCORES、POLICY_REPLAY、TRAIN_CRITIC、TEACHER_F64_ROUNDING。再读完整原 RESULT/MF 与三份原 H/Root review。它不重新读取原packet、标签、CAL或TEST，不重新运行原8-head reader，而是消费其在同一已接受科学 H 中保存的实际分数及导出来源。接受原219检查和完整归档不等于本程序重做219检查。

五个新分析输出分别保存：最终梯度/gap、读出与排序链、可达regret运输、compiled-LR/cheap与已存轨迹账、摘要。连同当前epoch与失败前缀等外层文件，正常总数为10。

## 2. 实际目标与一次精确梯度

N=320，d=800，4列，合法槽896，各列覆盖(320,128,128,320)。x保留完整384+384+32，z=(x,1)。合法子空间上

B_i = I - (3/4) 11ᵀ/k_i，
F_Y(Θ) = (1/N) Σ e_iᵀB_i e_i + (1/1024) Σ_a ||w_a||²，
e_ia = θ_a·z_i - Y_ia。

此处预测为未裁剪实仿射量，目标只除64一次。bias不加ridge，平方损失不减任何常数。κ=1/4。部署clip的平方损失不被称为此凸目标。

原记录没有保存实际Y的binary64字表。新程序不通过重新执行浮点除法冒造它。用DESIGN原有理中点m建立Y_mid=m/64，原转换证书给ε_F（utility单位），故逐合法槽 |Y−Y_mid|≤ε_F/64。程序对最终已保存的3204个F64参数字作整数解码，重新计算全部1280个理想仿射分数，与原readout逐项相等，并仅计算一次联合梯度：

g_mid,a = (2/N) Σ_{i:a legal} z_i [e_ia − (3/4) mean_legal(e_i)]
          + (2/1024)(w_a,0)。

只有这一个全四列梯度；无参数更新、步长试探、投影、fit或候选策略执行。负零字的原始身份仍由原文件全SHA保留；有理算术中的正负零均表示0，不称逐bit浮点重放。

T_F=(896/N)(ε_F/64)²。由于B_i≼I，数据项差满足
|D_Y(Θ)−D_mid(Θ)| ≤ 2√(D_mid T_F)+T_F。
原实际final objective必须落在这个包围中，ridge必须逐有理数相等，否则拒绝。

独立重建
L_sum = (2/N)Σ||z_i||² + 2/1024，
并与原 L_sum_operator_norms 相等。当前合法菜单均至少两个动作，故||B_i||=1。原L_selected、eta只作为原固定迭代记录核验，不用新L重新拟合。由AᵀA的谱界，
||g_Y−g_mid||₂ ≤ √(2 L_sum T_F) = ε_g。
开平方采用isqrt及2^-192有理格向外包围，无新浮点平方根、BLAS或exp。

程序只核201个保存目标值的链及200次全四列commit，不重算全部201个目标、不恢复缺失的201个参数数组。原精确非增不自动成为收敛率。

## 3. 连续约束最优gap

s=65535/65536。C_s为四列的直积；每列两块384维L2球半径s/8、32维L1球半径s/2、bias盒±s/8。程序对最终dyadic参数逐项核这些约束。

完整参数半径R²=19s²/16，直径D=2R。对中点梯度，线性支持函数为

σ_C(−g) = Σ_a [s||g_a,L||₂/8 + s||g_a,R||₂/8
               + s||g_a,control||∞/2 + s|g_a,bias|/8]。

g·θ+σ_C(−g)就是Frank–Wolfe支持gap，不把未约束梯度范数当成投影残差。L2范数的有理包围给G_mid下上界，实际Y的gap在

G_Y ∈ [max(0,G_mid^- − D ε_g), G_mid^+ + D ε_g]。

设q=L_sum D²，ψ(g)=g²/(2q)当g≤q，否则g−q/2。由从θ向线性最小点的可行线段和L-smoothness，仅作代数推导得到

ψ(G_Y^-) ≤ F_Y(θ)−min_{C_s}F_Y ≤ min(F_Y(θ),G_Y^+)。

程序没有生成或评价该线段的新参数。右侧F项成立因为实际目标为未减常数的非负平方损失加ridge；不适用于任意移过常数的目标。左侧仅是连续凸集合最优gap的下界，不能改称Q24格点最优gap下界。

原有限步证明给H≽μI，μ=1/410117，前件是κ、ridge、800坐标界与每列覆盖至少2/5。因此到同一连续约束最优点的距离平方上界为min(D²,2 gap_upper/μ)。这不证明实际F64投影等于精确欧氏投影，也不补造每步rounding残差。

## 4. 读出顺序、表示与优化的区别

逐行连接原DESIGN、完整observable group、原800特征、legal mask和原实际Q32分数。1280个分量分别核：

unclipped affine utility → clip[-4,4] → saved Q32 → original unique-else-abstain。

程序比较三个最大动作集合、量化tie、selector gap与全部896条误差界。没有因原Root报告“0 flip”就预填零；这些字段由新实际运行得到。量化reader、tokenizer或模型不会再被调用。

完全相同800特征与mask构成桶，桶内必须保持相同原生槽输出，不允许使用gid、history或episode ID切开同一输入。重算原有限alias下界并与原记录逐项相等。下界为0不证明任意仿射权重可表达目标，更不证明总体可泛化。

对于同一个完整cell的M条重复行，二次余项至少含
(Mκ/N) |(θ−θ*)_a·z|²，
因为此目标没有额外1/2。因此同一实际目标连续最优点的utility仿射预测偏移不超过

64 √(N gap_upper/(κ M))。

如果当前错误动作比一个区间严格唯一的oracle动作高出超过该界的两倍，则这个具体排序不能由“仅把同一目标完全优化”修复。这只是充分的objective-optimum affine obstruction，不是任意模型/损失/约束的不可改进结论。若未触发，结论保持未知，不作正面表示能力认证。

另报告每个相关动作差沿−g_mid的方向导数，并用128||z||ε_g包围实际−g_Y方向。没有采取该步，没有验证投影后策略改善，也不据此改参。

## 5. 保存的同一对值的regret运输

teacher是同菜单scalar utility oracle，candidate是原固定policy，不称风险约束最优。choice的局部r为 V*_s−Q*(s,aπ)，来自原teacher，而非critic最大分数差。负的未裁剪upper或空交集立即拒绝。

service按真实晚揭示顺序：先同law条件均值，再flow。保存的secant必须比较同一对oracle与candidate的条件均值；不能取candidate-versus-cheap gain的斜率。新代码通过原graph、teacher、candidate、selected children、support/count和完整WITNESS字段逐项连接这个身份。数值secant包围的有效性继承已接受的原producer实现及其H；不重新调用exp。

对原单位service，a=(4·Q32−ΣheldP)/(256·Q32)，a∈[1/128,3/128]。原U递推在child-U>0时允许从同一service的保存U比值恢复原Q96 derivative upper；在child-U=0且原U=0时，用1/(1−4a)仅核零regret子树的保守界。该有理界需要duration=1和4a<1，代码逐边核单位时长，不向任意duration推广。

主归因采用保存的正secant区间，沿每一条已选择边传播所有incoming权重。不在中途取direct intersection后再声称贡献可加。保留未相交的正向/反向包围，二者以相同有理因子逐字相等；与direct root区间的交集仅作一致性检查，不把“有交集”称为精确真实值恒等式。

post-prefix与完整EP11分别输出。EP11仅在I0的prefix-L根播权重，不再给T2 roots重复播权重。prefix-R使用原children/count，prefix-L按已有公开visible[:1]接合，双方P0/duration1原语相同。风险资本只用真实p和整数错误质量，不乘secant；terminal均值不冒称逐world误差上界。

## 6. compiled LR不是免费cheap

在已保存的完整graph中，独立fixed_LR_emit与queried根slot0的compiled LR分别索引所有64个world的原terminal。检查两者的公开prefix/full/head返回与最终两输出相同；不读取新标签。原冻结label映射下，同一world同输出意味着同错误，聚合risk同时核原terminal均值。

独立cheap后续4unit：fullL/fullR/headL/headR；compiled先付root query，总5unit。两者都保留两个prefix的名义成本；Episode停止时刻分别6和7。compiled额外资源[0,0,8,4,0]、额外query fee1/4096。不能退款或把编译路线名称当免费基线。

候选64条原保存轨迹逐段与原graph的started/completed state连接。核五维 used+held+remaining、先paid后completed、部分输出、原query分数、原selection来源行以及共同clock。此过程不调用任何状态转移函数，不生成新轨迹，物理服务次数为0。

终端差严格分解为错误差与名义费用节省；EP11差减去终端f0差得到剩余递归修正区间。这是恒等分解，不将剩余项单独归因为时间、P或任何一个物理因素。与cheap的gain和两risk须与原H stdout逐字有理字段相同，任何负结果保留。

## 7. 当前runtime与输出闭合

复用原minilm_epoch、recovered_runtime、rescore_runtime、bootstrap、recursive_runtime的完整字节。bootstrap是recovered_runtime显式依赖，不能遗漏。原182文件catalog不改；只有已接受Fraction观察明确批准的10个额外路径加入。三份旧Fraction证据从原transport读取，首末全hash/metadata，禁止改写。

新程序不添加site-packages路径、不import NumPy/ORT/tokenizers、不构造模型。保留同一解释器/CPU/全已批准catalog preflight和实际loaded modules/maps before/after；明确是stdlib-only post-analysis，不能把安装catalog或此epoch叫新的数值资格。

输入文件在原固定run路径完整读取一次，再完整after-read。原RESULT只核全字节与metadata，不重新解析庞大的旧science。三份真实H旁车原字来自Git，材料化到新的transport；原MF复制到新source仍保持原字。原大目录不扫描，所有来源和边界由固定pin表给出。

应用显式读帽512MiB、写帽64MiB；继承epoch独立2GiB读帽，不能把其I/O伪装已在512MiB内。Python import内部I/O不由这两个显式meter完整认证。当前loaded文件身份与modules/maps仍受已批准catalog约束。

## 8. 有限执行及材料化

科学H上限240s，工作180s，收尾225s，1GiB内存，CPU200%。这些是检查/外层终止上限，不证明每个整数操作的实时时长。超时可能只保留写入前缀；不能仅凭已有某个JSON判H0。新5分析输出外，epoch、SCIENCE_STATE、RESULT及MF共10件。first_error始终保留；晚期close/manifest失败必须使最终stdout/exit失败。

材料化H上限120s，工作90s，收尾110s，256MiB。只有新root/source_v1/transport_v1，19源、AUTH、3原H旁车，共23件两遍完整读回；receipt是第24件。12个Python在任何新路径写入前compile-only并丢弃code，0import/exec候选。原3Fraction文件首末仅读，run_v1必须不存在。

AUTH只能改approved/source_publication/source_freeze/expires_at_ms四槽。全UTF8 bundle、各源pin、freeze成员、无重复JSON/非法路径均在写前核定。O_EXCL/O_NOFOLLOW、目录700/文件600、最终receipt两遍读回与close门继承原谱系。保留所有失败前缀，不删除、不改旧结果，不自动重试。

本稿与源码只作静态交付。新的FWgap、排序归因、regret贡献、运行H与质量结论仍必须等待Root唯一实际执行和完整原件验收。
