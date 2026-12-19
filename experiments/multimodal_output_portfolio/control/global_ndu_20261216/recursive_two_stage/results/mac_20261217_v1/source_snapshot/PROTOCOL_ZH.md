# 两阶段递归 NDU：固定 driver 的精确 policy 梯度

## 1. 对象与来源

这是全新有限状态工程 reference，未 AST/import/执行。只学三个动作概率；终端质量、费用、转移、driver 与目标全固定。无 RNG、下载、模型训练、媒体输出、旧科学重跑或参数选优，正确与故意漏项的候选均不采用。

实际读 main `8e49e8b6d8ce994d898e19e336b2aa9c6884374c` 的 recursive.rs（`e471d92e69c160f9f5c82727e1ce6b7a1be0ed2d`）及 NDU_FBSDE_SPEC（`d7ecc62df03eb1cf9456787b5cc7d916c414b258`）。前者仅零噪声Q32 `project(instant+discount*continuation)`；后者的 stochastic Euler 是 `project E[U_next+f(...,U_next,Z)dt|F_k]`。本门不冒称执行Rust。

NF canonical `f44cdee08c20f5883f1bd8588245f11301326dd5` main `b2a81d10ac2039d082c551361aca3b33cdc4995f` 的 NDU_def、eq:bellman_discrete、normalized economic adjoint 保留y-dependent driver和g_y乘子。这里只验证明确的Δ=1离散算子，不称连续BSDE精确解。

## 2. 冻结模型和期望顺序

