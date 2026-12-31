# R372：非局部风险 Hamiltonian 的有限前缀闭式与完整一阶接口

状态：SOURCE_ONLY，与 NONLOCAL_RESET_CONSISTENCY_ZH.md 的 N6 同一 operator。无新增执行。beta>0、lambda_k>0、z/d 有限；零强度分支删除，beta=0 单列。

## C1. 唯一标量与严格能量内部

定义
\[
f(s)=s^2(1+\|z\|^2)+\sum_k\lambda_k\min(sd_k,1)^2,\quad s\ge0.
\]

d_k<=0 时 min(sd_k,1)=sd_k，其平方随 s 单调增加；d_k>0 时平方先增加到1后常值。f 连续，而且第一项使 f 在非负半轴严格增加。f(0)=0，f(beta)>=beta^2，故唯一

\[
0<s_*\le\beta,\quad f(s_*)=\beta^2. \tag{C1}
\]

令
\[
u_*=-s_*z,\qquad
\eta_k^*=\lambda_k(1-s_*d_k)_+ .
\]

则能量恰为 beta^2-s_*^2<beta^2，所有 eta 非负。KKT 在 u 上给 z+u/s=0；在 eta>0 上给 d+(eta-lambda)/(lambda s)=0；在 eta=0 上给 one-sided derivative d-1/s>=0。故它是 N6 严格凸问题的唯一最优解。

d<=0 的 eta>=lambda>0，绝不被误截成零。能量严格内部不等于 eta 内部；实际例 eta=0 必须保留。

还得到明确正下界与上界：
\[
\frac{\beta}{\sqrt{1+\|z\|^2+\sum\lambda d^2}}
\le s_*\le \frac{\beta}{\sqrt{1+\|z\|^2}}\le\beta.
\]
参考有理 interval 可用更粗的正下界 beta/(1+||z||^2+sum lambda d^2)，避免 sqrt 向下舍入为0后误用 1/s。

## C2. 任意正确活动集的闭式

令 I={k:s_*d_k>=1}，J 为补集。则

\[
B=\beta^2-\sum_{I}\lambda_k>0,\quad
D=1+\|z\|^2+\sum_J\lambda_kd_k^2,\quad
M=\sum_J\lambda_kd_k .
\]

C1 给 s_*^2=B/D，因此

\[
\boxed{\mathcal H_\beta=\beta+M-\sqrt{BD}
      =\beta+M-Ds_*}. \tag{C2}
\]

B 严格正，不是数值希望：B=s_*^2D>0。无法因为一个大 d 看起来应被截断，就把某个 B<=0 的前缀当成候选。

## C3. 有限排序 / 前缀算法

只对正 d 产生阈值 t_k=1/d_k，按 t 升序（等价 d 降序）排序，并把相同 d 的整组一起处理。负 d、零 d 始终在 J。

初始 I 为空，D=1+||z||^2+sum_all lambda d^2，M=sum_all lambda d，Lambda_I=0。对下一 distinct 阈值 t：

\[
f(t)=\Lambda_I+t^2D.
\]

该组此时仍在 J，但其 lambda d^2 t^2=lambda，与加入 I 后的表达式完全一致。

- 若 f(t)>beta^2，由严格单调知 s_*<t，停止，当前前缀正确。
- 若 f(t)<beta^2，知 s_*>t，把整组加入 I；从 D/M 去掉其 lambda d^2 / lambda d，再继续。
- 若 f(t)=beta^2，s_*=t 是精确根。可把整个 tie 组加入 I 并停止；也可保留在 J，只要输出同一 eta=0。参考固定采用整组加入 I，避免任意顺序改变分支记录。

若扫完全部正 d，使用最后前缀。每次被接受的阈值都满足 Lambda_I<beta^2；最终 B>0。除排序 O(K log K) 外，前缀累计扫描 O(K)，最后至多一次 sqrt enclosure；没有标量根二分或不可控扩括。

这一算法适合有限 arithmetic/control flow lowering，但不是现有 HIA 编译器已通过其 qualification 的声明。实际 HIA 仍需要已验证比较/排序、除法、sqrt 或 interval 原语和 canonical compiler/source 身份。

