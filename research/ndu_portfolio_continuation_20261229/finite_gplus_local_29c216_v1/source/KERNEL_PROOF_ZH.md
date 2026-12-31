# 真正概率约束 G+ 的有限控制参考核

状态：SOURCE_ONLY。本文及代码只完成纸面推导、源码编写和字节保全；没有导入、运行数学函数、AST/CI、模型、H 或原 producer。旧二十例 actual 不构成本包 actual。

## 1. 被复用的原字及新目标

恢复来源是固定 Git 提交 7e52e9e5c947da032a0495eb5843d8bc15a12bb3 中的两个完整 STORED ZIP。producer 的 SOURCE_MANIFEST 为 8c4330d478ee12b92df96cbb09ea15d7a66b6106b2ac7c6bfaf6e17c3538d418，reader 的为 4a345bd3ee6ccc6e6724c4625b2c00f87c0945461f465b436c43d89c43dd0684。全 ZIP 长度、SHA256、中央目录、局部成员、CRC32、EOF 及 manifest 逐项正文均已作纯字节核验。

本包只逐字复用 as2_exact.py、as2_support.py、asr_exact.py、asr_support.py 四件纯核。原固定二十例入口、来源门、计数帽和原件不修改。新 KernelBudget 显式声明自己的范围；它不声称旧预算覆盖新图。新输入/输出 schema 和执行身份独立。

对有限 n、h>0、β≥0、p_i≥0、Σp_i=1，定义

\[
\mathcal G^+_{h,\beta}(p,v)
=\min_{\substack{q_i\ge0,\ \sum q_i=1,\ \tau\ge0\\
q_i=0\ (p_i=0),\ \sum_{p_i>0}(q_i-p_i)^2/p_i+h\tau^2\le h\beta^2}}
\left\{\sum_iq_iv_i+h\beta-h\tau\right\}. \tag{1}
\]

它是本次唯一风险算子。signed 平方根公式只有相应最优 q 非负时才等于 (1)，不能以它替代发生截断的 (1)。

## 2. 存在性、退化输入和唯一性

可行集是非空紧集，因为 (q,τ)=(p,β) 可行；目标连续，故最小值取得。p_i=0 时 q_i 被定义为零，可删除这些坐标且不重归一化；保留原索引、原值、零坐标列表和压缩后行使该扩展可逐项审计。

β=0 时可行集只有 q=p、τ=0，故 G+=p·v。此分支不能做 1/τ 除法。

以下设 β>0 且已删去零坐标。最优 τ 严格正。若 τ=0 且球约束未饱和，可增大 τ 降低目标；若 χ²=hβ²，取 qε=(1−ε)q+εp，则 χ²(qε)=(1−ε)²hβ²，可取 τε=β√(2ε−ε²)。线性值项变化为 O(ε)，而 −hτε 的改善为负的 O(√ε)，足够小 ε 给出严格改善。因此最优点不在 τ=0。

在 τ>0 内消去 τ，目标为

\[
f(q)=q\cdot v+h\beta-h\sqrt{\beta^2-\chi_p^2(q)/h}.
\]

其 Hessian 的对角主项为 diag(1/(p_iτ))，另有半正定外积项，故严格凸。最优 q 唯一；给定 q 时目标要求最大可行 τ，故 τ 也唯一。q_i=0 的坐标边界可以存在。

## 3. 完整 tie-prefix 的精确判别

令 S={i:q_i>0}。KKT 给

\[
q_i=p_i[1/P-\tau(v_i-m)]\quad(i\in S),\qquad q_i=0\quad(i\notin S),
\]
\[
P=\sum_{i\in S}p_i,\quad m=P^{-1}\sum_{i\in S}p_iv_i,\quad
C=\sum_{i\in S}p_i(v_i-m)^2.
\]

正支持必须恰是按 v 升序的若干完整并列组；阈值等号的整组属于零权重区，不得拆开并列值。

设

\[
r=(1-P)/P,\quad M=h\beta^2-r,\quad H=h+C.
\]

由 χ²=r+τ²C 和球约束得

\[
M>0,\qquad \tau^2=M/H,\qquad
\boxed{\mathcal G^+=m+h\beta-\sqrt{MH}}. \tag{2}
\]

这里 C 是未除以 P 的中心二阶矩；把 C 换成条件方差 C/P 会改变目标。

对每个完整组前缀，以下条件与 KKT 完全等价，且只需有理比较。写 c_i=v_i-m：

- M≤0 的前缀拒绝。
- i∈S 且 c_i≤0 自动满足严格正权重。
- i∈S 且 c_i>0 要求 MP²c_i²<H。
- i∉S 要求 c_i≥0 且 MP²c_i²≥H。H>0 使 c_i=0 自动不能通过。

对正支持严格、非支持弱不等式的区别不能删除。它正确覆盖 q_i 恰为零的阈值。有限所有完整并列组前缀中恰有一个通过，且必须全部保存，包括拒绝前缀、原矩、每坐标比较和原因。没有浮点近似选支持，也不以相同 support 标签代替数值关系。

producer 的 C=Σp_iv_i²−(Σp_iv_i)²/P；reader 另用

