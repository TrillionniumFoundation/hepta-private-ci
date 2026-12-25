# 有限树数值稳定性：从旧批量目标到真实单路径 law

## 1. 适用对象与四个层次

本稿限定于仓库已冻结的五路线、320叶、至多四次内部选择、η=5有限生成图。它不声称一般recursive NDU、任意神经encoder或全局训练收敛。没有新H、模型执行、资格重放、参数或阈值调整。

完整静读的原源包括：model.py（6653e8041cc9214523510f2f23d6d7df3e412929），positive_midpoint.py（7817e79e8239b2efc169a26463853c06221b6636），exact_law.py（181c8b77f6c2b889bd6bce76a14d86c0140bbf47），single_path_generate.py（c7d10eda3c4725d02fd09d317b683d77a807c8b9），law_full_metrics.py（c6da8542057b65368436d019d9bb540c3ff04d60），saved_internal_law.py（757d6e4ba4ad28c2c9569906d0dba9d97b415e26）。

固定参数、buffer、公开输入x、合法history树和目标。将旧batch节点的保存binary64 words在实数意义下精确归一化，得到 \(p_h^B\) 及完整树 \(P_x^B\)；再经原reserve-one/Q52编译得到 \(q_h^B,Q_x^B\)。真实single-path words相应给 \(p_h^S,P_x^S,q_h^S,Q_x^S\)。

旧Torch terminal_mass保存数组 \(\widehat m^B\) 与最后的加权求和，不自动等于 \(P^B\) 或 \(Q^B\)：它包含有限精度乘法/加法，原门只检查总和接近1。旧torch.exp words也不是认证数学exp。这四层不能合并成一个“近似实现误差”。

每个Q52叶质量是整数除以 \(2^{208}\)，短路径只补足表示分母，不多抽票。将此数学law解释为真实生成分布，另需每个uint52票在给定输入、所选完整策略和此前历史下条件均匀；root uint32票有独立的条件均匀性前提。确定性覆盖所有叶不证明随机源。

真实30路径比较保留ref a6ad4baf1faf6abfd69644a462a44cc2eb580297的8/30严格word通过；canonical6在ref 1ac022ecdca68406eda78507c3304ae528070405定义新selected-path数值law，没有修好旧8/30。两者都只覆盖原训练ID1059/205，不覆盖旧最紧pixel的ID446。

## 2. 原reserve-one编译器的逐节点界

令 \(L=2^{52}\)，m为正支持数，删去零项但保持正项次序。对 \(p_i>0,\sum p_i=1\)，令 \(R=L-m\)，原算法为
\[
 b_j=\lceil R\sum_{i\le j}p_i-\tfrac12\rceil,\quad
 c_i=1+b_i-b_{i-1},\quad q_i=c_i/L .
\]
原端点夹取不改变 \(b_0=0,b_m=R\)。设 \(e_j=b_j-R\sum_{i\le j}p_i\)，则 \(|e_j|\le1/2,\ e_0=e_m=0\)，故
\[
 L(q_i-p_i)=1-mp_i+e_i-e_{i-1}.
\]
有 \(\sum|1-mp_i|\le2(m-1)\)；端点舍入差各至多1/2、中间m−2项各至多1，给
\[
 \operatorname{TV}(p,q)\le 3(m-1)/(2L).                 \tag{1}
\]
这是旧saved_internal_law采用的保守界。

进一步，\(1+e_i-e_{i-1}\ge0\)，所以 \(q_i\ge(1-m/L)p_i\)，从而TV≤m/L。令 \(\kappa(1)=0\)，\(m\ge2\) 时 \(\kappa(m)=\min(m,3(m-1)/2)\)，得到
\[
 \operatorname{TV}(p,q)\le\kappa(m)/L.                 \tag{2}
\]
m=1时两law相同。此结论只依赖原算法与通过的值域/总质量门，不假设Torch softmax正确舍入，更不界定两种网络调用的words之差。

## 3. 共享前缀与整树TV

在两过程history仍相同时对该节点做最大耦合，首次分歧以后任意完成。令 \(\delta_h\) 为同一前缀处两节点核TV；尚未分歧且到达h的联合质量不超过第一个过程的到达质量P(h)。于是
\[
 \operatorname{TV}(P,Q)
 \le\Pr(\text{首次分歧})
 \le\sum_hP(h)\delta_h
 \le\max_\ell\sum_{h\prec\ell}\delta_h .                \tag{3}
\]
这不把共享prefix当独立重复实验，也不把141个节点的最大误差全相加。零质量分支不允许伪造已计算输出；比较须明确支持变化的处理。

最长合法路径正支持最多为(10,3,10,2)或(10,3,2,10)。从(1)得旧界 \(q_o=63/(2L)\)；从(2)得独立收紧
\[
 q_s=49/(2L).                                         \tag{4}
\]
shorter routes更小。旧源码/结果的63/(2L)保持原样，未被本稿重标。可用完整实际节点或叶计数求更紧数据界。

