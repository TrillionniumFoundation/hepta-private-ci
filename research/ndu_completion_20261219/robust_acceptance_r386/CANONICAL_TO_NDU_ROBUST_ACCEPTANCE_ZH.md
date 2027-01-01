# Canonical 输出界与 NDU 稳健策略接受（SOURCE_ONLY）

## A0. 目标与来源

本稿仅为数学/源码推导，无新候选、Torch、模型、H、provider、范数或旧科学执行。新 canonical reference 的实际资格由独立回执决定，本稿不预填数值。增量是输出界经过评分、条件 law、信息和费用桥后何时能支持可执行的策略改进；原占用恒等式和历史 B1–B5 不算新成果。

原始 NDU/main.tex 已直接核对固定 ref bd656d6ae0470435e9c8e297f4f34714c5a6ad13，blob 98301c23dd448e8d80d0db60d12581e4c8a5c52d，311254 B / ec85e996a19feed0768fdab2e963c065950f3aa57da12b168d8f2730e7f603d2。
eq:objective_primal 是
\[
J^\pi=E^\pi[\int_t^T e^{-\rho(s-t)}(f-\lambda\mathcal L)(X_s,a_s,\nu_s)\,ds+
e^{-\rho(T-t)}\Psi(X_T)\mid\mathcal F_t].
\]
driver 对 continuation 仿射、与 Z 无关；偏好形成在前向状态中。原稿 prop:frozen_occupancy_margin/附录已有 affine 自占用 margin 恒等式，及 Frozen 单时点下界可取 max、不可随意相加的边界。

必须分开：

|对象|来源|本稿用途|
|---|---|---|
|原始 affine NDU 的有限历史模型|上述原稿|A3–A5 的区间接受|
|R381 variance-NDU/H|training_implicit_ndu、composite_training|A6 的单独非线性传播|
|历史 finite_ndu.py|8010cc2e8b3342cee4d745f7b94f7dde7c181909|tanh(y),tanh(z) 二事件原型，非前两目标的别名|
|canonical HCSN reference|固定 r*=6369051672525773/2^53，C0–C8|仅是指定轨迹/参数族的输出桥|

历史 NDU_SEMANTIC_BRIDGE_ZH.md 为 blob 078856ceaf131ec9d563118dceaa37c098524ab1，12339 B / 7b370c89dcab1792b1d8fa78a3dd694190f212fe89987be14b7bc74b86f4281c。它与历史 finite_ndu.py 在研究头 005d084e9e2dd72f88051d3e9b6d2c08694f2e92 的旧路径未找到；引用这些不可变历史对象不声称当前 HEAD 已有该路径。

## A1. 输出界的准确量词

记保存机器输出为 \(\widehat o_{\theta_0,h}\)，声明的 canonical 实数输出为 \(o^*_{\theta,h}\)。后验桥若成功，给
\[
\|o^*_{\theta_0,h}-\widehat o_{\theta_0,h}\|_\infty\le e^c_h.
\]
原全48参数盒代数在同一个 r* 族下接合后，给
\[
\|o^*_{\theta,h}-o^*_{\theta_0,h}\|_\infty\le e^\theta_h,\quad
\|o^*_{\theta,h}-\widehat o_{\theta_0,h}\|_\infty\le e^\theta_h+e^c_h. \tag{A1}
\]
它不需要恢复旧 residual_scale 字；参考与旧机器边界之差进入新缺陷。

若要比较新参数的实际机器输出，还须独立的
\[
\|\widehat o_{\theta,h}-o^*_{\theta,h}\|_\infty\le e^{FP}_{\theta,h}. \tag{A2}
\]
不能把 (A2) 设零，或把旧 theta0 的桥直接移到新 theta。三个固定 raw32 输入轨迹不是完整新 mask/address 控制树；同 checkpoint 也不自动覆盖新策略可达历史。Q2 synthetic fixtures 不是自然配对多模态分布。

桥须绑定 reference、参数/actor代、输入与有效长度、action/history、clock/budget、输出坐标/量纲；改参数或 plant 后重新准入。新九 LOCAL 只是声明时，不能先写成已完成 LOCAL output。

## A2. 输出到原固定评分

### A2.1 平方误差模量

