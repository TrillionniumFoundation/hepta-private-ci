# Q1 后的固定反馈文本编辑：H2 不变性与条件改善

状态：纯手工推导、固定源静读和已有JSON有理数核对；无新模型/求解/AST/H/ref或实验。
这是新的head0-only候选合同，尚无实现/资源/成功。accepted baseline仍是ef11b38c…，不是被拒绝的95899eac…。
原934228285a0f725745fec56303204dd4656bbd08及peer df77f376ae33b580459da7078cdadd9e1f028ef5已证明19视图/57叶等计数；
本页不重作一般反馈/秩理论，只补Q1三个根视图已经correct时的严格不变性，以及当前真实数值能支持的条件CE下界。

## 1. 实际源和原件

[M] 281650ab9c84f747bf87d44b771c5837e12ae51b的NeuralMedia.initial/policy/head/advance；
[T] a7a224d1490d709f61f760cd1213bbcb05403793的build_tree/evaluate_tree/content_summary/strict_batch；
[C] 1e6ede5207f0a41ab642e5d551460e025e1b5f97的target-free UTF8、feedback、quality、joint_quality、fee。
这三个当前接口已重新静读；C本轮全文292行，T重读全部相关正文，M重读实际class及loader。
真实decision[Qd]=c6f07788ef51e039d755de9dec15e6ded2bdddd3；
verification[Qv]=152b66a7978743ab96cd58d760151e479d2dd692；proposal[Qp]=23bc33afbf060153bbdf7139b3b846955b1c0ee7。
三原件完整Git字节/SHA已核；选择性字段显示Q1 committed=false，旧/retained ef11，proposal95899，
root repair applied、64扫、after24行均target_equal，固定μ text增量−1/1533。
本页没有独立重评分2432媒体，亦不从汇总推定具体哪一条文本路径下降。

记X为Q1完整proposal checkpoint：
95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2。
只允许新X'修改head0_w/head0_b；其余adapter、flow、三个numeric head及115个policy词逐原字固定X。
X是被拒候选的warm start来源，不是accepted版本；新接受总是完整X'与ef11比较。

## 2. 固定视图表及精确前提

每context：h0=same initial(embedding,mask)，三个根text视图(h0,σ=0,−1,+1)；
八个first branch(a∈{0,1,2,3},s∈{−1,+1})有
h1(a,s)=advance(h0,a,feedback(actual_first_payload),remaining=1,mask)。
每个h1只需两个last-text视图σ=−1,+1，合计3+8×2=19，八context共152条覆盖记录。
这是未去重清单，不宣称152个线性独立或不同feature。实际private z是h（σ=0）或tanh(h+σδ)（σ≠0）。
不能把已构造private z再送入head(h,σ)二次tanh。原δ与实际F32算术profile必须保留。

以下是命题的充分条件：
A. 相同八train输入原字、mask1111、旧H=2构树顺序、原codec/scorer/费用和chance law，原X全部canonical paths complete。
B. 仅head0参数可变，所有新参数finite且满足原[-4,4]；所有实际头整体finite，未访问位置也不省掉原检查。
C. 新X'在h0的三个text视图输出的完整raw bytes，分别与X对应输出逐字相同。
   当前Q1原记录说这三者已经是本context目标；新执行仍必须重核原字，不用布尔报告代替。
D. 运行在同一明确算术/环境契约；对未改算子同输入的逐字一致性由实际重建核对支持，不能跨CPU/kernel/ABI推断。
E. 所有152条新实际text输出均为该context的完整目标bytes，包括UTF8前缀与EOS；目标是预冻结train内容，
   decoder本身仍没有target、context ID或prototype输入。优化可以用train标签，实际生成入口不能读取标签。

由于首text的s=−1/+1输出相同目标，两个对应h1的全部输入相同，其私有±视图也重复；
可按实际完整words＋目标/合法前缀去重，但保留152→去重行的全映射。其它同字碰撞也须核目标兼容。
不把“最多136不同视图”的这项条件性上界当已观测distinct计数，更不能按hash忽略不同target冲突。

## 3. 不变性命题

