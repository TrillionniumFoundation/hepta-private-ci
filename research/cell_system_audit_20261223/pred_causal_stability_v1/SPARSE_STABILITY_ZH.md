# Sparse 数值边界、hard top-k 与收敛条件

## 1. 范围

固定源码47067a56e3dfdb2196e694e8fbbd7bf5037cd43c的 codex-rs/hepta-neuron/src/sparse.rs。
本文从原递推式推出两个精确例子和一个有条件的稳定profile。只有独立整数等式核验，没有生产Rust/HIA/Reader/agent执行，不是实验成功率，不改变产品行为。

\(Q=2^{24}=16777216\)，物理单位的一LSB为 \(\Delta=1/Q\)。反例表用整数Q24值。
所有scope/objective/ndu/body/input身份可取合法非零值，序号从1递增、单调时间严格增加，两个历史保留各自合法checkpoint。比较五个数值向量，不把日志identity和序号当神经数值距离。

源码允许width5/top_k1、rates∈[0,Q]和空抑制边；禁止自抑制，本文不使用自抑制。乘法最接近、正中取偶数舍入。正score按值降序、坐标升序选top-k。数值边界与eligibility径向L1约束不自动给出收缩。

## 2. 可达状态的1 LSB放大

配置：width5/top_k1，temporal_decay=Q/2，inhibition_gain=0且空边；
activity_decay=Q，target_activity=0，threshold_rate=0、min=max=0，eligibility_decay=0。

第一步分别输入 \(u^A=(-1,-2,0,0,0)\)、\(u^B=(-2,-1,0,0,0)\)，prediction均0。
temporal等于输入，另四个向量均0；无权最大范数距离为1 LSB。

第二步共同输入 \((Q,Q,0,0,0)\)。RNE(-1/2)=0、RNE(-1)=-1，得到：

| 向量 | 历史A | 历史B |
|---|---|---|
| temporal | (Q,Q−1,0,0,0) | (Q−1,Q,0,0,0) |
| activation | (Q,0,0,0,0) | (0,Q,0,0,0) |
| activity | (0,0,0,0,0) | (0,0,0,0,0) |
| threshold | (0,0,0,0,0) | (0,0,0,0,0) |
| eligibility | (Q,0,0,0,0) | (0,Q,0,0,0) |

没有投影，eligibility的L1=Q<4Q。相同后续输入下，距离1→Q，放大比16777216。
这否定“所有合法profile在这个自然度量下都一步收缩”。单个放大例子不排除某些profile或其他加权范数的稳定性。

## 3. 合法profile的恒定输入二周期

另取合法配置：temporal_decay=0，activity_decay=0，eligibility_decay=0，无抑制；
target_activity=Q/8，threshold_rate=Q，threshold_min=0，threshold_max=Q/8；
width5/top_k1。每步drive恒为 \((Q,Q,0,0,0)\)，prediction为0。

第一步tie由坐标0胜出，activation/activity/eligibility在坐标0为Q。阈值更新把该坐标的7Q/8截到Q/8，其他坐标截到0。
下一步坐标0的score=7Q/8，坐标1的score=Q，所以坐标1胜出；旧坐标阈值减Q/8回到0，新胜者阈值变Q/8。
随后恰好反向重复。

| 数值状态 | S_A | S_B |
|---|---|---|
| temporal | (Q,Q,0,0,0) | (Q,Q,0,0,0) |
| activation/activity/eligibility | (Q,0,0,0,0) | (0,Q,0,0,0) |
| threshold | (Q/8,0,0,0,0) | (0,Q/8,0,0,0) |

第一步投影计数5，此后每步4；eligibility不投影。从第二步起，含投影计数的数值模式也恰好二周期。
日志序号、时钟、identity仍递增，不能声称字节checkpoint整体重复。

在恒定输入的自治数值映射上，\(F(S_A)=S_B,F(S_B)=S_A\)。
任何区分这两个状态的度量若满足全局一步严格收缩，就会要求
\(d(S_A,S_B)\le q\,d(S_A,S_B)\)，其中q<1，矛盾。
故这个合法profile的数值映射不可能全局一步严格收缩。

