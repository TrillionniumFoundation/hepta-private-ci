# B2 五动作 action CE：冻结推断策略后的有限时域误差界

## 0. 结论、对象与未作出的声明

本文接通冻结 B2 的**动作风险 CE**，不把它替换成 outer max，也不把它与前一份 Gaussian entropic continuation 代理混为同一算子。当前源码风险参数是 \(\eta=4\)，动作索引为 Stop 与四个模态 continuation；当前实验用 inverse_temperature \(=4\) 从 critic 的五个预测值产生一次 soft policy。

比较真实与近似价值时，必须固定已推断的同一 \(\pi\)、support、费用、物理 owner、event law 和偏好系数。固定策略 CE 单调、平移等变且 sup 范数 1-Lipschitz。前一份有限时域传播器可把“所选动作误差”替换成 CE 扰动项，把“同表选择残差”替换成
\[
 \gamma_t(x)=\max_{a\in A_t(x)}\widehat Q_{t,a}(x)
                   -C_{\pi_t(x)}(\widehat Q_t(x))\ge0.
 \tag{0.1}
\]
**\(\gamma\) 不能省略。** 即使动作表完全准确，一个分散的 soft policy 一般仍次于完整 simplex 上的最优单动作。直接 regret 界不含当前 scalar critic residual \(r_t\)，但保留未来 residual、动作近似误差和当前 \(\gamma_t\)。

这是固定问题的条件误差界，不证明当前 critic 已有 uniform error，也不证明共享 NN 权重全局最优。本文没有导入候选、运行 B2、新案例、模型/native/codec 或目标读取。随附 Fraction 模块只是源码接口设计，未作功能资格。B2 本身仍是 root 加八个付费端点的研究 profile；多层递归是本片的数学扩展，不能声称它已经在 B2 实跑。

## 1. 对应冻结源码

SOURCE_PINS.json 列完整原字身份、准确函数行及阅读范围。

| 来源 | 实际语义 | 本文接口 |
|---|---|---|
| visible_modal_critic.forward | 22 个可见特征、115 参数、五个 values；uniform_error_proved=False | \(\widehat Q\) 是预测，不自动有误差半径 |
| soft_policy / validate_policy | allowed support 上 exp(temperature × values)；保存 policy/log_policy；floor=0；验证不重算 policy | 推断后冻结策略，真值比较不重新调用 soft_policy |
| modal_finite_table.generate_row | critic/policy 在完整 hard 输出封口和目标释放、评分前生成并保存 identity | 不用目标 Q 表重选策略 |
| natural400_objective_adaptive_actor_native._ce | 直接对 log_mass−4×values 做 log-sum-exp，没有再归一化 mass | 第 3 节区分 raw log 词和规范化 law |
| modal_finite_objective.evaluate_row | Stop=static mask15；四个 continuation 经 C0；action CE 后减 critic fee | \(T_a\) 与公共后置费 \(c\) |
| 同文件 aggregate | context CE、external path CE、16 个静态 comparator 分开 | 不把外部 CE 等同递归 NDU |
| mm4_fees | terminal fee 在 C0 前；current/root 在 C0 后；critic 在 action CE 后；静态 bypass 不付 critic | 不跨非现金可加的 C0 移动费用 |
| modal_error_contract.whole_box | 固定正二原子 law/系数，整盒单调性的充分门；不证明盒不变性/IEEE | 动作单调与域条件须另外成立 |
| mm4_training.build | shared critic 只做固定 baseline payoff 的 routing partial pullback | 不等于 uniform Bellman-error 资格 |

原 objective vendor 的整树入口仍是旧三动作 qualification。B2 复用 _ce、_context 和记录 helper；五动作实际组装在 modal_finite_objective.evaluate_row，不能因 vendor 中旧三列表而误认当前只有三动作。