## 4. batch words到single words仍需单独证据

非负words w,v的正总和为Z,Z'，精确归一化后：
\[
 \operatorname{TV}(w/Z,v/Z')
 \le\min\{1,\,[\sum|w_i-v_i|+|Z-Z'|]/[2\max(Z,Z')]\}.  \tag{5}
\]
分别用Z与Z'展开差并取较小界即可证明。原“总质量接近1”只约束各自总和，不能代替逐词跨实现误差。

用(3)得到归一化树差 \(\delta_{\rm machine}(x)\) 后，
\[
 \operatorname{TV}(P^B,Q^S)\le\delta_{\rm machine}+q_s,\quad
 \operatorname{TV}(Q^B,Q^S)\le\delta_{\rm machine}+2q_s.  \tag{6}
\]
第二式对应旧Q52表到新Q52law，不能只扣一次量化项。若双方全部叶计数已存，直接计算
\[
 \operatorname{TV}(Q^B,Q^S)
 =\sum_{\ell=0}^{319}|N_\ell^B-N_\ell^S|/(2\cdot2^{208})              \tag{7}
\]
更准确，也没有巨大异分母求和。它要求相同完整leaf/index/input/model绑定，不能据两输入推全P1078/C512。

**一个精确binary64反例。** 原合法节点words取(1/4,3/4,0)，m=2，第一余量累计值是L/4−1/2，正落midpoint边界，counts为(L/4,3L/4,0)。仅将首word换为紧邻binary64值 \(1/4+2^{-54}\)，第二word仍3/4；总和变化通过原门，归一化首项严格增加且余量增加小于1，第一count增1、第二减1，TV=1/L。因此“一个ULP”不蕴含count逐字相同。

如要认证count不变，应验证正支持相同，且每个累计值误差区间完全落在同一ceil cell \((k-1,k]\) 内。allclose不是整数边界证明。

## 5. 图像、pixel、quality与费用

固定同一target \(t_j\in[0,1]\)，\(b_j=(1+3t_j)/\sum_k(1+3t_k)\)。unit图像y,z的精确数学pixel满足
\[
 |P(z)-P(y)|
 \le\sum_jb_j|z_j-y_j||z_j+y_j-2t_j|
 \le2\sum_jb_j|z_j-y_j|
 \le2\|z-y\|_\infty .                                  \tag{8}
\]
也可用逐项 \(2|y_j-t_j||z_j-y_j|+|z_j-y_j|^2\)。相同leaf编号对应相同最终token时，quality=correct·(1−pixel)，故其差不超过pixel差；错误token质量严格为零。

若旧payoff是保存Torch word，还需它与精确数学式的residual。旧capture没有完整叶图像，不能假造(8)的旧图像；可直接将旧保存pixel/quality word与新认证值配对包围。

若同leaf payoff差有上包 \(e_\ell\)，参考payoff值域为[a,b]，则
\[
 |E_Qu^S-E_Pu^B|\le E_Qe_\ell+(b-a)\operatorname{TV}(P,Q).            \tag{9}
\]
零质量旧叶没有输出时，用分歧质量上的完整值域界或补齐实际证据。禁止填成“已算”值。

新scorer的fee为原binary64字面量5e−6的精确有理数 \(f=5902958103587057/2^{70}\)。仅在原linear-MAC profile下，成本取6080/9568/14496/11296/14496：common6080，branch0/3488/8416/5216/8416。17项原操作以物理概率计期望，不能用exp倾斜质量计资源。

新增root/内部sampler、非线性/标量、加载/encoder/decoder/交付价格仍须单列。输入共同费用只可在相同逐输入条件效用中平移；跨输入moment乘输入依赖正因子，会改变风险权重，受限μ集一般不对此闭合。逐路径绝对预算始终计入。全输入相同公共常数、或逐输入moment差非正等才是允许相应抵消的明确充分条件。

## 6. η=5 moment/CE传递

在上述linear profile，净reward \(R=Q-fC\) 位于 \([-14496f,1-6080f]\)，跨度≤1+8416f。假设同leaf两reward统一差≤e，参考跨度S，law TV≤δ，则
\[
 |J_\eta(Q,R^S)-J_\eta(P,R^B)|
 \le e+\eta^{-1}\log[1+\delta(e^{\eta S}-1)].             \tag{10}
\]
第一项由单调性/平移性得到sup-norm非扩张性；第二项把正指数缩放到[1,\(e^{\eta S}\)]后用TV。η→0时第二项趋于δS。统一差与完整共同leaf定义是前提，局部ULP不是此e。

若两reward均在[a,b]，还可直接界moment：
\[
 |M_Q-M_P|\le \eta e^{-\eta a}E_Qe_\ell+
 (e^{-\eta a}-e^{-\eta b})\operatorname{TV}(P,Q).          \tag{11}
\]
此式先插入 \(E_Qe^{-\eta R^B}\)，再用均值定理和TV。用于机器验收的exp常数必须由既有interval_math认证外包，不假设Torch/libm正确舍入。完整新增成本无同单位上界时，a、b、e不能沿用linear-only值。

