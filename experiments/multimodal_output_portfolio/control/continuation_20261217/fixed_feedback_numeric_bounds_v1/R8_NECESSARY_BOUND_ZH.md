# 固定152视图的R8必要界

本补充只判断保存的原词能否排除所提固定反馈R8编辑，不求解权重、不运行模型。
固定反馈命题：afadb78fc899abce3fd1867c0f4f06d506db6adc；已审索引：a89d712caa7e9b632555aa41383a2be10441c2ab。
实际布局/动作域沿model281650ab9c84f747bf87d44b771c5837e12ae51b、tree a7a224d1490d709f61f760cd1213bbcb05403793、codec1e6ede5207f0a41ab642e5d551460e025e1b5f97。

## 1. 固定输入与排除范围

每slot有257行，每行16个weight加1个bias。S为拒绝Q1候选X的实际F32 head0；C=S+D为新head0，允许slot之外D=0。
半径是全部允许词的物理Frobenius范数：Σ_s||D_s||²≤R²，R=8时右端64。不是每slot各R8，也不是accepted ef11到新候选的距离。
中心X的checkpoint SHA256为95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2；接受仍比较ef11b38c9b2db74c51930b042ece9f682d333faf52c8dfce958d58ab7334fee2。
每视图z_i=(u_i,1)必须来自X实际head入口16个private F32词；σ=±1时用实际tanh结果，不能以public h或实数tanh代换。
词按精确二进制有理值解释。γ_i>0为预先固定margin。目标a_i与合法集合A_i由对应target前缀及真实UTF8槽规则确定，EOS后的槽不补目标。
实仿射域要求(C_{s,a_i}−C_{s,b})·z_i≥γ_i，对每个b∈A_i\{a_i}；另有全部C∈[-4,4]、root三份text原字保持X及其它参数冻结。
Q1实际root三份text已经target正确；保持它们使真实h1冻结。任意改变root内容的一般generator候选不在本界排除范围。

## 2. 两个不同目标的必要下界

同slot取i,k，a=a_i≠b=a_k，必须逐项核a∈A_k、b∈A_i。只在双向合法竞争时相加：
\[
 (D_{s,a}-D_{s,b})\cdot d\ge
 \Gamma-(S_{s,a}-S_{s,b})\cdot d,\quad
 d=z_i-z_k,\quad\Gamma=\gamma_i+\gamma_k. \tag{1}
\]
令q为右端的正部。q>0、||d||²>0时，Cauchy–Schwarz和||D_a−D_b||²≤2(||D_a||²+||D_b||²)给出
\[
 \boxed{\|D_s\|_F^2\ge L_{s,i,k}=\frac{q^2}{2\|d\|_2^2}}. \tag{2}
\]
q=0仅给0；d=0且q>0则该实仿射域矛盾，不可除零。bias坐标在d中严格0，调bias不能解决这对反向标签的分离不足。
盒还给不依赖中心S的必要条件
\[
 \Gamma\le8\|d\|_1, \tag{3}
\]
因为每个C_a−C_b坐标在[-8,8]。违反(3)排除盒内实仿射解，不依赖R。
单个rival给
\[
 \|D_s\|_F^2\ge
 [\gamma_i-(S_{s,a_i}-S_{s,b})\cdot z_i]_+^2/(2\|z_i\|_2^2). \tag{4}
\]
这里bias保留且||z_i||²≥1。同slot约束共享参数，不能把这些下界直接相加。
每slot对已核有效(2)/(4)取max为L_s，不同slot参数不交，故总编辑范数²≥L:=Σ_sL_s。
L>64严格排除该中心的R8实仿射候选；L≤64不证明可行。只检查部分pairs仍是有效下界，不能声称穷尽。

## 3. 精确F32整数口径，不需要求根

