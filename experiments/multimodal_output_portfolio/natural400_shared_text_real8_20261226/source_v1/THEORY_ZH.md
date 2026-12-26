# 实际八行的共享文本头插值：固定一次构造与硬验收
状态：新 source-only 候选；本文不报告实际秩、标签、求解、硬生成或收益。

## 1. 固定对象与历史边界
起点是已经实际接受的文本 owner
d891bc232a5294c4893e0bc287456efb90b9fe3f1de5fb9c35e45ffdff82f9d3，
不是重建的常数头。恢复沿 source 191ae69db872a8301874ce10c363387e852f869c
的 SelectedRecovery、原 text source 184531b5a00f9a0ccb4a7728b02d5ebf8ecac618
及完整成功输入 binding。原 C/历史 B 保持独立。

本片只用已曝光的 train indices8..15，固定文本 byte j=1，原接受码105。
先恢复真实825327词，再完成一次新的 static8 生成；此后才打开新训练目标。
它与原 paired 实验“static8及dynamic8都生成后开放目标”的合同不同。
新 StaticSelectedRecovery.after_current_generated 明确单独实现 static-only 门；
原 paired 方法不变，不传伪造 dynamic 参数。

Phi 的前16列取原 CInitial.readout_f64le 的128个精确 F64词。
必须以新的当前 owner 的实际 readout/HeadTape逐字核对这1024字节；只改头的
历史 owner lineage也核验。不能从CE/ASCII码或反向数值恢复这些词。
Phi第17列为精确1。该等式是在保存F64词解释为实数的语义下成立。

## 2. 八个标签与真实质量
对每行，固定其它全部输出，只枚举该同一 byte位置的 ASCII33..126。
原 current码也在94项中。使用原已经资格的 byte-Levenshtein前后缀算法，
完整返回两条DP边界及94项整数距离。输出长度与mask源于输入；
目标UTF-8字节长度可不同，不以目标字符索引替代输出byte位置。
每行先取最小距离；当前码若并列最小则保留，否则取最低ASCII。

设当前及候选文本质量分别为 q_i 和 q_i'。
分母是 max(1,生成文本字节长度,目标文本字节长度)，替换一ASCII字节不改变它。
于是 q_i' >= q_i。固定其余三模态质量 o_i，实际 gross 是
G_i(q)=(q+sum(o_i))/8 + min(q,min(o_i))/2，
故 G_i(q')-G_i(q)=(q'-q)/8+
[min(q',min(o_i))-min(q,min(o_i))]/2 >= (q'-q)/8。
这覆盖 min 模态切换。若任一行文本严格改善，则该行 gross严格改善。
这只证明八个独立目标标签的质量；下一节才证明它们可由一个共享实数头表示。

## 3. 同一个1598词头的充分构造
若 rank(Phi)=8，则 G=Phi Phi^T 为正定且可逆。
R=Phi^T G^{-1} 满足 Phi R=I_8。定义 Y_{ia}=1[a=a_i]，
W*=RY 是17x94实数矩阵。P=max|W*|>0，因为Y非零且Phi W*=Y。
令 alpha=min(1,4/P)>0，W=alpha W*。则全部1598词位于原[-4,4]盒，
Phi W=alpha Y，每行期望ASCII类相对其余93类有精确margin alpha。

布局严格为 weight[257*j+a,0:16] 与 bias[257*j+a]。
实际 compose只在该位置33:127这94类取argmax；其余163个logit不是竞争类。
本构造不修改其它位置、其它三头、input/body/adapter/driver/actor/kernel，
不是八个独立owner的拼接。它也不证明存在唯一权重或头全局最优。

缺少枢轴仅说明本右逆构造不能使用；例如rank1且所有标签相同仍可能可实现。
禁止将“rank不足”“位长拒绝”“转换margin丢失”当作原标签不可行。
不换j，不加正则，不换阈值，不重试矩阵。

## 4. F64转换与真正机器输出分层
原 pure8代码逐字继承：exact_plan对Gram逆、右逆、整矩阵和精确logits作检查；
rounded_plan重新验精确witness，再把1598数转换为F64，按转换词的精确实数
重新计算全部752 logits和744差值。只有8个严格正margin才允许生成新owner。
这并不界定实际BLAS累加误差。实际第二static8必须重新执行原head/compose，
保留94类机器logit词，逐行核正margin和真正硬ASCII。
若机器输出不匹配、真实质量不改善或区间门相交，保留当前已接受owner。
无输出层soft代理，没有把理想margin当作真实硬codec导数或部署成功。

## 5. 实数CE与原NDU/费用
两个新静态批次均沿原 static15 tariff；实际root actor仍计算并计入真实调用。
setup/copy费用由原输入得到，必须逐行一致。没有新动态、K、QVI tick或C0调用。
在该确定性静态分支，原递归NDU的实数目标等于对应终端外部CE；
这里不声称求解了动态C0树或改善查询价值。

令net_i=G_i-fee_i，CE=-log(sum_i exp(-4 net_i)/8)/4。
等权且费用不变时，逐行net非降蕴含CE非降；至少一行严格增则CE严格增。
实际实现仍独立要求：
1) 全8真实payload及exact Fraction质量吻合预测，其余字节/参数/费用不变；
2) 保存F64的CE和NDU各比当前高于1e-12，CE不低于原B词；
3) 原有26有向指数包络同时证明 CE_new >= CE_current+1e-12，
   CE_new >= 原C八行实数CE，以及 CE_new >= 原B词解释为实数。

三门中的原C实数CE与原B F64词是不同对象，均保留。
区间相交只是不足以证明，不宣称候选较差。最终选择当前或唯一候选；
只有真实outer成功及normal完整durable终态后，返回owner才可用于后续工作。
未知/失败不写成通过，原先single-j、paired、pure8记录不改变。

## 6. 有界算术、完整记录与新的小型传输门
exact_plan与rounded_plan各至多一次，各自named算术上限65536、
结果位长上限65536；通常完整执行上界分别34599和51880，合计86479。
这些是已定义的有理算术，不是全部bigint指令、比较、转换或I/O。
原构造逐操作结果超位长后拒绝；已产生的超界返回必须保留。

旧物理n4_fraction仅支持4096bit，不能直接捕获新大有理数。
本片只为新数学阶段使用独立可逆hex标签：
reduced numerator/positive denominator均保存原值，拒绝模糊/非规范标签。
运输上界131074bit覆盖两个合法65536bit Fraction做加减乘除后、拒绝前
产生的完整整数；它不是新的solver准入位长。signed F64 zero另以原词保存。
原物理记录器、原4096bit codec、frame/raw/CPU门均不放宽。

每次数学call请求含完整feature词/labels或encoded完整witness；
stage回调先保存完整返回，再检查下步协作期限。发生I/O或身份错误仍fatal，
只有原CandidateFailure的明确工作/结果位长拒绝作为无采用的完整诊断。
4个独立新纯传输组在C恢复前执行，覆盖大有理可逆、signed zero、
非约分输入拒绝及超运输位长拒绝，不重放pure8求解矩阵。

所有Meter实参/返回按类型闭包审读：不传Bank、SelectedRecovery、Path、
函数或异常对象作为待遍历值。恢复器只在闭包内部使用；显式请求仍完整
包含source binding和当前生成返回，不以省略真实身份规避保全。

## 7. 结论限度
本片不预报真实Phi的秩、alpha、条件数或实际收益。
即使八行全部改善，也只在这八个已曝光训练输入上成立。
未读取eval，未证明泛化、平滑梯度、全网络最优、连续参数类不可行或动态优势。
源码准备本身没有运行这些定理对应的数值程序。
