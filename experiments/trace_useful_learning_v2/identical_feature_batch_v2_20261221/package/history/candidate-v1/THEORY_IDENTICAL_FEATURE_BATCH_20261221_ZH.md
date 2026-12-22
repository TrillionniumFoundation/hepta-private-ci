# 同特征批量的精确 rank-one 更新

## 1. 具体问题与边界

原 online 资格的四个 Cell，各有预先固定的八条 t0 行：索引0、80、160、240、320、400、480、560。原事件已逐字核对这些行的23维feature相同，并用索引640的保留行验证其方向仍在base中。目标y不要求相同。本候选只利用这个实际结构；不推广到任意低秩压缩，也不改变23维P15 profile。

原V1内核 source/online_schur_v1.py 为29,931 B，SHA256 24d0eda907ff0b02ffcbaa4f8dc6575a583077c30d3ea2e7b931a07620025164，保持原字。新函数 append_identical_feature_batch_v2 在独立文件中复用其不可变 OnlineSchur、Moment、Reduced 与 Meter。它不是安装、授权、来源撤回或链奖励接口。

所有公式在一个固定V1 Frame中计算：x_j=2^{d_j}x_j^{physical}，Y=2^{d_y}y^{physical}，w_j=2^{d_y-d_j}\theta_j。数据目标及原固定anchor正则都已按同一尺度绑定。新增批次沿用旧 state.problem 和 state.frame，不增加或重置prior。

相同特征的实现条件是原 finite binary64 行前184字节相同，明确不近似分组，也不合并符号不同的零。这是实数相等的保守充分条件。原目标最后8字节、weight和key逐成员保留；key不进入模型特征。

## 2. 不可丢掉的常数

设同一特征向量为x，各原行有非负精确权重\omega_i及目标Y_i。定义

$$
W=\sum_i \omega_i,\qquad m=\sum_i \omega_iY_i,\qquad q=\sum_i \omega_iY_i^2.
$$

对任意系数w，批次数据损失严格等于

$$
\sum_i \omega_i(x^Tw-Y_i)^2
=W(x^Tw)^2-2m x^Tw+q.
$$

若W>0，还可写成

$$
W(x^Tw-m/W)^2+(q-m^2/W).
$$

后项是原目标冲突的组内常数，由非负权重得Wq-m²>=0。它不影响同一模型类的最优系数，却改变完整损失、比较与后续删除语义，必须保存。新实现不生成均值Observation，不把m/W转成float，也不把q换成m²/W；公式中的均值仅用于证明。

若W=0，非负性推出所有权重为零，m=q=0。数值矩与Reduced保持原值，但每个原成员仍被加入保留集合。零权不是“未见过该成员”，以后仍必须按完整成员身份处理。

## 3. 与旧状态的精确连接

将旧完整矩按21个FREE与两个GAIN分块：

$$
K=\begin{pmatrix}A&B\\B^T&D\end{pmatrix},\quad
q_{old}=\binom{b}{h}.
$$

旧损失为w^TKw-2q_old^Tw+c0。旧状态已验证A正定，并存有

$$
P=A^{-1},\quad v=Pb,\quad R=PB,\quad
S=D-B^TR,\quad t=h-B^Tv,\quad C=c0-b^Tv.
$$

将同一x分为(f,g)，则本批数据矩增量恰为

$$
\Delta K=Wxx^T,\qquad \Delta q_{old}=mx,\qquad\Delta c0=q.
$$

这里的q是本批目标平方和，与向量q_old不同。该增量同时加到data和total；total原本已有的固定prior只保留一次。无需先求每个worker的S/t/C，更不允许盲加这些约化量。

令

$$
u=Pf,\quad d=f^TPf,\quad l=f^Tv,\quad z=g-R^Tf,\quad a=1+Wd.
$$

因为W>=0且P正定，a>=1。Sherman–Morrison直接给出

$$
P'=P-\frac{W}{a}uu^T.
$$

再把b'=b+mf、B'=B+Wfg^T代入，可得

$$
v'=v+u\frac{m-Wl}{a},\qquad R'=R+\frac{W}{a}uz^T.
$$

这些恒等式没有引入任何新目标或参数选择。

## 4. S、t、C 的完整证明

令gain系数为gamma，旧非gain条件最优值是beta0=v-R gamma。完成平方后，旧目标等于

