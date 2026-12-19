# 用完整候选池的均方误差控制 partition 选择损失

## 1. 目标与积分合同

本补遗承接 [ZIP-RC 与共享目标接口](README.md) 的终端指数选择定理。它用可在 fresh 留出候选池上测量的总体平方损失，替代逐状态同时误差 e 的强前提。本文没有训练预测头、构造自然 teacher bank 或执行新的 oracle。

固定一个合法可见候选池 \(\mathcal O\)，其可选候选数满足
\(1\le M(\mathcal O)\le M_{\max}<\infty\)。真实质量 \(Q_i\in[q_-,q_+]\)，风险 \(\eta>0\) 固定，
\[
 Y_i=e^{-\eta Q_i}\in[A,B],\quad
 A=e^{-\eta q_+}>0,\quad B=e^{-\eta q_-},\quad
 a_i(\mathcal O)=E[Y_i\mid\mathcal O].
\]
预测头 \(\widehat a_i\) 只用合法可见信息，并被截到同一个 \([A,B]\)。这是对预测值的域约束，没有裁剪真实 reward 或改动生成 law。因 \(a_i,Y_i\) 均在该区间，截断不会增加对它们的平方误差。

共同已付/已知成本 \(C=C(\mathcal O)\) 对 \(\mathcal O\) 可测，记 \(w=e^{\eta C}>0\)。所有被比较的 partition 及 \(Z^*\) 要严格正且有限；下面每个使用的矩也须有限。风险为0时应使用独立的平均质量选择接口。浮点下极小风险或指数溢出仍须遵循已有数值域/近中性合同，本文的实数公式不授予全域 F64 保证。

令
\[
 e_i=\widehat a_i-a_i,\quad
 S(\mathcal O)=\sum_{i=1}^{M(\mathcal O)}e_i^2.
\]
选择器满足非负近似误差
\[
 \widehat a_{\widehat I}\le\min_i\widehat a_i+\epsilon(\mathcal O).
\]
有限合法 mask 内的精确 argmin 可取 \(\epsilon=0\)；若有额外求解近似，须给实际界。

## 2. 从总体 MSE 到真实选择损失

记 \(i^*\in\arg\min_i a_i\)。逐点有
\[
 0\le a_{\widehat I}-a_{i^*}
 \le |e_{\widehat I}|+|e_{i^*}|+\epsilon
 \le2\sqrt S+\epsilon.                                \tag{1}
\]
因此在固定 root 条件下
\[
 \Delta Z:=Z_{\widehat I}-Z^*
 \le2E[w\sqrt S]+E[w\epsilon].                         \tag{2}
\]
这里及后面暂省略同一个 root 的条件符号，不把它转换成别的 prompt 目标。

若 \(Ew^2<\infty\)、\(ES<\infty\)，Cauchy–Schwarz 给出
\[
 \Delta Z\le
 2\sqrt{Ew^2\;ES}+E[w\epsilon].                        \tag{3}
\]
同样，对所用矩有限的固定 \(t\in\{0,1,2\}\)，
\[
 E[w\sqrt S]
 =E[w^{1-t/2}\sqrt{w^tS}]
 \le\sqrt{Ew^{2-t}\;E[w^tS]}.                         \tag{4}
\]
\(t=2\) 时第一因子为1；\(t=1\) 时得到
\(\sqrt{Ew\;E[wS]}\)。只需任一组矩有合法上界，不要求所有路线同时可用。

一旦有 \(\Delta Z\le D<\infty\)，真实 CE 选择 regret 满足
\[
 {\rm CE}^*-{\rm CE}_{\widehat I}
 \le \eta^{-1}\log(1+D/Z^*)
 \le \eta^{-1}\log(1+D/z_{\min})                       \tag{5}
\]
其中第二步需要已证明的共同 \(Z^*\ge z_{\min}>0\)。固定有界质量和有界成本可提供该条件；不能把可能为0的经验估计塞进分母。

### weighted 路线不是总更紧

若 \(w=1,2\) 各以1/2发生，且 \(S=1\) 仅在 \(w=2\) 时成立，
\[
 \sqrt{Ew^2 ES}=\sqrt{5/4}<\sqrt{E[w^2S]}=\sqrt2.
\]
若 \(S=1\) 仅在 \(w=1\) 时成立，则
\(\sqrt{E[w^2S]}=\sqrt{1/2}<\sqrt{5/4}\)。
所以直接 weighted loss 能保留成本–误差关系，但不能无条件宣称更紧。对一个事前固定的有限路线集合同时验证上界后，可以合法取最小值；只报告事后最有利而未做联合覆盖的路线不够。

## 3. 真实标签平方损失的分解