固定 target z 与预测 u,v 均在 [a,b]，B=b−a，且 |u−v|≤e≤B，则
\[
|(u-z)^2-(v-z)^2|\le2Be-e^2. \tag{A3}
\]
证明：令 d=|u−v|。最坏距离差不超过 \(B^2-(B-d)^2\)，它在 d∈[0,B] 单调；target 在一端、两个预测在另一端相距 e 时取等。逐坐标可各用 e_i 再平均。超范围界先取 min(e,B)。

已读原 terminal：image=-1/4−MSE_I，speech=-1/4−MSE_S/2；speech 用同一有效长度 mask。原 composite 取两者平均：
\[
G=-1/4-MSE_I/2-MSE_S/4.
\]
在预测与固定 target 分别属于 [0,1]、[-1,1]，同 mask/长度时，
\[
|\Delta G|\le e_I-e_I^2/2+e_S-e_S^2/4,\quad e_I\le1,\ e_S\le2. \tag{A4}
\]
最大3/2正好是终值盒[-7/4,-1/4]的直径。预测范围 guard 不单独证明 target 范围；原 Q2 输入不能自动改名为 target。

### A2.2 可计算的逐字评分带

若固定 target 原字提升 z_i 与保存预测 yhat_i 已有合法来源，令
\(I_i=[\max(a,\widehat y_i-e_i),\min(b,\widehat y_i+e_i)]\)，先检查非空。平方损失 lower 是 z_i 到 I_i 的距离平方；upper 是两端距离平方的较大者。按原 mask 平均再乘负评分权重，得到严格分数带。比较/平方/平均可用 Fraction。

这是声明实数评分带；机器 MSE 的减法、平方、reduce/divide 舍入另需桥。exact normalized-word law、机器 F/H、真实未舍入波形评价须不同 target_id。残差小或值相近不等于目标相同。

### A2.3 尚需的桥

输出误差进入 Bellman 前，还需完整候选历史/动作/失败结果、真实联合 law、费用与 child budget、同一 clock、可执行信息滤过、冻结评价与数值单位。统计 law 估计需对整个被选择菜单同时有效的覆盖事件；结论以该事件/置信度为条件。
模态边际、输出接近、48参数身份相同均不推出 joint-kernel 界。有合法共同范围但界宽时是 WIDE；缺结构/身份时是 UNKNOWN，不能用一个宽数代替结构接合。

## A3. Affine 核的严格前件

固定有限决策深度 H 和共同可观察历史集合 \(\mathcal H_t\)。历史含输入/已观察输出、动作/事件、预算、clock 与代身份。动作有有限完整后继 i→h_i；概率可零但后继不省。一个真实模型 M 在整个 episode 固定，属于非空集合 \(\mathfrak M\)，可有共享参数/跨历史耦合：
\[
B_t^{a,M}W(h)=\sum_i p_i^M[g_i^M+\gamma_i^M W(h_i)],\quad
p_i^M\ge0,\ \sum p_i^M=1,\ 0\le\gamma_i^M\le1. \tag{A5}
\]
g 是同一计价时点的完整净 flow；随机成本与 child/budget 同事件。由原连续 affine NDU 分段时，g 含该段已折扣积分，gamma为到下一决策时刻的折扣；任意离散化是否接连续目标另需clock/收敛证明。

固定 baseline πF 在全部候选可达历史上有定义、合法且可观察，不要求最优。共同终端 \(G^M\) 有界，两策略评价相同。费用包括selector/setup/replanning/观察/验证；未计价不表示免费。硬预算覆盖reservation与每事件实际spending。

局部集合 \(\mathcal U_{h,a}\) 包含每个M的真实(p,g,gamma)，终端带覆盖真实终值。可外松相关性，不能漏真值；ID/hash本身不证明包含性。
完整可见历史无需压缩Markov假设。合并z-cell时，同一动作须全cell可执行，envelope覆盖全部相容可见历史，或有合法posterior/滤过桥；未观察latent不能成为selector输入。

## A4. 基准区间、接受与统一根改进

先反向求 \(L_t^F\le V_F^M\le U_t^F\)，对所有M同时成立。终端用共同带，对每个a求
\[
L_t^a=\inf_{\mathcal U_{h,a}}\sum_i p_i(g_i+\gamma_iL_{t+1}^F(h_i)),\quad
U_t^a=\sup_{\mathcal U_{h,a}}\sum_i p_i(g_i+\gamma_iU_{t+1}^F(h_i)), \tag{A6}
\]
或可靠向外包围，再取baseline动作的带。gamma≥0给归纳；各节点端点无需由同一最坏M实现。

