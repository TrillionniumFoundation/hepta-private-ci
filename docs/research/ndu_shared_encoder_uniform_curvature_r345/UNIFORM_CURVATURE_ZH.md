# 共享 encoder 固定两日期目标的统一强凹性复核

## 结论与约定

所提常数链在精确实数、固定 law 的两日期模型上成立，无需修改定理：

\[
-v^{\mathsf T}D_q^2V(q)v\ge2\mu\|v\|^2,\qquad \mu=\frac{97}{1225125}.
\]

这里 \(\mu\) 是二次余项常数，即
\(V(q')\le V(q)+DV(q)(q'-q)-\mu\|q'-q\|^2\)。
标准 Hessian 强凹模量为 \(2\mu=194/1225125\)。

本件对原 PUBLIC_INPUT 与证明常数完成 69 项精确有理核对；没有运行候选、quality curve、隐式根、优化、Torch、模型、数值参考或 H。以下证明对内层 20 个控制坐标成立，不推出外层 80 个神经参数的全局凹性或真实媒体质量优势。

## 原件与 schema

源包：Git blob 18d37de13bcca35c45d7986def90b80283c7268d，995591 bytes，SHA256 faa60e42cbd98350a981b537699b5b91e22529340a739c2a44d474d49e089739，53 成员。

PUBLIC_INPUT.json：5492 bytes，SHA256 aaf798b24d6b03b1e3b16c2a2df55dad2a8d1b173211f8ef825636b7729b19dc。schema 是 ndu.shared-encoder.public-input.v1，四行 public_0…public_3，前两行 train、后两行 eval，均是已公开的实验输入，不能称未接触 holdout。

保存 RESULT：573706 bytes，SHA256 2c7597edf3efe688639c9870dfd25f20b24d5032cb1e8aef7da08fd9f487bce2。本件核全文件身份，仅抽取 input/source before-after 作来源接合，不重新评价科学数值。SOURCE_FREEZE 为 11066 bytes、SHA256 c72823f1455891d0c227d08016fdae63e2afe92573eeb32ba38555440061d9b3。实际输入与原公开输入一致；本文采用的八个运行源码逐件匹配 actual 前后 pin。

data.feature_rows 只向网络送 public_observation 三维值；id、split、实现事件不进入 encoder。law、prices、targets、clock/risk 由固定 context 进入 Profile，不是可学习预测参数。

网络为 3→6 tanh 主干与两个 6→4 head。按名义实数小数解释，
\[
z_i=\tfrac12\sigma(r_i),\qquad
\alpha_i=\frac{1/5+(2/5)\sigma(a_i)}{3/2}.
\]
故名义区间 \([1/5,3/5]\) 指 \(\alpha L\)，不是 \(\alpha\)；后者为 \([2/15,2/5]\)。本定理使用更宽的 \(0<\alpha L\le5/8\) 和 \(0\le z\le1/2\)。浮点常量、sigmoid 与运算误差不自动包含在该实数解释中。

输入标签为 D0…D3/L0…L3，Profile.binding 展示标签为 D1…D4/L1…L4。计算数组始终前四 deadline、后四 late，未发生数值重排。本文统一取 \(j=0,\ldots,3\)；以后按标签字符串接合时应明确处理此编号差异。

## 1. 真实控制域与目标

固定 context 与 \((z,\alpha)\)，令
\[
Q=\{(x,y_0,\ldots,y_3)\in\mathbb R_+^{20}:
\mathbf1^\mathsf Tx+\mathbf1^\mathsf Ty_j\le1,\ j=0,\ldots,3\}.
\]
这正是 common.exact_feasibility 的约束，四条预算的 root 列系数都是 1；\(z\) 不扣 carry。\(Q\) 非空、紧、凸。

\(L_i=3/2\)，且
\(0\le x_i+y_{ji}\le\mathbf1^\mathsf Tx+\mathbf1^\mathsf Ty_j\le1\)，
所以第一状态 \(z+x\) 和所有末状态 \(z+x+y_j\) 全部属于 \([0,L]\)，覆盖整个可行域而非仅原解点。

写 \(c=\mathrm{price}\)，\((\Delta,\rho,\lambda,\beta)=(dt,discount,utility\_curvature,risk\_weight)\)，
\[
C_i(s)=\frac{1-e^{-\alpha_i s}}{1-e^{-\alpha_i L_i}},\quad
U_T(s)=-\sum_i(C_i(s_i)-T_i)^2,\quad
H(v)=(1+\Delta\rho)v+\Delta\lambda\log\cosh v,\quad h=H^{-1}.
\]
精确 law 为整数比 \(p_e=w_e/20\)。定义
\[
D_j=U_{T^D_j}(z+x),\qquad
B_j=h\!\left(U_{T^L_j}(z+x+y_j)-c^\mathsf Ty_j\right),
\]
\[
Y=(D_0,\ldots,D_3,B_0,\ldots,B_3),\quad
m=\sum_ep_eY_e,\quad S=\sqrt{1+\operatorname{Var}_p(Y)/\Delta},
\]
\[
F(Y)=m-\Delta\beta(S-1),\qquad V(q)=h(F(Y(q))-c^\mathsf Tx).
\]
这与 model._evaluate 的实数目标相同。源码 norm²/(scale+1) 实数代数值等于 \(S-1\)，不代表相应浮点算序逐字恒等。

late 只扣 \(c^\mathsf Ty_j\)，root 只扣一次共同早期 \(c^\mathsf Tx\)，不能将早期费用再次放入每个 child，也不能再对 price 乘一次 \(\Delta\)。原 Profile 明示初始化费位于该剩余预算模型之外；本证明不声称包含自然系统的 encoder/decoder 全计算费。

## 2. 原公开输入的精确界

对 \(C_i\in[0,1]\)，
\[
(C_i-T_i)^2\le\max\{T_i^2,(1-T_i)^2\}.
\]
因此所用 159/64 和 137/64 是 \(M(T)=\sum_i\max\{T_i^2,(1-T_i)^2\}\) 的行最大值，不是 \(\sum_iT_i^2\)。

69 项有理核对表明：四个 context 的 deadline 最大均为 159/64、late 最大均为 137/64、最大价格均为 5/16。全部 target 坐标在 \([0,1]\)。law 为八个正整数、和为 20、最小概率为 1/20；前四项质量均为 1/2。

| context | \(\Delta\) | \(\rho\) | \(\lambda\) | \(\beta\) |
|---|---:|---:|---:|---:|
| public_0 | 1/2 | 1/2 | 1/8 | 1/4 |
| public_1 | 1/4 | 3/4 | 1/4 | 1/4 |
| public_2 | 1/2 | 3/4 | 1/8 | 1/8 |
| public_3 | 1/4 | 1/2 | 1/4 | 1/4 |

因此共同条件是 \(0<\Delta\le1/2\)、\(0\le\lambda<\rho\le3/4\)、\(0\le\beta\le1/4\)、\(0\le c_i\le5/16\)。

## 3. Terminal 曲率

对 \(n\ge2\)，\(n!\ge2\cdot3^{n-2}\)（起始等号，其后每个新增因子至少 3）。故
\[
e^{5/8}\le1+\frac58+\frac{(5/8)^2}{2(1-(5/8)/3)}
=\frac{569}{304}<\frac{15}{8}.
\]
最后的差为 \(1/304\)。对 \(s\in[0,L]\)、\(\alpha L\le5/8\)，令 \(t=e^{-\alpha s}\)，则
\(t>8/15,\ 2t-1>1/15\)。

令 \(d=1-e^{-\alpha L}\)。逐坐标求导得
\[
C'=\alpha t/d,\quad C''=-\alpha^2t/d,\quad
-\frac{d^2[-(C-T)^2]}{ds^2}
=2(\alpha/d)^2t[2t-1+Td].
\]
\(T\ge0\) 时可丢弃 \(Td\)；\(1-e^{-u}\le u\) 给 \(\alpha/d\ge1/L=2/3\)。所以
\[
-D_s^2U_T\succeq2(2/3)^2(8/15)(1/15)I
=2\gamma I,\qquad\gamma=32/2025.
\]
四坐标无交叉项。界不需要 \(\alpha\) 的正下界。

## 4. 逆函数、值域与边际

令 \(A=1+\Delta\rho,\ B=\Delta\lambda\)，则 \(A>B\ge0\) 且
\[
H'(v)=A+B\tanh v\ge A-B>0,\qquad
H''(v)=B\operatorname{sech}^2v\ge0.
\]
故 \(H\) 全局可逆，\(h\) 光滑、递增、凹：
\[
h'(r)=1/H'(h(r)),\qquad
h''(r)=-H''(h(r))/[H'(h(r))]^3\le0.
\]
对 \(r\le0\)，\(h(r)\le0\)，从而 \(H'(h(r))\le A\le11/8\)，即
\[
\boxed{h'(r)\ge8/11}.
\]
源码 h_slope 返回的是 \(H'\)，不是逆函数 \(h'\)；实际 outer weights 和 late factors 分别除以该 slope，符合两层逆函数的链式法则。

又因 \(\log\cosh v\le|v|=-v\)（\(v\le0\)），
\(H(v)-v\le\Delta(\rho-\lambda)v\le0\)。
由单调性可得 \(r\le h(r)\le0\)（\(r\le0\)）。预算给 late fee \(c^\mathsf Ty_j\le5/16\)，所以
\[
U_{T^L_j}-c^\mathsf Ty_j\ge-137/64-5/16=-157/64,\qquad B_j\in[-157/64,0].
\]
deadline 原子属于 \([-159/64,0]\)，全部八原子因此属于 \([-159/64,0]\)。\(F(Y)\le m\le0\)，早期费用非负，outer rhs 也非正；两层都合法使用 \(h'\ge8/11\)。

令 \(P=\operatorname{diag}(p)-pp^\mathsf T\succeq0\)，则精确归一化 law 下
\[
F_e=p_e[1-\beta(Y_e-m)/S],
\]
\[
D^2F=-\frac{\beta}{S}P+
\frac{\beta}{\Delta S^3}(PY)(PY)^\mathsf T.
\]
半内积 Cauchy 不等式给
\[
(w^\mathsf TPY)^2\le(w^\mathsf TPw)(Y^\mathsf TPY)
=\Delta(S^2-1)w^\mathsf TPw.
\]
故 \(w^\mathsf TD^2Fw\le-\beta\,w^\mathsf TPw/S^3\le0\)：\(F\) 全局凹。零方差时 \(S=1\)，没有奇点。

在本原子盒中，\(Y_e-m\le159/64,\ S\ge1,\ \beta\le1/4\)，因此
\[
\boxed{F_e\ge\eta p_e>0,\qquad \eta=1-\tfrac14\tfrac{159}{64}=97/256}.
\]
这里使用完整八原子 law，不对 late 项重新归一后遗失其外层概率。

## 5. 联合 20 维组合曲率

对 \(v=(v_x,v_{y_0},\ldots,v_{y_3})\)，固定 \(z,\alpha\) 后状态对控制仿射，所以
\[
-D^2D_j[v,v]\ge2\gamma\|v_x\|^2.
\]
late fee 线性，Hessian 为零；逆函数的 \(h''\le0\) 项只增加负曲率，故
\[
-D^2B_j[v,v]\ge2(8/11)\gamma\|v_x+v_{y_j}\|^2.
\]
这保留共同 root 与各 late 块的交叉耦合。

记 \(R(q)=F(Y(q))-c^\mathsf Tx\)。完整二阶式是
\[
D^2V[v,v]=h''(R)(DR[v])^2+
h'(R)\{(DY[v])^\mathsf TD^2F\,DY[v]+\sum_e F_eD^2Y_e[v,v]\}.
\]
前两项非正。用已证正边际、两层逆斜率和 terminal 曲率得到
\[
-D^2V[v,v]\ge
2\{(8/11)\gamma\eta(\sum_jp_{D_j})\|v_x\|^2
+(8/11)^2\gamma\eta\sum_jp_{L_j}\|v_x+v_{y_j}\|^2\}.
\]
因为 \(\sum_jp_{D_j}=1/2,\ p_{L_j}\ge1/20\)，所以可取
\[
-D^2V[v,v]\ge2[a\|v_x\|^2+b\sum_j\|v_x+v_{y_j}\|^2],
\]
\[
a=(8/11)(32/2025)(97/256)/2=97/44550,
\]
\[
b=(8/11)^2(32/2025)(97/256)/20=194/1225125.
\]

逐行 \(\|v_{y_j}\|^2=\|(v_x+v_{y_j})-v_x\|^2
\le2\|v_x+v_{y_j}\|^2+2\|v_x\|^2\)，加总给
\[
\|v\|^2\le9\|v_x\|^2+2\sum_j\|v_x+v_{y_j}\|^2.
\]
因此
\[
\mu=\min(a/9,b/2)
=\min(97/400950,97/1225125)=97/1225125.
\]
它是可审的严格正下界，不声称最紧谱常数。

此式对全部 20 维方向成立。精确模型在边界附近有光滑延拓；沿 \(Q\) 中任意线段积分 Hessian 界，得到全域强凹不等式。空 late 行、root 为零、预算活跃、\(z=0\) 或 \(z=1/2\) 都包含，不需要对优化器活动集求导。

## 6. 可接合的后果与不能越过的边界

紧凸 \(Q\) 上存在唯一 \(q^\star\)。对精确真实梯度的支撑 gap
\[
\Gamma(q)=\max_{r\in Q}DV(q)(r-q),
\]
强单调性与 \(q^\star\) 的一阶最优条件给
\[
\Gamma(q)\ge2\mu\|q-q^\star\|^2.
\]
若另外已有同一域的 mixed-derivative Lipschitz 常数 \(L_\eta\)，则
\[
\|\partial_\eta V(q)-\partial_\eta V(q^\star)\|
\le L_\eta\sqrt{\Gamma(q)/(2\mu)}.
\]
本件没有新求 \(L_\eta\)，不把机器 gamma_full 当作真实 \(\Gamma\) 的严格上包围。机器应用仍需 outward 梯度区间、可行性、指数和隐式根误差控制。

共享 80 参数网络的各 context 输出落在声明盒时，内层控制曲率界统一有效；这不推出 \(V^\star(z_\theta,\alpha_\theta)\) 对 \(\theta\) 凹、每个训练步必增、全局神经最优或 joint arm 必胜消融。

Profile.probability 实际使用 binary64 除法，本文数学 law 是整数比 \(w/20\)；不能将机器商直接当作精确有理概率。同理，config 的 0.2/0.4 是 binary64 常量，不是精确有理小数。名义实数网络与“固定 dyadic 常量后精确运算”的数学对象须区分；整个浮点网络还需要舍入分析。\(5/8\) 宽域包住名义 \(3/5\)，本件未因此宣称浮点区间资格已经完成。有限状态盒中的曲率定理本身不依赖选择哪种网络实现，只要其实际输入确实在盒内。

PUBLIC_INPUT 所宣告的 law 与 targets 是受控合成任务对象，来源接合不等于真实人口概率标定。若将来只优化预测曲线而 decoded artifact 不变，不得记成生成改进。自然媒体语义、固定外部 evaluator 与完整 encoder/decoder 费用另需绑定。

该定理不扩展到无限 horizon、可学习 clock/价格/risk、动态观测模型或所有 NDU。当前 \(q=0\) 仍经历两日期递归，不等于另加一个立即 STOP 动作。

## 保存范围

本件核了 53 个源成员身份，保留 11 件相关原文、8 个运行源的 actual 前后 pin 接合、完整 schema/逐行目标界/69 项有理检查及工具原件。证明是独立重推；作者也参与原共享 encoder 源码，不冒称另一次第三方数值资格。

原 SOURCE_FREEZE、源码、实际结果和普通 Git refs 均未改。只运行了源/保存 JSON 的身份与有理数核验，0 新候选/参考/模型/Torch/H。