费用对应的实数表达是
\[
 \begin{split}
 Q_0&=G_{\mathrm{static},15}-c_{\mathrm{static},15},\\
 Q_m&=F_m^{-1}\!\left(
 \operatorname{mean}_{w_m}(G_{m,\pm}-c_{\mathrm{terminal},m})
 -A_mR(Z_m)\right)
 -c_{\mathrm{current},m}-c_{\mathrm{dynamic\ root}},
 \quad m=1,\ldots,4,\\
 J_\pi&=C_\pi(Q_0,\ldots,Q_4)-c_{\mathrm{critic}}.
 \end{split}
 \tag{1.1}
\]
其中 \(F_m(y)=(1+\rho_m)y+\kappa_my^3\)；同一 law 定义均值与 \(Z_m\)。F64 原返回还需独立数值桥。比较中不得重训 owner 或改变偏好参数。

## 2. 固定规范化 action CE 的性质

令 \(A\) 为非空有限可行集，非空 \(S\subseteq A\) 为策略支持；支持内 \(\pi_a>0\)，\(\sum_S\pi_a=1\)，支持外零。所有 \(q_a\) 有限，
\[
 C_\pi(q)=-\frac1\eta\log\sum_{a\in S}\pi_ae^{-\eta q_a},
 \qquad \eta=4.
 \tag{2.1}
\]
比较过程中 \(S,\pi\) 固定。

### 2.1 正权、单调、平移与 1-Lipschitz

