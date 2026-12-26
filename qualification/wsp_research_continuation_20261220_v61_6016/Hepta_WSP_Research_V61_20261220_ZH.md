# Hepta Weight-Space Programming 研究推进 V61

用户日历基准：2026-12-20，America/New_York；设备归档12月21日标签按来源保留。

## 一、当前结论：V61

本版完成了原根收益与首次命中概率的精确计算，结论明确：四状态权重修复成立，但在冻结的278状态世界、两个固定law下，原始起点的价值增量和进入编辑集的概率均严格为0。新增HIA行构造器36项实际功能资格也已通过。完整177世界原件来源已闭合，下一步用保存价值做懒计算规划和可达位置筛选，再处理共享参数实现；尚未得到177世界新候选或生产端到端收益。

本节使用2026-12-20用户日历基准，设备和原件的12月21日标签按来源保留。后文历史章节不改写；其中历史“尚未执行”描述以本节及最新专项报告为当前状态。

### 1. 实际无梯度参数修复

父模型e6的完整SHA为e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4。保留其原参数，新增共享ReLU残差：

\[
Q'_1(x)=Q_1(x)+\alpha\max(0,u^\top\bar x).
\]

u来自此前一次LP的86个实际F64字，按冻结四点规则选择尺度，实际α=1、k=0。参数真正写出、读回并加载，运行接口没有state ID。

| 实际检查 | 结果 |
| --- | --- |
| 候选参数 | 87个活跃F64字，696 B；SHA 90d6ad0792024e4a29a6ecb079154f67986f690811ff8051c00b1f4c97328279 |
| 同结构控制 | α=+0，仍计算相同门后返回父Q原字 |
| 完整配对 | 候选597点＋控制597点，另4点固定尺度预计算 |
| 动作变化 | 全局330/333/336/339，即iid00的11/14/17/20；READ(2)→WAIT(1) |
| 保护 | 其余593点完整6Q原字相同；old33的319点动作全同 |
| iid00策略 | 全278字节逐字等于预先冻结的πB计划c6edf705… |
| 机器误差与配对谓词 | 597门界行的3582项、597配对行的3586项全部通过 |
| 本次新增训练、LP、原Actor、价值DP | 均0；历史LP和父前向的成本仍保留 |

本次运行的是实际加载后的残差模块，输入包括已绑定的父Q与85维输入；尚未重演完整父Actor加残差的177世界集成路径。新增模块对父其他输出按组合接口透传；原597点的mass/bank也有原字核验。

实际1198次门、101830次F64乘、103028次加，另4次活跃残差乘/加。子wait4 CPU1.253141秒，父含归档增量0.149908537秒，父wall1.764374091秒。内部worker计时为重叠范围，不另累加。

