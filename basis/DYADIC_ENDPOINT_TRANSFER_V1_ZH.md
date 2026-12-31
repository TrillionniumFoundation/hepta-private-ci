# 有理 HCSN 输出到64位 NDU 入口的端点量化

状态：SOURCE_ONLY_DRAFT_REVIEW_REQUIRED。本文补上 uniformization 有理输出与当前 JointDirection 64位 Fraction 入口之间的表示步骤。没有执行量化器、生成器、候选、参考或训练。它使用 HCSN_JOINT_LAW_CHAIN_V1_ZH.md 的共同物理合同与待独审误差框架；两稿的审阅状态分别保留。

## 1. 量化两个合法端点

固定 \(N,Y\le4\)，每行联合结果数 \(d_o=NY\le16\)。取整数 \(q\ge1,r\ge0\)，
\[
Q=2^q,\quad \tau=2^{-r},\quad q+r+3\le64.
\tag{1}
\]
当前 critic 盒固定为 \([-4,0]\)。一个可用的预先固定选择是 \(q=32,r=16\)，不按实验结果调节。

对概率向量 \(z\in\Delta_d\)，令 \(n_i=\lfloor Qz_i\rfloor\)，再将
\(Q-\sum_i n_i\) 个单位依小数余量从大到小、相同余量按原索引递增分配；定义 \(\mathcal Q_Q(z)=n/Q\)。
则
\[
\mathcal Q_Q(z)\in\Delta_d,\quad
|\mathcal Q_Q(z)_i-z_i|<1/Q,\quad
\|\mathcal Q_Q(z)-z\|_1<d/Q.
\tag{2}
\]
零分量仍为零，但正分量可能量化为零。证明：向下取整误差在 \([0,1)\)，剩余单位恰是余量之和且为整数；每项只补0或1。若需要补单位，正余量项数严格大于剩余单位数，所以零余量不会被选中。

对 critic 标量 \(c\in[-4,0]\)，采用
\[
\mathcal R_Q(c)=-\lfloor Q(-c)+1/2\rfloor/Q.
\tag{3}
\]
由于 \(4Q\) 是整数，结果仍在 \([-4,0]\)，误差不超过 \(1/(2Q)\)。这是确定的 half-up 幅值规则，不依机器 float 的 ties-to-even。

使用两端 \(s=0,\tau\) 的合法 \(b_s,\widetilde K_s,C_{y,s}\)，逐概率行应用 (2)，逐 critic 元素应用 (3)，得到
\[
\widehat b_0,\widehat b_\tau,\quad
\widehat K_0,\widehat K_\tau,\quad
\widehat C_0,\widehat C_\tau.
\]
向 JointDirection 提交
\[
\widehat{\dot b}=(\widehat b_\tau-\widehat b_0)/\tau,\quad
\widehat{\dot K}=(\widehat K_\tau-\widehat K_0)/\tau,\quad
\widehat{\dot C}=(\widehat C_\tau-\widehat C_0)/\tau
\tag{4}
\]
以及共同 feasible_radius=\(\tau\)。

**命题1。** 这些基点和方向的概率归一、切向和全部 critic 端点合同精确成立。每个提交 Fraction 的分子/分母位长均不超过64。

证明：概率端点都是同分母 \(Q\) 的完整单纯形点，故差分方向行和为0，仿射段是两端凸组合。critic 同理保持盒约束。基点分母至多 \(Q\)，方向可以写成整数差乘 \(2^r/Q\)；critic 分子绝对值最多 \(4Q2^r\)，位长最多 \(q+r+3\)，其余概率方向更小。半径分母 \(2^r\) 的位长 \(r+1\le64\)。约分只减少位长。

此结论不要求两个量化端点的支持完全相同；产生或删除极小分量必须保留在误差界中。它也不将 \(\widetilde K_s\) 的有限步曲线说成仿射直线：下面单独控制割线与切线之差。


## 2. 基点与割线方向的误差

