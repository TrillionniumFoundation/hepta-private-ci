# Generator 更新、同代静态比较器与 deployment floor

## 1. 对象与三个不同的比较器

本文从已发表的固定 full885 floor 上界独审出发
（独立原件包 49b0c7607fe75dc8b02f7ee982d26ed6b52ad50d）。
只对已有叶值进行精确有理数推导；没有新 forward、C0、exp/log 或策略部署。

固定一个完整可见历史树，context 先验为 \(\mu_i\)，最大继续深度为 2。
令 \(\theta\) 为 generator 参数，\(\pi\) 为仅依可见历史的路由；
目标 law、费用合同、停止时间语义不随优化器任意改变。
记
\[
g_{i,h}(\theta)=-\eta^{-1}\log E[e^{-\eta Q}\mid i,h;\theta],
\qquad \eta>0,
\]
为用于外部 CE 指数矩的终端条件 CE。这里的 \(Q\) 是该实验事先声明的完整终端评分随机变量。旧885的 token/图像评分 law 与自然整数媒体的 hard codec 合同分别保存，不能互换。
对新自然模块，当前实际评分每行只有一个目标，故 \(g=Q\)；
一般非退化目标 law 下，C0 的 terminal gross 若定义为 \(E Q\)，它与 \(g\) 不同。
必须分别保存 C0 叶输入和外部 conditional moment，不可混用。

下列比较器不能互相替换：

1. **历史固定基线 \(B_{\rm hist}\)**：事先冻结旧模型/原评分的数值或合法区间。
   更新 generator 不能降低它。
2. **同代静态 \(B_{\rm same}(\theta)\)**：使用候选同一 encoder/physics/head，
   在初态直接 Emit，按静态费用评分。它会随 \(\theta\) 改变。
3. **匹配训练的静态对照**：独立从同一初始 head 开始，使用同一优化预算训练的静态臂。
   它不是第2项的代名词；其所有训练与候选成本也须保留。

超过第1项只说明没有输给历史阈值，不说明查询或继续计算具有正增量价值。
第2项隔离同一个 generator 的继续价值；第3项比较训练方法的公平收益。

## 2. Generator 可变时的必要质量改善

设动态路径费用为 \(P(w_0+cD)+s_i\)，其中 \(P>0\)，\(D\in\{0,1,2\}\)，
\(s_i\) 是固定 context 的 setup/copy 费。旧885为 \(w_0=4,c=18,s_i=0\)；
自然合同为 \(w_0=16,c=18\)，\(s_i\) 按实际输入可见样本收费。
两者的静态单位数都为 \(w_0-1\)。

在深度0和1处，Emit/A/B 各至少 \(1/16\)。置 \(\alpha=1/8\)，则逐 context
\[
E_iD=P_i(D\ge1)+P_i(D\ge2)\ge\alpha+\alpha^2=9/64.
\]
令
\[
M_i(\theta)=\max_hg_{i,h}(\theta),\quad
k_f=P(w_0+c(\alpha+\alpha^2)).
\]
每个 context 的路径指数矩等价于 \(g_{i,H}-P(w_0+cD)-s_i\) 的矩。
Jensen 及 \(g_{i,H}\le M_i\) 给出
\[
C_i(\theta,\pi)\le M_i(\theta)-s_i-k_f.
\]
因此先在 context 内取界，再按相同先验作 CE：
\[
\boxed{C(\theta,\pi)\le
{\rm CE}_{\eta,\mu}(M(\theta)-s)-k_f.} \tag{1}
\]
进一步 Jensen 给较粗但完全不需 exp/log 求值的界
\[
C(\theta,\pi)\le\sum_i\mu_i(M_i(\theta)-s_i)-k_f. \tag{2}
\]