**命题1。** A–D成立时，对同一canonical path索引，X'与X具有相同：
h0、全部八h1、9个actor输入/输出F32 words、legal counts、合法动作/完成状态、first public history及完整leaf概率；
所有非text输出raw/解码/feedback/quality、每叶费用与其它三模态最终品质亦相同。
只有head0的logits/摘要及last-text raw/quality允许改变；终端新媒体身份必须重新记录。

**证明。** initial不读取head0，故h0相同；初始numeric三输出未改，初始text raw由C固定。
root node的h/remaining/mask和complete相同，policy不读head0，因此p及原integer_policy均相同。
first action为numeric时，head/codec/feedback输入全不变；为text时，first raw由C固定。
advance只读取h0、action、这份原feedback、remaining、mask及未改flow，故各h1相同；
public key只用root words、action及first raw，也相同。各h1 node current的完成状态、actor输入相同，故p/counts/legal相同。
last action为numeric时，头及输入不变，原raw及quality相同；last action为text时H2到此终止，没有后续advance或policy。
原depth未改，fee只依depth，故费用与计数同。原共同参数函数性加D完成逐字归纳。证毕。

此结论专属于H2和明确head依赖；H≥3若末text再进feedback、head参数共享到flow、codec用改变的logits副信息、
root bytes变化、完成菜单变化或共同环境不成立，都不能直接复用这张固定表。
改变末text后不能声称整个tree JSON/digest不变：head_f32_sha256、text媒体及reward/interval本来就会变。

**命题2。** 再有E，则全部73条叶的text质量均为1；其它三模态沿命题1保持X。
**证明。** 57条保留三个根text之一；其余16条的最后动作是text，恰由16个last-text视图覆盖。
原quality以完整byte edit distance定义，目标原字相等给quality=1。没有从根view直接推广未检查的feedback状态。证毕。

## 4. 这次实际Q1的条件B与CE充分性

[Qd]的baseline text固定μ为20701/24528<1，X的text为985/1168；
X相对baseline的image/audio/video增量分别是
10883/116657971200、15213893/40130949686400000、24919/466631884800，均严格正。
因此A–E成立后，X'的text相对baseline增量为3827/24528>0，另三项保持这些正差，原strict B成立。
这没有放宽门；若下次baseline的text已为1，同类只文本提案不能再次通过strict text增长。

