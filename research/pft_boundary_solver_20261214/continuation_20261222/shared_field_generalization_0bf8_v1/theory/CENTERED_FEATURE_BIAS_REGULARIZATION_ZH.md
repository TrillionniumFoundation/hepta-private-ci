# full 与 bias 的正则化口径：训练均值、常数方向与固定中心化

日期：2026-12-22。纯数学问题定义与下一方案的审查合同；没有新fit、读取新验证或用阶段B结果选择超参数。已失败的B结论不变。以下是条件性代数反例，不断言实际特征恒定、近似恒定或秩亏；本文没有读取实际统计量。

## 1. 常数特征的精确正则折扣

用V表示词表大小，r表示特征维数。原参数化为

\[
\phi=(1,u)/\sqrt2,\quad\|u\|\le1,\quad B=[b,W],\quad
f_B=(b+Wu)/\sqrt2,
\]
\[
\Omega(B)=\mu(\|b\|^2+\|W\|_F^2)/2.
\tag{1}
\]

bias-only使用相同首列1/√2及μ‖b‖²/2。若u恒等于m，实现同一个非零constant logits shift c需b+Wm=√2c。令t=(1,m)，最小范数解是

\[
[b,W]_{\min}=\frac{\sqrt2c\,t^\top}{1+\|m\|^2}.
\]

所以

\[
\Omega_{\rm full,min}=\frac{\mu\|c\|^2}{1+\|m\|^2},
\quad\Omega_{\rm bias}=\mu\|c\|^2,\quad
\boxed{\frac{\Omega_{\rm full,min}}{\Omega_{\rm bias}}
=\frac1{1+\|m\|^2}\in[1/2,1].}
\tag{2}
\]

c=0时两者均为0，不定义0/0。相同μ不消除多个常数列共享同一响应的范数折扣。

## 2. 一般u=m+v：平均响应与常数函数不同

令m=E_tr u、E_tr v=0，E_tr使用预定文章任务权重。设a=b+Wm，则

\[
f_B=(a+Wv)/\sqrt2,\qquad E_{\rm tr}f_B=a/\sqrt2.
\]

原ridge变为

\[
\frac2\mu\Omega=\|a-Wm\|^2+\|W\|_F^2
=\|a\|^2-2a^\top Wm+\operatorname{tr}[W(I+mm^\top)W^\top].
\tag{3}
\]

所以平均响应a与中心化上下文斜率W之间存在交叉项。固定a、W=0时，正则项对W的梯度为−μamᵀ。令S=I+mmᵀ，完成平方为

\[
\frac2\mu\Omega
=\operatorname{tr}[(W-W_a)S(W-W_a)^\top]
+\frac{\|a\|^2}{1+\|m\|^2},\quad
W_a=\frac{am^\top}{1+\|m\|^2}.
\tag{4}
\]

固定训练平均响应的最小代价总有该折扣，但函数一般不恒定。若Σ=E_tr[vvᵀ]，W_a导致

\[
E_{\rm tr}\|f_B-E_{\rm tr}f_B\|^2
=\frac{\|a\|^2m^\top\Sigma m}{2(1+\|m\|^2)^2}.
\tag{5}
\]

只有相应方差较小时，这种分担才接近常数。

### 一般设计上真正恒定的函数

令Π₀投影到span{u_i−m}的正交补，m₀=Π₀m。在所有训练点上保持常数，必须W(u_i−m)=0，即W=WΠ₀。只有m₀能分担常数响应，故精确比例为

\[
\boxed{\Omega_{\rm full,min,const}/\Omega_{\rm bias}
=1/(1+\|m_0\|^2).}
\tag{6}
\]

若中心化特征张成R^r，m₀=0，恒定函数没有折扣。例如r=1、训练u取0和1，m=.5但v张成R，constant输出强迫W=0，比例为1而不是.8。因此不能仅凭m≠0推断实际存在式(2)的折扣；均值／斜率耦合式(3)则仍成立。

