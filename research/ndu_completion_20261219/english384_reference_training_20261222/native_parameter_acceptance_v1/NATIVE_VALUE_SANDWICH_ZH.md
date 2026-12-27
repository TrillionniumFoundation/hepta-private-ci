# 原 C 共享 native 策略的双风险最优值夹逼

## 1. 结论与两种证据的分工

固定当前已接受的 FIT64 queried profile、完整 EP11 两前缀起点、64个等质量世界、原任务评估/费用/clock/P-table、原800维公开输入和原合法菜单。设全部参数在整个episode及所有世界之间共享且固定，属于原约束 C，按原导出、三处RNE、clip和最高分tie→slot3执行。

若四个禁旧目标分支分别给出合法全局上界 U_j，且已构造参数 θ̂ 经原typed-reader在目标 Rπ 上逐槽一致，则

L(θ̂) ≤ V_native* ≤ max_j U_j。

L(θ̂) 来自该参数实际复现的完整同图策略 witness 的 NDU 下端；U_j 来自对应受限表类的真实全局上界。它们必须分列、各自保留来源。分支可行表的lower不自动是native lower；单个policy value的upper也不自动是分支optimum upper。

本件证明适用于任意原 C 的共享四列head策略，而非仅当前构造的双二分类/phase-gate子族。当前证据状态仍分别记录：V8原算序与Root独立整数复核已过；正式原typed-export/reader结果由Root另行接合，不在本理论稿中预写通过。

## 2. 精确策略类与目标

K是固定原图的公开键集合，键是完整原800个Q24输入与原legal mask的canonical值；gid、world_id、支路重编号不是键。原输入和后续操作状态只由可见缓存、历史、物理动作和固定P-table决定。CRITIC分数只经原selector选slot，随后不另外改变held P、task输出、clock或费用。原完整图包含该profile全部合法slot续接；这些是已审源语义，非新训练假设。

对任何固定 θ∈C，由原量化/导出/reader得到四列分数。它在相同公开键上给出同一个合法slot，故诱导一个共享确定性表 πθ∈Π。Π允许任意合法表，但强制原公开键的共享binding及兼容continuation。因此 Π_native={πθ:θ∈C}⊆Π。该包含不要求任意表能被某个θ实现。

C逐列为两384块L2≤(65535/65536)/8、32control块L1≤(65535/65536)/2、|bias|≤(65535/65536)/8；它不是较松的typed-parser条件。所有参数有限，按原导出语义取值，不局限于本次整数格点构造。C保证原typed域与完整critic界的前件；约束并不改变原菜单。

r_L(π)、r_R(π)是同64世界中的整数错误质量，缺失输出依既定assessment计错；预算分别10和11。V(π)是同law、同时间轴、同终端任务/费用下的完整EP11 NDU递归值：每service先取条件均值，再用原held P/duration的flow；风险走普通law质量。它不是简单terminal utility算术均值，也不能用utility secant改变风险权重。

定义 V_native*=sup{V(πθ):θ∈C, r_L(πθ)≤10, r_R(πθ)≤11}。

这里只包括固定共享确定性参数。逐状态新随机硬币、额外输入、在线改θ、新P/task/encoder、跨世界可用隐label不属于该类。即便C包含连续参数，有限K和有限菜单使其诱导表像有限；若非空，sup实际由至少一个表取到，不依赖量化器连续性。

## 3. 四分支覆盖任意原 native 参数

沿已封native矩形证书，四个公共键为旧注册id [223,222,233,232]，旧目标[1,2,2,1]。实际匹配以完整canonical公开键为准，数字只作原注册审计标记。四行构成真实完整左packet L0/L1 与右packet R0/R1的笛卡尔四角，整个32control完全相同，四槽全legal。它们均是共同前缀、已付router后的首个choice，各有2/64质量，之前没有策略choice。

对任意原参数，不论侧projection的RNE/clip如何，令 H_a^L(L)、H_a^R(R)为每侧head实际整数输出，U_a(C0)为共享control+bias整段RNE输出。最终clip之前

m_a(L,R)=H_a^L(L)+H_a^R(R)+U_a(C0)。

令D=m_1−m_2，则严格有 D00+D11=D01+D10。这使用完整packet的分侧结构，不是仅连续800向量的仿射矩形；因此不受独立侧RNE反例影响。两侧或control的任意固定非线性已吸入各自单变量函数。

