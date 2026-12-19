# 失败与 unknown 执行费用：递归 NDU 的可比较界和动态稳健选择

状态：固定源码语义下的条件证明；未执行新模型、训练、采样或算术检查。
本页只补费用不确定性的价值比较与选择规则，不重写 encoder 充分性、一般 HJB 或旧模型误差证明。
最大化标量效用；控制返回 Err 只说明接口结果，不能由它推出没有执行、没有费用或可以再次派发。

## 1. 绑定对象与比较域

刚审 Cell 候选的 OwnerAfterControl 保存原 owner error、原控制 Result、scope/request 和两个时钟样本 [3–5]。
single 的 Ok 保为一元素 Vec，batch 用 Arc 保完整原 Result；这些是同步观察，不是新增 durable 成本 journal。
原 admission、queue journal、pending/readback 仍真实存在；缺 queue 的恢复仍拒绝，不把 unknown 变成零 [3,6]。
因此下文的可信区间是额外数学输入，不能从 payload 非空、摘要匹配或一次 Err 自动产生。

固定已准入策略 \(\pi\)、有限终点 \(T\)、共同原始任务与评价单位。
在同一概率空间与同一信息滤过上，固定它的 forward \(X^\pi\)、动作过程及 driver
\(g^\pi_s(y,z)=g(s,X^\pi_s,y,z,a^\pi_s)\)。本节仅改变已声明的终端费用项。
策略不因这个反事实费用端点而重选动作、改变可见信息、重置预算或更换停止时刻。
各候选策略可以有各自轨迹；对每一策略的两个费用端点，必须保持其余闭环对象相同。
\(\pi\) 须对每个允许的费用实现都保持可行；否则先限制为共同可行类，不能仅夹价值便认定可执行。
若真实费用会影响下一动作、队列、期限或预算可行性，须先处理第 4 节，不能强行满足上述条件。

采用已有一般 NDU 的符号与 Brownian 表示域 [1]：
\[
Y^\pi_s(C)=R^\pi-\lambda C+
 \int_s^T g^\pi_r(Y^\pi_r(C),Z^\pi_r(C))\,dr-\int_s^T Z^\pi_r(C)\cdot dW_r. \tag{1}
\]
\(R^\pi\) 是不重复扣该项费用的终端收益，\(\lambda\ge0\) 为预先固定的单位换算系数。
同一费用只计一次；CPU、延迟、队列等待和 RSS 峰值须按冻结规则转换，不能直接相加或把峰值当积分。

## 2. 标量 BSDE 的费用比较与明确宽度

**假设 A。** 滤过满足 \(W\) 的鞅表示性质并含规定初始信息；例如增广 Brownian 滤过加独立初始信息。
\(g^\pi\) 适应可测，关于 \(y,z\) 全局 Lipschitz，常数分别为 \(L_y,L_z<\infty\)；
\(R^\pi\in L^2\)、\(g^\pi(\cdot,0,0)\in H^2\)，费用界 \(l^\pi,u^\pi\in L^\infty(\mathcal F_T)\)，
且同一真实联合 law 下 \(l^\pi\le C^\pi\le u^\pi\) 几乎处处。选用标准唯一 \(S^2\times H^2\) 解。
\(l,u\) 可以是依赖完整轨迹的随机量；不要求费用与收益、噪声或其他费用独立。
扩大滤过若有额外创新，需加入对应正交鞅；本证明不省略它后继续称同一个系统。
标量性与上述解条件是实质假设；不推广到任意向量比较或无界二次 \(g_z\)。

令
\[
\underline V^\pi_t=Y^\pi_t(u^\pi),\qquad
\overline V^\pi_t=Y^\pi_t(l^\pi).
\]
**命题 1。** 对每个 \(t\)，
\[
\underline V^\pi_t\le Y^\pi_t(C^\pi)\le\overline V^\pi_t,\qquad
0\le \overline V^\pi_t-\underline V^\pi_t
\le e^{L_y(T-t)}\lambda\|u^\pi-l^\pi\|_\infty. \tag{2}
\]
这里范数是原联合 law 的本质上界，不是观测样本的最大值。

