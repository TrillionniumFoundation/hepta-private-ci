# Copy15 → Copy5：固定同 owner 任务的解析支配候选 V1

## 1. 结论、对象与本次证据

本候选给出条件性的生成段剪枝定理：在下面明列的共同信息、费用、闭盒和可行性条件成立时，每个 learned_video_k 与 absent_video_k 均被 copy_video_k 严格支配，k=0,…,4。因此原十五计划的生成段最优值等于五个 copy 计划的最优值。这里的条件包括 copy 的输出预算和实际存储可行性；不能在任意剩余预算下直接删除 absent。

源码依据是已冻结 Copy15 core d87276f48fa1cc375f5e641e1945a5219967d4f5ac4bcf20617722a80105d58a；逐文件身份列于 SOURCE_PINS_V1.json。本文只读取源码并推导，不导入候选、不构图、不读取媒体/权重、不求数值根、不执行模型/native/训练。原十五计划及资格 V2 57eb3ed6941be25031cd1b05297313d66882bfb1d11f814bc793f73dc902debe 完全不变；本稿不是该资格的实际成功结果。

此处“最优”只针对固定有限经验 law、固定偏好及声明的费用单位。完整过去 X 的真实条件律误差仍未知；数据是已使用的 development captures，不是新确认集。未获得新的泛化或真实环境效用保证。

## 2. 从源码得到的同一问题

模式顺序是 absent、learned、copy，各取 video0…4。交付时间固定：图像在槽 1，视频 frame4…7 分别在槽 1、3、5、7。共八个 generation 槽 0…7，其后在价值递推外侧另计算一次公共 setup 的 h 逆；这不是九个 generation 槽。

图像目标是当前已经观测的 frame3 派生 F32 [1,28,28]。copy 在真实 pending 整批之后读取该已授权过去输入，并由原 KnownImageCopyAdapter 复制到持久 state 和 outbox；没有先运行 learned encoder。输出由相同 committed-emission/ack 通道读取。copy 的零神经调用不等于零 CPU、I/O、存储、输出或 owner 成本。

固定原 Profile 的 binary64 参数是
\[
(\Delta,\rho,\lambda,\beta,M,R)=(1,.02,.005,.1,4,1/32).
\]
这里使用实际 binary64 数值而非理想十进制常数。特别地，精确有 \(\rho=4\lambda\)，\(\rho+\lambda<1/32\)，\((\rho-\lambda)M>1/32\)，\(\beta M<1\)。例如 \(\rho=5764607523034235/2^{58}\)，\(\lambda=5764607523034235/2^{60}\)。这些是固定参数的代数关系，不是一次新的数值实验。

计价尺度 S=10,000,000,000 ticks/CU；四物理轴单价依次为 (10,1,000,000,10,000,10)，每个 owner 操作 100,000 ticks。固定 selector 费为 1,000,000 ticks，native 已完成工作每单位 1 tick。四成员为 controller、image、video、decision；query 位于 setup 一操作和 planning 两票均已准入之后，used_operations=3、上限 32。

同 k 的视频参数、初态、随机状态、自己的预测回灌、前缀输出、slot 时刻及 law 必须相同。图像分支不改变视频后续合法动作或状态转移。比较是固定计划之间的数学耦合，不允许某条路径观察当前 future 后重新选 k。

## 3. 闭盒递推及两个基本性质