同law还给出一个本次可复核的保守CE下界，强于仅“相对X不下降”：
[T]给每树count总1024、八根混合8192；完成条件下五动作均合法且每legal count≥1，
所以每个canonical叶的真实概率至少1/8192。
由命题2，584叶的text质量总增量为
584(1−985/1168)=183/2；这不是假定所有叶同样改善。
[C]的joint_quality=Σq/8+min(q)/2逐坐标单调，其text增量至少为Δq_text/8。
费用/其它品质不变，故δ=R(X')−R(X)≥0逐叶成立，并有
\[
 E\delta \ge {183\over131072}. \tag{1}
\]

原三种fee为10/64、15/64、19/64；完整叶joint质量在[0,1]。
故R(X)、R(X')和其线性插值R_t=R(X)+tδ均在[−19/64,54/64]。
对J_t=−log E exp(−R_t)，有限和可直接求导：
\[
 {dJ_t\over dt}
 = E\!\left[{e^{-R_t}\over E e^{-R_t}}\delta\right]
 \ge e^{-73/64}E\delta>{1\over4}E\delta. \tag{2}
\]
最后一步无需数值exp：由严格Jensen积分ln2>2/3，ln4>4/3>73/64。
积分(2)并用(1)，得到条件性的
\[
 J(X')-J(X)\ge {183\over524288}. \tag{3}
\]
这仅使用同law的逐叶单调性与有限净收益范围，不把Eδ当作CE增益等式。

[Qd]已保存X相对ef11的严格区间扣Q32误差下界。与(3)作精确有理加法后为
\[
 J(X')-J(\mathrm{ef11})\ \ge\
 {96126895006815680517218271620395497320786410277933529
 \over784637716923335095479473677900958302012794430558004314112}
 >0. \tag{4}
\]
本页仅核已有分子/分母与手推界的加法，没有执行exp/log/模型/新候选。
(4)以A–E全部为真且原区间有效为前提，**不证明存在这样的X'，不证明R8够或求解会完成**。
实际正常运行仍须fresh全树、同基线ef11、原Q32 strict CE∧B门；不能用本页代替那些事实检查。
若fresh interval宽度大到不能分离，按原门HOLD/unknown；不凭真实值的条件界伪造算术结果。
任何新增policy-weighted floor仍须在X'最终新收益law查，不能用固定μ或式(4)替代。

## 5. 可实现的线性约束与后验门

取X的固定152条private F32视图z_v∈R^16，augmented行a_v=(z_v,1)。
head0每槽p的类别c参数向量B_pc∈R^17，目标t_vp为预冻结target byte，末目标槽为EOS。
对该目标前缀的全部真实UTF8合法竞争者c≠t_vp，精确实数约束是
\[
 (B_{p,t_{vp}}-B_{p,c})\cdot a_v\ge\gamma_{\rm real}. \tag{5}
\]
冻结X为center，可提出min 1/2||B−B_X||_F²，受(5)、原box及一个明确总编辑球约束。
它是寻找head候选的有限凸问题；未求得可行点、秩不足、有限迭代停止不等于不等式不可行。
每槽最多17维feature，但152条覆盖记录可线性相关；full-row-rank等式插值不是此问题的必要条件。
同z不同target互为竞争者且要求正margin时才有直接相加矛盾；实际冲突须查原words/标签，不能从rank≤17单独推断。

当前八目标len总115、含EOS123槽；完整未去重19倍是2337个目标槽、418171个rival比较。
最大target槽25，每槽257类别×17参数，25槽合109225词；不能造418171×109225稠密矩阵。
可选稀疏工作集/分槽更新必须另冻扫描/CPU/wall/bit/内存界，未完成的约束不能当已验收。
若本新提案沿用R=8，应明确是**相对X的head0总球**，非每槽一个8，也非已证明ef11→X'总范数≤8。
旧soft→X的repair记录不自动给这次X→X'编辑授权或范数事实；不重跑soft，不扩大920 policy扫描。

精确实数(5)不能自动保证TF.linear的实际F32 argmax。
有统一实际kernel误差界E时可用精确gap≥γ+2E推出实际gap≥γ；没有E时保持unknown，实际后验门独立核。
必须对每条152记录调用原model.head(h,0,σ)，先核整64×257头finite，再把已返回F32词作为精确dyadic核全部合法margin。
目标逐前缀胜出后仍走原target-free decoder/emit/decode，逐字比较完整target与EOS；不得把目标直接装入输出。
root三份还要与X对应原媒体逐字一致，非只报告quality=1或头摘要一致。
候选全部槽暂存后合并核原F32 box/总半径、区外checkpoint字节，再装入独立X'；失败保留X的候选原件但accepted仍ef11。

新worker最小数据是：完整X与ef11/layout角色、152覆盖表及实际h/σ/private词、target与source身份、去重/冲突映射、
每槽候选与失败状态、实际全rival margin、完整target输出、root原字对照、区外原字、全树h/p/count/其它媒体对照。
仅hash不足以外部重放margin或半径；若选择hash-only应准确限制报告范围，不能冒领独立数值重算。
fresh八train树证明全部前提并执行原CE∧B；eval只后验，152锚和候选参数不能来自已看eval失败路径。
所需新增算力/输出/源码尚未冻结，当前无PROCESS或新实验批准，不能沿用原24视图预算记录成152已执行。

## 6. 与既有结论的关系

原反馈稿的非static危险来自**编辑首text输出改变feedback**；当前条件C特意把该入口原字固定，因此归纳闭合。
这是对Q1 warm start根已correct的具体利用；若只从accepted ef11直接改head0，另三固定μ不会严格增加，仍不能过B。
本页没有产生未观测的具体下降路径，没有证明共享NN全局最优、任意H或自然总体改善。
(4)是一条有条件的实证接口数学结论：若真实新候选完整通过A–E，则旧实际小幅CE下降已有足够被弥补的下界。
主要未闭环是152不等式/box/总半径的实际可行性与资源、F32实际margin/全字节验证；全部仍待新候选。