**证明。** 对任意两个终端条件，写 \(\Delta Y=Y^+-Y^-\)、\(\Delta Z=Z^+-Z^-\)。
先沿 \(y\)、再沿 \(z\) 作差商；零分母处置零。具体可取
\[
a_s={g^\pi_s(Y_s^+,Z_s^+)-g^\pi_s(Y_s^-,Z_s^+)\over\Delta Y_s},\quad
b_s={g^\pi_s(Y_s^-,Z_s^+)-g^\pi_s(Y_s^-,Z_s^-)\over|\Delta Z_s|^2}\Delta Z_s,
\]
于是 \(|a_s|\le L_y,\ |b_s|\le L_z\)，且
\(d\Delta Y_s=-(a_s\Delta Y_s+b_s\cdot\Delta Z_s)ds+\Delta Z_s\cdot dW_s\)。
固定 \(t\)，设
\[
D_{t,s}=\exp\!\left(\int_t^s b_r\cdot dW_r-\tfrac12\int_t^s|b_r|^2dr\right),\quad
\Gamma_{t,s}=e^{\int_t^s a_rdr}D_{t,s}. \tag{3}
\]
有界 \(b\) 满足 Novikov 条件，故 \(D_{t,s}\) 是正的真鞅，\(E_tD_{t,T}=1\)。
Itô 乘积中 \(b\cdot\Delta Z\) 被交叉变差抵消，得到
\[
\Delta Y_t=E_t[\Gamma_{t,T}\Delta\xi]
=E_t^{Q^{t,\pi,+,-}}\!\left[e^{\int_t^T a_rdr}\Delta\xi\right],\quad
{dQ^{t,\pi,+,-}\over dP}=D_{t,T}. \tag{4}
\]
取期望合法：有界 \(a,b\) 给 \(\Gamma_{t,\cdot}\in S^2\)，而乘积局部鞅的 integrand 为
\(\Gamma(\Delta Z+b\Delta Y)\)；其平方变差平方根的期望由两个 \(L^2\) 范数之积界住，所以是 \(H^1\) 鞅。
该论证沿用 [2] 的局部化依据，不要求凭空增加高阶终端矩。
若 \(\Delta\xi\ge0\)，正权即给比较；分别比较真实费用与两端点，得夹界。
对两个端点，\(\Delta\xi=\lambda(u-l)\)，再用 \(e^{\int a}\le e^{L_y(T-t)}\) 与 \(E_tD=1\)，即得 (2)。证毕。

\(g_z\) 没有被删除：它决定 \(b\)、倾斜测度及端点实际值；这个测度通常随策略和端点改变。
\(L^\infty\) 界不显含 \(L_z\)，原因是等价概率变换保留几乎处处界并归一化为 1；这不是物理访问概率。
对于 \(L^2\) 误差，需要 [2] 的 \(\Gamma\) 矩界，通常重新出现 \(L_z\)。
取 \(g=L_y y\)、常数 \(u-l=w\) 可达宽度 \(e^{L_y(T-t)}\lambda w\)，所以该系数不能一般缩成 1。

## 3. 有限已准入策略的稳健选择

