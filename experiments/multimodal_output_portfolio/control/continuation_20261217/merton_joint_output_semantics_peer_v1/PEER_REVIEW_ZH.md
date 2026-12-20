# Encoder–NDU–Merton 输出组合：独立数学复核

## 结论与固定对象

原稿为 merton_joint_output_semantics_v1/THEORY_ZH.md，17,331 B，SHA256 12f2c8aec24a01b1432fe7373c6fce0f89e377cb6d7dd3e346b4495a02d38a0e，Git e76a67d8ba7a36d7d7992caeb77faaa8e51a8671。246行已分三段全文读取；本报告不改原稿。

categorical 全方差、其 mean–variance 目标的凸性、共同支持域单调性、标量共同噪声子模型的 Merton 二次型均正确。score/path 梯度公式在固定取导坐标下也正确。发布前应明确四点：预算状态与边界；全局期望质量约束如何进入动态规划；score 与重参数化的坐标约定；continuation group 归一质量的链式导数。

第四节目前是有条件的局部/资源约束子问题，不能直接称为已求解第一节全部全局质量约束的 HJB。

## 1. categorical、同时组合、短时切换

给定信息 \(\mathcal F_t\)，若权重 \(\pi\) 可测、所有结果联合定义，令
\(\mu_i=\mathbb E[Y_i|\mathcal F_t]\)、
\(\Sigma_{ij}=\operatorname{Cov}(Y_i,Y_j|\mathcal F_t)\)。
同时实现 \(Y_\pi=\sum_i\pi_iY_i\) 才有方差 \(\pi^\top\Sigma\pi\)。若权重还有未条件化的随机性，需要另加全方差层；四组边际数据不能自动确定联合 coupling。

一次 categorical 选择的原公式正确，且可直接重写为

\[
C_\alpha(\pi)=\sum_i\pi_i(\mu_i-\alpha v_i)
-\alpha\left[\sum_i\pi_i\mu_i^2-(\pi^\top\mu)^2\right]
\le \max_i C_\alpha(e_i).
\]

这同时证明无附加约束的单纯形至少有一个纯动作最优。质量约束形成的新可行多面体，其顶点本身可能是混合分布；两者不冲突。抽取 A 前后的条件信息必须固定。

短时切换处应补上有限步长的漂移方差。冻结一步起点系数，先抽 A，未来创新条件独立，令
\(\Delta Z=b_A\Delta+\sigma_A\sqrt\Delta\,\xi\)，
\(\mathbb E\xi=0,\operatorname{Cov}\xi=I\)。则这个冻结系数模型的精确式为

\[
\operatorname{Cov}(\Delta Z|\mathcal F_t)
=\Delta\sum_i\pi_i\sigma_i\sigma_i^\top
+\Delta^2\left[\sum_i\pi_i b_i b_i^\top-\bar b\bar b^\top\right].
\]

原稿的平均协方差是瞬时率/一阶极限，不是有限步长全部协方差。快速切换的收敛还需非预见控制、创新结构及平均化条件。互斥事件的 \(\mathcal L^r,\Gamma^r\) 线性式正确；公共同时冲击应另设联合跳跃通道。

## 2. 局部单调性证明正确，还需支持域保持

对共同区间 \([a,b]\)，\(2\alpha(b-a)\le1\) 保证
\(w_s=1-2\alpha(Z_s-\mathbb EZ_s)\ge0\)、\(\mathbb Ew_s=1\)，所以

\[
|C_\alpha(Y)-C_\alpha(X)|
\le\int_0^1\mathbb E[w_s|Y-X|]ds
\le\|Y-X\|_\infty.
\]

原证明成立；逆函数界可加强为
\(\operatorname{Lip}(h_\Delta^{-1})\le(1+\delta\Delta)^{-1}\)。

要用于完整后向递推，还须证明所有 admissible continuation 都留在此域。可用时变区间 \([a_t,b_t]\) 的充分条件：终端值位于终端区间，且