令
\[
h(u)=(1+\rho)u+\lambda\log\cosh u,\qquad g=h^{-1},
\]
\[
\Phi(Y)=\mathbb EY-\beta\bigl(\sqrt{1+\operatorname{Var}(Y)}-1\bigr).
\]
费用 r 非负，按 CU 表示。固定计划的生成值为
\[
U_7=g(\Phi(Y)-r_7),\qquad U_i=g(U_{i+1}-r_i),\quad i=6,\ldots,0.
\]
只有最后一步保留终端随机 law，前面是同一已选计划的确定递推。定义
\[
d=(1+\rho+\lambda)^{-1},\quad C=(1+\rho-\lambda)^{-1}.
\]
h 严格递增，且在共同合法域上 \(0<d\le g'\le C\le1\)。

对于固定非负概率，\(\mu=\mathbb EY\)、\(v=\operatorname{Var}(Y)\)，
\[
\partial_{y_j}\Phi=p_j\left[1-\frac{\beta(y_j-\mu)}{\sqrt{1+v}}\right].
\]
在共同盒 \([-M,0]\) 内，\(\beta M\le1\) 保证每项非负；各偏导之和为 1。因此 \(\Phi\) 在该盒逐坐标单调，沿盒内线段为 sup-norm 1-Lipschitz，并且对合法常数平移满足 \(\Phi(Y+a)=\Phi(Y)+a\)。这不要求最小原子概率；当前实例使用同一 cell 中等权、逐 capture 对齐的终端向量。

闭盒不能省略。若 Y∈[-M,0]、0≤r≤R 且 \(R\le(\rho-\lambda)M\)，则
\[
-M\le\Phi(Y)\le0,\qquad
h(-M)\le-M-(\rho-\lambda)M\le-M-R\le\Phi(Y)-r\le h(0).
\]
故 g backup 仍在 [-M,0]。下文采用的费用替换混合轨迹也须满足该条件；当前逐槽费用与比较中间费用均取原合法费用的范围内。数学闭盒不保证某次有限精度或限时 native 必然成功；真实拒绝、超时仍是独立失败。

费用差的传播规律：在槽 i 增加 q≥0 CU，其他量固定，生成根差属于
\[
[-qC^{\,i+1},-qd^{\,i+1}].
\]
末端逐点至少增加 δ≥0，则根至少增加 \(d^8\delta\)。这些是平均值定理和递推的直接结果；最外层 setup 若共同且合法，还要另乘一次 g 的灵敏度。

## 4. 精确同 owner 费用差

以下差来自 copy_catalog.all_plans 的原计价，而非旧三成员外部 direct baseline：

| 比较 | 槽 0 | 槽 1 | 槽 2…6 | 槽 7（含 cleanup/close） |
|---|---:|---:|---:|---:|
| learned_k − copy_k 的费用 ticks | 3,924,640 | 1,583,680 | 0 | 0 |
| copy_k − absent_k 的费用 ticks | 0 | 131,360 | 0 | −100,000 |

第一行槽 0 为 254,464×10 + 1,000,000 + 28×10,000 + 100,000；槽 1 为 58,368×10 + 1,000,000。两者同样交付 3,136 B，因此槽 1 的输出费和该次模型成员操作相消。末槽相同：learned/copy 图像成员都已经 TERMINAL。不能借旧外部三成员 baseline 少一个 decision cleanup 的 100,000 ticks 来增强本证明。

第二行槽 1 为 copy 新增的 3,136×10 + 100,000；末槽 absent 需要额外 stop 图像成员，copy 不需要。两者总 owner 操作数相同，但 copy 将该操作前移；这正是不能只比较费用总和的原因。

## 5. learned_k 被 copy_k 支配

记固定 cell 的 learned 图像点预测 MSE 为 m∈[0,1]。对每个同 capture 视频原子 \(\ell\)，未量化终端为
\[
Y_{\mathrm{mode},k}(\ell)=-I_{\mathrm{mode}}/2-
\{\textstyle\sum_{j=1}^{k}\ell_j+4-k\}/8,
\]
其中 \(I_{\rm absent}=1,I_{\rm learned}=m,I_{\rm copy}=0\)。图像 m 是确定点值，不将其跨 capture 变化伪装为 future 风险。

未量化时 copy 相比 learned 增加常数 m/2。实际源码取向下 ticks floor 后，逐原子差仍非负，但不一定是相同常数。因此量化版本使用第三节的坐标单调性，不能错误地假定 floor 后方差完全相同。

再依次减去槽 0、1 的额外费用，有
\[
U_0(\mathrm{copy}_k)-U_0(\mathrm{learned}_k)
\ge d\frac{3,924,640}{S}
+d^2\frac{1,583,680}{S}>0.
\]
此下界已经忽略非负图像质量改善，因此 m=0 时仍严格。假设包括 copy_k 可执行且比较所用视频 state/law 一致；它不是在任何输入权限或存储限制下都成立的免费替换定理。

## 6. absent_k 被 copy_k 支配的充分条件

这里终端增加恰 1/2，且 S/2 是整数，所以量化后仍逐原子精确增加 1/2。方差不变，\(\Phi\) 的差也恰 1/2。

先把 absent 的终端与槽 7 费用替换为 copy 的值，暂不增加槽 1 费用。两项改善在同一个最后 backup 的 RHS 相加，经过八个逆，至少增加
\(d^8(1/2+100,000/S)\)。再在槽 1 加上 131,360/S，最多损失 \(C^2\,131,360/S\)。所以
\[
\boxed{U_0(\mathrm{copy}_k)-U_0(\mathrm{absent}_k)
\ge d^8\left(\frac12+\frac{100,000}{S}\right)
-C^2\frac{131,360}{S}>0.}
\]
幂次 8 与 2 分别来自实际终端/末槽和槽 1；没有把 setup 混入该式。

严格正性无需求根。由 \(\rho+\lambda<1/32\) 及凸函数切线界，
\[
d^8=(1+\rho+\lambda)^{-8}\ge1-8(\rho+\lambda)>3/4,\quad C\le1.
\]
故右侧严格大于 \(3/8-131,360/10^{10}>0\)。这是固定明确任务偏好的 CU 差，不是像素、质量或时延单位的普遍常数。

## 7. 可行性是定理前提，不是证明后的装饰

learned→copy 的物理资源变化是 MAC −312,832、NN −2、events −28、输出 B 不变；总 owner 操作减少 1。对原四轴与操作限制，learned 可行蕴含 copy 可行。

absent→copy 的 MAC/NN/events 不变，输出增加 3,136 B，总 owner 操作相同；槽 1 之后直至 cleanup 前，copy 的累计 owner 操作会多 1。因此必须分别核对 copy 的全部前缀与最终预算，不能从 absent 的可行性自动推出 copy 的可行性。

当前固定入口 full limits=(2,506,240,10,476,52,288)，planning 后物理余额未变；video4 本身用 (2,193,408,8,448,49,152)，加 copy 后恰用 52,288 B。其余 k 不超过此值。总操作数（含 setup/planning）如下：

| k | learned_k | copy_k | absent_k |
|---:|---:|---:|---:|
| 0 | 17 | 16 | 16 |
| 1 | 19 | 18 | 18 |
| 2 | 21 | 20 | 20 |
| 3 | 23 | 22 | 22 |
| 4 | 24 | 23 | 23 |

以上说明固定 fresh full-capacity query 的 catalog 逻辑资源可行性。它没有证明全部真实存储、磁盘、内存或时间操作都能成功。原 catalog 只过滤四轴和 owner 操作；PaidQuery 没有 retained-byte 剩余额度。JointOwner.complete_batch 另按实际序列化 snapshot/outbox 的净增量执行 4 MiB retained cap。copy 的逻辑 3,136 B 不等于 serializer 的完整字节，新 proof/state 也会增加保存大小。

因此，本版定理的实现前提还必须包含可信的逐步 retained 上界/实际 admission 合同、原输入能力、同接收端交付、相同模型状态以及 deadline 成功范围。不能把“模型 root=0”当作存储或原始读取必成功。当前纸面审计没有执行序列化，也没有证明该额外容量门可从旧 PaidQuery 推出。这是新剪枝实现必须补齐的明确接口点，不改原十五计划资格。

若剩余输出 B=0，则 absent_video0 可行而 copy_video0 不可行；这是直接反例。retained 已接近上限、原始输入 capability 缺失、原始文件损坏、copy 读/commit 失败，也会破坏无条件替换。失败后既付费用不退款，不能以成功分支的支配定理重试或免费退回另一个计划。

## 8. 十五到五的精确结论与数值证据边界

设 \(P_{15}(q)\) 是同一已付 query 的可行计划集合。只有当每个被删计划在集合内都有对应可行 copy_k，且第三至七节全部条件成立，才有
\[
\max_{p\in P_{15}(q)}U_0(p)=
\max_{\mathrm{copy}_k\in P_{15}(q)}U_0(\mathrm{copy}_k).
\]
这是量化终端有限模型的精确数学等式。因两种替换均严格，被删分支不承载最优 tie；保留的 copy 五计划仍沿原 k 顺序处理 ties。

原 native 的 GroupValue 只能代表真实求解过的输入、输出、每计划区间与 W。删除十计划后，它们没有 native 区间；不得补 0、复用另一计划的区间并标 native、伪造 INPUT/OUTPUT 或拿 Boolean “proof=true”代替可复核证书。

只要原五个 copy 的真实区间有效，新的全目录 regret 上界可从这五个区间计算：被删计划的精确生成值不超过某个保留计划，故全十五最大值也不超过五个上端点之最大值。终端向下量化的一侧误差仍另加 1/S，精度门仍沿原 1e−8；证书须把“解析覆盖”与“native 求值”分开。真实条件律与真实质量误差仍 null。

## 9. 三组变一组和最外层 setup

新方案拟将 native 调用上限从三组改为一组，每组仍原 30s/10,000,000 work，最多五计划。旧全目录的 W 是三份真实成功 receipt 的累计，新的 W 是新一份 receipt 的值。这里只能降低调用数/最大 work 上界；未证明新旧实际 W 的单调关系，也没有测量墙钟收益。proof 构建/校验、bank 读取、hash、持久化与恢复验证的 host 费用不能忽略。

在保持原 tariff 且不新增 proof 单价的研究版本，setup 的声明费用为
\[
s=(1,000,000+3\cdot100,000+W)/S.
\]
这种 tariff 必须明确声明只对所列工作计价，真实 proof CPU/内存/墙钟另报；若将 proof 工作货币化，则新单价、计数单位、费用上限及 Binding 必须先冻结。未计入原四轴不代表工作为零。

完整值是 \(J=g(U_0-s)\)。同一已经付掉的 setup 不改变第五、六节支配；新旧 planner 的 setup 不同则要另算。在共同可行集合上，若新求得策略的生成 regret 上界是 \(\gamma_{\rm new}\)，可保守写
\[
(U_{\rm new}-s_{\rm new})-(U_{\rm old}-s_{\rm old})
\ge s_{\rm old}-s_{\rm new}-\gamma_{\rm new}.
\]
令右侧为 a，若两个外层 argument 都合法，则完整值差下界为 a≥0 时 da，a<0 时 Ca。只有实际费用和区间证据成立后才能代入；不预先宣称完整净优势。失败 W 或 value 不可知时仍为 null。

## 10. B10：更长视频前缀的通用条件支配

这一节是后续可检验命题，不宣称当前五个 copy 只需保留一个。取同图像模式、k<l，要求两个计划均可行、同一固定训练 cell law/原子权重/视频模型与 own-prediction 前缀、同交付时刻、无当前 future 或中间外生观测导致重选。更长计划必须保留较短计划已有的全部真实输出。

令量化终端逐点改善的保守下界为
\[
\delta\le\min_\omega(Y_l(\omega)-Y_k(\omega)),\qquad \delta\ge0,
\]
以及各槽新增 CU 费 \(a_i=r_i^{(l)}-r_i^{(k)}\)，\(a_i^+=\max(a_i,0)\)、\(a_i^-=\max(-a_i,0)\)。所有 terminal/费用替换中间路径均处于共同闭盒时，
\[
\boxed{U_0(l)-U_0(k)\ge
d^8\delta+\sum_{i=0}^{7}d^{\,i+1}a_i^-
-\sum_{i=0}^{7}C^{\,i+1}a_i^+.}
\]
证明先用 \(\Phi\) 的单调性及常数平移得到 terminal backup 至少 δ，再依次替换逐槽费用，分别使用正改善的 d 下界与新增费用损失的 C 上界。不同槽费用不能先相加后只折现一次。若右侧>0，l 严格支配 k；若等于0，只得到弱支配，是否可删还须保留原 tie 行为或显式版本化 tie 规则。

当前 payoff 的未量化 terminal 改善是
\(\sum_{j=k+1}^{l}(1-\ell_j)/8\)。只用 loss∈[0,1] 一般只能得 δ=0，无法自动抵消新增预测费用。后续若从已经付费、身份冻结、排除当前 capture 的 train bank 取得每个完整联合原子的精确 loss bits，可用实际量化 terminal 差之最小值作为 δ；或由未量化下界减 1/S、再与 0 取 max 得安全值。这是经验支持内的证书，不是对真实未知条件分布的覆盖保证。

该证书构建、比较、读取和验证本身须记录工作/host成本，并在 plan pending 内发生。它只能使用训练 bank 和已知当前过去特征；当前请求的 future targets 仍隔离到 seal 之后。若最终只剩一个计划，逻辑上可以另设计“仅证书选择”的 planner；那是新的值输出合同，未求的 native 值必须 null/缺省，不能把未知运行费用填0。本候选不实现该分支，也不变更正在准备的全十五计划资格。

## 11. 失效边界

以下任何变化都需重新建立假设，不能只改 SHA：图像目标改为未来；loss 或偏好权重/时间发生变化；费用符号/单位变化；不同 owner/setup/members；copy 不可行；不同视频状态/随机性；不同原子 coupling 或条件 cell；在线读取当前未来或按已见质量择窗；失败/存储/超时改变后续动作可行性；取不在闭盒中的 profile。尤其旧外部 direct-copy baseline 的费用差不等于新同 owner 支配差。

旧请求继续绑定旧 source/objective/model generation/plan；不得把旧 snapshot 或旧三组 native receipt 升格为新剪枝执行。本文的公式、来源和实施边界可独立审查，实际算法、费用计量、完整拒绝与恢复仍须新源码/协议/RUN 后续冻结。