这不等于程序错误：有界循环活动可能是有意的动态行为，外层校准也可能弃权。
它精确否定从“截断有界+稀疏+局部抑制”自动推出定点收敛。
它没有否定其他profile、周期目标或统计稳定性。

## 4. 必须区分的稳定性目标

数值有界、稀疏率、执行期限、恢复一致性、定点收敛、输入扰动鲁棒性和任务效用是不同性质。
前几项工程验证不能代替后几项。原异步收敛推导要求同一度量的统一q<1、有限陈旧度和更新公平性；
这些假设必须由具体cell profile另行证明。

固定active集合也不足以自动收缩：阈值更新含旧threshold的系数1；必须冻结阈值或单独处理其动力学。
加入hysteresis能减少切换，但不自动给出共同Lyapunov函数。切换profile需要有界停留时间及明确的跨模式增益约束。

## 5. 一个可实施的条件稳定profile

可以给特定profile证明稳定性，而不把所有cell限制成同一个收缩系统。
考虑零抑制、固定零阈值、temporal/activity/eligibility三个decay均为1/2；
同一drive满足 \(\|u\|_\infty\le8\)，active集合S在比较域内固定，eligibility径向投影不触发。
令h、a、r、e分别为temporal、activation、activity、eligibility，在物理单位定义
\[
D=\max\{\|\delta h\|_\infty,\|\delta a\|_\infty,
\|\delta r\|_\infty,\|\delta e\|_\infty/16\}.
\]

先看未量化方程。同一S使活动指示量相同，阈值为0，因此
\[
\|\delta h'\|_\infty\le\tfrac12D,\quad
\|\delta a'\|_\infty\le\tfrac12D,\quad
\|\delta r'\|_\infty\le\tfrac12D.
\]
又有
\[
\|\delta e'\|_\infty/16
\le\tfrac12\|\delta e\|_\infty/16+
8\|\delta a'\|_\infty/16\le\tfrac34D.
\]
所以该域内 \(D'\le3D/4\)。

原Q24每次RNE的绝对误差≤Δ/2；比较两条轨迹，单次乘法误差差≤Δ。
于是h'、a'、r'的误差项分别≤Δ；
e'的两个乘法加上h'传播给出≤10Δ，除以16后≤5Δ/8。
得到同步数值步的明确界：
\[
D'\le\tfrac34D+\Delta,\qquad
D_n\le(3/4)^nD_0+4\Delta(1-(3/4)^n).
\]
量化结论是4LSB邻域界，不是严格格点收缩或精确同一固定点。

### 不变域不是空条件

width5/top_k1，恒定drive=(1/4,0,0,0,0)，阈值固定0；
取h_0∈[1/4,3/4]、其余h_i∈[-1,0]，a仅在坐标0正，
r各分量在[0,1]，\(\|e\|_1\le1\)。
下一步h_0∈[3/8,5/8]（加至多Δ/2舍入），其余仍非正，故S={0}不变。
eligibility的未投影L1≤1/2+3/16+3Δ<1，所以不会触发4的径向边界。
activity仍在[0,1]。第一步从零状态执行该drive就能进入这一域。
这是可达、可核对的受限profile；不是多模态任务效用的证明。

### 与异步运行的关系

上述界针对同步数值步。要接入原异步定理，还需逐块更新的共同加权界、
陈旧度上限、公平调度和该不变域在实际调度下保持。
本文没有把同步推导记为调度器已闭合。

## 6. 开发计划

在stem/profile manifest中声明所求性质：数值有界、受控瞬态、允许周期、区域收缩、扰动界，分别验证。
保留一般Sparse以支持循环动态；为需要固定点求解的器官选择经过证明的受限profile。
active-set margin和eligibility余量应由有界检查器核对；不得只在起点测一次就假设永远保持。
真实任务比较同时记录切换次数、投影、延迟、失败恢复、资源和NDU，不能只比较收敛速度。

两个反例说明现有证明的适用边界；受限profile说明无需重写整个framework也能获得具体稳定性条件。
所有数学推导都需要与实际执行资格分列。