固定有限非空策略集合 \(\Pi\)，所有值采用同一任务、费用定义和比较时点。
假设每个真实值 \(V^\pi\) 都被可信的 \([L^\pi,U^\pi]\) 夹住；可用 (2)，也可用其他已验证包络。
若数值求解还有外包误差，应先向外扩大区间；两个浮点点估计不能自动充当 \(L,U\)。
选 \(\widehat\pi\) 满足 \(L^{\widehat\pi}\ge\max_{\pi\in\Pi}L^\pi-\delta\)，其中 \(\delta\ge0\)。
**命题 2。**
\[
0\le \max_{\pi\in\Pi}V^\pi-V^{\widehat\pi}
\le \max_{\pi\in\Pi}U^\pi-L^{\widehat\pi}
\le \max_{\pi\in\Pi}(U^\pi-L^\pi)+\delta. \tag{5}
\]
证明：逐策略 \(V^\pi\le U^\pi\le L^\pi+\max_\rho(U^\rho-L^\rho)\)，
而 \(V^{\widehat\pi}\ge L^{\widehat\pi}\ge\max_\rho L^\rho-\delta\)；相减即可。
在时点 \(t\) 的条件值下，有限个 \(\mathcal F_t\)-可测区间及可测选择也逐事件成立。
候选与基线若满足 \(L^{\rm cand}>U^{\rm base}\)，则真实改进至少为 \(L^{\rm cand}-U^{\rm base}>0\)。
这是充分条件；区间重叠不证明没有改进。
这里的 \(\delta\) 是完整声明策略类的求解误差；训练梯度很小、局部驻点或一轮接受不证明它。
若比较全部可行反馈策略，还须另加类外表示差
\(\sup_{\pi\in\mathcal A}V^\pi-\max_{\pi\in\Pi}V^\pi\)；共享 NN 或有限 decoder 菜单不会自动消除此项。
若包络来自统计估计，所有 \(\pi\) 的区间必须在同一同时覆盖事件上成立；
须覆盖训练后目标/实际选取过程，不能事后挑一个窄区间或以逐策略置信度冒充全类覆盖。

## 4. 什么变化使终端费用界失效

(2) 不覆盖费用改变 \(X\)、decoder、公共信息、driver、合法菜单、clock 或 STOP/reset 时刻的情况。
例如“费用上界内才能继续执行”使上端点下的合法策略不同，不能把不可行 continuation 当作同一 \(\pi\)。
物理终止成本、取消失败后的继续计费、completion/STOP 费用都须在原目标里声明；STOP 不是自动零成本。
随机停止时间只有在三个比较系统共用同一有界停止规则、同一边界与可积性时才可相应推广；
不同费用导致不同停止时间须另证边界稳定性，不能只替换 \(T\) 为某个事后时间。

若原目标把费用率放在 driver \(g_0(s,y,z)-\lambda c_s\)，将 \(\int c_sds\) 移到终端一般会换目标。
在同 forward、同 \(g_0\) 且费用仅以这个加性项进入时，对可预测且满足原可积性条件的费用率另作线性化。
令费用率 \(l_s\le c_s\le u_s\)，终端费用端点为 \(l_{\rm term},u_{\rm term}\)；
取 \(\|u_{\rm term}-l_{\rm term}\|_\infty\le w_T\)、\(\|u_s-l_s\|_\infty\le w_s\)，后者为确定且可积的界：
\[
\overline V_t-\underline V_t
\le\lambda e^{L_y(T-t)}w_T+
       \lambda\int_t^T e^{L_y(s-t)}w_s\,ds. \tag{6}
\]
证明在 (4) 的右端增加 \(E_t\int_t^T\Gamma_{t,s}\lambda(u_s-l_s)ds\)，取相同上界。
其他 driver/forward 改动应走 [2] 的对应误差项；(6) 不是任意改动的费用捷径。
连“共同已花费用可以从策略排序丢掉”也需 cash-additivity。
反例：\(T=\log3,\lambda=1\)，策略 A 的 \(g_A=0,R_A=2\)，策略 B 的 \(g_B=y,R_B=1\)；
共同终端费用 \(c=0\) 时值为 \(2,3\)，\(c=1\) 时为 \(1,0\)，排序反转。
两策略属于同一固定 driver \(g(s,x,y,z,a)=a y\)，但一般递归效用不享有统一平移不变性。

## 5. unknown 不提供有限上界

当只知道 \(C\ge0\) 而没有可信有限上界，不能令 \(u=0\)、把 null 转数字或据此宣称有限 regret。
在 \(g=0,R=0,\lambda>0\) 的最简单子类，所有确定费用 \(C=M\) 都与“未知非负”相容，
值为 \(-\lambda M\)，随 \(M\to\infty\) 无有限统一下界。这已反驳无条件有限包络。
\(\lambda=0\) 仅在费用也不改变状态、信息和可行性时才使该终端项无关。
其他结构可能另证有限界；不得通过事后截断成本或改评分范围伪造同目标的有限界。
“以高概率费用不超上限”也不等于 (2) 的几乎处处前提。
例如 \(P(C=M)=p,\ P(C=0)=1-p,\ g=0\)，漏掉的均值费用为 \(pM\)，仅知道 \(p\) 小不控制它。
若宣称的是数据产生的总体界，须说明：在一个共同数据置信事件上，该界对未来 law 几乎处处成立；
否则需要额外尾部/矩界及风险变换误差，不能直接忽略未来小概率超额。
全量 CPU/硬预算是否真的约束收费、远端未知任务是否仍运行，均须由相应真实约束证明，不能由请求中的数字推定。

