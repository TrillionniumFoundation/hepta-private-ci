# 当前平方根 NDU 的有限概率鲁棒对偶、合法域与控制接口

## 0. 已有结果、本次增量与对象

本稿不修改任何冻结数学或实际。已有保存原文 09_previous_joint_gradient_THEORY.original.md 的 §2(5) 和 10_previous_training_adjoint_THEORY.original.md 的 §2 已定义概率约束 \(G^+\)，并证明 \(D_vG^+=q^*\)、law 切向导数及跨 rank 伴随。当前 ndu_joint_encoder_actor_gradient_v1 已给十六原子联合律、共享参数链和 fixed-\(\mu\) 边界；output_portfolio_control_semantics_v1 已区分随机路由与同时 exposure。本稿不把这些结论称为新发现。

这里完整证明未截断 \(G\) 的带符号球对偶，再精确区分三件事：整个球是否包含负权重；一个给定值的最优权重是否非负；同一值盒上的全部最优权重是否非负。新增可检查的几何 gap、概率候选的全局上下界、动态矩形性及内外层接口。原始前序目录在当前工作区部分缺失；本次引用的是完整保存的 provenance 原文，不声称重新读取了已缺失目录。

固定有限 \(n\)、\(p_i>0\)、\(\sum_i p_i=1\)、\(h>0\)、\(\beta\ge0\)。令

\[
 m=p^\top v,\quad c_i=v_i-m,\quad
 \sigma^2=\sum_i p_i c_i^2,\quad S=\sqrt{1+\sigma^2/h},
 \qquad G_p(v)=m-h\beta(S-1).                         \tag{1}
\]

值盒为 \(K=[L,U]\)，宽 \(D=U-L\ge0\)。有限维实数公式与机器浮点程序、hard codec、未知 world law 分开。以下“鲁棒”指既定风险偏好的精确变分表示，不表示数据已证明真实世界 law 落入某个统计置信集。

## 1. 两种球与显式惩罚

在质量为一的仿射超平面上定义

\[
 d_p(q)=\chi^2(q\Vert p)=\sum_i\frac{(q_i-p_i)^2}{p_i}
                    =\sum_i\frac{q_i^2}{p_i}-1,\qquad R^2=\beta^2h.
\]

第一式对任意带符号 \(q\) 有意义；第二式只在 \(\sum q=1\) 下等价。记

\[
 {\cal A}_p=\{q\in\mathbb R^n:\ \mathbf1^\top q=1,\ d_p(q)\le R^2\},
 \qquad {\cal P}_p={\cal A}_p\cap\Delta_n.              \tag{2}
\]

\({\cal A}_p\) 是带符号的仿射球；\({\cal P}_p\) 才是概率球。不能在记号中省去 \(q_i\ge0\) 后仍称所有元素为概率。

当 \(\beta>0\)，定义连续惩罚

\[
 \Psi_{p,h,\beta}(q)=h\beta-h\sqrt{\beta^2-d_p(q)/h}
 =h\beta\left(1-\sqrt{1-\frac{d_p(q)}{\beta^2h}}\right).
                                                               \tag{3}
\]

它在球内非负，且仅在 \(q=p\) 为零；球面上的值为 \(h\beta\)，不是无穷。球外取 \(+\infty\)。当 \(\beta=0\)，单独定义可行集只有 \(q=p\)，其惩罚为零，不计算式(3)的 \(0/0\)。

在散度的开区间上，

\[
 \frac{d\Psi}{dd}=\frac1{2\tau},\qquad
 \frac{d^2\Psi}{dd^2}=\frac1{4h\tau^3},\qquad
 \tau=\sqrt{\beta^2-d/h}>0.                           \tag{4}
\]

因此它是严格凸、递增的散度惩罚；球约束与惩罚都不可遗漏。球外 \(+\infty\) 是有限域限制，球面导数发散不意味着球面函数值发散。

## 2. 未截断算子的精确对偶及 gap 恒等式

**定理1。** 对全部有限 \(v\)，

\[
 \boxed{G_p(v)=\min_{q\in{\cal A}_p}
               \bigl[q^\top v+\Psi_{p,h,\beta}(q)\bigr].}        \tag{5}
\]

若 \(\beta>0\)，唯一最小点为

\[
 q_i^*=p_i\left(1-\frac{\beta(v_i-m)}S\right),\quad
 t_*=\frac\beta S,\quad
 d_p(q^*)=t_*^2\sigma^2<\beta^2h,\quad
 \tau_*=\sqrt{\beta^2-d_p(q^*)/h}=t_*.                \tag{6}
\]