## 3. 无上下文信息也能出现full训练CE优势

取两个词、父logits为0、u恒为1，所有训练任务的标签都是词1。用logit差t描述最小规范下的shift c=(t/2,−t/2)。固定父保护分布为均匀分布、保护特征也相同。训练相对CE为
d(t)=log(1+exp(−t))−log2，保护KL为log cosh(t/2)。

所有任务d相同，因此任意k的尾部目标都是d，二次平滑也选择q₀且平滑惩罚为0。约化目标分别是

\[
F_{\rm bias}(t)=d(t)+\gamma\log\cosh(t/2)+\mu t^2/2,
\]
\[
F_{\rm full}(t)=d(t)+\gamma\log\cosh(t/2)+\mu t^2/4.
\tag{7}
\]

二者严格凸，在0的导数均为−1/2。若t_b是bias的正最优点，full在该点的导数为−μt_b/2<0，所以t_f>t_b，full训练CE严格更低，却没有任何上下文信息。

这证明训练CE优势本身不能识别语义特征迁移；没有证明实际A结果由这一机制导致。既有B中full没有赢过bias，仍按原结果报告。

## 4. 一条可预注册的固定中心化方案

只用训练任务计算m，之后在train、protection及任何新输入上都冻结它：

\[
w(x)=\frac{u(x)-m}{2},\qquad
\phi_c(x)=\frac{(1,w(x))}{\sqrt2},\qquad
B_c=[a,V_c].
\tag{8}
\]

因为‖m‖≤1、‖u‖≤1，所以‖w‖≤1，进而‖φ_c‖≤1。训练均值E_tr w=0，因而

\[
f_c=(a+V_cw)/\sqrt2,\quad E_{\rm tr}f_c=a/\sqrt2,\quad
\Omega_c=\mu(\|a\|^2+\|V_c\|_F^2)/2.
\tag{9}
\]

给定训练平均shift c，必须a=√2c，故最小惩罚精确是μ‖c‖²，与bias-only一致，等号由V_c=0达到。训练点上恒定函数的最小代价也相同；中心化特征即便有零空间，也不能再用它降低a的代价。

在式(7)的反例中w=0，full最优V_c=0，与bias问题完全相同。这个修复针对明确的均值／常数方向口径，不保证full与bias具有相同容量、各向同性函数范数或未见泛化能力。

## 5. 必须披露的变化：上下文斜率惩罚也变了

固定m时，新旧函数类相同：令a=b+Wm、V_c=2W，就有对所有x相同的logit函数。但新惩罚在(a,W)坐标下是

\[
\Omega_c=\frac\mu2(\|a\|^2+4\|W\|_F^2),
\tag{10}
\]

旧惩罚是μ(‖a−Wm‖²+‖W‖²)/2。因此本方案同时消除了交叉项，并把同一物理上下文斜率的平方惩罚系数变为4倍。不能描述成“只中心化，原函数空间正则完全没变”。

训练加权二阶矩满足

\[
E_{\rm tr}[\phi_c\phi_c^\top]
=\begin{pmatrix}1/2&0\\0&\Sigma/8\end{pmatrix}.
\tag{11}
\]

bias方向与中心化特征在该训练测度下正交，但Σ仍可各向异性或秩亏。所谓匹配，仅指同一个bias响应的惩罚及独立mean/context分解；不是所有非恒定函数、参数数量或统计复杂度完全公平。

若为了恢复原W的斜率惩罚而改用μ(‖a‖²+‖V_c‖²/4)/2，那么以B_c的Euclidean范数计，强凸下界只有μ/4；不能继续沿用μ的残差证书。本稿采用式(9)这一条固定规则，不做缩放网格。

## 6. 保留的确定性优化条件

m只由训练统计一次确定，优化B时不再变化；父logits、保护teacher、Q基底和任务权重固定。完整CE及固定父KL对B_c仍凸，R≤1给