若 \(q\le q'\)，则指数和在 \(q\) 处较大，从而 \(C_\pi(q)\le C_\pi(q')\)。又
\[
 C_\pi(q+s\mathbf1)=C_\pi(q)+s.
 \tag{2.2}
\]
因此 \(\|q'-q\|_\infty\le e\) 蕴含
\[
 |C_\pi(q')-C_\pi(q)|\le e.
 \tag{2.3}
\]
导数为
\[
 \partial_{q_a}C_\pi(q)=
 w_a(q):=\frac{\pi_ae^{-\eta q_a}}{\sum_b\pi_be^{-\eta q_b}},
 \qquad w_a>0,\quad\sum_aw_a=1.
 \tag{2.4}
\]
这个风险倾斜 posterior 一般不是 \(\pi\)，沿比较路径也不是固定 baseline posterior。不能直接用 \(\sum\pi_ae_a\) 替代误差传播。

### 2.2 同一中心表上的精确误差盒

给定 \(\widehat q\)、非负向量 \(e\)，设
\[
 \widehat w_a=\frac{\pi_ae^{-4\widehat q_a}}{\sum_b\pi_be^{-4\widehat q_b}},
 \qquad
 \mathcal M_\pi(e;\widehat q)
 =\frac14\log\sum_{a\in S}\widehat w_ae^{4e_a}.
 \tag{2.5}
\]
若 \(|q_a-\widehat q_a|\le e_a\)，单调性给
\[
 C_\pi(\widehat q-e)\le C_\pi(q)\le C_\pi(\widehat q+e).
 \tag{2.6}
\]
下侧偏差精确为
\[
 C_\pi(\widehat q)-C_\pi(\widehat q-e)=\mathcal M_\pi(e;\widehat q).
 \tag{2.7}
\]
上侧偏差为 \(-\frac14\log\sum\widehat w_ae^{-4e_a}\)。由 Cauchy–Schwarz，
\[
 (\sum\widehat w_ae^{4e_a})(\sum\widehat w_ae^{-4e_a})\ge1,
\]
它不超过 (2.7)。因此
\[
 |C_\pi(q)-C_\pi(\widehat q)|
 \le\mathcal M_\pi(e;\widehat q)\le\max_{a\in S}e_a.
 \tag{2.8}
\]
这是整个误差盒的包围，不是用一个点的 posterior 冒充跨盒导数。

若 Stop 误差零、continuation 误差上界均为 \(d\)，令 \(\widehat w_C=\sum_{a\ne0}\widehat w_a\)，则
\[
 \mathcal M_\pi=\frac14\log(1-\widehat w_C+\widehat w_Ce^{4d}).
 \tag{2.9}
\]
它一般不等于 \(\widehat w_Cd\)，更不等于 \((1-\pi_0)d\)。若 \(0\le d\le D\)，可用的线性上界系数为
\[
 \frac{\widehat w_Ce^{4D}}{1-\widehat w_C+\widehat w_Ce^{4D}}.
\]
仅有 \(\pi_0\) 下界不足以断言更小的全域收缩常数。

### 2.3 理论 simplex 最优与固定 soft policy

规范化 CE 位于支持内最小/最大值之间。完整 simplex 包含 Dirac 顶点，故
\[
 \max_{\pi\in\Delta(A)}C_\pi(q)=\max_{a\in A}q_a.
 \tag{2.10}
\]
若只允许严格正概率，则一般只是相同 supremum；有概率 floor、受限 NN 参数或固定 softmax 时不能声称该最优值已可达到。

固定策略的同表 gap 是
\[
 \gamma(\widehat q,\pi,A)=\max_{a\in A}\widehat q_a-C_\pi(\widehat q)\ge0.
 \tag{2.11}
\]
即使 \(\widehat q=q\)，它也可为正。所以一般的同表 \(2\epsilon\) 界必须是
\[
 \max_aq_a-C_\pi(q)\le\gamma(\widehat q,\pi,A)+2\epsilon,
 \quad \|q-\widehat q\|_\infty\le\epsilon.
 \tag{2.12}
\]
只有同表选择 argmax 等保证 \(\gamma=0\) 的情形才可删去它。

### 2.4 B2 理想实数 softmax 的特殊恒等式

若恰在实数上 \(\pi_a=e^{4\widehat q_a}/Z\)，同一支持有 \(k\) 项，则逐项相消给
\[
 C_\pi(\widehat q)=\frac14\log\frac{\sum_ae^{4\widehat q_a}}k,
 \quad\widehat w_a=\frac1k,\quad
 0\le\gamma\le\frac{\log k}4\le\frac{\log5}4.
 \tag{2.13}
\]
这是理想实数公式，不能宣称 F64 保存词逐字满足。它也不是在真值比较中重算 softmax 的许可：固定 \(\pi\) 时中心导数是均匀 posterior；复合函数 \(q\mapsto C_{\mathrm{softmax}(4q)}(q)\) 的总导数则是 softmax。两者函数与比较语义不同。

## 3. 保存 log 词与规范化 law

原 _ce 实现
\[
 C_\ell^{\mathrm{raw}}(q)=-\frac14\log\sum_ae^{\ell_a-4q_a}.
 \tag{3.1}
\]
把保存有限 F64 log 词视为精确实数，设 \(m_a=e^{\ell_a}\)、\(W=\sum m_a>0\)、\(\pi_a=m_a/W\)、\(b=\frac14\log W\)。则
\[
 C_\ell^{\mathrm{raw}}(q)=C_\pi(q)-b.
 \tag{3.2}
\]
固定正有限 mass 即使未归一，仍单调、平移等变、1-Lipschitz；改变的是常数保持、概率解释和规范化参考的偏移。保存 policy 数组的词不必精确等于 \(e^{\ell_a}/W\)。

本文非负 regret 和完整 simplex 最优以规范化 law 为对象。要对 raw 返回应用，必须另加 \(b\) 的区间以及实际 exp/log、C0、费用转换等 F64 误差；不能通过自由缩放 raw mass 来“优化 simplex”。具体地
\[
 (\max q-c)-(C_\ell^{\mathrm{raw}}(q)-c)
 =\max q-C_\pi(q)+b.
 \tag{3.3}
\]
\(b\) 可正可负，raw 值超过规范化最优不能据此称策略更优。只有另立“所有比较策略共享同一总质量 W”的合同，两边公共的 \(b\) 才抵消。

源码明确保留 raw_F64_logs_are_not_a_normalized_real_law_certificate=True。本片不把 (3.2) 宣称为全 IEEE 证明，也不修改/重新归一原保存数组。

## 4. 有限时域假设：不借未声明的经典 HJB 解

令 \(t=0,\ldots,N\)，状态包括所需物理状态、可见信息和整数预算。每个 \(t<N,x\) 的非空可测有限动作集 \(A_t(x)\subseteq\{0,\ldots,4\}\) 包含 Stop。这里只作有限次向后递归，不预设经典 PDE 解或一般连续时间 DPP。

固定 terminal \(g\)。\(T_{t,a}\) 包含动作即时 terminal/current/root 费用及真实 continuation，但暂不含全动作公共 critic 费 \(c_t(x)\)。要求：

1. 比较路径上 owner、输入、事件 law、偏好参数、费用、support 和预算状态意义固定，策略可容许。有限状态用合法索引；一般状态须有可测性、feedback admissibility 与拼接闭包。本片不自动证明这些。
2. 所有 \(V^*,V^\pi,U\) 及比较路径后继函数位于同一已验证域，\(T_{t,a}\) 对 continuation 单调。
3. 有非负、单调、正齐次误差算子 \(D_{t,a}\)，使
   \[
   |v-w|\le e\ \Longrightarrow\
   |T_{t,a}v-T_{t,a}w|\le D_{t,a}e.
   \tag{4.1}
   \]
   可取 \(D_{t,a}e=L_{t,a}\max_{\mathrm{successors}(a)}e\)，或有证明的正 kernel 包围。Stop 必须 \(D_{t,0}=0\)；其当前 payoff/fee 误差仍保留。
4. C0 的 \(D_a\) 须有整个共同盒的非负子偏导及和界，并单独有盒不变性。action CE 的单调不会修复非单调 C0。源码 whole_box 只是其声明范围内的充分门；两行实际值不自动给全域门。
5. 有任意比较函数 \(U_t\)、近似动作表 \(\widehat Q_{t,a}\)、公共费 \(\widehat c_t\)，以及 externally justified 非负界
   \[
   |\widehat Q_{t,a}-T_{t,a}U_{t+1}|\le\epsilon_{t,a},\quad
   |c_t-\widehat c_t|\le\zeta_t,\quad |g-U_N|\le e_N.
   \tag{4.2}
   \]
   有限样本 MSE、routing gradient 或两开发 context 点误差都不是 uniform \(\epsilon\)。
6. \(\pi_t(x)\) 由同一 \(\widehat Q_t(x)\) 或已冻结可见规则产生，随后固定为状态到概率的映射；真值比较不对 \(T_aV\) 重算策略。支持 \(S_t(x)\subseteq A_t(x)\) 非空且规范化。

定义规范化参考问题
\[
 \begin{split}
 V_N^*&=V_N^\pi=g,\\
 V_t^*&=\max_{a\in A_t}T_{t,a}V_{t+1}^*-c_t,\\
 V_t^\pi&=C_{\pi_t}\big((T_{t,a}V_{t+1}^\pi)_a\big)-c_t.
 \end{split}
 \tag{4.3}
\]
第一条对应完整 simplex 理论最优；第二条是冻结 policy 的递归。由反向归纳、动作单调和 \(C_\pi\le\max\)，\(V_t^*\ge V_t^\pi\)。这是固定有限动作问题，不是当前 NN 权重全局最优或全部可达物理策略的结论。

## 5. 逐点误差与直接 regret

在固定 \(t,x\) 省略下标，定义
\[
 \widehat M=\max_{a\in A}\widehat Q_a-\widehat c,\quad
 r=|U_t-\widehat M|,\quad
 \widehat P=C_\pi(\widehat Q)-\widehat c,\quad
 \gamma=\widehat M-\widehat P.
 \tag{5.1}
\]
若下一层已有 \(|V^*_{t+1}-U_{t+1}|\le E^*_{t+1}\) 和
\(|V^\pi_{t+1}-U_{t+1}|\le E^\pi_{t+1}\)，令
\[
 e_a^*=\epsilon_a+D_aE^*_{t+1},\qquad
 e_a^\pi=\epsilon_a+D_aE^\pi_{t+1}.
 \tag{5.2}
\]
由 (4.1)–(4.2)，两真实动作表分别在
\(\widehat Q\pm e^*\)、\(\widehat Q\pm e^\pi\) 内。可取
\[
 \begin{split}
 E_t^*&=r+\max_{a\in A}e_a^*+\zeta,\\
 E_t^\pi&=r+\gamma+\mathcal M_\pi(e^\pi;\widehat Q)+\zeta.
 \end{split}
 \tag{5.3}
\]
第一式是 max 的 1-Lipschitz 和公共费误差；第二式用 (2.8) 及
\(|U_t-\widehat P|\le r+\gamma\)。从 \(E_N^*=E_N^\pi=e_N\) 逆序即可证明全部层。用合法 \(\overline\gamma\ge\gamma\)、\(\overline{\mathcal M}\ge\mathcal M\) 替换也成立。

### 5.1 当前 \(2r_t\) 消去，未来 residual 保留

不经由两次 \(U_t\) 的绝对误差相加。真实公共 \(c_t\) 直接抵消，由动作表盒可得
\[
 \begin{split}
 0\le R_t:=V_t^*-V_t^\pi
 &\le \max_a(\widehat Q_a+e_a^*)-C_\pi(\widehat Q-e^\pi)\\
 &=\gamma+
 [\max_a(\widehat Q_a+e_a^*)-\max_a\widehat Q_a]
 +\mathcal M_\pi(e^\pi;\widehat Q)\\
 &\le\gamma+\max_a e_a^*+\mathcal M_\pi(e^\pi;\widehat Q).
 \end{split}
 \tag{5.4}
\]
当前 \(r_t\) 没有出现；未来 residual 仍在两个后继 envelope 中。用 (5.3) 作
\(E_t^*+E_t^\pi-2r_t\) 也是有效界，但多付 \(2\zeta_t\)；相同真实公共费的 (5.4) 又省去这两个当前公共费近似项。

这只适用于两个参考策略使用**同一个真实公共费**。免 critic 的静态 comparator、不同收费状态、normalized 与 raw log 值比较，均不能随意取消差异费用或质量偏移。

### 5.2 不计算 exp/log 的保守版

由 (2.8)，
\[
 \begin{split}
 E_t^\pi&\le r+\overline\gamma+\max_{a\in S}e_a^\pi+\zeta,\\
 R_t&\le\overline\gamma+\max_{a\in A}e_a^*+\max_{a\in S}e_a^\pi.
 \end{split}
 \tag{5.5}
\]
随附 Fraction-only 模块只计算此定义，不自行证明 \(\overline\gamma\)、动作误差和域前提。精细 (5.4) 需另有严格 CE 区间计算；普通 F64 返回不能冒称有理上界。

## 6. 统一常数、折扣与零时域

在全部比较域，设 \(r_t\le\bar r_t\)、\(\gamma_t\le\bar\gamma_t\)、
\(\epsilon_{t,a}\le\bar\epsilon_t\)、\(\zeta_t\le\bar\zeta_t\)，
\(D_{t,a}e\le L_t\|e\|_\infty\)，\(0\le L_t\le1\)。令
\(\delta_t=\bar\epsilon_t+\bar\zeta_t\)、
\(\Lambda_{s,t}=\prod_{j=s}^{t-1}L_j\)（空积 1）。可用
\[
 E_t^*=\bar r_t+\delta_t+L_tE_{t+1}^*,\quad
 E_t^\pi=\bar r_t+\bar\gamma_t+\delta_t+L_tE_{t+1}^\pi.
 \tag{6.1}
\]
对 \(N\ge1\)，把公共费也并入 local error 的保守统一格式为
\[
 R_0\le
 2\Lambda_{0,N}\bar e_N+\bar\gamma_0+2\delta_0
 +\sum_{t=1}^{N-1}\Lambda_{0,t}
      (2\bar r_t+\bar\gamma_t+2\delta_t).
 \tag{6.2}
\]
没有 \(\bar r_0\)，但未来 \(\bar r_t\) 仍在。若用 (5.4) 的相同公共费抵消，当前 \(2\delta_0\) 可改为 \(2\bar\epsilon_0\)，未来 fee error 仍传播。

若 native 实数门提供 \(L_t\le(1+\rho_t)^{-1}\)，只用于 continuation 敏感度；当前 Stop payoff 误差、当前 \(\gamma_t\) 和后置费误差不能额外乘 \(L_t\)。后置 fee 局部误差系数为 1；C0 前 child fee 则用实际子值敏感度，二者不能跨逆算子交换。

\(N=0\) 时双方等于同一个 \(g\)，**真实 regret 恰为 0**。\(2\bar e_N\) 此时只是重复三角不等式带来的冗余，不是最紧策略界或真实 regret。

## 7. Stop 单支持与强静态

### 7.1 Stop policy 的未来传播为零，不等于最佳竞争动作也无未来

若 \(S=\{0\}\)、规范化质量 1，则
\[
 C_\pi(q)=q_0,\quad
 \gamma=\max_{a\in A}\widehat Q_a-\widehat Q_0,\quad
 e^\pi_0=\epsilon_0,\quad
 \mathcal M_\pi(e^\pi;\widehat Q)=\epsilon_0.
 \tag{7.1}
\]
policy 误差没有后继条。若 allowed 也只有 Stop，两个真实问题完全相同，regret 恰为 0。

**若 comparator 的 allowed 仍有 continuation，不能把最优侧 \(D_aE^*_{t+1}\) 删掉。** 总是 Stop 的 policy 可以错过真正有利的未来；其评价不依赖未来，不意味着相对更大策略类的机会损失不依赖未来。

当前 B2 soft policy 在全部 allowed 动作上正质量，固定 allowance 允许五动作，未实现部署 sampler。Stop-only 是数学退化情形和未来接口边界，不是假称已运行过此种部署。

### 7.2 routed Stop 不等于免费 constant-static

同一行免费 mask15 值 \(S_{15}=Q_0\)，routed Stop 是 \(Q_0-c_{\mathrm{critic}}\)。零 continuation 质量也不会省去已定义的 critic 费；原规范价格 \(1/2000\) 未声称硬件秒数校准。
\[
 J_\pi-S_{15}=C_\pi(Q)-Q_0-c_{\mathrm{critic}}.
 \tag{7.2}
\]
若 \(|Q-\widehat Q|\le e\)，一个充分严格增益门是
\[
 C_\pi(\widehat Q-e)
 -(\widehat Q_0+e_0)-c_{\mathrm{critic}}>0.
 \tag{7.3}
\]
raw-log 偏移及数值误差另扣最坏上界。其他静态 mask 使用自己的完整费用和 upper interval，不能改成已执行四 block 的 routed-prefix 价格。

完整 simplex oracle 只最优于当前五项菜单（mask15 Stop、四 continuation），不包括全部16免费静态 masks，不代替固定 Direct，也不保证胜过开发表中的强静态 comparator。不同信息与容量预算还须独立比较。

## 8. Context CE、Gaussian entropic 代理与可应用范围

同一规范化 context law 也满足第 2 节：逐行误差可用 context posterior 的 (2.5) 聚合，或保守取最大。两边 context law 必须相同；选删负行、改 participant 权重或目标侧重选 policy 会改变问题。_context 保存的 \(-\log n\) F64 词也有第 3 节语义，不能悄悄当作精确均匀概率。

action CE 是给定动作值的有限维聚合；Gaussian entropic 代理在物理 innovation 积分内部用另一参数 \(\tau\) 近似 continuation，位于不同层：

1. affine/Gaussian 或额外光滑余项条件成立时，代理偏差进入动作局部 \(\epsilon_{t,a}\)，\(F^{-1}\) 收缩只计算一次。
2. action CE 再按本报告传播，不能因 \(\eta=4\) 就把它与 \(\tau\) 合并。
3. 原 Gaussian 直接 tanh-risk 算子可能非单调；外层 action CE 的正权不能修复它。作为真 \(T_a\) 仍须全域比较前提，小步一致不等于有限 \(h\) 同一算子。

本片可以条件性接入固定 source/owner/law/fees 的有限策略问题；不能把 B2 两行实际结果、一次训练更新、旧九案或本源码静读升级为全域、全 IEEE 或自然任务泛化证明。