这里“唯一”不要求 \(v\) 非常数；常数时唯一最小点仍为 \(p\)。\(n=1\) 同样退化为 \(q=p=1\)。

**证明。** 对任意 \(q\in{\cal A}_p\)，置 \(r_i=q_i/p_i-1\)、\(a_i=r_i/\sqrt h\)。则 \(E_pa=0\)、\(\|a\|_p^2=d/h\)，向量
\((a,\tau)\) 的范数恰为 \(\beta\)。另一方面
\((c/\sqrt h,-1)\) 的范数为 \(S\)。目标等于

\[
 m+h\beta+h\langle(a,\tau),(c/\sqrt h,-1)\rangle
 \ge m+h\beta-h\beta S.                              \tag{7}
\]

加权内积的 Cauchy–Schwarz 等号要求
\((a,\tau)=-(\beta/S)(c/\sqrt h,-1)\)，其末坐标为正，且均值约束满足，恰得式(6)。这也证明存在和唯一性，不需交换无限极限。严格球内性由 \(d/(\beta^2h)=\sigma^2/(h+\sigma^2)<1\)。\(\beta=0\) 直接计算。证毕。

**精确 gap。** 任意带符号球内候选 \(q\)，包括球面点，满足

\[
 \boxed{q^\top v+\Psi(q)-G_p(v)
 =\frac S{2\beta}\left[
       \sum_i\frac{(q_i-q_i^*)^2}{p_i}
           +h(\tau-\tau_*)^2\right]\quad(\beta>0).}    \tag{8}
\]

证明由式(7)中两个长度均为 \(\beta\) 的向量与最小方向的平方距离展开。尤其 gap 至少为
\(\sum_i(q_i-q_i^*)^2/(2\beta p_i)\)。该恒等式不依赖 \(q\ge0\)，因此也是独立检查器应核的精确几何关系。

式(5)是仿射函数族的下确界，所以 \(G\) 对 \(v\) 全域凹、现金可加。**凹性不蕴含全域保序**：若式(6)有负坐标，增加那个 child value 会降低 \(G\)。

**不能遗漏惩罚。** 取 \(p=(1/2,1/2),v=(0,2),h=1,\beta=1/2\)。
无惩罚的概率球线性最小值是 \(1/2\)，在 \(q=(3/4,1/4)\) 取得；该点散度为 \(1/4=\beta^2h\)。
但原值为 \(G=3/2-\sqrt2/2>1/2\)。风险偏好的半径和式(3)必须同时保持。

## 3. 概率对偶何时等于当前 \(G\)

定义前序已有的概率约束算子

\[
 G^+_p(v)=\min_{q\in{\cal P}_p}
              [q^\top v+\Psi(q)].                    \tag{9}
\]

总有 \(G^+\ge G\)，且
\(\min v\le G^+\le p^\top v\le\max v\)。它全域保序、现金可加、对 \(v\) 的 sup 范数为 1-Lipschitz。证明每个 \(q\) 是概率、惩罚非负；取 \(q=p\) 给上界；同一可行集上的仿射函数逐项比较。它同时对 \(v\) 凹。

由定理1的唯一性，

\[
 \boxed{G^+_p(v)=G_p(v)\quad\Longleftrightarrow\quad q^*(v)\ge0.} \tag{10}
\]

反向若 \(q^*\notin\Delta_n\)，概率可行集非空紧、目标连续，取得的最小点不同于唯一仿射球最小点，故严格 \(G^+>G\)。绝不能剪掉负 \(q_i\)、重归一化后仍声称保持原 \(G\)。

### 3.1 整个仿射球合法的精确条件

对 \(0<p_i<1\)，

\[
 \min_{q\in{\cal A}_p}q_i
      =p_i-\beta\sqrt{h\,p_i(1-p_i)}.
\]

**证明。** 令 \(x=q-p\)、\(\sum x=0\)。固定 \(x_i\) 时，其他坐标的最小
\(\sum_{j\ne i}x_j^2/p_j\) 为 \(x_i^2/(1-p_i)\)，在
\(x_j=-p_jx_i/(1-p_i)\) 取得。因此 \(d\ge x_i^2/[p_i(1-p_i)]\)，且两符号端点都可取。于是