## 7. 保存值的精确三项分解

旧表指标记 \(T_x^B\)，旧保存leaf payoff记 \(u^B\)（moment时为原torch.exp word），新数学值/区间记 \(u^S\)。则
\[
 E_{Q^S}u^S-T_x^B
 =E_{Q^S}(u^S-u^B)+(E_{Q^S}-E_{Q^B})u^B
 +(E_{Q^B}u^B-T_x^B).                                  \tag{12}
\]
每项必须同input/model/target/leaf/profile及原pin；必要时可在末项继续插入 \(P^B,\widehat m^B\)。

三项分别是输出/scorer定义变化、离散law再分配、旧表相对旧Q52fold残差；不是唯一因果归因，也不自动等同AD误差或参数Hessian。可用保存值直接/区间计算而不认证旧torch.exp。新冻结六-fold未额外读取旧大snapshot或运行这个扩展；若需要，另立固定输入/费用消费，不能修改本次请求。

## 8. 同μ硬门需要逐context余量

固定n个context、\(\mathcal W_\varepsilon=(1-\varepsilon)U_n+\varepsilon\Delta_n\)，ε仍1/512。旧候选减baseline为 \(d_x^B\)，若新候选上误差≤\(u_x^c\)、新baseline下误差绝对值≤\(u_x^0\)，则
\[
 \sup_{\mu\in\mathcal W_\varepsilon}\mu d^S
 \le(1-\varepsilon)\operatorname{mean}(d^B+u^c+u^0)
   +\varepsilon\max_x(d_x^B+u_x^c+u_x^0).                \tag{13}
\]
只有右端≤0才能转移该门。优先按同一顶点计算d+u；分别取几个最坏再相加仅是较松上界，不是精确分解。

P1078均匀主目标和C512约束仍分开。固定whole-policy mixture/合法已认证分区权重可线性聚合误差；不得用参数插值代替，不得漏新增dispatcher费用。权重或可见状态变化还须另界root-law/状态误差。

moment改进可比较每个同μ顶点的candidate上端与baseline下端。ratio分母须严格正；\((1-r_U)/5,(1/r_L-1)/5\) 是零log gain界，不是实际log值。

## 9. 约2e−13的旧pixel余量：明确数值需求

旧saved-law v2 Root review（blob fd55c42bb2e750860fbcf0fa47f730ec73597a36）的最紧pixel增量取负后为
\[
 \gamma=
 \frac{13312691511326170770421377013403954898276410958139514862897117710518561604152375463}
 {66749594872528440074844428317798503581334516323645399060845050244444366430645017188217565216768}.
\]
它属于完整C512、固定conditional portfolio的旧保存词结论，不是新single-path余量。

在精确unit pixel定义上，仅soft→其同words Q52的两端通用量化项合计≤\(2q_s=49/L\)；按(6)从旧Q52到新Q52作两端三角分解，量化部分≤\(4q_s=98/L\)。还必须加machine-node差、输出/scorer差、旧表residual、root-law与费用变化。固定凸权重不扩大统一bound。

若直接沿旧保存pixel words使用(9)，原门仅保证范围[-tol,1+tol]，tol=1/5000000000000；不能默认为严格[0,1]。应将上述TV系数乘以 \(W=1+2\,tol=1+1/2500000000000\)，或核实际更紧值域。精确交叉乘可核 \(\gamma>98W/L>0\)。这只说明量化一项未独自耗尽余量；剩余未知项必须严格小于 \(\gamma-98W/L\)，没有被赋零。

原30路径最大13/22/32 ULP只覆盖两个输入；最紧旧pixel为另一个ID446。它既不是全P/C统一绝对误差，也没有支付(8)/(9)/(13)中所有项。raw linear-MAC旧最紧期望差约−45是另一约束；原branch跨度8416可乘TV界，但未知sampler/decoder等价格不能用“剩45”直接放行。

## 10. 最小后继证据路线

A：把真实single-path算子作为独立新forward定义。旧600步参数只作固定初始化；在所需全P/C上重新得到完整law/真实输出/费用，再按新scorer和同μ门直接验收。共享prefix必须保持已验证single-row调用形状、归约次序和输入words，不能又换成batched GEMM。新工作完整计费；无需证明旧目标逐位相同，也不能沿用旧margin或声称同一目标已优化。

B：严格跨实现桥。对所有被验收输入及合法history取得完整节点/叶数据，或证明覆盖实际dtype/权重/归约次序/非线性库实现的统一误差。标准点积 \(\gamma_n\) 界必须先满足基本运算、舍入、FMA/FTZ、溢出/下溢与操作计数前提；它本身不认证Torch/libm的softmax/sigmoid/tanh。然后逐项进入同μ余量门。

两路都单列真实decoder和完整成本。缺证据时是unknown，不是0；不放宽allclose、不择新输入/阈值、不重标旧8/30。冻结scorer外层与本数学稿没有执行新实验。
