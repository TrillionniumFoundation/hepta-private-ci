# 固定 CTMC 的稀有跳转与继续值矩标定

状态：SOURCE ONLY，作者推导，等待独立数学审阅。没有采样、求解、模型、原生核或训练执行。本稿补充已审有限 CTMC 统计误差，不改原理论、H36 目标或任何冻结实现。

## 1. 条件与原结论

固定同一个有限状态、有限动作、有限生成元 Q，最大离开率为 qbar。Delta>0、Delta qbar<=1，真实一步转移恰为 P_Delta=I+Delta Q。固定 T=H Delta、rho>lambda>=0、beta>=0、M>0、beta M<=1；所有真实和经验继续值处于共同不变域 [-M,0]，rate 与终端满足原域条件。记

\[
\kappa=\rho-\lambda,\quad C_\Delta=(1+\kappa\Delta)^{-1},\qquad
L_{\rm mom}(M)=M+\frac58\beta M^2.
\]

真实与经验模型共享已知 rate、终端、合法后继和硬约束。qbar 是真实 Q 的确定上界；它若来自估计，需另计该上界事件，本文不替代其识别。

采样前声明 J 个阶段—状态—动作条目，每项恰 n 个联合后继样本。给定更晚阶段全部样本及冻结信息，当前条目的 n 个样本仍为正确 P_Delta 行的条件 IID 样本。不同条目之间无需相互独立。经验最优继续值与拟部署策略的经验继续值均须对更晚阶段信息可测；全数据策略与报告失败筛选遵守已审的失败补充。

原矩标定用全域 Hoeffding 范围，给出误差因子 min(1,sqrt(log(8J/alpha)/(2n)))。本稿只利用固定 CTMC 单步离开概率随 Delta 下降，收紧该因子。条件采样接口不是任意自然轨迹自动具备的性质。

## 2. 有界变量的条件偏差引理

若 EW=0、|W|<=b、EW^2<=v，对 0<theta<3/b，

\[
\log E e^{\theta W}\le\frac{v\theta^2}{2(1-b\theta/3)}.
\]

证明：对 k>=2，E|W|^k<=v b^{k-2}，且 k!>=2*3^{k-2}。展开指数级数，使用 log x<=x-1，再求几何级数即可；对 -W 相同。

对 n 个条件 IID 副本，给定条件信息后矩母函数相乘。令 V=nv>0、ell>0，并取

\[
a=\sqrt{2\ell/V},\quad c=b/3,\quad\theta=a/(1+ca).
\]

将阈值 sqrt(2 V ell)+c ell 代入指数 Markov 界，指数至多 -ell。因此

\[
\Pr\left(\left|\frac1n\sum_i W_i\right|
 >\sqrt{\frac{2v\ell}{n}}+\frac{b\ell}{3n}
 \,\middle|\,\mathcal F\right)\le2e^{-\ell}.
\]

若 v=0，则 W=0 几乎处处，偏差恰为零。这里直接证明所用常数，不将实数概率界当作浮点实现误差界。

## 3. 两个矩的方差都带一个 Delta

固定条目、源状态 i，以及一个未来可测继续值表 y。给定未来信息后，y 属于 [-M,0]^N 是固定表。令

\[
Y=y(X'),\quad Z=Y+M/2,\quad z_i=y_i+M/2.
\]

Z 属于 [-M/2,M/2]，X'=i 时 Z=z_i，且 P(X'!=i)<=qbar Delta。因此

\[
\operatorname{Var}(Z)\le E(Z-z_i)^2\le M^2\bar q\Delta.
\]

又因 Z^2 与 z_i^2 都属于 [0,M^2/4]，

\[
\operatorname{Var}(Z^2)\le E(Z^2-z_i^2)^2
 \le \frac{M^4}{16}\bar q\Delta.
\]

同时 |Z-EZ|<=M、|Z^2-EZ^2|<=M^2/4。两个矩分别取偏差引理中的 b=M 与 b=M^2/4，归一化半径一致。

令 0<alpha<1、ell=log(8J/alpha)，对 qbar>0 定义

\[
a_\Delta=\min\left\{1,\sqrt{\frac{2\bar q\Delta\ell}{n}}+\frac{\ell}{3n}\right\}.
\]

若 qbar=0，全部真实与经验转移停留原状态，可直接取 a_Delta=0。对每个条目两个继续值函数、每个函数两个矩、每矩两个尾，共8J个尾；先条件化未来信息，再取期望和并集，得到至少1-alpha的同时事件：

\[
|\widehat m-m|\le M a_\Delta,\qquad
|\widehat q_2-q_2|\le (M^2/4)a_\Delta.
\]

半径截为1时两项差由取值范围确定性控制。上述用确定源状态的继续值作为比较常数，不要求 y_i 等于均值；也没有独立拆开模态边际。

## 4. 完整策略界与时间误差的组合

真实和经验方差为 v=q_2-m^2、vhat=qhat_2-mhat^2。经验方差分母是n，与经验转移分布一致，不换成n-1。由于 |m|、|mhat|<=M/2，

\[
|\widehat v-v|\le(M^2/4)a_\Delta+M|\widehat m-m|
 \le(5M^2/4)a_\Delta.
\]