## 6. 动态 minimax 的可拼接前提与反例

有限历史树上，令合法动作集合 \(A_k(h)\) 非空，下一公共历史完整保留 pending、费用信息及剩余资源约束。
每个已声明局部模型 \(\nu\in\mathcal U_k(h,a)\) 有单调递归算子 \(\mathcal T_k^{h,a,\nu}\)。
算子须包含局部费用、输出和创新的完整联合条件 law；终层可加入仅用于评价的结算结果，不能泄漏给早期控制。
本命题取有限 \(\mathcal U_k\) 与有限树；算子作用于全部相关 continuation，终端值有界。
不确定类必须允许在每个可达公共历史按原规则拼接局部条件模型；策略也必须能按公共分支拼接。
同一历史的菜单、观测时机与不确定类须固定；nature 的选择在动作之后、下一结果之前，不能窥看尚未出现的创新。
这是明确的 rectangular 类；不是说任意固定未知参数都可以每期重新取值。
在它所定义的同一嵌套递归目标下，
\[
V_H(h)=G(h),\qquad
V_k(h)=\max_{a\in A_k(h)}\min_{\nu\in\mathcal U_k(h,a)}
                 \mathcal T_k^{h,a,\nu}[V_{k+1}]. \tag{7}
\]
**命题 3。** (7) 等于该类内可拼接反馈策略对可拼接 nature 规则的 max–min 值。
证明由末层反推：对任意固定本层动作，最坏局部模型与每个后继的最坏续策可合法拼接；
单调性允许用后继值代换，各后继最优控制亦可拼接。有限性保证逐层极值达到。
于是该动作的值等于式中内层 min，外层 max 完成本层；不交换 max/min 顺序，不产生提前知晓结果的策略。
若实际共享 NN 不能拼接这些后继策略，(7) 只是更大反馈类的值，须另计策略类差。
离散一般 \(g_z\) solver 的单调性仍需独立证明，连续 BSDE 比较不能替负权 Euler 步背书。

**精确 nonrectangular 反例。** 两期同一个未知 \(\theta\in\{0,1\}\) 在开始时选定，
项目 A 的成本为 \((C_0,C_1)=(\theta,1-\theta)\)，\(g=0,R=0,\lambda=1\)。
所有原模型总成本恰为 1，所以最坏值也是 \(-1\)。
若逐期抛掉耦合而分别允许成本取 \(\{0,1\}\)，就加入了原类不存在的 \((1,1)\)，递推最坏值变为 \(-2\)。
再提供确定总成本 \(3/2\) 的项目 B：真实稳健选择 A，错误的逐期矩形化会选择 B。
这说明逐阶段区间仍可作保守包络，却不能被称为原非矩形类的精确 minimax。
若第一期成本被观察为 \(c\)，正确下一条件集合只能允许 \(C_1=1-c\)；
若它仍 pending，则保留联合可能性 \(\{(0,1),(1,0)\}\)，不能以两个独立边际区间替代。
可继续做原整体类的承诺优化，或补入足够的公共信息/不确定性状态后另证 DPP；
单纯加入一个“unknown”布尔量并不证明新状态充分。

风险相关性有独立影响：固定离散 entropic 子类、两期成本各有 Bernoulli(1/2) 边际时，
反相关成本总和恒为 1，效用为 \(-1\)；完全同向时总和为 \(0/2\)，
效用为 \(-1-\log\cosh(\eta)/\eta<-1\)（\(\eta>0\)）。
这是同边际不同联合 law 的解析例，未套用第 2 节的全局 Lipschitz \(g_z\) 假设，也没有运行新算术实验。

