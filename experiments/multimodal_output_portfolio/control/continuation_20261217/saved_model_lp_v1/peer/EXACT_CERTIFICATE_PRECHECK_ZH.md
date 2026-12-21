# Signed-kappa data LP 的精确证书条件

本件是源审前的独立纸面核对，不执行 LP、模型或数据重算。矩阵 A 指正常接收且保存的 represented F64 矩阵，每个字在本证明中解释为精确有理数；不因此重证原 VJP 或 G^T B 的生成过程。96行与48列均属于预先固定菜单。

## 1. 两个右端项与有界原问题

令 d_i=kappa_i-Q_i(theta0) 为保存数据独立重建的原signed有理数；dbar_i是作者明确向上舍入的F64有理数，须逐行验证dbar_i>=d_i。定义

P(A,d)=min t，满足 ||c||_1<=1、t>=0、A_i c+t>=d_i（全部96行）。

零方向c=0与t0=max(0,max_i d_i)总是可行。把t限制到[0,t0]不改变最优值；有限维闭有界域与连续约束给最优解存在。该结论不要求严格Slater，也不删除文本零行。

若delta=max_i(dbar_i-d_i)，则

0<=P(A,d)<=P(A,dbar)<=P(A,d)+delta。

最后一项由任意原问题可行(c,t)改成(c,t+delta)直接得到。不能混用原d的下界和dbar的上界后把两者gap称为同一个问题的最优gap；应分别报告两问题，或明确这是较宽但仍合法的原问题包围。

## 2. 分裂变量、gamma与正行尺度

令c=u-v，其中u,v>=0且sum(u+v)<=1。这个表示与||c||_1<=1精确等价。设gamma>0、tau=t/gamma；固定这些尺度后，质量行的 >= 形式为

(A_i/gamma)u-(A_i/gamma)v+tau >= dbar_i/gamma。

对该行再除正数s_i，转成SciPy的<=形式：

[-A_i/(gamma s_i), A_i/(gamma s_i), -1/s_i]·(u,v,tau)
 <= -dbar_i/(gamma s_i)。

其余非负、simplex、tau上下界仍明确保留，合计195行、97变量。gamma和s_i采用dyadic数能使许多缩放精确，但“是2的幂”不能单独排除下溢或溢出。源码若声称提交矩阵与原问题完全等价，应逐字验证有限性与有理反缩放相等；若实际F64缩放有舍入，则只能把该数值LP当提案器，最终证书仍必须回到未缩放原A/d。

gamma随输入如何选择不需要对输入求导。下面marginal变换是在一次固定gamma/s/tau上界的LP上进行，不能解释成改变输入后同时重新选尺度的全算法导数。

## 3. 对偶单位与无需相信solver的下界

SciPy inequality marginal m_i采用目标对b_ub的敏感度符号。对上述固定数值变换，原t目标的质量权重为

w_raw_i=(-m_i)_+/s_i。

没有额外gamma：目标t=gamma*tau的gamma与b_ub中1/gamma相消。对浮点返回的有限m_i，取其精确F64有理值、非负部分并精确归一：

w_i=w_raw_i/max(1,sum_j w_raw_j)。

于是w>=0且sum(w)<=1。其弱对偶证明独立于marginal是否最优、是否满足数值KKT，甚至独立于它是否来自一个准确求解的LP。

对任意原问题可行(c,t)：

w·d <= w·A c+t sum(w)
     <= ||A^T w||_infinity ||c||_1+t
     <= ||A^T w||_infinity+t。

因此

L_d=max(0,w·d-||A^T w||_infinity) <= P(A,d)。

把d换成dbar得到单独的L_dbar。必须使用原A重算A^T w，不能复用被small_matrix_value内部删小项后的矩阵。若某些返回marginals不可用，预定w=0可给合法但可能很松的下界0；要明确缺失来源，不能伪造数值dual已获。

tau上界、重复变量bounds、冗余行或数值容差都可能影响raw marginals的归一关系。上面的独立归一与有理重算仍给合法弱证书，但不能因此宣称raw dual是无上界原问题的精确最优对偶。

## 4. L1 cleanup、候选与anchor上界

如果原cleanup把非负拆分量按精确总和归一，并将每个比例向下转F64，则保存的非负F64拆分量满足精确sum(u+v)<=1。最终c_j若由RNE的u_j-v_j产生，对两个有限非负F64有

|fl(u_j-v_j)|<=max(u_j,v_j)<=u_j+v_j。

原因是精确差位于[-max(u_j,v_j),max(u_j,v_j)]，两端自身可表示，单调RNE不越过这两个表示值。因此保存的c精确满足||c||_1<=1。不过源码仍须对实际48个保存字重新求有理L1，不能只靠这个概括性证明。

对cleanup后的c逐行重算

U_candidate(d)=max(0,max_i[d_i-A_i c])。

(c,U_candidate)就是原问题明确可行witness。anchor给U_anchor(d)=t0；因此min(U_candidate,U_anchor)是最优值上界，但如果取到了anchor，不能把这个较好上界归功于candidate，也不能用anchor的c=0替换已经冻结候选而不记录选择。

分别保存：

- 原d与dbar的96个残差、t_req、零方向上界；
- candidate witness与best upper witness各自来源；
- 精确L1；
- 两个弱dual下界与各自非负gap。

若精确重算出现L>U，说明证书/身份/实现发生不一致，不能把负gap裁成0。数值status=optimal、fun、slack及tolerance是原始报告，不替代以上关系。

t_req>0意味着“带弹性的线性问题可行”，不是原96项零弹性质量约束已经可行。只有t_req=0才是本线性模型内的零弹性可行证书；即使如此也不是实际媒体质量通过。

## 5. 数值小项与科学结论分层

HiGHS阈值应用于实际195×97提交矩阵，包含tau列。预先设置small_matrix_value=1e-12仍允许内部把不大于该值的非零项当0；1e-10 primal/dual tolerance也允许数值残差。因此必须保存完整原矩阵、变换矩阵、配置与warnings，并将它们与原矩阵精确证书分开。

严格正的L_d只能证明当前保存矩阵、固定48列与L1帽的线性模型不能把全部elasticity降到0。它不能证明535203自由参数子类或全部theta无可行点，也不能证明固定媒体策略类不可能满足质量要求；它们是不同集合。

共同恢复点thetaF仍需要真实checkpoint的全部三law/96原kappa、文本、动作、递归域、保护字节和最终F32参数门。实际finite filter通过但kappa未全过仍只是PARTIAL_RESTORATION，不能进入要求共同thetaF的两目标训练臂。

本件没有求出新c、w、gap或theta候选。后续需对N稳定源码与INPUT/PROCESS逐行核对，不能把本纸面证明当作未读源码已通过。