沿用主稿 \(h,\nu,D,E_s\)，记 \(d_G=\|D\|_\infty\)、\(e=\|\dot E\|_\infty\)，
\[
k_1=hd_G+e,\quad B_K=h^2d_G^2+2hd_Ge,\quad
\epsilon_P=1-a,\quad \epsilon_F=(d_G/\nu)(x-b_1).
\tag{5}
\]
同一固定 \(\nu,L,J\) 必须覆盖整段 \(s\in[0,\tau]\)。所选 \(\tau\) 也必须在真实生成元、belief、emission 和 critic 的共同合法段内；不符合就拒绝该组合，不把半径向上取整。

比较真实基点/切向 \(b,K,\dot b,\dot K\) 与 (4)，可取
\[
e_b=N/Q,\quad e_K=2\epsilon_P+d_o/Q,\quad
e_{\dot b}=2N/(Q\tau),
\]
\[
e_{\dot K}=\epsilon_F+2\epsilon_P e+\tfrac12\tau B_K
                  +2d_o/(Q\tau).
\tag{6}
\]
于是相应 \(\ell^1\) 或行 \(\ell^1\) 误差分别不超过 (6)。

证明：基点先比较真实 \(K_0\) 与 \(\widetilde K_0\)，再加端点量化；belief 的真实路径仿射，所以其割线恰为 \(\dot b\)。对核，
\[
\frac{\widetilde K_\tau-\widetilde K_0}{\tau}
 =\frac1\tau\int_0^\tau\partial_s\widetilde K_s\,ds.
\]
主稿的统一方向误差给积分差不超过 \(\epsilon_F+2\epsilon_P e\)，而真实 \(\dot K_s-\dot K_0\) 的积分平均范数不超过 \(\tau B_K/2\)。两端量化再贡献 \(2d_o/(Q\tau)\)。这个推导使用整个段的方向界，避免用两个概率误差相减后放大成 \(4\epsilon_P/\tau\)。

令 \(\widehat m=\widehat b\,\widehat K\)、
\(\widehat{\dot m}=\widehat{\dot b}\,\widehat K+\widehat b\,\widehat{\dot K}\)，可取
\[
\eta=e_b+e_K,\quad
\zeta=e_{\dot b}+\|\widehat{\dot b}\|_1e_K+e_b k_1+e_{\dot K}.
\tag{7}
\]
证明分别加减 \(\widehat bK\)、\(\widehat{\dot b}K\) 和 \(\widehat b\dot K\)；概率核范数为1，\(\|\dot K\|\le k_1\)。不重复把同一 uniformization 尾质量计入多次。

critic 的真实路径仿射，故
\[
e_C=\max|C-\widehat C|\le1/(2Q),\qquad
e_D=\max|\dot C-\widehat{\dot C}|\le1/(Q\tau).
\tag{8}
\]
(6)–(8) 同时暴露了两个不同误差：缩短 \(\tau\) 减小曲率偏差，却放大端点量化对方向的误差。固定 \(Q\) 后不能声称步长越小必然越好。

## 3. 同时改变质量与 critic 时的完整矩界

双方 critic 仍在 \([-M,0]\)，当前接口取 \(M=4\)。与主稿相同，正质量时 \(v=p^\top Cp\)，零质量按连续延拓定义。由同一质量下 \(|v-\widehat v|\le e_C\)，得到
\[
E_\mu=2M\eta+e_C,\quad
E_2=3M^2\eta+2Me_C,\quad
E_V=7M^2\eta+4Me_C.
\tag{9}
\]
它们分别控制均值、第二矩和方差的绝对误差，不要求每个分支正质量。

方向比较另要求 \(q_y,\widehat q_y\ge q_*>0\)。记
\(T=\|\widehat{\dot m}\|_1\)、\(L_C=\max|\dot C|\)。可取
\[
A_\mu=2M\zeta+(8MT/q_*+3L_C)\eta+3Te_C+e_D,
\tag{10}
\]
\[
A_2=3M^2\zeta+(48M^2T/q_*+14ML_C)\eta
       +14MTe_C+2L_Ce_C+2Me_D,
\tag{11}
\]
\[
A_V=A_2+2MA_\mu+2|\widehat D_\mu|E_\mu.
\tag{12}
\]
这些量分别控制三种方向误差。