若候选满足
\[
\underline\delta_t(h)=L_t^a(h)-U_t^{\pi_F(h)}(h)>0, \tag{A7}
\]
可选择其中一个；否则执行原baseline operator，定义delta_lower=0。冻结整套可执行π+，不得事后拼不兼容子路径。
设 \(G_H=0\)，反向计算
\[
G_t(h)=\underline\delta_t(h)+
\inf_{\mathcal U_{h,\pi_+(h)}}\sum_i p_i\gamma_iG_{t+1}(h_i). \tag{A8}
\]
可用可靠更小非负值代替inf。则对每个M，
\[
V_{\pi_+}^M(h)-V_F^M(h)\ge G_t(h)\ge0. \tag{A9}
\]

证明。固定M，\(A_t^M=B_t^{\pi_+,M}V_F^M-V_F^M\)。切换处(A6)–(A7)给 \(A_t^M\ge\underline\delta_t\)；fallback因operator完全相同而A=0，不是由宽带推零。affine性给
\[
V_{\pi_+}^M-V_F^M=A_t^M+
\sum_i p_i^M\gamma_i^M(V_{\pi_+}^M(h_i)-V_F^M(h_i)).
\]
终端零与非负系数完成归纳。恒等式继承原稿，新增是严格区间与exact fallback的接受接口。

G0>0保证envelope内各模型根严格改进。初始分布不确定再取
\(\inf_{\mu\in\mathcal U_0}\sum_h\mu(h)G_0(h)\)，不得重加权容易context。
下界0不表示真实无改进；局部正margin若不可达或经过零discount，也不保证根严格。

### A4.1 概率盒与负 continuation

概率盒与simplex非空当且仅当逐项0≤lower≤upper≤1且
\(\sum lower\le1\le\sum upper\)。线性最小化先放lower mass，再按系数递增补质量；交换两坐标质量给正确性，最大化反序。

baseline可负，discount不能总取lower：V=-1、gamma∈[1/2,1]的lower是-1而非-1/2。
Root的Band.times用四端点，正确。仅(A8)已证G_child≥0后，独立gamma盒可直接用gamma_lower。
flow/discount/p独立区间是对真实耦合集的外松，不能称其上精确最值。

## A5. 保守性与更紧后继

### A5.1 非 rectangular 只影响精确性，不破坏 lower

(A9)逐个固定M成立，不需rectangular。只有要把局部inf递推等同精确最坏模型值、
或允许adversary逐时刻改选模型时，才需额外rectangular/时间一致性。

若能可靠下界
\[
d_t\le\inf_M[B_t^{a,M}V_F^M-B_t^{\pi_F,M}V_F^M], \tag{A10}
\]
可保留共享不确定量抵消，替代separate L−U。例如z∈[-1,-1/2]，baseline=z，
candidate=z+1/8，真实差恒1/8，separate margin=-3/8。fallback保守，不是候选无效。

### A5.2 同一盒内的单次耦合 gain lower

π+保持不变。反向已得子节点G≤真实gain后，可另算
\[
J_t=\inf_{\mathcal U_{h,\pi_+}}
\sum_i p_i[g_i+\gamma_i(L^F_{t+1}(h_i)+G_{t+1}(h_i))]-U_t^F. \tag{A11}
\]
令A为用当前G_child计算的(A8)右端，取新G=max(A,J)。
因为 \(L_F+G\le V_{\pi_+}^M\)，真实新策略值不小于(A11)中backup；
又 \(V_F^M\le U_F\)，故J也为真实gain lower。两项max仍正确且由A保证非负。
证明不需局部最坏参数跨历史共同可实现，所以对非rectangular集合仍是保守下界。
当L_F+G为负，gamma乘积必须按符号取端点；不得一律gamma_lower。

(A11)让同一p/gamma同时作用于baseline continuation与child gain，减少分别极小化的损失。
原七模型中可手算：首例5/16→11/32，uncertain-discount例3/32→15/128，
负continuation例5/16→11/32。此为独立后继推导，不修改原c98b代码/actual_v2，
本peer未执行新收紧。它也不证明π+在整个策略类最优。