\[
 \boxed{{\cal A}_p\subseteq\Delta_n
 \quad\Longleftrightarrow\quad
 \beta^2h\le\min_{i:p_i<1}\frac{p_i}{1-p_i}.}         \tag{11}
\]

\(n=1\) 无此限制。式(11)也等价于 \(G\) 在全部有限 \(v\) 上保序：充分性由对偶；必要性取 \(v_i=M\)、其余零并令有限 \(M\) 足够大，式(6)出现负坐标。

### 3.2 同一值盒内最优点合法的更弱精确条件

固定 \(i\)，记 \(r=p_i\in(0,1)\)、其余条件均值 \(m_{-i}\)。当 \(c_i=v_i-m>0\) 时，
\(c_i=(1-r)(v_i-m_{-i})\le(1-r)D\)，且条件方差分解给

\[
 \sigma^2=\frac r{1-r}c_i^2+(1-r)\operatorname{Var}_{-i}(v)
          \ge\frac r{1-r}c_i^2.
\]

函数 \(x/\sqrt{1+[r/(1-r)]x^2/h}\) 在 \(x\ge0\) 严格递增。因此

\[
 \max_{v\in K^n}\frac{v_i-m}{\sqrt{1+\sigma^2/h}}
  =\frac{(1-r)D}{\sqrt{1+r(1-r)D^2/h}},              \tag{12}
\]

在 \(v_i=U\)、其他坐标全为 \(L\) 取得。负 \(c_i\) 不会造成负权重。于是

\[
 \boxed{\forall v\in K^n:\ q^*(v)\ge0
 \ \Longleftrightarrow\
 \forall i:\quad
 \beta^2(1-p_i)^2D^2\le1+\frac{p_i(1-p_i)D^2}{h}.}   \tag{13}
\]

这是有限值盒的精确条件，不等同于整球条件(11)。严格不等式给统一正裕量；等号可以在有限端点出现 \(q_i^*=0\)，仍有 \(G=G^+\)，但不能声称严格支持。

常用、与 \(p,h\) 无关的充分条件是 \(\beta D\le1\)。在正 \(p\) 且有限 \(n\) 下，它实际上使每个 \(q_i^*>0\)；粗界
\(q_i^*/p_i\ge1-\beta D\) 在等号处只给零，需要用式(12)才得到严格性。
当前 \(K=[-1/16,1]\)：
flow 的 \(\beta=1/2\) 给 \(q_i/p_i\ge15/32\)，initial 的 \(\beta_0=1/4\) 给 \(\ge47/64\)。这些是前序已用界。

**整球与最优点不同的精确例。**
\(p=(1/1000,999/1000)\)、\(h=1/4,\beta=1/2\)。
带符号 \(q=(-1/1000,1001/1000)\) 满足 \(d_p(q)=4/999<1/16\)，故在球内但不是概率。另一方面当前 \(K=[-1/16,1]\) 满足 \(\beta D=17/32<1\)，其每个最优 \(q^*(v)\) 都严格为正。合法性来自最优点和值盒，不来自“球里的所有 q 都合法”。

**越盒反例。**
\(p=(3/4,1/4),h=\beta=1,v=(0,4)\) 给
\(m=1,\sigma^2=3,S=2,q^*=(9/8,-1/8),G=0\)。
概率问题的最小点为 \((1,0)\)，值
\(G^+=1-\sqrt{2/3}>0\)。第4节的 KKT 可直接核此点。将 \(G^+\) 的保序和下界套回该 \(G\) 会错。

## 4. 不搜索任意概率网格的内层求解与验收

### 4.1 概率问题的 KKT 与球面排除

\(\beta>0\) 时，概率最小点不在散度球面。若 \(d(q)=\beta^2h\)，沿
\(q_\varepsilon=(1-\varepsilon)q+\varepsilon p\)，线性值只变 \(O(\varepsilon)\)，
\(d(q_\varepsilon)=(1-\varepsilon)^2d(q)\)，而惩罚减少
\(h\beta\sqrt{2\varepsilon-\varepsilon^2}\)，对充分小 \(\varepsilon\) 严格改进，矛盾。

球内目标严格凸：沿非零切向 \(z\)，其 Hessian 二次型为

\[
 \sum_i\frac{z_i^2}{p_i\tau}
 +\frac1{h\tau^3}
   \left(\sum_i(q_i/p_i-1)z_i\right)^2>0.            \tag{14}
\]

