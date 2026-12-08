# 正即时效用的两步 harmonic 递归：完整生成图的一阶梯度

本附录证明一个明确的固定动作、固定正偏好模型，并给出完全独立的有限分布
参考验证。它不修改已通过的 harmonic-root-qualification-v1，不调用神经网络、
optimizer 或新的 TRAIN/DEV/TEST；不把有限树的结论外推为一般神经网络全局
最优、连续时间时钟、已校准 critic 或动态 portfolio 的实证收益。

递归 harmonic 偏好、有限 Bellman 模型和 Russian roulette 去偏方法已有研究。
本次增量是将正即时效用引入真实 sampled-Hepta 接口所需要的“一个共享前缀、
条件独立叶子、完整前缀梯度一次、独立根归一化”条件写完整，并独立核对这些
条件的可执行代数。母项目原非 entropic profile 仍是约定的 harmonic 定义。

## 1. 明确目标、状态与信息

固定参数 \(\theta\)、公开输入、评分目标、两个动作 \(a_0,a_1\)，完整前缀
\(S_1\) 来自第一步生成；每个叶子必须从同一个已经实现的完整 \(S_1\) 独立
启动第二步。完整状态包括被原生转移核读取的 content、shared、slots、
电位、adaptation、event、feedback 和修订计数，而不仅是一个输出向量。
微分时还保留共享前缀的计算图；审计时保存的 detached 副本不替代 live graph。

以 \(\mathcal F_1\) 表示完整前缀的历史。叶子的随机创新在条件于
\(\mathcal F_1\) 后相互独立。条件值可以是 \(S_1\) 的函数，但计算图的
切向量还依赖所实现的前缀路径，因此证明不把“知道状态值”误当成“知道其
对参数的导数”。

末端真实量化媒体的固定评分取

\[
G=1+k(Y_2,y_*)\in[1,2],\qquad X=G^{-1}\in[1/2,1].
\]

文字 Rao–Blackwell 化取的是 \(E_{\rm text}[1/G\mid\text{非文字叶子}]\)，
不是 \(1/E_{\rm text}[G]\)。完整文字 law 下这个条件平均仍在同一区间，
其条件均值仍是 \(q_1=E[X\mid\mathcal F_1]\)。

固定 \(i_0=i_1=\beta_0=\beta_1=1/2\)，目标是

\[
U_1=\tfrac12+\tfrac1{2q_1},\quad
C(q_1)=U_1^{-1}=\frac{2q_1}{1+q_1},\quad
q_0=E[C(q_1)],\quad U_0=\tfrac12+\tfrac1{2q_0}.
\]

因此 \(C,q_0\in[2/3,1]\)、\(U_0\in[1,5/4]\)。这些正即时效用是预先
固定的偏好单位，不能事后作为平移负收益的补丁；实际资源约束另按原生调用
计量。这一小模型也没有自动处理一般动态随机偏好。

若所有即时效用均为零且只反复使用 harmonic 条件平均，倒数配合 tower
property 会把固定策略的多层递归展平。这里正即时效用使 \(C\) 非线性。
例如末端 \(G=1,2\) 各一半：在前缀已经揭示 \(G\) 时 \(U_0=11/10\)，
到末端才揭示时 \(U_0=13/12\)，差为 \(1/60\)。终值边际分布相同也不够。

## 2. 一般两层固定策略的条件导数和伴随

先允许正的 \(i_1,\beta_1\)，定义

\[
F(q,i,\beta)=\frac{q}{iq+\beta}=\frac1{i+\beta/q}.
\]

在分母严格正的区域，

\[
F_q=\frac{\beta}{(iq+\beta)^2},\qquad
F_i=-\frac{q^2}{(iq+\beta)^2},\qquad
F_\beta=-\frac{q}{(iq+\beta)^2}.
\]

令 \(L_0\) 为前缀混合转移表示中的 score；连续部分使用所选合法 transport。
假设针对所需函数类有有效的一阶恒等式

\[
\nabla_\theta E[\Phi_\theta(S_1)]
=E[D_\theta^{\rm path}\Phi_\theta(S_1)+\Phi_\theta(S_1)L_0].
\]

\(D^{\rm path}\) 包括函数对 \(\theta\) 的直接依赖和共享前缀的 Jacobian。
对原 sampled-Hepta，这个表示不是把整个 killed density 换成一个纯 LR；
原子 hit/survival mass 的 score 与 conditional-survivor transport 各司其职。
把完整连续密度硬改为纯 LR 可能没有有限二阶矩，前面的 critic 附录已给出
barrier 邻域反例。