## C4. tie 的值与梯度相容

在一个 tie sd=1，把该项从 J 移入 I：D_new=D-lambda d^2、M_new=M-lambda d、B_new=B-lambda。因 s^2d^2=1，B_new=s^2D_new。value 变化为 -lambda d+s lambda d^2=0。

唯一最优解连续（也可直接由严格单调 scalar root 与 positive-part 公式证明）。完整一阶公式是

\[
\nabla_z\mathcal H=u_*=-s_*z,\qquad
\partial_{d_k}\mathcal H=\eta_k^*,
\]
\[
\partial_\beta\mathcal H=1-\beta/s_*,
\]
\[
\partial_{\lambda_k}\mathcal H=
\begin{cases}
d_k-\frac{s_*d_k^2}{2},&sd_k\le1,\\
\frac1{2s_*},&sd_k\ge1 .
\end{cases} \tag{C3}
\]

后者统一为 [1-(1-sd_k)_+^2]/(2s)。它是 nominal intensity 的 credit，不能省掉 lambda 改变可行风险集与 nominal mean 的贡献。

在 tie 处 d=1/s，两条 lambda 梯度均为1/(2s)，eta 梯度为0，其余公式亦相同。beta>0、固定正 lambda 的有限维参数域内，value 为 C1；不要求选定某个内部 active set 后无视边界。

beta 自由最大化会鼓励去风险，因为 partial_beta<=0。这里 beta 是目标定义的 preference，不把它作为“学到更高 NDU”的免费旋钮。

## C5. 一般不是 C2

取 beta=1、z=0、lambda=3/4，d 在2附近。

- d<2 时 I为空，G=(3/4)d+1-sqrt(1+(3/4)d^2)。
- d>=2 时该跳被截去，G=1-sqrt(1-3/4)=1/2。

两边 value 在2相等，d 梯度都为0；二阶左极限=-3/32，右极限=0。不能把这个真实 active-face Hamiltonian 当作处处 classical C2，也不能让 AD 任选分支的 Hessian 充当 whole-segment supremum。

## C6. 可靠 interval 输出

对已精确选出的 I/J，取得 s in [sl,su]，并用上述严格正 rational lower clip 与 beta upper clip。value interval 为 [beta+M-D su, beta+M-D sl]。

u 各坐标对 s 是仿射；eta 对 s 的正部端点作正确 min/max；已证明属于 I 的 eta 精确为0。对于 J，如果粗数值区间跨越阈值，保留 eta lower=0 也仍可靠，不能从一个浮点中点宣称 strict positivity。

lambda 梯度：I 使用 [1/(2su),1/(2sl)]；J 使用 [d-su d^2/2,d-sl d^2/2]。beta 梯度为 [1-beta/sl,1-beta/su]。这些都是 true optimum/gradient 的 enclosure。

不得把在某个 rounded s 上代出的 u/eta 与 C2 的 value 表达式混成同一个精确 primal witness。除非 s 真正满足 C1，sqrt 剩余不等于该 rounded s。返回 interval 或提供独立 feasible-primal 证书，不能强写等号。

## C7. beta=0 与零强度

beta=0 时只有 u=0、eta=lambda、能量0，G=sum lambda d。返回该均值，不做除 s；beta 的右导数可另研究，当前参考不给一个虚假的 two-sided beta derivative。

某 lambda=0 的分支删除，其 eta=0。若需对支持诞生处的 lambda 做参数微分，另给 one-sided/extended-support 合同；内部 C3 不能不加条件外推。

## C8. 同一生成元的具体实现意义

给定一个 complete state/control 的 nominal b、sigma、lambda、reset maps 与真实费用，此 primitive 返回风险调整后的 nonlocal Hamiltonian 及 z/d/lambda 的一阶 credit。actor/encoder 的外层链式仍需各自完整参数化；d_k=phi(reset_k)-phi0 的 reset/state 导数不能漏掉。

这是已推 N6 的有限解析实现，不把策略 sup、first-passage 边界、真实 HCSN law 或 full neural update 资格自动合并。其一个平方根来自闭式评估，不是旧 NDU root solver 的复播。