原selector若返回1或2，它必须是所有合法槽的唯一最高分，因为任何最高分tie都会返回3。最终clip是相同单调函数，故返回1必有D≥1，返回2必有D≤−1。若四角都复现旧[1,2,2,1]，等式左边≥2、右边≤−2，矛盾。论证甚至不需要C的数值大小，因此覆盖整个原C family。

设旧四目标为a_j，定义 Π_j={π∈Π:π(k_j)≠a_j}。每个θ至少有一个j使πθ∈Π_j，故

Π_native ⊆ ⋃_(j=1)^4 Π_j。

四支允许重叠，OR覆盖不要求互斥。各支仅限制共享表的所选slot，保留原800输入、原physical legal mask及动作语义，并在该canonical键的全部出现处施加限制。不能把“forbid目标”当成给native另改mask后才选出的策略。本次已审四支adapter正是复制node/actions而保持canonical公开输入不变的实现。

## 4. 全局上界的来源

令 F_j={π∈Π_j:r_L(π)≤10,r_R(π)≤11}，OPT_j=sup_{π∈F_j}V(π)。分支上界必须证明 OPT_j≤U_j，来自同图、同预算、同binding语义与完整两前缀起点。区间oracle的 global_upper/optimal_value_enclosure 上端可在其合同下承担这一角色；普通某个witness.value上端本身不能。

任取全native风险可行πθ，由覆盖有πθ∈F_j，故V(πθ)≤OPT_j≤U_j≤max U。对所有θ取sup即得 V_native*≤max U。

风险是同一两整数质量预算，不可每个世界分别调预算、按utilities分母改风险或换成未接回prefix的局部模型。上界可由放松约束得到，但放松关系必须正确。原同完整EP11 scalar teacher若已证明是所有动作表的上界，则也可给每个子类上界；这仍须列为独立来源，不能冒称已穷尽分支。

若某支严格证明F_j为空，可把该支上界记为−∞并从max中去掉。WorkLimit/目录耗尽/未知lower都不等于空支。只要该支仍有合法upper，夹逼继续成立但可能很松；若某个可能非空支没有可核upper，则全native上界未完成。不能把缺失支默认为0，除非同profile值域另已证明0是合法上界，并明确该来源。

上界取四支max只解决同一冻结law下的原queried native family。它不自动上界I0条件选择器、额外免费程序、随机混合在不同风险上的新可行组合或新交互架构。

## 5. 参数下界与完整EP11继承

给定一个已验收的风险可行表π̂及其可达闭包Rπ̂，原图记录同64世界全部从I0起始的prefix、service、choice、terminal与assessment。设完整native参数θ̂∈C在Rπ̂每个公开输入上经原reader选槽都与π̂相同。

按最早可能分歧归纳：共同I0/encoder/service链相同；每个到达choice之前操作状态、固定P、输入、mask、clock和ledger相同，因此该输入属于原Rπ̂并选相同slot；固定law的后续service/分支再相同。有限图上不可能存在首次操作分歧。于是在每个原世界中，整个操作路径、输出、终端assessment与费用完全相同。raw score trace可以不同，不能把此命题写成原始日志逐字相同。

风险直接按同world assessment计数，所以r(πθ̂)=r(π̂)，不使用utility secant。完整EP11值相等需要的不仅是terminal label相同，还包括中间clock/held P与条件group；上述操作路径归纳也保持这些量，故每service同条件均值、同flow，两个共同prefix亦同，递归得到V(πθ̂)=V(π̂)。

因此若π̂的可信同图witness区间为[l̂,û]，则l̂≤V(πθ̂)≤û；且已知r(π̂)≤(10,11)时，l̂≤V_native*。这里只要求Rπ̂上匹配，不要求匹配240个counterfactual桶的任意默认补全表。新参数会自行定义全K上的共享表，未访问处的动作不改变本次law的实际路径。

本次候选1ea97bd2889e5f18b8a64e9ce3f63709508aee70，40,150B，
SHA256 0e2b8e7910009592521d3fd8b37a57393b4c214571a9443ceebb149e0bb52531，
提供真实800×4+4参数及C证据。它的V8源等价核与Root独立整数复核均为88/88，最小间距126ticks；仍将原8个typed导出/原reader实际结果作为独立接合项，不把本段候选事实改写成该运行已成功。

## 6. 合并后的最优性、收益与停止表述