Δ=1，κ=1/4、α=1/8、β=3/4；C¹延拓
\[
q(y)=0\ (y\le0),\quad q(y)=y^2\ (0\le y\le1),\quad q(y)=2y-1\ (y\ge1);
\quad g(y;c)=-c-y/4-q(y)/8,\quad F(y)=y+g(y;0).
\]
q为Lip2，g全局y-Lipschitz常数1/2；\(F'=1+g_y\in[1/2,3/4]\)，在(0,1)为\(3/4-y/4\)。没有可学习效用偏置。

两动作A、B，中间状态S和终端T各取0/1，16完整history。训练坐标直接是概率\(p=(p_0,p_1,p_2)\in[1/4,3/4]^3\)，控制P(A=1)和P(B=1|S=0/1)。状态包含阶段、S与已观察费用，无hidden reward、STOP或动态mask。
| 固定量 | 精确值 |
|---|---|
| P(S=1\|A=0/1) | 1/4,3/4 |
| P(T=1\|S=0,B=0/1) | 1/4,3/4 |
| P(T=1\|S=1,B=0/1) | 3/4,1/4 |
| G(0,0),G(0,1),G(1,0),G(1,1) | 1/4,3/4,3/8,7/8 |
| c0(0/1) | 1/64,3/64 |
| c1(0,0/1),c1(1,0/1) | (1/64,2/64),(2/64,4/64) |

G是外部固定quality table，c是固定效用费用，不冒称实测计算量。
\[
Q_{sb}=-c_{1,sb}+\sum_tL_{sbt}F(G_{st}),\quad v_s=\sum_b\pi_s(b)Q_{sb},\quad
Q_{0a}=-c_{0a}+\sum_sK_{as}F(v_s),\quad J=\sum_a\pi_0(a)Q_{0a}.
\]
终端先F后平均，第二层v_s完成后才进第一层F。16路径仅枚举law/费用，不能把F(E_child·)换成E_childF(·)。

Q两行为(31/128,49/128)、(233/512,141/512)，所以全域\(v_0\in[71/256,89/256]\)、\(v_1\in[41/128,105/256]\)，root J也严格在(0,1)。core每次before/after显式核范围，投影不激活。

## 3. 完整梯度及故意错误对照

设\(d_s=Q_{s1}-Q_{s0}\)、\(\mu_s=\sum_a\pi_0(a)K_{as}\)，则
\[
\lambda_s=\mu_sF'(v_s),\quad
\partial_{p_0}J=Q_{01}-Q_{00},\quad
\partial_{p_{s+1}}J=\lambda_sd_s,\quad
\partial_{G_{st}}J=\lambda_s\Big(\sum_b\pi_s(b)L_{sbt}\Big)F'(G_{st}).
\]
terminal敏感度仅数学核验，不训练/修改G。它经过两层\(1+\Delta g_y\)；policy score使用条件action-value，不能额外乱乘terminal因子。若p_i=sigmoid(z_i)，\(\partial_{z_i}J=p_i(1-p_i)\partial_{p_i}J\)。候选在p坐标更新，logit仅独立差分，不称实际neural-weight SGD。

完整law的E score=0。第一步score乘Q0A，第二步score乘\(F'(v_s)Q_{sB}\)，枚举加总与上式相等。漏g_y算法保留同forward，只把第一层Jacobian置1，变为\(\mu_sd_s\)。d0=9/64、d1=−23/128非零且F'<1，两个下游错误严格可检出；root p0项应相同。

独立oracle从字面law/费用与y+g构造7变量多项式（3概率+4quality），保存完整系数后解析微分，不调用core的F/gradient。core使用反向adjoint。terminal差分仅在oracle内，所有候选始终用原G。

## 4. 与全局单CE严格不同

同一history/law/费用的静态现金为\(R=-c_0+\beta(-c_1+\beta G)\)，对照\(ER\)与固定η1的\(CE_1(R)=-\log Ee^{-R}\)，不将它们称J。
\[
ER-J=\beta\alpha EG^2+\alpha Ev_S^2.
\]
全域\(EG^2\ge19/64\)、\(v_s\ge71/256\)，R宽度49/128。Hoeffding给
\[
CE_1(R)-J\ge\beta\alpha(19/64)+\alpha(71/256)^2-(49/128)^2/8
=10029/524288>0.
\]
因此区别有精确有理依据。Decimal80/120记录CE/partition及静态CE梯度，只作数值一致性检查；两个精度接近不当作区间证明，也不声称任意η在任意单点不能巧合等值。

## 5. 固定cohort及唯一正确候选

四policy为(1/2,1/3,2/3)、(1/2,1/2,1/2)、(3/8,2/5,3/5)、(5/8,3/5,2/5)。只有初始点计算正确梯度与漏项梯度各一次1/64步候选，不选较优者、不采用。各梯度坐标绝对值<1，初始距边界≥1/12，两候选及线段仍在域。正确J的Hessian行和≤1，所以改进至少\(h(1-h/2)\|\nabla J\|^2>0\)；这是构造任务恒等式，不是自然质量或全局最优。

五固定组：
1. 四policy、64history、28个精确policy/terminal导数、law/费用/score重组。
2. 初始7坐标，h=1/256、1/512：policy差分调用core，terminal差分仅oracle；每坐标最高4次，Richardson精确消去中央差分项。logit另用80/120位×h=1e−12/1e−18×3坐标共12项，阈值1e−20/1e−32。
3. 两种一次候选、漏项错误、严格上升下界、合法域。
4. 四policy的统一CE分离界、80/120CE差<1e−65。
5. q的−1、0、1/2、1、2拼接点及12拒绝：非序列、短/长、bool、float、string、NaN、Infinity、上下界、256-bit限制、非bool模式。

失败保留已完成组、traceback、固定输入和源码身份，无新增case/精度/重试。accepted/adopted保持false。

## 6. 前瞻资源及连续时间边界

普通Mac CPython3.9.6 /usr/bin/python3 -I -B，仅stdlib。父wholewall10秒包含输入/快照至最后stdout后观察；子CPU5/6、CORE0、nice15、relative duration≤8秒。父使用自身时钟监督，不跨进程比较绝对monotonic。失败共享cleanup2秒仅killpg/reap/确认，不让超时变成功；外H建议15秒。Mac不声称affinity/硬RSS；parent+child峰值RSS和须≤256MiB，不加AS伪称物理内存保证。

新create-only目录，source同raw hash→compile及前后身份；无网络/安装/actor/RNG。子report≤1MiB、两日志各64KiB；本门四输入与owned run输出（含snapshot/finalJSON）合计≤2MiB。inventory/receipt各64KiB，写前预留128KiB、写后复核、stdout后再核deadline；late只failure-only覆盖并非0。未来原件需连实际退出状态看，未执行不得写pass。

连续嵌入另需真实控制状态/filtration及可表示martingale、前向law近似、共同时间单位、bounded terminal/fee、driver Lip、条件期望一致性、Euler稳定/比较及网格趋零；导数收敛还需变分一致性和可积控制。有限state tree不是NF常数可逆扩散定理实例；jump模型须用相应理论。当前Δ1只验证所声明离散递归的值和policy credit，不改论文、Rust、旧teacher及科学cohort。
