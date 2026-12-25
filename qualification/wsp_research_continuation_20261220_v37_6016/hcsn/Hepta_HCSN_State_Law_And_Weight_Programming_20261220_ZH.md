# HCSN 的状态律、实际权重与可解析编辑范围

2026-12-20，America/New_York。本报告新增两个真实训练导出的保存轨迹分析、另一流式读出的原48行重建、两格交叉读出和状态目标到权重条件的解析推导。新增body前向、训练、采样、候选checkpoint和交易均为0。

## 1. 结论与对象

固定完整状态时，部分下一步boundary目标可反解成线性drive约束；固定完整轨迹时，可以直接编辑线性读出。两条路径都须验证候选自己的轨迹、动作与任务价值。物理状态、特征和权重坐标必须分别绑定。

当前没有证据要求修改Reset代码。两个QVI保存轨迹的质量误差均不超过2.3315e-15；FIFO有229处原字差异，全部至多3 ULP，最大绝对差6.9389e-18，低于原golden的2e-11容差。具体oracle算术路径未在本次重新执行，不能据此认定原生copy语义错误。

另一流式ridge原件则给出保留集退化：MSE从0.02664195492682315增至0.043619512098774745，25行改善、23行退化。算子与来源一致，并不保证解析读出具有端到端收益。

| 对象 | 相关坐标 | 本报告范围 |
|---|---|---|
| Pocket4 Laya/ModernBERT | PRICE/ACT适配器及校准 | 主报告另述，本次未改写 |
| Fit53 | Q147、Belief49、六动作 | 同题共同编译和Adam/HIA比较独立推进 |
| HCSNQ001 | 76个动态/初始参数、90个读出参数，F64 | 两个真实训练导出及同一输入的80步golden |
| 流式HCSN shadow读出 | 冻结BatchedFlow，7维特征加bias，共8参数 | 原48行重建，与QVI90参数头不同 |

主线固定为[dd25ea19](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/dd25ea192c1be82044066706d38d894f74865ee6)。QVI源码SHA256为dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28。两份1,526字节模型SHA为143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299和0ceae27ca0dab28d059612fc88d395475e543f349c71c4122eafb3f1204e3f26。完整Git对象和332个参数词均核对。

12月17日原字审计已确认两模型全部166词不同，也已证明folded范数依赖坐标。此次当前原件再次相符，不计作新发现。已读既有[Hepta_Current_HCSNQ001_Weights_And_NDU_Review_20261217.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-bba5bab18bfc8191835284b334dbba04_8da960a3c0b48191a74898256d846263&account_id=personal)当前v1：140145B、SHA08cc862e6c629da31e6cde658e5f8828220f7ec3021d7638fb1b195e27fc09d1。

## 2. 完整保存轨迹

两份golden各290144B、1条80步序列，输入原字SHA相同，为7e777abd65c4047693433d5419cc779b554b65b11cd8dbf13abb4091c38c79e3。共读取160步、1280个cell状态、8848个相邻FIFO槽比较，没有重生成状态。

| 保存值核对 | raw | anchored folded |
|---|---:|---:|
| 最大质量误差 | 2.3314683517128287e-15 | 2.3314683517128287e-15 |
| boundary更新保存值残差 | 0 | 0 |
| FIFO原字相等 | 4300/4424 | 4319/4424 |
| FIFO不同原字数 | 124 | 105 |
| FIFO最大原字距离 | 3 ULP | 2 ULP |
| FIFO最大绝对差 | 6.938893903907228e-18 | 3.469446951953614e-18 |
| 绝对drive至少8的cell步 | 24 | 10 |
| 绝对drive至少16的cell步 | 0 | 0 |
| age质量最大值 | 0.15743572749782916 | 0.15589936782308797 |
| 保存特征上头重放最大差 | 8.881784197001252e-16 | 7.993605777301127e-15 |

229个FIFO差异的tick、cell、slot和原字完整保留，均位于destination_slot0。Rust使用槽复制，golden使用整体容差，因此不能把golden直接当作HIA逐字FIFO参考。应绑定具体运算顺序，再检查物理质量与任务结果。

原导出记录的1495条开发集准确率为1135/1495与1357/1495。本次未读这1495条输入或重跑准确率；两模型的76个动态参数也全部不同，不能将历史差异归为纯90参数头折叠。

## 3. 两格交叉头与精确分解

