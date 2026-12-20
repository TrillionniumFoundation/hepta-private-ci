# 固定核、box4 精确连续类的 NDU 全局上界与已证下界

状态：静态准备，未运行新 LP 或本程序中的下界复核。ROOT 是唯一科学 launcher。输入已绑定正常完成的 exact-real Phase II v2；本程序独立于尚无科学终态的 Torch 路线。

## 覆盖范围

固定677d生成核、原95899的32个κ、8输入各1/8、原Q32净终值及费用、原公开filtration。类为原115参数box4精确实数连续头

\[
q=(1+11\operatorname{softmax}(1.5\tanh(Wx+b)))/16.
\]

各固定输入/保存节点的决策由同一组参数给出。已有232 E与2112 F矩阵包含该类的必要条件：原flow、原32κ、同feature同reach别名、latent P21必要条件和280个box4共享根Lipschitz必要行。它不是神经参数像的充分描述，因此其最优值只能作外包上界。

原Hamilton16整个执行类、实际F32连续law、fine64执行law不自动属于此类。Hamilton16仅在v2中作为固定参考。本程序的三个下界law是index3实数、mean训练的v2实数候选和implicit训练的v2实数候选；P15两阶段实现引理将其嵌入上述box4类。每个候选仍独立核全部原32κ和外包E/F。这里不构造新F32参数、不运行模型、不闭合部署或一般全模态训练目标。

## 从递归NDU到线性上界

原局部递归满足

\[
a y+b y^3=m-\alpha v,\quad a=1+\beta\Delta t\ge1,\quad b=c\Delta t\ge0.
\]

因原三个profile的\(\alpha,v,b\ge0\)，且子终值在\([0,1]\)，所以\(0\le y\le m/a\)。在原7个公开continuation组上乘回各组概率，再对根应用同一不等式，得到每个context

\[
J_c\le\mu_{c0}\phi_{c0}/a+\sum_{i>0}\mu_{ci}\phi_{ci}/a^2.
\]

这里幂次来自原递归图层数：根STOP仅一层，所有非根叶都经公开continuation和根两层，包括物理上只精炼一次后STOP的叶。不能把物理叶depth直接代入这个幂次。

原mapping给\(\mu_{ci}=\operatorname{chance}_{ci}u_{j(ci)}\)。于是对8输入平均得到\(J\le c_a^\top u\)，向量\(c_a\)已经含1/8。mean和recursive_mean_variance共有a=1的同一线性上界；implicit使用a=9/8。程序只求这两个目标各一次，不把三个profile平均成一个目标。

每个context还有独立解析界

\[
J_c\le\max\{\phi_{c0}/a,\max_{i>0}\phi_{ci}/a^2\}.
\]

8个最大值的平均是无求解器的备选上界。程序取它与精确LP对偶上界的较小者，保留两项原值及选择来源。此界可能较松，因为它丢弃方差和cubic惩罚；报告gap不能宣称非零gap已闭合。

## LP只使用原κ必要约束

采用已独立核验的COUPLED_MATRIX固定原字，数值问题为

\[
\max c_a^\top u,\quad Eu=e,\quad Fu\ge f,\quad u\ge0.
\]

360变量、232等式、2112不等式，F中的32个quality行全部保留。虽然输入矩阵文件还存有A、tau和旧margin层元数据，本程序不将这些字段建入LP；不用δ64、不用γ、不加二阶段共享等式或P15来缩小全局外包。

源重新核原112 E/392 F为原mapping的完整前缀，并核72条flow的明确系数。其余必要条件依赖已严格复核的固定coupled矩阵及独立审计身份，不声称本程序重新证明了整个历史审计。

## 精确质量预条件与对偶回变换

对context c，把其根与8个子节点的flow等式相加，得终端概率总量\(H_cu=1\)。quality行原式为\(F_i u\ge\kappa_i\)。取原support范围\(s_i>0\)，或常数text行取s=1，等价写为

\[
F'_i u=(F_i-\kappa_iH_c)u/s_i\ge0.
\]