\[
2\alpha(b_{t+\Delta}-a_{t+\Delta})\le1,
\quad
h_\Delta(a_t)\le a_{t+\Delta}+r_{\min,t}\Delta,
\quad
h_\Delta(b_t)\ge b_{t+\Delta}+r_{\max,t}\Delta.
\]

若允许即时停止，当前停止值也应落在当前区间。用
\(C_\alpha(a)=a,C_\alpha(b)=b\) 即可归纳。不必采用这一组条件，但需要明确某个有效的不变域。

小步长本身不能消除有限跳跃或远尾结果的支持宽度。全空间单调性确实不成立：\(\alpha=1\)，X恒0，Y各半概率取0、3，则 \(Y\ge X\)，却 \(C_1(Y)=-3/4<0=C_1(X)\)。跳跃项对远端值的导数 \(1-2\alpha[V(x+j)-V(x)]\) 也直接显示同一限制。

局部单调性之外，动态规划仍需同一信息结构下可拼接的控制族。共享参数和全局期望约束不是由这个支持域条件自动解决的。

## 3. 带预算 HJB、跳跃成本及停止

原稿第一节将 B 纳入 X 又单独写 dB，第四节的生成器是否已作用于 B 不明确。建议把非预算状态记为 x，令 \(\mathcal L_x^a\) 只作用于 x，写成

\[
\boxed{0=V_t+\sup_{a\in A(x,B)}
\{\mathcal L_x^aV-c(x,a)\cdot\nabla_BV+r(x,a)
-\delta V-\kappa V^3-\alpha\Gamma_x^a(V)\}.}
\]

若采用完整增广生成器，则声明其中已含预算项，避免再加一次。确定性预算漂移不产生额外 carré-du-champ；随机预算变化要用完整增广生成器。

对 \(Y=V(t+\Delta,x_{t+\Delta},B_{t+\Delta})\)，
\(\mathbb E_tY=V+\Delta(V_t+\mathcal L_x^aV-c\cdot\nabla_BV)+o(\Delta)\)，
\(\operatorname{Var}_tY=\Delta\Gamma_x^a(V)+o(\Delta)\)。
代入局部递推即得上式，原文的符号及风险系数没有错误。

若 token/refine/调用的资源在事件时整块扣除，应写

\[
(x,B)\mapsto(T_i x,B-k_i),\qquad
\mathcal L_{\rm jump}^aV
=\sum_i r_i[V(T_i x,B-k_i)-V(x,B)].
\]

\(\Gamma\) 也使用同一增广差值的平方，并禁止无法支付的动作。单独的连续 \(-cV_B\) 不能表示所有此类实现。未补偿 Poisson 积分需声明有限活动或足够可积性；一般无限活动模型要明确补偿/截断约定。

B=0时若无零成本继续动作且必须输出，应给 \(V(t,x,0)=G_{\rm stop}(t,x,0)\)。若仍有零成本动作，则是受限控制/state-constraint边界，不能直接套该 Dirichlet 条件。多资源逐边界面处理。

允许立即自由停止时，在一致的终端/边界约定下可写

\[
\boxed{\max\{G_{\rm stop}-V,\;
V_t+\sup_a[\mathcal L_x^aV-c\cdot\nabla_BV+r-\delta V
-\kappa V^3-\alpha\Gamma_x^a(V)]\}=0.}
\]

有界 hazard 项在给定当前状态后停止值确定的模型中正确。若停止还产生新的随机 mark，线性差与差的平方都要对其条件 law 积分。即时停止与有界 hazard 的区分应保留。

## 4. 全局期望质量门不能隐含地塞进 A(x,B)

\(\mathbb E[Q_m(O_\tau,x)]\ge\kappa_m(x)\) 通常是起始任务分布下的全局约束。不同状态的 continuation 未必能任意拼接而保持原门限。因此仅写 A(x,B) 尚不足以定义原问题的 Bellman 可行类。

可选择：在有限轨迹/occupancy问题中保留原期望不等式，并说明 HJB 的松弛性质；或者把剩余质量承诺加入状态，使分支承诺按当前概率聚合满足上层承诺；或者给出单独证明了等价性/强对偶与可行策略恢复的对偶扩展。每条路线都需要真实的控制/状态定义。