$$
(\beta-\beta0)^TA(\beta-\beta0)+\gamma^TS\gamma-2t^T\gamma+C.
$$

在beta0处，新行预测是l+z^T gamma。对beta消元后，W>0时新增约化损失为

$$
q-\frac{m^2}{W}
+\frac{W}{a}\left(l+z^T\gamma-\frac{m}{W}\right)^2.
$$

展开gain的二次项与线性项，得到

$$
S'=S+\frac{W}{a}zz^T,\qquad
t'=t+z\frac{m-Wl}{a}.
$$

常数为

$$
C'=C+q-\frac{m^2}{W}
+\frac{W}{a}\left(l-\frac{m}{W}\right)^2.
$$

将a=1+Wd代入并消去1/W，得到实现采用的形式：

$$
C'=C+q+\frac{Wl^2-2ml-m^2d}{a}.
$$

独立代入C'=c0+q-(b+mf)^TP'(b+mf)也得到同式。这样保留组内冲突，又不需要形成m/W。对于W=0，用m=q=0可直接得到P/v/R/S/t/C不变；实现单独走零权分支。

S增加半正定矩阵，故旧严格正定的S仍严格正定。C的增量在W>0时是两个非负量之和；实际代码仍调用原_check_reduced做精确形状、对称、Schur正定、常数非负及位数限检查。这些检查不替代真实owner授权。

## 5. 与V1的关系及成员语义

新函数不调用V1的rank8 Woodbury，不构造任何8维系统、逆矩阵或新prior。它构造精确delta moments并执行上述一次rank-one变化，最后返回同类型V1 OnlineSchur。只要原状态合法、原行完全相同且无重复key，结果的data、total、P、v、R、S、t、C都应与原逐行、原Woodbury以及完整矩重建一致。

所有原Observation（含相异Y和零权重）按原_members规则保留。后续V1.remove仍能撤去一条确切原成员与原weight；不存在只剩一个均值伪成员的问题。上述numeric成员本身仍不是生产来源授权，不能据此绕过真实闭包/撤回检查。

接口只接受已经物化的tuple，长度1..32；与旧成员合并前检查总数<=4096。它在任何tuple()之前限制新输入，不接受不可信无限iterable。原V1不变。相同key、非相同原feature、类型/大小错误在数值更新前拒绝；算术超预算时仅Meter保留尝试前缀，原不可变state不被修改。

## 6. 静态算术计数与应测量的成本

以下是当前新源码调用V1 Meter原语的逐循环计数，不是实测时间。b为非空批次长度。

| 部分 | 正权总和时的算术attempts |
|---|---:|
| 一次23维缩放及b个目标/W/m/q累加 | 23+7b |
| Wq-m²精确非负检查，复用m² | 3 |
| delta moments（先形成W*x，三角矩阵镜像） | 322 |
| P/v/R/S/t/C一次变化及原_check_reduced | 2,577 |
| data与total各加同一delta | 1,106 |
| 合计 | 4,031+7b |

因此八行正总权重的静态预期是4,087 attempts；零总权重分支为23+7b，即八行79 attempts，无矩阵或Reduced更新。这些计数须在唯一资格中从真实Meter逐项验证；不符合便报告失败，不事后修改预期。typed比较、哈希、结构遍历、Fraction构造/检查和记录也有真实CPU成本，但不是上述加减乘除计数。Meter过限仍会记一次尚未执行的attempt，沿用V1口径。

原保存事件的8行Woodbury是33,164 attempts和约.418–.434秒CPU；cached-moment full factor含P所需24RHS，是27,574 attempts。这些是历史测量，不是本V2的实测。新资格将对同base、同八行、同目标比较新函数/原Woodbury/八次single/原moments分解，分别计构造、更新、验证与四面选择成本，不把初始化总时间当每步开销，也不据一次四Cell对照声称稳定速度比或相对BP优势。

## 7. 当前状态

本文件是标准加权最小二乘、完成平方及rank-one逆更新在固定Hepta numeric合同下的推导，不宣称原创新定理。当前只有源候选与待审资格计划；没有本V2数值执行、模型forward、BP、部署或新的任务CE结果。四面选择本身不变；即使之后证明全部系数字节不变，也只说明原已评价候选仍是同一模型，并不新增泛化证据。
