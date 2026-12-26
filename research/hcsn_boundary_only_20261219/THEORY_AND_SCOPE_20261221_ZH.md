# HCSN：自由边界神经动力学、噪声辨识与训练路径

日期：2026-12-21，America/New_York。本文区分原论文结论、神经模型的新增设计、仓库实现和本轮实验，不能将四者互相替代。

## 1. 结论与研究定位

可以以 He–Xiong 的扩散、首达、内生停止边界和解析价值函数构造结构化连续时间神经元；价值函数可以成为可解释、可微的局部算子。重复发放还必须增加 reset、不应期和质量守恒。仅将输出从 0/1 改为连续边界，不会自动消除事件时间或 reset 的不可微性。

最可信的近期定位是**连续时间编码器、事件流/传感器算子或现有大模型的低维动态模块**，而不是已证明优于 Transformer 的全模态基础模型。解析结构使局部辨识、前向灵敏度、变量投影和可回滚的参数编辑更容易；它不意味着任意网络都存在高效闭式训练解。

本轮的新问题不是再次展示理想无噪声逆，而是：既有五参数解析辨识在真实的测量噪声下是否仍有同质量时间收益，以及完整轨迹前向灵敏度能否修复统计效率损失。

## 2. 原论文的精确对象

主源：Zhiguo He and Wei Xiong, “Rollover Risk and Credit Risk”, *Journal of Finance* 67(2), 391–430 (2012), [DOI](https://doi.org/10.1111/j.1540-6261.2012.01721.x)，[作者 PDF](https://www.princeton.edu/~wxiong/papers/rollover.pdf)。2010 年 NBER 版本不是正式刊出年份。

设总债务本金、总票息和到期长度为 \(P,C,m\)，单位新发债本金与票息为 \(p=P/m,c=C/m\)。风险中性资产动力学为

\[
dV_t=(r-\delta)V_tdt+\sigma V_tdW_t,\qquad
\mathcal L=(r-\delta)V\partial_V+\tfrac12\sigma^2V^2\partial_{VV}.
\]

流动性冲击强度 \(\xi\) 和交易损失率 \(k\) 导致有效债务贴现率 \(\rho=r+\xi k\)；\(\xi\) 不是违约强度。固定候选违约边界 \(b\) 后，剩余期限债务满足

\[
\partial_\tau d=\mathcal Ld-\rho d+c,\quad
d(b,\tau;b)=\alpha b/m,\quad d(V,0;b)=p\ (V>b).
\]

令 \(\tau_b\) 为首达边界时间，

\[
F(V,\tau;b)=\Pr_V(\tau_b\le\tau),\qquad
G(V,\tau;b)=\mathbb E_V[e^{-\rho\tau_b}\mathbf1_{\tau_b\le\tau}],
\]

令 \(x=\log(V/b)>0\)、\(a=r-\delta-\sigma^2/2\)、\(s=\sqrt{a^2+2\rho\sigma^2}\)，\(\Phi\) 为标准正态 CDF。固定边界、\(\sigma>0,\tau>0,\rho>0\) 时，反射原理和首达密度的指数倾斜给出可直接实现的闭式基元：

\[
F=\Phi\!\left(\frac{-x-a\tau}{\sigma\sqrt\tau}\right)
+e^{-2ax/\sigma^2}\Phi\!\left(\frac{-x+a\tau}{\sigma\sqrt\tau}\right),
\]

\[
G=e^{(-a-s)x/\sigma^2}\Phi\!\left(\frac{-x+s\tau}{\sigma\sqrt\tau}\right)
+e^{(-a+s)x/\sigma^2}\Phi\!\left(\frac{-x-s\tau}{\sigma\sqrt\tau}\right).
\]

例如首达密度为 \(x(\sigma\sqrt{2\pi t^3})^{-1}\exp[-(x+at)^2/(2\sigma^2t)]\)；乘 \(e^{-\rho t}\) 后完成平方即可得到第二式。这些是首达概率/贴现数字支付，不是把一个普通欧式 put 的到期支付直接当作神经漂移。极端参数的指数与尾部 CDF 乘积需稳定计算，解析式本身不消除浮点溢出和消去误差。

本轮用 `log_ndtr` 计算乘积，并与首达密度的独立数值积分对比正、负和零 log-drift 的 27 个固定案例，最大绝对差 `2.998e-15`，同时检查 \(0\le G\le F\le1\)。[脚本](audit/check_rollover_primitives.py)与[原始结果](audit/ROLLOVER_PRIMITIVES_CHECK_20261221.json)只支持这些有限案例的数值一致性，不是自由边界、重复 reset 或全域稳定性的证明。

原文式 (8)–(9) 的债务解于是可写为

\[
d=\frac c\rho+e^{-\rho\tau}\left(p-\frac c\rho\right)(1-F)
 +\left(\frac{\alpha b}{m}-\frac c\rho\right)G.
\]

股权现金流包含新债发行减去到期偿付的 rollover 项：

\[
q(V;b)=\delta V-(1-\pi)C+d(V,m;b)-p,
\quad (\mathcal L-r)E+q=0.
\]

归一化后这里**不能再给 \(d-p\) 额外乘 \(1/m\)**。内生边界由

\[
E(b;b)=0,\qquad E_V(b^+;b)=0
\]

及无穷远增长条件共同确定。原文 Proposition 1 / 式 (12) 给出基准边界；股权表示在附录 A，式 (A7)。存在闭式基准，不代表所有时变、状态依赖或瞬态流动性扩展都有同样的闭式解。

| 原论文对象 | 可采用的神经解释 | 必须新增或证明的部分 |
| --- | --- | --- |
| 资产状态 \(V\) | 正值潜在激活、储备状态或 log-state | 单位、尺度与输入注入规则 |
| 股权 \(E\) | Call-like 存续/恢复通道 | 价值到动力学力的映射、符号与稳定性 |
| 首达概率 \(F\) 或贴现首达量 \(G\) | Put-like 风险/再生通道 | 选择哪个量及其时间窗，不能把概率当漂移 |
| 内生违约边界 \(b\) | 兴奋阈值或局部控制边界 | 与神经状态/任务目标一致的自由边界问题 |
| 违约终止 | 一次事件 | 重复发放的 reset、不应期与守恒 |
| 价值匹配、光滑粘贴 | 边界接口及隐式梯度 | 非退化性、分支唯一性和离散误差 |

“Call / Put”是拟建网络的双通道命名，不是原论文给出了两个独立神经力。He–Xiong 的停止和 rollover 结构不能与单一到期日 Merton put–call 恒等式混为一谈。风险中性定价 PDE 也不是神经状态的前向演化方程。

## 3. 双通道与连续消息的可实现构造

一种设计是使用 \(z=\log(V/b)\) 作为无量纲安全裕度，定义 \(A=E(V;b)/s_E\)、\(B=G(V,\Delta;b)\)。选择力函数后再定义动力学，例如恢复、抑制和再生反馈的带权组合。\(A\) 是恢复力、\(B\) 是 panic 力的称谓必须由反馈符号、Lyapunov 性质及实验支持，不能单靠期权名称得到。

跨 cell 消息可以取 \(z\)、规范化边界及风险通量。仅传裸 \(b\) 会混淆状态单位与尺度；若边界随状态变化，\(\dot z=\dot V/V-\dot b/b\)，不能遗漏边界运动项。参数化 \(b=e^\beta\) 能保持正值，但仍需数值范围和刚性控制。

若用 reset 的控制价值替代终止价值，事件边界通常应满足

\[
J(x^-)=K(x^-)+J(R(x^-)),
\]

而非直接保留 \(E(b)=0\)。这构成新 QVI/renewal 问题；原论文的金融闭式解可提供基元、初值和可检验特例，不能作为修改后的整个系统的现成解。

### 原闭式解的闭合条件

这里还有一个不能省略的生成元一致性问题。以固定边界的对数坐标表示，设 \(\mathcal L_0=a\partial_x+\tfrac12\sigma^2\partial_{xx}\)，且某个 Call-like 内部解在继续域满足 \((\mathcal L_0-r)A+q=0\)。把通道输出直接反馈成新的状态依赖漂移/扩散后，设

\[
\widetilde{\mathcal L}=\mathcal L_0+u(x)\partial_x+\tfrac12v(x)\partial_{xx}.
\]

在 \(A\) 二次可微的继续域，逐项相减即得精确残差

\[
(\widetilde{\mathcal L}-r)A+q=u(x)A'(x)+\tfrac12v(x)A''(x).
\]

因此，选择 \(u=\kappa_A A-\kappa_B B\) 等非线性神经反馈后，原解一般不再是新动力学的价值函数；除非另行证明右侧恒为零，不能同时宣称“任意双通道力反馈”和“完整保留金融闭式解”。这一结论不反对用这些函数作可微基函数，而是区分基函数与同一生成元下的真实解。

移动边界也改变状态坐标：若 \(b_t>0\) 为连续可微的有限变差过程，原 GBM 的 \(X_t=\log(V_t/b_t)\) 满足

\[
dX_t=\left(a-\frac{\dot b_t}{b_t}\right)dt+\sigma\,dW_t.
\]

若边界含随机二次变差，需加入相应 Itô 与协方差项。固定裕度 reset 与固定绝对状态 reset 也不是同一个控制问题。当前 `qvi_dynamic_v1` 明确选择的是**局部 stationary 根 + 设计的裕度网格保守流**，不是对原固定绝对 reset Brownian 控制问题或完整 He–Xiong 反馈系统的精确离散。

可实施的三条路线应分开验收：保持可解析的局部生成元并明确分段冻结误差；只把 Call/风险函数作为学习基函数而不宣称全局定价语义；或建立新的非线性联合 QVI 并重新求解与证明。当前有限原型支持前两类的部分构造，第三类仍是研究目标。

### 3.1 群体通量而非硬计数

若状态服从扩散，活跃密度 \(p(v,t)\) 位于 \(v>b(t)\)，其概率流为

\[
j=\mu p-\tfrac12\partial_v(ap),\qquad
\partial_tp=-\partial_vj+J_{\rm in}(t)\delta(v-r(t)).
\]

下边界外流为 \(J_{\rm out}=-j(b^+,t)+\dot b\,p(b^+,t)\)。吸收条件 \(p(b,t)=0\) 下可简化，但不能在非吸收/近似边界上丢弃运动项。加入不应期年龄密度

\[
\partial_tq+\partial_aq=0,\quad q(0,t)=J_{\rm out}(t),\quad
J_{\rm in}(t)=q(\tau_{\rm ref},t)
\]

且在释放时选择 \(r(t)>b(t)\)，即可将发放视为连续通量和延迟再注入。无额外外流时，活跃质量加不应期质量守恒；有限网格的上端外流必须单独记账。

这条路径保留阈值、首达和不应期，但它是群体/概率流模型，不与单条随机路径的硬 spike 序列逐点等价。耦合网络中独立性、相关性闭合与 mean-field 极限均是额外问题。

### 3.2 BP 能否使用：必须区分三种导数

第一，局部自由边界满足 \(\Phi(b,\theta)=E_V(b;b,\theta)=0\) 且 \(\Phi_b\ne0\) 时，隐函数定理给出

\[
\partial_\theta b=-\Phi_b^{-1}\Phi_\theta.
\]

两项都包含定价解、边界评价位置及 rollover 债务对参数/边界的依赖。只对表面公式求导或把求根结果 detach 会漏项。

第二，在足够正则、分支固定的有限群体流实现中，可以直接对保守离散更新做 JVP/VJP。仓库已有的动态 QVI 测试属于这一层，不等于给无限维非平稳联合 QVI 证明了可微性。

第三，对确定性混合系统的真实事件，guard 为 \(g(t,x,\theta)=0\)，横截速度 \(\nu=g_t+g_xf^-\ne0\) 时，应包含事件时间导数及 saltation：

\[
\partial_\theta t_e=-\frac{g_xZ^-+g_\theta}{\nu},\qquad
S=R_x+\frac{(f^+-R_xf^--R_t)g_x}{\nu}.
\]

固定事件次序且没有 grazing/Zeno 时才有这种局部公式。布朗路径不满足这里的 ODE 正则假设。

一个反例是 \(\dot x=a>0\)、阈值 \(b\)、reset 到零：\(N(T)=\lfloor aT/b\rfloor\)。连续的 \(b\) 仍对应不连续的计数和事件次序变化，不能据此宣称全局平滑。

此外，原股权的光滑粘贴使 \(E_V(b)=0\)，因此以 \(E=0\) 作为横截 guard 反而退化。由边界 PDE 得

\[
E_{VV}(b^+)=-\frac{2q(b;b)}{\sigma^2b^2}.
\]

若 \(q(b;b)<0\)，股权接近边界按二次项起始，零延拓一般为 \(C^1\) 而非 \(C^2\)。安全裕度更适合作 guard，但仍需横截检查。[EventProp (2021)](https://doi.org/10.1038/s41598-021-91786-z) 是应比较的精确事件梯度工作，而不应把所有传统 SNN 训练都简化为不可导阶跃的替代梯度。

## 4. 新增噪声推导：闭式逆不等于统计高效训练

固定输入、初始状态、五个未知参数 \(\theta\)，将一个 trajectory-pair 的两步观测写为 \(h_k(\theta)\in\mathbb R^8\)，逆映射 \(g_k\) 满足局部左逆 \(g_k\circ h_k=\mathrm{id}\)。噪声观测离开无噪声观测流形，因此逆必须在开邻域中有定义，而不能只在模型像集上定义。

### 4.1 局部协方差与 GLS

令 \(A_k=Dh_k\)、\(J_k=Dg_k\)。链式法则给出 \(J_kA_k=I_5\)，故必须有秩 5。独立加性高斯标签噪声下，Taylor 展开给出

\[
\widehat\theta_k-\theta=J_k\varepsilon_k+o_p(\sigma),\qquad
V_k^{(1)}=\sigma^2J_kJ_k^\top.
\]

这是小噪声的一阶分布近似；真实协方差收敛还需二阶矩一致可积等控制。反例 \(g(y)=1/y\) 在非零均值附近解析，却在高斯噪声下具有无穷二阶矩。

对独立、线性化且无偏的逆估计，确定性 GLS 权重为

\[
C=\left(\sum_kV_k^{-1}\right)^{-1},\quad W_k=CV_k^{-1},\quad
\widehat\theta_{\rm GLS}=\sum_kW_k\widehat\theta_k.
\]

对任何其他无偏线性权重 \(B_k\)，令 \(D_k=B_k-W_k\)，则

\[
\operatorname{Cov}\left(\sum_kB_k\widehat\theta_k\right)-C
=\sum_kD_kV_kD_k^\top\succeq0.
\]

证明使用 \(\sum_kD_k=0\)、\(W_kV_k=C\)。实际实现使用观测点上的 plug-in Jacobian，因此最优性只属于该局部线性模型；曲率偏差、随机权重和拒绝筛选不会自动消失。共享 trajectory 的 pair 还需要交叉协方差，本轮仅使用不重叠分组且在数据生成中明确设独立标签噪声。

### 4.2 完整轨迹的额外信息

设后续观测为 \(s_k(\theta)\)、\(B_k=Ds_k\)，在独立同方差高斯测量模型下，精确 Fisher 信息为

\[
\mathcal I_{\rm full}=\mathcal I_{\rm prefix}
 +\sigma^{-2}\sum_kB_k^\top B_k\succeq\mathcal I_{\rm prefix}.
\]

证明直接由高斯得分 \(Df^\top\varepsilon/\sigma^2\) 的协方差和前后缀行堆叠得到。在可逆正则条件下，逆信息矩阵顺序相反。因此，前缀闭式逆的算术便宜并不能推出其统计效率优于完整轨迹拟合。这个顺序也不保证某次 BP 找到最优解；优化算法和信息量必须分别比较。

### 4.3 有限噪声、曲率和拒绝域

若逆在半径 \(r\) 的球内有 Hessian 双线性算子界 \(M_2\)，则

\[
\|g(u+e)-g(u)-Je\|\le\tfrac12M_2\|e\|^2\quad(\|e\|\le r).
\]

对分析事件 \(L_r=\{\|\varepsilon\|\le r\}\)，令 \(m_j=\mathbb E[\|\varepsilon\|^j\mid L_r]\)、前缀维数为 \(d\)。中心及旋转对称性与 Cauchy–Schwarz 给出

\[
\|\mathrm{Bias}_r\|\le M_2m_2/2,
\]

\[
\left|\mathbb E[\|\widehat\theta-\theta\|^2\mid L_r]-\frac{m_2}{d}\|J\|_F^2\right|
\le M_2\|J\|_F\sqrt{m_2m_4/d}+\frac{M_2^2}{4}m_4.
\]

其中 \(m_2\le d\sigma^2\)、\(m_4\le d(d+2)\sigma^4\)。这不控制球外尾部，也不是本实现已核定的全域误差上界。实际 bounds/domain 筛选不是对称球：接受事件 \(A\) 后分布变成 \(\mathbf1_Ap_\theta/\Pr_\theta(A)\)，且偏差含 \(J\mathbb E[\varepsilon\mid A]\)。即便线性估计在真值零处只保留非负结果，也有 \(\sigma\sqrt{2/\pi}\) 的选择偏差。

因此本轮必须保留失败组、失败 seed、接受率及所有耗时；不以“接受样本条件 MSE”冒充完整方法的无条件收益。\(\sigma=0\) 时改用精确辨识，不逆零协方差，也不宣称无穷 Fisher 信息构成训练收益。

## 5. 与 SNN、Transformer 和多模态 encoder 的比较

| 维度 | HCSN 可验证的潜力 | 目前缺失的比较证据 |
| --- | --- | --- |
| 动态归纳偏置 | 首达、恢复、不应期、风险双通道 | 在相同任务和预算下比普通门控/状态空间模型更好 |
| 导数 | 局部解析/隐式导数，保守有限流的精确 JVP/VJP | 事件分支变化、联合非平稳 QVI 和长时稳定梯度 |
| 算力 | 低维参数可直接辨识或做少次前向灵敏度拟合 | 任意大网络、未知状态/拓扑及真实噪声下的完整训练优势 |
| 稀疏性与能耗 | 真正低发放率事件实现可能节能 | 连续密度/边界更新通常失去硬事件零计算收益 |
| 长序列 | 局部状态可避免标准全注意力的二次序列存储 | 与现代线性注意力、SSM、KV 优化和混合架构的公平测量 |
| 全模态能力 | 可作传感器/音频/时间信息的结构模块 | 文本、图像、音频统一预训练与跨模态对齐/生成质量 |

若有 \(N\) 个 cell、每 cell \(G\) 个活跃/年龄状态和 \(E\) 条耦合边，局部稀疏实现约需 \(O(T(NG+E))\) 步进工作；密集耦合 \(E\sim N^2\)。这不是与 Transformer 的无条件复杂度胜利：网格数、求根、指数函数、刚性步长、并行性和完整训练 tape 都需计入。标准全注意力的 \(O(T^2)\) 也不代表所有 Transformer/SSM 实现。

建议先用相同 token/encoder/读出、参数预算和数据拆分，比较 GELU/门控 MLP、强 SNN（含精确事件训练或强替代梯度）、SSM、Transformer、HCSN；分别消融 Call、风险通道、可动边界、reset、不应期和解析初始化。不能由合成参数恢复直接推出语言或多模态任务优势。

## 6. 权重编辑与最新 WSP 的证据边界

| 方法/来源 | 可复核成果与定位 | 为什么不等于替代全量 BP |
| --- | --- | --- |
| [Sparks of Weight-Space Programming](https://rikiyat.github.io/blog/weight-space-programming/)，2026-11-02 研究博客 | 以代码定向修改小比例权重，特定推理模型任务显著改善 | 非正式同行评审；模型依赖、验证搜索与推理循环是重要条件 |
| [WeightCode](https://arxiv.org/abs/2611.25476)，2026-11 预印本 | 在权重中编程特定计算；报告目标任务增益 | 程序构造和反复验证有成本，匹配样本数不等于匹配墙钟 |
| [WSP reusable representations for HAR](https://arxiv.org/abs/2612.28354)，2026-12-17 预印本 | 研究可复用 HAR 表示与验证预算 | 受限验证下增益不稳定；分类头仍训练，重复独立编辑次数有限 |
| [ROME](https://arxiv.org/abs/2202.05262)，NeurIPS 2022；[MEMIT](https://arxiv.org/abs/2210.07229)，ICLR 2023 | 局部事实编辑、批量记忆更新 | 目标表示通常仍优化；不是从零训练通用能力 |
| [MEND](https://arxiv.org/abs/2110.11309)，ICLR 2022 | 学习编辑器 | 编辑器训练和梯度本身有成本 |
| [AlphaEdit](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html)，ICLR 2025 | 保护子空间中的编辑 | 样本构建的保护空间不是全部输入的零遗忘保证 |

HCSN 最适合把编辑分成：可解析辨识的少量物理参数、线性读出/低秩块、难以直接辨识的高维表征。前两类可用直接解、变量投影或低维优化，第三类仍需数据驱动学习。相关经典方法见 [Golub–Pereyra (2003)](https://doi.org/10.1088/0266-5611/19/2/201)：消去线性变量不等于消去非线性优化。

本轮的解析逆、GLS、前向 JVP 最小二乘都不是 GPT 直接编辑大模型权重的复现。尤其前向模式即便没有 reverse BP，仍然是导数驱动优化，随参数数目增加会付出多方向灵敏度成本。完整成本必须包括失败候选、验证、源程序构造、API/LLM 调用、编译与最终质量；未知成本如实保留为未知。

## 7. HIA 的实际作用与当前边界

本轮通过 `hia_describe` / `hia_read` 读取实际后端、目标和验证 profile，原始结构化观测保存在 `audit/HIA_PROFILE_OBSERVATION_20261221.json`。catalog 为 `61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8`。

当前被读取的 direct profile 面向 Linux x86-64 标量入口，外部 ABI 是 integer/bool，列出的 opcode 没有浮点、exp 或 tensor/GPU；profile 明示 `self_hosted=false`。独立 native refinement 只覆盖受限 unsigned scalar acyclic 单函数/shared ELF 子集，不能外推至完整浮点 HCSN。其他未来或未检查的目标不由这次观测否定。

HIA 可实际承担显式状态布局、稀疏边、保守转移的检查、版本绑定、候选编辑/验证/回滚与可重放执行；它不会替代统计辨识、自动证明数学模型正确或自动获得训练优势。下一步应先增加经规格约束的浮点/固定点数值原语、局部误差预算与参考实现互操作，再测量 native 执行。把 Python/Rust 调用包装成 HIA 入口不能称为全量 HIA 原生实现。

## 8. 保留的研究 blocker

| 优先级 | 尚未解决 | 闭合需要的证据 |
| --- | --- | --- |
| P0 | 高噪声下短前缀逆的质量损失 | [冻结噪声实验](NOISE_EXPERIMENT_20261221_ZH.md)中固定初值完整轨迹拟合四水平各 3/3，但解析初值在最高噪声仅 1/3；逆准入鲁棒性仍未闭合。[独立同优化器对照](DERIVATIVE_MODE_ATTRIBUTION_20261221_ZH.md)已补齐有限归因证据，反向模式反而耗时低 7.9%–16.0%，不能将工作流收益归因为移除 BP |
| P0 | 金融终止边界到重复神经发放的模型一致性 | reset/refractory 控制问题、与原闭式特例的匹配及质量守恒 |
| P0 | 非平稳联合 QVI | 同一动力学、时钟、状态和支付下的耦合问题，不用局部静态根冒充 |
| P1 | 未知初始状态、物理量、连接拓扑 | 可识别性条件、现实观测模型及失败域 |
| P1 | 真正全模态/大模型优势 | 强基线、同预算、真实数据、多个独立训练和编辑复现 |
| P1 | HIA 浮点和异构目标落地 | 规格、导数/舍入/守恒测试、可用后端与端到端基准 |
| P1 | 一般 WSP 替代预训练 | 能力覆盖、遗忘、LLM/验证完整成本与规模扩展证据 |

这些问题不能由一轮五参数成功、一个分析闭式解或持续运行时长直接关闭。本文记录实际证明的范围，不把研究路线图写成已完成能力。