\[
\|\nabla\ell_i\|_F\le\sqrt2,\qquad
\|\nabla^2\ell_i\|_{\rm op}\le1/2.
\]

式(9)的ridge保留μ强凸。对原capped-simplex尾部平滑，

\[
Q_k=\{q\ge0:\sum q_i=1,\ q_i\le1/k\},
\quad q_\eta=\operatorname{Proj}_{Q_k}(q_0+d/\eta),
\]

仍有

\[
0\le F-F_\eta\le\eta(1/k-1/N)/2,
\]
\[
L_\eta\le\mu+(1+\gamma)/2+2N/\eta,
\quad F(B)-\min F\le\zeta+r^2/(2\mu).
\tag{12}
\]

r必须是在新参数B_c和新特征下计算的梯度范数，ζ仍为T_k(d)−qᵀd。原N32/k8/μ.1/γ1/η.01对应偏差0.00046875和安全L上界6401.1；不据B结果调参。

中心化只针对预定uniform-task训练测度。一般保护集、新输入或尾部权重q下的特征均值不为0；不得在每次q变化、batch或split上重新计算m。否则它不再是本稿的固定特征凸目标。

## 7. 稳定性：固定中心与数据依赖中心必须区分

若m是外部固定常量，原fixed-feature推导可直接使用：例如任务均值CE加μ-ridge和固定保护项，替换一个训练任务的uniform stability上界为4/(μN)，其中N是文章任务数。把m从同一训练集重新估计时，不能不加修改地照搬该界。

设N个任务各自的u均值为m_i，‖m_i‖≤1，m=N⁻¹Σm_i。替换一个任务S→S'，则