固定实际保存特征phi0、phi1与原头Theta0、Theta1，原对角两格已重放。此次仅增加两个交叉头，不重跑body或对角F64。[QVI forward源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-neuron/src/hcsn_qvi.rs)只在完整时间演化后读取这90个参数。

| 保存特征 | 头 | 顺序F64 argmax |
|---|---|---:|
| raw | raw | 5 |
| raw | anchored folded | 1 |
| anchored folded | raw | 5 |
| anchored folded | anchored folded | 5 |

该条golden未在本分析中绑定类别标签，表中没有正确率含义。交叉格也不是完整Rust/HIA前向执行。

bias并入增广特征后，精确实数恒等式为

\[
\Theta_1\phi_1-\Theta_0\phi_0
=(\Theta_1-\Theta_0)\frac{\phi_1+\phi_0}{2}
+\frac{\Theta_1+\Theta_0}{2}(\phi_1-\phi_0).
\]

10项恒等式使用原binary64字对应的有理数，残差全部为0。输出1的头贡献约+13.81703、特征贡献约−14.48599、合计−0.668962；输出9分别约−8.44987与+14.09675、合计+5.64688。两部分会抵消，最终logit不足以单独定位“坏权重”。该对称分解依赖声明的两个特征与头，不是训练因果贡献或各body参数的唯一归因。

## 4. 解析读出失败的原件实例

完整读取590B artifact、5390B contract和9963B原48行。行原字SHA为d18bbe4f83ca66bf26bee56afe2088f290879cd55c76c664b715bf8b1467d928。contract记录1个训练episode、12个held episode。这些行已经公开曝光，不能重新称为本轮独立测试集。

96个顺序F64预测重放与保存旧/新预测的最大差分别为8.3267e-17和2.2204e-16。另96个精确实数预测得到MSE增加0.016977557171951593、25行改善、23行退化，与[原Rust测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-neuron/tests/hcsn_shadow_readout.rs)的负结果一致。本次未运行该测试或重训ridge。

令e为旧头误差、d为新旧分数差。沿固定方向的理想实数插值损失为

\[
M(\alpha)=0.02664195492682315
-0.0057051537908837735\alpha
+0.022682710962835365\alpha^2.
\]

完整系数保存为有理数。平均损失和逐行保留不同：第i行要求

\[
\alpha(2e_i d_i+\alpha d_i^2)\le0.
\]

48行与0≤alpha≤1的全部逐行条件交集，上界实算为0。因此缩小已有更新方向，不能在理想实数模型中得到非零且逐行无损的修复。FP64权重插值会有舍入平台，极小alpha可能保持原字不变；实数结论不排除这种零行为变化。本次未用曝光行选alpha或创建第三个头。

## 5. First-Passage、Reset与Continuation语义

流式读出明确绑定LegacyStepInitialActiveRisk。图中第四列虽标为first_event_probability，原生产者含义是区间起点活跃群体的首次事件风险。先在main读取旧生产者文件得到404，随后沿[PR7149](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7149)的head 99da1c9fa36d134aea7f39be57b290cbad677089恢复三份源码；SHA与contract一致：backend为da220cea…5940、batched_flow为6910d146…8495、flow_semantics为74263620…a0b。

源码和Rust消费者显式区分两个入口，physical行不能冒用legacy身份。因此这里确认的是Agent应理解的语义边界，不能报告为未保护的混用bug：

- legacy risk统计起点活跃质量和边界瞬时命中，排除initial refractory质量。
- physical risk统计起点活跃与refractory质量，并从后续首次命中群体扣除已经初始命中的质量，避免双计。
- expected event count包含重复事件，可以超过1；first-event probability不能简单跨区间相加。
- 此流式Call是同一有限生成元下的固定策略Continuation值，可以为负；它不是Fit53的Call/Put终止分数或已求出的最优停止优势。

BatchedFlow采用Erlang phase，rate=stages/refractory；QVI采用8槽固定FIFO。即使均值相同，等待分布仍不同，读出权重不能把前者改为后者。切换观测律、等待律或控制语义需要新状态/特征身份和重新验证。

## 6. QVI状态律的结构性正性

以下为当前源码十进制数学骨架在精确实数下的推导。实际FP64常量、libm和累计舍入另受数值门约束。

物理boundary b在[−9/20,−1/20]，span=2/5、relax=3/2、DT=1/80。sigmoid目标t在同区间，故