## 7. 对当前训练与推理的可执行验收条件

| 必需输入/检查 | 可支持的结论 | 缺失时保留的状态 |
|---|---|---|
| 原 owner 的 scope、operation、完整 request 与已持久化 admission/pending | 识别同一次受控请求与原恢复路径 | 不得另派同请求 |
| 两个原错误/控制返回、实际 queue 样本与已有 readback | 保留事实，区分已调用接口与结果不确定 | 不能据 Err 填零成本 |
| 费用维度、单位、结算窗、真实 \(l,u\) 及其联合依据 | 在假设 A 下计算价值包络 | 上界无依据则保留 null/无有限界 |
| 同 forward/g/可行菜单、同停止规则与公共信息 | 适用终端费用比较 | 改变处另列模型/边界误差 |
| 有效的端点数值外包与共同统计覆盖 | 使用 (5) 或候选 lower>基线 upper | 点值/样本极值不代替包络 |
| 跨期模型的拼接规则、pending 信息与真实限制 | 有条件应用 (7) | 非矩形类不得逐期重新选参数 |

训练失败前完成的结构步数、实际 elapsed、OS process-HWM 与未知内存/远端执行费用须分别保存，不互相冒充。
\(\Pi\) 可取事前固定的真实 checkpoint 集合；其 robust 选择不等于所有共享参数或全参数网络的全局训练最优。
推理中，queue 持久化失败保留双错 payload 只是增加可审事实，不自动补齐未来费用区间或让 pending 消失。
若共同过去费用的扣除方式确实满足已证明的平移不变性，才可在选择时约去，原成本账仍要保存。
数学上的 lower 优于 upper 不授予 owner commit、补签、解除锁、绕过 admission 或重派的权限。
预算/权限不通过时，仅保留系统规定的 HOLD、只读恢复或其他明确已准入动作；本证明不新增动作。

## 8. 来源与本页自检

[1] 一般递归 NDU 原稿，blob 36379dc312b6d3b3e73d632354f23522c8493995，309 行；提交 051a882d35226ae4ac8fff761a7729cf34faa8e5。本次复读 §2–3 的 PRP、费用一次计入、scalar comparison。
[2] NDU_MODEL_ERROR_AND_PORTFOLIO_REGRET_ZH.md，blob 72ff1b2d2f92cf35dabba316bebf6d54072f4739，233 行；提交 3715dd2a5141750d542feabbdd003e03c36310b8。本次复读 Γ 的 H1 合法性与类内 regret。
[3] cell_inference.rs 候选 a4dc3d0947cd6ea1101ce6cf2d37df3d28d64f8a：infer_cell_with_clock/record_returned_queue/原 recover_cell_inference。
[4] cell_batch.rs 候选 d47cc06e2e35ae1ebdc63c82674b6fc70e07c004；cell_types.rs 候选 0debddfe0de6c80a7112ef95c605fca9be869d5d，绑定完整原 Result 与 OwnerAfterControl。
[5] 双错合同 07e2306e7cb9da474149f70883e11be284930bd8；独审 4e2eff7c42ddcaa7c977eda77a0f49e69220ada5。源码已读不等于模型/生产执行。
[6] 既有 cell_journal.rs 2807a61ca0345820f3ff1f3a43f1812129d2d4e7；仅依其 queue/pending/uncertain-write/恢复语义，不冒领所有 journal 功能审计。
理论背景主源：[Pardoux–Peng 1990](https://doi.org/10.1016/0167-6911(90)90082-6)；[Epstein–Schneider 2003](https://doi.org/10.1016/S0022-0531(03)00097-8)。本次核 publisher 书目信息/摘要；公式 (2)–(7) 的证明已在正文自足给出。
自检：费用端点方向、Girsanov 符号、\(g_z\) 条件、类内宽度而非双倍宽度、原 \(\theta\) 共同约束、同步观察非 durable、unknown 不补零，均逐式核对。
未执行新模型、训练、采样、算术检查或 H 进程；本页不认证 owner 权限、不改历史失败、不恢复 Mac SSH 读取。
