# R349 保存证据的有限层、全支持范围与同动作差值界

状态：SOURCE_ONLY。本文与配套只读再分析程序在 R349 Colab V2 结果公开之后编写。它们不是原实验预声明方法，也未执行；不改原 C8/C9/C10、冻结 critic、策略、费用、时钟、样本、置信预算或原资格。历史八个 C10 下界全部为负；Root 的独立保存审计记录七个真律差为正、一个为负（seed39002、n64、root.0）。本文不筛选它们。

## 1. 同一对象与真正可复用的事件

对有限无环的完整公共状态图，给定合法动作的同一个受控联合核、实际总费用 c、时长 h>0、偏好和终端评价。时钟、预算及影响后继的历史必须在状态中。定义
\[
 F(Y)=EY-h\beta\{\sqrt{1+\operatorname{Var}(Y)/h}-1\},\quad
 H(v)=(1+h\rho)v+h\lambda\log\cosh v,\quad
 Q_ag(s)=H_{s,a}^{-1}\{F_{s,a}(g(S'))-c_{s,a}\}.
 \tag{L1}
\]
终端后继直接使用原 G，不使用非终端 critic；STOP 使用固定公开 G(s)。完整联合结果先形成同一个标量 Y，不独立化模态、不删协方差、不用平均时长替代真实 clock。

固定 critic g 在训练阶段冻结。原校准对全部合法动作和两个 critic 同时给出
\[
 L_{s,a}^{g}\le Q_ag(s)\le U_{s,a}^{g}. \tag{L2}
\]
记 E0 为原 Hoeffding 证明实际使用的“全部均值及原二阶矩同时有效”事件。父文 C3 的方差界和 C4 都是 E0 的确定性推论；只把 C4 当公理时，下文二阶矩推回概率的步骤不能凭空使用。R349 原 truth-row 也显式保留 mean_event 与 second_moment_event。

E0 条件于原训练/冻结历史的概率至少为 1−δ，δ=1/32；每组合内条件 IID，组合之间不要求独立。校准后从已覆盖合法动作选择 candidate 是允许的。baseline 必须保持训练冻结的固定动作，不能被 max-lower 或 STOP 重选。本文不重新声明数据独立，不新增已校准 critic。

假定真实 backup 将共同不变盒 I=[−M,0] 映入自身，且在本文使用的整条线段上风险单调。充分条件为 βM≤1。H 在相应真实取值区间满足
\[
 0<d\le H'(v)\le D,\quad H'(v)=1+h\rho+h\lambda\tanh v. \tag{L3}
\]
R349 原源为 M=h=ρ=1、λ=β=1/4，I=[−1,0]；可用 d=7/4、D=2。D=2 利用 v≤0，不自动扩到正值域。费用为原阶段总效用扣款，不能额外除或乘 h。

## 2. 有符号传播，不用全局最坏 residual 代替有限路径

令 π 是已选定的合法策略；可在 E0 上数据依赖地选取，因为 L2 对全部原合法动作同时成立。定义 e(s)=Vπ(s)−g(s)。在状态 s，选择 a=π(s)，有
\[
 e(s)=r(s)+\{Q_aV^\pi(s)-Q_ag(s)\},\quad r(s)=Q_ag(s)-g(s). \tag{L4}
\]
原 L2 给 r 的有符号区间 [L−g,U−g]。设所有真实可达子节点的误差落在 [ell_j,u_j]，终端后继误差为零。令
\[
 \tau_-(x)=\begin{cases}x/D&x\ge0\\x/d&x<0,\end{cases}\quad
 \tau_+(x)=\begin{cases}x/d&x\ge0\\x/D&x<0.\end{cases} \tag{L5}
\]
则
\[
 e(s)\in[L-g+\tau_-(\min_j ell_j),\
          U-g+\tau_+(\max_j u_j)]. \tag{L6}
\]
证明：沿两后继向量直线，F 的方向导数为 E[b_t D]，b_t≥0、E b_t=1，故风险差在 [min ell,max u]。H逆导数在 [1/D,1/d]，正负两侧分别得到 L5。不可用同一个 1/d 同时作正下界与负上界。

STOP 误差精确为 G(s)−g(s)，没有 child 传播；下一步已经终端的动作也没有 critic 传播项。有限拓扑顺序保证归纳，不需要无穷时域固定点或 1/(1−q)。绝对值简版为 E_s≤r_s+q_s max_child E_child。

对不同冻结 critic，可分别传播同一 π 的值，然后取区间交集；这不是重新选择策略。程序也计算相同 π 相对于每个 critic 的完整全状态 residual \(r_{\pi,g}\)，由原 C9 得 \([g-r_{\pi,g}/(1-q),g+r_{\pi,g}/(1-q)]\)，与局部区间及不变盒相交。空交集必须报不一致，不能填零、换门或隐去失败。

这里没有使用已撤回的 actor 推论。单侧 Qπg−Qactorg≤e 仅控制 greedy 劣化。若 ε≥||Tg−g||∞，正确 residual 界为 max(rπ+e,ε)；只有双向 |Qactor−Qπ|≤e 才能直接用 rπ+e。本程序直接读保存策略并重算相应 residual。

## 3. 同动作取消的精确边界

比较 D_s=Vc(s)−Vb(s)。同动作必须指同一源版本、state、完整 law、费用、clock、偏好和终端评价。名称相同而任一项不同，不能取消。

两方同为 STOP，D_s=0。同为下一步终端的同一个动作，D_s=0。同一非终端动作仅即时动作差为零；后继策略不同，D_s 一般不为零，必须传播子节点 D。

若动作不同，使用共同冻结 critic g，有
\[
 D_s=(Q_{a_c}g-Q_{a_b}g)
      +(Q_{a_c}V_c-Q_{a_c}g)
      -(Q_{a_b}V_b-Q_{a_b}g). \tag{L7}
\]
第一项由同一个 g 的全部动作区间得到；后两项分别传播真实子值相对 g 的误差。若某方 STOP，对应传播项为零。两个原冻结 critic 各给一个 L7 区间后求交；不能把不同 critic 的误差当成同一个误差自动抵消。

反例：root 同一动作确定转到 child，candidate 在 child STOP 得0，baseline 另取动作得−1，root 差仍为 H逆(0−c)−H逆(F(−1)−c)，一般不为零。

## 4. 保留真实概率和 NDU 敏感度的加权传播

同一动作下令 Y_t=(1−t)Y_b+tY_c、D_j=Y_c,j−Y_b,j。整条线段完整支持范围长至多 R，βR≤1。则
\[
 DF(Y_t)[D]=\sum_jp_jb_j(t)D_j,\quad
 b_j(t)=1-\frac{\beta(Y_{t,j}-EY_t)}{\sqrt{1+\operatorname{Var}(Y_t)/h}},
\quad 1-\beta R\le b_j(t)\le1+\beta R,\quad\sum_jp_jb_j(t)=1. \tag{L8}
\]
R 来自全部可达子值区间、精确终端值以及需要时的冻结 critic，不是样本极值。区间可在 E0 上由 L6 推导；L8 是该共同事件上的路径式结论，没有另套“给定这些区间仍 IID”的断言。

已知 D_j∈[ell_j,u_j]，定义
\[
 m_j^-=\begin{cases}(1-\beta R)ell_j&ell_j\ge0\\
                    (1+\beta R)ell_j&ell_j<0,\end{cases}\quad
 m_j^+=\begin{cases}(1+\beta R)u_j&u_j\ge0\\
                    (1-\beta R)u_j&u_j<0.\end{cases}
\]
若已证概率集合 P 包含真实 p，则
\[
 F(Y_c)-F(Y_b)\in
 [\min_{p\in P}\sum_jp_jm_j^-,\
  \max_{p\in P}\sum_jp_jm_j^+]. \tag{L9}
\]
对下、上端分别用 tau_−、tau_+ 得 NDU 值差区间，也可与 L6 相交。完整 cost 在同动作 RHS 差中取消，但非线性 H 仍需 L5，不能将 H逆当成平移线性函数。

证明只用每个 bD 的有符号乘积外包围、非负 p 和真实 p∈P；没有把不同 b 当可独立实现，也没有声称外包围等于最紧界。完整协方差仍在原 F 和 L8 内。高 β 使边际可能负时，本定理不适用。

## 5. 不新增浓度事件：旧冻结函数矩界推回两后继概率

R349 每个 root 动作的完整支持恰有 after.context.0、after.context.1。对任一原冻结 critic，读数 v0,v1 固定。令 p=P(S'=child0)：
\[
 E g=v_1+p(v_0-v_1),\qquad E g^2=v_1^2+p(v_0^2-v_1^2). \tag{L10}
\]
原 E0 给均值区间 [hatmu−e_mu,hatmu+e_mu]，及二阶矩区间 [hatm2−e2,hatm2+e2]；本实验 M=1，e2=min(1,radius)。先与完整支持的均值/二阶矩范围相交，再按系数符号解两个一维线性约束；与 [0,1] 及另一个原 critic 的约束相交，得到 P=[pL,pU]。

系数为零时只检查常量是否在区间内，不能除零或虚构概率信息。空集合保留为不一致。这里使用父证明实际保留的二阶矩事件，绝不是从“方差有效”标签倒推出它。

L10 对原每个动作都成立，所得 P 同时包含真实概率。因此即使后继区间和策略使用同批数据，L9 仍对实际值路径成立，无须额外条件独立，也不需要覆盖任意连续 critic 类。它依赖完整有限支持和确实预先冻结的测试函数。一般大状态的少量矩不能唯一确定分布；只能保留所有满足约束的 P，不能以经验频率点估计代替。

两后继线性和在 [pL,pU] 上的极值只需两个端点有理运算。程序不调用优化器、求根器、原校准模块或模拟器。原 true-law counts 不进入新界；最后只读取原保存 true-value 区间作审核。完整支持/费用来自冻结任务源与原 LAW 的相同字段，不来自样本极值。

## 6. 相对旧 C10 的单侧保证

令 Ic、Ib 为 L6 等得到的策略值区间，均与自己的原 C9 区间相交。令 B_local=lower(Ic)−upper(Ib)，B_pair 为 L7–L10 差值下端，B_old 为原 C10。定义
\[
 B_{\rm combined}=\max(B_{\rm old},B_{\rm local},B_{\rm pair}). \tag{L11}
\]
每项来自同一 E0、同一任务与策略时，D_root≥B_combined 且 B_combined≥B_old。这是同一事件上确定性界的组合，不是在多个未经联合预算的置信区间中择优。可再与差值显然盒 [−M,M] 相交。

它保证“不低于旧下界”，不保证严格更紧或变正。全部旧 C10、新下界、原真律差（包括负差）和 proved/refuted/unresolved 都须保存。E0 实际检查失败时也保存条件界与 false，不能重采样或删状态通过。

严格正的固定策略值差也不是实际采用许可：原数据中的采样/计算/采用成本尚未映射到效用，adopt 始终 false。本文不证明 V* 改善，不重新选择策略。

## 7. 全支持范围中心化：下一校准的独立定理

本节是未来方法，不冒充旧 E0 自动包含的新事件。冻结 X 的完整支持为 [a,b]，R=b−a，c=(a+b)/2，Z=X−c。Z∈[−R/2,R/2]、Z²∈[0,R²/4]。同一均值/二阶矩并集设计的 Hoeffding 半径 A 给
\[
 e_\mu=\min(R,RA),\quad e_{2,c}=\min(R^2/4,(R^2/4)A),\quad
 e_v\le\min(R^2/4,e_{2,c}+R e_\mu). \tag{L12}
\]
未截断简界为 (5/4)R²A，旧原点估计简界为3M²A。证明用 Var(X)=EZ²−(EZ)² 及 |EZ+mean(Zsample)|≤R。平方项界还可用 e_mu min(R,2|mean(Zsample)|+e_mu)。

完整均值必须移回：F(X)=c+F(Z)，但 H逆(c+r)通常不等于 c+H逆(r)。c 应由样本开启前完整支持固定；数据依赖中心直接套固定函数 Hoeffding 另需覆盖或独立性证明。R=0 的确定性变量无统计误差，但须证完整支持确为一点。

对旧数据，不增加事件的收紧是：旧均值区间与 [a,b] 相交、旧方差区间与 [0,R²/4] 相交，以及 L10 原矩线性约束。以更小 R 重算新的 Hoeffding 半径是另一统计论证，必须明确事件/概率预算，不能回写原 δ 或预声明资格。本次脚本不执行 L12，不做新的 sqrt/log/exp/inverse。

## 8. 未来逐层独立校准

下一版本可明确设计层间独立批次：

1. 完成较晚层校准、策略选择与子值区间冻结。
2. 条件于这些历史，再开启真正独立的上一层 joint-outcome 批次。
3. 对全部合法动作以及 lower-child、upper-child 两个已冻 continuation 函数同时校准；同 raw outcomes 可用于二者。
4. 共同单调域内 Q_a(lower-child)≤Q_a(Vchild)≤Q_a(upper-child)。以下函数 lower CI 与上函数 upper CI 包住真 backup。
5. 每层分配 δ_l，条件并集/塔式法则给总失败概率≤sum_l δ_l；动作选择仍需全动作覆盖。

每层可依过去资料选函数，条件新批次必须独立。原 R349 只承诺组合内 IID、允许组间相关，不能把更强层间设计冒归历史事实。替代路线为有限支持 L10 概率集合或真正覆盖全部 continuation 的事件。

不能把根两层压成一次风险、以平均时长代 H，或将 child 区间中点化。

## 9. 完整保存数据与本次未执行菜单

只读输入原 tar.gz：401397 B / 9d915f4099672a9bd8f7ab3c74d96ecbc902c8298c8749c99b22d5f47f37f501，500成员；499原件共2373984B，加310732B的ARCHIVE_INDEX后展开总计2684716B。原 RESULT728487B / eea6ad56ddc6f4af4e7dff36d20057694e2c84893230e906ddef9ba257006182。程序逐成员核固定清单与 ARCHIVE_INDEX，不导入 archive 的 Python。

菜单是 seeds39001/39002×n64/4096 全四份策略，每份两个 root；保留108个 raw 文件与158976原 indices。144校准行的精确矩可用 raw-index 直方图和原 critic words 重建，无新抽样。训练 raw 也构造直方图以核完整索引域，但该直方图不用于拟合。terminal outcome 保持冻结 assessor 的8个完整 joint outcomes，不因某 index 未出现而减支持。

四菜单 root.1 均为两方 quality，子策略不同；root.0 为 candidate cheap 对 baseline quality，按 L7。程序按实际文件核，不填预计新数值。

步骤为：身份/形状；原精确矩与旧 C9/C10 接合；L5–L11 有理运算；最后比较原保存 P160 true values。这是独立 postprocess，不是旧科学重放、采样、拟合、求根、模型或统计覆盖率实验。

## 10. 反例和失败范围

- 样本极值：真实支持{0,−1}、极小负值概率的 law 可能全抽到0；把支持写成{0}会给虚假零误差。
- 同动作 root 不消除 child 策略差；标签相同而 profile/cost 不同更不能消去。
- 稀有 child 仍有真实到达概率与 NDU 敏感度，不能删未访问节点。
- 新 critic 不在 L2 中，除非如 L10 真给完整支持分布集合；“已经保存”不是独立性。
- H 非线性，不能中心化求值后随意加回常数。
- 空交集保留首错/拒绝，不能偷偷扩盒或用真值修正。
- 单侧 actor 条件反例：g=−1、Qπg=−1、Qactorg=0、e=0，rπ=0 而 ractor=1。
- 新方法若逐点在同一 E0 成立仍有效；择优使用未联合预算的新统计事件无此保证。历史是否预声明另行如实记录。

## 11. 来源

1. R349 C1–C12 原最终 THEORY_REVISED_ZH.md，14225B /461375a0fbf4e26bc3fde4305d85cd8209f98cc3973ddbbcde2aa442ccd0d6ee；父包fd6dcbd9b584c1f7e4a907886d7ca67a60dcab8e。
2. 原 V2 包5e8400d54d640d9a08969c45064bbf884b6d90e8及实际 archive 的 calibration/simulator/decision/reference；新脚本不 import 它们。
3. 连续K原稿1d040379e3f524cd624c6ce881dafa973c2ca2e7及两处文字勘误e991e3638ffc451136c0630cff541f71f358d289，原件保留。
4. Hoeffding (1963), JASA58(301):13–30，DOI10.1080/01621459.1963.10500830，原文 https://www.cs.rpi.edu/academics/courses/spring06/random/hoefding.pdf ，此前已读原页13–15定理1。仅 L12 均值浓度引用原定理；L4–L11 在本文另证。

不改变历史负例，不证明自然媒体校准/净采用收益；本新程序尚未执行。