故概率最小点唯一。令
\(e_i=v_i+(q_i/p_i-1)/\tau\)。KKT 为存在 \(a\)，
\(e_i=a\) 在 \(q_i>0\) 上，且 \(e_i\ge a\) 在零坐标上。等价

\[
 q_i=p_i[1-\tau(v_i-a)]_+,\quad
 \sum_iq_i=1,\quad \tau^2+d_p(q)/h=\beta^2.          \tag{15}
\]

这里方括号阈值与前序的截断值/KKT 是同一算子；不是对原 \(q^*(v)\) 简单剪裁再归一化。当前合法值盒直接用式(6)，无需重复 active-set 搜索。越盒时选择概率问题就是启用明示 \(G^+\) 后继，不能静默改变原 \(G\)。

### 4.2 任意可行有理候选的全局上下界

取 \(\hat q\in\Delta_n\)、\(d_p(\hat q)<\beta^2h\)，令
\(\hat J=\hat q^\top v+\Psi(\hat q)\)、\(\hat e_i=v_i+(\hat q_i/p_i-1)/\hat\tau\)。
严格凸性给所有概率可行 \(q\)
\(J(q)\ge\hat J+\hat e^\top(q-\hat q)\)。因此

\[
 \boxed{\hat J-\varepsilon_{\rm KKT}\le G^+\le\hat J,\qquad
 \varepsilon_{\rm KKT}=\hat q^\top\hat e-\min_i\hat e_i\ge0.}     \tag{16}
\]

该界没有把未求出的最优 q 当作输入；忽略球约束求线性最小值只会使下界更保守。取 \(\hat q=p\) 总能得到 \([\min v,m]\)；不是无依据的“solver 必然收敛”。

有向区间 \(\hat J\in[J_-,J_+]\)、\(\hat e_i\in[e_i^-,e_i^+]\) 时，令
\(E=\sum_i\hat q_i e_i^+-\min_i e_i^-\ge0\)，得到
\([J_- -E,J_+]\)，再与 \([\min v,m]\) 取非空交集。若式(13)或更直接的 q 正性证明已成立，可再与式(1)的有效区间相交；不适用时禁止相交原 \(G\) 的界。

在合法盒内，精确根 \(t_*=\beta/S\) 满足
\(t_*^2(h+\sigma^2)=\beta^2h\)。取已证明的有理 \(0\le t_-\le t_*\)，
\(\hat q_i=p_i(1-t_-c_i)\) 是 \(p\) 与 \(q^*\) 的凸组合，故可行，且散度严格小于球半径。这样一次平方根括界即可产生真实可行候选；保存读取器只需核正端点平方、完整归一化/散度、式(16)，不必调用 producer 的求根器。

停止条件是整个报告上下界宽度不超过预定 \(\epsilon\)。耗尽固定 refinement 次数而未达到须保留 BUDGET_HOLD，不能把点值接近或两区间相交当作宽度已通过。尤其 \(\hat J\) 是内层最小值的**上界**；没有减去残差或其他下界证明时，不得拿它作控制策略的保守收益下界。

## 5. 概率变化、cash 检验与 q/g 分工

在 \(\sum_i\dot p_i=0\) 的切向上，对式(1)直接微分：

\[
 \dot G=\sum_iq_i^*\dot v_i+\sum_i g_i\dot p_i,\qquad
 g_i=v_i-\frac{\beta(v_i-m)^2}{2S}.                  \tag{17}
\]

当 \(\beta>0\) 且 q 合法时也可由概率对偶求导，但球与惩罚都随 p 变化。最优点严格位于球内，正 p 邻域可对目标作包络微分：

\[
 D_pG^+[\dot p]=-\sum_i\frac{(q_i^*)^2}{2p_i^2\tau_*}\dot p_i.
                                                               \tag{18}
\]

当 \(\beta=0\) 时单独用 \(q=p,g=v\)。在 \(\beta>0\) 的未截断合法盒，式(18)的系数等于
\(g_i-m-1/(2t_*)\)，只差共同常数，所以与式(17)相同。不能冻结“鲁棒 q”后只写 \(q^\top \dot v\)，那会遗漏 nominal law 的整个导数。式(18)也适用于正 p、最优 q 有零坐标的概率问题；式(17)的未截断 g 只在 \(G=G^+\) 的域可原样接入，通用 G+ 需要前序的截断 g 或式(18)。