\[
b^+=(1-3/160)b+(3/160)t,\qquad
v=(3/2)(t-b),\quad |v|\le3/5.
\]

boundary更新是凸组合。扩散D=1/32、dx=1/20、mu=−1/2，令z=mu−v，则

\[
z\in[-11/10,1/10],\quad
r=25/2+10z\in[3/2,27/2],\quad
\ell=25/2-10z\in[23/2,47/2].
\]

内部stay为11/16。边界kill=25时，下边界stay≥83/160，上边界stay≥63/160，各系数非负。active质量流向相邻格、age或escape，旧age释放后按归一B3分配，所以精确运算中总质量守恒。

RESET=1/5，gap在[1/4,13/20]。deposit的coordinate=gap/dx−1/2，四索引为floor(coordinate)−1至+2，完整范围3..14，在40格以内。8个DT的实数等待时长为1/10。这些范围来自结构和状态域，不要求读出权重达到特殊训练值。

独立数学审阅确认上述范围、边界stay、B3索引、FIFO时距和逆映射；其审阅没有运行模型，也没有声称所有FP64修改已被认证。

## 7. 下一步状态目标到权重条件

固定初始8参数、完整状态和输入时，drive由输入、bias、自身旧boundary、跨层旧boundary及两个正gain线性组成。52个普通线性坐标加16个正gain，共68个坐标。文件中的gain是softplus之前的raw参数；线性性属于正gain坐标，写回需softplus逆和F64有效性检查。

给定下一boundary区间[L+,U+]，alpha=3/160，由

\[
b^+=(1-\alpha)b+\alpha(LOW+SPAN\,\sigma(d))
\]

得到

\[
p_L=\frac{L^+-(1-\alpha)b-\alpha LOW}{\alpha SPAN},\qquad
p_U=\frac{U^+-(1-\alpha)b-\alpha LOW}{\alpha SPAN}.
\]

当0<p_L≤p_U<1，允许drive为[logit(p_L),logit(p_U)]，形成68个有效坐标的线性区间。p_L≤0对应无有限下界，p_U≥1对应无有限上界；不相容区间应拒绝。有限实数sigmoid不取0/1，但FP64可能舍入到端点，开闭和数值余量须另验。

这条路径无需目标网络反传，却仍有多步耦合。动态参数变化会改变后续boundary、active、age、escape和Call/Risk。可以先提出物理自洽的完整目标轨迹，再计算其观测并联合编译drive条件；也可以只修复一步后重建真实后缀。旧轨迹上通过的条件不能替代候选自己的轨迹。

若原目标是raw参数范数，在正gain坐标中不能直接换成普通欧氏范数；变换应保留原度量。只改90个头参数不改变给定输入序列的QVI物理前向，但系统若用头输出选择后续动作或输入，占用轨迹仍可能改变。

## 8. NDU与HIA衔接

Agent先区分状态律、观测语义、读出与策略价值，再选择编辑坐标。固定状态律的读出编辑可复用已绑定特征，动态drive编辑则重建后缀。候选真实动作、占用分布和Continuation进入全局NDU验证。正性、drive区间可行及精确分解都不等于根效用提升或全局最优。

HIA后继接口可以增加完整状态/观测律标识、正gain与raw参数双向映射、目标boundary区间与数值余量，沿现有inspect、typed patch、验证和原字恢复继续集成。当前Q147同题实验保持原数据、协议、目标、预算和唯一身份，本报告没有改动该科学任务。

## 9. 实际执行与证据

保存值分析exec63b11c：CPU0.074232834秒、wall0.079332183秒。FIFO诊断和两格交叉execbdbdda：CPU0.019058133秒、wall0.019322123秒。只计保全数据的CPU分析，网络、工具与Agent费用未完整计入，不能据此声称全方法成本优势。

第一源码analyze_hcsn_saved_checkpoints_v1.py为12464B/SHA21a7567c6af4270107255fffb33a97debe10913010eadbe326dda60fd9e988ae；第二源码analyze_hcsn_fifo_and_crossheads_v1.py为7058B/SHA55f54a3594c0a898413530bf73f8ee10f542e0b479718cecae8425618156988b。原Git响应、16件原件、两次方案/真实回执/完整结果、生产者恢复来源及独立数学审阅随证据包保全。旧训练、旧测试、重复读取的原权重与本次新增分析分别计数。