特别是，把 \(G\) 改为 \(G+\lambda Q\) 后送入 NDU，一般不等于原约束的普通 Lagrangian。仅一步就有

\[
C_\alpha(G+\lambda Q)
=C_\alpha(G)+\lambda\mathbb E Q
-2\alpha\lambda\operatorname{Cov}(G,Q)
-\alpha\lambda^2\operatorname{Var}(Q).
\]

而原 Lagrangian 是 \(C_\alpha(G)+\lambda(\mathbb EQ-\kappa)\)，没有新增的两个风险项。递归 h 还会增加非线性差异。原稿没有明确犯下这个替换错误，但必须防止读者据现有 HJB 推断它已经处理了全部全局质量约束。

建议第四节明确标注“先处理局部/资源约束子问题”，并把全局质量约束的增广方式列为独立待闭合项。

## 5. Merton QP：原式正确，预算修正可以显式给出

原标量共同噪声模型给出

\[
H(\pi)=(V_z\mu-\ell)^\top\pi
-\tfrac12\pi^\top[Q+(2\alpha V_z^2-V_{zz})\Sigma]\pi.
\]

原 b、M 的系数与符号均正确。若预算消耗也为
\(c(\pi)=c_0+d^\top\pi+\tfrac12\pi^\top C\pi\)，且预算确定性变化，则完整依赖控制的项为

\[
\boxed{b_{\rm eff}=V_z\mu-\ell-V_Bd,\qquad
M_{\rm eff}=Q+V_BC+(2\alpha V_z^2-V_{zz})\Sigma.}
\]

多资源对各 \(V_{B_k}d_k,V_{B_k}C_k\) 求和。若预算也有随机增量，需保留相关交叉导数；不能再沿用这个简化式。预算扣除与 r 中的成本处罚应声明各自含义及单位，以便审查是否重复计算。

当 M 正定、A非空闭凸，完成平方后目标严格凹且具强制性，存在唯一 M-投影，原稿的结论成立；A无需紧。等价 KKT 条件为
\(0\in M\pi^*-b+N_A(\pi^*)\)。

可补的边界分类是：

- 无约束 M半正定、\(b\in\operatorname{Range}(M)\)：最优集 \(M^+b+\ker M\)，通常不唯一。
- 无约束 M半正定、b有非零零空间分量：目标向上无界。
- A紧时，无论 M是否半正定，连续目标均取到最优；M不定时一般是非凹二次优化，不能使用凸QP唯一性结论。
- 若只在可行集合的仿射切空间上正定，也可能有唯一约束解；原文给的是便于检验的充分条件。

这一局部解依赖真实的联合噪声、价值导数、成本模型和控制域；既不构成未知价值函数的解，也不构成整个共享神经模型的全局最优证明。

## 6. 递归 score/path 梯度的正确坐标

原公式在下述解释下正确：用一个与参数无关的参考空间，令
\(P_\theta(d\omega)=p_\theta(\omega)\nu(d\omega)\)，条件信息固定，
\(\partial_\theta Y_\theta(\omega)\) 在固定 \(\omega\) 下取导，
\(s_\theta=\partial_\theta\log p_\theta(\omega)\)。
需要可微/支配可积、支持或边界处理，才能交换微分与积分并得到 \(\mathbb E_\theta s_\theta=0\)。

此时

\[
m'=\mathbb E[Y']+\mathbb E[Ys],\quad
(\mathbb EY^2)'=\mathbb E[2YY']+\mathbb E[Y^2s],
\]

故

\[
\boxed{
C_\alpha'=\mathbb E[(1-2\alpha(Y-m))Y']
+\mathbb E[(Y-\alpha Y^2+2\alpha mY)s].
}
\]

条件常数可从 score influence 中减去，限于其与当前积分变量无关且 score均值为零的前提。

**完整重参数化与物理输出密度 score 不能对同一次分布移动重复相加。** 例：\(Y_\theta=\theta+\varepsilon,\varepsilon\sim N(0,1)\)：