raw weights \(w_i>0,Z=\sum w_i,p_i=w_i/Z\)：
\(\partial G/\partial w_i=(g_i-\bar g)/Z\)；
softmax \(p_i=\exp(z_i/T)/\sum_j\exp(z_j/T)\)、固定 \(T>0\)：
\(\partial G/\partial z_i=p_i(g_i-\bar g)/T\)，其中 \(\bar g=\sum p_i g_i\)。
对当前真实十六原子多项式 law，应先把 g 通过真实 \(D_up\) 接四个 marginal，不能伪装成十六个自由 logits。

cash 平移 \(v\mapsto v+c\mathbf1\) 保持 q 不变、使 g 加同一 c，而
\(\sum q=1,\sum\dot p=0\)。因此总常数方向导数为1，softmax种子不变。这是完整链的必要检查。

**q 代替 g 会反号。** 取 \(p=(1/2,1/2),v=(0,2),h=1,\beta=1/2\)。
此时 \(S=\sqrt2\)、\(g_2-g_1=2\)，而
\(q_2-q_1=-1/(2\sqrt2)\)。
沿 \(\dot p=(-1,1)\)，真导数为2，错误 \(q\cdot\dot p<0\)。
第二logit的真导数为 \(1/2\)，错误式为 \(-1/(8\sqrt2)\)。
该例的全部仿射球甚至都合法，不能把错误归咎于概率支持切换。

若 h 或 β 也是动作参数，另加
\(\partial_hG=-\beta(S-1)^2/(2S)\) 与
\(\partial_\beta G=-h(S-1)\)，再处理折扣、费用和物理步长的真实依赖。本轮实际 h、β 固定；优化风险偏好后得到更大数值不自动是旧目标的改进。

## 6. 动态 Bellman 的内层最小与外层控制

### 6.1 有限图的确切递归

固定 W、输入、完整状态、所有 nominal law、可行动作及真实硬收益。状态必须包含 latent、physical400/cache、完整 raw/output、已提交前缀、剩余 cash、flow/fuel、entry 标记和时钟。每条边下降有限秩；共享子节点只能在其全部未来状态语义相同的条件下合并。

实际费用位置沿原 DS：

\[
 F_n^\pi=
 \begin{cases}
 H_n-\mathrm{emit}_n-c_n,&\mathrm{Stop},\\
 \gamma_n\{G_{p_n}(F_{\mathrm{child}}^\pi)-f_n\}-e_n-c_n,
      &\mathrm{Flow},\\
 F^\pi_{R(n)}-r_n-c_n,&\mathrm{Reset}.
 \end{cases}                                                   \tag{19}
\]

当前 \(\gamma=4/5,h=1/4,\beta=1/2\)；flow 的真实 f 为 refine+4P，entry/controller 在折扣外，reset 不折扣，root prefix 另扣一次。以实际词提升的费用为准，不能据名义十进制重建。现金预算记账与式(19)的效用扣费是两个接口，不可把已扣现金再次从效用减去。

只要递归 child 全在已证明的合法盒，每个 flow 可精确改写为

\[
 \min_{q_n\in{\cal P}_{p_n}}
 \{-\gamma_nf_n-e_n-c_n+
       \gamma_n q_n^\top F^\pi_{\mathrm{child}}
       +\gamma_n\Psi_{p_n}(q_n)\}.                   \tag{20}
\]

**定理2（有限矩形风险表示）。** 若风险扭曲 q 可在每个实际可见节点、给定该动作后独立选择，式(19)等于对这一非预见 q 策略类的最小折扣期望：每个 flow 收取一次式(20)的风险惩罚和真实费用，reset 边折扣为1，所有终端值不变。

**证明。** 终端显然。给定一个 flow 的 q，child 的未来 q 控制可分别最小化；因 q 非负，逐 child 最小值可代入，有限个 child 的最小点都取得，可拼接为一份非预见规则。共享同一完整状态时使用相同最优后续规则也可取得。reset 只转向其真实 lower-rank child。按秩归纳完成。证毕。

q 是用于评价和伴随的风险扭曲，不是 forward 应该采样的 nominal p。把实际输出按 q 重新采样会改变 nominal 转移，不能以式(20)为授权。若额外要求同一 q 参数在多个节点共享，或施加跨节点总散度预算，上述逐节点矩形性被改变，原 Bellman 不再自动等于该新的受限对抗问题。

控制最优值是在允许动作上作 max，内层在条件概率上作 min。没有共同可行域及凹凸假设时，禁止交换 max 与 min，尤其 p 随 action/encoder 改变时，球本身也改变。
此处可直接取得的 max 限于当前有限注册动作；连续动作需另加非空紧致动作集及目标、概率、状态和费用的相应连续性。一般可测状态空间还需可测选择条件，不能从这个有限图证明中省略。