\[
\|m(S)-m(S')\|\le2/N,\qquad
\delta_\phi:=\sup_x\|\phi_{m(S)}(x)-\phi_{m(S')}(x)\|
\le1/(\sqrt2N).
\tag{13}
\]

对同一个B，任意输入的logit差不超过‖B‖_Fδφ。这是冻结中心统计量变化的确定性表示漂移界。

### 对原尾部与平滑尾部均成立的保守界

假设保护数据和父teacher不变、ridge中心为0。因为在B=0处所有相对损失d_i=0、保护梯度=0，可选范数≤√2的次梯度；μ强凸给每个精确极小点

\[
\|B_*\|_F\le M:=\sqrt2/\mu.
\tag{14}
\]

在‖B‖≤M球内，改变中心使每个CE及保护KL的变化不超过√2Mδφ。尾部最大化对d的∞范数是1-Lipschitz。替换一个完整任务时，其相对CE变化至多2√2M，而q_i≤1/k，所以两个完整目标在该球上的差满足

\[
|F_S(B)-F_{S'}(B)|\le
\Delta_F:=(1+\gamma)\sqrt2M\delta_\phi+
\frac{2\sqrt2M}{k}.
\tag{15}
\]

此式对非光滑尾部及使用同一q₀、η的二次平滑尾部均成立。将两个μ强凸最优性不等式相加，得到

\[
\|B_S^*-B_{S'}^*\|_F\le\sqrt{2\Delta_F/\mu}.
\tag{16}
\]

在任意固定新输入／标签上的CE差进而不超过

\[
\sqrt2\{\sqrt{2\Delta_F/\mu}+M\delta_\phi\}.
\tag{17}
\]

这是安全而通常很松的算法敏感性界，不是当前WikiText测试的置信区间。若k与N成比例，它随N以保守的N^{-1/2}阶缩小；没有因此证明当前样本的平均CE或尾部非增。

上述界针对精确极小点。平滑目标若只有梯度残差r，额外参数误差至多r/μ；原非光滑目标须用ζ+r²/(2μ)及相应强凸距离界，不能只用平滑r冒充原目标精确解。所有实际F64量仍是数值诊断，未自动成为区间证明。

## 8. 实现合同与完整成本

本文的概率公式以精确归一化的固定父分布为数学对象。若实现保存的F64 teacher向量q仅近似满足Σq=1，实际保存的Σq log(q/p)导数为(Σq)p−q，不能把p−q无条件叫作其严格导数。中心化不解决该舍入差；实现检查须按既有数值合同披露，或在新冻结实现中明确统一目标／梯度口径。

推荐从已经冻结的raw feature数组直接构造新特征。若旧φ=(1,u)/√2，令cφ为训练任务加权的context列均值，则

\[
c_\phi=m/\sqrt2,\qquad
\phi_{c,0}=\phi_{0},\qquad
\phi_{c,\mathrm{context}}=
(\phi_{\mathrm{raw,context}}-c_\phi)/2.
\tag{18}
\]

这样每个split采用同一条算术路径，避免不必要的√2往返。r=8时中心只需8个F64数、64字节；64条训练行产生64×8个加权加数，每个后续feature行需8次减法及8次乘法。若raw features已完整缓存，计算中心不新增backbone或head观测；统计、序列化、SHA、独立复核、文件读取等仍计成本。full参数仍是V×9、bias是V×1，完整词表的拟合、保护KL、评估和部署成本不能省略。

可预注册的检查为：

1. 只用训练任务按预定任务权重计算并冻结m／cφ，保存源数组SHA、权重、维度及中心SHA。不得读取protection／development／test来估计中心。
2. 原u先按旧规则clip到单位球，然后减m并除2。不得再clip或逐行重新归一化w；那会破坏E_train w=0。
3. bias首列保持1/√2；F64有限值、形状、R≤1及加权均值接近0使用冻结容差检查，有限精度不声称严格零。
4. 所有split与部署使用同一中心；目标中μB只加入一次；父teacher固定；不对m反向求导。
5. 系数文件绑定feature schema及center SHA。旧[b,W]不能不经变换直接套新φ。要保持旧函数，必须用[a,V_c]=[b+Wm,2W]，或继续使用旧feature路径；候选别名也必须比较feature定义。
6. 可预先登记“恒定u完全退化为bias”及“u∈{0,1}不能误报0.8常数函数折扣”两个反例检查。本文未执行这些或任何新科学计算。

新旧参数化的惩罚不同，因此求解时间或迭代次数差异不能作为同一目标的优化器加速证据。此方案也没有证明未见任务CE、NDU、尾部风险或分布漂移下的性能非增。

## 9. 来源与本稿范围

本文是已有有限维凸优化和岭正则代数在当前参数化中的展开，不声称新的泛化理论或首次中心化。完成平方、投影、强凸残差与稳定性证明可参见Boyd与Vandenberghe的官方凸优化讲义及本研究分支已经保存的证明：

- [Convex Optimization，作者官方讲义](https://web.stanford.edu/~boyd/cvxbook/bv_cvxslides.pdf)：二次型、强凸、KKT与二阶条件背景。
- [SHARED_SOFTMAX_STABILITY_ZH.md](SHARED_SOFTMAX_STABILITY_ZH.md)：固定共享特征的CE／保护KL、强凸残差与条件稳定性。
- [SMOOTHED_TASK_TAIL_SOLVER_ZH.md](SMOOTHED_TASK_TAIL_SOLVER_ZH.md)：capped-simplex平滑、偏差和原目标gap；式(12)沿用其合同。
- 原实际目标：研究分支commit `ae7387d5e6c811cf54493c712963b6f3dcb35213` 的同目录 `objective.py`，Git blob `4ffb7f88b374d1ecd04c7f5db9597501aa08b0b8`；原φ规则以及后续A／B冻结记录由实验报告保存。

式(2)–(7)澄清比较的代数限制，式(8)–(18)给下一方案的固定数学合同。本稿不重新解释已经失败的B验证，不从其结果选择中心、缩放、μ、k、η或停止预算；任何后续实验仍须独立冻结来源、候选、成本和验证时序。
