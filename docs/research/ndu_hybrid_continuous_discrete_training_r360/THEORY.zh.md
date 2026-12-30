# 连续初态与离散输出的全局 NDU 训练：有限时域条件定理

状态：完整推导草稿，等待独立数学复核；没有新增模型、梯度或采样运行。本稿把 R359 的有限状态 credit 接口扩展到可重参数化连续状态与离散输出的联合生成核。

## 1. 完整初态与联合生成核

输入 x 来自与 θ 无关的固定分布，encoder 一次形成 s0=(h0,Eθ(x))。h 包含离散标签、长度和结构；连续坐标 z 包含完整编码 context、神经元状态与时钟/预算。不同 h 可有不同但已定义的有限维坐标。状态须保留后续生成实际使用的信息；不要求固定宽度的压缩向量，也不把原输入包装成对象本身当作编码完成。

阶段 k<N 选择合法控制 a 或 STOP。继续时
\[
 j\sim p_{\theta,k}(\cdot\mid h,z,a),\quad
 \epsilon\sim\nu_k,\quad
 s'=(h'(h,j),F_{\theta,k}(h,z,a,j,\epsilon)).
\]
基准噪声 νk 与 θ、z 无关。j 可表示联合 token/模态事件，ε可包含相关连续噪声；所有模态共享一个联合条件律，不假设未知的模态独立性。h' 的离散变化由 j 表示。

局部定理使用固定有限分支集、正概率和可微概率；零概率处可用直接概率导数形式，不能使用未定义的 log-score。F 关于 θ、z 几乎处处可微，所有微分—积分交换均有局部统一可积控制。g、c及后续价值在相应坐标域 C1。合法控制集在所用局部分支内固定；移动的预算可行边界需另行处理。

固定 B>0、ρ>λ≥0、β≥0、βB<1，δa∈[δmin,δmax]且δmin>0。固定a时δa不依赖θ、z。交付价值gθ,k∈[−B,0]，完整步费用cθ,k≥0。gθ,k是固定质量定义经实际decoder/状态得到的值；生成参数训练不能任意提高评价器自身的分数。费率须先乘δa，编码、读写、解码费用计入对应步骤。