### 6.2 全局有限控制界、共享 actor 和实际停止

每个节点/动作先以第4节得到有效内层区间，再按真实折扣/费用形成动作区间。控制上界为所有合法动作上界的 max；部署下界必须用一份合法策略和该策略自己的 children 重新递归，不能把 child 的 optimal 上界代入 own-policy。

若每个 flow 内层精度为 \(\epsilon_n\)，相应 continuation 误差至多 \(E_{\rm child}\)，则该 flow 的误差至多
\(\gamma_n(\epsilon_n+\max_iE_i)\)；reset 传播 \(E_R\)，Stop 传播真实叶误差。按完整图递推可得根 gap。有限树叶是已知 exact 常数时不需要额外末端截断；若叶来自预测，预测误差必须加入，不能填零。

一份矩形表策略不一定能由共享 actor 实现。未证明 actor 可实现时，完整动作 Bellman 上界仍是上界，但下界仅能来自真实 actor 的完整前向 choices 与 own-policy。可行 actor 的根 lower 与所有动作根 upper 之差是有效 conditional optimality gap；没有可行 actor 原件时其部署 lower 必须留空。

inner/outer 两种停止条件分列：inner KKT/值区间宽度；outer 完整控制 upper 减 feasible-policy lower。任何一项未达预算要求均保留 HOLD。单点动作梯度或某几个 trial 的胜出不证明连续 simplex 或 W 全局最优。

## 7. encoder、实际份额和共享参数的最小可接接口

外部请求 \(\mu\) 固定。当前 DS 注册的是静态请求风险
\(U_{\rm DS}=G_{h_0,\beta_0,\mu}(V_0,V_1)\)，其中 \(h_0=1/2,\beta_0=1/4,\mu=(1/2,1/2)\)，不是外层均值。其 row 种子为 \(q^0\)，没有 \(g^0d\mu\)。若另注册 \(E_\mu[V_x]\)，row 种子才是 \(\mu\)。同一个输入的随机 encoder law \(\kappa_\theta(z\mid x)\) 可放入请求内部 risk；跨请求改 \(\mu\) 不是该操作。

确定性 encoder \(z_0=E_W(x)\) 必须经真实初始状态/投影接口。当前 shared projection W 不等于全部 foundation tower；冻结 hard quality 的 VJP 仍只给条件导数。hard codec 的跳跃、未保 live 的旧 tape、固定 mask/max 的切换都不因鲁棒对偶而变得可微。

当前 exposure actor 的实际增量路径是
\(d_{\rm held}=\sum_{m\in(T,A,I,V)}\alpha_m d_m\)，后接真实16 physics ticks、重 compose 和后续 law。当前 flow law 在选份额前从 current state 求出，因此本行 p 对本行 alpha 无直接项；alpha 通过后继 state 改变后续 p 和 child 值。末 flow 后只剩冻结 hard Stop 时，这条条件 alpha 导数确实为零，不能强行制造非零种子。217ade 的 root exposure 后继只是开放了可能的后续路径，尚需真实路径资格。

可执行的最小层次：

1. forward 保存同一 owner/input/source 的所有 p、child 值、费用、状态及 own-policy，精确核 p>0、和1和值盒。内层闭式 q/g 或有向 KKT 包络只消费这些字段。
2. 反向将 flow 的 \(\bar F\gamma q_i\) 交 child、\(\bar F\gamma g_i\) 交真实 law Jacobian；reset 交真实 origin/carry 两链，同一共享节点/参数入边累加。
3. held drive 给份额余切 \(\bar\alpha_m=\langle\bar d_{\rm held},d_m\rangle\)，给各 drive 余切 \(\alpha_m\bar d_{\rm held}\)；需实际 portfolio，不得硬编码 quarter。law 的 T/A/I/V 与 codec T/I/A/V 置换也需完整保存。
4. 得到一个可行候选后，保持相同 \(\mu\)、风险参数、所有真实费率和输入，重新评估同一真实 hard 目标。只在 candidate own lower 大于 baseline own upper 时报告部署改善；原 ordinary J 严格门若仍属于合同，也必须真实通过。