- 固定基础噪声表示：\(Y'=1\)，基础噪声 law不依赖参数，score为0。
- 固定输出坐标 y 表示：\(Y(y)=y\) 的显式导数为0，密度score为 \(y-\theta\)。

两者各自给 \(dC_\alpha/d\theta=1\)。若把第一种表示的 \(Y'=1\) 和第二种表示的 score同时代入，就错误得到2。应在实现合同中写明固定的是原始随机数、离散动作索引、输出样本还是其他坐标。混合离散/连续过程可以合法混合估计器，但每一部分概率迁移只计算一次。

参数变化的支持边界、first-passage、reset以及参数依赖的 conditioning 需额外处理。固定原始观察历史/filtration，再把 encoder 状态作为其可微函数，是一种清楚的表述；不能直接假定随参数改变的信息压缩拥有同一个条件微分算子。

若 \(\alpha,\delta,\kappa\) 也学习，在固定 \(\Delta\) 下准确的隐式微分为

\[
\boxed{
h_\Delta'(V)\,dV
=\Delta\,dr+dC_\alpha|_{\alpha\ {\rm fixed}}
-\operatorname{Var}(Y)\,d\alpha
-\Delta V\,d\delta-\Delta V^3\,d\kappa.
}
\]

这里固定alpha项包含上面的值与law两项。终端值、状态路径、decoder及encoder的导数按同一表示继续回传。原稿“需要加显式导数”的方向正确，建议把这条式子直接写出。

## 7. continuation group：质量导数必须中心化

原稿的“某叶概率灵敏度包含两条链”方向正确，但 \(\mu_i\) 未定义为无条件叶概率还是归一条件概率。两种坐标不能混用。令

\[
\rho_i=P(\text{leaf }i),\quad
W_g=\sum_{j\in g}\rho_j>0,\quad
p_{g,i}=\rho_i/W_g,\quad
v_g=F_g(p_g,y_g),\quad
J=F_0(W,v).
\]

固定叶值，记 \(D_{g,i}=\partial F_g/\partial p_{g,i}\)，取一个光滑扩展；沿概率单纯形的切向微分不依赖其加常数的自由度。由商法则：

\[
\frac{\partial p_{g,j}}{\partial\rho_i}
=\frac{\mathbf1_{\{i=j\}}-p_{g,j}}{W_g},
\qquad
\frac{\partial v_g}{\partial\rho_i}
=\frac{D_{g,i}-\sum_{j\in g}p_{g,j}D_{g,j}}{W_g}.
\]

因此对 \(i\in g\)，正确链式系数为

\[
\boxed{
\frac{\partial J}{\partial\rho_i}
=\frac{\partial F_0}{\partial W_g}
+\frac{\partial F_0}{\partial v_g}
\frac{D_{g,i}-\sum_jp_{g,j}D_{g,j}}{W_g}.
}
\]

所有叶质量总和为1时，最终只作用于 \(\sum_i d\rho_i=0\) 的切向扰动；各梯度可加一个公共常数而不改导数。若叶值也依赖参数，另加经 \(v_g\) 的值路径导数。

对当前 mean–variance / h 形式，可取

\[
D_{g,i}
=\frac{y_i-\alpha_g y_i^2+2\alpha_gm_g y_i}{h_g'(v_g)}.
\]

外层对组值的导数则为
\(W_g[1-2\alpha_0(v_g-m_0)]/h_0'(J)\)。
这把“外层质量链”和“组内归一law链”完整分开了。

一个无需数值实验的必要一致性检验：令所有h为恒等、alpha为0、阶段收益为0。应恢复
\(J=\sum_i\rho_i y_i\)、
\(\partial J/\partial\rho_i=y_i\)。
上式给
\(v_g+W_g(y_i-v_g)/W_g=y_i\)。
遗漏外层项、遗漏中心化或遗漏1/W_g均通常不满足这一检验。

原稿原式仅在其中 \(\partial R_g/\partial\mu_i\) 已经被定义成对**无条件**叶质量取导并包含上述商法则时成立。建议用 \(\rho,p,W\) 三套不同符号明确写出，避免读者把原式理解为对条件概率的普通偏导直接相乘。

## 8. 共享90投影与存在性

该固定目录 mask全为1时，每动作23个box4参数由16个state系数、两个remaining系数u/v、四个mask系数及bias组成。令后五项之和为 \(c\in[-20,20]\)，root/child offset为

\[
a=u+c,\qquad b=(u+v)/2+c.
\]

存在 \(u,v\in[-4,4]\)、\(c\in[-20,20]\) 等价于三个区间

\[
[a-4,a+4],\quad[2b-a-4,2b-a+4],\quad[-20,20]
\]

有公共交集。一维区间两两相交即有公共交集，对应正好为
\(|a|\le24,|2b-a|\le24,|a-b|\le4\)。
c区间内每个值也都可由五个box4数之和实现。因此原必要充分域正确，并保持16个state系数的共享性。有效维数“至多90”也正确；softmax公共平移还可能产生冗余。

这一投影限定于固定目录的mask/remaining特征。真实缺失模态mask变化后，四个mask系数不能再统一折叠为常数c。原稿已经限定“当前固定目录”，建议保留该限定。

存在性段落中的“所有group质量有严格正下界”应明确改成**continuation group总概率质量 \(W_g\ge\eta>0\)**，不是内容quality分数。此下界须在整个参数可行域上一致，或由有限目录、连续严格正law和紧域推得。它保证组内归一不遇到0/0；质量约束的连续性负责可行集闭性，两件事作用不同。

在这些前提和非空可行集下，有限复合递归连续、可行集紧、最优值取到的 Weierstrass 论证成立。它没有证明某个训练算法找到最优，也没有把实数law、F32和Hamilton量化law合并。

## 9. 建议的修订优先级与尚未证明之处

| 优先级 | 位置 | 精确改动 |
|---|---|---|
| 必须 | 第4节及第1节衔接 | 明确HJB仅含局部/资源约束的范围，或给出全局质量承诺/等价对偶的增广状态 |
| 必须 | 第4节 | 声明生成器是否包含B；补 \(-c\cdot\nabla_BV\)、跳跃扣费和B=0边界 |
| 必须 | 第6节 | 固定参考概率空间/conditioning，注明重参数化与输出密度score不可重复计算 |
| 必须 | 第6节 | 定义 \(\rho_i,W_g,p_{g,i}\)，补组内归一的中心化和1/W_g |
| 建议 | 第2.3节 | 把平均协方差称为瞬时率/一阶极限，列出有限步长漂移方差 |
| 建议 | 第3节 | 给出可核的不变支持域条件，或明确此条件仍待具体模型证明 |
| 建议 | 第4节QP | 写明预算成本对b、M的显式修正及PSD/不定情形 |
| 建议 | 第5节 | 将“group质量”明确为概率质量，保留固定mask目录范围 |

本审阅没有发现上述核心代数公式中需要推翻研究方向的错误，但以下仍是独立证明任务：真实神经生成状态的Markov/信息充分性；网格极限的一致展开与收敛；混合jump/reset/stop系统的解存在唯一与边界比较原理；全部全局质量约束的动态承载；共享类最优解可求性的算法界；encoder/decoder实际训练及未见数据检验。

原稿把理论子模型、固定目录研究和完整全模态模型分开是必要的。建议用本报告的明确前提保留其“方向在建模上可行”结论，将尚未建立的等价性和全局最优证明列为未闭合项。

## 审阅方法与边界

本报告为独立纸面推导及静态源文审阅：没有H调用、没有科学程序、没有Torch/Rust/AST/compile、没有新的求值分数、没有ref更新。反例与化简均是本报告中可逐式核查的代数，不是伪装成实验的数值计算。

原稿所引论文的历史背景和shared90实现中的“已保留两条链”属于其他来源的事实；本次没有重跑这些实现，也没有把原稿自身叙述当作独立执行证明。全文源绑定、读取终态与原稿末次不变校验另存元数据；原稿原字节保持。