所以若要 \(C\ge B_{\rm hist}+\delta_C\)，必须
\[
\sum_i\mu_i(M_i(\theta')-M_i(\theta))
\ge B_{\rm hist}+\delta_C+k_f
-\sum_i\mu_i(M_i(\theta)-s_i). \tag{3}
\]
右端为正时，这是必要改善量，不是足够量。
因为
\[
M_i(\theta')-M_i(\theta)
\le\max_h[g_{i,h}(\theta')-g_{i,h}(\theta)],
\]
加权的最大逐叶改善也必须至少达到同一下界。若全部逐叶改善均不超过 \(e\)，
则 \(e\) 也必须至少达到该下界。不能用仅平均训练 loss 降低代替这个条件。

若另有经过证明的叶值参数 Lipschitz 常数 \(L_{i,h}\)，可再推出必要参数步长；
本文不为 hard argmax/round 模型擅自假设这种全局 Lipschitz 性。

## 3. 旧885已存值的确切必要量

仍取原 \(P=1/2000,\mu=(1/2,1/2)\)，把保留的 F64 字视为精确 dyadic 实数。
历史固定阈值为
\[
B_{\rm hist}=289963620324721/562949953421312.
\]
原 floor 所需平均最大叶 CE 至少为
\[
B_{\rm hist}+209/64000
=\frac{36475250470795309}{70368744177664000}
\in[0.518344485141075622,\;0.518344485141075623].
\]
相对 initial 的必要提升为
\[
3943590777957763/2251799813685248000,
\]
相对 final 的必要提升为
\[
\boxed{661469295987013/2251799813685248000
\in[0.000293751376994949,\;0.000293751376994950].} \tag{4}
\]
这些数只属于旧885已曝光的两个 context，不是新自然四模态 bank 的数值结论。

## 4. 同一 generator 的静态 Emit 比较更严格

同代静态值为
\[
B_{\rm same}(\theta)
={\rm CE}_{\eta,\mu}(g_{\rm root}(\theta)-s)-(w_0-1)P.
\]
从(1)，动态要至少超过该值 \(\delta_C\)，必要条件是
\[
\boxed{
{\rm CE}_{\eta,\mu}(M(\theta)-s)
-{\rm CE}_{\eta,\mu}(g_{\rm root}(\theta)-s)
\ge\frac{113}{32}P+\delta_C.} \tag{5}
\]
因为 \(1+18(9/64)=113/32\)。
这个额外费同时适用于旧4/3和自然16/15两个单位合同，但其它费和叶值不能混用。

若每个 context 的全部叶值都不超过其 root 叶值，则 \(M=g_{\rm root}\)，于是
\[
C_{\rm floor}^{\rm dyn}(\theta)\le B_{\rm same}(\theta)-113P/32. \tag{6}
\]
保存 final 的两棵完整21节点树恰满足该条件，因此差至少为
\[
\boxed{113/64000=0.001765625.}
\]
不需要使用 context 风险松弛，也不需要计算一次新的 log/exp。
仅把所有 root 输出整体提高、但始终仍由 root 最大，并不能消除这个同代差距。

更一般地令 \(a_i=M_i-g_{i,\rm root}\ge0\)。CE 的单调性和平移性给
\[
{\rm CE}(g_{\rm root}-s+a)-{\rm CE}(g_{\rm root}-s)\le\max_i a_i.
\]
所以至少某个 context 必须出现不少于 \(113P/32+\delta_C\) 的路径优势；
这仍仅为必要条件。非线性 C0 的 NDU 目标另须实际计算。

### 4.1 保存 final 的同代静态候选已超过历史阈值：精确实数声明

不需要新 exp/log。CE 不小于输入的最小值，故由两个原 root 词，
\[
B_{\rm same}(\theta_{\rm final})
\ge \min_i g_{i,\rm root}-3/2000
=\frac{581581696760852439}{1125899906842624000}.
\]
其相对历史固定 B 的严格正余量是
\[
\boxed{\frac{1654456111410439}{1125899906842624000}
\in[0.001469452214495738,\;0.001469452214495739].} \tag{7}
\]
下界本身在
\([0.516548312355571360,\;0.516548312355571361]\)。
以上只使用已保留并独立核验的 root 条件 CE 字；两个 context 的终端 conditional law 不被替换为均值质量。

实际源码连接已只读核对：\(\texttt{Engine.static\_ce}\) 与
\(\texttt{weighted\_control\_core.forward}\) 的 root 都调用同一
prepare、initial_state、readout、同一 head 矩阵/偏置；static 用同一 observed 绑定同一 target provider 后调用同一 terminal。
static 入口没有 actor、visible kernel 或 QVI tick，并仅扣 3 PRICE。
\(\texttt{Engine.__init__}\) 只在历史 baseline 参数上调用 static_ce；
\(\texttt{assess}\) 的新 generator 仅走动态图。原固定候选菜单因此没有 final-parameter static。

这解释了一个可核查的菜单遗漏，不改写原选择结果。这里的有理数费用是声明的精确
\(1/2000\)；源码的普通 F64 PRICE、减法及 log/exp 尚未有全图 outward 误差合同。
保存 root 字所定义的实数候选、实际新 static 运行的返回值及其硬验收必须分列。
源表达式同构不代替新调用后的完整参数/状态/输出/target/费用身份读回。
目前没有执行 final-parameter static，没有部署通过声明，也没有降低历史 B。

## 5. 为什么取消部署 floor 必须另立合同

训练用 floor 并不要求部署也用相同 law，但两者若不同，必须记录两份明确 policy。
新合同可以选择 plain softmax、argmax 或显式合法确定性动作；
每一种都要固定 tie/support/信息与成本规则。
旧目标、旧路径质量和旧 floor 资格不能自动替代新 deployment 评分。

取消 floor 后 \(\alpha=0\)，(1)中的最低继续费用下界消失。
然而原动态 controller 仍付1单位；若它决定 root Emit，
旧885花4单位，自然花16单位，而对应静态 bypass 分别花3或15。
因此同一 generator 的动态 root Emit 始终比同代静态少 \(P\)：
\[
C_{\rm rootEmit,dyn}=B_{\rm same}-P.
\]
若实现真的省掉 controller，必须作为显式静态 bypass 入口收费，
不能在原动态标签下事后退款。

去 floor 不保证提高 CE 或 NDU。例如三动作净值 \((0,1,1)\)、
合法旧概率 \((3/4,1/8,1/8)\) 的 CE 严格大于0；
argmax 选择第一动作后的 CE 为0。
变换 policy 是新候选，需要完整新 law 下的接受比较。

保存 final 的 root 两值相差
\(d=43620217841/9007199254740992\)。
对两个等先验值，\({\rm CE}=\bar g-\eta^{-1}\log\cosh(\eta d/2)\)。
由 \(\tanh z\le z\) 积分得到 \(\log\cosh z\le z^2/2\)，故
\(0\le\bar g-{\rm CE}\le\eta d^2/8\)。
只用有理数即可界定：
- 同代静态 Emit3 CE 在
  \([0.516550733752354234,\;0.516550733764080674]\) 内；
- 新合同中显式动态 root Emit4 CE 在
  \([0.516050733752354234,\;0.516050733764080674]\) 内；
- 后者比历史 \(B_{\rm hist}\) 至少高 \(0.000971873611278611\)，
  但仍严格输给同代静态 \(P=0.0005\)。

这只是新类中显式 root-Emit 策略的实数反事实界，不是当前 actor 去掉 floor 后
必然选择 Emit，也不是已部署或已测得结果。它说明只与历史基线比较会混入
generator 的已获改进，不能据此声称查询价值。

## 6. 不变的限制

以上证明不改变旧 source、费用、floor、基线或失败状态。
没有推出真实总体后验、样本外收益、实际 IEEE 整图误差或全局神经最优。
对于 generator 更新，新的合法物理状态、全部叶值与 law 身份仍需重新生成/保全。
对于 hard head 编辑，下一文件给出共享参数可达性与完整硬目标接受合同。


## 7. 证据和本次实际工作

原固定 floor 独审包：49b0c7607fe75dc8b02f7ee982d26ed6b52ad50d。
原 initial/final 叶表与 baseline 的 Git blob 及完整 SHA 见 SOURCE_SCOPE.json。
本次只运行 DERIVE_SAVED_WORD_MARGINS.js 的 BigInt 有理数运算，消费此前已通过的84词独审结果；
结果先保存在 SAVED_WORD_MARGINS.json。它不是新科学资格或新模型评估。
hard_acceptance.py 仅做 AST/compile 静态检查；未导入或运行。
同代静态源证据及自然头接口是源码审读，不是新 forward 的结果。