记 \(\dot q_1,\dot i_1,\dot\beta_1\) 为沿同一前缀切向量的总导数，则

\[
\nabla q_0
=E[FL_0+F_q\dot q_1+F_i\dot i_1+F_\beta\dot\beta_1].
\]

根部允许参数化偏好时，

\[
\nabla U_0=\nabla i_0+q_0^{-1}\nabla\beta_0
-\beta_0 q_0^{-2}\nabla q_0.
\]

这说明冻结 \(q_1\) 的近似数值并直接对外层求导，会遗漏条件值对参数及前缀
状态的导数。value calibration 本身不能补上这些项。

另一种同义的伴随写法是令 \(H_1=q_1^{-1}\)、\(A_0=\beta_0q_0^{-2}\)。
根的前缀 score 系数为 \(-A_0/U_1\)，节点即时效用与折扣的伴随为

\[
\frac{A_0}{U_1^2}\bigl(\dot i_1+H_1\dot\beta_1\bigr),
\]

叶子的 reciprocal 条件均值导数系数为

\[
-\frac{A_0\beta_1H_1^2}{U_1^2}\dot q_1.
\]

若末端 \(G\) 本身有光滑路径导数，其直接项乘以
\(A_0\beta_1H_1^2/(U_1^2G^2)\)，符号为正；叶子 law 的 score 项另计。
本附录后续固定全部 \(i,\beta=1/2\)，因此偏好本身没有可训练项。

这些等式要求有效的条件转移导数与可积性；仅看到有限样本的有限梯度，不能
据此宣称整个神经参数空间都满足条件。

## 3. 有界且精确的内层随机值桥

给定一个前缀，令 \(C_j\in[1/2,1]\) 为条件 iid 叶子 reciprocal 样本，
\(E[C_j\mid\mathcal F_1]=q_1\)。令 \(N\ge1\) 独立于完整前缀和所有叶子，
且 \(P(N\ge n)=2^{-(n-1)}\)。定义

\[
P_n=\prod_{j=1}^n(1-C_j),\qquad
\widehat C=1-\frac12\sum_{n=1}^N P_n.
\]

由于 \(0\le P_n\le2^{-n}\)，有 \(1/2\le\widehat C\le1\)。非负级数允许
交换求和与期望，故

\[
E[\widehat C\mid\mathcal F_1]
=1-\sum_{n\ge1}\left(\frac{1-q_1}{2}\right)^n
=\frac{2q_1}{1+q_1}.
\]

这是一个真正的条件值去偏接口；先估计 \(q_1\)，再直接取倒数或代入
\(C(\widehat q_1)\)，通常不是同一个无偏接口。

它几乎处处有限且 \(E[N]=2\)，没有确定的样本数上界。deadline 后只保留
完成的树、拒绝较慢的树或重抽 \(N\)，都会改变实际保留样本 law，不能继续
使用上面的精确无偏结论。