这是精确行变换，没有把κ放松或增加实施缓冲。数值LP使用这些等价行；浮点系数和传给HiGHS的每个目标/矩阵值保存为binary64十六进制。

对minimize −c、Aub=−F′，SciPy返回的RHS marginals记ν、μ。取\(y'=-\nu\)、\(z'=\max(0,-\mu)\)，然后转换回原行：quality行\(z_i=z'_i/s_i\)，并对H_c中各flow的y加\(\kappa_i z_i\)。非quality行保持z。对偶符号的依据为

\[
E^Ty'-F'^Tz'-c=E^Ty-F^Tz-c.
\]

任何浮点提案只转为其准确binary64有理值，不能依赖solver success或容差判断。若返回结果没有完整有限marginals，明确使用全零起始对偶，再做下述修复；不重求解。

## 真正可行的有理对偶与2Σε修复

先精确计算360列

\[
d=E^Ty-F^Tz-c,\qquad \epsilon_c=\max_{j\in c}(-d_j)_+.
\]

对context c的根flow的y加2ε_c，8个子flow的y各加ε_c。原flow结构使每个普通列增加ε_c，根STOP列增加2ε_c，故所有修复后列严格按原有理数据核非负。对偶上界增加恰为\(2\sum_c\epsilon_c\)。同时核完整列增量恒等式与目标增量恒等式。

最终保存232个y、2112个非负z、360个修复前后列余量、8个ε、修复前后目标。弱对偶给

\[
J\le c^Tu\le e^Ty-f^Tz.
\]

这里c已含1/8，修复量不再乘1/8。修复也可由原flow推出的\(\sum_{j\in c}u_j+u_{c,root,STOP}=2\)直接解释。它不假设数值LP达到最优。

## 真实v2下界与gap

绑定v2的8份实际产物、正常终态、源和INPUT；核manifest、完整SHA、terminal状态及计数一致。作者只静态读取这些旧结果，没有运行本程序。

执行时将三个实数law逐个重新构造360 occupancy与584 leaf probabilities，核P15、232 E、2112 F及全部32原κ；重新调用原R的80-bit包围函数核3×3×8×8=576次aggregate，并与v2已保存的每个context、每个profile区间及quality逐项相等。没有导入v2训练源，只有原保存catalog reader和原R定义被加载。

各profile分别报告三个候选的精确区间与gap。最大已证下界L取三个区间下端的最大值；mean训练候选若在implicit profile下更强，必须原样成为该profile的较强下界。若全局上界为B，则

\[
0\le J^*-J_{\text{chosen}}\le B-L.
\]

报告“上界减候选值区间”时会与非负域相交；不会把B减候选区间上端当成真实最优性gap的正下界。只有B=L时才能在本固定精确连续类内宣称最优闭合。ROOT另行准备的v3更细可行前缀可在独立验出下界后复用同一个上界，无需为了新增下界而重新求LP；本源固定绑定v2。

## 固定工作预算与失败语义

CPython3.12.16，NumPy2.3.5，SciPy1.17.0；两次HiGHS-ds各time_limit4s、maxiter10000、presolve=true、primal/dual tolerance1e−9、threads1/parallelfalse。仅接受当前官方wrapper转交threads/parallel的已知warning，其它warning保留并拒绝作为完整执行。

整个独立进程工作CPU25s/wall40s、封口CPU28s/wall43s、RLIMIT_CPU30/31、AS512MiB、FSIZE1MiB、NOFILE64、CORE0、alarm45s、单核affinity、nice≥15、六线程环境1。无cgroup、无额外watchdog；wall START在stdlib imports后。只有两次LP请求，无SLSQP、模型或采样调用，不自动增预算或重试。

18个数据/历史产物输入共1,788,528 B，另加本源；stdin≤32KiB、单输入≤2MiB、联合≤6MiB。8输出单件≤1MiB、总≤4MiB；exclusive写、fsync、全字读回、输入postimage与namespace检查。只有ROOT实际正常exit0和8件完整才是新结果；失败前缀原样保留。准备文件不能充当已求得的上界或gap。