\[
C=P^{-1}\sum_{i<j,\ i,j\in S}p_ip_j(v_i-v_j)^2
\]

重建，再交叉核原矩和中心矩。reader 不调用 producer 公式实现、不构造平方根。

## 4. Q96 向外值区间

对 Z=MH≥0，producer 保存 Q96 相邻网格或精确合并根端点 l,u：

\[
l\ge0,\quad l^2\le Z\le u^2,\quad
u=l\text{ 且 }l^2=Z,\quad\text{或}\quad
u-l=2^{-96},\ l^2<Z<u^2.
\]

于是 [m+hβ−u,m+hβ−l] 包含真正最优值，宽度不超过 2^-96。β=0 直接返回精确 mean，无根。

独立 reader 检查原 radicand、非负网格、完整端点平方、相邻关系和全部支持见证。它没有 isqrt、producer import 或候选求解入口。上述保存方程足以验证值；不要求重新求根。这是精确有理/向外根区间资格，不是 F64、HIA 或神经训练资格。

## 5. 递归含根的输入

(1) 是一族 q∈simplex 的仿射值函数的下确界，故在全部实数值向量上单调、现金平移、凹且 L∞ 非扩张。尤其

\[
\ell_i\le v_i\le u_i
\ \Longrightarrow\
G^+(p,\ell)\le G^+(p,v)\le G^+(p,u).
\]

新 enclose 分别对完整 lower、upper 原向量调用 point，保存两份完整见证。两端支持可以不同，无需“固定支持”假设。独立 verify_interval 要求外部给定原 p、每个子区间、h、β 和 row_id，然后接回两份原操作数。输出自身不能充当来源授权。

若所有输入宽度不超过 d，则输出宽度保守不超过 d+2·2^-96；两端输入相同且 deterministic Q96 算法返回相同值区间时可更紧。这个端点误差不是“已测量误差”，也不允许据此跳过完整保存关系。

## 6. 接入有限控制时的正确位置

本核拟接的目标保持

\[
Q_{\rm Stop}=g-c_{\rm stop},\quad
Q_{\rm Reset}=V_{\rm child}-c_{\rm reset},
\]
\[
Q_{\rm Flow}=-c_{\rm pre}+
\gamma G^+(p,\{V_{{\rm child},i}-c_{{\rm post},i}\}),\quad
\gamma=(1+\rho h)^{-1}.
\]

随机原子费用 cpost 放在风险算子内部；reset 不乘 γ，严格减少 fuel；Flow 减少剩余时间层，budget 扣真正路径资源；终端 reset 是否可用由明确合法动作定义。固定任务权重 μ 在外部对各请求根值作期望，不把请求混成一次共同 transition law。

Bellman 最优递推的每个动作使用 optimal children；某个固定 policy 的值和所有 action deviation 必须使用该 policy 自己的 children。不能把最优 children 拼入一个不可实现的 own lower。参考程序将另保存完整有限 policy 枚举，并与 Bellman 上界相交校验；这不等于神经 actor 可实现全部这些表。

固定 Stop 障碍后整个 Bellman 映射不声称现金平移。G+ 原子层的现金平移与全控制器的平移性质须分开。

## 7. 新接口、预算与范围

gplus_kernel.point 的 p/v/h/β 必须是严格 Fraction，p/v 为完整有限行（≤16 原子）；p=0 全保留后显式压缩，h>0，β≥0。每次保存全原输入和完整 prefix inventory。KernelBudget 只数所继承的显式 arithmetic 调用，不把 Python/Fraction 内部 gcd 或 sorting 当作已计原语。新行数硬帽 ≤4096；每行最多16 prefixes、256 coordinate checks、1 root，8192-bit reduced rational/32768-bit root intermediate 原帽保持。达到帽即拒绝，不能截断见证或改成通过。

verify_gplus 从明确给定的原操作数起步，精确字段/类型/索引/支持/平方检查。来源、whole file bytes、实际进程、收尾、全部输出和 root admission 属未来独立执行层；数学 verifier 返回不等于这些外层已通过。

当前两个新接口及四个原核只有 immutable 字节保全。原 actual=null，review=false，execution=false。工作区离线，连 AST 都未执行；可由 root 后续短 bounded CI 独立完成。父原件及其既有 PASS 保留，不能转移成新 source 的 PASS。

## 8. 固定负效用折扣的可证伪敏感性

保持原 γ=.8 目标。deterministic no-op Flow 的 child 和 Stop 均为 S<0，cpost=0，则

\[
Q_{\rm Flow}-Q_{\rm Stop}=(\gamma-1)S-c_{\rm pre}.
\]

S=−1/2、γ=4/5、cpre=1/20 时差为1/20，尽管没有质量改善。cpre=1/5 时差为−1/10。若另立 γ=1 的不同 operator、同 cpre=1/20，则差为−1/20。三者是目标/费用敏感性对照，不是同目标训练提升，不修改已冻 γ=.8 合同。

本次源码会保留这类 no-op 原件；后续若研究真正持续时间，应明确时间收费或单独 operator 身份，不把折扣收益称为生成质量提高。