若 p 固定、各 child 值对 alpha 凹且费用凸，G+ 的凹性与保序给条件 alpha 目标凹，可用 simplex KKT 或 Frank–Wolfe gap。实际神经/物理复合不自动满足这些条件；若 p 也随 alpha 变，G 对 law 的混合通常凸，更不能把该层误写成统一凹问题。已有 Merton 条件要求真实 simultaneous exposure/covariance，不能用随机选 kernel 的标签混合代替。

具体地，固定 flow 分支的可微凹目标 \(H(\alpha)\)、\(\alpha\in\Delta_4\) 满足
\[
 0\le H^*-H(\alpha)\le
       \max_m\partial_mH(\alpha)-\alpha^\top\nabla H(\alpha).
\]
证明是凹函数的全局切线界再在线性 simplex 上取最大。若每个真实梯度分量在已验证区间
\([z_m^-,z_m^+]\)，则右侧可安全换成
\(\max_m z_m^+-\sum_m\alpha_mz_m^-\)；若只有 \(\|\widehat z-\nabla H\|_\infty\le e\)，可用估计 gap 加 \(2e\)。这给有限预算下可检查的条件最优停止门，而不依赖梯度点值“看起来很小”。
凹性只针对明示固定分支/策略：max(Stop,Flow,Reset) 一般不保凹，例如 \(\max\{\alpha,1-\alpha\}\) 在 [0,1] 的中点低于两端平均。对没有凹性或全域区间界的真实共享 W/actor，只能生成可行候选并走第4步的同目标接受门，不能套用上述全局 gap。

## 8. 明确 h 缩放时的连续局部表示

这里只给局部生成元，不给当前固定程序的全局连续控制/PDE/BSDE 收敛。设控制一致地
\(m_h=v+hA+o(h)\)、\(\sigma_h^2=hQ+o(h)\)，\(Q\ge0\)，且 beta 固定，或 \(\beta_h\) 一致收敛到有界 \(\beta\)。若当前概率最优点合法，则

\[
 \frac{G_h-v}{h}\longrightarrow
 A-\beta(\sqrt{1+Q}-1).                             \tag{21}
\]

采用 \(\gamma_h=(1+\rho h)^{-1}\)、running reward \(h\ell\)，再得
\(A+\ell-\rho v-\beta(\sqrt{1+Q}-1)\)。
固定 \(\gamma=4/5\)、固定决定费、固定两 flow 及未经标定的16 ticks 不满足这组极限假设。若物理步长为 \(\delta\)、risk_h=\(c\delta\)，极限风险率改为
\(c\beta(\sqrt{1+Q/c}-1)\)，不能遗漏 c。

### 8.1 有限支持扩散近似

设 nominal p 固定严格正、有限原子，\(v_i^h=v+\sqrt h\,z_i+ha_i+o(h)\) 一致，\(E_pz=0\)。写
\(q_i=p_i(1+\sqrt h\,\eta_i)\)，则球为
\(E_p\eta=0,E_p\eta^2\le\beta^2\)；充分小 h 时整个球由式(11)落入概率单纯形。减均值后的内层风险率为

\[
 \min_{\substack{E_p\eta=0\\E_p\eta^2\le\beta^2}}
 \left[E_p(\eta z)+\beta-\sqrt{\beta^2-E_p\eta^2}\right]
 =-\beta(\sqrt{1+E_pz^2}-1),                         \tag{22}
\]

最小点 \(\eta_i^*=-\beta z_i/\sqrt{1+E_pz^2}\)。这正是有限球证明的 h 缩放，不需构造新的 world law。若 \(z_i=D\phi^\top\sigma\xi_i\)、有限 \(\xi\) 的协方差为 I，则 \(Q=\|\sigma^\top D\phi\|^2\)；同时 exposure 必须保留四模态交叉协方差。
若要对一族动作同时使用“充分小 h 时整个球合法”，还需统一正的 p_min（以及统一有界 beta）；单个动作的 p>0 不能替代这个全动作条件。值盒最优点合法的证明则可走第3.2节的另一条路线。
这里极限与有限最小化可交换有直接依据：固定正 p 和二次球使所有 \(\eta_i\) 一致有界；故
\(q^\top v^h-m_h=hE_p(\eta z)+o(h)\) 在整个可行球上一致，惩罚除以 h 后已经与 h 无关。对一致收敛的目标取最小值不会扩大 sup 误差。

### 8.2 稀有 jump 不同于扩散

设 stay 概率 \(1-h\Lambda\)、jump j 概率 \(h\lambda_j\)，固定有限 \(\Delta_j=v(R_j)-v\)。自然最优扭曲满足