完整归档4508830 B，SHA bf2da886c92bea6e0ebf5bcc5148ff49de30dfc4801680f6510c25e863a86642。首次上传因执行环境离线失败，恢复后核对同一原件并成功保全；132归档成员、76个raw输出2848453 B、47件冻结闭包1572301 B全部对应。没有为恢复原件重跑科学实验。见[实际结果目录](../wsp_residual_relu597_actual_20261220_6016/)和[原始归档](https://chatgpt.com/library?file_id=libfile_fde3_f-b1332327f3048191a2d7800f71a4254e_8da960a3c0b48191a74898256d846263&account_id=personal)。

### 2. 容量与价值边界

此候选保留48个tanh单元、增加一个ReLU；稠密对应坐标4324→4414，增加90，稀疏活跃参数增加87。旧196维head半径不包含这项扩容。固定48宽问题仍开放。

原48个单元替换几何诊断已完成：21族闭射线最小点κ>0，27族κ=0；后一类对严格正门只有下确界。最小保存距离平方0.66081024789144，原e6 body到P距离平方0.24297909776745。没有声明body预算、选单元或生成该路线候选。见[完整几何报告](../wsp_research_continuation_20261220_v60_6016/body_geometry/Hepta_T4_48_Body_Ray_Geometry_Actual_Report_ZH.md)。

令Δ=Ve6−VR3，B为四状态，πB在B恢复R3、其他保持e6。V59的精确比较给出两law下

\[
b=\mathbf1_B(P_{R3}-I)\Delta\ge0,\qquad
G=V_{\pi_B}-V_{e6}=(I-P_{\pi_B})^{-1}b
\ge\max(0,-\Delta,b).
\]

四点×两law的八个b严格为正，且相对R3的advantage非负。在同一有限共同DAG、支付和固定law下，πB逐状态不低于R3与e6；本次真实残差动作补齐了这一完整278状态世界内的参数实现。

起始状态结果现在已实际完成。唯一运行保持原根0、原两law和预先冻结策略，不另选起始分布。

| 固定law | 原根价值增量G | 原根首次命中p | Hplus＝Hold |
| --- | ---: | ---: | --- |
| learned | 0 | 0 | 366052577712677370/72057594037928627 |
| independent | 0 | 0 | 366052577712672290/72057594037927611 |

完整278行中，G与p非零的状态都只有{1,3,5,6,8,11,14,17,20}；所有Hplus和Hold相等。当前修复改善的是条件状态，原根路径分布在同一完整图、固定law语义下保持相同。新增门的计算费用不能乘以p而消失：若每次调用都运行，就必须计入每次调用，终止决策调用也未必包含在非终止步数H内。

本次新增8个标量场、2224个状态更新、1216次边乘积与1216次累加，306个原质量新归一化；原Actor、LP、训练、旧价值和旧a/b重算均为0。子wait4 CPU约0.158496秒、child wall0.172691564秒；父含归档CPU0.122601551秒。此为新的8字段图DP，不能记成总共零DP。

完整OUTPUTS为1063584 B、SHA c0a1032ff91521ed6bd577aca8224252af500138aef9a765062ffbdfa95ed14d。133成员、45件retained输出、36完整状态页与8340个已保存谓词全部核验。[完整实际报告](../wsp_saved278_exposure_actual_20261221_6016/Hepta_Fixed278_Gain_Exposure_Steps_Actual_20261221_ZH.md)已推送17ed331。原图与精确CSV见[本轮图表目录](../wsp_research_continuation_20261220_v61_6016/figures/)；图只重排保存记录，没有重算科学字段。

共同law下两条轨迹在首次进入B前可耦合。范围R的路径指标期望变化至多Rp；任意First-Passage/Reset事件概率变化至多p；置信度β∈[0,1)的上尾CVaR变化至多R·min(1,p/(1−β))。Belief改变law时需另加完整转移行总变差界。详见[容量费用下界](../wsp_research_continuation_20261220_v60_6016/theory/NDU_RESIDUAL_CAPACITY_CHARGE_BOUND_ZH.md)和[首次曝光/风险推导](../wsp_research_continuation_20261220_v60_6016/theory/EDIT_EXPOSURE_FIRST_PASSAGE_NDU_BOUND_ZH.md)。尚未据此选择NDU系数或声明全局最优。

### 3. 完整177世界的规划条件

原e6在177世界仍有446/440个负价值状态；残差597点通过不改变原拒绝，也不等于新残差通过177世界。

设d+=max(Δ,0)、d−=min(Δ,0)、M=max(VR3,Ve6)。两父动作相对M的Bellman残差可只由保存Δ及对应转移行构造：

\[
\Gamma_0=P_0d^+-d^+,\qquad \Gamma_1=d^- -P_1d^-.
\]

每个law每状态至少有一个父动作满足Γ≥0。两law允许动作的交集若处处非空，固定规则选择的同一个策略在两law中都逐状态不低于两个父策略。交集为空只说明这一受限充分构造未解，不证明所有动作或网络无解。

若一组状态具有相同完整模型输入、记忆和mask，但当前两父动作允许集合的交集为空，则确定性表示无法同时满足这些受限集合约束。其他合法动作仍可能满足价值下界，不能仅凭该冲突宣布必须增加表示。没有此冲突也不保证固定宽度或范数预算可实现。按状态选择父策略的policy switching是已有方法，本文给出适配保存Δ的消去公式。见[双law包络规划](../wsp_research_continuation_20261220_v60_6016/theory/TWO_LAW_DELTA_ENVELOPE_PLANNER_ZH.md)。

177世界原件来源已闭合：76984状态、1239件必需原件、4400322 B全部绑定。R3使用原同平台完整三臂实验的reference_r3，e6使用唯一完整support1_candidate；不以历史NPZ代替这两个实际结果。原law按old33、已曝光的16世界组和exposed128分别保持来源，完整支持包1278成员、5311128 B已保存。此为原件恢复和来源核验，不重跑旧Actor/DP；Fresh6仍未读取。见[全177来源报告](../wsp_research_continuation_20261220_v60_6016/all177_envelope_provenance_v1/REPORT_ALL177_INPUT_PROVENANCE_ZH.md)。

新懒计算利用符号直接证明部分Γ≥0：同动作两父无需求Γ；Δ≥0时e6自动合格；若e6失败，Δ≤0时R3自动合格。未计算数值记录为null及证明类型，不能填0。按未分组、两父、两law的e6优先规则，数值Γ数量最多为2倍存在负Δ且父动作不同的状态数；由原446/440粗计得到1772上限。此上限不能转用于同输入分组规划，也不意味着所有Γ已数值求出。[懒计算推导和独审](../wsp_research_continuation_20261220_v60_6016/theory_incremental_v1/)已经提交。当前新全177扫描仍在冻结执行准备，不将抽象策略或源码静审记为实际候选通过。

### 4. 直接构造与训练的初始化消融

Credit-g固定667条已曝光development fixture、原5fold、训练内预处理及43→1 ReLU→1、46参数架构。新增两臂为统计W初始化和预先指定随机seed0，各1000步Adam、固定末次迭代；W-only使用原保存结果。

| 方法 | 5折平均AUC | pooled OOF AUC |
| --- | ---: | ---: |
| 原统计W-only | 0.771113017616 | 0.769978586724 |
| W初始化＋Adam | 0.755650880805 | 0.752773019272 |
| 固定随机seed0＋Adam | 0.730777854038 | 0.725610278373 |

W初始化比随机臂4折高、1折低，平均差0.024873026767、pooled差0.027162740899。与原W-only相比，训练后的平均与pooled下降。两训练臂各五fold训练BCE全部下降，不能说优化器未降低训练目标。

真实训练logit在坐标映射前后差至多7.105427357601002e−15，最终官方导出也有舍入差。没有额外评价“仅映射、不训练”的held-out AUC，因此W-only与W初始化后Adam是复合管线比较，不能把全部差异只归给梯度。全部折和预定终点均保留。

新增实际10 fits、10000 Adam、10000 backward、10010 BCE、12 AUC。相关已观察累计账本为28 build、85 fits、85000 Adam、132 AUC；字面映射资格无AUC。V2子CPU10.440046秒、父增量0.145630341秒、父wall10.788518684秒。原统计构建、V1依赖失败、752件原依赖恢复及Agent设计成本分别保留，未测成本不填0。

122个实际文件659951 B、完整ZIP719252 B及61026 B事后字节复核已保全。见[完整实际消融报告](../wsp_research_continuation_20261220_v60_6016/credit_initialization_actual_v2/REPORT_CREDIT_INITIALIZATION_ACTUAL_ZH.md)。该结果支持这一合同下统计初始化的价值，尚不支持优于最佳训练或独立未知数据；5折训练集相互重叠，时间上限相同也不等于实际成本相同。

### 5. HIA原生逆加法与实际行构造

原319状态、147族、30305约束行上完成9216次suffix与8901次prefix，共18117次真实原生调用。17925次请求使用此前实际原生返回的依赖。目标ELF保持原46952 B及SHA ec92e222…，没有重编译、新Actor、DP或训练。

全部输入、输出及832字节workspace保全；保全workspace不等于具备18117个独立算术oracle。54351个映射页关闭，567批次的1134条intent/commit事件完整。物理流18624768 B表示447562368 B逻辑帧，两者没有混记。

子CPU5.475963秒、父增量1.256505312秒，合计6.732468312秒；wall6.487036767秒。26成员完整ZIP18944255 B已保存，49件公开文件311254 B已推送并全读回。见[hepta-runtime实际提交](https://github.com/TrillionniumFoundation/hepta-runtime/commit/daecff3fcea59b4249f80be457283c0feaf4e78e)和[资格报告](https://github.com/TrillionniumFoundation/hepta-runtime/blob/daecff3fcea59b4249f80be457283c0feaf4e78e/experiments/weight/hia_inverse_add64_real18117_20261221_v1/QUALIFICATION_REPORT_ZH.md)。

新Q147/H48行构造器已完成36项实际功能资格：18项有效语义、18项输入拒绝，覆盖336个合成状态与1008行。它按48次顺序RN64乘法、+0起点的48次顺序加法及bias-last产生分数，并处理完整6Q、mask、first-legal并列和严格阈值。

V1实际编译的ELF为38432 B、SHA 02ef2d7c2bb244361ff5d1ca060723ac2fe43a78d6cdd960c19e8c8dbea28739。首次p00整页和返回相符，但完整MXCSR出现precision sticky差异，原结果保留失败；其观测窗口含宿主文件/计时操作，不能据此确定单个函数根因。V2把这些操作移出环境窗口，复用同一ELF与p00参考，35次新参考、36次原生调用全部通过，仍比较完整MXCSR，没有掩去sticky位。另一次缺Library派生回执字段的预检在创建child前失败，核实真实Library成功原件后只修正非冻结元数据；科学身份不变。

108完整帧4233984 B、151事件、123冻结输入前后原字均通过独立后置核验。p14实际prefix48为+0、bias-last分数为2^-53，能够区分加法顺序。独立字节审查首版漏canary偏移的失败和修正也保留，没有重跑科学程序。

V2父CPU0.979189392秒、child3.430526秒，合计4.409715392秒。计入V1两次真实child及父CPU合计7.517342061秒；源码生成、准备和零child失败另列，未测CPU不写0。完整包971995 B、SHA 40b2684e6a1757206c1ca642f10a93584e1abe63ac82a50fbe2698639c0ed4bd已保存。[runtime实际报告](https://github.com/TrillionniumFoundation/hepta-runtime/blob/c8c793939c697648255ab0bedc6141b8d73e0c6c/experiments/weight/hia_fixed_q147_rows_functional36_actual_20261221_v2/ACTUAL_QUALIFICATION_REPORT_ZH.md)及50件公开文件已逐字读回。

该结果关闭机器行构造器的有限功能资格。下一步绑定原563a Q147、真实保存H48、6Q/mask及旧producer页，再连接实际返回值、inverse-add与H26；完整planner、live MCP研究F64 ABI、模型质量与生产准入均未因此变为通过。

### 6. 最新公开研究和复现范围

此前已读取作者原文及项目页，本版沿用以下已核实区别：

- [Sparks of WSP](https://rikiyat.github.io/blog/weight-space-programming/)，2026-11-02，报告GPT直接分析、构造和修复权重的早期例子。Qwen3.5-0.8B的0.016%参数编辑及MATH-500 7.9%→48.1%是作者结果，未登记为本项目复现。
- [ASPIRE](https://arxiv.org/abs/2612.29914v1)，2026-12-18，研究G-Schur补偿、释放既有容量和条件计算写入。[作者页](https://nju3dv-humanoidgroup.github.io/ASPIRE/)明确闭式线性代数路径不依赖Agent或LLM；当前读取页面未提供可固定的官方代码提交。本项目已有合并恒等式、body几何和误差研究，尚未复现其21项实验。新增ReLU是扩容对照，不是ASPIRE原架构无扩容路线的完成。
- [Weight-Space In-Context Reinforcement Learning](https://arxiv.org/abs/2612.24990v1)，2026-12-15，使用已训练experience encoder生成策略。测试时无梯度不等于没有上游训练，论文控制速度不直接成为本项目端到端加速。

此前WeightBench、WeightCode、FWSP、COREWSP等论文、代码和复现审计保留在后文。REA式理解、规划、编辑、验证、回滚适合组织工具；当前实现路线是Agent提出行为约束，解析与精确数值工具构造受限编辑，再验证真实工件并交给固定NDU规则。尚无任意网络都能从权重恢复唯一内部语义的通用保证。

### 7. Pocket4和优先计算入口

最近已完成的Pocket4完整观测读取了控制、评价与adapter原字，三个文件为独立快照；本版没有为重复报告再采样。来源设备时间为2026-12-21纽约10:51:58与10:52:21，未改写用户日历。

仍为114 completed、2 failed、0 running、0 admitted，状态HOLD_NEW_TRAINING_FORWARD_WINDOW。resource_blockers为空、MemAvailable约13.31GB；此前memory PSI阻塞在本次采样消失。当前控制器仍报告TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT，worker_launch_authority=false，未分配新前向试验。

候选8fe51f…仍NO_FORWARD_TRIAL、future observations=0。实际adapter9988 B、SHA94a8a227…与此前逐字相同。当前automatic_trading=false、broker_orders_sent=0；这不抹去历史OMS未终结订单和报价断流诊断，本次未重新扫描它们。未改变服务、订单、参数或准入门。见[当前Pocket4摘要](../wsp_research_continuation_20261220_v60_6016/pocket4/PUBLIC_SUMMARY.json)。

HeptaCompute同一原账号的只读检查中，Colab已认证、resource eligible、active_runtime_count=2，但ready=false，原因EXISTING_RUNTIME_REQUIRES_EXPLICIT_BINDING。Kaggle正常查询返回HTTP_ERROR、ready=false。未换账号、抢占runtime或创建科学云任务。旧上传/执行UNKNOWN保持原状态；本地完成不覆盖它们。见[完整当前就绪摘要](../wsp_research_continuation_20261220_v60_6016/cloud/PUBLIC_SUMMARY.json)。

### 8. 费用控制与真正影响起点的修复

新增费用残差推导固定每个law的父价值包络M_l。若Γ_l=r_l+P_lM_l−M_l，实际候选增量费用c_l不大于已绑定上界cbar_l，则逆DAG递推

\[
h(s)=\max_{a\in A(s)}\min_l\left[\Gamma_l(s,a)-\bar c_l(s,a)+\sum_tP_l(s,a,t)h(t)\right]
\]

及固定并列规则选择的π_h，使每个固定law下U_l^{π_h}−M_l≥h。证明为终端到根的逐状态归纳。此递推优化的是辅助的逐步最坏残差问题；M_l随law变化，不能把它写成原固定未知law问题的全局最优解。已给出三状态反例：同一共同策略在两个law下原根实际增量均为2，而该辅助下界为0。下界不正不等于所有固定策略均无收益。

费用稿已独立审阅并修正允许负增量费用时的条件：当前原根语义增量为0时，净增量为−E[Σc]−K；严格下降的准确条件是期望总费用加K为正。只有在所有可达费用及K非负时，一处正概率正费用或K>0才可直接推出严格下降。正的费用上界不能证明真实费用严格为正。[完整推导](../wsp_research_continuation_20261220_v61_6016/theory/NDU_COST_AWARE_TWO_LAW_RESIDUAL_DP_ZH.md)和[独立审阅](../wsp_research_continuation_20261220_v61_6016/theory/INDEPENDENT_NDU_COST_AWARE_STATIC_REVIEW_ZH.md)保留原错误和修订，不存在未执行的费用/NDU数值结果。

另给出[原根可达性与因果定位](../wsp_research_continuation_20261220_v61_6016/theory/ROOT_REACHABILITY_AND_CAUSAL_REPAIR_ZH.md)：原正质量除以正行质量不改变严格正边，因此可以只做布尔图遍历筛掉不可达位置，无需新概率归一化。两父可达集合的并集小于逐状态允许切换父动作的联合闭包，不能混用。精确根增量为候选占用D乘局部Bellman贡献A之和；保存的负Δ可能只是下游损失传播，不等于局部缺陷。此定位稿目前是证明与后继方案，尚未运行全177可达遍历。

新费用规划还需要完整参与Γ，不能用懒计算的null补0，也不能沿用未分组1772数值上限。共享权重、风险硬约束及真实部署费用均保持独立检验。

### 9. 六模块和剩余blocker

| 目标 | 已核验结果 | 下一项实质闭合条件 |
| --- | --- | --- |
| 状态表示 | 实际共享门分开4目标与593保护点 | 177世界完整输入/记忆/mask冲突检查；固定容量实现 |
| First-Passage / Reset | fixed278首次命中原根为0；同law路径等价 | 177世界可达定位、完整重置语义及新候选路径风险 |
| Call / Put双通道 | 有限597点非目标Q保持；构造器纳入完整6Q/mask | 完整状态集和端到端通道保护 |
| Belief | 组合透传；保存mass/bank原字核验 | 完整集成与候选自有law来源，必要的TV误差界 |
| Continuation Q | 真实参数实现πB；fixed278原根G=0已实测 | 能实际改善原根的新位置、全177参数保护、Fresh6原合同 |
| NDU全局控制 | 费用残差下界、保守性反例及费用条件独审 | 固定目标/硬约束下的真实风险、费用与共享参数最优性 |
| 原生WSP | 9093投影、48功能项、18117逆加法、36行构造资格 | 真实输入组合、147族聚合、完整参数事务与正常失败回滚 |
| 直接编辑vs训练 | 初始化消融、实际费用和完整负面结果保留 | 同容量/等实际预算强基线与未曝光评价 |
| Pocket4收益 | 当前模型身份和暂停原因刷新 | 权威输入与正式恢复证据、独立前向窗口和质量数据 |

原件留存、实际残差实现、初始化对照、18117逆加法和36行构造资格分别有成功终态。完整177候选、原生端到端规划器和生产收益仍开放。后继继续全177懒计算与可达定位、共享权重约束及原生组合数据流；这些工作没有用周期续研任务或空耗长实验替代。