定义完整池标签损失
\[
 \ell_t=w^t\sum_i(\widehat a_i-Y_i)^2 .
\]
由于 \(\widehat a_i\)、\(w\) 和候选 mask 都对 \(\mathcal O\) 可测，
\[
 E[\ell_t\mid\mathcal O]
 =w^t S+
   w^t\sum_i\operatorname{Var}(Y_i\mid\mathcal O).       \tag{6}
\]
交叉项消失来自 \(E[Y_i-a_i\mid\mathcal O]=0\)。这里只相加各候选的平方损失，**不要求候选池内的质量标签独立**。故
\[
 E[w^tS]\le E\ell_t.                                  \tag{7}
\]

这个上界含不可约的条件标签方差，可能较松；没有把 total prediction loss 误称为纯 approximation error。它也不需要声称网络已经达到最小训练损失。特征压缩、拟合和表示误差都会出现在实际留出损失中。

正的 \(\mathcal O\)-可测训练权重 \(w^t\) 不改变无限表示能力下每个条件点的 Bayes 回归目标 \(a_i\)。若权重依赖未观测真实质量或未来随机费用，则一般变成不同的加权条件均值，(6)不能按现形式使用。未来随机费用应先进入完整净收益的指数标签，或重新声明条件模型。

损失需要按完整池求和。若日志只存候选平均损失，固定 M 时要乘回 M；随机 M 时可使用 \(M_{\max}\) 的保守转换，不能默认变长候选表与目标池分布等权。

## 4. 一次 fresh 完整池校准的有限样本保证

现在增加可实施的有界条件：
\[
 c_-\le C\le c_+,\qquad
 w_-=e^{\eta c_-}\le w\le w_+=e^{\eta c_+}<\infty.
\]
预测头、完整池生成 law、候选/费用合同及全部阈值，在读取校准样本前冻结。取得 n 个独立同分布的**完整池**，每个池保留其全部候选标签和费用。其内部允许任意相关，包括共同 target。

令 \(L_{\max}=M_{\max}(B-A)^2\)。对 \(t\in\{0,1,2\}\)，
\[
 0\le\ell_t\le w_+^t L_{\max}.
\]
给每个所用统计量事前分配失败概率 \(\delta_t\)。一侧 Hoeffding 及明确的平均数值误差包络 \(e_{t,\rm num}\ge0\) 给
\[
 U_t=\min\left(w_+^tL_{\max},
 \overline\ell_t+
 w_+^tL_{\max}\sqrt{\frac{\log(1/\delta_t)}{2n}}
 +e_{t,\rm num}\right)
 \ \ge E\ell_t                                       \tag{8}
\]
在概率至少 \(1-\delta_t\) 的事件上成立。这个数值项须有依据，不能因为采用 F64 就默认为0。