### A5.3 费用、setup与fallback

同动作ID不等于同operator。新控制器先付selector费s>0，即使调用旧动作也可损失s，不能硬设fallback delta=0。此前未支付的验证/读取/规划费不能事后宣布共同sunk cost。可把费用进入真实分支g后重新证明；或对明确根支付且其它operator相同的额外完整费用给上界S，净gain≥G0−S，需G0>S。activation判断开销亦计入S；异时点费用先按原目标换算，policy-dependent planner全账单不可省。

R381 setup是独立H备份。同setup仅保排序，不保持差值。若gross gain≥G、setup成本差≤S、G≥S、同根段H'≤Msetup，则最终gain≥(G−S)/Msetup；需要同一H lift与完整根域。

### A5.4 比较对象与信息

该定理超过固定baseline，不自动超过Frozen类supremum；后者需baseline已证最优，或candidate lower超过Frozen-optimum upper。
逐历史选优表不等于共享NN可同时实现；需lookup或actor动作一致性/误差界，并计费用。
离线评分可有target，执行动作须适应合法观测。target hash可绑定身份，不自动成为actor特征。
z-cell若保留合法baseline程序，未认证可调用原程序；若要求cell只用一动作，baseline也须同样可表示。

## A6. variance-NDU/H 的独立传播

固定
\[
F_{\beta,\delta}(Y)=\mu-\beta\delta(\sqrt{1+\operatorname{Var}(Y)/\delta}-1),
\quad\beta\ge0,\delta>0,\qquad
T^aW=H^{-1}(R^a+F_p(\gamma_iW(h_i)-C_i)).
\]
R为RHS中的rate项，原训练源为delta*rate。H为固定target的递增函数，通常a u+b logcosh(u)、a>|b|。SOURCE_COEFFICIENT与PROFILE_PARAMETER实数提升不能混用；torch 80步残差诊断不是严格inverse带。

