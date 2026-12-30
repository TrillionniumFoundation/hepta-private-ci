# 固定 initial-G+ 模型的全参数盒严格单调与唯一最优顶点

## 0. 对象、结论和证据边界

本稿独立研究冻结 d2be / f5fc26 模型的同一数学目标

\[
U^*(\theta)=G^+_{1/2,1/4}(\nu_\theta,V^*_{2,\theta}),
\qquad \theta\in[-1,1]^3.
\]

四状态、十个 denominator-two kernel-mixture 动作、固定 Stop/费用/reset、三个 reset rank 及初始 law 全部保持原定义。本稿不是普通 paid J、真实 encoder/world law、真正同时输出的 coupled portfolio 或受限 neural actor 类的全局定理。每个 rank 内仍是有折扣的无限 flow 固定点；rank 限制 reset 次数，不是有限物理时域。

**定理。** 对任意盒内 \(\theta,\theta+t e_j\)，其中 \(t\ge0\)，有

\[
U^*(\theta+t e_j)-U^*(\theta)\ge\kappa_jt,
\]
\[
\boxed{\kappa_0=\frac{1949}{1600000},\quad
\kappa_1=\frac{23181169}{5085728000000},\quad
\kappa_2=\frac{192644728020177}{195267584000000000}.}
\]

三者严格为正。因此实数盒上唯一最优参数为 \(\theta^\star=(1,1,1)\)，且

\[
U^*(1,1,1)-U^*(\theta)\ge
\sum_{j=0}^2\kappa_j(1-\theta_j).
\tag{1}
\]

同一点也属于原 Q20 网格，故是该网格的唯一最优参数。结论不依赖保存的 baseline 梯度、有限差分或 129 个搜索点；下文先证明所有 \(\theta\) 的结构，再作有限比较。最优策略可并列、切换，不假定其参数导数存在。

原 BB 的 `POINT_BUDGET / BUDGET_HOLD`、旧 gap 和原 `exact_global_optimum_claimed=false` 保持原字。新定理单列，不能回写旧运行。这里只完成证明、源对应与有限有理常数核算；新 reader / G / root / DP / FD / 科学端点均未执行。已保存顶点的可部署误差需按第 10 节另核，不能把参数最优自动说成保存策略精确最优。

## 1. 完整源定义

以冻结 `source/ig_model.py`、`source/ig_math.py`、`source/ig_initial.py` 为定义；完整 bytes/SHA 在 `SOURCE_READSET.json`，原字副本在 `provenance/source/`。原全盒 Lipschitz 证明见同包 `provenance/global_box_THEORY_ZH.original.md`，本稿也给出所用常数的推导。

状态编号与 Walsh 特征固定为

\[
s=0,1,2,3:\quad (-1,-1,1),(1,-1,-1),(-1,1,-1),(1,1,1).
\]

对模态 \(m\) 的系数 \((a,b,c,\sigma,\tau,\chi)\)：

| 模态 | a | b | c | σ | τ | χ |
|---|---:|---:|---:|---:|---:|---:|
| text | 4 | 1 | 1 | 1 | 1 | 1 |
| audio | 1 | 4 | −1 | −1 | 1 | −1 |
| image | −2 | 1 | 2 | 1 | −1 | −1 |
| video | 1 | −2 | −2 | −1 | −1 | 1 |

\[
A=a+x_s+\theta_0+\sigma\theta_1,\quad
B=b+y_s+\theta_1+\tau\theta_2,\quad
C_m=c+\theta_2+\chi\theta_0,
\]
\[
K_\theta(s,m,i)=\frac14+
\frac{A x_i+B y_i+C_m x_iy_i}{64},\qquad
\nu_\theta(i)=\frac14+
\frac{\theta_0x_i+\theta_1y_i+\theta_2x_iy_i}{32}.
\tag{2}
\]

动作 \(a\) 为四个非负半整数份额且和为 1，十个动作包含四纯模态。law 与费用为

\[
p_{s,a,\theta}=\sum_m a_mK_\theta(s,m),\quad
f_a=\sum_m a_m(51+m)/1000.
\]

\(h=1/2,\beta=1/4,\alpha=3/2,\gamma=2/3\)。Stop 向量为 \((-1,-2/5,-3/5,0)\)，reset 目的地为 \((2,3,0,0)\)，费用 \(r=1/25\)。rank \(k>0\) 可 reset 到 \(k-1\)，flow 保持 rank。其完整 Bellman 方程为