定义
\[
 U=V_{\theta,k+1}(s'),\quad\mu=E[U],\quad
 \sigma^2=E[U^2]-\mu^2,\quad r=\sqrt{1+\sigma^2/\delta_a},
\]
\[
 R=\mu-\delta_a\beta(r-1),\quad
 H_a(A)=(1+\delta_a\rho)A+\delta_a\lambda\log\cosh A,\quad
 \psi_a=\max(0,H_a^{-1}).
\]
Bellman递推为
\[
 V_{\theta,N}=g_{\theta,N},\qquad
 V_{\theta,k}=g_{\theta,k}+\max_a\psi_a(R_{\theta,k,a}-g_{\theta,k}-c_{\theta,k,a}).
\]
联合律作用于continuation value U；a可包含输出组合和推进配置，不直接相加原始token、像素与波形。R357的单调性给Vk∈[−B,0]，每个backup关于下一阶段值的supnorm Lipschitz常数至多
\[
 \alpha_a=(1+\delta_a\rho)^{-1},\qquad
 \alpha=(1+\delta_{\min}\rho)^{-1}<1.
\]

## 2. 可微控制分支

在同一局部θ/state邻域内，STOP有严格raw margin；继续有正advantage且最优控制envelope为C1。有限动作可用唯一最优动作和严格间隙保证；紧连续控制须具有取得、联合连续及相应活跃偏导条件。所有偏导固定当前最优a，其移动由envelope处理。

这允许连续最优控制随状态变化；不能对未求解的近似actor任意省略actor导数。STOP/control平局、移动可行边界、不光滑评价需要各自的方向导数分析。本稿保留原目标。

## 3. 风险的路径导数和概率导数

对任一参数或连续状态方向，记当前分支score为 s=∂log pj，固定j、ε时的路径导数为∂U。定义
\[
 \omega(U)=1-\frac{\beta(U-\mu)}r,\qquad
 A(U)=U-\frac{\beta}{2r}(U^2-2\mu U).
\]
则
\[
 \boxed{\partial R=E[\omega\,\partial U+A(U)s].} \tag{H1}
\]
证明：归一化给E[s]=0。逐项微分，
\[
 \partial\mu=E[\partial U+Us],\quad
 \partial E[U^2]=E[2U\partial U+U^2s],
\]
\[
 \partial\sigma^2=2E[(U-\mu)\partial U]+E[(U^2-2\mu U)s].
\]
代入∂R=∂μ−β∂σ²/(2r)即得。证毕。

无除概率的等价形式为
\[
 \partial R=\sum_jp_jE_{\nu_k}[\omega\,\partial U\mid j]
            +\sum_j(\partial p_j)E_{\nu_k}[A(U)\mid j].
\]
路径项和概率项的系数不同。将概率项误写为ωUs，或完全遗漏它，不是本目标的导数。A内μ、r来自当前同一次条件forward；H1已经计入其导数，不能对该系数再额外求一次导数。

合法值域给
\[
 1-\beta B\le\omega\le1+\beta B,\quad E[\omega]=1,\quad
 |A(U)|\le L_B:=B+\beta B^2/2.
\]
最后一界用U²−2μU=(U−μ)²−μ²，其绝对值≤B²。概率项可减去任意仅依赖当前状态/控制的baseline，因为E[s]=0。

## 4. 空间导数与完整参数credit

记Kk=∇zVθ,k，Gk=∂θVθ,k，后者固定当前状态坐标。继续行令
\[
 \mathcal A_k=V_k-g_k>0,\qquad
 d_k=[1+\delta_a\rho+\delta_a\lambda\tanh\mathcal A_k]^{-1}\le\alpha_a.
\]
固定当前a、j、ε的偏导给
\[
 K_k=(1-d_k)\nabla_zg_k-d_k\nabla_zc_k
 +d_kE[\omega(D_zF_k)^\top K_{k+1}(s')+A(U)\nabla_z\log p_j]. \tag{H2}
\]
定义
\[
 C_k=(1-d_k)\partial_\theta g_k-d_k\partial_\theta c_k
 +d_kE[\omega(D_\theta F_k)^\top K_{k+1}(s')+A(U)\partial_\theta\log p_j].
\]
则
\[
 \boxed{G_k=C_k+d_kE[\omega G_{k+1}(s')].} \tag{H3}
\]
STOP/terminal行K=∇zg、G=∂θg。

证明：固定当前状态，∂θU=Gk+1(s')+(DθF)ᵀKk+1(s')；对当前z，∂zU=(DzF)ᵀKk+1(s')。微分g+ψ(R−g−c)产生(1−d)g'、−dc'、dR'。代入H1，并从terminal向前归纳，得到H2/H3。最优控制移动由第2节envelope前件处理。证毕。

因此
\[
 J(\theta)=E_x[V_{\theta,0}(h_0,E_\theta(x))],\qquad
 \boxed{\nabla_\theta J=E_x[G_0(s_0)+(D_\theta E_\theta(x))^\top K_0(s_0)].} \tag{H4}
\]
这里仍需可积控制以交换输入期望与微分。H4不作硬分箱，也不要求encoder诱导的Dirac初态在全变差范数下可微；状态充分性是第1节的独立前件。

## 5. 沿物理路径展开

固定θ及已求得的控制，按原物理条件核生成轨迹。L0=1，继续时
\[
 L_{k+1}=L_kd_k\omega(U_k).
\]
STOP后未来L为0；STOP节点C=∂θg，terminal定义CN=∂θgN。反复应用H3和条件期望塔性质得
\[
 \boxed{G_0=E[\sum_{k=0}^N L_kC_k].} \tag{H5}
\]
Ck的条件期望可由同一次下一步样本的局部项
\[
 \widehat C_k=(1-d_k)\partial_\theta g_k-d_k\partial_\theta c_k
 +d_k[\omega(D_\theta F_k)^\top K_{k+1}+A(U_k)\partial_\theta\log p_j]
\]
替换。在条件矩、V、K、控制及导数精确时E[Ĉk|Fk]=Ck，故H5仍成立；不要求局部项与后续项独立。

L非负，且
\[
 E[L_{k+1}\mid\mathcal F_k]=L_kd_k\le\alpha L_k,\qquad E[L_k]\le\alpha^k.
\]
L是递归utility credit，不是物理采样概率或任意模态损失权重。共同参数在所有阶段的C均须计入。若k<N时||Ck||2≤Cmax，terminal梯度≤Gmax，则
\[
 ||G_0||_2\le C_{\max}(1-\alpha^N)/(1-\alpha)+\alpha^NG_{\max}.
\]

## 6. 二阶矩与训练方差

STOP时将credit的d置0。继续时精确展开得
\[
 E[\omega^2]=1+\frac{\beta^2\sigma^2}{1+\sigma^2/\delta_a}.
\]
因U∈[−B,0]，σ²≤B²/4，故
\[
 E[(d\omega)^2\mid\mathcal F_k]
 \le q_2(a):=\frac{1+\beta^2\min(B^2/4,\delta_a)}
                  {(1+\delta_a\rho)^2}. \tag{H6}
\]
取q2=sup_a q2(a)，条件期望归纳给E[Lk²]≤q2^k。若实际局部随机项Ĉ（含terminal）范数≤Cmax，由L2 Minkowski，
\[
 (E\|\sum_{k=0}^NL_k\widehat C_k\|_2^2)^{1/2}
 \le C_{\max}\sum_{k=0}^Nq_2^{k/2}.
\]
q2<1时有与horizon无关的上界Cmax/(1−√q2)。mean credit衰减不单独保证长轨迹低方差。

一个充分条件是ρ≥β²/2且ρ>0：分子≤1+β²δa，分母=1+2ρδa+ρ²δa²严格更大，在给定δ紧区间上一致q2<1。这是当前无量纲模型的充分条件，不是必要条件。

H5/H6假设精确条件矩与价值导数。用同批样本估计μ、σ²、r后代入比值/平方根通常有偏差；独立轨迹或cross-fit本身不能证明该plug-in梯度无偏。实际算法须保存条件矩及critic误差预算。

## 7. critic的明确误差预算

比较固定θ、同一物理核、合法控制与继续分支。真实U=Vk+1(s')、近似Uhat=vhatk+1(s')都在[−B,0]，并在所用域内满足
\[
 |U-\widehat U|\le e_0,\qquad
 \|K_{k+1}-\widehat K_{k+1}\|_2\le e_1.
\]
条件期望使用同一真law；抽样、law和装配误差另加。真实和近似空间梯度共同界为Lv；DθF的operator norm界为LF；概率score的条件平均范数界为Sθ；g/c参数导数界为Gg/Gc。

有|μ−μhat|≤e0、|σ²−σhat²|≤4Be0，且r,rhat≥1，因此
\[
 |r-\widehat r|,\ |1/r-1/\widehat r|\le2Be_0/\delta_a.
\]
逐点可取
\[
 e_\omega=2\beta e_0(1+B^2/\delta_a),\qquad
 e_A=e_0(1+3\beta B+\beta B^3/\delta_a).
\]
证明：ω分子U−μ的差≤2e0；A的分子U²−2μU之差≤6Be0，分子本身绝对值≤B²。代入reciprocal误差即得。

以vhat同一次backup计算Ahat=ψ(Rhat−g−c)及dhat，而不读取旧advantage。R的1-Lipschitz与正分支inverse给
\[
 |\mathcal A-\widehat{\mathcal A}|\le\alpha_ae_0,\qquad
 e_d:=|d-\widehat d|\le\delta_a\lambda\alpha_a^3e_0.
\]
后式用|d'(A)|≤δaλαa²。λ=0时该项恰为0。

H3局部C的差满足
\[
 \|C-\widehat C\|_2\le e_C,
\]
\[
 e_C=e_d[G_g+G_c+L_BS_\theta+(1+\beta B)L_FL_v]
 +\alpha_a[e_AS_\theta+e_\omega L_FL_v+(1+\beta B)L_Fe_1]. \tag{H7}
\]
证明：先分离d−dhat对外层三项的影响，再展开score、ω和下游空间导数的乘积差；各项使用前述统一界。score或F Jacobian自身的数值误差须另加，不能归入e0。

定义Qf=dE[ωf(s')]。真实及近似Q的operator supnorm均≤αa，且
\[
 \|(Q-\widehat Q)f\|_2\le e_Q\|f\|_\infty,\qquad
 e_Q=e_d+\alpha_ae_\omega.
\]
这里E[ω]=E[ωhat]=1且next-state kernel相同。若估计权重不再归一化，不能沿用近似算子界。

这里明确把近似参数credit定义为反向递推：terminal行\(\widehat G_N=\partial_\theta g_N\)，STOP行\(\widehat G_k=\partial_\theta g_k\)，继续行\(\widehat G_k=\widehat C_k+\widehat Q_k\widehat G_{k+1}\)。它不是任意近似critic的自动微分\(\partial_\theta\widehat v_k\)。若实际递推有残差 \(r_k^G=\widehat G_k-\widehat C_k-\widehat Q_k\widehat G_{k+1}\)，且统一范数不超过 \(r_*\)，则H8右侧另加 \(r_*(1-\alpha^N)/(1-\alpha)\)；未核该残差时不能把H8转用于另一梯度对象。

若真实后续参数导数范数≤G*，terminal导数一致，逐阶段eC≤c*、eQ≤q*，从
\[
 G-\widehat G=(C-\widehat C)+\widehat Q(G_{\rm next}-\widehat G_{\rm next})
                         +(Q-\widehat Q)G_{\rm next}
\]
向后归纳得
\[
 \|G_0-\widehat G_0\|_2
 \le(c_*+q_*G_*)(1-\alpha^N)/(1-\alpha). \tag{H8}
\]
H2空间导数误差可使用相同H7形式，把参数导数界换为空间导数界。若初态空间导数误差为eK0、精确encoder Jacobian范数≤LE，则H4完整梯度再加LE eK0。

以上明确要求同分支、均匀value/spatial-gradient误差。值残差不单独控制e1或保持STOP/control margin。全部误差统一到Euclidean范数并取得梯度Lipschitz常数后，才接R359有限半径改善式。

## 8. 离散输出的精确反例

单个决策状态，STOP值−1、费用0、β=λ=0、δρ=1。继续后的离散事件j∈{0,1}的terminal值分别为0、−1，pθ(j=1)=θ∈(0,1)。每条固定分支上的terminal值都不依赖θ，所以普通pathwise导数为0；但
\[
 R=-\theta,\quad V=-1+(1-\theta)/2=-(1+\theta)/2,\quad V'=-1/2.
\]
H1中A(U)=U，概率项E[U∂θlogp]=−1，乘d=1/2准确得到−1/2。只对已选token的数值图反传会漏掉整个梯度。

令β>0、δ=1，则
\[
 R=-\theta-\beta(\sqrt{1+\theta(1-\theta)}-1),\quad
 R'=-1-\frac{\beta(1-2\theta)}{2\sqrt{1+\theta(1-\theta)}}.
\]
直接概率式Σj p'_jA(Uj)给完全相同结果。θ=1/4时R'=−1−β/(4√(19/16))。这是精确代数例子，不是新增采样结果。

## 9. Hepta/HIA 接线

需要分别实现一次编码的typed Z0及唯一状态消费者；同一θ snapshot的联合forward、条件矩、STOP/control；连续局部Jacobian/VJP与离散概率导数；H2/H3的空间导数和参数credit；独立的条件矩、critic梯度、分支、实际费用和交付质量评估。

已解价值函数允许H3避免保存完整长轨迹反向图，仍需要真实局部导数。它不证明取消全部BP。近似actor/critic各自的误差不能由一次forward parity关闭。

现有HIA risk_weight7实际leaf对应ω类局部系数的一部分。概率系数A、局部VJP、credit传播及其误差需要各自的shape、内存、浮点和收费合同与实际资格。一枚叶的资格不会自动扩张到整个模型。

该构造允许文本离散事件与图像/音频/视频连续状态共同训练；历史四种不同任务仍须形成明确的共同语义benchmark。数学精确条件期望不是尚未标定的真实模型条件律。

## 10. Merton类比的位置

可借用Merton问题的动态状态、反馈控制、预算/停止和价值递推结构；输出组合控制a影响完整生成核与费用。生成状态并不自动满足金融财富的self-financing条件，输出质量也不是外生可交易收益。实际需要求解的是第1节明确的受控联合生成系统。

递归NDU的风险权重与全局credit由该系统导出，连接encoder、主体和decoder；内层控制可解不使外层非凸参数问题自动全局最优。与R359有限状态结果合并，本稿给出连续初态、离散输出law和有限时域动态控制的一条条件数学接口。实现与实验需同时核对质量、费用及全部正负对照。