比较continuation时p、费用、gamma和动作primitive固定，gamma_i≥0。沿W到W+d整段，净payoff属于直径D的共同盒，beta*D≤1；H根段有 \(0<m\le H'\le M\)。则
\[
q_i=1-\frac{\beta(Y_i-\mu)}{\sqrt{1+\operatorname{Var}(Y)/\delta}}
\ge1-\beta D\ge0,\qquad\sum_i p_iq_i=1.
\]
T保序，同p/费用下的无穷范数Lipschitz≤max(gamma)/m。只在保存中心q≥0不足，须覆盖完整连接。

对于d≥0，积分导数及H正secant给
\[
T(W+d)-T(W)=
\sum_i\frac{p_i\gamma_i\bar q_i}{\bar H'}d_i
\ge\frac{1-\beta D}{M}\sum_i p_i\gamma_i d_i. \tag{A12}
\]
其中 \(\bar q_i=\int_0^1q_i(Y+s\gamma d)ds\)，Hbar'为两根间secant，两根相等时用对应导数。
这些系数不是物理p*gamma；lower gain用H上斜率M，不是下斜率m。

若严格backup带已接合，(A7)safe-switch仍可用。先由保序归纳V+≥VF，再用(A12)得
\[
G_t=\underline\delta_t+\frac{1-\beta D_t}{M_t}
\inf_{\mathcal U_{h,\pi_+}}\sum_i p_i\gamma_iG_{t+1}(h_i). \tag{A13}
\]
profile随动作变化时用已选动作的统一盒/M。更紧q_lower或secant包围可替换粗因子，仍须覆盖未知整段；beta*D=1时future lower可零，不能宣称未来严格margin必传到根。

STOP为直接终值/终止费operator，不混进带额外H时钟的continue随机化。它只比较值带、无future gain。吸收树须保真实支付时点。概率gate若依赖W，或参数更新改变law/成本，固定primitive微分证明不能直接沿用。

### A6.1 误差只按其单位付一次

若 baseline 近似 Vhat 的误差为e_t，同target候选backup误差epsilon_Q，真实operator对continuation为κ-Lipschitz，则
\[
B^aV_F-V_F\ge
\widehat B^a(\widehat V_{t+1})-\widehat V_t
-\epsilon_Q-\kappa e_{t+1}-e_t. \tag{A14}
\]
若误差为RHS单位，H'≥m则先除m变为epsilon_Q；已有值单位严格带不再次除m。直接区间传播可能更紧。输出误差不包含law/费用/clock/求根误差。

## A7. 最小可拒绝接受接口

以下字段独立保留，不能合并成一个PASS：

|族|必须绑定|
|---|---|
|objective|AFFINE_NDU或VARIANCE_NDU_H，utility/score/terminal、clock、价格、H lift|
|epoch|48参数/actor源码、配置、输入/有效长度、预算与动作映射|
|information|可见历史/分区、actor白名单、baseline和π+实际表示|
|coverage|全部后继/失败事件、全局模型包含性或统计覆盖事件|
|output|canonical target/覆盖历史/e_center/e_theta，部署FP桥是否存在|
|score|相同target/mask/范围、机器评分舍入桥|
|operator|真实联合law/flow/discount或H、selector/setup等费用与时点|
|numerical|baseline/candidate严格带、同continuation代与外部资格|
|policy|切换margin、exact-fallback身份、沿π+的gain递推|
|decision|DECLARED_MODEL_ONLY/WAIT_BRIDGE/NO_CERTIFIED_SWITCH/满足全部外部前件的接受|

DECLARED_MODEL_ONLY算术成功不升级actual_generator_admitted。有限经验context只保证该固定经验分布，泛化另需证据。
原缺失scalar不以r*回填，旧25/26 normal collection和新canonical目标状态各自保留。

## A8. 边界反例与最小手算

以下是代数说明，不是新执行菜单或真实生成收益。

**未观察动作不可由旧零误差认证。** 固定composite评分，speech MSE=0、image target全0。baseline image全1/2给G=-3/8，保存reference error可为0。候选image全0给G=-1/4，gain=1/8；在同baseline证据下候选image全1则G=-3/4，gain=-3/8。缺候选轨迹/law桥时，提升符号不可识别。

**不可见history不是决策信息。** hidden η=L/R概率3/4、1/4，在动作前不可见。A终值(0,-1/2)，B终值(-1/2,0)。baseline A均值-1/8，常量B均值-3/8，差-1/4。仅在η=R记录看到B的margin1/2，不允许部署“只在R换B”的不可观察策略，也不允许把该margin当全局改进。

**共有不确定性。** z∈[-1,-1/2]、baseline=z、candidate=z+1/8。真实差恒1/8，separate interval margin=-3/8。保守fallback不表示候选无效。

**额外费用。** 本轮Root原保存人工例中，最低真实gross gain=11/32，新selector费13/32使净gain=-1/16。这不是当前common-operator定理的反例，而是漏掉部署费的反例；原源码和actual_v2均保留该负结果。

**非线性不能复用affine增益系数。** 构造H(u)=2u、beta=1/4、delta=1、p=(1/2,1/2)、gamma=1。baseline child=(-1/2,-1/2)，improved child=(-1/4,-1/2)。parent真实gain为
\[
(12-\sqrt{65})/64 .
\]
它严格小于1/16，而Σp*child_gain=1/8，连仅除H斜率后的1/16也过大。
由 \(8^2<65<(129/16)^2\) 得 \(63/1024<gain<1/16\)；
(A12)用D=1/4给lower15/256，正确。H=2u仅为明确构造族，不是训练source-coefficient H的数值结论。

**负continuation端点。** V=-1、gamma∈[1/2,1]，Q∈[-1,-1/2]。一概以gamma_lower*V作lower会错；Root四端点乘法没有此问题。

**STOP时钟。** 当前立即领取g=-1值为-1。若无说明地替换成零flow、gamma=1/2的“STOP吸收”边，末端仍-1，则值变-1/2，这是另一支付时点。可用当前g=-1/future discount=0，或明确虚拟吸收后不再折扣；不可默认为继续真实时间的等价操作。

## A9. 结论范围

finite affine interval核在声明模型前件内正确；不证明全模型/全NN参数全局最优，不凭人工用例证明真实plant envelope。
canonical输出经过同target评分模量可成为terminal带；只有law/信息/费用/clock/数值/执行桥都成立，才能进入原NDU Bellman margin。
缺桥保留WAIT，宽带无正margin时fallback；fallback本身必须保持operator同一性。
原全48饱和负结果、旧scale缺字、有限正常collection缺口均不因本稿消失。