\[
V_{k,\theta}(s)=\max\left\{S_s,
\max_a\gamma[G^+(p_{s,a,\theta},V_{k,\theta})-f_a],
V_{k-1,\theta}(d_s)-r\ (k>0)\right\}.
\tag{3}
\]

较低 rank 固定后，式 (3) 是同 rank 的 \(\gamma\) 收缩。以下 \(V\) 均指完整合法动作的唯一最优值，不是任意固定策略值。

## 2. 全盒 law、值域与导数：不使用待证单调性

### 2.1 全参数盒正概率

式 (2) 的 affine 极值可在实数盒直接取符号。固定 next state \((x,y,xy)\) 后，\(64K\) 跨全部 current states 和 \(\theta\) 的最小值为

\[
14+ax+by+cxy-|x+\chi xy|-|\sigma x+y|-|\tau y+xy|.
\]

四模态、四 next states 的完整值为

| 模态 | next 0 | next 1 | next 2 | next 3 |
|---|---:|---:|---:|---:|
| text | 8 | 14 | 8 | 14 |
| audio | 6 | 6 | 16 | 16 |
| image | 11 | 7 | 13 | 13 |
| video | 11 | 17 | 7 | 9 |

因此每个纯模态、每个 mixture、每条参数线段均有 \(p_i\ge6/64>1/32\)。Walsh 列和为零给出精确归一化；\(\nu_i\ge5/32\)。这不是只对已采样点调用 `make_model` 的 guard。

### 2.2 最优值的小共同盒

这里 G+ 是原概率约束版本，而非在不单调域盲用 G0。对正 p，它的全局形式可写为
\[
\min_{q\ge0,\,\sum q_i=1,\,\chi^2(q\Vert p)\le\beta^2h}
\left\{q\cdot v+\beta h\left(1-\sqrt{1-\chi^2(q\Vert p)/(\beta^2h)}\right)\right\},
\quad \chi^2(q\Vert p)=\sum_i(q_i-p_i)^2/p_i.
\]
可行 q 与 v 无关且均为概率，所以这个最小值全局单调、现金可加、1-Lipschitz，并对常量给原常量。此处不先假设 θ 的任何单调性。

令 \(C=51/500=f_{\min}/(\alpha-1)\)。G+ 的全局单调、现金可加与常量一致性给出
\(\gamma[G^+(p,-C)-f_{\min}]=-C\)。最低费纯 text 在每个状态/rank 都合法。零向量处所有 flow 为负，Stop≤0，且 lower rank≤0 时 reset 为负。逐 rank 收缩得到

\[
-C\le V_{k,\theta}(s)\le0.
\tag{4}
\]

此盒不能用于任意固定策略；原固定策略的 \([-1-k/25,0]\) 盒不变。后续只在完整控制最优值及其线段使用 (4)。

### 2.3 完整支持与 law/value 灵敏度

对 \(v\in[-C,0]^4\)，记 \(\mu=p\cdot v\)、\(s=\sqrt{1+\operatorname{Var}_p(v)/h}\ge1\)。原 G+ 的完整支持 KKT 分支给出

\[
G^+(p,v)=\mu-h\beta(s-1),\quad
q_i=\partial_{v_i}G^+=p_i[1-\beta(v_i-\mu)/s].
\tag{5}
\]

\(\beta C=51/2000<1\) 保证 \(q_i\ge mp_i>0\)、\(\sum q_i=1\)，其中

\[
m=1-\beta C=1949/2000,\qquad M=1+\beta C=2051/2000.
\]

完整支持分支可直接核全局 KKT：候选 q 的 χ² 为 \(\beta^2\operatorname{Var}/s^2<\beta^2h\)，根式剩余为 1/s。对 q 的目标梯度每一分量均为 μ；费用对 q 凸、候选严格可行，所以它是约束全局最小，代回恰得 (5)。方差为零时 q=p，同样满足。因而这里没有以未经检查的局部求根替代完整概率约束问题。

因此没有未检查的 active-support 换支；根式 radicand≥1，方差为零处也光滑。对零和 law 切向可取

\[
g_i=v_i-\frac{\beta(v_i-\mu)^2}{2s},\qquad
g_i-g_j=(v_i-v_j)\left[1-\frac{\beta(v_i+v_j-2\mu)}{2s}\right].
\tag{6}
\]