令U=max四支有效global_upper，L=l̂，若上述参数接合完成，则

0≤V_native*−V(πθ̂)≤U−L。

所以“optimal value enclosed”可指这个已指定的原native family；不能仅因U−L很小就写实数目标恰相等、唯一最优参数或超出law的全模态最优。若使用有理区间，max及U−L应精确分数计算，不用浮点显示值相减。

若另有同图免费cheap的区间[c_lo,c_hi]，且L>c_hi，则原native参数的保守收益下界L−c_hi严格为正。cheap只是该收益比较的独立reference；四支upper本身属于queried family。若要讨论“先固定选择cheap或queried”并集，须显式作外层max并沿已封program-start命题处理，不能悄悄把free cheap写进paid分支。

如果原typed-reader未完成或存在一个Rπ̂槽不同，当前只能报告表级lower与参数候选状态；不能由期望小损失、88平均准确率、C可行或连续margin推断预算仍可行。本次原风险恰占满10/11整数预算，这更不能接受未核的近似复现。

如果只有个别分支complete，整体native upper仍可用所有分支合法upper的max；其tightness由最松可能分支控制。任何源/数值失败均保留已证下界，不填造精确最优。无需额外fit才可以得到这个夹逼：所需是已存在四支upper、参数真实可行性与同slot继承证据。

## 7. 最小可核接口

一个结果记录应分别保存以下对象，现有冻结核不必修改：

1. scope：graph/law/reader/exporter/原C/公开key定义/完整两prefix起点/错误质量预算[10,11]。
2. coverage：四完整canonical keys、旧目标、原矩形证明、all-legal、共同control、首choice正质量事实；参数family是固定共享确定性原native。
3. branch_upper[j]：具体restriction、状态、真实global_upper的精确有理对、该upper来源（风险oracle或独立放松上界）、完整同图scope；infeasible须独立证实。
4. incumbent_parameter：完整800×4+4 pin、原C整数/精确检查、原quantizer全字一致、8个typed导出及原reader结果pin。
5. incumbent_policy：same-selected覆盖的真实Rπ̂闭包与64世界终端覆盖，原witness.value区间及双risk；明确它不是分支global_upper来源。
6. conclusion：L、max_j U_j、U−L，若比较cheap再单列cheap区间与正收益差；未完成前件保留pending状态。

独立审查者可只核这些关系，无须重复encoder、task、训练或oracle。这里的字段是证据分工说明，不新增权限许可或另起资格任务。

## 8. 已接受四分支上界的实际接合（原reader仍待）

Root已完整接受原四支H输出及独立图/风险/上界的21,429项检查，正常提交
8b9645db50202e2525be29058e9c5a8ea8f12519。
独立Root review为blob 10974b827e8cdd075ed27b304b3907a3134cda17，
6,630B，SHA256 8865e0d7b972e0629dd5da5d5c26bd6c4e72ed26f057dae3581961f856ef5ac9。
本小节接收Root的正式验收结果；本agent未为它另开Git读取，不把消息接合作为自己重读四大原件。

真实四支global upper的max来自case forbid_233_2：

U = −750311756935115445718147332289 / 1267650600228229401496703205376。

新完整同图witness已固定的value下端为

L_policy = −1500623513870230891436294664889 / 2535301200456458802993406410752。

本agent对上述精确整数做了直接同分母计算：

U−L_policy = 311 / 2535301200456458802993406410752
≈ 1.2266787076186734×10^−28。

因此在原typed-reader接合通过后，第6节所述原native最优性缺口上界就是该精确数。现在L_policy仍明确称为已验收表策略下界；其“可执行native下界”标签待原模块结果，不从JS候选自行升级。

另一个结论不依赖候选reader是否完成。Root已经核出旧无限制表witness下端L_old与上述U的差：

L_old−U = 3933364434444791306838027 / 2535301200456458802993406410752
≈ 1.5514387141601256×10^−6 > 0。

设V_table*为原同law/预算下全部兼容共享有限表的最优值，则

V_table*−V_native* ≥ L_old−U > 0。

这已经排除原C/shared-native类中任何“与旧无限制表最优同值的另一替代表”，比旧单个XOR表不可实现更强。它依赖已接受的四支全局upper和旧表lower，而不依赖本次新参数的H成功。不得把这个有限profile严格容量价值差外推成所有encoder或新增交互结构的普遍差距。