证明：在主稿对 posterior 改变的界之外，固定 \(p\) 下
\(|v-\widehat v|\le e_C\)、\(\|g-\widehat g\|_\infty\le2e_C\)。
因此 \(g-v\) 的额外差不超过 \(3e_C\)，\(2vg-3v^2\) 的额外差不超过 \(14Me_C\)，再乘 \(T\)。
显式 critic 第一矩项 \(q\,p^\top\dot C p\) 的新增误差不超过 \(e_D\)；
第二矩项 \(2qv\,p^\top\dot C p\) 的新增误差不超过 \(2L_Ce_C+2Me_D\)。
质量变化部分仍用主稿 \(3L_C,14ML_C\) 的 Lipschitz 常数，合并即得 (10)–(12)。

用 \(\min_y\widehat q_y-\eta>0\) 可提供一个保守 \(q_*\)。量化删除稀有分支而无法建立正下界时，(9) 的值界继续有效，(10)–(12) 不能被当作通过。若需要精确支持新生方向，仍应回到未量化的数学对象及其专项处理，而不是补一个小正概率。

将 (9)–(12) 代入主稿 NDU 根的 (16)、(21)–(22)，便得到包含转移截断、曲率、概率量化、critic 量化和方向量化的同一误差账目。最终用同任务、同费用的完整策略区间接受更新，不能仅依据量化后 critic 的正梯度。


## 4. 精度、步长与位宽共同选择

若只看核的曲率和端点方向量化，需控制
\[
R(q,r)=\tfrac12 B_K\,2^{-r}+2d_o\,2^{r-q}.
\tag{13}
\]
在 \(q+r=61\) 的边界上，它等于
\(\tfrac12 B_K2^{-r}+2d_o2^{2r-61}\)。可在允许的有限整数 \(r\) 中用精确有理比较预选最小者，同时满足真实合法半径及资源门；不需要运行模型或计算对数。实际 NDU 误差目标还包含 belief、critic 与正支持项，应使用相应完整上界选参，不能把 (13) 当全部误差。

当 \(B_K=0\) 或方向为0，按对应退化公式处理。若指定精度与合法半径在64位合同内无可行 \(q,r\)，该实例保持 REPRESENTATION_OR_RADIUS_UNRESOLVED；不是提高输入位数后继续冒用旧资格。特别是任意小的原数学半径不保证能与所需量化精度同时落在 (1) 内。

## 5. 最小实现合同

量化器应以冻结的两个端点为输入，完成以下确定工作：

- 先检查 exact Fraction、维数、输入整数位长与只读来源；宽有理输入的限额必须单独声明，不能沿用输出64位门。
- 独立验证两个端点的每行概率、总和与 critic 盒，再执行 (2)–(4)；禁止先归一化坏输入。
- 输出同一 outcome IDs、64位 Fraction 基点/方向和共同半径，以及逐项真实量化误差、完整行误差和精确端点回核。
- 对每个返回 Fraction 重新检查分子/分母位长；对基点加半径乘方向重新回读两个量化端点。
- 保存共同创新、输出语义、生成器/encoder/critic版本和原 uniformization 误差对象；量化值不产生物理核校准。
- 宽整数乘除、gcd、余量比较、临时位宽、输出容量和实际 host 时间均进入专门预算，不能把抽象行数当真实执行成本。

一份独立检查器可直接验证每项误差、概率和、支持非扩张、补单位的余量次序、critic 的半格区间与固定 tie 规则，以及回算端点/切向；它无需再运行候选排序算法。固定输入和错误门应在唯一执行前冻结。

当前 HIA agent-native 选中后端支持 checked integer/bool/buffer/call，未在该路由清单中声明浮点或任意精度 Fraction 运算（独立只读证据见 hia_selected_route_audit_v1）。这使端点定点表示成为一条具体实现方向，但仍需处理**符号与中间位宽**：输出 Fraction 的64位分子绝对值合同，不等同于整个 NDU 算法在 signed-i64 上闭合；后验除法、矩和、平方、隐式根还需要各自误差与溢出规则。

本稿解决的是一个有明确误差的64位入口构造方法。独立数学审查、量化源码、受界真实运行和原生接入仍按各自实际结果登记，尚未发生的步骤不标为已完成。