方括号在 \([m,M]\)。故 \(g\) 保持 \(v\) 的次序，且每个差的绝对值≤\(M|v_i-v_j|\)。另由 \(\operatorname{osc}(g)\le C+\beta C^2/2\) 与零和切向，得到

\[
|G^+(p,v)-G^+(p',v)|\le L_p\|p-p'\|_1,
\qquad L_p=206601/4000000.
\tag{7}
\]

值变量上为单调、1-Lipschitz。式 (5)–(7) 在所有所需值/law 线段上成立。

## 3. 四纯动作足够：没有偷换十动作目标

固定 \(v\)，\(\operatorname{Var}_p(v)=p\cdot v^2-(p\cdot v)^2\) 对 law 凹；平方根递增且凹。因此式 (5) 的 G 对 law 凸。于是

\[
G^+(\textstyle\sum_ma_mK_m,v)-\sum_ma_mf_m
\le\sum_ma_m[G^+(K_m,v)-f_m]
\le\max_m[G^+(K_m,v)-f_m].
\tag{8}
\]

四纯动作本来就在十动作中，故完整 flow max **精确等于**四纯动作 max。并列 mixture 可以仍是最优，但至少存在纯最优动作。下文只需选择一个纯最大动作，不要求唯一。旧代码/动作集不修改。

## 4. 所有参数下的 reset 分类与值次序

### 4.1 两个 free states 的 reset 总是严格无效

状态 3 的 Stop=0，而所有其他分支≤0，故 \(V_{k,\theta}(3)=0\)。其余三状态由 (3)、G≤max v≤0 得

\[
V_{k,\theta}(s)\le-\gamma f_{\min}=-17/500,\quad s=0,1,2.
\tag{9}
\]

状态 0、2 的 Stop 低于 −C，不活动。相同动作在 current state 2 与 0 的 law 差为 \((y_i/32)_i\)，L1 范数为 1/8。由 (7)，两处 flow max 的差≤

\[
A:=\gamma L_p/8=68867/16000000<r.
\tag{10}
\]

令 \(D_k=|V_{k,\theta}(2)-V_{k,\theta}(0)|\)。rank0 无 reset，故 \(D_0\le A\)。高 rank 两 reset 候选为 \(V_{k-1}(2)-r\) 与 \(V_{k-1}(0)-r\)，故 max 的非扩张性给
\(D_k\le\max(A,D_{k-1})\le A\)。

允许更多 reset 不减少值：由 rank0 的可行动作包含关系，再对 lower-rank 值与同 rank 收缩比较归纳，\(V_k\ge V_{k-1}\)。所以

\[
V_{k-1}(2)-r\le V_{k-1}(0)+A-r<V_{k-1}(0)\le V_k(0),
\]

状态 2 同理。故状态 0、2 的 reset 在全部参数、全部正 rank 始终严格劣于最优值。这一步先于且不依赖 θ 单调性。

### 4.2 状态 1 必 reset；rank≥1 饱和

current state 1 或 2 有 \(x_s+y_s=0\)，next=3 的纯模态概率全盒上界依次为
\(7/16,11/32,19/64,15/64\)；state0 更低。mixture 亦≤7/16。结合 (9)，这些 current states 的任意 flow 候选≤

\[
\gamma[-(17/500)(9/16)-51/1000]=-187/4000<-r.
\tag{11}
\]

对 rank≥1，state1 reset 到 state3 得 −r，严格胜过 flow 与 Stop，故 \(V_k(1)=-r\)。state0、2 只剩 flow，state3=0。因此所有 rank≥1 都满足同一个两自由分量的收缩方程，得到 **整个向量** \(V_{k,\theta}=V_{1,\theta}\)（\(k\ge1\)）。这不是 state1 与 state2 的值相等。

### 4.3 参数无关的值序

在 reduced iteration 中固定 \(v_1=-r,v_3=0\)，取初始 \(v_0=v_2=-C\)。若 \(v_2\ge v_0\)，state0→state2 的 law 改变为各 1/32 的质量转移 0→2、1→3。由 (6) 积分，每个相同纯动作的 state2 flow≥state0 flow。max 保序，因此该闭锥被 reduced 收缩迭代保持。其极限满足

\[
V_0\le V_2<-r=V_1<0=V_3,
\qquad 0\le V_2-V_0\le A.
\tag{12}
\]

严格 \(V_2<-r\) 使用 (11)，不是采样的 action/value 次序。此后 \(V_0,V_2\) 是 state 下标，rank 均为≥1 的共同向量。

## 5. 自由分量的有效导数质量

记自由集合 \(F=\{0,2\}\)，\(t=p_0+p_2\)。对任意 (4) 内的值线段，

\[
q_F=t+\frac{\beta t(1-t)}s(\mu_{F^c}-\mu_F)
\le\phi(t):=t+\beta Ct(1-t).
\tag{13}
\]

\(\phi'\ge m>0\)。初始 law 的 \(t=1/2-\theta_0/16\le9/16\)。free current states 均 \(x_s=-1\)，audio/video 的 \(A=\theta_0-\theta_1\ge-2\)，故其 \(t=1/2-A/32\le9/16\)；全部纯动作则 \(A\ge-5\)，故 \(t\le21/32\)。因此

\[
Q_-:=\phi(9/16)=291213/512000,\quad
Q_{\rm all}:=\phi(21/32)=1355781/2048000.
\tag{14}
\]

对初始值改变、audio/video 的 flow 值改变使用 \(Q_-\)；对全部 flow 使用 \(Q_{\rm all}\)。这种分组质量界比简单乘 \(M t\) 更紧，是下文第二坐标正性所需的具体条件。

## 6. Law 坐标方向的完整转移表

由 (2) 逐项求导，每单位 θ 的非零列恰为以下源→目的的质量转移，质量为 1/32；表不依赖 current state。

| 模态 | θ0 | θ1 | θ2 |
|---|---|---|---|
| text | 2→3 | 0→3 | 1→3 |
| audio | 0→1 | 1→2 | 1→3 |
| image | 0→1 | 0→3 | 2→0 |
| video | 2→3 | 1→2 | 2→0 |

初始 law 的三方向导数分别为

\[
\partial_0G=(g_1-g_0+g_3-g_2)/32,
\quad\partial_1G=(g_2-g_0+g_3-g_1)/32,
\quad\partial_2G=(g_0-g_2+g_3-g_1)/32.
\tag{15}
\]

### 6.1 第一坐标

由 (12)，θ0 所有 flow 转移均向更高值。对 \(\theta'=\theta+t e_0\)，将旧 V 代入新 reduced 算子得 \(T_{\theta'}V\ge V\)；单调收缩比较推出 \(V_{\theta'}\ge V_\theta\)。而在旧固定 V 上，初始 law 变化的 (15) 至少为 \(mr/32\)：\(V_1-V_0\ge0\)、\(V_3-V_2\ge r\)。所以有限差值满足
\(U^*(\theta')-U^*(\theta)\ge(mr/32)t=\kappa_0t\)。

## 7. 覆盖动作切换/并列的有限损失引理

对 j=1 或 2，令旧、新 reduced 最优向量为 V、W，且
\(D=\max(0,\max_{s\in F}(V_s-W_s))\)。非自由分量完全相同。若 D>0，在达到 D 的状态选一个旧 flow **纯**最大动作 a，存在性由 (8) 保证。新 max 至少为同动作的新分支，故

\[
D\le\gamma\{G(p_\theta^a,V)-G(p_{\theta'}^a,V)}
+\gamma\{G(p_{\theta'}^a,V)-G(p_{\theta'}^a,W)\}.
\tag{16}
\]

若该动作的 law 方向在旧 V 上非负，第一项≤0；第二项≤γD，矛盾。因此只有表中可能负的动作会决定 D。若这类动作的 law 损失≤\(\ell_jt\)，且沿 V→W 的自由导数质量≤Q_j，则

\[
D\le\gamma\ell_jt+\gamma Q_jD,
\qquad D\le\frac{\gamma\ell_j}{1-\gamma Q_j}t.
\tag{17}
\]

式 (16) 只选旧点一个最大动作；无需沿参数路径选择或求导最优策略。即使其他 free 分量上升，\(q\ge0\) 仍给第二项≤\(\gamma Q_jD\)。V→W 全线段在共同值盒内，故 (13) 有效。所有盒边界用盒内有限单向差值，非可微点与 tie 不产生遗漏。

## 8. 第二、第三坐标的严格正下界

### 8.1 θ1

可能负的动作只有 audio/video 的 1→2，(6)、(12) 给 law 损失率
\(\ell_1=M(C-r)/32\)。此两动作满足 \(Q_1=Q_-\)。初始 law 的直接增益由 (15) 至少为 \(mr/32\)。在新 ν 下改变 V→W，最大损失≤\(Q_-D\)。因此

\[
\kappa_1=\frac{mr}{32}
-Q_-\frac{\gamma M(C-r)}{32(1-\gamma Q_-)}
=\frac{23181169}{5085728000000}>0.
\tag{18}
\]

### 8.2 θ2

可能负的动作是 image/video 的 2→0，law 损失率≤\(\ell_2=MA/32\)。可用统一 \(Q_2=Q_{\rm all}\)。初始 law 的直接增益至少为 \((mr-MA)/32\)，而值改变损失仍≤\(Q_-D\)。于是

\[
\kappa_2=\frac{mr-MA}{32}
-Q_-\frac{\gamma MA}{32(1-\gamma Q_{\rm all})}
=\frac{192644728020177}{195267584000000000}>0.
\tag{19}
\]

所有分母为正：\(1-\gamma Q_-=158929/256000\)，\(1-\gamma Q_{\rm all}=572073/1024000\)。分式化简和正性仅需整数/Fraction 运算；没有新平方根、G、DP、梯度或科学端点调用。独立的 `source/check_constants.py` 给完整有限核查式，作者只做 AST，未调用该文件。

## 9. 全盒唯一最优与不成立的扩展

依次提高三个坐标，把 (18)、(19) 与第一坐标比较相加，得到 (1)。常数与 θ、动作选择、rank 无关，故结论覆盖闭盒所有实数点，不依赖有限采样。保存 BB 最好点恰为 111 仅是可连接的既有观测，**不在证明链中**。

以下任何改变均须重证：缺少四纯动作、非线性份额费、共同噪声的真正同时输出、改变 kernel 特征或系数、参数化费用/reset、剩余现金使最便宜 flow 非处处可行、初始 ν 改成其他 encoder、非矩形/受限反馈策略类、G+ 改成普通 raw paid CE。尤其 θ2 的 flow 部分确有向低值转移，本证明不能删掉初始 ν 的正贡献或宣称每个 state value 对每个 θ 都单调。

## 10. 与已有顶点保存值的有限连接

设原完整保存点 P008 的同一 θ111 上，经独立纯保存关系核查，自己的可行策略 π 及完整控制给出

\[
\ell_{111}^{\pi}\le U^{\pi}(111)\le U^*(111)\le u_{111}^{*}.
\]

则本定理推出原真实共享 θ 数学盒上的有限可部署保证

\[
0\le\sup_{\theta\in[-1,1]^3}U^*(\theta)-U^{\pi}(111)
\le u_{111}^{*}-\ell_{111}^{\pi}.
\tag{20}
\]

上端必须是 `control.optimal.U_interval[1]`，下端必须是 **该点自己** `control.deployed.U_interval[0]`，不能用另一个最优 lower 代替可部署值。所有 rank 的完整 upper 不等式、该策略的 own lower 不等式、同 θ law、初始 G+ 平方关系和完整原档/成员身份须核实。可以不重演原收敛轨迹，不可因此声称验证了未保存迭代。

`SAVED_VERTEX_CONTRACT_ZH.md` 给出逐项有限核查合同；后续 source reader 不导入 producer，不求根、消元、优化或迭代。历史 129 点搜索终态不改。若保存核验未完成，(20) 只是一条带明确前提的连接；定理 (1) 本身不依赖此实际前提。旧 BB reader 的 tuple/list 实际失败另保留，不能由本稿抹除。

## 11. 依赖顺序与审阅入口

完整无循环顺序为：原 affine 正 law → 最优值共同盒与完整支持 → law Lipschitz/凸性 → 四纯最大化 → state0/2 的全 rank 小差 → reset0/2 严格无效 → state1 必 reset 与 rank 饱和 → free 值序 → 坐标转移表与自由 q 质量界 → 有限损失引理 → 三个正 κ → 唯一顶点。未使用任何实际数值梯度来证明中间结构。

通用矩形 θ-vertex 上界与中心残差上解另见 `RECTANGULAR_RESIDUAL_BOUND_ZH.md`；它们在本模型虽不再是证明全局参数最优所必需，仍提供不依赖坐标单调的安全 BB 接口。矩形上界允许状态/动作各自选 θvertex，必须标为松弛，不能当原共享 θ 可部署值。