若还想从样本估计 \(T_s=Ew^s\)（\(s=1,2\)），可用
\[
 \widehat T_s^+=\min\left(w_+^s,\;
 \overline{w^s}+
 (w_+^s-w_-^s)\sqrt{\frac{\log(1/\delta_s')}{2n}}
 +e_{s,\rm num}'\right).                             \tag{9}
\]
也可直接用确定上界 \(w_+^s\)，不额外耗失败概率。约定 \(T_0=1\) 精确。若 \(\epsilon=0\)，组合(4)、(7)给
\[
 D_t=2\sqrt{\widehat T_{2-t}^+U_t},\qquad
 \Delta Z\le \min_{t\ {\rm admitted}}D_t.              \tag{10}
\]
所有使用的 \(\delta_t,\delta_s'\) 之和必须不超过总 \(\delta\)。这些统计量可来自同一批完整池；联合界不要求它们相互独立。

若求解误差非零，再加 \(E[w\epsilon]\) 的合法上界，例如 \(w_+\epsilon_{\max}\)，或为有界变量 \(w\epsilon\) 另分配一个样本置信事件。统计保证是“有至少 \(1-\delta\) 的校准概率，部署 population regret 满足此界”，不是每个请求必然选对，也不是永远不会错误接受。

实际 label 只来自被选中的候选时，不能直接使用完整池的 \(\ell_t\)。需要全池离线标签，或另有正覆盖、可控权重的抽样估计合同。一个 pool 中的 M 个候选也不能被算成 M 个独立校准单位。

## 5. 分布、候选选择与 prompt 目标

上述保证依赖校准 law 与部署完整池 law 一致。若两者在共同有界空间上的 TV 不超过 \(\rho\)，部署的 \(E\ell_t\) 上界还须增加 \(w_+^tL_{\max}\rho\)。若(10)使用样本估计的 \(T_s=Ew^s\)，它也须增加 \((w_+^s-w_-^s)\rho\)；样本估计的 \(E[w\epsilon]\) 同样增加该变量的已知幅宽乘 \(\rho\)。不能只修正 loss 后沿用旧的全部 \(D_t\)。可改用确定的 \(w_+^s\)、\(w_+\epsilon_{\max}\) 上界，或用不需估计 \(T_s\) 的 t=2 路线，但该路线的 weighted loss 仍须修正。修正后可按已知全域上限截紧。

没有已证 shift 界时应使用新的实际部署 law 评估；若 \(\rho\) 自身有统计失效概率，也须计入总 alpha。pool law 包含观察、target/环境、全部候选、费用和合法 mask，而不只是输入 caption 的边际。

训练 head 或选择模型后才使用独立校准集。若从同一校准集选择多个 head、候选生成策略或费用参数，需预声明有限族的联合事件、有效 uniform 类界或新批次。顺序查看结果也须事前分配 alpha 或使用已证的顺序方法。

一个容易混淆的条件是跨 prompt pooling。若 n 个 pool 来自随机 prompt 的混合总体，那么(8)–(10)约束的是该明确 joint-root law 的期望。它不能直接冒充每个 prompt 的条件保证，也不能把“平均 conditional CE”改写为“pooled partition 的 CE”。如果目标是平均 conditional CE，应为声明的 prompt 分层分别给出条件 \(D_x,z_{\min,x}\)，再按原权重平均相应(5)，或另外证明足够的统一条件；本文不默认这些额外条件已经成立。

同样，固定 caption–target 对下的 noise 重复，与每个 pool 重新抽取 target 的完整世界采样，是两种不同 law。共享一个目标的多个输出不能自动算作跨目标 IID 证据；也不能为了制造独立性而把原本应共享的 target 逐候选重抽。

## 6. 可对接 MUNI 的正 partition head

### 已完成候选池的终端选择

合法输入为实际已付费的 prefix/output 特征、caption condition、时间、预算与实际已知费用。输入不含目标图像、target norm、gallery label 或未付费的 future velocity。预测头返回同一风险参数下的正区间值 \(\widehat a_i\)，selector 在合法 mask 内取 argmin。冻结外部 scorer 在离线监督/校准中产生 \(Y_i\) 标签，部署不读取它。

特征可以少于完整 \(\mathcal O\)，但表示误差会留在(6)中；不能因此称 encoder 已经充分。MUNI 不自带可免费复用的保留词表 logits，head 与 feature 构造、mask/argmin、数据搬运仍须有真实费用。

### 当前状态选择一个完整执行计划

还可在合法当前状态 S 上，给每个有限、已固定的完整计划 a 定义
\[
 Y_a=e^{-\eta R_a},
 \qquad a_a(S)=E[Y_a\mid S].
\]
这里 \(R_a\) 已包括该计划真实未来费用；它可以是“现在 FINISH”或“沿声明网格执行到指定位置再真实 FINISH”，而不是在中途直接把 state 冒充最终输出。此时同样的回归与选择证明适用；只需将共同过去费用单独处理，或直接把它一并放入所有 net 标签。

完整离线 bank 可以生成同一世界下的全计划标签，但其计算费用属于离线工作。部署仍须真实执行被选计划，不能既免费读取整库，又声称节省了生成它的成本。若在线已有缓存，必须先把缓存影响反映到所有计划的实际剩余费用与合法性中。

这个 head 证明的是有限 complete-plan 类中的风险选择。逐步再次规划的 hazard policy 会改变访问状态与未来 law，不能仅凭一批旧状态的 MSE 宣称全动态最优；需要已有 [policy improvement](../risk_sensitive_policy_improvement/README.md) 或部署误差桥的额外条件与覆盖。

### 最小冻结训练/校准合同

训练前固定：目标 law、scorer、风险、完整回报范围、正 head 范围、可见特征、候选/计划定义、mask、head/feature/decoder 实际费用、训练与校准分组、统计路线/alpha、数值误差和行为失败规则。训练目标可用完整池的普通或预声明加权 label MSE；优化方法不改变这些统计结论的前提。

如果支付预测头后预算只剩一个合法终点，强制终止接口无需虚构一次 policy/head 决策。不同控制算法的计算费用必须按实际发生计入；付费 head 类内的 regret 不证明它优于不运行该 head 的廉价 STOP 算法。

验收保留全部校准 pool 的原始预测、合法 mask、外部标签、费用与损失，按已冻结 head/source/data 身份计算(8)–(10)，并继续做 fresh actual-law 候选与基线的真实效用比较。MSE界可说明选择风险有多大，不能将一个未产生收益的新 head 自动作为自然质量改进发布。

## 7. 本次交付状态

本次新增的是可测量的 population-error 路线及其训练/校准合同；没有运行自然模型、训练预测器、生成校准数据或把条件结论记成已取得的提升。标签分解、Cauchy–Schwarz 和有界样本界是经典机制在本仓接口上的应用，仍属于固定目标、固定可行类的 entropic 子类。