令ε=2^-149，每个有限F32数都是ε的整数倍（±0数值相同，原word身份仍保留）。
写S_a−S_b=εA、d=εD_int。共同γ=2^-8时，
\[
 Q=[2^{291}-A\cdot D_{\rm int}]_+,\quad
 M=\sum_jD_{{\rm int},j}^2,\quad
 L_{s,i,k}=2^{-298}Q^2/(2M). \tag{5}
\]
所有运算保持整数/约分有理数；Σ_sL_s>64用精确正分母交叉相乘，不用float、sqrt或十进制近似判定。
不同γ保存精确有理式，不能套2^291。bias差在pair为0，在单约束(4)中却不能遗漏常数1。
|S|≤4、|u|≤1时，|A_j|≤2^152、|D_int,j|≤2^150，M≤2^304、|A·D_int|≤2^306（16个非bias坐标）。
这些只是单pair界；25个分母相加会增长。未来reader须另冻结位长/work/输出限，到限为unknown，本稿不追加运行预算。

## 4. 不能把实仿射排除直接当F32内核排除

记\hat\ell_{i,a}(C)为真实F32内核返回词的精确值，\ell_{i,a}(C)=C_{s,a}·z_i为精确实仿射值。
若要排除整个实际F32候选域，必须有对所有允许C成立的统一界|\hat\ell_{i,a}(C)−\ell_{i,a}(C)|≤E_{i,a}。
实际gap≥γ_i只推出实仿射gap≥γ_i−E_{i,a}−E_{i,b}。因此必要界应使用
\[
 \Gamma_{\rm necessary}
 =\gamma_i+\gamma_k-E_{i,a}-E_{i,b}-E_{k,a}-E_{k,b}. \tag{6}
\]
共同每logit界E时是2γ−4E。它非正时也可以用(1)的正部，只可能更弱；盒必要条件也相应使用该右端。
无候选域统一E时，最多报告EXACT_AFFINE_RADIUS_EXCLUDED，不能报告ACTUAL_F32_INFEASIBLE。
中心S或某个trial的实测舍入差不能充当统一E。保存的F64 dot也不是天然精确有理dot；parameter cast/内核求和/保存误差要分别记录。
本稿直接用最终F32参数和特征词，无额外cast步骤。真实候选仍须完整actual margin、target-free UTF8、root/nontext/state不变及fresh CE∧B验收。

## 5. 两个解析边界，均不是实际152数据

取共同γ=2^-8，u_i第一坐标γ/8、u_k为−γ/8，其余0，bias1，S=0，目标互为合法竞争者。
此时d第一坐标γ/4、q=2γ，(2)=32；C_a该weight=4、C_b=−4、bias0达到两margin，盒合法且范数²=32。
三个独立slot都需这对约束时，总下界96>64；每slot单独可行并不容许共同使用三份R8。
另取u_i=3γ/32、u_k=−3γ/32，S=0，则(2)=512/9<64，但(3)要求2γ≤3γ/2，矛盾。
因此“下界没有超过64”连盒可行都不能保证。上述输入都是精确dyadic，只是手推解析例。

## 6. 最小数据接口和当前状态

必须绑定X完整checkpoint/head0、152实际private原词、slot/target/合法rival、γ/R/盒/可编辑块、codec与固定反馈条件；kernel E若未知保存null。
每pair记录(s,i,k,a,b)、双向合法事实、d/中心dot/q/M/盒上界及L的精确分子分母；每slot保max见证，总表保ΣL，不相加重叠pair。
状态区分INVALID_INPUT、UNKNOWN_MISSING_OR_BUDGET、NO_EXCLUSION_ESTABLISHED、EXACT_AFFINE_BOX_EXCLUDED、EXACT_AFFINE_RADIUS_EXCLUDED；实际F32排除另需(6)的已证统一E。
任何排除仅属这一冻结特征/半径/盒候选族，不是一般generator或共享NN全局不可行；所有输出只作诊断，不赋owner、commit或retry权限。
当前完整152特征/head原件、实际L_s/L、盒失败、统一E、Q2可行/不可行和资源结果均为null/unknown；不从Q1汇总杜撰原词。
源引用的Q1 proposal23bc33afbf060153bbdf7139b3b846955b1c0ee7及decision c6f07788ef51e039d755de9dec15e6ded2bdddd3只绑定真实历史，旧HOLD与accepted ef11不改。
无求解、actor/codec调用、模型/AST/H执行或ref写。