风险 R(v)=beta Delta(sqrt(1+v/Delta)-1) 在 v>=0 上导数至多 beta/2，故

\[
|\Phi_{\widehat p}(y)-\Phi_p(y)|\le L_{\rm mom}(M)a_\Delta.
\]

该常数与原中心化矩证明相同；改进来自方差界，不是删去风险或改变目标。

应用真实分布矩算子的单调1-Lipschitz性、g_Delta的C_Delta收缩和有限max不扩张性，后向归纳给出经验/真实最优值误差与经验/真实已选完整策略值误差各至多

\[
E_{\rm stat}=L_{\rm mom}(M)a_\Delta\sum_{k=1}^H C_\Delta^k.
\]

若经验模型中完整已选策略损失有可靠上界gamma，则真实离散模型中的该策略损失至多gamma+2E_stat。当前动作可依赖当前样本，因为事件同时覆盖全部合法动作；未来继续值的条件可测性仍不可删去。

原已审有限CTMC定理的时间误差为

\[
E_{\rm time}=K\Delta^2\frac{1-C_\Delta^H}{1-C_\Delta},
\]

其中真实生成元的B、L、A、K1、K、Delta0全部沿原稿。将经验策略表解释为每个网格区间内仍响应当前状态的Markov反馈，而非锁定区间开始时的动作，则

\[
0\le v_0-J_0^{\pi_\Delta}
 \le\min\{M,\gamma+2E_{\rm stat}+2E_{\rm time}\}.
\]

这是依次比较真实连续最优、真实离散最优、经验模型下的完整策略，以及该完整策略在真实离散/连续模型中的值。原时间误差对全部合法表一致，故允许策略随样本和Delta改变。只有初态gamma时仍仅作初态声明。

数值gamma必须包含所用完整策略/求解误差，局部动作gap不能自动代替。舍入、未知rate、状态抽象、模型偏差或不同setup费用不在上述式子中自动消失。

## 5. 充分样本缩放

由

\[
\sum_{k=1}^H C_\Delta^k=\frac{1-C_\Delta^H}{\kappa\Delta}
 \le\frac1{\kappa\Delta},
\]

得到

\[
2E_{\rm stat}\le
 \frac{2L_{\rm mom}(M)}{\kappa}
 \left[\sqrt{\frac{2\bar q\ell}{n\Delta}}+\frac{\ell}{3n\Delta}\right].
\]

因此固定有限生成元、固定T和固定参数下，

\[
\frac{n\Delta}{\log(8J/\alpha)}\longrightarrow\infty
\]

足以使这一统计上界消失。相较忽略稀有跳转结构的全域Hoeffding充分条件，少一阶Delta；这不是最优样本复杂度下界，也不是已经测得的数据效率。

固定alpha只给每个网格上至少1-alpha事件中的上界缩小，不单独推出依概率收敛。若要求依概率收敛，取alpha_Delta->0并保持上述条件，同时gamma_Delta->0且其他纳入的误差趋零。沿同一概率空间的序列作几乎处处保证，需可求和的失败概率；同时覆盖全部网格需预先分配总失败预算。

算法成功事件只决定报告，不得借全局成功标志重新定义晚期策略。若仅在成功时报告，控制的是无条件错误报告概率；完整实现收敛还需合法失败行为及失败概率控制，不能默认成功条件下仍有1-alpha覆盖。

## 6. 适用边界与后续资格

- 本稿要求固定Q的真实P_Delta=I+Delta Q。H36每槽确定推进的原图不符合离开概率O(Delta)，不能套用本缩放。
- 若转移改为exp(Delta Q)，需要另审时间一致性；原精确Var/Delta=Gamma-Delta*s^2及其K不能直接沿用。
- 条件IID、固定n和未来可测性是实质条件；单条相关轨迹、任意自适应采样或事后挑选重复运行不自动符合。
- 完整合法联合后继与不变域必须保留；删除稀有失败或独立拼接模态边际改变真实问题。
- qbar、真实转移与语义状态尚需外部识别。数学模型固定不等于已知数值Q；上界qbar若不可靠，当前采样结论也无可靠基础。
- 后续如执行，应先冻结有限Q/网格、J/n/alpha、完整策略规则、数据依赖、样本来源、成本和实际算术验证。本稿不批准运行，不声称真实decoder质量或神经全局最优。

## 精确来源

1. 有限CTMC原理论14794B：SHA256 e62b0308818763c4d1fb1c224b2e237f911370c4c639362b0fd0d3990d9ca4d5。
2. CTMC置信/可测反馈补充4069B：SHA256 0ee3ace5e5e8d9f8f88387e18caac71124b5bb2076f0220cbb073d28d6a10bfb。
3. 继续值矩原理论10093B：SHA256 02ed27eb3486e01e6c6914d3a1ed9b9fe148d7defc22e6219f8f3d8d78b82b19。
4. 失败筛选补充4878B：SHA256 2a79f3b2d905dc13fddea80d17c1aad021cdc36d67fd8f2ba21b938af7b9c824。

本文独立写出所需概率偏差引理和组合推导；没有未核读的外部引文。所有新增结论仍待独审。