\[
 q_j=h\lambda_j\left[1-\frac{\beta\Delta_j}
       {\sqrt{1+\sum_l\lambda_l\Delta_l^2}}\right]+o(h).
\]

局部均值为 \(\sum\lambda_j\Delta_j\)，方差率为 \(\sum\lambda_j\Delta_j^2\)；跳跃幅度不能用局部 Hessian 替代。一般概率鲁棒极限应保留 \(a_j\ge-1\)：

\[
 \min_{\substack{a_j\ge-1\\\sum\lambda_ja_j^2\le\beta^2}}
 \left[\sum_j\lambda_ja_j\Delta_j+
       \beta-\sqrt{\beta^2-\sum_j\lambda_ja_j^2}\right].         \tag{23}
\]

未截断最优 \(a_j=-\beta\Delta_j/\sqrt{1+\sum\lambda\Delta^2}\) 合法时才还原式(21)。同一 K、\(\beta D<1\) 给统一 \(a_j>-1\)；这与 jump comparison 的系数条件相关，但仍不是一般跳跃 BSDE comparison 的完整证明。不能只凭 driver Lipschitz 就宣称 comparison。

**式(23)的有限维极限证明。** 去掉零率原子，令所有保留 \(\lambda_j>0\)、\(h\Lambda<1\)，
\(q_j=h\lambda_j(1+a_j)\)、\(q_0=1-h\Lambda-h\sum_j\lambda_ja_j\)。精确有
\[
 \frac{d_p(q)}h=B_h(a)=\sum_j\lambda_ja_j^2+
       \frac{h(\sum_j\lambda_ja_j)^2}{1-h\Lambda}.
\]
球约束使 \(|a_j|\le\beta/\sqrt{\lambda_j}\)，故充分小 h 时 q0 的非负约束自动满足；
\(B_h\to B_0\) 在该有限紧盒上一致。可行集是
\(a_j\ge-1,B_h(a)\le\beta^2\)，包含于式(23)的极限集合。
任意极限可行 a 可由径向收缩 \(a^h=t_ha\) 逼近，其中
\(t_h=\min\{1,\beta/\sqrt{B_h(a)}\}\)，\(B_h(a)=0\) 时取1；
\(\beta>0\) 时 \(t_h\to1\)。径向收缩保留 \(a_j\ge-1\) 且使 \(B_h(a^h)\le\beta^2\)。
平方根在闭非负区间一致连续，故沿收敛可行列目标收敛。紧性给 liminf，径向逼近最优 a 给 limsup，证明最小值收敛到式(23)。\(\beta=0\) 只有 a=0，另行直接计算。这里的风险率不包含 nominal 均值率 \(\sum\lambda_j\Delta_j\)，完整生成元须将二者相加。

稀有 p 随 h 消失，不能沿用固定正 p 的整球合法结论：式(11)对 jump j 近似要求 \(\beta^2\le\lambda_j\)，通常不成立。当前值盒可保证最优点合法，不代表全部扭曲合法。固定幅度、固定正概率而 \(\sigma^2\not\to0\) 时，
\((G_h-m)/h=-\beta(\sqrt{1+\sigma^2/h}-1)\) 发散，不是有限扩散生成元。

## 9. 可证伪的有限验证与未闭合项

未来实验应同时保留：合法 K 内的相等、整球包含负点但最优点合法、q* 位于单纯形边界、越盒 G/G+ 严格不同、遗漏惩罚、误用 q 作为 law 梯度、cash 常数方向、双重共享 child/reset、inner upper 冒作 lower、非矩形 actor 与请求重权等反例。完整规格另见 FUTURE_EXPERIMENT_CONTRACT.json；本稿未执行任何一项。

附带参考核只产生单个有限 risk 行的 exact-Fraction/定向根区间和式(16)；独立 reader 不导入参考核，不求根，以原始矩和端点平方核所有字段。它不运行实际 DS、encoder、alpha、codec、模型或 native，不补齐 fresh tape、机器 VJP 误差、actor 实现性或真实质量改善。

数学前提仍要在实际入口检查：同一 target/费用/偏好；概率来源和正性；真实完整状态；所有候选 child 的合法值盒；未来 q 的非预见矩形性；固定外部请求定义；same-W 的所有累积路径和严格 own-policy 比较。缺任何一项必须拒绝对应的更强结论，而不是由有限算术通过替代。