精确二阶矩也可不用蒙特卡洛计算。令 \(B=1-C_1\)，
\(\alpha=E[B]\)、\(\gamma=E[B^2]\)，\(T=\sum_{n=1}^N P_n\)。
记忆无关性给 \(T\overset d=B(1+I T')\)，其中 \(I\) 是独立公平 Bernoulli，
\(T'\) 是独立同分布副本。因此

\[
m_T=\frac{\alpha}{1-\alpha/2},\qquad
s_T=\frac{\gamma(1+m_T)}{1-\gamma/2},\qquad
\operatorname{Var}(\widehat C)=\frac{s_T-m_T^2}{4}.
\]

有限参考对两个非退化叶子分布逐一核对了这两个固定点方程。

## 4. 共享前缀与叶子的一阶 surrogate

对于一个已经实现的有限 \(N\)，有

\[
w_j=\frac{\partial\widehat C}{\partial C_j}
=\frac12\sum_{n=j}^N\prod_{\ell\le n,\ell\ne j}(1-C_\ell).
\]

这个权重不包含自己的叶子，\(0\le w_j\le2^{1-j}\)，
\(\sum_jw_j\le2\)。实现时使用 leave-one-out 乘积；不能通过
\(P_n/(1-C_j)\) 计算，因为 \(C_j=1\) 属于合法正值域。

条件于前缀、\(N\) 和其他所有叶子的创新，\(w_j\) 与本叶子的随机创新独立，
并且 \(\widehat C=w_jC_j+b_j\)，其中 \(b_j\) 也不依赖本叶子。因此该叶子
的 full-return score 可用 \(w_jC_j\) 加权：被删去的 \(b_j\) 是合法条件
baseline。这里依赖的是条件独立性；不能简单声称任意未来值都可作 baseline。

设 \(S_j\) 是已经正确的叶子 surrogate：它包括 canonical/text 的直接导数、
同一个 raw Gaussian 的 CV、该叶子的 hit log-mass score，以及其
conditional-survivor transport。\(S_j\) 不包含第一步 prefix score。
令 \(L_{\rm prefix}\) 是第一步的完整 native-H log-mass。正确组合为

\[
S_{\rm tree}=\widehat C
+\sum_j\operatorname{sg}(w_j)(S_j-C_j)
+\operatorname{sg}(\widehat C)L_{\rm prefix}.
\]

一阶证明分为三项：

1. 多项式本体的导数给出 \(\sum_jw_j\nabla C_j\)，包括所有叶子共同依赖的
   前缀路径、encoder、第一步 core 和 decoder 的路径导数。
2. 叶子修正给出 \(\sum_jw_j(\nabla S_j-\nabla C_j)\)，由条件独立性恢复
   每个叶子 law 的 score/CV 项。它们只包含 suffix-exclusive score。
3. 前缀随机 law 的导数由整个递归回报 \(\widehat C\) 加权，而且只出现一次。

所以在可交换导数与条件期望的条件下，此表达估计 \(\nabla q_0\)。保留共享
prefix graph 与完整 prefix score 是不同的要求，缺一个都会丢项。

不能一般地把 prefix 的系数换成 \(\sum_jw_jC_j\)，也不能让每个 \(S_j\)
重复带入 prefix score。但要保留边界例外：一项 \(J=1\) 时
\(\widehat C=1/2+C_1/2\)，上述替换恰好只删去常数合法 baseline。参考验证
明确识别该例外，并在非线性的 \(J=2,\ldots,7\) 给出偏差，而非声称所有
情形都必然有偏。

\(\operatorname{sg}(w_j)\) 也不是可省略的装饰。取固定公平叶子 law、
两叶均 \(C_j=3/4+\theta\)，确定两项多项式。正确路径导数为 \(5/8\)。
若叶 surrogate 的数值含 \(C_j\log(1/2)\)，而修正系数的权重也被微分，
会额外出现 \(3\log 2/8\)。这在参考中由独立 Dual 运算实际核对。

值有界不自动使全图导数有界。一个可用的充分矩条件是：给定完整前缀，
每个合法叶导数估计 \(D_j\) 的二阶矩一致不超过 \(M_D\)，且 root score
及需要的 prefix transport 有有限二阶矩。利用 own-leaf 独立性和
\(E[\sum_jw_j\mid\mathcal F_1]=C'(q_1)\le8/9\)，

\[
E\left[\left\|\sum_jw_jD_j\right\|^2\middle|\mathcal F_1\right]
\le2E\left[\sum_jw_j\|D_j\|^2\middle|\mathcal F_1\right]
\le\frac{16}{9}M_D.
\]

这给出一个充分条件，不是对真实 Hepta 全参数空间已证明的矩界。prefix score
与叶子部分相加后也不能由某一个分量的方差下降推出总方差下降。

## 5. 三种有限 law 和明确的偏差

取确定整数 \(J\ge1\)。下列两个合法有限方案均有条件均值
\(C_J(q)=1-\sum_{n=1}^J((1-q)/2)^n\)，但样本 law 与资源成本不同。

| 方案 | 单个树样本 | 叶子数 | 样本下界 |
|---|---|---:|---:|
| 确定多项式 | \(1-\sum_{n=1}^J2^{-n}P_n\) | \(J\) | \(2/3+1/(3\,4^J)\) |
| capped roulette | \(1-\tfrac12\sum_{n=1}^{\min(N,J)}P_n\) | \(\min(N,J)\) | \(1/2+2^{-(J+1)}\) |

capped 方案有 \(E[\min(N,J)]=2(1-2^{-J})\)。确定多项式是对额外随机
长度做 Rao–Blackwell 后的版本；对预先画好的同一组 \(J\) 叶子，其值方差
不超过 capped 方案。不能直接令 \(N\equiv J\) 却继续保留全部项 \(1/2\)
系数，这会得到另一个通常错误的目标。

令 \(r=(1-q)/2\le1/4\)。精确尾为

\[
0\le C_J(q)-C(q)=\frac{r^{J+1}}{1-r}\le\frac1{3\,4^J},
\]
\[
0\le1-\frac{C'_J(q)}{C'(q)}
=r^J[(J+1)-Jr]\le\frac{3J+4}{4^{J+1}}.
\]

尾函数在 \(r\in[0,1/4]\) 单调增加，后一项的导数为
\(J(J+1)r^{J-1}(1-r)\ge0\)。\(J=12\) 的两个界分别是
\(1/50331648\) 和 \(40/67108864\)。

相同完整 surrogate、只改变实际多项式与其正确权重，估计的是
\(\nabla q_{0,J}\)，其中 \(q_{0,J}=E[C_J(q_1)]\)。有

\[
q_{0,J}\ge q_0,\quad
0\le U_0-U_{0,J}
=\frac{q_{0,J}-q_0}{2q_0q_{0,J}}
\le\frac{3}{8\,4^J}.
\]

这不是精确内层 harmonic operator。更小的数值尾也不能改变此语义。

## 6. 根归一化：独立必须包括整个前缀

获得合法 \(D_{0,J}\) 后，根梯度还需 \(q_{0,J}^{-2}\)。独立 NORMALIZER
样本必须是重新生成完整前缀及其条件叶子的独立树，不只是从 D 的已有前缀
再调用不同的叶子 RNG。

具体反例：前缀 A/B 各一半，对应确定条件值 \(C_A=2/3,C_B=1\)；对前缀
概率求导，score 估计 \(D=C\,L_0\) 分别为 \(4/3,-2\)，均值为 \(-1/3\)。
取一项根系数 \(A_1=3-2C\)，其值为 \(5/3,1\)。独立前缀给
\(E[-A_1D/2]=2/9\)；共享前缀给 \(-1/18\)，连方向都反了。条件叶子即使
各自有不同的 RNG，也无法修复这个共享前缀相关性。

精确无偏的理论路径可复用已证明的独立 randomized Neumann 正估计器：
以精确 \(\widehat C\in[1/2,1]\) 为 root 样本，取
\(P(N_0\ge n)=2^{-n}\)，

\[
A_0=\sum_{n=0}^{N_0}(n+1)\,2^n
\prod_{j=1}^n(1-\widehat C_j).
\]

则 \(E[A_0]=q_0^{-2}\)；在旧 normalizer 附录的矩条件及与 D 完整独立条件下，
\(-A_0D_0/2\) 是精确目标的一阶无偏估计。此方案具有无界随机工作量，不提供
确定的硬 deadline。这里没有实际执行该无限支持模式。

有限 \(K=12\) 的可执行版本则取

\[
A_K=\sum_{n=0}^{K}(n+1)\prod_{j=1}^n(1-\widehat C_{J,j}),
\quad
T_K(q)=E[A_K]=\sum_{n=0}^{K}(n+1)(1-q)^n.
\]

因为 \(q_{0,J}\ge2/3\)，

\[
0\le1-q_{0,J}^2 T_{12}(q_{0,J})
\le\frac{29}{3^{14}}=\frac{29}{4782969}.
\]

这里的强化界来自条件均值 \(q_{0,J}\) 的范围；不能把 capped 样本自身的
下界错误地写成 \(2/3\)。

在 D 合法且与 A 独立的 ideal-law 条件下，

\[
E[-A_KD_{0,J}/2]=
\nabla_\theta\left[\frac12+\frac12
\sum_{n=0}^{K+1}(1-q_{0,J})^n\right].
\]

因此要同时区分精确递归目标 \(U_0\)、只近似内层的 \(U_{0,J}\)，以及有限
系数对应的 primitive \(U_{0,J,K}\)。最后一个不是常数保持的 harmonic CE，
不能不改 profile 就替代每层 continuation。对当前均值范围，

\[
0\le U_{0,J}-U_{0,J,12}\le\frac1{4\,3^{13}}.
\]

整个数学参考实际核对了根部 \(1/2\) 符号和系数，而不是把第一版终值 H
的 \(-A_KD\) 直接搬过来。

## 7. 哪些完整梯度误差界成立

固定本附录的正偏好，令
\(\delta_J(q)=C_J(q)-C(q)\)、
\(\varepsilon_J=1/(3\,4^J)\)、
\(\eta_J=(3J+4)/4^{J+1}\)。
若前缀 score 与总条件导数可积，同一混合表示给

\[
\nabla q_{0,J}-\nabla q_0
=E[\delta_J(q_1)L_0+\delta'_J(q_1)\dot q_1].
\]

因此一个充分绝对界为

\[
B_J:=\|\nabla q_{0,J}-\nabla q_0\|
\le\varepsilon_J E\|L_0\|
+\frac89\eta_J E\|\dot q_1\|.
\]

再由 \(q_0,q_{0,J}\ge2/3\)，

\[
\|\nabla U_{0,J}-\nabla U_0\|
\le\frac98 B_J+\frac{27}{8}\varepsilon_J\|\nabla q_0\|.
\]

有限根系数另增加至多
\((29/3^{14})\|\nabla U_{0,J}\|\) 的理想均值误差。这些界明确要求真实
prefix/conditional 导数的可积控制，不是从仅有 value 校准推出来的。

不能普遍给出仅按 scalar 尾界缩放的相对 full-gradient 界。令前缀概率
\(p=1/2\)、\(q_A=3/4,q_B=7/8\)，取方向
\(\dot p=30/7,\dot q_A=1,\dot q_B=0\)。精确值中

\[
\dot p(C_A-C_B)=-16/49,\qquad
pC'_A\dot q_A=16/49,
\]

故 \(\dot q_0=0\)。但 \(J=12\) 的有限近似方向导数不为零。所有概率在
足够小的参数邻域内仍合法；这是实际可枚举二点叶子 law，而不是不合法的
负概率例子。有限参考用 Fraction 精确验证了这项消去和非零残差。

## 8. Critic 只作合法 baseline 时的边界

当前候选不需要学习 critic。若以后加入 critic：

- 本叶 score 的 baseline 可依赖公共条件、已经实现的完整前缀、独立随机长度
  和其他独立叶子；它须与本叶创新条件独立，并在 score 系数中 stop-gradient。
- 前缀 score 的 baseline 若只依赖前缀发生之前的可用信息，则利用
  \(E[L_0\mid\mathcal F_0]=0\) 合法。任意 \(b(S_1)\) 一般不满足这一条件。
- 若使用依赖前缀的 \(b(S_1)\) 作控制变量，必须补回其完整期望导数，包含
  路径和 score；不能仅以“critic 已冻结”作为省略导数的证明。
- 不得用一个值近似直接替换 \(q_1\) 的 total derivative，并继承本附录的
  完整生成图结论。需要另外证明 C1/adjoint 条件或无偏条件估计。

这些限制不禁止 actor/critic 训练；它们规定训练目标和梯度应如何对应。

## 9. 已执行的独立参考和实际实现边界

主要参考文件是 recursive_harmonic_two_step_reference_v2.py，305 行左右，
只使用 Python 标准库和 Fraction。结果保存在
recursive_harmonic_two_step_reference_v2_results.json。它实际完成：

- 两个前缀状态及二点叶子分布，\(J=1,\ldots,7\) 的 deterministic 和 capped
  完全穷举；均值与五个参数方向的梯度分别与独立 forward-mode Dual 计算一致。
- 五个方向包含 prefix law、两个 leaf law、共享 prefix transport 同时进入
  leaf probability 和 payoff、叶子直接路径；full-return leaf LR 与
  own-leaf weighted score 两种计算都一致。
- deterministic 与 capped 均值相同但值方差不同；前者不大于后者；实际长度
  均值准确等于 \(2(1-2^{-J})\)。
- 精确无限支持 roulette 的一、二阶矩固定点、权重和期望；没有将有限 cap
  伪装为无限支持穷举。
- \(C_j=1\) 合法端点、\(J=12\) 的值/导数尾、root \(K=12\) primitive、
  information timing、错误 prefix 权重、detach prefix、未 detach 权重、
  共享 prefix normalizer，以及真梯度消去的反例。

v2 的 source SHA256 为
1069ccd4e7da8347ad8dfa51568753a24331af3449bd58fcfd0e97dc77a2dc67，
result SHA256 为
d3e83f69299dd4ce4df72811aa64af72fcb11437806b287638012e261196c624。
本地实际执行约 0.63 秒，0 神经、0 随机、0 optimizer。原 v1 文件及结果保留，
不把 v2 执行冒充 v1 source。

真实 candidate 的下一门是按这些条件接入同一完整 sampled-Hepta prefix、
suffix-exclusive kernel score 和原实际媒体 codec，独立封存后验证 live graph、
coin/prefix/leaf RNG 隔离、target-only 重放、实际调用数及全部原始文件。
有限参考本身不执行真实 first-passage 核或 codec，也不证明其全部数值边界、
全图二阶矩、一般控制策略或训练收益已经解决。
