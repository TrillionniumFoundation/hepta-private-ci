# Hepta Weight-Space Programming 研究与实际验证

本轮用户日历基准：2026-12-20，America/New_York。设备时钟、归档文件名中的12月21日标签按原来源保留，不改写为用户日历时间。生产checkpoint和交易状态保持只读。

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

## 二、Pocket4 实际模型和训练收益

### 2.1 当前状态与完整身份

**12月20日07:30的完整观测；之后11:53和13:44的刷新见2.9–2.10。** 控制状态采样于纽约07:30:28.064，评估状态采样于07:30:13.516；原job和实际adapter也已重新读取完整字节。仍为114 completed、2 failed、0 running、0 admitted，候选仍为8fe51f…bf5a，完整adapter SHA为94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0。控制状态为HOLD_NEW_TRAINING_FORWARD_WINDOW，资源blockers为空、manual_hold=false、worker_launch_authority=false。日历当前为MARKET_SESSION_CLOSED，下一资格时间为当天17:15，最早可容纳完整窗口的时间为17:17；这是日历计算，没有新增trial或未来样本。

原job完整33,745字节SHA为6aa613e66402422a3a3e8061d5d4b64543579e4823518dd39cccd2d39131b5a5。四epoch训练请求按job重置optimizer，114个完成job不能相加成同一模型的连续训练步数。当前NO_FORWARD_TRIAL注册的checked_at仍为原11月5日，future_observations=0。评估汇总仍是71个历史REJECTED plan、1,005 observed、3,431 censored；自动交易为false、订单数0。控制/评估文件逐个读取，不构成跨文件原子快照。本次没有新的训练、行情扫描或参数写入。

本次完整控制、评估、job、adapter原字节、失败与成功传输响应均保存于 `Hepta_Pocket4_Actual_Model_Status_20261220.private.zip`，74,723字节、SHA5924b259c2687a7e6cea312b20befe3827329eae4cdd7d1c5b3025ff895cec10。它更新下面保留的12月18日历史观测，不删除此前失败记录。公开摘要与私有原件位置见 `qualification/wsp_pocket4_current_status_20261220_6016`。

12月18日曾成功取得的控制状态时间为纽约 11:26:47.935，评估状态时间为 11:26:57.022：114 completed、2 failed、0 running、0 admitted；当前候选仍为 8fe51f…bf5a，对应下表 94a8… 小适配器，本次完整 adapter SHA 与版本仍相同。原 job 本次元数据读取 SSH255，未取得新的 job 字节或身份，沿用上次成功读取作为历史证据。当前控制状态已变为 HOLD_NEW_TRAINING_FORWARD_WINDOW，阻塞为 TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT；资源阻塞列表为空，manual_hold=false，worker_launch_authority=false。该控制器没有记录运行中的训练任务，不能把已完成候选称为正在训练。

02:49:23–02:49:32 EST 的较早快照曾为 WAITING_FOR_NEW_MATURE_LABELS；06:24:24.383 曾为 HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE，原因 HOST_FULL_MEMORY_PSI_PRESSURE。08:34 状态与本次 11:26 的新控制观测均记录同一窗口阻塞。早先可用融合窗口 0、不可用 24及权威行情约 44.12 天未更新，是旧窗口记录，未作为新测量使用。新状态给出下一个日历资格时间为纽约 12 月 20 日 17:15，但未分配 trial，也未证明届时具有新鲜数据或实际启动资格。

06:24 的资源诊断明确 manual_hold.present=false、scope=NEW_HEAVY_GPU_WORK_ONLY、historical_cpu_closeout_blocked=false。独立历史 CPU 探针使用 1 核、8 GiB 实际 cgroup 上限和启动时至少 10 GiB MemAvailable 门，没有修改原训练资源门。当前候选仍注册为 NO_FORWARD_TRIAL，其 checked_at 为原 11 月 5 日，future_observations=0；这项注册状态不是性能结果。完整新快照与执行前冻结记录见 `qualification/wsp_pocket4_actual_six_forward_20261218_6016/frozen`。

早先进程/服务检查发现执行服务反复退出、控制 socket 缺失。最新记录 automatic_trading=false、订单数 0、source_check=NOT_PERFORMED_FOR_STATUS；不能用状态读取声称源码已再次核验或服务问题已修复。当前评估汇总中的 71 个 REJECTED plan、1,005 个 observed 和 3,431 个 censored 计数属于整体历史记录，不是当前候选的独立未来试验。三个文件分别读取并逐文件 SHA 校验，不是跨文件原子事务。参数编辑无法补回缺失行情和未来评估窗口。候选尚未取得 forward trial，不能称已在未来质量试验中失败。

08:35 历史快照中控制、评估、原 job 完整字节 SHA 分别为 `51f825a76e352e276e07b84af327adb4de5701af638b02dc04f2a817b27713ab`、`64358595f47d24d8e3ff535df8dd8f64ef94a7438c518bd171adb3d8613e26f6`、`6aa613e66402422a3a3e8061d5d4b64543579e4823518dd39cccd2d39131b5a5`。当前 adapter 的版本、9,988 字节及 SHA 仍相同。父目录再次只见 adapter.safetensors 和 candidate.json；较大根目录读取超时、已识别 seed.json 的元数据请求 SSH255 失败均保留，不能据此称文件不存在或父训练数据已经恢复。公开摘要见 `qualification/wsp_pocket4_current_status_20261218T1335Z_6016`。

11:26 新读取的控制和评估状态 SHA 分别为 `fe6b3e6abcdaa3ea0741fb1982c395bdf65993427c1ea34b4f937b748960b574`、`33fed6b70186991b6b2d855fb70af2067c4688ea1f0289bc0b827124c281a1b5`。两文件逐字核对，adapter 完整身份再次确认；原 job 的本次连接失败原响应一并保留，没有重试或据此推断文件不存在。此次没有新训练、Actor、行情扫描或权重写入。完整 8 成员包为 [Hepta_Pocket4_Current_Model_Status_20261218_1126_NY.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-6d5f71a351f48191bc8174235ceae4a3_8da960a3c0b48191a74898256d846263&account_id=personal)，13,098 字节、SHA `2ebc61ddceda4a5a38288fbd7af43745c6adf8b322b0e4344447d4cb4e1515fa`。

随后成功读取 `seed.json` 的完整 308 字节，原版本与 SHA `8d4cdc8250a5a4afb37287dea9792563abf8bfd8cfed0d74ea483a23c8b555cd` 相符。它明确标记 `empty_current_period_seed=true`，`samples=[]`、`source_prefixes=[]`；恢复的是当前周期的空种子，不是父候选的原始训练集。两次内容读取 SSH255 失败与后续成功原响应一并保留。父 dataset 的数据链继续追查，不能用空种子替代。

这次只读恢复的原响应、原始种子字节及不完整配置搜索记录见 [Hepta_Pocket4_Parent_Seed_Recovery_20261218.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-5780ed6de0388191bdd7517a37e7ddcc_8da960a3c0b48191a74898256d846263&account_id=personal)。配置搜索分别触及结果数和遍历条目上限，未找到原训练配置不能解释为它不存在。

| 对象 | 完整字节数 | SHA256 |
|---|---:|---|
| 底座 | 643,835,514 | 9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204 |
| 父适配器 | 9,572 | 52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73 |
| 最新候选 | 9,988 | 94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0 |

三项均重新读取完整文件计算 SHA256，前后 stat 稳定。底座有 170 个张量、321,908,998 个标量，包含温度 buffer；父、子适配器有 2,313 和 2,379 个 F32 因子标量。本地分析读取了实际小适配器，没有将底座哈希检查冒充完整模型 forward。

12月18日之后的一次刷新曾在file_info成功取得7420/2893字节及新的版本/SHA，说明文件仍有更新；完整UTF8读取均返回INVALID_ARGUMENT，随后每文件一次有界binary读取均因原SSH deadline到期失败。没有取得这轮新的状态内容，因而不把11:26的作业计数冒充之后时点的完整快照，也没有据连接失败判定模型或文件不存在。本轮仍未启动训练、修改权重或交易。

16:08:14 UTC（纽约11:08:14）留存的新只读刷新未取得任何新文件字节：control的UTF8读取报INVALID_ARGUMENT，随后control、evaluation、实际adapter各一次binary读取均因原SSH deadline到期失败。该失败既不证明文件不存在，也不证明模型改变或训练恢复；在该次失败时07:30仍是最近成功的完整状态，后续11:53成功刷新见2.9。完整失败原响应保存为Pocket4_Readonly_Refresh_Transport_Failure_20261220.json，Library标识libfile_fde3_f-31371eeaa4788191bd52e35816c4f54f_8da960a3c0b48191a74898256d846263。此次训练、权重和订单写入均为0。

### 2.2 同校准预算下的增量

保存统计来自同一批 32 个训练样本，类别计数 [0,5,8,9,5,4,1]。校准为训练先验加中心化模型残差：

\[
\widetilde p_i=\pi+\alpha(p_i-\overline p),\qquad
J(\alpha)=J(0)-\frac{2\alpha C-\alpha^2D}{n}.
\]

| 比较对象 | 训练 mean Brier，越小越好 |
|---|---:|
| 原始子模型 | 0.9829790930804314 |
| 仅训练先验 | 0.7950361604207759 |
| 父模型＋相同预算校准 | 0.7949827849186403 |
| 子模型＋相同预算校准 | 0.7949825827383402 |

子模型相对先验改善 5.35777e-5，父模型同样校准已改善 5.33755e-5；额外权重收益约 **2.02180e-7**。原始子模型命中 1/32，先验与校准子模型均为 9/32。

程序用 Fraction 精确表示保存的 binary64 统计，核对样本身份、先验 Brier、闭式 alpha 与子模型测量。它是保存训练统计的解析重建，没有新增独立样本、forward 或未来金融收益测量。

### 2.3 有效参数空间和实际目标

| 适配器 | 有效可编辑坐标 | rank 上限 | 相对父模型的有效 ΔBA Frobenius 范数 |
|---|---:|---:|---:|
| scorer.1 | 3,072 | 2 | 0.006038992990 |
| scorer.3 | 768 | 1 | 0.001952419352 |
| act_head.2 | 128 | 1 | 0.001376527637 |

应比较 BA，而非分别比较 A/B，后者受等价缩放影响。3,968 个允许修改的有效坐标与 2,379 个因子标量是不同计数，不能当作可独立设置的全部自由度。

ACT 表示采纳回答／升级处理，不是 BUY/SELL。末层输入 256 维，适配器仅覆盖前 64 列，bias 固定。A 固定种子随机非零、B 初始化为零，有效 BA=0；不是两个因子同时为零。

最新 B 两行互为相反数，共同 logit 更新精确为零。实数代数的容量界为

\[
|\Delta(\ell_{ACT}-\ell_{ESCALATE})|\le0.001946704054\|x_{1:64}\|_2.
\]

系数向上取整；没有据此宣称未读取激活的实际输出变化或完整推理舍入已被测量。rank-one 可表示该 64 维空间内任意二分类对比方向，不能单独认定它有缺陷。

底座三个温度 buffer 都为 1。2688.9150390625 明确位于 training-only action temperature，自然总体正确概率没有完成校准。

当前原生 utility 的输入来自 PRICE Brier、固定行和时间戳。固定 PRICE 参数和合法确定的评估合同，仅改 ACT 末层时，PRICE logits、Brier 与 NDU 递归输出不变。这是有限修改的功能依赖结果，强于某一点上导数为零。

ACT 改善需要绑定真实结果的正确采纳、错误采纳和升级成本合同。若 ACT 改变未来采样或状态分布，必须重新求值，不能复用固定数据上的不变性。

### 2.4 历史样本、父谱系与ACT64可行性

从两个已冻结历史job取回62个OBSERVED行：11月2日19个、10月30日43个；其余140条为censored，未伪造为标签。62份输入、预测及outcome的哈希链、因果状态和300秒成熟条件通过；两历史qualification.state均为REJECTED。351份完整小文件逐SHA核验，8份部署源码和3个Laya Git blob匹配。

62行与当前32个PRICE训练输入、ACT选定40行、完整ACT源394行的input/anchor/original-row交集均为0。ACT源的394行包含45个closed plan，确定性20对选择可重建，实际80步、160次呈现。116个更早源文件引用的hash保留，但未逐一重新读取它们全部内容。

真正已训练父是76d6b1…，原记录17个唯一梯度行、19个scored行、16步；8e3ba4…是其ZERO_DELTA起点，并非另一份缺失训练父。父原dataset完整字节未取回，不能给出祖先行级零交集结论。当前job明确禁止复用旧probe用于晋升，历史标签仍不是新鲜holdout。

实装ACT包含PRICE置信特征，改PRICE必须重算h256；ACT-only可固定表示。前64列rank-one可表达任意64维二分类对比，已推导最小修改凸问题、Farkas不可行性见证与椭球预算判据。原v2研究输出已使用p≥5/6门及|logit差|>10T的OOD弃权，始终无交易授权；理想实数ACT区间是T log5≤d≤10T，实际须复核FP64 softmax和阈值舍入。训练均衡比例与训练温度均不证明自然总体正确率校准。详见[ACT64直接编辑推导](POCKET4_ACT64_DIRECT_EDIT_ZH.md)。

两条预选历史输入的父／相应历史 child／当前 child 六次完整 forward 已在源码、输入、原 ACT profile、实际 systemd cgroup 封套冻结及 Git 提交 `d4c48ea64a39ba7ced1f11591fd69947cbdc90f8` 后完成。唯一进程返回 exit 0、worker_passed=true，44 项检查通过：完整模型与 encoder 各 6 次，额外 PRICE 末层 6 次、ACT 末层 6 次及缓存父 scorer 2 次。完整原件已取回，593,340 字节科学 ZIP 的外 SHA 及其中全部 17 条科学 manifest 均通过，保全包也含唯一请求对账及一次失败读取。

原模型真实输出保全为 46 个数组，包含 PRICE marker/末层输入、ACT 772 维输入与 256 维隐藏量。当前 child 对父的两行 ACT hidden 最大变化为 0.00014495849609375、0.0001220703125，PRICE 末层输入变化为 0.02182459831237793、0.01584172248840332。这直接验证了 PRICE 经四个置信特征影响 ACT 表示的路径。12 次原末层重放、2 次缓存父 scorer 与完整父路径均逐字相同。

CPU 对历史 ROCm 的 raw PRICE、校准 PRICE、ACT 最大绝对误差分别为 4.112720489501953e-6、3.372292095293883e-7、4.481536142186826e-8，均通过预先固定的 atol=1e-5、rtol=1e-4。当前 child 在这两行无旧预测缓存，没有伪称当前 child 的跨后端历史复现。原 worker wall 30.004368501948193 秒，用户加系统 CPU 27.965614 秒，maxrss 2,801,909,760 字节；systemd 另报 CPU 29.304 秒、cgroup peak 3.4G、swap=0。后者与 worker RSS 口径不同。

六次 raw ACT softmax 均为 [1,0]，但 child 按原训练温度及 V2 合同得到约 0.72927、0.72859，均为 ESCALATE_RESEARCH_ONLY，OOD 为 0；不能把 raw argmax 当成研究采纳门通过。完整历史重建成功没有新增候选、训练、交易或质量提升结论。后续保存激活的数学分析另行计数，证据见 `qualification/wsp_pocket4_actual_six_forward_20261218_6016/results`。

### 2.5 固定校准与真实 ACT 表示的可达性

新增的保存值分析绑定完整原 manifest、原六次前向及 F32 激活，已独立审阅并执行。固定当前校准时，对整个合法 raw 概率单纯形给出的 binary64 外界只允许类别 2、3 成为赢家；同批父校准也相同。当前类别 3 的概率下界约 0.253165，而类别 0、1、4、5、6 各自上界均低于它。因此这个排除结论不依赖仅观察的两条历史输入，单改任何上游权重也无法在维持该 profile 时令其他五类获胜。

原 32 标签中只有 17 行属于类别 2、3，故该批标签的命中上界为 17/32=53.125%；这是结构上界，实际已取得结果仍为 9/32，未来总体精度没有同样的数值上界。当前 profile 下表示输出的数学 Brier 保守下界为 0.7321464570487098，不能称为模型已达到的性能。新候选重新拟合均值及 alpha 后会改变这个像集，因此该固定 profile 结论不能证明未来训练或重新校准永远无效。

当前两条实际 ACT margin 为 2664.5157470703125、2655.2908935546875，理想采纳下阈值 T log5 约 4327.641807181408。固定各自 h256，仅编辑 ACT64，最小最终有效矩阵相对范数下界约 0.5709182565189108、0.5757059104915497，均超出名义 0.005 层预算。原 rank-one 足以表达任意 64 维二分类对比；这里的障碍是所选表示、阈值和预算的组合，不能归咎于 rank-one 必然能力不足。

父到当前的理想适配器 margin 贡献约 −2.86607、−2.85773，PRICE 介导的表示贡献仅约 −7.94637e−5、−5.09993e−5，另保留实际 F32 与实数计算的残差差。三个 child 的 ACT 因子原字节并不全部相等，虽然对应历史输入的实际 ACT 输出相等。让输出强行越过采纳门并不自动改善质量，且 ACT-only 仍不改变当前 PRICE-Brier utility。

本次 6 个仿射对比、6 个适配器对比、2 个表示分解、14 个校准顶点及 2 个已保存输出重构耗用 CPU 0.139752107 秒、wall 0.14010757400319562 秒，新增模型/encoder/Torch head/优化/候选为 0。v1 因旧 JSON 投影丢失 SPEC 的 0.0/1.0 类型而在任何数学计算前停止；v2 改为已保存完整原 manifest，哈希和数学门均未放宽。失败及修正完整保留。详见 [固定输出变换与真实 ACT 几何](POCKET4_FROZEN_CALIBRATION_GEOMETRY_ZH.md)；原 RESULT SHA 为 `b95b471a5f645e9996a424c71d5618db32b42470bba7b58aa16f29ca8a693fe5`。

### 2.6 单独改变 alpha 也无法解除五类不可达

新增精确诊断覆盖固定原先验、原 raw 均值下的整个非负截距区间，并同时给出实际 binary64 外包。当前 alpha 上界约为 0.0902964946691489，父上界约为 0.09012180778832085，均由第 0 类的先验/均值比值限制。当前第 1 类要有获胜机会，alpha 至少约为 0.09880173090674708，已超过上界；类别 0、4、5、6 需要的系数更大。整个区间的理想可胜集合与实际可能类别外集仍均为 {2,3}。

原 alpha 是训练 Brier 有界二次问题的闭式解，不能任意调整后仍称原部署校准。这里分析的是放宽该最优性条件的更大集合，用来排除目标；没有新增或采用另一个 profile。当前原 32 标签的理想 label-conditioned Brier oracle 下界为 0.7321568994614073，父为 0.7325112303870224，均不代表真实模型达到的损失。新模型若改变均值或校准族，必须重新分析。

唯一运行校验了 84 个类别比较、14 个统一分量界、14 个理想 oracle 点以及原机器点的 98 项分量包围。worker CPU 0.012814249 秒，监督器 wall 0.08373045199914486 秒；模型、梯度、优化器、候选和 profile 修改均为 0。RESULT SHA 为 34f7735e977db2e31cdd519ebfb7c6d4b9329ee327e289136e5984c21bc58051。完整证明、逐类系数门及原存储数精确舍入处理见 [校准可达性报告第 7 节](POCKET4_FROZEN_CALIBRATION_GEOMETRY_ZH.md)。

### 2.7 旧父训练行的条件性时间排除已补齐

找到了与父 `76d6b1bf…` 清单完全一致的 `train.py` 和 `dataset.py`，SHA 分别为 `67fa9638…a7df`、`c5e303be…a90b3`。原数据选择要求每条行的 `anchor_ms + 1000*horizon_sec <= training_end_ms`，且 horizon 仅为 300 或 900 秒；后续截断和小批次仅取子集。因此，若原任务执行了清单源码及窗口，每条父训练行锚点必不晚于 `1791321786105`。

已审计的 62 条历史观察全部晚于父训练截止 `1791322086105`，最小差为 2,020,819,596 毫秒。一次保存元数据审计完成 124 次整数比较，模型、训练、DP 调用均为零。它建立了这些时间绑定行相对于这次父适配器任务的条件性排除；没有恢复原 dataset 字节，没有建立上游预训练排除或测量式执行证明。原 `job_window_eligible=false` 保持不变。62 行已被研究者查看，当前较晚子模型的评价仍是回溯评价，不能因此称为新盲测。

完整推导、纽约当地时间与来源见本目录 `POCKET4_PARENT_TEMPORAL_SCOPE_ZH.md`；结果 SHA `98f0429dae673a81247123feb87124081ab809261be19ecfc5b41e4b638b4877`。

### 2.8 父原始 dataset 与实际入训成员已重建

后续追查找到了原 bootstrap 冻结清单直接引用的父 dataset：329,839 字节，raw SHA256 为 `de7b1621262bf818e01402f51808fd8a7f54811ccbf1d9cdb6336325224b8fa9`。按原 integrity.py 的 Python JSON 规范化规则计算，digest 精确为父清单中的 `6be938c77498bc7f35a2f42d8f0d312d7b4b9eb19a65302de8ff854b9aaff854`。root 重新读取完整本地原件并独立核对了这两个身份；此前第 2.7 节是在这些原字节尚未取回时完成的历史推导。

原文件有 21 个 samples 和 3 条 source-prefix 声明。唯一一次原筛选器执行产生 42 个 sample/horizon 机会：21 个因缺失或断裂 outcome 排除，其余 21 个经去重留下 19 条评分记录。结合原 train.py 的 `max_rows=64`、`max_steps=16` 和相邻两行小批次规则，实际训练成员可重建为 17 条不同记录、32 次行呈现；16 份历史 step 回执均标记 applied。19 条评分记录的类别为 class 3 共 9 条、class 4 共 10 条，teacher-probability 行为 0；父清单仍为 action_head_trained=false。该父适配器经过训练，ZERO_DELTA 只描述它更早的初始化来源。

这 19 条记录的锚点为纽约时间 2026-10-06 15:47:42.239–15:55:53.893。与 62 条历史观察的精确 anchor/horizon 交集为 0；与当前 32 行及 ACT394 的锚点交集也为 0。这里建立的是本次父适配器训练成员的确定性重建与特定键排除，不推导上游预训练排除、一般统计独立性或新的未来盲测。成员 worker CPU 0.066691392 秒、wall 0.069728553 秒；仅调用原 rows_for_training 一次，未加载 tokenizer/模型，新增 optimizer、backward、Actor 和 DP 均为 0。当前 Python 3.12.16 的重建也不是历史数值环境的执行证明。

三条源前缀已做一次有界只读核验：32,700 字节和 1,466,163 字节的两个报价前缀与原 SHA 完全一致；第三条 1,077,101 字节的 cost-observations.jsonl 在记录路径返回 FileNotFoundError，因此整体 prefix 检查 passed=false。它只说明该路径当时不可读，不能推断历史从未存在或其他备份也不存在。原 config 的 canonical digest `ac5956cf6c36eeb787d751afd5f490b425ecb2d1e1ea03a7557d02fd84415d11` 已知，但原字节仍未恢复。完整来源链还缺这份配置、第三份前缀和历史执行环境的绑定。

公开源码、原始结果和 root 审阅见 `qualification/wsp_pocket4_parent_original_data_20261218_6016`。全部原数据、六块固定版本读取、失败/未知记录与原源码保全于 [HeptaTrader_Pocket4_Original_Parent_Data_Recovery_20261218.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-e8fc60d35c688191a7c68894d0988400_8da960a3c0b48191a74898256d846263&account_id=personal)，410,321 字节、SHA `51491813d77428f18239316cc28ff07e553bc81bab62c4e0069ed50f24b04438`；root 已独立核对整个归档和 Library 身份。原 dataset 与入训成员缺口已解决，未改写旧的 NO_FORWARD_TRIAL 和质量准入结果。

### 2.9 12月20日11:53纽约时间的设备与权重刷新

先前11:08的传输失败保留。恢复后正常host_health确认Pocket4认证可达，完整读取control 16070 B、evaluation 2893 B及9988 B适配器。状态文件时间分别为纽约11:53:34.932和11:53:43.232；这是保存快照，不是原子实时观测。114 COMPLETED、2 FAILED、0 RUNNING、0 ADMITTED，仍为HOLD_NEW_TRAINING_FORWARD_WINDOW。candidate仍8fe51f…bf5a、job仍c216bb…b286；适配器SHA94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0，与上次完整原字完全相同。

新资源诊断出现HOST_AVAILABLE_MEMORY_BELOW_8GIB：MemAvailable=8242728960 B，既有门槛8589934592 B；manual hold不存在，worker_launch_authority=false。训练与完整前向窗口仍不匹配。内部常规日历下一时刻是纽约17:15，不等于未来数据、资源或worker获准。原候选NO_FORWARD_TRIAL仍是历史登记，future_observations=0；活动预测worker0、自动交易false、订单0。

完整11成员包41398 B、SHAdb5f81067e8551a3222697ee0b26bd32b01ef435daf0cb38c57eacb8d9e5b9df保存在[HeptaTrader_Pocket4_Readonly_Refresh_20261220_1153_NY.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-26e5fbb83c948191a8a2029fd22655c0_8da960a3c0b48191a74898256d846263&account_id=personal)。原字、版本、工具返回和元数据格式修正全部保留；新增模型、训练、DP、订单0，资源门槛及日程未改。

### 2.10 12月20日13:44纽约时间的设备与权重刷新

控制文件实际时间为13:43:39.641，评估文件为13:44:02.959。仍为114 completed、2 failed、0 running、0 admitted；当前候选未得到新的未来观察。控制为HOLD_NEW_TRAINING_FORWARD_WINDOW，现有阻塞包括HOST_AVAILABLE_MEMORY_BELOW_8GIB、HOST_FULL_MEMORY_PSI_PRESSURE以及TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT。MemAvailable为7,706,398,720字节，manual_hold.present=false；下一日历资格时间仍为17:15，不能把该时间解释为届时必然获准训练。

原9,988字节adapter的文件版本与完整SHA元数据仍为94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0；本次没有重传未变的模型文件。新control与evaluation均取回完整原字节，SHA分别为9ba4a2e02710f33cab321c428590cbde88cf58cf81f99668f1dbc7048c999807、63e8e0356ee141d31c645edfad7ed64f97fa67b40853bea5f79e3744fd3d842f。两文件不是跨文件原子快照。评估历史REJECTED仍为71、automatic_trading=false、broker_orders_sent=0。

完整5成员归档Pocket4_HeptaTrader_Status_20261220_1344_NY.private.zip为20,439字节，SHA04b76b50f1e13dddc7bbe9c725857c9175ee529bbae38da9b1afa632bddf71a7，Library标识libfile_fde3_f-103daf0623648191a69f70fdc1e4fea3_8da960a3c0b48191a74898256d846263。

### 2.11 日历窗口后的真实成熟标签与数据链阻塞

纽约17:15:46的完整控制状态为WAITING_FOR_NEW_MATURE_LABELS，114 completed、2 failed、0 running、0 admitted；资源阻塞为空，MemAvailable=10685206528B，memory PSI avg10/avg60均0。24小时、300秒成熟训练池中136821个anchor过期、可选anchor为0，最新权威报价仍为纽约11月3日23:59:12.990。17:21健康记录24窗口均INPUT_UNAVAILABLE；17:25的collector本段84次SOCKET_CONNECT_FAILED、0条QUOTE。EUR/USD驱动独立记录PNL_READ_STREAM_CLOSED；execution为auto-restart/exit6，具体失败原因尚待原日志确定。

实际adapter元数据仍9,988B/94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0。无新候选或future observations，未改参数、重启服务或下单。一次只读unit路径查询为launch_unknown，后续同身份status缺job目录；原未知和symlink拒绝保留。完整26成员私包139137B/b62ac8b9efca5cef08d9f4731d3f79858df4c0333fd6ab2210e5973c730f7979，Library libfile_fde3_f-6c178550621c8191932a812a3d6e97b5_8da960a3c0b48191a74898256d846263。20份完整远端文件逐原SHA核对。详见Hepta_Pocket4_Training_Input_Gap_20261220_ZH.md。

### 2.12 实际执行拒绝已定位到未终结订单证据

纽约18:02一次正常有界只读任务成功，完整OMS为53,092,563字节／47,519条，原文SHA为`1ca0aac88a70ba36cac799b2e6b91805f2a08ab2debc5cf0682a8048a04a2e80`。gzip全量48个原生分块逐字校验，并在root从完整保存原文独立重建检查点后子集。工作进程CPU0.342468475秒，root保存数据复核CPU0.979476995秒；0模型前向、0券商调用、0运行状态写入。

检查点后12条事件，Agent来源过滤后5条：一笔提交／接受的9项提交和14项接受条件全部成立，接受早于发送1ms；唯一后续状态为PreSubmitted，报告成交量与价格0、剩余量等于原提交量，没有成交或有效零成交撤单记录。安装payload二进制SHA与清单匹配，源码提交9682ccade08f936c1ffe48952e3036d06244a684；该数据落在原catch-up函数的accepted且未completed、无zeroFillCancellation分支，与17:45—17:48实际服务日志中的IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID一致。该核对是保存数据与固定源码谓词验证，没有重新执行已安装C++交易运行时。

检查点为11月3日17:11，最后订单状态为同日17:32，OMS最后事件为11月4日00:00；当前失败日志与快照观测日期为12月20日。券商端真实终态仍未知，需要权威证据和正式恢复流程。不能从本地缺记录推出未成交或已撤单；该原因诊断也没有证明全部断流只有一个来源。完整报告与私有原件分别在Library `libfile_fde3_f-40a86b28b840819184969b4800543c40_8da960a3c0b48191a74898256d846263`、`libfile_fde3_f-65d30f3624508191be361bcb35f4fa68_8da960a3c0b48191a74898256d846263`，公开Git子集排除账户与原订单身份。

### 2.13 纽约21:48–21:49：资源门解除，成熟标签与行情仍不足

这次分别完整读取control、evaluation和input三份状态；它们不是原子快照。control时间为21:48:05.210，状态WAITING_FOR_NEW_MATURE_LABELS，114 completed、2 failed、0 running/admitted。资源blockers为空，PSI avg10/60均0，MemAvailable为9,999,392,768 B，超过该控制器8 GiB门；这是当前观察，不能归因于本轮权重研究。manual_hold=false，worker_launch_authority=false。

当前mature_rows和selected_anchors均0，136,821个anchor已过期；源最后报价为2026-11-03 23:59:12.990−05:00，控制器观测年龄约46.909天。input在21:49:02.265显示新采集分段7次SOCKET_CONNECT_FAILED、0QUOTE、last_valid_quote=null、CAPTURE_UNAVAILABLE。84到7是分段重置，不能算数据链恢复。evaluation在21:49:01.462仍无prediction worker或promotion，71个历史REJECTED不是这次候选的新未来结果。

候选ID仍为8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a。本次只刷新状态，没有重新读取整个adapter；最近完整9,988字节adapter核对仍属于V41。三文件完整原件已保存私有包10,591 B／SHA819bd7d054511b7d5cf120bdb2811fe776e7c776081059d61f9f63bc4bbcefed。公开[完整状态摘要](../wsp_research_continuation_20261220_v42_6016/pocket4/PUBLIC_SUMMARY.json)保留每份源的字节身份。

### 2.14 纽约23:38–23:39：资源压力再现，当前段248次连接失败

本版新增三个状态文件的完整独立读取。control时间23:38:53.187、evaluation时间23:39:19.430、input时间23:39:16.465（America/New_York）；不是跨文件原子快照。作业计数仍为114 completed、2 failed、0 running/admitted，candidate ID仍为8fe51f…bf5a。控制状态为HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE，full memory PSI avg10=26.7、avg60=15.26；MemAvailable15,411,826,688字节高于8GiB门，但压力门单独失败。manual_hold=false、worker_launch_authority=false。部分工作负载诊断明确causality=NOT_ESTABLISHED，不能据进程RSS排名归因于某个任务。

当前采集段自23:18左右开始，记录248次SOCKET_CONNECT_FAILED、0报价、last_valid_quote=null，状态CAPTURE_UNAVAILABLE。该计数属于新的segment，不能与21:49的7次直接相减当成恢复率。原NO_FORWARD_TRIAL注册和0 future observations不变；0 prediction workers、promotion=false、71个历史REJECTED closed plans均保留。当前resource hold下training_data_refresh_performed=false，未产生新的源行情扫描结论。

最初16KiB/文件的多文件小读返回INVALID_ARGUMENT；随后每文件一次完整binary读取成功并逐SHA验证。实际control已增至24,785B，超过最初请求的16KiB上限；通用错误本身不能证明上限是唯一原因。三个完整文件SHA分别为d79dfd06e8f2e737e5d1b96d4194e94f71c5850e9df72abfd0921810c2d1e2ac、de6e28f1d5d421bff95d83247066730b8543ac7c9da0d151ea5dff3fb88c2c23、fb93d640f28f804f78b570bfb67512cea8ad6edc10e31d1b5f1c02120dbdaa68。

完整工具响应及三文件保存于Hepta_Pocket4_Readonly_Refresh_20261220_2339.private.zip，30,258B，SHA a02c6bd2e9b1f280fff252f1337b1fbdcd0634f039e884fb8b9d45797326c9b0；Library ID libfile_fde3_f-c4a676823ecc8191888f571798e1540a_8da960a3c0b48191a74898256d846263。本轮没有再次读取adapter原字，候选ID不变不等于新的权重SHA；也没有forward、训练、权重写入、broker查询/订单、服务重启或资源策略修改。

### 2.15 12月21日00:42：原候选未运行，当前段仍无报价

控制、输入、评估分别在00:42:22.836、00:42:25.324、00:42:30.110更新；三个完整文件独立读取，不构成原子快照。

仍为114 completed、2 failed、0 running、0 admitted。候选ID仍为8fe51f…bf5a；本次没有重新读取完整adapter字节，不能用ID相同代替新权重字节核验。控制器仍为HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE，理由HOST_FULL_MEMORY_PSI_PRESSURE。观测full PSI avg10=0、avg60=0.13，可用内存11822080000 B高于8589934592 B门值；实际门仍拒绝，不能仅据可用内存或avg10宣布资格恢复。归因样本partial=true、causality=NOT_ESTABLISHED，没有把其他进程名称认定为压力原因。

当前输入段于00:18:35.111开始，记录275次失败：273次SOCKET_CONNECT_FAILED、2次TimeoutExpired，0条QUOTE；last_valid_quote=null、quote_fresh_now=false、CAPTURE_UNAVAILABLE。该段不同于上一轮23:18段，275不是与旧248同一段的累计差。输入采集进程存在，不等于有有效行情。

评估0个预测worker、promotion=false，仍有71个历史REJECTED计划。training_data_refresh_performed=false、source_scan_performed=false；原NO_FORWARD_TRIAL checked_at仍是历史值，future_observations=0。此次没有启动训练、查询broker、修改资源、模型、服务或交易状态。

完整原字节和工具响应仅存此私有证据包，公开summary单独整理。此更新不改变固定177研究模型的质量结果，也不能为其提供真实未来市场收益。


### 2.16 12月21日05:20：完整新状态与原件保全


三份文件分别生成于纽约时间 2026-12-21 05:19:43.475（control）、05:20:07.990（evaluation）和 05:20:09.026（input）。这是三个独立文件的完整读取，不能当作跨文件原子快照。

控制器为 `WAITING_FOR_NEW_MATURE_LABELS`，114 completed、2 failed、0 running、0 admitted；成熟标签与可用未预留成熟标签均为 0。候选仍为 `8fe51f…bf5a`。本次没有重读完整 adapter，ID 相同不代替新权重逐字核验。

资源 blockers 当前为空，manual hold=false，MemAvailable=13,014,573,056 字节，full memory PSI avg10=0、avg60=0.05。worker launch authority 仍为 false，source check=`NOT_PERFORMED_FOR_STATUS`。资源诊断和日历窗口不能代替新鲜数据与实际入训资格。

collector 进程为 RUNNING，但数据为 `CAPTURE_UNAVAILABLE`。当前 segment `1797848323933075087-4a89e444` 中有 18 次 `SOCKET_CONNECT_FAILED`、0 条 QUOTE。此前 04:45 观察的 323 次失败属于不同 segment；不能相减或据此宣布故障率下降。当前 last_valid_quote 为空。控制文件中的累计 source quote 数也不是这次 segment 的新鲜 quote 数。

evaluation 仍为 71 REJECTED、1,005 observed、3,431 censored、0 active prediction，promotion=false。当前候选保留原 `NO_FORWARD_TRIAL` 与 future_observations=0；这是缺少未来试验，不是已观测的未来收益失败。autotrade=false，订单为 0。

历史 completed 作业数不表示 adapter 连续更新 114 次。原 PRICE episode 为 32 行、4 epochs、64 steps；独立 ACT 的 40 行、20 pairs、最多 80 steps 不能并入 PRICE 或 encoder 训练计数。本轮没有 forward、训练、权重写入、服务变更或交易操作。

完整 6 成员私有包为 13,344 字节，SHA-256 `8c1ad010c24f35a8b7e659decd35ffaff773b7dee9ccf4711cfc5c6658b45136`，Library `libfile_fde3_f-c8e79b2f29b881918a476f2df8a9f4cc_8da960a3c0b48191a74898256d846263` v0。公开 `pocket4/PUBLIC_SUMMARY.json` 保存全部三文件的字节数、SHA 与版本。

先前 04:45 的未归档本地文件随执行环境替换而未恢复；本报告使用这次重新完整读取的原件，不把新观察冒充旧文件恢复。已归档 checkpoint、训练诊断和实际研究结果均按原 SHA 恢复。

## 三、截至 12 月 20 日已核对的主要公开成果

这些是作者报告，不能与本轮实际复现混写。

| 来源 | 与本任务相关的发现 | 方法上的要求 |
|---|---|---|
| [Sparks of WSP](https://rikiyat.github.io/blog/weight-space-programming/)，11-02 | 展示 GPT 阅读小网络、构造策略、局部修复语言模型 | 行为证据与权重阅读结合，不假定矩阵语义唯一 |
| [WeightCode](https://arxiv.org/abs/2611.25476)，v2 11-26 | 可重建的参数程序及公开任务 | 逐字重建，部件和随机方向消融 |
| [WeightBench](https://arxiv.org/abs/2611.18553)，11-13 | 42 个任务覆盖读取、修复、构造、不可行判断与压缩；局部成功未延伸到全部语言模型修复 | 把证明不可行与优化器未找到解分开，跨模型总分只比较共同任务 |
| [From Diagnosis to Repair](https://arxiv.org/abs/2612.14947)，12-09 | 缺陷定位和编辑行选择关键；受限简单算法有竞争力 | 加入相同参数范围的数值基线 |
| [FWSP](https://arxiv.org/html/2611.34612v4)，v4 12-07 | 将代理规划与解析编译分开，讨论固定表示的线性输出空间界 | logit拟合残差不等于动作不可行；公开practice比较和有限保留指标不能扩大为独立普适保证 |
| [Sim-to-real policy repair](https://arxiv.org/abs/2612.17806)，12-11 | 研究固定 rollout 预算下直接策略修复 | 同时计算反馈与求解成本 |
| [WSP Needs a Standard Library](https://arxiv.org/abs/2612.22773)，12-14 | 静态代数和修改验证原语，222 次运行、20 任务 | Runtime 提供有明确合同的工具 |
| [Can WSP Replace GRPO?](https://arxiv.org/abs/2612.25872)，12-16 | 5 模型×4任务；原答案可解析子集中 WSP 改善 1/20、GRPO 12/20；约束解码可匹配格式收益 | 区分格式恢复与内容提升，纳入不改权重的对照 |
| [Post-Cutoff Tabular Data](https://arxiv.org/abs/2612.26234)，12-16 | 语义字段有作用，同时保留简单基线和多重检验限制 | 不把语义直觉替代统计比较 |
| [Weight-Space Response Oracles](https://arxiv.org/abs/2612.26840)，12-16 | 等价参数表示与 ReLU 有限问题的语义验证 | 以函数行为为锚，避免依赖矩阵排列 |
| [Tool Use and Reasoning](https://arxiv.org/abs/2612.27474)，12-16 | 14 个 30B–550B 开放权重模型；没有模型在全部任务上稳定成功，工具和推理能力影响明显 | 分别比较代理诊断、数值工具和最终参数行为，不将工具收益全算成直接读懂权重 |
| [Beyond Training in HAR](https://arxiv.org/abs/2612.29121)，12-17 | 四个传感数据集、固定 CNN、三种 Claude；从零写权重可获得有效分类，但全部落后于使用 10% 数据的监督训练 | 将局部修复与从零构造分开，计算代理上下文与反馈成本 |
| [OpenWSP 独立复现](https://github.com/openwsp/openwsp)，12-18 读取 | 保存 GPT 实际编辑会话、完整尝试、冻结补丁回放与独立最终评估 | 复用作者补丁成功与代理重新发现有效补丁必须分别记录 |
| [WISP](https://arxiv.org/html/2612.29333v1)，12-17 | 跨回合直接构造小型控制器，也报告未见条件下的泛化问题 | 诊断、控制器执行和独立评估分别记账 |
| [Theta](https://arxiv.org/html/2612.25075v1)，12-15 | 权重潜空间的任务优化仍使用梯度；步数优势不等于墙钟优势 | 将编辑器成本与目标模型成本同时计入 |

GRPO 比较仅代表其单一编辑代理、50 次 forward 预算和固定训练方案，不能推出所有 WSP 永远不如训练；但足以要求完整成本核算。代理推理、激活读取、约束构建、求解、验证及失败尝试都需计入。

12 月 18 日补读 Tool Use and Reasoning 原文：作者明确将重复 prompt/网络的多次回答视为相关观测；注意力工具本身可提供有区分力的激活统计，不能由使用工具后的正确答案反推模型单凭原始权重已恢复完整电路。其 Go 对手另行训练，且未复现原始 Qwen 数学编辑任务；代码标注需向作者索取。本轮没有重跑这套 14 模型 benchmark。对 Hepta 的直接启示是把“代理提出缺陷”“确定性工具验证缺陷”“实际参数干预改变行为”分成可核查的三层。

12 月 17 日的 HAR 论文采用 15 轮逐步反馈，Phase II 同时增加少量样本与迭代，无法把该阶段收益完全归给样本。作者明确训练 epoch 与编辑轮次、可见信息并非直接匹配。其能耗数字来自假定的每 token 能耗，未测量远端推理机，本文不把它作为实测成本；更不能把三个 Claude 的结论直接当作 GPT 的上限。它仍表明，避免目标反向传播后，代理推理与反复验证可能成为主要成本。该结果及此前无工具权重阅读的标签置换研究均未由本轮重跑。

若 REA 指公开 [morluto/rea](https://github.com/morluto/rea)，其直接对象是软件反向分析。可借鉴证据驱动的分析组织，神经权重的语义和收益准入仍须单独实现。

两项新增结果的一手核查、tanh 隐藏层带符号置换的不唯一性、无 alias 仍不可分的三点例子，以及参数预算下的精确分离见证，见 [新增文献与电路可辨识性](WSP_DEC18_NEW_METHODS_AND_CIRCUIT_IDENTIFIABILITY_ZH.md)。这些代数推导与文献阅读未增加新的模型实验；两项新系统均未在本任务中复现。

12 月 18 日再次检索后补入 WeightBench 与 OpenWSP 一手材料。WeightBench 的 GPT 只覆盖 38 项，不能把它的 macro 分数直接与另一模型 42 项的 macro 混比。OpenWSP 的真实 GPT 编辑记录与作者已发布补丁的校准回放也不是同一实验；其 README 的最终评估汇总与分任务状态须按原件区分。本文没有重新运行这些 benchmark，也不把仓库阅读称为模型复现。

本轮还把 Theta 官方代码固定到 e389fc60f3961e72bec04a58a647c07d8971f879，完整审读训练、重建精修和权重分块路径。其任务优化仍通过 decoder 对潜变量反向传播，训练示例反复用测试集选择停步；第 1,500 步后前向仍保留 shell 归一化。具体源码身份、复现约束与 Hepta 接入范围见 [THETA_PINNED_CODE_AUDIT_20261218_ZH.md](THETA_PINNED_CODE_AUDIT_20261218_ZH.md)。该早期步骤仅做代码审计；后续实际官方模型三臂结果见3.1。

### 3.1 Theta 官方200M模型三臂：实际质量与成本

在Ai395任务专属环境安装37个已逐wheel哈希的依赖，共42,844,166字节；既有ROCm Torch／torchvision／NumPy未替换。首次准备作业exit1：我方资格函数错误要求LAPE也为F32，实际发布资产是F16、[1589944,512]。该失败在模型构造、forward、optimizer和CIFAR解包之前，原结果保留。单独v2只修复LAPE的严格F16／2字节前提，未重装或重下载，30份原文件前后哈希相同，首次CIFAR解包及152层LAPE覆盖检查通过。v2 CPU5.179993061秒、wall7.678718717秒，仍为0模型／forward／optimizer。

本次固定三臂复现完成，原唯一 v2 作业退出 0。CIFAR-10 test 的 10,000 个样本逐臂完整评估：原 checkpoint 准确率 **85.12%**，Theta encode-decode 重构 **39.64%**，每个 window 固定 10 步 latent Adam 后 **58.75%**。后者较无 refinement 的重构恢复 **19.11 个百分点**，仍较原模型低 **26.37 个百分点**。这项结果支持“latent refinement 能部分修复重构损伤”，不支持“直接提升了原模型”。

#### 固定对象与方法

目标是官方 `weightspacelabs/eval-zoo-vit-cifar10` 的 `models/model_00/epoch_100.safetensors`，immutable revision `cc12797b45db949bf014172a9a03635cf0d510d1`，85,383,224 字节，SHA256 `ec22ecafd8dee634fb8b42709081c55486784f1cbf4f6fba87ce4ea4f712e139`。模型为 timm `vit_small_patch16_224`，img_size=32、patch_size=4、num_classes=10，共 21,342,346 个参数。

Theta 官方源码固定到 `e389fc60f3961e72bec04a58a647c07d8971f879`；16 个使用到的源文件由冻结协议逐文件 SHA 绑定，未修改算法源码。Theta-200M 权重 revision 为 `f7e7f518f777035b8cb0dedf835603145c3caedf`，实际参数数 216,199,808。官方模型、LAPE、LAPE index、目标权重与 CIFAR 原资产的身份及下载回执保留。LAPE 存储为原 F16，官方 conditioning 路径显式转换到模型 F32。

原 notebook 的 encode/decode batch 8 在本资源封套中预先改为 1；目标任务 batch 固定 256。v2 唯一修正是 DataLoader workers 2→0，并只在 workers>0 时设置 multiprocessing_context，其余三臂、样本顺序、lr=0.05、每 window 10 步、F32、AMP=false、TF32=false 和预算不变。50 个 window 各自创建一个只含 latent 的 Adam，保留官方 CPU decoded-token 可微损失路径，只采用第 10 步端点，不按测试准确率选择中间结果。

**Refinement 包含反向传播。** Theta 参数冻结且 `.grad` 全为 None，latent 发生 500 次真实 backward 和 500 次 Adam step。这不是“无梯度 refinement”，也不是直接在目标 ViT 上进行传统训练。本单项未新增传统训练对照；全研究的 Hepta 同起点直接编辑/真实训练比较是另一独立实验。

#### 实测质量与权重误差

| 固定端点 | 正确数/10,000 | Top-1 | 相对原权重的平方 L2 误差比 |
| --- | ---: | ---: | ---: |
| 原 checkpoint | 8,512 | 85.12% | 0（定义上的参照） |
| encode-decode | 3,964 | 39.64% | 0.2241663872178164 |
| latent Adam step 10 | 5,875 | 58.75% | 0.2207272880512155 |

两重构端点的全参数平方误差分别为 6411.34748532347 与 6312.986352473788，参照平方范数为 28600.842280130684。最大绝对词误差分别为 0.14199216570705175 与 0.4036902189254761。均为已执行的 CPU F64 reduction 描述量，不是精确有理数证明。全模型相对 L2、最大坐标误差、分类准确率与训练时逐 window 的 masked-token objective 是不同指标，不应相互替代。

三臂保留每例 logits、labels、predictions 和 indices。三份 indices SHA、labels SHA 相同；每臂 40 批、10,000 例。原始 per-example 文件尚待完整归档取回时，本报告的数值来源是已完整取回且核 SHA 的实际 RESULT 与三个 EVALUATION 原件，没有声称已经独立重算逐例统计。

#### 实测执行与成本

| 操作 | Started | Returned |
| --- | ---: | ---: |
| Theta encoder forward | 50 | 50 |
| Theta decoder forward | 600 | 600 |
| latent backward | 500 | 500 |
| latent Adam step | 500 | 500 |
| 目标任务 forward/batch | 120 | 120 |

50 个 latent optimizer、30,000 个目标样本均由实际计数确认。原目标和 Theta 的内存权重 SHA 前后相同，所有 16 项原输入文件全 SHA 前后相同。两输出 checkpoint 各 85,383,224 字节；baseline SHA `592743d424f263c1ea2c62df222e6ac2efd027dd9e4fffcdb9929e2504a44e3c`，step-10 SHA `f2971f14be0c7ca1e745874ec06a6a06a38b377a1da84a0db9ef7e19b2b8e421`。

本次 worker wall 469.4640788603574 秒，外层 wall 471.7599655147642 秒；主进程 CPU 901.749371853 秒。编码 13.3844 秒、首次解码 13.0932 秒、latent refinement 384.7893 秒、最终解码 13.3681 秒；三次任务评估分别为 10.3761、7.5834、6.9431 秒。这些阶段值不是完整端到端成本，因为还存在加载、保存、哈希与其他工作。

GPU allocator 峰值 allocated 2,454,178,304 字节、reserved 2,589,982,720 字节；报告时 cgroup memory.peak 为 6,316,429,312 字节。平台是 AMD Radeon 8060S Graphics / ROCm，torch 2.13.0+rocm10.0.0、Python 3.14.4。UMA 报告的 100 GiB 地址预算不是实际空闲内存。没有实测能耗，没有启用 deterministic algorithms，不宣称跨平台逐 bit 可复现。

累计历史仍保留：第一次准备已下载 5 项共 2,866,414,393 字节并安装依赖，然后因 qualifier 错将官方 LAPE 要求为 F32 而在模型前拒绝；独立 F16 qualification v2 通过。科学 v1 因 DataLoader 的 SemLock quota 在首个 forward 前失败，已经发生一次目标构造/拷贝/GPU transfer，主 CPU 9.073440285 秒、外层 wall 13.974898240 秒，所有 forward/backward/Adam 为 0。不得把这些成本从整个复现中删去，也不能把不同范围的主进程/cgroup CPU 互相相加。

#### 证据与适用范围

实际 `RESULT.json` 为 7,353 字节，SHA256 `0adeaa00a955bc197a054014705199dc7f92db30c4b152070124bac1e74b8978`；协议 SHA `6a5b5502ec47a4703da41d559fe33761d9a64a12111d44aafaa25a26365bb8a1`。v2 原 session 为 `dpty-caf25dd1214cb3a2c8dec3948fe99d16bca79af8152a0416071c6acae03dde69`，退出 0、输出完整、自动重试 0。此前多次 SSH/MCP 读回失败被保留，并未据其重启科学任务。

这是一个官方小型 ViT checkpoint、一个固定 seed 与该资源/版本封套的实际复现，不是论文全部模型/实验的复现，也不能外推到 Laya、ModernBERT 或 Hepta NDU 质量。它说明学习到的权重 latent 能进行重构与梯度修复；是否优于原模型必须由原端点对照决定，不能仅由重构误差下降或相对重构 baseline 的恢复收益判断。

Root已完整读取实际RESULT，核对三个EVALUATION与RESULT一致，并逐SHA检查18个公开文本文件。入口为qualification/wsp_theta200m_official_three_arm_20261218_6016/actual_results_v2。原初始失败包继续保留，完整逐例和两真实端点的独立归档正在回收。

### 3.2 Theta 原保存输出的逐例配对审计

一次独立只读程序解析原三臂300,000个F32 logits和同一10,000个标签，重新计算30,000个argmax及三臂联合正确模式，没有调用Theta、ViT、梯度、优化器或新测试数据。实际CPU0.631秒、wall0.631秒；全部原始输入身份和执行回执保留。

| 配对（前臂→后臂） | 两者均正确 | 原正确变错 | 原错变正确 | 两者均错误 | 净增加正确数 |
|---|---:|---:|---:|---:|---:|
| encode-decode→latent10 | 3,325 | 639 | 2,550 | 3,486 | +1,911 |
| 原ViT→encode-decode | 3,596 | 4,916 | 368 | 1,120 | −4,548 |
| 原ViT→latent10 | 5,505 | 3,007 | 370 | 1,118 | −2,637 |

latent10恢复了原模型正确、decode损坏的4,916例中的2,393例，同时也损失了decode已经正确的639例。类别8的正确数为914→114→7（每类1,000例），说明总均值恢复掩盖了严重类别退化。原三臂均无最高分平局。相对平方L2参数误差下降不能证明功能保留，latent10的500次backward也不能标为无需梯度。

完整配对报告和可复算来源见 `qualification/wsp_theta200m_paired_saved_output_20261220_6016`。这是原test结果的进一步分析，已经暴露的测试样本不能用于修补后再声称独立评估。原158,747,076字节两个参数端点的完整归档仍在传输核验，尚不因拥有其原manifest或部分片段就宣称已经本地回收；原三臂科学执行与本次配对审计均已有完整结果。

### 3.3 最新一手论文对方法选择的约束

12月20日再次检索并核对了一手全文。`Weight-Space In-Context Reinforcement Learning`（arXiv:2612.24990v1，12月15日）用预训练经验编码器生成策略权重，测试时可以不更新梯度，但生成器本身使用监督目标训练。论文报告的似然排序与闭环回报不一致，以及快速belief变化时步内记忆的重要性，支持将Hepta的NDU行为验证和动态状态回滚作为独立环节。文中Theta回归及raw-weight DAgger负结果是作者实验，未冒充本地复现。

`Weight-Space Programming of Reusable Neural Representations for Human Activity Recognition`（arXiv:2612.28354v1，12月17日）区分不依赖传感器预训练的编码器构造与后续probe/fine-tune训练。其验证标签预算收紧后，报告的相对优势及区间也改变。因此直接编辑与训练对照必须统一验证数据、选择次数和下游训练预算。此次未取得可固定的官方可执行HAR复现仓库，不声称已经复现该论文。

对上述论文、Theta、WISP和Tool Use/Reasoning相关论文，当前检索没有核实到12月18–20日的新版本；这不是对所有WSP论文的穷尽证明。全文、作者代码和版本记录见 `qualification/wsp_primary_literature_update_20261220_6016/Hepta_WSP_Primary_Literature_Update_20261220_ZH.md`。主链接：[WS-ICRL](https://arxiv.org/html/2612.24990v1)、[HAR](https://arxiv.org/html/2612.28354v1)、[Theta](https://arxiv.org/html/2612.25075v1)、[WISP](https://arxiv.org/html/2612.29333v1)。

### 3.4 MSP最新一手源码的复现与迁移边界

已读Model-Space Programming原文及作者仓库提交9ed2aebf8a03c66efb418c1c19b5c4c096947ce6，424项完整树、12份原文件41830B逐Git blob和SHA核对。官方STATUS列出缺少的实验模块、数据与agent会话；重算CSV、community小样例和完整23任务模型重建不是同一复现范围。本次没有执行MSP模型实验，WISP作者页本次仍为代码待发布。

官方nullspace方法在C·D=0下拟合A·D≈B；C列满秩时仅有D=0。旧50行H49秩49，只限制保留该旧完整读出值的WAIT增量，不能推广为所有表示或动作保留约束不可修。实际cast后的模型仍须重新验收。完整方法审计见MSP_Source_Contract_And_Hepta_Transfer_20261220_ZH.md，16成员一手源码包40794B/285004a8f6ce3d883df2839e86cd69b3dec12c634f12263f60a0d94c8f78f3b4，Library libfile_fde3_f-342b28fe24788191a5d942704e0e410a_8da960a3c0b48191a74898256d846263。原文：https://arxiv.org/html/2612.20369v1 ；代码：https://github.com/dengzhe-hou/Model-Space-Programming 。

### 3.5 本版最新来源再核对

本次直接复核作者的[Weight-Space Programming说明](https://rikiyat.github.io/blog/weight-space-programming/)、[Tool Use and Reasoning with Weight-Space Programming](https://arxiv.org/abs/2612.27474)和[WISP项目页](https://um-arm-lab.github.io/wisp/)。前者关于GPT理解电路、修复循环和少量权重修改的数字是作者的模型与评测结果；不能移植成Hepta已经取得的准确率。Tool Use论文页面当前为12月16日v1，研究工具与推理预算对多种模型执行权重空间任务的影响；本次没有找到可据此免除本地数值语义、数据与价值验证的结论。WISP项目页仍显示代码待发布，现有论文实验与官方可运行复现应分开记录。这是指定一手来源的再核对，不声称穷尽此后所有新论文。

### 3.6 12月21日一手来源与可复现性补核

新增核对 Nicole Koenigstein 的作者实验说明、Alan Turing Institute 的独立复现札记、WISP官方项目和 Lixin Xu 自建 MuJoCo 实验。作者的模型、环境、输入布局、反馈与选择预算分别记录；本次没有把这些数字并入 Hepta 实测。Nicole文章链接的仓库返回size0，WISP官方页仍为Code Coming soon；自建MuJoCo的JSON可读但ZIP未由当前网页工具取得，不能从工具不可达断言作者文件不存在。

对本项目的直接含义是：能力访问／执行修复与新增表示能力要分别诊断；结构编辑、执行控制和训练需有明确的共同输入与评价条件；权重空间搜索的全部反馈、失败与选择成本要计入。完整来源和范围见[一手来源补充](../wsp_research_continuation_20261221_v46_6016/research/Hepta_WSP_Primary_Source_Refresh_20261221_ZH.md)。

## 四、本轮 WeightCode 官方复现与九臂消融

固定官方代码 Git SHA `297c24db4b63c09a78d3552ac5f90865eaf95c9a`，模型库 Boom5426/WeightCode 修订 `4c27541829737b8a4c438634d12792043409706d`。原样执行 uv sync --locked 与 uv run weightcode reproduce scan 成功。

重建 checkpoint canonical SHA256 为 `6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0`，与官方一致。网络 803,975 参数，改动 257 个，约 0.032%。这是重建官方已有程序；历史编辑代理为 Claude Opus 5.5，没有冒充新 GPT 会话自主发现。

| 固定实验臂 | 新任务正确/2,568 | 原任务正确/1,000 |
|---|---:|---:|
| 原模型 | 0 | 996 |
| 完整编辑 | 2,563 | 996 |
| 只改输入 embedding | 0 | 996 |
| 只改输出 weight+bias | 683 | 996 |
| 输入＋输出 weight，无 bias | 0 | 996 |
| 完整修改取反 | 0 | 996 |
| 同支持集、逐张量同范数随机 seed 0 | 0 | 996 |
| 同支持集、逐张量同范数随机 seed 1 | 9 | 996 |
| 同支持集、逐张量同范数随机 seed 2 | 634 | 971 |

完整编辑新任务 99.8053%，原任务没有新增损失。随机 seed 2 有局部收益但损失 25 个原任务样本。程序关联 jump 与 walk/look/run 的输入、输出表示，并调整输出 bias；去 bias 后收益消失。五个剩余失败命令完整保留，未据此追改。

编辑程序 220.6127 秒，10 次静态 forward、15,195 序列；九臂评估 265.803 秒，72 次 forward、32,112 序列。没有目标梯度训练，不等于无样本或无 forward。

### 4.1 最新标准库的真实 checkpoint 接入

另外直接执行 12 月 14 日标准库论文原仓 [Exorust/wsp-toolkit@ca2afba7](https://github.com/Exorust/wsp-toolkit/tree/ca2afba7a241038b22952af3921e6131fb4e285f) 的 inspect/check-patch 两条 CLI。实际 BP4 与拒绝 Q147 的 NPZ 转换逐词相等，F32 delta 加回后也逐词重建原候选。原工具识别 98 非零修改、比例 2.26642%、W2 delta 数值秩 2。工作流程 5.036 秒、监督 6.219 秒，0 新候选、solver、forward、backward 或价值计算；这只是原工具的实际接口复核，不是论文 222 次代理运行的复现。

固定本次诊断预算 1%/rank1 后，两个 budget 字段都为 false，但原工具的 ok 仍为 true。源码显示 ok 仅表示 finite/shape/非零；Hepta 接入时应独立检查声明的预算、实际行为与 NDU。不能把单一诊断字段当作采用门。该诊断预算没有更改原 Q147 实验协议，原四根退化拒绝仍保持。详见 qualification/wsp_toolkit_checkpoint_preflight_20261218_601614。

## 五、七个模块的真实修复边界

补充主分支回读：纽约 10:54 左右读取的 main 为 430f7da79585611adc14e192c1c349aa822f37ee。hepta-neuron 和 hepta-ndu 两个完整 crate 的目录项及递归 Git 对象均与本轮研究版本相同，包括源码、fixtures、测试和文档；没有将这项两模块核对写成整个仓库或设备部署已同步。原对象表在 [LATEST_MAIN_NEURON_NDU_TREE_READBACK_20261218.json](LATEST_MAIN_NEURON_NDU_TREE_READBACK_20261218.json)。

| 模块 | 已定位的证据 | 权重编辑的边界 |
|---|---|---|
| 状态表示 | Fit53 85→48 body，加偏置得 H49；已有 charge 因果编辑 | 相同 hidden+mask 强制相同 head 动作；末层不能补入缺失信息 |
| First-Passage | HCSN 离散通量、active/escape 检查；本轮没有定位到该算子错误 | 若定位到流或边界错误，应修改 operator 或 body；读出无法改变首达过程 |
| Reset | age/FIFO、释放质量、新边界存入属于 law_step | reset 语义更改后需重新生成 hidden |
| Call/Put | Fit53 实际使用 p=1/(1+exp(−clip(z,−700,700)))，终止分数为 1−2p 与 2p−1；HCSN 为 Call/Risk | tanh 只给出实数内部等价，不能替代 FP64 实现；两个终止分数不可独立任意改，STOP 无法以同时严格正余量超过二者 |
| Belief | 49 个读出参数控制 logit 与终止决策；已推导固定 Q 下的 logit 区间与 B49 线性约束 | 仅改 B 无法修复本次 READ→WAIT：两者固定 Q 的次序不变；真实 sigmoid 舍入仍需验证 |
| Continuation Q | iid_45/state23 的 READ→WAIT 已由两个固定 Q147 端点实现；1,387 个保护状态及全部 161 根质量通过 | 已曝光设计根的结论不覆盖任意初态或新世界；直接法原规划失败保留 |
| NDU | 设计集通过不保证新世界；固定数据下纯 ACT 末层编辑不影响 PRICE 数值 utility | 重新计算候选实际策略价值，保留负结果和目标合同 |

HCSNQ001 的 166 参数中，前 76 个影响动态 body，后 90 个是 8→10 带 bias 读出；只改后 90 个无法修复动态输入、流或边界。AGE=8、RESET=0.2、FIFO 移位等固定 reset 规则属于代码语义，不能假定修改前 76 个权重就能改变它们。PRICE 置信特征仍有到 ACT 的前向依赖，上表的不变性只针对反向的 ACT→PRICE utility 方向。

### 真实首次分歧和单步反事实

本轮分析保存的 161 个设计世界、71,433 状态：142,866 次保存 argmax、285,732 次 Bellman 等式代入、2,384 次共同前缀概率传播，工作进程约 16.55 秒，无新 Actor、训练或世界。

BP4 对 A3 在两套 law 均为 10 根改善、150 相同、1 退化。唯一退化发生在 iid_45/state23/tick3：A3=WAIT，BP4=READ；到达该首次分歧的共同前缀质量精确为 1。

| law | BP4−A3 根差 | 固定 BP4 后缀，仅该状态改 WAIT 的根增益 |
|---|---:|---:|
| independent | −0.46264992867598836 | +0.46264992867598836 |
| learned | −0.4753715675506399 | +0.4753715675506399 |

单步诊断 8 个备份、824 次 Bellman 代入、412 次保存 argmax，约 0.078 秒。两动作各自的 A3/BP4 后缀价值差都精确为零。已定位策略层因果修复目标，共享权重能否实现仍要另证。

### 5.1 当前main数值子树再核对

先前已读main 9b849ab60cb26677831b3fcac409317093e9585e之后，最新读取dd25ea192c1be82044066706d38d894f74865ee6前进4个提交。完整Git比较仅有hepta-intelligence的4个prompt源码／测试文件变化；hepta-neuron、hepta-ndu、hepta-bellman-operator、hepta-objective、hepta-plasticity、hepta-runtime和hepta-infer-worker-host七个完整子树与已审版本身份相同。因此该部分源码分析没有被这些新增提交改变；设备部署、外部模型及测试执行不由树身份推出。原API与对账保全，报告Library libfile_fde3_f-00add68264088191a14fb5419fb18c03_8da960a3c0b48191a74898256d846263。

### 5.2 最新main的Cell定义版本与采用位置

本次读取main为dd25ea192c1be82044066706d38d894f74865ee6。NDU子树和原Neuron数值算子对象保持；新增集中于Cell population与分阶段调用／恢复。完整阅读lib.rs、metrics.rs前后版本及cell_population.rs、cell_population_staged.rs，未将列出的新CLI和测试称为已全部读或已运行。

完整定义表和版本向量固定于一次run。WSP晋升应产生新工件，由host在新run采用；既有run及恢复继续绑定原版本。pending只读恢复不能虚构成功或零成本执行。此生产适配器尚未完成。详细来源及固定表示能力上限、Bellman占用量证明、条件式价值下界见Hepta_Model_Space_Boundary_And_Cell_Adoption_20261220_ZH.md及独立数学复核。

### 5.3 HCSN保存轨迹、交叉读出和状态律逆映射

新增完整读取两份真实HCSNQ001导出、同一输入的各80步golden及独立流式shadow读出的48行。332个参数词、160步／1280个cell和8848个相邻FIFO槽全部覆盖。两模型166词全部不同是12月17日已知结果，本次再次核对不计作新发现。两条保存轨迹最大质量误差均为2.3314683517128287e-15，boundary保存更新残差为0。FIFO出现124／105个不同字，均在destination slot0，最多3／2 ULP、最大绝对差6.9389e-18，低于原golden的2e-11容差；没有据此认定Reset实现错误。

固定保存特征，仅新增两个交叉头：raw特征用raw／anchored头的argmax为5／1；anchored特征用两头均为5。10个输出的对称精确实数分解全部残差0，例如输出1的头贡献+13.81703与特征贡献−14.48599大幅抵消。该条轨迹没有绑定类别标签，交叉格是保存特征上的顺序F64读出，不能计作准确率、完整原生前向或NDU改善。

另一8参数流式读出完整重建96个F64预测和96个实数预测。原48行MSE从0.02664195492682315升至0.043619512098774745，25行改善、23行退化。这些行已曝光，本次没有新holdout或ridge训练。沿保存更新方向，实数MSE为0.02664195492682315−0.0057051537908837735α+0.022682710962835365α²，但48行逐行不劣约束与0≤α≤1的交集上界为0；平均损失下降和逐行保留是不同目标。未据曝光行选择α或生成新模型。

从PR7149原head恢复的backend、batched_flow、flow_semantics三份源码，完整SHA与原contract相符。消费者显式区分LegacyStepInitialActiveRisk和PhysicalIntervalFirstEvent，不能把这种受类型保护的区别写成混用bug。legacy排除初始refractory；physical包含并扣除已初始命中群体以防双计。expected event count含重复事件，固定策略Continuation可为负；这些量不等价于Fit53的双终端最优停止分数。Erlang phases与QVI八槽FIFO具有不同等待律，读出修改不能转换状态过程。

进一步从当前QVI实数骨架证明boundary更新为凸组合，速度绝对值≤3/5，网格通量与边界stay均非负，B3四索引落在3..14。固定完整状态及初始8参数后，52个线性drive坐标与16个正gain形成68维有效编辑域；下一boundary区间可用sigmoid逆映射为drive线性区间。正gain的线性坐标与存储softplus raw参数必须区分，多步修改仍需物理自洽目标轨迹或重建候选后缀。上述正性和逆映射已独立数学审阅，尚未转成新动态候选或FP64全域保证。

两次实际CPU分别0.074232834与0.019058133秒，新增body／训练／标签／checkpoint均为0。报告与完整40成员原件包见Hepta_HCSN_State_Law_And_Weight_Programming_20261220_ZH.md及Hepta_HCSN_State_Law_And_Saved_Weight_Evidence_20261220.private.zip；后者1332325B、SHA9d99d969f8b24b65dad406d8de2819645637d0d59e53a12260ba3027994b68da，Library libfile_fde3_f-d518179b4ff48191a5c6a14743b11356_8da960a3c0b48191a74898256d846263。

### 5.4 HCSN单坐标阻塞与联合8字直接编辑

新增固定48行读出的解析消融。逐行平方误差不增等价于(x_ij*d)(2*r_i+x_ij*d)≤0；对每个坐标取48个完整实数区间的交集，event/content_0/content_1/risk/margin/occupation/call/bias全部得到{0}。实际384区间和384存储端点检查，CPU0.020530009秒，无优化库或模型前向。

一次正乘子LP尝试未找到Bᵀλ=0、λ严格正的联合排除见证，status2完整保留，未当作不可能性证明。随后预先冻结一次9变量max-margin方向LP；8个返回F64方向字经精确有理检查，全部48行r_i(x_i·d)<0。闭式alpha=min(1,min_i[-r_i/(x_i·d)])实际为1，唯一binary64候选修改全部8字，原flow全字段保持。实际存储端点在48项精确实数检查及48次顺序F64读出中均严格改善，0退化、0body重算、0backward。

MSE从0.02664195492682315降至0.026641942143114574，减1.278370857453867e-8；顺序F64平均差为-1.2783708574414794e-8。主要方向event+1/risk−0.9999711919227182取得很小输出变化，尚未证明病态或算子错误。联合实验CPU0.644821888秒，完整进程CPU快照0.689191181秒。48行全部已曝光并用于方向构造，旧ridge只用原1训练episode，不能将两者表格解释为同数据的泛化比较。这个小幅局部修复不满足生产NDU收益目标。 同一已保存方向的完整实数路径另经精确归约：无损步长上限约456929.401，解析MSE降幅约15.45%，对应L∞参数改动约45.7万；该点没有写入或验证为存储模型，原预算1的实际实验保持。此为固定方向代价分析，非全权重最优。

独立静审确认比较基线是contract.base.readout，新方向不是在旧ridge头上继续更新。顺序F64分支为48次Python头计算，与原rows保存baseline比较；本轮无baseline、Rust或HIA新重放。前轮baseline与保存列最大差8.326672684688674e-17；独立保存字节核验确认候选8字等于所检查参数。完整报告Hepta_HCSN_Joint_Readout_Direct_Edit_20261220_ZH.md、三次源／协议／实际结果及唯一1084B候选随V38保全；候选SHA22d98570fb560ec098a56a1f21679b9e913aeeb4e6a375f3fc5e2bcce8b64f56，原单坐标与正乘子失败不删除。

### 5.5 HCSN表示的精确条件数与两参数阻塞

原48行7特征加bias1构成X。对任意非零d，令q=||Xd||²/48，偏置列给σ_max²≥48，Rayleigh商给σ_min²≤48q/||d||²，故κ₂²≥||d||²/q；秩亏时κ₂为无穷。保存联合方向给下界15563581；新取event+1、risk−1方向，精确q=9.829483648819762e−17，由整数平方夹逼得到更强下界142642731。

两列全部48差值严格正，最大4.5499549256727834e−8；正相关系数平方约0.9999999999991909。分别去均值并归一到单位L2后，二列Gram为[[1,ρ],[ρ,1]]，条件数仍至少2223371。这不仅由原特征尺度造成，结论仍只覆盖这些已曝光状态，不涉及新SVD或模型重算。

原残差有22行正、26行负。由于event−risk每行均正，纯Δw_event=t、Δw_risk=−t在任何非零t下都会增加某类残差的平方误差，因此完整逐行无损域也是{0}。它与八单坐标阻塞、八维联合微小改善共同形成结构消融。

原event是含边界跳变的预期事件计数，legacy risk只计初始active群体首次命中，二者语义继续分开。实数坐标u=risk、v=event−risk对应a=w_event+w_risk、b=w_event；原修改代价应变为Δa²−2ΔaΔb+2Δb²，不能通过换坐标放宽预算。本轮没有保存这一重参数化模型或建立新浮点等价性。

几何分析CPU0.007724332秒，完整进程快照0.052545195秒；新48差值、48差平方、144相关性乘积和8方向平方均计数，0模型／LP／SVD／候选。完整17成员包47416B／SHAdef2bf2163c1819e8a847b83cfe3f01246c10b0f0b8703df2a09cfd5bdf7e6ad，Library libfile_fde3_f-1986996e74b08191b10e3231f6474fef_8da960a3c0b48191a74898256d846263；报告Library libfile_fde3_f-2deaf091ed948191831c1a7eff04f02c_8da960a3c0b48191a74898256d846263。

### 5.6 HCSN完整两参数域、全八维收益上界与单ULP存储修复

在同一48行已曝光特征上，新增精确比值分析把event/risk的局部阻塞扩大到完整实数二维平面。令`t=Δw_event`、`c=Δw_event+Δw_risk`和`δ_i=(event_i−risk_i)/risk_i`。全部risk严格正，22个正残差行要求`c+δ_i t≤0`，26个负残差行要求相反不等式。t>0的必要区间为`[−min_N δ,−max_P δ]`；t<0为`[−min_P δ,−max_N δ]`。原行18/44及20/2分别给出严格反向的区间，因此t≠0均不可能；t=0时混合残差符号又强制c=0。任意event/risk两参数编辑的完整逐点无损域只有零，仍不排除八维协同方向。

进一步，固定全八个读出坐标和原L∞半径1，全部48行逐点误差不增时，MSE改善上界仅为**3.8708433526691255e−8**，约为原MSE的**0.0001452913%**。推导令`S_i=sign(r_i)X_i`、`c=−2Xᵀr/48`，则对任意λ≥0：

\[
M(w)-M(w+d)=c^Td-\|Xd\|^2/48
\le \rho\|c-S^T\lambda\|_1.
\]

唯一一次LP只提议乘子。完整F64乘子提升为精确有理数后，384个目标项、384个对偶残差项全部实际计算，小残差没有按LP容差抹除；因此上界不依赖LP精确最优。数值目标约3.87033609763e−8与有效上界分别保留。这个上界针对固定表示和逐点保护，不是全局NDU上界；它解释了为何继续在同一受限头域中训练或调编辑方向，无法取得大幅MSE收益。

本轮还定位了一项实际存储缺陷：旧联合候选的真实L∞半径为`1+2^-54`，近似显示才是1.0，不能当作严格单位盒的可行例。原48行改善结论保持，旧点按其真实半径ρB核对。新冻结规则对越界坐标只向原值移动一次nextafter；实际仅event字`3fe70d79acfe29de→3fe70d79acfe29dd`，其余七字不变。新半径为`1−2^-54`，48次精确头与48次顺序F64头检查均为48改善、0退化。新实数MSE改善1.2783708574500695e−8；新1084B候选SHA256为404ac136c98bb0adf447398b1922b04ed0fade2611f8be04b0c05b2b3f772cfc。没有主体前向、LP重跑、反向传播、独立holdout或生产切换。

二维分析、全域上界、单字修复的内部CPU分别为0.001575927、0.980445299、0.005066447秒，完整进程快照与原工具终态另列。上界准备中的相对路径错误及missing-protocol入口失败发生在科学计算之前，原件保留，后续实际LP只有一次。三份源码、全部实际结果和独立静态审阅已保存；主报告不是第二次实验。

完整28件原输入／源码／结果／两个候选保全包：`Hepta_HCSN_Protected_Gain_And_Unit_Box_Repair_20261220.private.zip`，78399B，SHA256 d100e79db496750d4c7ce10808194ea21a8cd06eeb6309c4b7d79940bc0afabc，Library `libfile_fde3_f-9a240dd89ca08191a0041ebfdf1bd85c_8da960a3c0b48191a74898256d846263`。原联合报告更新为Library版本2，明确原单位盒缺陷。独审报告完整源包27件、68773B，Library `libfile_fde3_f-e28a355fd74c8191a398100589c9db72_8da960a3c0b48191a74898256d846263`。三臂Actor／固定law的DP比较仍单独推进；其局部结构失败、原门失败与真实价值变化将分别记录。


### 5.7 最新main增量与固定研究来源

本版读取的hepta-private-ci main为`7e6060e2290d126527565933ba74a50836990ed0`。相对前次审阅`dd25ea192c1be82044066706d38d894f74865ee6`，API显示9个提交、四个文件变动，均为Agentd native terminal capture测试的LocalSet/run_until与spawn_local调整。四份完整diff已读，未涉及Neuron或NDU来源。hepta-runtime main仍为`7c9ed8d93ea3e5b976375315abef3526135ece5b`，heptatrader main仍为`ffec655e69c610e0c4af41c00e3565e84edeb940`。这项增量核对不替代此前全仓审计，也没有据main改变重新解释原已冻结实验。

## 六、与真实梯度训练的比较

此前仓库已完成真实 PyTorch autograd/Adam 对照，本轮读取当前版本和审核，不计作新增训练。BP 在同 161 世界设计范围、同一 R 和固定 body、联合 196 头空间中最多四轮，每轮从 R 重置并训练 2,048 步。前三轮根门失败，第四轮首次全通过。

| 轮次 | 所选状态 | 分数比较 | 头 L2 改动 | 每 law 坏根/161 |
|---|---:|---:|---:|---:|
| 1 | 13 | 47 | 0.3130184969 | 88 |
| 2 | 245 | 881 | 0.1849253924 | 18 |
| 3 | 268 | 968 | 0.0919954859 | 4 |
| 4 | 272 | 981 | 0.1030204640 | 0 |

历史共 8,192 次训练 backward、4 次导数探针；训练循环约 37.632 秒，完整流程 479.320 秒，含 500,031 次 Actor 和 1,610 次价值计算。A3 头 L2=0.0196475595，BP4=0.1030204640；两者约束及可行域不同，5.24 倍范数差不是同一优化问题的求解器差距。存储 F32、原 Actor 计算 FP64，也不能称为全 HIA F32 执行。

### 历史新世界挑战的完整恢复

原冻结实验有 128 新世界（64 IID、64 OOD），56,314 状态，225,256 Actor、1,024 次价值计算，墙时 229.255 秒。本轮取回完整原 RESULT 并核对 102 项精确聚合关系，没有重抽世界。

| 配对 | independent 根均值差 | learned 根均值差 |
|---|---:|---:|
| A3−P | +0.0175395432 | +0.0164685669 |
| BP4−P | +0.0192289027 | +0.0183144673 |
| A3−R | −0.0048636101 | −0.0044923114 |
| BP4−R | −0.0031742506 | −0.0026464111 |
| BP4−A3 | +0.0016893595 | +0.0018459004 |

BP4−A3 两 law 均为 10 胜、115 平、3 败，最差根差约 −0.13905/−0.13914。A3 有 16 个、BP4 有 12 个世界在至少一 law 低于 max(P,R)。平均收益不能替代保留要求。

world 是配对样本，两 law 不是两个独立样本。原协议限定描述性分析，不补加显著性主张。这批结果现在已经曝光，不能再用于调参后宣称未见验证。

## 七、本轮固定 BP4 Belief 的 Q147 求解

固定实际 BP4 Belief49、body、272 组和原 witness：

\[
q=(0,Q_1h,Q_2h,Q_3h,-\tanh(Bh/2),\tanh(Bh/2)).
\]

Q147 进入线性不等式，最小化 ||Q−R_Q||²/2，保留 981 条分数比较、544 条 Belief trust 和 1 条半径约束，共 1,526 条。数学 margin=2^-14，固定 reserve=2^-32，部署门=2^-15。

用 96-bit 向外 tanh 区间。写 x=Q−R_Q、外松弛 Ax≥b；任意 λ≥0 给出严格下界

\[
L(\lambda)=\lambda^Tb-\tfrac12\|A^T\lambda\|^2.
\]

primal 精确可行后，目标才能作上界。连续 Q 上界约 0.0001679044487725，下界约 0.0001679044081949，gap 约 4.05776e-11。此界仅限固定 B 条件问题。

单次 SLSQP 两迭代约 0.0281 秒；使用解析目标/约束导数，target backward=0，应称无需目标网络反向训练的结构化求解。完整验证 71,433 次原 Actor、322 次精确 DP，工作进程约 48.787 秒、监督约 50.310 秒。

几何、实际部署 margin 和 P/R 根下界通过，逐根不劣 BP4 失败，按冻结规则保留 BP4。连续解通过原 SM=2^-14；F32 存储后没有通过该 SM；较低的 DM=2^-15 通过。这三个结论分别保存，不能互相替代。约 4.06e-11 的最优性间隔只适用于连续条件问题，不能移给 F32 checkpoint。候选和全部负结果保留。

随后经 HeptaCompute 标准 plan/execute/collect 在 Colab CPU 完成一次独立实现复核。使用纯 Python 标准库、另一组 Taylor 精度与阶数，重新计算相同数学见证；五项严格上下界/gap 的精确分数全部与原结果相等。该实现还证明 F32 下有 12 条比较的 margin 上界严格低于原 SM，因此其原 SM 不可行不是区间下界未通过造成的未决。较低 DM 仍通过。数值核验约 1.457 秒、封套 1.585 秒；控制端 execute 为 86.542 秒，collect 为 16.399 秒，资源分配与收取成本单列。实际 CPU120/AS512MiB/单核及隔离标志均回读通过，资源已 release；没有新求解、Actor、训练或质量样本。

对实际 safetensors 的只读逐字核对确认：4,324 个参数词中仅 98 个改变，恰为 WAIT49 和 READ49；REPAIR49、Belief49 与 body 的 4,128 词逐位不变。两行增量 L2 分别为 0.0328438349 和 0.0314715462。

该候选确实把 iid_45/state23 的合法动作从 READ 改为 WAIT，两个根收益增量精确等于此前单步反事实：+0.462649928676 / +0.475371567551。但产生以下退化：

| 世界 | independent 相对 BP4 | learned 相对 BP4 |
|---|---:|---:|
| validation_00 | −0.274707150102 | −0.247893746316 |
| ood_09 | −0.038845028916 | −0.040894166675 |
| iid_21 | −0.018958610261 | −0.029462751580 |
| iid_05 | −0.006250000000 | −0.006250000000 |

两 law 均为 1 根改善、156 相同、4 退化；均值仍为 +0.000769497760 / +0.000937086354。完整 F32 头的平方距离目标降低 23.73599%，连续 Q 的平方距离目标降低 88.23770%。这些改善没有覆盖预先规定的逐根不退化门。

v1 在计数断言失败，0 solver/0 Actor；v2 仅修正把 981 误当总约束数的 schema，目标、输入、reserve、选择规则和预算不变。原 v1 失败永久保留。

## 八、将具体行为修复编译成权重条件

以下条件把指定行为修复与完整设计根保留连接起来。早先 R 参考候选未满足这些要求；后续两个 BP4 起点端点已通过第 8.5 节的完整质量验证。这里的根集合与动力学固定，不能将其称为实际部署分布的全局保证。

固定有限 DAG、概率、费用和终止值。令 π 为 BP4，π* 仅在目标 s* 选 WAIT，其余仍按 π。若候选 head 在 π* 的正概率可达闭包逐状态实现 π*，根价值就与该反事实完全相同。

证明按 DAG 逆序归纳：终止值相同；选定动作与后继值相同，则 Σp(V_child−fee) 相同，直到根。闭包必须包含 WAIT 新引入的后继，保持旧 BP4 支持不够；两 law 分别计算并取约束并集。

候选在完整闭包上实现仅 s* 改变的 π* 时，根差等于共同前缀到达质量乘旧后缀下的动作优势。本例质量为 1，优势已有精确单步证据；仅发现一个 first-divergence 点本身不足以排除后缀效应。

还可复用仓库已有参考价值方法，把保留 reference 改为 BP4：令 e(s)=T_π' V_BP4(s)−V_BP4(s)。若两 law 下候选自身可达闭包的 e 都非负，则逆序递推 Δ=e+P_π'Δ 得到逐根不劣；正到达状态的严格正优势可给出严格改善。它允许其他安全动作，比逐状态保留全部旧动作更宽。当前旧 P/R 参考约束不足以保证 BP4 保留，正是需要更换保留 reference 的原因；这不是重新发明该优势方法。

固定 H49 与 B 后，动作条件成为共享 Q147 的线性不等式。没有精确表示别名仍不保证线性可分。某组动作和 margin 不可行，仅排除该指定修复，不能据此宣称任何 NDU 改善都无解。

first-legal-argmax、零间隔 tie、源与当前 hidden、F32 存储舍入、FP64 dot 误差需分别保留。body/B 变化后不能沿用固定表示证明。

### 8.1 全局 NDU 目标与保留条件分别定义

设预先固定的场景与动力学权重为 ω，有限问题的总体目标可写成

\[
J_\omega(Q)=\sum_{w,l}\omega_{w,l}V_{w,l}^{\pi_Q}(s_{0,w}),
\qquad \omega_{w,l}\ge0,\quad\sum_{w,l}\omega_{w,l}=1.
\]

逐场景保留约束另写为 `V_new(w,l)≥V_BP4(w,l)−δ(w,l)`。本轮 δ=0 是冻结的较强保留要求，不是所有 NDU 目标的定义。被拒绝的 Q147 候选在两个 law 的设计集均值其实都提高；拒绝原因是未满足该保留要求。场景均匀权重也不等于 Pocket4 的真实市场分布，实际采用需要绑定自己的分布与风险预算。

需要区分三项优化：固定 B 与固定线性条件下的最小参数距离、固定有限图内的策略价值最大化、实际部署分布上的全局 NDU。第一项已给出严格上下界，第二项可用原任务 DP 检查候选，第三项仍需要未来数据与正确目标连接。带资源成本的编辑规划还要给计算/验证成本明确的效用换算系数，不能把参数范数或 CPU 秒数直接当作 NDU。

### 8.2 固定表示下，真实价值在动作区域内部不变

固定 body、B、H、合法动作掩码、转移规律、费用及终止值，并且 Q 仅通过确定性的 first-legal-argmax 选择动作时，每一种完整动作分配对应 Q 空间中的线性不等式区域。在同一区域内部，所选动作及其后继完全不变，因此每个根价值和上述 Jω 都保持不变；普通导数在区域内部为零，变化发生在动作边界上。

因此，本例直接优化真实有限图价值，合理的步骤是先选出价值更好的动作区域，再求进入该区域所需的最小权重修改。单个固定动作区域可编译成凸线性条件；允许多个安全动作时，整体一般是多个区域的并，不能自动称为一个凸问题。梯度训练通常优化可微替代损失，其下降不自动等于真实根价值上升。这个结论依赖固定表示与硬 argmax，不能原样推广到 body/B 改变、软策略或连续输出任务。

本轮连续解的严格最优性界、存储 F32 的原 SM 不可行、完整 Actor/DP 的四根退化，是三个不同层次的事实。12 条 F32 margin 违反与四根退化尚未建立逐项因果对应，不能把二者直接等同。

### 8.3 新修复的完整闭包已实算

冻结完整 BP4 策略，只将 iid_45/local23 从 READ 改成 WAIT。保存证据预检对 161 世界、71,433 状态逐项核对原 argmax，分别计算两 law 的正概率闭包后再取并集，得到 1,387 个受保护状态。可编辑比较为 3,423 条，固定终止动作比较为 1,138 条，共 4,561 条；另计划 294 条绝对 Q 的盒约束。所有原比较中的零 tie 计数为 0，但实现仍需正确处理一般 first-legal-argmax 的严格/非严格区别。

目标世界原 BP4 每 law 可达 11 个状态，新策略可达 9 个；新增 local53、112、154、203、204，同时移除 7 个原可达状态。这是只保护旧闭包会漏掉实际后继的具体证据。完整新策略 SHA256 为 `63b13d6f1d823560011194862fd22baaf0c7faf5b8ed8120d4fcafafa76101ad`。

预检工作进程 13.666 秒，监督器 14.058 秒，CPU 12.282 秒，峰值 RSS 44,688 KiB；新增 Actor、head forward、求解、DP、世界均为 0。它建立输入与保护范围，尚不证明这些共享权重条件可行。冻结输入 NPZ 为 576,308 字节，SHA256 `e175023ff8c0e68077f7dc2409a9430cd4af0951c67bedaf09b516aeab7362c8`。

独立审阅进一步逐世界对齐全部 161 个并集 bitmap，而非只比较总数。以 hidden49 原字节、合法 mask 和固定终止分数原字为 key，1,387 行均为唯一 key，没有找到精确表示别名冲突。这仅通过一种必要条件，不证明共享线性条件、盒约束或 F32 条件可行。只读分组首次因报告序列化失败，修改 UTF-8 写出后完成，两个尝试和空失败文件均保留。

### 8.4 First-Passage／Reset 的循环价值条件

对包含重复 reset 的系统，需要把事件间收益和折现转移核显式写出。非负核 K 的谱半径小于 1 时，候选相对参考的差值满足 `Δ=(I−K_candidate)^−1 a_reference`；若完整相关闭包上的参考优势逐项非负，则根价值也不退化。有限 DAG 自动满足幂零条件；循环系统要另证收敛。近似参考值的残差、首达核误差和 F32 行为误差应进入同一保留预算，不能只检查无误差公式。

对一般递归 NDU，可用实际价值算子的单调性和收缩性给出对应的不动点比较证明；这些性质须对真实实现建立。完整推导、局部误差放大界及与现有 Pareto／Q32 排序的区别见 [Reset 与 NDU 策略改进推导](RESET_NDU_POLICY_IMPROVEMENT_ZH.md)。本轮没有把这组条件当作 HCSN 已通过的运行验收。

### 8.5 相同 BP4 起点的直接编辑与真实训练：完整原 Actor 验证

两臂使用相同 BP4、固定 body/B、Q147、1,387 状态闭包、3,423 条可编辑比较和 F32 参数盒。直接法为一次解析投影与一次 SLSQP；训练为 2,048 次真实 Adam 更新与 backward，只取冻结的最后一步，不读取直接端点初始化，也不选择中间最好结果。

| 完整结果 | 直接编辑 | 2,048 步 autograd |
|---|---:|---:|
| 原连续 planning gate | **false** | true |
| 实际 Actor / 精确价值 quality gate | true | true |
| 两个 law 各自的根好/平/坏 | 1 / 160 / 0 | 1 / 160 / 0 |
| 改变的 F32 参数词 | 98 | 98 |
| 全 71,433 状态的动作变化 | 9，涉及 6 世界 | 62，涉及 35 世界 |
| 状态价值低于 BP4，independent / learned | 13 / 13 | 31 / 28 |
| 存储后半平方 Q 距离 | 6.000694161985526e−8 | 2.0506898592528677e−5 |

两个端点在 iid_45 的 independent 根由 0.0792971294942705 变为 0.5419470581702588，learned 根由 0.06548563298974155 变为 0.5408572005403814；增益 +0.46264992867598836 / +0.4753715675506399 精确等于冻结的单状态 Bellman 反事实。其余 160 根与 BP4 精确相等，全部 161 根也通过原 max(P,R) floor。均值增益 +0.002873602041465766 / +0.0029526184319915525 是这个已曝光集合的描述量；两个 law 配对，新增推断 alpha=0。

每臂完整执行原 Actor 71,433 次与精确 DP 322 次，两臂共 142,866 次 Actor、644 次 DP、285,732 次状态更新。原 body、H49、物理 mass/bank、Belief、logit 与固定终止分数逐字不变，全部保护动作、合法 mask、实际余量与预声明 π* 根值一致。直接审核 worker 51.913579657208174 秒、监督 57.269 秒；训练端点审核 worker 51.37576592806727 秒、监督 53.917 秒。验证没有新增 solver、backward 或世界。

直接法 SLSQP 的 success 不等于精确可行：原连续残差三条为负，最小 −5.7570083226319e−17。F32 参数也不在整个保守连续内域中，但实际存储 words 的执行余量界与完整 Actor 质量均通过。原协议要求两种门同时通过，因此 direct planning=false 永久保留、离线选择仍为 BP4；训练端点的离线选择只指本设计集合，没有部署。两个端点都有非根支持状态退化，不能把“根保留”写成“所有状态无害”。

原科学规划 worker 成本为 direct 54.43800020300023 秒、训练 66.77926000900061 秒，监督分别 59.853181722000045 / 72.48148094800035 秒。这些包括规划检查，不能用求解器内核时间对比整个训练流水线，也不能由参数距离差推出模型质量更优。每次完整训练有 2,048 次 backward 和更新、2,088 次约束矩阵计算。

原工作区 `/tmp` 丢失后，额外进行了一次明确登记的灾难重算：1 次投影、1 次求解器和 2,048 次 backward。恢复训练在保存最终 endpoint 后遭 SIGKILL，原因未定；随后仅用原 codec 做 1.573 秒序列化，新增 solver/backward/Actor/DP 均为 0。最终 direct SHA `6c97919fcac25af82e61691c05e66ad2fa4dd101cedfcb6c63c0066a51ae9d95` 和 autograd SHA `6641175e1ba2f967709db2db7ca8f0c0ea79f994bbafc133ba20f93d4fc9fefe` 精确命中断线前观察值。原始轨迹未恢复，新回放日志与观察 JSON 重序列化均明确标注。

完整逐世界数据、失败行、恢复回执和冻结协议见 [完整 161 世界配对审核](../wsp_bp4_exact_recovery_original_audit_20261218_6016/README_ZH.md)。固定存储参数与保守连续集合的区别见 [存储参数可行性推导](STORED_PARAMETER_FEASIBILITY_ZH.md)；该推导解释两类检查为何可以不同，不追溯修改原门。

#### 8.5.1 精确 KKT 重建完成连续规划

进一步冻结并执行了一次有理数 4×4 求解：支持只取原 SLSQP 保存的四个正乘子，使用原精确 RHS。全部 3,423 行、294 盒约束、非负乘子、驻点和互补性通过，原始—对偶差精确为零，证明原冻结连续内问题的唯一最优解；目标约 6.000779827091099e−8。它与原 binary64 端点最大坐标差约 1.7728190390942723e−17。

直接精确 RN32 后，147 个参数词及完整 safetensors SHA 仍为原 direct 文件，存储执行余量界全过。因完整模型身份相同，可复用既有原 Actor 证据，避免再次前向或训练；原 F64 planning=false 永久保留，新有理数构造另记。存储词再次代入预留存储误差的连续内域仍有两行违反，也保留。

worker 33.168531829998756 秒、监督 33.34904027099947 秒，额外 1 次精确线性求解、0 新 SLSQP/backward/Actor/DP/世界。独立程序不导入原约束类或 codec，以共同分母整数乘加验证全部约束、KKT 和纯整数 RN32，十项检查全过；worker 0.5807600999996794 秒、监督 0.7286598549999326 秒。它重用冻结约束和见证，不能把这段复核时间与整个训练流水线直接比较。

本结果不证明 F32 网格或全局 NDU 最优，未更改线上采用门。[完整方法与实测证据](../wsp_exact_active_set_q147_20261218_6016/README_ZH.md) 已记录原失败和新增成本。

### 8.6 Belief49 的直接编辑条件与本例的不可修复方向

原代码采用 clipped sigmoid，SUBMIT0/1 的实数分数记为 −g/g，其中 g=2σ(clip(z))−1。固定 Q 时，使某 continuation 分数 c 以余量压过两终止分数，转成 g 的上下界；内部可逆范围可再变为 `log((1+g)/(1−g))` 的 logit 区间。固定 H49 后这是 B49 的线性约束，可求最小加权参数变化。STOP 因顺序最先，可在两终止分数都为零且其他分数非正时获胜；同时严格压过 ±g 不可行。

本例原 READ 已战胜更早索引的合法 WAIT，故 Q_READ>Q_WAIT。仅改 B 不会改变这个固定次序，不能令 WAIT 成为最终动作；无需反复训练 B 来检验这一不可能方向。该结论还要求实际 continuation FP64 words 保持不变。新 B/Q 同时编辑一般不再是单个凸问题；真实 sigmoid 与点积舍入必须纳入误差界或用实际 Actor 验证。推导与原源码绑定见 [Belief49 直接编辑推导](BELIEF_B49_DIRECT_EDIT_ZH.md)。

### 8.7 已曝光样本账本与五端点新环境比较

旧 fresh128 已经被读取分析，不再作为未见测试。已将此前 3,824 个物理签名与其 128 个完整签名逐项核对，得到无重复的 3,952 条排除账本；新文件 SHA 为 `0e68393c91278d7478fc3252f04bceba790b624c632baa431f7af1dccbcf61e9`。这次只读合并没有生成世界、随机数、Actor 或 DP。

P、R、BP4、直接D和训练T五个完整端点随后冻结，沿原生成分布执行一次新64 IID＋64 OOD。协议c10cc650…30ddaf与全部67文件先推Git 1971bd373d6ff8a4bcf185910d0e71f7c5d9b4d6并独立回读，之后才取一次新熵。全部128世界在Actor=0时落盘；实际128个唯一新物理签名，历史拒绝0、重复0。两种law是同世界的配对结果，不能当成256个独立样本。alpha=0，没有依据结果更改或选择权重。

| 比较 | independent根均值差 | learned根均值差 | 每种law好／同／坏 |
|---|---:|---:|---:|
| D−BP4 | 0 | 0 | 0／128／0 |
| T−BP4 | +0.0014783410681071653 | +0.0014963877681027117 | 1／126／1 |
| D−T | −0.0014783410681071653 | −0.0014963877681027117 | 1／126／1 |

T的改善发生在iid_10，根增益为+0.21922765671771716／+0.2215376343171471；ood_56两law均−0.03。因此T在IID64平均为+0.0034254321362143306／+0.0034615255362054234，在OOD64均为−0.00046875。D两个域均为零，不能宣称其新环境平均收益优于训练。

D相对BP4仍有每law5个非根状态退化，位于iid_01和ood_27；最坏为−0.22450052197800766／−0.2808558780744041。T有每law49个状态退化、53个改善，13世界至少一状态退化。D对应5负、7正、2世界。根保留不等于任意状态安全；BP4/D/T的Belief、logit和终端原字门通过，Brier/logloss相同，没有Belief校准收益。

BP4、D、T均在相同17世界至少一种law低于max(P,R)根值；independent15世界、learned16世界。D保留了BP4的根，同时继承其全局floor缺口。精确KKT最优只针对固定连续最小距离问题，不意味着在所有离散策略中NDU最优。

实算56,392状态×5=281,960次原Actor，1,280次精确DP、563,920次状态更新，0新优化或backward。科学CPU130.599863秒，supervisor child CPU131.582902秒、wall158.622711秒，100ms采样峰值进程组RSS129,355,776字节；采样峰值不等于瞬时硬界。独立原始root有理数汇总5841项通过，0.457743秒；逐state计数在这次独立检查中仅从原逐世界汇总求和。

结果及失败/成本原件已发布[802e5881](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/802e5881e451611028f5075e64ad4876c2ab9a87/qualification/wsp_bp4_five_endpoint_fresh128_20261218_6016/results)。原RESULT SHA92644320a5613975a897ba6803cab08ca4e64ad954871d6b26b9d7a317c97770。critical完整97原件已Library保全；18MB全353原件档案包含逐状态数组，转存进度另有回执，不凭远端存在宣称完成。

本轮128已追加旧3952，交集0、并集4080，旧原始字节前缀不变。新完整JSONL SHA b33e4379e0ef4e04da050cc313ffbe6a262351a01c74db6c53cbb67ce56d63fa。新128已经曝光，后续只能作为诊断/设计数据，不能重复声称未见测试；账本合并本身没有生成下一轮实验。

### 8.8 新 128 中的具体损益位置已定位

使用原五臂保存的图、动作和精确值，对四个已经曝光的世界完成一次只读因果归因；没有重新求值函数或运行模型。

| 世界 | 已保存动作切换 | 从原根到达的事实 | 两种 law 的根值差 |
|---|---|---|---:|
| iid_01，D−BP4 | tick 5 的 state 176/186/198，SUBMIT_1→WAIT | 五种策略下占用概率均为 0；每个条件状态损失约 0.0125 | 0 / 0 |
| ood_27，D−BP4 | tick 5 的 state 319/327，READ→SUBMIT_1 | 五种策略下占用概率均为 0；条件值差约 −0.224500522 / −0.280855878 | 0 / 0 |
| iid_10，T−BP4 | state 4、tick 1，READ→WAIT | 首次分歧概率为 1；固定任一保存后缀，后缀差均为 0 | +0.21922765671771716 / +0.2215376343171471 |
| ood_56，T−BP4 | state 173、tick 5，SUBMIT_0→WAIT | 首次分歧概率为 1；固定任一保存后缀，后缀差均为 0 | −0.03 / −0.03 |

两种 law 共享物理世界，不作为两份独立样本。D 的五个坏状态仅在这五种策略、原始起点下不可达；不能称任意策略下都不可达。T 的两个世界还各有一个根不可达的动作变化；它们不贡献当前根损益。

原精确有理数结果同时核对首次分歧恒等式、单步固定后缀分解和候选策略占用加权的性能差恒等式。对于 ood_56/state 173，在策略层面单独恢复 SUBMIT_0、保持其余 T 后缀，根改善恰为 0.03；是否存在共享 Q147 参数只实现这个修复，仍取决于表示空间及其他状态约束，当前结果没有代替该证明。

四原包共 604,062 字节、2,066 状态，外 SHA 与内部 manifest 均通过。唯一 worker CPU 0.556987082 秒、wall 0.565224924 秒、RSS 37,420 KiB，40 次前向占用传播、8 次首次分歧分析、8,264 次保存 Bellman 代入及 20 次单步备份。新增 Actor/head/价值 DP/优化/世界/entropy 均为 0。取回一个固定文件片段时的一次 SSH255 失败完整保留。原结果 SHA 为 `571faad31a7923eb9af40d3a33743983fc4efa255b03c7994bc4b9e99644473e`。

### 8.9 从价值保留转成权重约束的存在条件

已完成 [NDU 策略包络与权重实现推导](NDU_POLICY_ENVELOPE_TO_WEIGHTS_ZH.md)。在同一有限时域 MDP、相同奖励/动作/终端合同下，对两个确定性 Markov 基线 P、R 定义 L=max(VP,VR)。逐状态选择取得包络的基线动作，可以证明单步算子 TµL≥L，进而 Vµ≥L。这个结论构造的是状态策略，不自动保证原固定隐藏表示和有限权重行能表达该策略。

多 law 同时保留需要各 law 安全动作集合的交集；交集非空提供逐状态的充分条件，交集为空不等于所有全局根目标都不可行。共享参数还需满足跨状态线性排序、first-legal tie 和浮点执行条件。只解一次最小范数凸问题并得到 KKT 最优性，证明的是该连续内问题的最优解，不能升格为全局 NDU 最优策略。

非线性递归 NDU 若满足明确的单调性及加权范数收缩 0≤κ<1，并且完整不变定义域包含基线和偏移比较函数，则单步残差下界 −ε 对应总体下界 −ε/(1−κ)。正值效用、终端边界和定义域条件必须逐项核对；未满足这些条件时不使用该界。这些推导为下一步定义可检验的修复条件，没有增加新世界或新收益结论。

### 8.10 全部 17 个参考缺口世界的逐状态包络

新的已曝光数据分析完成了全部 17 个世界、7,445 状态。在每个 law 中分别取 L=max(VP,VR)，保存各合法动作的精确单步优势 T_aL−L，并核验取得 L 的参考动作确实提供非负 witness。对两个 law 的安全动作交集，再检查它与固定 BP4 终端分数下 Q-only 可选择动作范围是否相交。

| 逐状态分类 | 状态数 | 能据此得出的结论 |
|---|---:|---|
| 两 law 安全集与 Q-only 范围有交集 | 7,402 | 存在单状态许可动作，未证明共享 Q147 可实现 |
| 两 law 有共同安全动作，但固定终端分数阻止 Q-only 选择 | 34 | 在该状态，单改 Q 无法满足这个包络充分条件 |
| 两 law 安全动作集合本身无交集 | 9 | 该状态无法同时满足两种逐步包络条件 |

17 个根全部属于第一类；其中 16 个根的原 BP4 WAIT 已经在共同安全集合里，只有 ood_52 的原根动作 SUBMIT_0 不在其中，共同安全动作仅 WAIT。大多数根的原动作局部安全而整条策略仍低于参考 floor，表明必须检查后续决策及其可达性，不能只改根的一个 logit。

34 或 9 个障碍状态的存在不等于所有根目标不可修复，未来策略可能绕开它们；原 BP4 的分 law 可达集合也不是未来策略的闭包。下一步须在明确的动作许可集合内构造可达闭包，再考虑共享权重表示、有限预算与真实参数执行。这次没有选择新的候选策略或参数。

完整聚合进一步确认，43 个障碍全部位于最终 tick=6。原 BP4 的两 law 支持并集含 210 状态，其中 18 个所选动作在至少一个 law 下具有负的包络优势；43 个障碍中有 6 个位于该原策略支持内，其余 37 个不在原支持内。

| 原策略可达障碍 | 具体限制 |
|---|---|
| iid_17 / state 422 | independent 需要 SUBMIT1，learned 需要 SUBMIT0，没有共同安全终止方向 |
| iid_25 / state 545 | 固定终端选择 SUBMIT1，共同安全要求 SUBMIT0 |
| iid_26 / state 337 | 固定终端选择 SUBMIT1，共同安全要求 SUBMIT0 |
| iid_43 / state 279 | 固定终端选择 SUBMIT0，共同安全要求 SUBMIT1 |
| iid_49 / state 430 | 固定终端选择 SUBMIT1，共同安全要求 SUBMIT0 |
| ood_51 / state 451 | 固定终端选择 SUBMIT1，共同安全交集要求 SUBMIT0 |

这些包络优势以 L 为 continuation reference，不是保持 BP4 原后缀的一次单权重因果效应。修复可以尝试提前改路由；只有新策略自己的完整闭包通过后，才能判断是否绕过障碍。全部 7,445 状态原记录、43 个例外和 18 个原可达负优势状态已[发布到 fbad310](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fbad310461966b8ace406cf258f52de13f763eef/qualification/wsp_exposed17_envelope_diagnosis_20261218_6016)，17 份 gzip 使用二进制 Git blob 保真。

原 RESULT SHA 为 `0967d463462058c98e310d6a61c0e3ffcc133c04afb4078bd37c845f323638da`。34 个原 law 图、55,782 次单步包络 backup、29,780 次保存 Bellman 代入、14,890 次参考 witness 检查和 37,225 次保存 argmax 核对全部完成。worker CPU 2.831356201 秒、wall 3.344738327898085 秒，RSS 71,668 KiB。新增 Actor/head/native/值 DP/优化器/世界均为 0；本步不是新鲜质量实验。

### 8.11 17 个缺口世界已找到满足参考包络的闭包策略

进一步的有限图计算给出明确进展：17 个世界在 S 与 SQ 两种模式下都存在可行根策略，能够避开会阻断逐步条件的局部状态。策略在新价值求解前冻结；34 个模式记录去重成 22 个策略，执行了 44 次新精确价值 DP、19,160 次状态更新，44 个根和 394 个闭包状态价值检查全部通过。

S 的完整根闭包合计 176 个不同 world/state，SQ 为 136。相对 BP4，S 在 independent/learned 下的平均根增量为 +0.10932905913818892 / +0.10765840514002517；SQ 为 +0.13198919533483610 / +0.12889463477406227，均为 17/17 世界严格改善。这是配对固定 law 上的抽象图策略价值。SQ 已预先指定为后续 Q-only 目标，没有按此结果表挑选模式。

执行只新增 3 次 Boolean DAG 递推、1,161 个 Boolean 状态更新；23 个模式复用全域非空结论，8 个模式由根终端见证构造。worker CPU 2.268238039 秒、wall 4.165594641119242 秒；Actor、head、native、权重修改、训练和新世界均为零。原结果 SHA `de6b7be643115c4460f5897299710ac025395652760e7decad4c61c9ac928817`。完整原件已保全，见 `qualification/wsp_exposed17_viability_20261218_6016`。

随后固定目标选择器完成其余 111 个世界的 222 次两 law 支持遍历，得到 718 个原 BP4 闭包状态；加上 136 个 SQ 状态，新增 H 捕获范围冻结为 854 行，再复用旧 1,387 行，共 2,241 个保护状态。该选择器没有执行模型、H 或价值 DP。完整 selector SHA `9f628be4be25ebc2f578f7935942639d131e6b91c16077fc05b6c35921b8ad82`。

该结果闭合了这些根在当前逐步安全类中的策略存在问题，共享 Q147 的实现仍待完成。新权重通过真实 H 和完整保护约束之前，不能把上面的价值增量归给模型。支持并集仅保证闭包，价值分别针对每个固定 law，不保证任意切换 law 的路径收益。

### 8.12 精确增量价值验证：170 行更新复现 19,160 项

已对 22 个冻结策略、两种 law 的 44 个组合执行一次增量实现验证。固定环境下，令 D 为完整新旧动作差，A 为沿新策略正概率边反向可达 D 的状态集。A 外复用 BP4 的原精确值，A 内按逆拓扑做原单步 backup；全部增量向量和覆盖表先冻结，随后才解码候选参考值。

实际只更新 170 行（148 个 continuation、22 个 terminal），复用 18,990 行，全部 19,160 项参考值精确相等，0 mismatch。完整动作差合计 24 行，各组合 A 的大小为 1–9。另计 16,104 条全动作图边验证和 9,514 次新策略正支持边遍历，不能忽略这些开销。原完整 DP、旧 baseline residual、Actor、head、native、优化器及新策略构造均为 0。

worker CPU 1.463484348 秒、wall 2.959432336 秒，含启动 wall 3.214691102 秒，峰值 RSS 25,165,824 字节。原结果 SHA 为 `0115fdd4205b2284661ec1c760a7230a55bb8b3d022d0a0b5eeb8be7318ed02f`。这是精确 backup 操作量减少，没有配对完整 DP 墙钟基准，不能宣称实测端到端加速。旧根闭包不交 D 的分支在本组触发 0 次，该分支的依据仍是数学证明。

本实现复用原单步 core，验证增量调度与旧值复用，不构成独立单步公式验证或 HIA 原生价值执行。完整定理、循环系统低秩推广、源代码和原始回执见 `qualification/wsp_exposed17_incremental_values_20261218_6016`。

### 8.13 真实闭包 H 已捕获，微小编辑盒存在可证明障碍

原 Python/NumPy/BLAS/libc/libm、舍入模式、线程环境与 CPU affinity 绑定后，完成 854 次原 BP4 Actor 前向。真实 tanh 对象不被替换，预测后仅复制其内容；4,270 组原输出字段逐字相同，854 个动作与保存 BP4 相同。复用旧 1,387 行后，2,241 行联合输入为 914,454 字节，SHA `bd79d65fb68943431a7ce1cb37373b4b11e504e5e22a78eba679436e03ca041b`。所有输入已曝光，不是新泛化样本。

联合标签要求相对 BP4 改变 20 个状态，其中旧设计闭包 1 个、新闭包 19 个。2,241 个 exact H/mask/fixed-terminal key 均不同，未见重复或冲突；这只排除精确别名矛盾，不能据此证明共享 Q147 可实现。H 的最小非零原始二进制网格幂为 −69、绝对值均不超过 1。捕获 worker CPU 5.930617272 秒、wall 15.338740416 秒、RSS 87,172 KiB；新增 DP、优化、训练、权重、世界和 native 均为 0。原结果 SHA `18c201c9e023a4cc2fcb6dd1fc8a8b273dde027ec010053646026e1bee83dcbe`。

随后一次只读精确约束编译形成 5,632 个含可编辑 Q 的比较与 1,794 个固定终端比较，后者全部通过；其中 2,234 个 Q 比较必须严格大于，20 个目标变化状态涉及 67 个 Q 比较。使用 first-legal tie 规则及原 F64 点积误差界，在 BP4 每坐标 ±2⁻¹⁰ 的旧盒中得到 10 个单比较实际动作不可能见证。例如 iid_49 根的目标 SUBMIT1 对 WAIT，原间隔约 −0.39361685，即使取整个盒的最有利上界仍约 −0.37921854。这个盒内继续优化或训练不能实现冻结的全部目标。

历史完整 196 维 head 距 R 的 L2 半径为 4，其平方为 16；固定 BP4 的 B49 已消耗平方距离 0.007758255844938673，留给 Q147 的平方半径为 15.992241744155061。在这次单行预检阶段，较大域中未见单行上界矛盾，联合可行性尚未确定；后续联合不可能见证见第 8.15 节。必要的 BP4 Q 修改 L2 范数至少约 0.151858203，精确有理数平方下界的十进制近似为 0.02306091382793758；这不是一个已求出的候选。

只读编译 CPU 6.582434048 秒、wall 6.610903874 秒、RSS 33,552 KiB；0 新 Actor、求解器、候选、训练或价值 DP。原结果 SHA `e69494e3ad4fa3f1bbf5a7c89778d74abd2b8fe6936ead610af12583fcadd369`。完整计算规则和所有 10 个见证已保留。下一步问题是同一 Q147 同时满足全部保护行，并经一次实际 F32 存储及原 Actor 验证；不能只拟合这 20 个目标状态。

[共享 Q147 实现推导](SHARED_Q147_REALIZATION_ZH.md) 进一步区分原严格动作区域、带数值余量的闭凸内域和实际 F32 参数集合。严格区域上的最小范数可能只有下确界；连续内问题的唯一最优、F32 可行修复和全局 NDU 最优是不同结论。若预选标签无法实现，可研究联合选择安全动作与闭包，但这仍是未执行的替代方案。

### 8.14 联合 Q147 的实际求解失败与下一诊断

完整冻结协议 `779e39aa0731bc1584ff58dc3b0ba1315658a237367514e6bf9ef38bd822fca5` 已执行一次 SLSQP：固定 2,241 状态、147 参数、5,632 个可编辑比较、1,794 个固定终端比较，以及历史 R 的完整 196 参数预算。实际进程触及 hard 180 秒 CPU 后以 −9 终止，child CPU 180.001893 秒、wall 180.584246785 秒、峰值 RSS 138,044 KiB；监督 wall 181.100823528 秒。

取回的原 trace 含 114 个完整标量回调，末条求解 wall 为 173.078142780 秒，最小近似线性残差 −0.209372825706，球残差 +1.00710491055。所有已保存回调仍有线性违反；末条 objective 666、linear 667、Jacobian 114 是已持久化成本下界。原程序未返回数值端点，因而没有新 checkpoint、乘子、存储参数证明或后续 Actor 验收；没有保存或选取中间权重。BP4 保持选择，未修改在线模型。

原执行回执 SHA 为 `0274f62f73f6c7e9c2a0a226f94d0ad6af65e1f739c88594c6a874a2d26f3284`，原迭代 trace SHA 为 `400eeca20f015b25ac93c29bf1b90fb20a104c31dfce42be9828803fddbf2090`。源、双份审阅、终态和失败传输均保留在 [Hepta_Closed2241_Joint_Q147_Failed_Run_Critical_20261218.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-6477b8310ea481918a8a20008b0b399f_8da960a3c0b48191a74898256d846263&account_id=personal)。这是未完成的数值求解，不是不可能性证明；先前 289 根的预定策略改善仍只是目标。

针对该失败，另行冻结的方法先构造实际 F32 可行集的必要外域，用一次线性 Phase I 提取诊断方向，再以原有理系数检验球支撑分离。它不依赖浮点优化器的成功标志或驻点残差为零，不写模型；若未得到正分离，也不能宣布可行。推导见 [必要条件诊断](Q147_OUTER_PHASE1_INFEASIBILITY_ZH.md)，实际结果如下。原 SLSQP 未重跑或增加预算。

### 8.15 原 F32 预算内的固定标签不可行，已独立精确复核

新协议 SHA 为 `8bce2ea7ecf57501b63e2fb3ca481f02ec20182e85c69700908d6f8b6cfad70a`。它使用原 2,241 行和全部 5,632 个可编辑比较，去掉正 margin、cast reserve 与数值正余量，并将严格 first-legal 比较放松为弱比较。旧、新实际分数的误差均按原 Actor 已确认的 γ100 合同与完整 R 球上界计入。因此，每个符合原条件的实际 F32 解都必须落入这个必要外域。

唯一一次 HiGHS dual-simplex LP 返回后，只从原二进制边际乘子提取预声明的非负向量并作精确归一，没有再次搜索乘子。50 条正支持产生 `n=Aᵀλ` 与必要下界 `B=λᵀc`。任何可行参数位移 x 都必须满足 `nᵀx≥B`，而原球给出 `nᵀx≤sqrt(rho²·||n||²)`。

| 精确有理量的十进制展示 | 数值 |
|---|---:|
| 加权必要下界 B | 0.2879240411992979 |
| ‖n‖₂² | 5.936414559075754e−29 |
| 原球方向支撑的有理上界 U | 3.081177968295355e−14 |
| 严格分离 B−U | 0.28792404119926707 |

表中的十进制只供阅读；判定使用原有理数，`B−U>0`，且独立检查也验证 `B>0` 和 `B²>rho²·||n||²`。n 很小但并非声称精确为零。改变半径时必要误差界也会改变，不能把当前 B 直接用于无预算问题。

独立验证器没有导入原 worker 或求解器，以标准库解码原 F32 safetensors，绑定全部 14 项原输入，逐条从原 H、scores、mask、目标动作和权重重建 50 条必要约束，并用平方关系检查原平方根上界。原判定 SHA 为 `eba02d7fb58753734de1d7ebc65e58466379c64eedde5c2a0601ec0ec0ddce4e`，原精确见证为 `294735a1bf2261932ff7822d73fe56e7a8d4bf9300c242bdbffb87694eb8a1c8`，独立复核结果为 `e56a8fb9dfeae7773f92c666f954e0e86e5167c59d9ae380ca9075bf966407f6`。

50 条正支持全部比较 WAIT（动作 1）与 SUBMIT0/1（动作 4/5），其中 `(1,4)` 21 条、`(1,5)` 13 条、`(4,1)` 4 条、`(5,1)` 12 条。它将冲突定位到跨状态的等待分数与固定终端阈值，尚不能把某一个状态单独归为故障；支持行不是已证明最小的不可行子集。READ 和 REPAIR 的比较不在此见证的正支持内。

这次只有 1 次 LP、866 次内部迭代，LP 返回区间约 1.359779 秒；完整 child CPU 11.136286 秒，总 wall 11.262848 秒，峰值 RSS 169,672 KiB。独立复核 CPU 0.430581 秒、wall 0.442762 秒、RSS 44,356 KiB。一次启动器调用先在原 32 MiB 空间门、创建 claim/子进程之前被拒绝，安全去重 Library 已保全缓存后按同一身份继续；该次 0 科学调用拒绝原文保留。全过程没有新 Actor、head 前向、价值 DP、梯度、模型候选或新世界。

结论限定固定标签、H、B、完整 196 头距 R 的 L2≤4 与原算术合同。它证明继续拟合同一受限目标无解，没有证明其他安全动作组合、改变 Belief/表示或完整 NDU 修复无解。下一步依据正支持映射选择可组合的安全动作与闭包，随后才形成新的参数问题。现有 BP4 保持选择，抽象策略的 289 根目标收益没有被计作模型已实现收益。

完整原件见 [Hepta_Closed2241_Necessary_Outer_F32_Infeasibility_Full_Evidence_20261218.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-10b1511dd24c8191ba570b30ea3ffcc2_8da960a3c0b48191a74898256d846263&account_id=personal)，独立复核追加包见 [Hepta_Closed2241_Independent_Exact_F32_Infeasibility_Proof_20261218.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-888a26253fa08191a8ad835f1f706e2a_8da960a3c0b48191a74898256d846263&account_id=personal)。

### 8.16 将分离见证对应到真实状态，并排除理想线性头的无界解

完整 50 行支持已映射回原世界、状态和安全动作集合：28 行来自旧设计集合、22 行来自新 128，43 行属于保护动作、7 行属于改变动作。它们不是已证明最小冲突集，单行加权贡献也不是因果归因。七个改变行中的三个根 iid_43、iid_49、ood_51，原 BP4 都选择 WAIT，旧安全策略选择 SUBMIT1；保留 WAIT 仍在其共同安全动作候选内。完整 89,509 字节映射 SHA 为 `96c6c7a1439dd911a28c96d5589e86f6c3116f11157e99e1cd42cb597d1fbf8f`，已随原 schema 失败与修正版本保存在 [b862eb6c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b862eb6c7cc999676220cc14282aa2b2a58d67a1)。

从原分离量还能得到必要松弛界。若只将同一必要外域改成 Ax≥c−s，s≥0，原方向、球和乘子均保持，则 λᵀs≥B−U。因此最大逐行松弛必须至少为 (B−U)/‖λ‖₁，其精确有理下界的向下截断展示为 0.047629084169953985。把每行容差改成 10⁻¹² 无法消除这次矛盾。这是约束右端的必要松弛，不是 NDU 损失、参数范数或“至少改变多少个标签”；也不是充分条件。该推导已经以一次精确整数运算验证，源与结果在 [0739f5c4](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0739f5c476767519699c0209526cb45d9e0093e8)。

随后只对同一 50 行完成一次固定的 49×50 精确有理线性系统。列顺序、首个非零 pivot、自由变量取原正乘子均在执行前固定；实际 rank=49，pivot 为 0–48，唯一自由变量为 49，没有重选支持或截断负数。结果 50 个 λ′ 全部严格为正，49 个原矩阵残差精确为零。将旧目标写成 WAIT 线性分数对固定终端分数的弱比较 A₀w≥b，有：

\[
\lambda'>0,\qquad A_0^\top\lambda'=0,\qquad
(\lambda')^\top b>0.
\]

任意可行 w 都将推出 0≥(λ′)ᵀb>0，产生矛盾。因此，在固定旧标签、原 H49 和保存 binary64 终端分数的理想实数线性模型里，不存在任何半径的 WAIT 头。这是表示与标签组合的矛盾，不仅是修改预算太小。

| 新精确量的十进制展示 | 数值 |
|---|---:|
| 最小正乘子 | 0.003763644253486669 |
| 固定终端理想不等式加权右端 | 0.2879240412001979 |
| 原 R4 必要外域加权右端 | 0.2879240411993078 |
| 原未缩放矩阵 49 个残差 | 全部精确为 0 |

所有判定仍以完整有理数为准。原 F32 外域右端保留半径相关舍入项，因此实际 F32 不可行结论仍限定原完整 196 参数 L2≤4；不能把理想实数的无界结果外推为任意巨大 F32 参数的实际执行定理，也不能推广到改变表示、终端分数或标签的模型。

唯一消元与同系统回代耗用 worker CPU 2.172477949 秒、wall 2.193116616 秒、RSS 25,600 KiB。最大保存分子/分母为 5,489/5,427 bits，最大临时界 10,799 bits，均未触限；新 LP、Actor、DP、梯度、checkpoint 均为 0。原 RESULT 为 90,474 字节，SHA `d203c7664c375325e35cb15b2858e7cdf7e4faf62bf057aa64d2e5f5de4c4803`。首次启动前因 16 MiB 空间门拒绝，发生于 claim、子进程和数学计算之前；清理已保全的重复缓存后，在同一科学协议下只发生了一次实际系统求解。失败原件保留。

root 随后直接重读三个完整原输入，以 struct 解码原 NPZ binary64 并用 as_integer_ratio 构造精确数，没有使用求解器的浮点解码函数或抽取见证数值，也没有再次消元。50 个正乘子、49 个原未缩放残差和两个严格正右端全部通过；CPU 0.221943329 秒、wall 0.222408204 秒、RSS 33,612 KiB。此复核不需要独立重算 rank：正组合和零法向本身已经足够推出矛盾。

本次精确零空间求解、原始三份完整输入、全部事件、启动前拒绝及 root 独立复核已保全为 [Hepta_Closed2241_Exact_Nullspace_Complete_Evidence_20261218.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-d8052fedd08c8191bd5a8935a637699a_8da960a3c0b48191a74898256d846263&account_id=personal)，39 个成员、1,713,055 字节，SHA `8d0b39ff96085c231551791bdf4e79c4c8bea6eea4a39a25d727836105d9350c`。

为便于外部复现，新增 [verify_saved_proof.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_closed2241_exact_nullspace_20261218_6016/portable_verifier/verify_saved_proof.py)。它直接读取上述完整 Library ZIP，固定原档 SHA 和 39 个唯一成员，不依赖研究机绝对路径，也不执行归档中的源码。数学循环与 root 已完成的独立复核逐字相同。一次真实打包回放通过，CPU 0.266856687 秒、监督 wall 0.355475979 秒、RSS 38,168 KiB；新增求解器、消元、Actor 和 DP 调用均为 0。

### 8.17 三个根保留 WAIT 的新闭包已经成立，尚未变成共享权重

依据上述真实支持映射，另行固定 iid_43、iid_49、ood_51 的根动作必须为 WAIT，其他状态仍只能使用原保存两种 law 的共同安全动作。对两 law 正概率边的并集做逆拓扑 Boolean viability，随后在可行闭包中优先保留 BP4 动作，否则采用固定的最小合法动作。该次没有重做价值 DP，也没有根据求解失败逐次试探其他根动作。

| 世界 | 全图状态 | 新闭包状态 | 相对 BP4 改变的非根动作 | 缺少的真实 H 行 |
|---|---:|---:|---:|---:|
| iid_43 | 318 | 9 | 1 | 8 |
| iid_49 | 431 | 9 | 1 | 8 |
| ood_51 | 473 | 16 | 2 | 15 |
| 合计 | 1,222 | 34 | 4 | 31 |

三个强制 WAIT 根均可行。两种固定 law 分别遍历得到的闭包与相应并集闭包实际相等，34 个闭包状态共有 31 次闭包边检查；原保存单步优势非负与有限 DAG 归纳保证每个固定 law 下的包络保留。这个证明不提供任意切换 law 的收益保证，也尚未计算新的精确根收益。

实际为 3 个 Boolean pass、1,222 个状态更新、1,617 个动作判定、1,037 个短路 successor 测试，完整验证了 2,620 个原边记录；保存优势查询 68 次。worker CPU 0.34018886 秒、wall 1.141190119 秒，含启动 CPU 0.476355276 秒、wall 2.004289247 秒、RSS 32,272 KiB。该 Boolean 阶段新增 Actor、head、价值 DP、优化器、H 捕获和权重候选均为 0。其明确列出的 31 行捕获请求随后在独立的冻结执行中完成，结果见第 8.18 节。

原 RESULT SHA 为 `b49cf454845704bed9d101f6df074a6d49a3db91f7f2e431933de9522a4406f3`；三份完整策略和全部新增 H 请求的冻结文件 SHA 为 `043875ea5b773b54cc317d66dfa03c9be5bcfc6154acbdc41b989de55c6e6f05`。前一版在 fresh128 身份行附加 provenance 字段的 schema 检查处停止，尚未导入图或执行 Boolean。只修复身份读取并预审全部 schema 后才运行本次 v3；该旧失败未被删除。完整 v2/v3 共 67 个归档成员、192,278 字节，SHA `80421fe2614c07ce637f5b39ce7a61a58bd3e74f48effbe78e3fedab5a207b12`，已保全为 [Hepta_Three_Forced_WAIT_Boolean_v2_Failure_v3_Complete_Evidence_20261218.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-da70684befb88191b730ece8b4d1b66d_8da960a3c0b48191a74898256d846263&account_id=personal)。

旧 2,241 标签保留为不可变参考；新参数问题只替换这三个根并追加 31 行真实 H。该新策略类的存在不等于 147 个共享参数能实现它；仍必须通过共同表示约束、实际 F32 输出和完整原价值验证。

### 8.18 所缺 31 行真实 H 已补齐，2,272 行新输入已冻结

在原 BP4 checkpoint、Actor AST、物理模板和原 NumPy/BLAS/libm/fenv profile 下，唯一一次采集实际执行了 31 次 Actor 和 head，在原 tanh 位置被动保存 31 个 H。iid_43、iid_49、ood_51 分别新增 8、8、15 行；q、belief、logit、mass、bank 共 155 个原输出字段均逐位一致，31 个原 BP4 动作全部吻合。三个根直接复用旧 H，其 15 个原保存字段另行对账，不重算 Actor。数值 profile 前后 SHA 均为 `91eb9712cadea126f5b9446a63fb9a7f1f3d0f60fc6af54e481ea151d0c0df3a`。

新 NPZ 有 2,272 行：原 1,387 个设计状态加 885 个已曝光 fresh 状态。旧 2,241 行非标签数组逐字保持；只有第 1847、1948、2202 行的目标和来源标记从原 SUBMIT_1 改为已证明可行的 WAIT，其后按预定顺序追加 31 行。相对 BP4 的目标动作总变化数为 21，新增行中占 4。2,272 个 H49／合法 mask／固定终端字节键全部唯一，未发现 exact alias 冲突；这只排除了一个必要障碍，不证明共享线性可分或原 R4 预算内存在实际 F32 解。

原 RESULT SHA 为 `7614474f2f3a9c53860166ce64fcb74f7d368e96c2dfbd39db29cbf179ed03d7`；新数组 927,081 字节、SHA `03556e8d51d5df67fa319f4bd8ecfd14ce6985ecac2dbe6e1ddf4ca0431eb41a`。worker CPU 1.673531434 秒、wall 2.237656059 秒；含启动区间 CPU 1.811687668 秒、wall 2.680738685 秒，RSS 89,224 KiB。新增 DP、Boolean、support traversal、优化、梯度、世界、权重候选及 HIA native 均为 0。

完整原档 43 成员／42 内容项逐 SHA 校验，固定版本取回的 17 个成功块及 7 次 SSH255 失败全部保留，没有重启科学执行。完整保全为 [Hepta_Forced_WAIT31_HCapture_Merge2272_Complete_Verified_Evidence_20261218.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-fa451e89b06481918f0e8d14b66aa7d1_8da960a3c0b48191a74898256d846263&account_id=personal)，1,140,323 字节、SHA `99b399d7a3e7c10dced7267bc31a391d210aec3e4027d81d43840645449bc3b5`。源码、协议、双份审阅、原结果及成本见 `qualification/wsp_closed31_hcapture_merge2272_20261218_6016`；五份含真实数组的 NPZ 留在完整私有归档。

在这次输入冻结后，保持原固定终端与R4目标的凸候选构造和独立必要条件诊断已分别执行，结果如下。新目标有独立证明，旧目标证明继续保留；本次没有产生新的泛化证据。

### 8.19 新 2,272 行 QP 技术失败及保存矩阵诊断

唯一 HiGHS QP 在 147 变量、5,714 个可编辑比较上执行一次。单位 Hessian 装载与完整回读通过，但 run 返回 kError／kSolveError，value_valid、dual_valid 和 info.valid 均为 false。22.095671379 秒的 run 没有有效端点，返回的零目标及 −1 迭代数不能作为数学结果。整个 child CPU 38.070237 秒、wall 38.327725416 秒、RSS 174,832 KiB。原协议的条件 LP 未触发；新 checkpoint、Actor、DP 和 backward 均为 0。

随后一次只读结构诊断发现 2,984 个精确不同方向、1,365 组重复方向和 2,730 个冗余行，未发现相反方向的直接二行矛盾。一次数值 SVD 在声明阈值下给出秩 147、条件数约 2,617.49；这不构成精确秩、可行性或 HiGHS 内部错误原因的证明。诊断 child CPU 1.258252 秒、wall 1.270942121 秒，未重跑求解器。

QP 失败与旧 2,241／854 完整档案保全已推至 [hepta-private-ci a5b40114](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a5b40114b79d78ab6e3c904978b574442a699b2b)。QP 完整包 3,148,156 字节、87 成员，SHA c56456791955797398c34b0b3599aeee87d2c570ad8ea4eb57cc52b29d554ac0；原件与成本入口为 qualification/wsp_closed2272_convex_qp_failed_20261218_6016。保存矩阵诊断完整包 168,723 字节，SHA db2519b3085bf54c51a730e4bddfe93aed23604aef91b5f003747695625a0d41；入口为 qualification/wsp_closed2272_saved_matrix_diagnosis_20261218_6016。两者完整内容均经 Root 逐 SHA 核验。

### 8.20 新 2,272 行实际 F32 目标不可行，原输入独立复核通过

在 QP 技术失败后，另行冻结和静审了一次必要外域 LP。它保留原 2,272 行、H、Belief、标签与完整196维头到R的半径4，不加入正语义 margin；严格 argmax 比较放宽为弱关系，仅用于排除解。令 x=Q_F32−R_Q，扣除固定 Belief 偏移后的平方半径为15.992241744155061。满足真实动作的存储参数必须满足 Ax≥c 与 ‖x‖₂≤ρ。

唯一 HiGHS-ds Phase-I 运行找到99个正支持乘子。结论来自原 Fraction 系统：λ≥0，B=λᵀc，n=Aᵀλ，且 B−upper(ρ‖n‖₂)>0。B约0.012739126776506748，‖n‖₂²约2.3925146663875794e−29，球支撑上界约1.956059122927665e−14，严格分离余量约 **0.012739126776487187**。完整有理数均保存；使用的是实际F32参数必要条件与原binary64点积误差界，不是将保守充分域失败当作真实不可行。

Root独立校验器只用标准库、struct和Fraction，解析原BP4、R safetensors及927,081字节NPZ；不读worker编译的A/RHS，不导入worker、NumPy或SciPy。重建5,714个比较身份、1,814个固定终端条件、2,272行argmax、21个改标及99个正支持，得到相同有理数结果。CPU 0.444120029秒、wall 0.447856210秒、RSS 21,624KiB。v1因假设了无network.前缀的存储键而失败；v2只修复真实键名映射，原失败代码与回执保留。

LP本身596次迭代、run wall1.137259344秒；整个child CPU10.956838秒、wall12.259108608秒、RSS171,944KiB。新增QP、Actor、head、DP、backward、native、世界和checkpoint均为0，没有采用LP primal点。原QP条件LP仍记为未执行，本次诊断有独立协议。

99条支持涉及97个状态：59条来自design161、40条来自已曝光fresh128；84条保护BP4、15条改变动作。49条是WAIT↔READ，50条是WAIT/READ与SUBMIT比较，REPAIR法向量块为零。新增31行有5行进入支持，三个替换根未直接进入这组支持；它不是最小冲突核。使用同一λ、没有新搜索，得到任意有限F32 Q的必要半径界 ‖Q−R_Q‖₂≥27,640,825,112.22565。推导保留点积误差的半径依赖；不证明巨大半径处有解，也不建议扩大预算。法向量很小但非精确零，不能称任意实数半径无解。

15条改标支持中7条存在其它共同Q-safe动作且BP4原动作在其中：iid_17/state0、iid_25/state87、iid_60/state0、iid_43/state9、iid_49/state176、ood_51/state81、ood_51/state179。这七条是局部许可，不能直接替换；本节诊断时尚未重标或执行新DP。后续完整C_K检查及两处新Boolean结果见8.21。Belief-only也不能实现全部标签，因为它不改变WAIT与READ的相对顺序。联合Q/B或改变H会改变证明前提，须另建实际算术和价值合同。归因child CPU0.980918秒、wall1.019201秒，新solver／模型／DP为0；HIA静审明确为执行后复核。

完整LP为 [Hepta_Closed2272_Independent_Necessary_Outer_Proof_Complete_Evidence_20261218.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-a815136dcb78819193cad14d4203243d_8da960a3c0b48191a74898256d846263&account_id=personal)，2,805,569字节、62成员、SHA101e6f02bd0bd470b450f2758aa640cf2c5b8f5636bf2cd1388a87ce1d422a7a。独立复核为 [Hepta_Closed2272_Independent_Root_Verification_Originals_20261218.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-2edb703c0e808191ae6186f44e0dfc10_8da960a3c0b48191a74898256d846263&account_id=personal)，992,389字节、19成员、SHA3fea20bf8736698d5b2c0c15678a6b3c9d39e424318721f9b80d24190a02c7cb。归因为 [Hepta_Closed2272_Fixed99_Support_and_Radius_Diagnosis_20261218.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-0490816c30608191a2665e68fcbb9c02_8da960a3c0b48191a74898256d846263&account_id=personal)，2,207,723字节、42成员、SHA13ba31e8c76b1295aa783d0a666b72dacd32e316a36eeb23d620e56ff60e12dc。完整归档成员均经Root逐SHA核验。

### 8.21 两处原终止捷径已补全完整可存活后缀

原viability代码在完整C_K内已经优先保留BP4；这不是新发明的选择规则。七个局部可替换状态中，iid25/s87、iid43/s9、iid49/s176、ood51/s179在完整C_K内只能选原目标；ood51/s81虽允许WAIT或SUBMIT1，BP4的READ仍不在C_K。只有iid17和iid60此前用了ROOT_TERMINAL捷径，缺少完整后缀检查。

本次只对这两世界执行新的Boolean逆序扫描，完整原图要求i<child、tick逐步加1。两根的BP4 WAIT均确实属于C_K，按原规则构造后得到：

| 世界 | 原捷径根动作 | 新根动作 | 相对BP4唯一动作改变 | 每law根闭包 |
|---|---|---|---|---:|
| iid17 | SUBMIT0 | WAIT | state250：WAIT→SUBMIT1 | 9状态 |
| iid60 | SUBMIT1 | WAIT | state138：READ→WAIT | 9状态 |

两law在各图所有合法动作上的正支持相同，分别遍历后的闭包也相同。iid17为[0,4,17,43,101,205,250,251,369]；iid60为[0,4,18,62,138,282,581,582,583]。所选动作的保存包络优势均非负，完整闭包可继承有限DAG归纳下的逐law下界。没有计算新根数值，也不保证任意切换law的混合回报。

实际新增2次Boolean DP、1010状态更新、1378动作测试和686后继测试，校验4张法则图/2276边；构造两条完整policy/1010个uint8词。执行CPU0.639920632秒、wall1.238690471秒、RSS26724KiB。Actor、head、H、value DP、solver、backward、native、新世界、随机数和权重写入均为0。

在该Boolean步骤完成时，根H已有原件，另外16行尚缺；其后已完成捕取，见8.23。旧99支持中row3980和row5117分别使用这两个根的terminal≥WAIT比较，乘子严格为正；新标签改为WAIT后，不能原样沿用该分离见证。它不证明新目标可行，也不推翻原2272固定目标的不可行结论。新2288版本已保留其余保护合同，替换两根标签并追加16行原Actor的真实H；共享Q可行性尚待新问题检验。

RESULT SHA6560332d81f4fbc5d5e2bdb441c6ee91a2ef111fc1dc52768358f0f3e5948440，policy freeze SHAd1612ca90fe14fbe5fa4307063a440de5b6e1585d0f73d428835514ad0e5b0ea。完整[Hepta_Complete_Two_Root_CK_All_Evidence_20261218.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-f9583200ef308191998ae53b27d9a658_8da960a3c0b48191a74898256d846263&account_id=personal)为533,833字节、42成员、SHAb651464216707c5b946ca85f05e944ecfa2b719bdcaa0f09bd571b00d4d7a4e4。Root逐成员核验；源码、完整执行和成本已[推到33585f9d](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/33585f9d7167aeec8cd757942ee1ca1755542283)，入口qualification/wsp_complete2_ck_20261218_6016。

### 8.22 Joint Q147+B49的解析编辑合同

完整推导见[Hepta_Joint_QB_Convex_Contracts_and_Closed_Action_Sets_20261218_ZH.md](https://chatgpt.com/library?file_id=libfile_fde3_f-2f4d3ceefa0081918fdb052e7110fc59_8da960a3c0b48191a74898256d846263&account_id=personal)，18,341字节、SHA121c40f752b30bced3cea030dcf0d0c230d10bece9dc153628da300fef16e380；与上述提交一并发布在qualification/wsp_joint_qb_contracts_20261218_6016。

实际terminal为±(2p−1)，p=1/(1+np.exp(−clip(hB,−700,700)))。在向内RN32的全196维R4球内，用原参数范数和|h|≤1可证明实际logit绝对值≤36.458143241<37，故clip不触发。这里没有执行新head或exp。NumPy实际DOUBLE exp分派仍缺全域误差资格；同版本、FE_TONEAREST或抽样相等均不能代替该前提。

对理想f(z)=tanh(z/2)，|f′|≤1/2，|f″|≤1/(3√3)<1/5，因而在冻结展开点ζ可用二次余项±(hB−ζ)²/10构造凹下界和凸上界。加入参考系数有理区间、RN32误差、γ100点积误差、first-legal严格/弱关系和joint向内球，可形成条件凸QCQP/SOCP充分域。缺少实际exp误差界时，只把它用作明确标记的候选规划；仍可通过有限原Actor、实际参数预算和完整闭包验收一个冻结端点。当前没有执行joint solver或生成joint候选。

同一99支持的保存Fraction常量还给出旧2272标签的必要terminal移动：Σκ_s(t_new,s−t_BP4,s)≥0.01273912677648674。这个actual-terminal关系不要求exp正确舍入；将它进一步转为B参数距离则需要两端实现误差。把误差设为0所得约0.00429249只是条件值，不是当前实际np.exp已证下界。必要量只适用于旧标签，并不直接限制新的2288标签。

新增常量代入CPU0.003899670秒、wall0.005298174秒，无新乘子搜索、Actor、head、exp、DP或权重。证据包[Hepta_Joint_QB_Convex_Contracts_Research_Evidence_20261218.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-fba9aa78c0f0819193db1facb33bea7f_8da960a3c0b48191a74898256d846263&account_id=personal)为19,540字节、9成员/8内容、SHA413d5877957ec0ac80bb55fa0364430e8eb629da737f07d1bcee32ec9b004d60；Root全部逐SHA核验。

### 8.23 原16行隐藏表示补取与2,288行问题冻结

唯一执行使用原desktop虚拟环境、BP4参数、Actor AST和数值profile。16次Actor与16次原head各完成一次，被动截取16次tanh；80项q/belief/logit/mass/bank字段全部逐字匹配历史原件，16个first-legal动作相等。两个旧根没有重跑forward，复用原H并完成10项保存字段对账；输入前后44项重新核验，模型与解析物理模板未变。

新NPZ为933,616字节，SHA02713e60d9a4bad094adbb36e48ae9fbbb96b82d47694303e12f4c68434200cd。原2,272行的9个非标签数组前缀逐字保持，仅row1599和2043标签及source_policy字段改变；旧31行与此前三个根版本保留，新16行按固定顺序追加。相对BP4所需动作改变仍为21；精确H49/mask/fixed-terminal键共2,288个、0重复/0冲突，不据此推断共享Q可行。

RESULT SHA93eed023d65bf9284f0d6c6f55bf3160b0bcf4e25fd0fe833c179c29fdcca86a，merge freeze SHA6c38ac148091744c500e4ffb514ff7d169b0ed353af7f7d8a8976099125e4378。执行封套CPU2.24434495秒、wall5.495019334秒；进程总CPU2.267866281秒是更宽计量范围，不与前者相加；RSS87,736KiB。新增DP、solver、backward、权重候选及世界均0。下一必要外近似检查绑定新NPZ与标签，不直接复用原2,272行的不可行结论。

完整[Hepta_Complete_CK16_HCapture_Merge2288_All_Verified_Evidence_20261218.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-8b698bdfad748191960ae354c332718e_8da960a3c0b48191a74898256d846263&account_id=personal)为1,154,832字节、SHA52071b1b84afb0c20498a349feaae0960acafd198f6ef730897864596a5885e8。Root核验外层27份内容和内层47份原件，公开67份内容也逐SHA通过；四份NPZ留在私有完整包。归档控制通道首次unknown和读取失败已保留、按原key及offset对账，没有重跑科学步骤。

### 8.24 动作区域、可达性条件与精确搜索下界

新推导见[Hepta_Safe_Action_Cell_Search_and_Value_Gates_20261218_ZH.md](https://chatgpt.com/library?file_id=libfile_fde3_f-ba195f45ae64819199d6049ee3e52648_8da960a3c0b48191a74898256d846263&account_id=personal)。固定H/B的理想动作区域由严格/弱线性比较组成；first-argmax使部分边界开放。实际F32集合须由必要外近似与充分候选构造分别处理。C_K非负优势加完整闭包给每个固定规律的根价值下界，但只描述一个充分策略族。

不可行支持可形成含“状态被保护/可达且要求该动作”的条件切割。固定保护不能因不可达而关闭，上游改变导致支持状态离开闭包时也不能继续永久禁止旧标签组合。对父Q为p、预算中心r、d=p−r、x=q−p及外近似Ax≥b，任意λ≥0、μ≥0给修改代价下界D=λᵀb+μ(‖d‖²−ρ²)/2−‖Aᵀλ−μd‖²/[2(1+μ)]。该式由拉格朗日配方得到，不要求求解器收敛，有理见证可精确核验。充分内问题最优值不能作为实际大集合的剪枝下界。

推导已独立数学静审，明确实际势增量先逐路径相消，再用塔式法则得到期望优势；固定动作保护与固定规律价值保护分别处理。完整分支搜索器尚未实现，也未由本文产生新权重。原生KKT内问题证明与外域搜索下界具有不同绑定，不能互换。

### 8.25 新2,288行实际F32必要外域：完整原输入独立复核

预冻结的唯一必要外域LP实际完成，622次迭代、LP wall2.583秒。Worker CPU24.302秒、wall25.595秒；监督进程记录子CPU25.438秒、wall26.873秒。其浮点phase-I目标不是最终证明。程序从99条正支持构造有理数分离，涉及98个不同状态（53个design、45个fresh），包括新追加状态2275和2277。

把固定B剩余的Q147球写为 $\|q-r_Q\|\le\rho$，必要比较写为 $A(q-r_Q)\ge\beta$。对实际支持的非负有理数 $\lambda$，任一解都要求

$$
\lambda^\top\beta\le \rho\|A^\top\lambda\|_2.
$$

实际重建先证左侧为正，再用完全有理数平方比较排除这个条件，并用向外舍入给出约0.016144334986703028的严格正余量。这里的β已纳入原实际F32存储、固定B、完整196维距R半径4以及原head gamma100必要误差。99条支持足够，结论不依赖求解器返回status。

Root另外编写标准库独立验证器，直接解码原BP4/R safetensors、原2,288行NPZ和原LP乘子；没有读取编译后的RHS或调用原LP编译器。它重新构造5,760项可编辑比较、1,822项固定比较，复核2,288条保存动作与21处修改，再从原字节重建99条支持、固定B预算和严格分离不等式。实际唯一数学重建CPU0.784秒、wall0.816秒，0 solver、head、Actor、DP、backward或权重编辑。

独立验证器的首次启动错误传入了protocol SHA，在读取科学输入和创建执行目录之前被拒绝。原失败argv、旧protocol与显式修订完整保留；第二次使用实际文件SHA，只进行一次完整数学重建。它不是LP重试，也没有删除失败记录。

完整LP原件为 `Hepta_Frozen2288_Necessary_Outer_Complete_Evidence_20261220.private.zip`（3,882,774字节，SHA6132d881…3e980）；独立原输入包为 `Hepta_2288_Independent_Raw_Input_Verification_20261220.private.zip`（1,007,660字节，SHA5a9beedb…79644）。Git分别保存于 `qualification/wsp_closed2288_necessary_outer_20261220_6016` 和 `qualification/wsp_closed2288_independent_raw_review_20261220_6016`。

这个结果拒绝的是明确版本化的固定标签/H/B/半径问题。改变允许动作集、B或第一层以后必须建立新问题，不能把它泛化为“所有Hepta直接编辑不可能”。因此不再向同一固定Q目标追加优化迭代。

### 8.26 单隐藏单元的区间编辑与真实X85

对85→48→4 Actor只改一个隐藏单元的85权重和1偏置，令共享位移为 $u\in\mathbb R^{86}$。该单元在状态s的值是 $t_s=\tanh(a_{sk}+u^\top\bar x_s)$。其余单元及输出层固定时，每个动作分差都可写成

$$
F_s(t)=\alpha_s+\beta t+c\tanh((\gamma_s+\delta t)/2),\quad c\in\{-2,-1,0,1,2\}.
$$

非恒零未clip分差最多三个根。驻点至多两个，来自sech平方水平集；相切根、恒零比较和first-argmax的严格/非严格端点必须分别保留。对称clip的全局界也已补证：非零仿射斜率时导数只可能两次变号，零斜率时须保留外侧零平台。在理想tanh模型中，STOP与两个submit同时合法时，STOP条件强制B logit为零，可能产生单点等式。实际binary64实现要求共享概率字恰为1/2，不能直接推成logit等于零；其数值零平台见8.28。

允许动作集合的winner区间经artanh转换为同一u的线性条带或等式。固定区间分支及独立声明的第一层半径后，闭合非空分支上的最小范数问题严格凸。开放端点可能只有下确界；有限根数也不保证相切/精确等号可在任意有限数值预算内判定，未决必须保留UNKNOWN。选择神经元或分支仍非凸，条件分支最优不等于全局NDU最优。

实际BP4 Belief行的精确系数L1为8165863721/1073741824≈7.60505，小于700。因此固定这行、只改第一层的理想隐藏立方体不会触及clip。该静态结果没有调用模型。完整推导、独立审阅和STOP/clip补充证明见 `qualification/wsp_single_hidden_unit_intervals_20261220_6016`。

实际输入恢复没有重新计算解析representation：从原design/fresh证据中逐身份提取mass33与bank9的96,096个F64字，按原public43定义恢复2,288行X85；错误日期的fresh归档因世界输入身份不符已排除。唯一重构CPU4.773秒、wall11.703秒；X85为1,555,840字节，SHA68a8ce70…9abe；XBAR86为1,574,144字节，SHA8406b056…465e。world、state、mask和全局偏移均已对齐。

之后在明示冻结的当前NumPy/BLAS平台进行唯一2,288行GEMV+tanh，CPU2.919秒、wall3.008秒，0 head、完整Actor、DP、backward或候选。fresh901行的43,248个隐藏字全部匹配；design1387行中1326行有差异，共23,942字，最大绝对差精确为3/9007199254740992。独立标准库逐字重核耗CPU0.672秒、wall0.688秒，完整mask与统计一致。当前状态为MISMATCH_DO_NOT_ADOPT_RUNTIME，没有切换core type、调精度或重试。原H保持原身份。后续归档逐字核对确认：当前design的66,576个隐藏字与12月17日原design归档一致，而旧LP使用后续迁移导出的design H。该对应解释了比较对象的来源差别，不证明任意平台等价，也不能用近似相等替代动作边界的严格检查。

这一步完成了表示编辑所需的真实输入恢复和具体数值差异定位，尚未产生新的F32第一层候选。原Q147 KKT ABI也不能直接消费新的86维问题；新的行权重和偏置跨两个张量，需要共同验证及恢复。

### 8.27 固定终值聚合与50状态的实际末层方案

固定99条原正权重比较涉及98个状态：50条含terminal、49条仅含Q。Root的一次精确BigInt聚合得到50个非零终值状态系数，没有抵消；Σ|κ|=2226161016810831355/670238443635489024，Σλ=9223372036854761873/670238443635489024，λ未重新选择。聚合约3毫秒JS wall，新增H、head、terminal、LP及权重计算均为0；它不是实际终值反对称性测量。

原结果102012 B、SHA e50991845c24e52de9376bc9d2870cde2da2c3acdc03ca01961d6ac894da1f20，见 `qualification/wsp_fixed99_terminal_dependency_20261220_6016`。完整输入/源码/结果包已存Library。独立推导要求在当前H和明确Q误差前提下重建全部99条形式，使用固定50状态的实际terminal；新的严格分离式成立后，才能给出新的必要域排除。

50状态worker已通过Root全文审阅：只运行50次原4×48末层GEMV、50次原scalar sigmoid、100个独立terminal表达式，保存200个head字、50个概率字、300个score字及当前数值镜像。第一层、tanh、representation、完整Actor、DP与优化器均不执行。新profile核active FE_TONEAREST与实际单线程，不冒充旧平台。协议SHA f94051d2d85b0fa5e847c2f473653e6f24367e58e3f3c9bbeb9fd33438abf8cd保持不变。两个优先云provider的实际阻塞确认后，当前executor完成唯一有限读回：50 head/50 sigmoid/100 terminal、200+50+300原字完整保存；worker CPU1.933381963秒、wall2.000441189秒，child总CPU2.619056秒。300个score字中56个与旧保存值不同，46/50符合原请求label；后者只是固定支持子集观测，不是质量增益。before/after profile逐字相同，FE_TONEAREST与OpenBLAS实际1线程通过。完整39成员/38文件归档1049722 B、SHA ff447cf0168665803eabd51664391e8150a9a35975e12811044940a7d020728a已保存；Root核对550原字及全部38件恢复文件，未重跑head。

### 8.28 实际双终值、浮点零平台与STOP行空间障碍

原代码共享同一个p，分别计算1−2p和2p−1。在有限binary64、独立基本运算和最近偶数舍入下，两项数值严格互为相反数，零的符号位不必相反。两者同时为零当且仅当p的字恰为1/2，不等于理想线性logit必须为零。

进一步设e为实际exp输出、d=RN(1+e)、p=RN(1/d)。无需假设exp正确舍入，就能证明p=1/2当且仅当d=2，此时e只能是{1−2^-53,1,1+2^-52}三个binary64字。由这些字反推logit区间仍需实际exp误差资格。完整推导和独立静审见 `qualification/wsp_terminal_binary64_and_stop_rowspace_20261220_6016`。

在理想模型中，选STOP且两submit合法的状态给出H_S b=0。若一个严格submit目标的h_t属于STOP行的精确行空间，则h_t·b=0与目标严格正/负logit要求矛盾。这比H_S满列秩更弱，只需一条精确行空间见证，可能在联合求解前排除指定标签。随后一次固定原2288输入的完整条件扫描发现STOP且双terminal合法的行数为0，严格terminal比较1327项。S为空，故该行空间排除不适用于本集合；实际消元/矩阵映射/逆核验均为0，不因假设不成立换prime或扩样。worker CPU0.231586931秒，wall0.363514472秒；完整证据包884136 B、SHA a2f30cf24756e3e09ff5dcd917aaf05385c72c1d4669625c79bc66ad6e0ebacb。该理想障碍也不排除binary64量化零平台中的可执行参数。

### 8.29 多隐藏单元的全局动作差值上界

固定输出头、允许第一层变化时，理想动作差值为F(t)=α+βᵀt+c tanh((γ+δᵀt)/2)，t∈[−1,1]^m。固定z=δᵀt后，线性项最大值是分段仿射的连续背包问题。精确排序β_j/δ_j并保留δ_j=0贡献，得到每段支持线L(z)=r z+Σ|β_j−rδ_j|。最大值只需两端和有限驻点；端点、相切点、水平驻拐点和未决包围都保留。

O(m log m)指结构操作数，不是统一bit复杂度。固定数值预算内未决仍记UNKNOWN。全部48单元可变时，30个原始动作对的上界与状态无关；应用时仍须检查合法动作和实际数值误差。

17480 B完整推导SHA a84b0a109f5dc61175748be5e86f6e31b914db445ed9f4c7b6b26796e55c1ba0已审阅并保存。30-pair源码只解释BP4的196个输出头F32字，至多3次比率排序、144个驻点比例各32步包围，0模型forward/优化器/候选；协议SHA 9ffc922232bb12eed9e3192cf2fe0e7ae7134f7781fff6dfda4d9efcff3e2a2e。本版尚无30对数值结果，也未证明多个比较同时可行、共享第一层可实现或全局NDU最优。

### 8.30 联合Q147+B49的一次内域LP

15件原输入共1,301,399 B已全文审阅、独立静审并完整运输到普通home路径，没有按传输大小删状态或标签。联合196坐标用392变量表达绝对值，固定τ=1/20、η=1/4、2^-30比较余量，最多一次HiGHS dual-simplex、20秒solver上限；科学child仍为CPU45/46、wall60、AS1GiB。

球约束用2d0·δ+ηΣu≤(4−E)²−||d0||²构成充分内域，保留朝参考点内部移动的方向；mixed terminal使用严格Taylor余项，STOP和两submit合法时在理想模型中施加精确零条件。端点按RN32写回后，用精确有理数/有向tanh包围复核储存后R4、trust与指定理想比较。solver终止状态和端点后验资格分开记录；内域失败不等于全部可执行参数不可行。

完整源码见 `qualification/wsp_jointqb_single_inner_lp_preparation_20261220_6016`，协议SHA 8d5eca2894f7166c4ac20080f1f575ac0d37b4e74d4aedba44ebd20ce82b324d。14:44:58 UTC普通Colab plan已实际PLANNED，digest5af5f5082ca879d19599ea54a0102f8535f83c68cdd68fc1a065b8f64a3e650b，正常选择qiqian；三账号当时均ready、0 active runtime。该方法是独立于单单元筛查的新数学问题，不是重放其未知请求。原正常execute后续已实际allocate/bind/submit_local；stage记录ConnectionError，IOPub完整178 B显示private_inputs_claimed=true、scientific_child_started=false，未出现archive_whole_bytes_verified事件。原完整来源顺序表明科学wrapper未dispatch；collect仍REMOTE_COMPLETION_UNCONFIRMED，正常manage reconcile为FIXED_RUNTIME_NOT_FOUND，原状态保留RECONCILIATION_REQUIRED。初次误带--json在argv解析即退出2；仅删除该非法flag后按同science key/plan重启controller，未产生第二科学任务。没有该LP端点或科学结果，若未来有端点仍须实际Actor与原质量门。

### 8.31 并行R3解析射线：原交付恢复与实际含义

另一条并行研究线的R3原公开16文件、96,248 B已恢复并推回当前研究分支。Root重新读取交付状态、聚合结果与原解析证明；负责人记录完整私有23,396,976 B包已存Library，SHA36b37500c7bd5ac54b82895366613cc4b5afe485d5cd16dc7abad9941d5cd51f。Root本轮未另下载整个私有包，公开读取与负责人保存声明分别归因。

R3在已曝光33世界/13,452状态中，把196个binary64头的改动范数0.10591779845933509降至0.10584605417884294，下降0.0677358117%；计入预存第一层改动后全网络范数下降0.00298843648%。196个字改变，reference动作0改变，26,904个状态-law价值全部相同，新增NDU收益为0。它证明更小改动的可行性，没有产生新质量增益。

方向继承早先失败SLSQP的解析Jacobian来源，不能称整个研究链全程无梯度。独立OOS、当前Pocket4对应、等总成本训练和全局最优仍未闭合。原入口 `qualification/wsp_joint196_r3_original_delivery_20261220`；旧离线失败记录保留。

### 8.32 终端共同分量与一次可判定的动作合同

原终端分数(-s,s)且STOP=0时，两submit均合法的状态若要求STOP有m>0余量，就需0≥−s+m及0≥s+m，相加矛盾。只要这个输出公式不变，即使联合修改body和全部Belief权重，也不能解除这一指定余量障碍。

新增共同偏移c后，终端为(-s−c,s−c)，可在相对两终端上形成|s|≤c−m的STOP带；完整动作仍需比较continuation。冻结各状态分数、合法mask、目标及余量后，非终端目标对终端形成c下界，终端目标对非终端形成c上界，同组比较不受c影响。因此完整合同可精确化为[L,U]与所有不受c影响的检查，闭实数区间的最小平方改动是投影，不需要网格或梯度。零margin优先顺序可能产生开端点；F32交集可能为空，离散最近点也可能不唯一。

该共同自由度不在原196头中，必须作为明确的结构消融，而非伪称原checkpoint纯参数补丁。c若只是分数校正，原NDU环境和费用保持固定；不能凭空增加费用以制造收益。完整推导10626 B、SHA85d82c4ff9214358781f1af44eb6fe8decf4f8e3b80ba6c4b49234652e5a8195，独立静审通过并吸收措辞澄清。原生HIA精确区间编译器完整源码已推hepta-runtime 65137cbd9709cf0bdfb6d4ab65edd4539a48ee10，见9.3；尚无新参数或质量结果。STOP结构命题不能解释本轮2288集合，因为8.28的实际前提检查为0行。

### 8.33 当前H下的显式数值误差预算

为避免将旧平台gamma100直接移给新运行时，后续复核保持原99个正乘子，只使用当前保存H与固定50状态的实测终值。令n=ΣλA、T0=−Σλd−n·r；任何原R4球内可行Q必须有T0−ΣλE≤ρ||n||。严格排除可由精确有理数的ν>0及ν²>ρ²||n||²检验。

若U为球支持的有理上界且M=T0−U>0，则WQ εQ+WT εT<M足以保留分离。这里WQ、WT是原比较中Q和终端误差的乘子权重；它公布当前结论需要的实现误差容限，而不假称只测BP4一个点就证明全部候选误差。重新计算H的完整Actor还需把表示差异计入误差，固定H末层结果不覆盖它。

纯推导7146 B、SHA05872e54fd39319ff7c9d0d5523b9960a54f1eaab0a51f59fde124fa987c2cda及13227 B独立程序经全文静审后，已完成唯一实际有理数重建。17输入共1350763 B；原5760比较顺序/marginals逐字核、99正支持/98状态/50实际终值不变，没有新lambda选择、LP、head或参数。

结果T0≈0.016144334989518692，球支撑有理上界≈4.203479732627349e−14，M≈0.016144334989476657；WQ≈24.20121258475633、WT≈3.3214463269754413。若εT=0，统一Q误差充分阈值M/WQ≈0.0006670878549137462。所有判断采用保存的精确有理数，十进制只是显示。worker CPU0.634492668秒、wall1.282670769秒、maxRSS23168KiB；RESULT77842 B、SHA53bb76334920ee3f525b2e1264433599024f5fd57904cc565b341b5a70c7eabd。

完整28成员归档977350 B、SHA25aef6964a4621b7e60c5d681cb697922038dc1f331dd369bf1478d9c60febde已存Library。reference-score松弛已排除，actual_FP_domain_exclusion_admitted仍false；具体全部候选数值误差资格、完整Actor及NDU仍须分别验证。

### 8.34 已验证HIA顺序头的全部F32候选排除

8.33公布了数值误差容限，本节把它与已经资格化的顺序48项加bias内核绑定。该内核将49个F32参数精确扩为F64，执行48次F64乘法、48次顺序累加及1次bias加法；每个primitive设MXCSR=0x1f80并恢复原环境，STOP和terminal保存字直接复制。这里只证明固定保存H和固定终端的算术合同，不把它扩展到当前BLAS运算树或完整Actor重算。

令u=2^-53、η=2^-1075。对不溢出的RNE运算保留绝对下溢项 |RN(z)−z|≤u|z|+η，不能在近零处只用相对误差。原R三个Q行147个F32字的最大绝对值为m=11479061/33554432≈0.34210267663002014。原完整头R4球蕴含每个Q坐标相对R至多4，因此对全部候选统一有Smax=49(m+4)=7139142661/33554432。由97个舍入操作的有限展开，可取保守界

\[
\epsilon_Q=\frac{100}{2^{53}-100}S_{\max}
+\frac{100\,2^{-1075}}{1-100\,2^{-53}}
\approx2.362144159771799\times10^{-12}.
\]

保存终端直接复制，故此合同中εT=0。复用原99正乘子和已保存法向量，没有重选λ、重新归一化、LP或模型计算。全部109,824个当前H字、50行固定终端和147个原R_Q字通过范围及身份检查。WQ εQ≈5.7166752966477925e−11，M−WQ εQ≈0.016144334932309906>0；另一项ν>0及ν²>ρ²||n||²也以精确有理数成立。前一个条件一般更强，未把两个条件写成普遍等价。

因此，**当前保存H、固定BP4 Belief、原R4参数预算及这组指定动作，在该HIA顺序头合同下对全部允许的F32 Q147不可实现。** 99比较仅涉及98状态；证明逐行成立，不要求在原2048单批上限中放入2288行。它不排除其他安全动作选择，也不排除修改Belief或表示后的解。

唯一实际检查exit0，31完整输入1,542,512 B前后不变。worker CPU0.585775533秒、wall8.968816057秒、RSS14592KiB；这是worker计量，不是完整系统耗时。RESULT5983 B、SHA01b3254b192c7255a30423ae062dbd9c7b77a666e612f5e87172f00e74fdf63c。独立全文静审7992 B、SHAbf6c0c165abcde92d629647938a2381316d7f6cc494bd7ec681005bcb2a5b0c3；执行前源包和执行后44成员完整原件均已保存Library，实际包1,021,071 B、SHA2aae56bf71d4b386d654e046ad46781c3270ea392d50bc3aa236e02f3176bef9，Library标识libfile_fde3_f-91619aa6052881919fbab9386d0652ec_8da960a3c0b48191a74898256d846263。此次模型、head、Actor、DP、LP、native、编译、训练和参数修改均为0。旧141次原生资格未重跑，整套编译器的通用refinement证明也未被该结果替代。

### 8.35 实际50状态的共同终端偏移精确失败

本次只使用8.27既已保存的50状态实际Q6、合法mask、原目标及tie规则；冻结的正确消融族为q4/q5同时减c，Q1–3及STOP保持。早先把Q1–3加c的准备v1在任何科学执行前作废，保留其源与更正，实际唯一运行是v2。

完整190比较中有48个下界、70个上界和72个不依赖c的比较。72个独立比较全通过，每个状态各自的区间非空，但全部50状态的全局交集为空。最紧下界为状态2117、目标2对5的闭端点：

\[
L=\frac{1334318863043599}{72057594037927936}
\approx0.018517394049283306.
\]

最紧上界为状态2263、目标5对2的开端点：

\[
U=-\frac{3204845984023333}{18014398509481984}
\approx-0.177904690092008544.
\]

L>U由精确有理数判定，190比较全部扫描后才确定来源，不是事后只挑两个状态。结论是该固定分数参考族不存在任何实数全局c，因而其F32子集也为空；它不直接等同于带额外实际浮点减法的新Actor合同，也不是所有状态相关终端修改的不可行证明。

唯一worker CPU0.041131368秒、wall0.045598651秒；child累计CPU0.363025秒、supervisor wall0.551051288秒。模型/H/head/sigmoid/DP/LP/参数修改/原生调用均为0。RESULT168097 B、SHA2ffea49864e1e9cf504eafb31706b88ce7362609509cff1d23a7842a49aeead6，保留逐比较结果和端点来源。27成员完整包76497 B、SHA93cda8be466c70f28b3a76d3dd1f94b120a9a12d5b6589bb8333ae602b9439ea，Library标识libfile_fde3_f-4b4377afe45481918fa59811f20de6e5_8da960a3c0b48191a74898256d846263。下一项原参数消融转向Belief49，而非继续拟合同一个全局c。

### 8.36 并行Q147增益的后续成功验证与原件恢复

本轮先读取同分支e180a6f7063160902e02c473deb513ae481bed8b：另一套33世界、固定R3 Belief、原parent半径4和安全动作/路径合同上的单次Q147最小L∞ LP在947迭代后取得数值候选，但原精确门90秒超时，accepted=false。随后新提交7ef0164f47af64e782f73bbe61e1f8a698cd4d8d对同一已保存点建立独立验证事件，原LP未重跑、候选未改变、旧失败及其成本不变。这不是本报告2288固定标签问题，不能互相替换或声称推翻8.34。

后续事件的36,364项原精确约束全部通过：19,959比较、16,404 Belief trust及1个parent半径门，负约束0。原Actor执行13,452状态，原支付/转移下两种law的66次完整DAG核对26,904状态价值。实际仅7个动作改变；bank、Belief、logit、mass和terminal_q变化字数全为0。相对reference/R3，20个state-law值提高、26,884个相同、0个下降；66个root-law值中2个提高、64个相同。选定根增量精确为900719925474099/72057594037927936，约0.0125。

相对parent为620个状态值提高、其余相同，18个根提高；相对v1仍有32个状态值下降，不能称全面支配全部历史端点。候选相对R3的头L2改动约0.00192247005358249，原147个Q字被直接修改，49个Belief及其他字段保持。这个固定设计上的新增收益可以归因于Q-only编辑，但并非最小L∞或全局NDU最优证明，也没有本候选的新鲜模拟、匹配总成本训练对照或Pocket4未来收益结果。

后续验证wall183.268304885秒、CPU111.904401607秒；其中原exact104.605123346秒、Actor/DAG61.500321105秒。该事件0优化器、0新候选、0反传、0新世界/种子。原LP137.272825322秒与更早失败/SLSQP/R3成本全部保留，累计相关科学wall756.851031525秒；不能将整个历史说成无梯度。

Git后补报告明确是重述，Root没有仅凭重述采纳：已从Library恢复原完整7,270,540 B包，SHA2a8f821d18ba3a3955e61590e2195c5286a78257c7cda273dc0e9d27b1c2b820，标识libfile_fde3_f-96d66f26bc38819186c186dad6d6b058_8da960a3c0b48191a74898256d846263。148成员按146项原manifest、独立绑定的原准备ZIP和manifest自身完整核CRC/SHA；原RESULT6836 B、SHA3fe8efaef46f0dd7481bbb1350fe3cca1d2f52ea67bf3fdc441f7d788dc48bb7与已发布身份一致。Root还读取原EXACT_CHECK与完整REPLAY记录，逐件读取33世界摘要重算聚合计数，与原RESULT全部相同。此复核没有重算模型、DP、精确约束或LP。

恢复时两次只读元数据解析错误分别为把dict误按list切片、误认为manifest含147件；实际为146件加独立准备ZIP和manifest。错误和更正都留在ROOT_RETAINED_BYTES_REVIEW.json，不影响原科学结果。完整原RESULT与复核程序将随本批提交，原模型和私有依赖仍由Library原件提供。

后续4f8675fdf66eabc9362f96b2a910278fe9adc371对保存值重计数进一步明确：20个state-law是10个独立状态，分布于5个世界；2个root-law属于同1个世界，其余32个世界的根不变。该只读审计核对26904对保存有理值，新增模型/DP0，单列CPU3.426725289秒、wall6.460690753秒。十事件记录wall十进制和为756.851031524998689秒；LP加独立验证为320.54113020699878秒。R1/R2完整进程树CPU缺失不记为零，早期训练、准备、恢复及发布不在该合计中。来源见[逐世界与成本核对](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f8675fdf66eabc9362f96b2a910278fe9adc371/qualification/wsp_q147_fixed_point_validation_20261220_4e1f_r1/WORLD_AND_COST_ACCOUNTING_ZH.md)。

### 8.37 实际BP4的30个动作对均有严格正隐藏状态见证

在执行原高精度全局上界扫描前，新增廉价解析筛查：把有序动作差写为F(h)=α+β·h+c tanh((γ+δ·h)/2)，只解码实际BP4头的196个F32字，在开立方体h∈(-1,1)^48构造见证。纯线性用L1支持值，混合项用|tanh|≤1，纯terminal用tanh(a/2)≥a/(2+a)>0；有理ε缩进保证见证不是仅位于不可达的边界。

唯一检查exit0，30对全部严格正：12线性、6纯terminal、12混合。最小下界7854425545/12149392841，来自(0,4)与(5,0)。因此正确的全局单比较最大值上界必大于零，原30-pair高精度扫描不能为当前零阈值排除提供证据，无需为此运行。不同动作对可以使用不同h；这不证明同时获胜、共享参数或实际隐藏可达性，正余量问题也未解决。

worker算术CPU0.043659548秒、wall0.143242670秒、RSS10880 KiB，启动成本未计在内部时间中。30项精确下界构造外，模型/head/Actor/DP/native/超越函数/优化器/新候选0。RESULT53552 B、SHAe84c5fb065c779c18d4d2a5ae2e5e46b15a9afc69fd5288a82b5952baa1690d0；19成员完整包42428 B、SHAf7ed564b3a1e18a38847a45be1cf99c596ad32490659c9ea284b5cb9dd44aa89，Library libfile_fde3_f-98674e221e808191b4f4834ddcfbea54_8da960a3c0b48191a74898256d846263。原高精度worker仍未运行。

### 8.38 同50状态的Belief点态区间通过

固定同50状态的实际q0..3、mask、label及原身份，独立放宽p∈[0,1]，理想q4=1−2p、q5=2p−1。A+Bp比较按小索引优先保留严格端点，保存binary64字精确转为有理数。唯一检查完成190比较：80下界、64上界、46独立比较；独立失败0，50个点态区间都非空，必须改变原terminal符号的行0。

四个原失配状态的当前p均在所需区间之外：2117/target2须降低p，2203/target1须提高p，2263和2277的target5须超过开下端点。点态放宽因此未排除Belief，下一问题是同一B49能否同时实现这些要求，包含原预算、完整2288以及实际FP。

worker CPU0.027826433秒、wall0.033700372秒、RSS13672 KiB；child总CPU0.169114秒，supervisor wall0.300904291秒。9输入283880 B前后相同，模型/head/H/exp/logit/LP/DP/训练/参数修改均0。RESULT234626 B、SHAceee2164d2e67526a9147c7994885b503374f8409164299ed4b4b823b3ae6ab9，key wsp601614-belief50-pointwise-20261220-v1；actual_FP排除及shared_B49资格保持false。

原实际完整33成员包93944 B、SHA017126a9037de5f04e92e9d6496dec04a25f51a233156fded392216bc8dd1d9d已保全Library libfile_fde3_f-e4b3c06885448191b3b2772179a8f858_8da960a3c0b48191a74898256d846263，包含原9输入、结果、源和唯一执行回执。

### 8.39 状态相关Belief方向的无反传推导

原保存区间中2277要求p>10079965461623701/18014398509481984，2117要求p≤79476484504182513/144115188075855872；正间隔δ=1163239188807095/144115188075855872，原保存p顺序却相反。故任何非降g(p_saved)都不可能完成这两行；扩展到g(z_saved)须单独核原logit顺序。

固定理想隐藏表示、d=h2277−h2117时，共享bias在两状态差中消去。由sigmoid导数≤1/4，必须有d·Δb>4δ−d·b0。右端R>0时给出||Δb||2>R/||d||2及||Δb||∞>R/||d||1；d=0而目标分离则固定表示下不可实现。单个闭合方向约束的最小L2投影为max(0,τ−d·b0)d/||d||2²，作为候选方向而非完整动作或价值通过。开放边界的下确界不能冒称已达到的最优点。

固定Q的理想B49也可转为带开闭端点的线性logit区间，有理包含界由2幂范围缩减及atanh级数给出充分内域/必要外域。此处仅推导，未进行新H点积、LP或编辑；原BLAS logit差不能无误差替代精确d·b0。独立静审已确认方向、范数和级数尾界；现稿明确bias结论需要绑定精确点积方向，线性logit等价限定未clip参考族或额外限制preclip范围。修订稿7980 B、SHA8eb8dda8991e22b739e854605ee250da7d9e8de251a3f8c30ffeb796dff2c861保存在Library libfile_fde3_f-4820584aab948191b0ea900c4a18bcb8_8da960a3c0b48191a74898256d846263。

### 8.40 保存logit上的整个非降校准族已被排除

事前冻结2277→2117比较对并扫描全部50保存logit，唯一检查exit0。50个z互异，50个精确前缀区间检查中10个存在严格反向冲突；整个非降p=f(z_saved)参考族不可行，也排除了理想正temperature加bias子族。预注册对原字确认z2277=311113777184021/9007199254740992<z2117=2199162337331199/9007199254740992，而所需概率顺序相反、严格间隔δ同8.39。

此诊断读取原OUT4和已完成的Belief50区间，原190动作比较未重算；模型/H/head/exp/logit/LP/DP/候选0。RESULT162923 B、SHA01daaa26b6c3381908bd06b2cdd64bbeb061462c591b3d7c77cd9023401e985e，worker CPU0.040545875秒、wall0.061193762秒；child总CPU0.241116秒、supervisor wall0.643100401秒。全部排序/组/10冲突及原64位字保留，输入前后不变。

这把下一步明确转到状态相关B权重、表示或可选安全动作，继续调单调温度/偏置不能满足当前固定目标。它不排除任意非单调标量函数，也不直接排除全F32权重/实际FP；shared49、完整2288、NDU及OOS资格保持false。完整33成员包89422 B、SHA1a512ba97df97b4388590fe8e5e0b5020e4291d18aa7b8f634ca1c06e9652d91保全Library libfile_fde3_f-0fd9c62537988191a0120e8804cd0620_8da960a3c0b48191a74898256d846263。

### 8.41 成功Q147点的唯一F32舍入未通过原精确门

并行分支22dac151在已知F64成功点之后新增一次表征消融：固定原33世界、R3 Belief和全部非Q字段，将147个绝对Q参数各作一次精确整数RN-even到F32，再精确提升为F64。147字均改变；原F64 gzip SHA326b49f09f9703e3d15744550abaa09258159da21b1cbb47934777b201d49588不变，新点SHA363b5d0903746b9d334eb6185ceb944c1cb5a26e840e9e7b137369ad0586a690。该事件不进入当前fresh四臂，也未读取fresh结果选择方法。

原36,364条精确门完成：19,959比较中7条为负，其中6条旧比较、1条路径比较；16,404条trust和原半径4通过。最大单参数舍入绝对误差为154484141/18014398509481984，约8.5755925139e-9；原F64点全局最小比较余量约1.4551729171e-11，舍入点全局最小余量约−1.3127269403e-8。这两个最小值不保证同一约束行，参数误差也不是比较误差。

原冻结规则据此拒绝唯一候选，Actor=0、DP=0、LP/SLSQP=0、backward/训练=0，无第二候选。没有测得舍入点实际回报下降；充分比较失败不等于所有F32点不可行，也不能与8.34的固定BP4/H/2288目标排除混用。即便原门通过，也仅是F32可表示参数在原F64执行合同下的资格，不自动成为原生F32 kernel结果。

实际主事件CPU39.531359471秒、wall42.660242134秒，精确门阶段wall36.680876572秒；退出2为预期拒绝，未超时。既有十事件wall756.851031524998689秒加本次成为799.511273658998109秒，准备/恢复/审阅/传输成本另记。原RESULT6502 B、SHAbbec33db099d566e7eb21f3e234c469dd71775f9e98263b90bba8493dea65887；原报告与白名单源见[22dac151舍入消融](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/22dac151ddfcbac6c9afe0ccd9c0042fb621484f/qualification/wsp_q147_f32_rounding_20261220_4e1f_r1)。该结果加强9.5的dtype约束：原F64身份应直接绑定原生F64路径；若另研究F32，需要在构造候选时为全部比较及半径预留量化余量，并以新冻结协议验证。

### 8.42 将量化格式与执行误差纳入权重规划

根完成了一般量化稳健条件推导及独立静审。固定盒B=∏[l_j,u_j]，M_j=max(|l_j|,|u_j|)≤最大有限F32；非零M的RN32误差界为δ_j=2^max(floor(log2 M_j)−24,−150)，M=0时δ=0。对固定H/B后的仿射行a_i·x≥b_i，令ρ_i=Σ|a_ij|δ_j；精确满足a_i·x≥b_i+ρ_i+τ_i即可保证a_i·RN32(x)≥b_i+τ_i。严格tie行需τ_i>0。完整半径可用逐坐标距离上界加δ后的平方和收紧，或以变量t引入二阶锥条件；后者不再是LP。

执行误差ε_i必须覆盖RN32(B)或扩张盒∏[l_j−δ_j,u_j+δ_j]；只在未扩张B上证明后直接套用可能无效。加入ρ_i+ε_i+τ_i给出实际比较的充分余量。数值LP状态与单点BLAS实测差分别不能代替精确规划前提和全域执行界，保守内域失败也不排除全部F32。原稿、修订与独立审阅均保留；本推导未执行新LP、候选或head。

完整稿Hepta_Quantization_Robust_Weight_Planning_20261220_ZH.md，11,530 B、SHAcf2942b649bcf9af72463fe5de1bef41fd032b2b24d0cb653943d18830c883f8，Library libfile_fde3_f-ede5d31edbc0819181f847ad166ba6f7_8da960a3c0b48191a74898256d846263 v2。独立审阅5,101 B、SHAe5febe4c3d9fafbc15c91947b6aeac2adac69eee915f99a5ea496a8c0ca83095，Library libfile_fde3_f-2ac344b34d6881918991cc060efec220_8da960a3c0b48191a74898256d846263。

### 8.43 量化稳健LP实际保留原F64设计收益

[87928fb量化稳健构造](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/87928fb77bf39317b7ffb37c2059b89ae47bed71/qualification/wsp_q147_quantization_robust_lp_20261220_4e1f_r1)固定原R3 Belief、上游、33世界与16条路径比较，为全部19,959比较加入事前域舍入界，并向内收紧原parent半径4的球内盒。一次HiGHS dual simplex、931次迭代；147坐标各作一次整数RN-even、独立邻格检查和F64精确提升，形成唯一完整模型162,025 B、SHA57645267cdc92df5504804a9bfde44fe4debc46688fd70a45c58b8c591624156。B49及全部非Q字段与R3不变。

原19,959比较、16,404 trust和1半径共36,364条精确门全部通过，最小比较余量约2.0375786177162284e−7。13,452次原F64 Actor和66个law DAG随后通过：reference的20个state-law改善、26,884不变、0下降；两个改善root-law属于同一世界，根增量仍为900719925474099/72057594037927936。相对v1仍有32个state-law下降。只读保存输出比较确认全部13,452动作及26,904精确价值与旧F64成功点相同，因此保留旧收益，没有增加新的收益提升。

147个域界在返回前固定，133个δ=2^-26、14个δ=2^-25；11,094个常数比较精确处理，实际LP为9,159×148。未舍入点全部稳健行的精确验收字段仍false，6条浮点收紧残差为负但在冻结2^-42数值门内。成功依据是舍入后模型的原exact和Actor/DAG，不能把数值Optimal解释成精确全局NDU最优。本点在该次构造时未进入已冻结fresh四臂、未读Fresh16；随后9.9完成原生顺序头迁移，8.47恢复同候选的五臂新Fresh16实际结果。它不改变8.34不同BP4/H/2288目标的不可行结论。

主事件CPU30.856872438秒、wall31.48281064999901秒；监督器wall31.814271897秒包含主事件。LP阶段约1.59220秒，原exact约13.80125秒，Actor/DAG约5.12741秒。此前11事件wall799.511273658998109秒累加为830.994084308997119秒；另加设计诊断及保存输出比较为832.03551543699723196秒。这不是全项目成本或匹配训练的速度优势。

根恢复186成员私包并核对184份manifest文件、原DISPATCH/RUN_STARTED与exit0终态，没有重复科学计算。原RESULT13,284 B、SHAc63b0baba60161009cb4cd472de1457b080036ceaa31657de9be8362e0846f05。完整包8,187,931 B、SHAae66811a96bcf1bbfb8f7f8ad34689584ef4bd9399de0a67d12c5f3d36a065a0，Library libfile_fde3_f-e4f406a3b67c81918843ef5a7273e634_8da960a3c0b48191a74898256d846263。旧F64成功、直接舍入失败与更早超时均保留。

### 8.44 原成功F64点的Fresh16四臂：根增量为零

独立只读审阅恢复完成包315成员及事前冻结包，314份manifest内容、68份预执行内容、11源码、47输入及四端点全部匹配。四臂为parent、reference、R3和已独立验收的F64点SHA326b49f09f9703e3d15744550abaa09258159da21b1cbb47934777b201d49588，未包含8.43新量化点。16新模拟世界为IID/OOD各8，物理签名与冻结4,080历史签名及彼此不重合；不是6,197个独立样本。learned/independent两law共享世界，也不能当成两倍独立样本。

accepted_lp相对reference和R3全部32个world-law根差精确0；仅一个OOD世界的一个动作变化，两处状态在两law下各增45035996273705/4503599627370496，约0.01。四条相关state-law正值不能当四个独立成功。reference/R3/accepted_lp三编辑端点的所有根效用相同。

| 域／law | 编辑臂相对parent平均根差 | 正／负／平世界 |
| --- | ---: | ---: |
| IID learned | −0.048320486593 | 1／2／5 |
| IID independent | −0.044610664114 | 1／2／5 |
| OOD learned | +0.004236880998 | 2／0／6 |
| OOD independent | +0.005540177572 | 2／0／6 |

OOD两law各仍有10个非根状态相对parent退化。没有预声明部署混合权重或显著性检验，此处不任意合并域或追加选择性p值。原quality_admission=false保持；本次没有匹配新训练臂，也不能证明总体根收益优势、原生部署或未来市场收益。

原四臂24,788次Actor、128次策略value pass、49,576状态更新和预声明差值分析均有COMPLETE exit0原件。两原total字段相加CPU22.491657714秒、wall31.980828120秒；较晚component之和22.520089883秒的0.028432169秒差由源码采样顺序解释，原数字未改。此次审阅只核64份NPZ、保存argmax和有理值，CPU2.780055309秒、wall2.807520310秒，新增Actor/DP/RNG/优化器0。结果仅交root，当前其他候选构造未据此调参。

完整审阅包6,643,262 B（含两原ZIP），Library libfile_fde3_f-3781096db9808191bc209b26439487f6_8da960a3c0b48191a74898256d846263；报告10,407 B、SHA94160d345188c708e74796d51a500869022b2da02e3df149341031164c306d02，Library libfile_fde3_f-16f1475d45688191856a462ba58f8176_8da960a3c0b48191a74898256d846263。根已全文阅读报告；完整值、协议、旧成本及独立逐成员核对入口保留在报告与审计源码中。

### 8.45 状态相关B49：唯一F32候选及真实50状态验证

在8.38的50个点态Belief可行区间上，把共享Belief logit写成固定H的49维线性形式，并把区间端点转换为有理数logit包络。使用同一原R4约束和冻结浮点保留余量，一次正常Colab LP返回唯一候选，SHA为b980a64de159f9f6c1b7aaf4881d088c62a5e64599d76549b46f4b0950635feb，17,592字节。全部Q147与其他参数字节保持BP4，实际修改48个B权重和1个B偏置。

LP的196次迭代报告最优，数值目标0.25004681450912625；原未舍入求解向量有10条精确规划slack为负，all_exact_unrounded_planning_inequalities_passed=false保持，未宣称精确最优。唯一实际F32点则独立通过50个原理想区间与全196参数R4门：距R平方为653841012268334516341/295147905179352825856<16；距BP4的B49平方为4952076788925513931/2305843009213693952。它是可行候选的后验验证，不以求解器success替代科学检查。

随后同一冻结候选经正常Colab入口实际完成50次末层、clip、exp和sigmoid、100个Call/Put终值表达式及190项目标比较，50/50目标满足。200个Q0–Q3分数字与保存基线逐字相同。实际数值profile执行前后相同，但与旧基线profile不同，因此保留causal_quality_gain_under_matched_platform_claimed=false；不能把旧46/50与当前50/50写成严格配对因果增益。

LP本体CPU0.022797480秒、wall0.077650751秒；完整worker CPU1.037642107秒、wall1.193676989秒。50状态worker CPU0.667644304秒、wall2.587531491秒。这些是特定子任务成本，未包含研究、基线训练和全部系统成本，也未构成同预算训练速度对照。两项均各提交1次、正常collect并确认release，早期unknown／dispatcher错误通过原任务正常观察恢复，没有重投。

完整LP包Library为libfile_fde3_f-661d1abb19048191b4360cd0c2475b83_8da960a3c0b48191a74898256d846263；完整实际50包为libfile_fde3_f-5ca940d8e1d08191afc7ded18a2af4b5_8da960a3c0b48191a74898256d846263。代码与原标量结果见本次v29目录belief49_lp及belief49_actual50。后续8.48已完成同平台2,288行全保护集并发现86条回退，当前候选质量拒绝；根价值和独立环境并未由这50条已曝光目标替代。

### 8.46 从局部改善到根收益：首次到达与共同算子

对8.44已曝光Fresh16的world09原件进行一次有界机制核验：420个状态中仅状态96的动作由WAIT改为SUBMIT_1，状态37可沿后缀传播正增益，但两条原law下从根0首次到达状态96的概率均严格为0。6次首次到达概率传播、4次保存局部backup解释了局部改进与根值不变并存；没有重算Actor或完整价值DP。CPU0.096995323秒、wall0.100133870秒。完整机制包Library为libfile_fde3_f-3aad8ecf719881918b13974455319b91_8da960a3c0b48191a74898256d846263。

进一步推导共同单调算子下的停止敏感度。令D覆盖算子、law及边界值改变的全部状态，C为其余状态。若共同算子在线段上可由非负Jacobian平均M表示，则差值满足Δ_C=M_CC Δ_C+M_CD Δ_D；当谱半径ρ(M_CC)<1时，Δ_C=(I−M_CC)^{-1}M_CD Δ_D。DAG中的路径表达在首次到达D处停止，避免重复计入下游改善。正局部增益与正首次到达权重给出根严格改善的充分条件。

该条件不能仅靠动作差异集合实现：Belief改变law、Reset改变后继或NDU使用连续值时，动作不变仍可能改变算子。有限连续分段仿射情形需实际路径片段的非负梯度及行和条件；不能任意延拓分面。混合正负增益须分别使用到达权重上下界；初始分布变化另有(ρ′−ρ)^T V项。本文没有把这项条件性推导称为已验证的全局NDU改进。

完整推导为NDU_STOPPED_SENSITIVITY_AND_EDIT_PRIORITY_ZH.md，同行复核后Library版本1，标识libfile_fde3_f-0b43cd759a94819184b89d5ed57a669a_8da960a3c0b48191a74898256d846263。它给下一规划器一个可执行优先级：先筛除对目标根无影响的改动，再求有正影响的共享参数，最后重算受到Belief／Reset／NDU影响的真实算子。

### 8.47 同一量化Q147候选的新五臂Fresh16：零根增量已经实测

最新共享提交e3fcc20a3bc17c0ae59a36dbec20edd542e495b2中，另一个已完成批次已评估同一F32可表示Q147候选57645267…24156。根恢复完整五臂和占用分解归档，核对358份内容文件、80份保存NPZ、160个起点值身份及42,840个精确状态价值差，并确认占用包86份输入与原件逐字一致。这是已有实验的恢复与独立保存结果核验，没有重跑科学计算。

原批次为8 IID、8 OOD世界，共7,140状态，五臂parent／reference／R3／旧LP／新F32 Q147；实际35,700次原F64 NumPy Actor、32个转移图、160次价值DP。F32可表示的是Q参数，不能据此声称全模型F32或原生执行。该批世界登记4,096→4,112，现在全部已暴露。

| 比较 | IID 3,357状态 | OOD 3,783状态 | 32个root-law差 |
|---|---|---|---|
| 新Q147对旧LP | 全部动作与两law价值相同 | 全部相同 | 精确0 |
| 新Q147对R3 | 5处动作变化；各law 7状态提高、3,350相同、0下降 | 全部动作与价值相同 | 精确0 |
| 新Q147对parent，learned | 132提高、3,214相同、11下降 | 54提高、3,668相同、61下降 | 均值IID +0.005164113937001185；OOD +0.0676202802464031 |
| 新Q147对parent，independent | 130提高、3,214相同、13下降 | 54提高、3,668相同、61下降 | 均值IID +0.006066530990866027；OOD +0.07603368653792786 |

相对parent的正根均值已经存在于reference/R3，不能归因于这次Q147编辑。此前8.44首批Fresh16的不利IID结果完整保留，两批不能事后拼成预注册的单批检验。

原占用分解实际完成32次占用传播，5处动作变化的优势均正，但两law从原根到达权重均为0。固定有限DAG、固定奖励和law下的占用—优势恒等式因此解释了全部根增量为0。本轮根只核原完整向量身份与保存结果，未重新执行占用算法。Belief改变law时不能直接套用固定law归因，需依8.46覆盖真正改变的算子。

原child CPU17.817544秒、owner CPU0.576513864秒、owner wall18.406396357秒；原占用CPU1.938935376秒、wall1.853178479秒。根本轮保存输出核验CPU0.473343秒、wall0.474523687秒，新增Actor／DP／RNG／优化器0。原worker的COMPLETE_WORKER_PENDING_SUPERVISOR_ACCOUNTING字段保留，原owner与supervisor完成及exit0提供完整终态。公开十进制聚合与原有理数对象的核验首次因类型不同退出，修正为原发布约定后通过，失败脚本保留。

完整五臂归档8,261,792 B、SHA77e6033d35f938d0f63c3473541f177b038ce18733af3a3e4972631fe03b086b，Library libfile_fde3_f-a989f5ca9f308191a37be3699b45f08c_8da960a3c0b48191a74898256d846263；占用归档2,247,644 B、SHAfa41afa3caa1b25049c8ebcb730f667958e0e8acff968c6d81c8e0a433cb3f47，Library libfile_fde3_f-d4fc48af1c948191b6850ce8a65c0d13_8da960a3c0b48191a74898256d846263。根核验报告为Hepta_WSP_FiveArm_Current_Evidence_20261220_ZH.md，Library libfile_fde3_f-b78e0f9c68f48191bb276f4c154aa2f0_8da960a3c0b48191a74898256d846263。

### 8.48 同平台完整2,288保护集：B49的86处回退已定位

一次预冻结有界本地执行比较原BP4和唯一B49候选b980a64d…5feb，共用相同85→48 body，实际2,288次GEMV/tanh、两臂各2,288次head/clip/exp/sigmoid、各7,582项argmax及独立target比较。执行前后数值profile一致，完整109,824个H字与此前当前平台H逐字一致，9,152个Q0–Q3字在两臂间全部相同。Q147及全部非B checkpoint字节保持BP4，原全196参数R4门通过。

| 固定集合 | BP4正确 | B49正确 | 修复 | 回退 |
|---|---:|---:|---:|---:|
| 全部2,288 | 2,267 | 2,186 | 5 | 86 |
| design161的1,387状态 | 1,386 | 1,346 | 0 | 40 |
| 历史Fresh128的901状态 | 881 | 840 | 5 | 46 |
| 原SAME50重叠子集 | 46 | 50 | 4 | 0 |

共有91处动作改变，16处两臂均不正确。SAME50包含于2,288，不能再加为独立样本；901行是历史已曝光数据，不是新的未见集。现在可以在同平台确认50目标的局部改善，但全部保护集明确失败。固定标签正确率不等于NDU价值，本次没有运行新的law/价值DP，也没有把标签回退量说成价值下降量。

原Colab50结果与当前B49仅在1401处两个terminal字不同，动作相同；不同平台仍不可宣称位级普遍等价。当前回退可定位到共享Belief权重改动对其他状态的作用，无法用仅50条约束的局部成功覆盖。当前候选deployment_eligible=false、no_baseline_correct_target_regressions=false，保留BP4。此前MCP逆补丁恢复为预先规定的研究清理，并不追溯改写成这次失败自动触发的生产回滚。

本轮worker CPU1.638183319秒、wall2.404445342秒；parent观察的reaped-child CPU2.061588秒与worker包含关系明确，supervisor wall2.960122613秒。0新LP、候选、梯度、optimizer、raw-world Actor、representation或标签。入口v1嵌入bootstrap静态语法缺陷在child启动前发现，v2仅加raw-string前缀，原失败保留。该科学问题未先投云，只有这一次本地执行，没有用换场地重复未知任务。

原RESULT13,587 B、SHAe8f808cfe34af37bc36e46e8b8d866babca27aa0cb25f80efbcdeaab7396b062。97件完整包5,909,935 B、SHA3e81632075ae23ff177a5705a7af0d80e86be810dce5046df7011a74f6dd593e，Library libfile_fde3_f-c790e1dcd44c819193cfd24627cff93d_8da960a3c0b48191a74898256d846263。根独立读取36份原封套文件和10份协议输入，从保存Q重新核对4,576行argmax/target与全部回退位置，未重算模型；CPU0.098051081秒、wall0.103704218秒，Library libfile_fde3_f-4641a65af78c8191b4fc8fbde6c6bf14_8da960a3c0b48191a74898256d846263。

下一新问题固定原50目标和全部2,267个BP4正确状态的保护合同，以原49维、固定Q、原半径及相同修改预算做可行性规划，并为传统训练采用同一合同。准备中的问题不是当前失败候选的成功结果，数值solver失败也不会自动视为原实际浮点全域不可行。

### 8.49 共享B49损害的逐权重精确归因

对8.48保存的91个动作变化位置，固定实际H、旧／新B49和两臂实际Q，只用有理数重建4,368个权重乘积、91个bias项及182个动作间隔。未重新执行模型。保留5处修复。86处回退中，33处为Call／Put互换、49处为非终端变终端、4处为终端变非终端。bias变化约+0.2500468119978905；86处回退的线性logit变化有32正、54负，因而不能将损害解释成只改bias即可普遍修复。

实际CPU0.089821474秒、wall0.093832375秒。全部逐项结果883,558 B保留，完整21成员包1,365,568 B、SHAc4fa683a4385f23c697698d1f55f7ba6add260667ba92cf77d669f7de1b25cbd，Library libfile_fde3_f-4fd4b4922868819191d68e2226a99b19_8da960a3c0b48191a74898256d846263。源码和11份公开文件已推至[hepta-private-ci 76a7c6dc](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/76a7c6dc97c519276e8fa652486b3d4af0a0af17)，78,426 B全部远端内容及Git blob身份回读一致。该分析定位共享权重干扰，不产生新候选或新的价值结果。

### 8.50 原50目标加全部当前正确状态的2271保护规划

固定S=SAME50并全部2,267个BP4当前正确状态；重叠46条，因此共2,271条、7,515个合法动作竞争。其余17条为原错误且不属于SAME50，仍在最终完整评估范围。原H、Q147、49维B修改范围、eta=0.5及以R为中心的全196参数R4合同保持，数据全部已经曝光。

唯一有界执行实际证明每个状态各自的理想p允许区间非空，2,271条H全部不同，无完全相同表示的区间冲突。固定mu=2^-16及RN32余量后，每个充分logit内区间也非空。3632次端点请求复用2914个唯一有理数logit包围，N24级数、80位向外dyadic端点和宽度条件均通过。逐点可行与共享权重可行是两件事：同一个49维B必须同时满足所有行。

原充分LP用delta²≤eta|delta|保守处理原二次范数，形成99变量、4,690个不等式。一次highs-ds返回status2、nit202，数值不可行，没有有限解向量，0个F32候选。该结果没有精确Farkas见证，且只处理原域的保守子集，不能证明原R4内B49全域或实际浮点域不可行。ideal_protected_B49_excluded与actual_FP_exclusion_admitted均为false。下一原球QP复用完整已保存端点和行，保留原保护目标、半径和修改范围，消除这一线性球内界的额外保守性；仍须独立实际候选后验。

worker CPU8.395383213秒、wall8.458869108秒、maxrss150,200 KiB；其中LP CPU0.386322639秒、wall0.388120711秒。supervisor wall8.857456653秒，已回收child CPU8.739775秒与worker统计重叠。模型、训练、law和DP调用均0；2271个基线精确点积属于本次真实数学计算。两个BLAS库及实际线程前后均为1。audit记录一次被拒绝的subprocess.Popen尝试，完整保留且未放宽guard或重跑，现有证据不足以归因其调用来源。

RESULT为2,691 B，SHAb7ad3938f5bd6d1846a3ac66a12b7a92035405d4c97231d3fd93dded93225376。完整80成员包3,671,758 B、SHA08f530faebcc92f3e46bb4a50571b2c051ed6c5c7c6c1ec37600e109dba90b75，Library libfile_fde3_f-fddff3163a2881919bb5ac4ebef9c1ff_8da960a3c0b48191a74898256d846263。Root只读取原件核验22封套pins、14科学payload、实际4690×99矩阵和全部负结论标志，0新求解。原v1静态保全问题及v2最小修复一起保存，v1科学执行0。

### 8.51 64组增量精确价值验证：538行复算、28560值全同

固定8.47原Fresh16的16世界、7,140状态、两种law与parent／r3／f32_q147保存策略，预先指定parent→f32_q147和r3→f32_q147两个比较，共64组。候选策略正概率依赖图建立32个反向索引，所有新旧动作变化为初始集合D；最大编号优先队列按逆拓扑顺序，仅在值实际改变时向候选前驱传播。完整变化集合、固定law／费用／终值及可信旧缓存下的逆拓扑归纳证明与完整候选递推精确相等。循环Reset和一般非线性依赖不由该有限DAG结论覆盖。

| 保存基线→同一候选 | 组数 | 完整参考值 | 重算行 | 正／负状态-law | 根正／负／相同 |
| --- | ---: | ---: | ---: | ---: | ---: |
| parent→f32_q147 | 32 | 14,280 | 524 | 370／146 | 8／0／24 |
| r3→f32_q147 | 32 | 14,280 | 14 | 14／0 | 0／0／32 |

64组全部通过，28,560值和64个完整向量摘要精确相同，538行重算比完整递推少98.1162464986%。实际检查15,530条全部动作边、扫描4,828条候选边、读取48条保存动作向量。新增Actor／argmax／随机生成／law／训练／完整DP均0。完整worker CPU1.383666948秒、wall1.398294259秒、maxrss54,012 KiB。该成本包含源图、归档及完整结果对照，递推行数减少不能替代端到端或训练加速率。

parent的历史根收益由原旧LP策略继承，146个负状态-law没有消失；相对r3的全部32根仍为零增量。这次验证功能没有产生新模型改善。Belief改变law、Reset改图、全局NDU控制改变算子或encoder改变起点时，必须扩大变化集合或重新建立缓存合同。

唯一科学key保持v1，v1准备0次执行，v2仅为两个终态回执预留输出空间。RESULT38,087 B、SHAbed7e74a4aeca79a2546905ad03c903316f2e0bfdeecf441946599a281c4e5c4，root保存输出验收通过。完整89成员包8,333,785 B、SHA9fc1d8e2b43e87edbb39a086ef71efb48c5037efcaad5be92e21b586ad7796e2，含原Fresh16完整输入ZIP，Library libfile_fde3_f-093b8a96544481918d3ea288583f6c13_8da960a3c0b48191a74898256d846263；报告Library libfile_fde3_f-507ece355e3c81919071668aa35f4aee_8da960a3c0b48191a74898256d846263。该Python精确参考实现尚未等同HIA原生增量DP。

### 8.52 三种Belief的源码依赖与根收益条件

逐件核对实际Fresh16归档中的`joint_deploy.py`、`planning.py`、`run_audit.py`、`evaluate_fresh16.py`、原策略及有理数价值核心后，当前实现存在三个不同的Belief对象：递归状态分布mass、策略末层读出的p_theta、评估law的posterior p_L。B49只改变p_theta及两个终端动作分数，不改变当前core/confusion下的mass、forecast bank或冻结评估law。Fresh16明确以parent构造共同OwnTableLaw，再对五臂策略评价；全部合法状态枚举也独立于单个候选的采样轨迹。

因此仅改B49/Q147可以复用已绑定的表示和law，但必须实际核验存储参数产生的完整新动作。改core/Reset时应区分固定parent评价标准与候选own deployment law：外部评价law可按原合同固定，候选自己的mass/bank/hidden及law依赖则不能自动沿用。

在实际归一化有限DAG中，新旧价值满足`Delta V = (I-P_new)^(-1) a_old(new)`，根增量等于新策略访问质量与逐状态优势的加权和。未改动作的优势为零；所有改动状态在新策略下不可达时，根增量严格为零。全部改动优势非负且至少一处正访问、正优势足以得到正根收益；允许负优势时，仅存在一处正贡献不够。该恒等式延续已有Reset/NDU推导，本次新增的是实际依赖核对和适用合同，没有把既有结果冒充新算法。

独立文档`Hepta_Belief_Semantics_and_Fixed_Law_Value_20261220_ZH.md`为10,808 B、SHAbe6242bb221e45b34f4d61de2964ebbe6cf9a3d63aff91026a2dde89afd93771，Library libfile_fde3_f-ef9e748ba648819192fdd70a851e14dc_8da960a3c0b48191a74898256d846263。其六份来源、完整公式及审阅范围均保留。新增模型、求解器和DP执行0；没有新候选收益结果。

### 8.53 原球QP与可复核的距离下界

原2,271保护集的线性球内界失败后，另冻结49变量原球问题：固定Q147的精确距离成本C_Q，令delta=B-BP4_B、d0=BP4_B-R_B，在原充分logit约束和delta盒内最小化`0.5 ||delta+d0||^2`。共有4,640个线性不等式；全196原R4限制通过`C_Q+||delta+d0||^2 <=16`独立后验核对，不改原半径、原保护集或RN32门。

对返回的有限非负乘子，可用有理数重建对偶下界；即便数值KKT不精确，也可检查每项并形成有效弱对偶界。对带盒域C、不含前置1/2的距离平方目标，任意lambda>=0的下界为`dist(r-A^T lambda/2,C)^2 - ||A^T lambda||^2/4 + lambda^T(Ar-d)`。只有明确构造实际浮点可行域的必要外域后，其不可行下界才可排除实际候选；保留margin的充分内域无解不能承担该结论。clip饱和端点、双终端独立舍入以及原盒/球的包含方向在独立推导和静审中逐项说明。

完整源码、冻结协议、root审阅和数学文档已推至[hepta-private-ci 83730d40](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/83730d409a5431d9fedfa7bf2bfb19f6ff31dc5c)，20文件175,575 B均完整回读。一次Colab正式请求随后在科学wrapper之前的归档上传失败，见10.9；没有求解器结果、候选或新不可行证明。预备本地监督器未因云业务unknown而擅自启动。

### 8.54 同保护集、同修改域的固定末点Adam对照已冻结

训练对照沿用原BP4、2,288行实际H、2,271保护状态、7,515竞争比较和原全196 R4/B49 eta=0.5合同。只有49个Belief权重参加1,000步全批次Adam，学习率0.001、beta=(0.9,0.999)、epsilon=1e-8，温度1，固定起点、无随机采样、无衰减、不选中间最好点。损失是六动作合法掩码交叉熵，Q0..3采用原保存分数。解析链式梯度是真实梯度训练，不以autograd调用次数0把它称为免梯度方法。

每步使用盒与球交集的欧氏投影公式及64次binary64二分。原起点与几何可行性先用有理数核对；中间浮点投影不宣称精确域保证。只对第1,000步产生一个直接RN32候选，并对完整存储参数作精确原R4、盒和非B字节检查；若存储几何失败便保留失败结果，不额外缩小或挑选候选。

存储几何通过后，固定最多4,576次真实末层行前向：同一当前数值profile下各评价BP4与候选2,288行，逐字检查两个新臂的Q0..3不变，分别报告新平台基线相对旧保存分数/动作的变化，核对完整保护集以及17条其余已曝光状态。没有新body、law、DP或独立样本。这与QP的目标函数不同；同数据、修改域和接受门不能被写成同目标的全局最优比较。

首版核心数学和source静审后，独立审阅指出实际F32→F64转换还须核对整数式原字提升：仅FE_TONEAREST和两臂相等不能排除DAZ/FTZ等环境影响。v2在两臂head之前增加全部392个参数字的精确提升门，并单列每臂7,582次argmax、7,582次target比较；7,515条candidate保护比较保留为不同子集。v1全部冻结字节与初次审阅保留，修订没有增加训练或head预算。失败部分的阶段CPU不虚构，仍由总进程成本覆盖。

v2的39份源pins、16输入1,517,575 B、原9份嵌入来源及entry双SHA绑定已核对。worker为25,914 B、SHA923d0484b2de14205d50b8d443edd3f609c42c0a18239e2df8433e931afea669；protocol为7,648 B、SHA52b11cd3c961a3da2c2acf40e666dc81b236dd4098a063a78163883f49265ac4。完整v2包1,090,600 B、SHAd975d0f78fbcaa3a2b9cf689b9cdda40d488a2bc8064f75fe5d179fc19bbe613，Library libfile_fde3_f-ef60a83f0a448191bc0a1438c97967af_8da960a3c0b48191a74898256d846263；root完整v2审阅9,704 B、SHA5cdbbba0c361cb6c3f239e3f4ffe1e713873fd0ad42c9ad9790b93640786fec9，Library libfile_fde3_f-a16cccbf823081918e4bb17819cd6174_8da960a3c0b48191a74898256d846263。科学source/entry资格完成，当前准备训练更新0、实际head0；场地及实际执行另行绑定，不能将冻结预算当成已完成训练。

### 8.55 原球QP实际续接：候选拒绝与内域严格排除

原云端上传未进入科学wrapper后，首次本地科学进程确实完成2271个基线精确logit、2271储存余量行、2914旧端点复核及1个原范数；随后因错误从libc读取fegetround而在NumPy/SciPy和求解器之前失败。原失败完整保留。续接仅改libm符号绑定并恢复已保存几何/余量/计数，不重做这些前缀计算；同一科学key累计最多两个进程、首次一个QP、一个候选。剩余CPU和wall上限扣除原耗时。

实际唯一SLSQP返回status8，消息为Positive directional derivative for linesearch，nit10、nfev18、njev6；求解器CPU1.977017875秒、wall1.991429735秒。按原合同保存唯一有限末点并直接RN32一次，形成df2656ed503829433ea5a9bcab3a3b5899194c54ce20dee6618b53cadd98b7c1候选。原R4存储范数通过，但B49最大修改33554433/67108864，大于0.5约1.490116119e-8；保护区间失败位置恰为2117、2203、2263、2277。因此候选被拒绝，实际head、训练和DP均0。未舍入向量有46条精确线性约束失败，KKT未成立。

保存的4640个有限乘子无负项。用原精确A、b和d0重建弱对偶，得到g约10001.820795234566，而可用B49平方半径约15.997145039851459；2g与该半径的严格有理数差约19987.64444542928。因此原带MU/储存余量的连续充分域在原R4内被严格排除。该结果不依赖SLSQP的成功标志，但只覆盖这个内域，不能排除全部理想或实际浮点B49参数。原始负primal-dual差与不可行末点均原样保存，不称为最优性间隙通过。

根另以独立源码从原H、INNER_ROWS和完整保存乘子重新形成A转置乘子49维、乘子点b和g，三者与原有理数逐项一致；该复核CPU0.349411634秒，求解器/候选/模型0。根复核源码及结果分别为Library libfile_fde3_f-9c62945898e48191a9baac5ac46f9938_8da960a3c0b48191a74898256d846263、libfile_fde3_f-9689ef4d056c81918dac25ff995e2a63_8da960a3c0b48191a74898256d846263。

续接worker CPU4.670672236秒、wall4.694240165秒；加原前缀后worker观察合计6.339727045/6.389284405秒，完整child CPU累计6.935469秒、监督wall累计7.104689416秒。不同计量窗口分开报告。完整106件档案4763202 B、SHAea47919a264eac4df3b7bedc60ccce6023e1a8b21765af907f68bf990ce9b78f，Library libfile_fde3_f-f7ddda71e4908191bca2418fc91665b8_8da960a3c0b48191a74898256d846263；公开22件source/pin-only包61904 B、SHA60314e01f7f991f336922200fc0f9823e556817367c4d585b4b969a07e809378，Library libfile_fde3_f-6d747ded75d08191b340b71daa90dc18_8da960a3c0b48191a74898256d846263。

### 8.56 交叉熵结构与原生有限规划推导

在固定Q0..3下，B49只改变t=2sigmoid(z)-1及其相反数。合法动作交叉熵对自由t凸，二阶导是softmax下动作斜率-1/0/+1的方差；对共享B49参数一般非凸。非终端标签之间的变化只改变固定损失常数，B49梯度不变，因而B49训练不能测试四个非终端动作排序、状态表示或Continuation Q修复能力。

原保存2288行中，动作0/4/5同时合法的行数是2288，目标为STOP且两个终端合法的行数是0。前版“STOP双终端条件为零”的表述已明确改为目标标签条件；一般STOP等式面例子不能用作本批标签失败的实际原因。完整代数稿与根说明均保留。

新增原生规划稿推导固定线性约束QP的单坐标对偶更新、精确末点gap与最优点距离界，并给同一非负乘子在更宽外域中的g_outer=g_inner−lambda点e公式。有限轮数和浮点更新不自动保证可行/最优；原生RNE倒数乘法也不等同单次RN除法。该稿是下一HIA planner的数学接口，未运行新solver或宣称全局NDU最优。文档Hepta_Native_B49_Dual_Projection_Derivation_20261220_ZH.md，Library libfile_fde3_f-09aadaa534e48191856b791bffefc989_8da960a3c0b48191a74898256d846263。

### 8.57 同步共享仓库的939b可达路径结果

本次发布前实际读取最新共享提交[df8bd020](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/df8bd02040d168edf127dfd1f97efbe75fe0773c)的完整README、首次数学合同、同点独立验收方法、公开aggregate和manifest，并保留该提交为父版本。它由另一工作区完成，以下是对其已保存源与结果的整合，本根没有重跑其LP、Actor或DP。

该事件固定rank2/world1/state86的READ目标和0→4→12→37→86的WAIT路径；按exact H49与legal mask的alias组共同safe集合选择确定性witness，只编辑R3的Q147，固定Belief及上游。一个量化稳健LP产生唯一939b31f355c84f9ec7ab25ab64572f0f62a2737e6295526b6e59968f9ef00aff候选。首次构造在Actor源码pin接口处失败，仍保留accepted=false；一行元数据投影修复后的独立同点验收没有再求解/舍入/选择候选，实际完成20592次原Actor和98次候选exact DP。

49个已曝光世界、两套原law、41184个state-law值相对576为560正/40624同/0负，相对R3为592正/40592同/0负。98个world-law根相对576为6正/92同/0负，相对R3为8正/90同/0负。选定world1两law相对R3/576的根增益分别约0.1242167164与0.1317238995。相对parent仍有128个负state-law；新16的OOD根全部不变。两law不是两份独立统计样本。

累计构造及验收child CPU约49.343228秒，两独立owner区间wall之和约50.417554916秒，不含准备与审阅等待。参数只是F32可表示数，执行器仍为原F64 Actor。该合同与本轮BP4/B49硬标签保护不同：换用了R3固定Belief、Q147编辑和价值safe动作集合，所以不能用来推翻原Q-only/B49特定合同的不可行结果。它确实提供了“可达性与安全动作选择转化为根收益”的新实例，未提供未见世界、连续law、当前Trader或生产晋升结论。


### 8.58 同一保存乘子的必要外域排除已实际完成

原8.55只排除带正MU和RN32储存余量的充分内域。本次固定原4640个非负乘子、原A与原g，不重新求解或计算A转置乘子；按原行逐项放宽右端。A去掉储存余量，B再加端点包围宽度w=2^-64，C再去掉原logit裕量MU=1/65536，N再加入指定原生链的统一误差K。98个η盒行右端保持。C是原理想零裕量/first-legal目标的必要闭外域，N覆盖固定保存Q0..3与指定HIA Belief/terminal链。

更新公式为g_new=g−Σ(λ_L+λ_U)r_s−extra·Σ_logit λ。唯一实际执行对2271行聚合，完成4个预定转移；0 solver、H点积、log/exp、head、Actor、DP、新候选或训练。全部输入身份保持。原半径下四个严格差2g_new−R_B²均为正；C约19978.976715405195，N约19978.976714977267。原生必要性使用全η盒S约32.10505322460085、α约0.14089213517478416、概率放宽d约9.354156790226432e−14及K约7.728054914404689e−13，包含顺序head舍入、clip与原生sigmoid/terminal误差，不是由有限2288点误差外推全域。

实际worker CPU0.11718187秒、wall0.12062593秒；child/supervisor计量另存，不能重复相加。独立root检查再次比较保存g/半径、精确误差公式与4个更新差，CPU约0.00475秒；未重算原乘子/范数。完整私有50成员包442779 B、SHA d5e009da655be7a5cce059370abe5503cdb0fa0df4978232d5eff57df1892dd5，Library libfile_fde3_f-31c0ae6b490c81918f90f6a4655a255c_8da960a3c0b48191a74898256d846263。公开源码、实际聚合结果与独审见 qualification/wsp_b49_savedlambda_outer_actual_20261220_6016。

这次闭合了“更宽必要外域是否仍矛盾”的问题，范围仍固定原H、保存Q0..3、2271标签/合法mask和顺序。NumPy任意候选exp/profile的全域误差合同尚未建立，不能将指定原生结论泛化至任意执行链。

### 8.59 η盒已独立排除，单独放开R4无效

保存完整196头的基线距离平方为3132468467691479733/295147905179352825856<1；固定Q147贡献非负，故||d0||<1。对49维η=1/2盒，||x||≤7/2，于是2f=||x+d0||²<81/4。复用8.58的同一必要外域g，独立有理比较确认C、N均满足2g>81/4。因此整个η盒内也不可能满足这些目标，R4已不需要。

唯一新增检查只读取两个固定结果文件，CPU约0.001秒；0原49维求和、λ/H、solver、模型、DP或训练。新结果4955 B、SHA a740a672ad529802624a16ed6621aab36772bad5fa92a28acd10df3fe9f103b8；旧RESULT保持原半径范围和原成本。完整推导见Hepta_B49_Eta_Box_Exclusion_Without_Radius_20261220_ZH.md。

原Adam1000 v2的固定标签目标据此不再启动，仍保留原源码和0执行记录；不能换标签后冒用原实验身份。证明没有排除更大η、联合Q/B、表示/Reset改变或其它价值一致目标，也没有证明任意优化方法的全局优劣。

### 8.60 可达收益与连续law的安全目标编译

两个端点law下全状态不降，不能推出所有中间law不降。新的两步有限DAG反例中，根价值差是1/8+theta(theta−1)：两个端点均提高1/8，其他状态差全0，但theta=1/2根下降1/8。此为一般推论反例，没有声称939b实际在某个中间law失败。

固定仿射law、策略、合法动作和有限DAG，可逆拓扑精确传播价值的Bernstein系数；系数全非负足以给连续区间不降，负系数本身不是反例。另一合同先算旧策略的矩形稳健值W，将每个端点r+PW−W≥0的动作组成安全集合。逆拓扑单调性给任意安全策略V_rob≥W；原动作始终保留，完整输入/mask别名组仍有共同回退。这个保证相对旧稳健W，不等于在每个law下分别支配旧策略。

目标必须具有从根到达的正质量。若目标最小优势ε>0且固定路径每边都有统一正下界，则根相对W至少提高ε乘路径概率下界。固定Markov law可用有限势函数恒等式；历史依赖对手用条件期望和望远镜求和。折扣时Bellman与优势同时用gamma P。表示或Reset改变DAG时必须重建这些条件。

固定一个安全动作分支、固定一头或采用已证明充分的线性内近似，才可进入有限Q147/B49规划器。联合Q/B及安全动作选择通常含非线性或析取，不是一整个线性域，也尚无全局最优规划结论。完整推导、经典一手文献及边界见Hepta_NDU_Reachability_And_Law_Robustness_20261220_ZH.md。本次为纯数学推导，0新实际49世界/连续law/稳健DP或训练。

### 8.61 同步共享仓库：939b在49世界连续theta上的精确不降证明

本节来源为hepta-runtime提交[b32cae8b](https://github.com/TrillionniumFoundation/hepta-runtime/tree/b32cae8bbcac4040ea87e69a7fd1d9ea328c78ba/experiments/weight/fixed939b_all49_convex_law_completed_20261220_4e1f_r1)。根读取完整方法、实际公开RESULT、OWNER原回执、成本和报告，保存8份原件并核对其中6份公开manifest身份；没有重新执行其147次多项式DP或宣称本根另做了全347运行文件复核。

固定同一939b候选及R3/576保存动作，在原49个已曝光世界、20592状态上，先分别精确归一化learned和independent两个端点law，再用所有状态共同的theta∈[0,1]混合各自转移期望、期望费用及终止支付。费用只混合一次，不把概率和条件费用分别插值后相乘。该合同固定策略，不重跑posterior，也不是原CTMC参数或逐状态矩形不确定性插值。

实际147个多项式DP、61776状态更新、123552端点精确等式全部完成。41184个差多项式无负值和未决；576个非零多项式均在初始Bernstein区间通过，无二分。相对576，280状态非零非负、20312恒零，3根有严格统一正下界、46根恒零；相对R3，296状态非零非负、20296恒零，4根严格正、45根恒零。非根的非零非负不能自动写成每个theta严格正。

相对576的三个根统一下界近似为0.24789374631646377、0.1242167164284071和0.09；精确分数以原结果为准。第二批16世界的8个OOD根仍全部恒零；parent的连续区间未比较，先前128个负state-law保留。该结果在明确的连续law族中填补了8.60指出的一般推论缺口，不能推出矩形law、未见世界或Pocket4未来收益。

worker完整回收CPU6.289212秒；owner从入口至回收/身份核验、最终回执前的wall6.864635075秒，自身CPU0.886787461秒，周期峰RSS63094784 B。实际新Actor、solver、训练、候选和世界均为0。263唯一输入/源码47993604 B按原事件前后核同；原RESULT59186 B、SHA1ba7b7b15a9f9f6c82c1c447914c6b11bbdfa09e7ab7fe47fb2b7dedfc0c7e82。完整370成员私有包48803478 B、SHA9de2703480a22eb174a98a544089a3e2bcebb4d5d7354dd6d7b1e0ba467f7727，原交付记录Library保存成功。quality_admission和production_application仍false。

### 8.62 固定对偶的实际逐状态容量完成

唯一任务保留2271状态身份、45正对偶支持与2226零支持。9084耦合端点、4542个max、两个完整排序及C/N×R4/无R4的四种严格阈值均只得k_min=1。容量最高状态2263不等于它必错，也不证明一处错误可达到、至少两处错误或根NDU正损失。未重算H／QP／模型／DP；worker CPU .650073979秒、child累计 .762332秒、supervisor墙钟 .830079621秒。

root另从保存全容量和前缀独立核对四个阈值，0新端点或solver调用。完整34成员私包339538B/809c8d2a792222c740033e378c19e1efe9b11632fb74510e2210c0ab47b59c1e，Library libfile_fde3_f-f1a877a5b7908191b008a0c22009bd8b_8da960a3c0b48191a74898256d846263。源码与实际公开摘要单独保全。

只有另行取得候选统一占用下界和错误动作价值差w_s后，容量sum C_s e_s≥Delta才对任意tau≥0给出价值下界tau·Delta−sum(tau·C_s−w_s)_+。当前未验证w_s、未优化tau，也未填入新的数值NDU损失；非加性或跨世界NDU先需满足所用Bellman合同。

### 8.63 评价law、部署law与非线性NDU的精确差分

Q/B头修改不改变同一OwnTableLaw C，不代表C等于固定父law F。对加性有限DAG，令E_i=(T_i,C_i−T_i,F)V_i^F，部署差等于固定F差，加上各臂各自的N(P_i,C_i)E_i修正；C0=C1也不能使这两项自动为零或相消。完整推导给出changed-action advantage、路由交互、selected-row同一性与TV×value-span界，并保留Reset成环的适用边界。[加性DAG推导](../wsp_research_continuation_20261220_v41_6016/theory/Hepta_Policy_And_Own_Law_Additive_DAG_Proxy_Decomposition_20261220_ZH_v2.md)。

对一般单调非线性有限DAG，所有后继混合点使用同一新算子F1，得到非负割线矩阵K。K^H=0给出Δ=(I+…+K^(H−1))b，无需可微或全局收缩。保存值若有残差，forcing必须是b+e1−e0。混合定义域、重复child、零分母和正负零均需验证。K不是访问概率；即使F=max为1-L∞ Lipschitz，逐坐标割线行和也可能4/3，不能无条件使用H倍误差界。

原生验收可用交叉乘法核对局部割线，支配检查不必展开巨大有理路径乘积。完整有符号根目标仍保留负贡献。混合点调用有独立成本；本版0模型/DP/聚合器/native新调用，合同尚未实现。该分解没有消除共享权重、动作分支和联合Q/tanh(B)规划的困难。[非线性推导](../wsp_research_continuation_20261220_v41_6016/theory/Hepta_Nonlinear_DAG_Secant_And_Native_Acceptance_20261220_ZH_v2.md)，[SOURCE_ONLY合同](../wsp_research_continuation_20261220_v41_6016/theory/Hepta_NDU_Finite_DAG_Secant_Acceptance_Contract_20261220_SOURCE_ONLY_v2.json)。

### 8.64 自由价值下界使价值保护成为精确规划条件

固定有限状态、每态有限合法动作、共同严格DAG以及同一实际共享权重策略πθ。对每条冻结law，引入独立W_l，要求全状态W_l<=T_{πθ,l}W_l，受保护状态W_l>=f_l。由逆拓扑单调性，W_l<=V_{πθ,l}；反向取W_l=V。因此这组约束可行，当且仅当真实候选满足同一价值floor。它保留原价值目标，允许下游收益补偿局部负旧值优势。

例如旧两状态值均零，新策略在根支付1后进入终端收益2的后继：新值为1和2，但根的旧值优势为−1。固定旧值逐点非负优势筛选会拒绝这个全状态改善策略。自由W保留它；这个纸面例子没有证明当前Q147实现了该策略。

非负场景权重下最大化根W与最大化相同真实J具有相同最优目标，因为每个W不超过同策略V，而W=V可达。多个law仍须共用同一θ，不能各自选网络；有限F32参数只给最优值存在性，不给高效求解或已找到最优权重。非线性单调DAG的同样证明要求完整合法定义域，分支约束未必凸或线性。

独立静审通过主等价并补充有限动作和有符号区间要求。W可能为负，不能只把概率逐项取下界来构成T(W)下界。全文见[自由价值下界与共享权重](../wsp_value_potential_theory_20261220_6016/Hepta_Free_Value_Potentials_And_Shared_Weight_Programming_20261220_ZH.md)及独立审阅；本次没有新增DP、solver、训练或候选。

### 8.65 可行锚点线段的解析修复与存储边界

原精确门的13,165个活动比较是固定H/B下的仿射不等式。若u已完整绑定并通过同一原门，v为被拒绝的存储候选，则精确线段v+t(u−v)的每行slack是端点slack的线性插值。全部比较的可行段起点为各失败行−s_i(v)/(s_i(u)−s_i(v))的最大值；再投影一元二次目标的无约束最小点，可得到这条连续线段上的最小距离点。

F32舍入、±0字、原R4和参数盒必须继续遵守实际语义。统一舍入误差所形成的充分区间可能为空，即使实际锚点已通过原门；不能把这个保守内域的失败写成存储线段不可行。精确F32舍入单元理论上有限，但其数量尚未实测，未承诺全局高效枚举。

939b原36,364加10,322项通过记录、共同编译器、完整H/目标/原行、固定B和147个F32原字已独立绑定至同一原门，未重跑原检查。参考目标cap=false保留，它不属于本次R4/46686接受条件；额外收紧内域与严格Slater仍未知。后继提议将对唯一精确t_cont直接做有理RN32，禁止先转F64造成双重舍入。此时没有新候选，复用已有939b不算新收益；[独立审阅与来源](../wsp_research_continuation_20261220_v42_6016/anchor_lineage/Hepta_939b_Anchor_Segment_Independent_Static_Review_20261220_ZH.md)保留完整边界。[完整推导](../wsp_value_potential_theory_20261220_6016/Hepta_Feasible_Anchor_Stored_Weight_Repair_20261220_ZH.md)。

### 8.66 二进制值势与无分母Bellman验收

对共同有限DAG、非负行和不超过1的转移、保存精确策略值V，令eta=2^-k，h_parent>=h_child+1。下值势W_s=eta*(floor(V_s/eta)-h_s)，上值势U_s=eta*(ceil(V_s/eta)+h_s)，满足W<=T(W)、U>=T(U)，故W<=V<=U。每侧误差至多(h_s+1)eta，包围宽度至多(2h_s+1)eta；有残差和有条件非线性单调Lipschitz扩展另列，不假定一般NDU自动收缩。

原producer用P_j=m_j/sum(m)。完整mass非负且至少一个严格正时，W_s<=sum(P_j*(W_child-fee_j))等价于sum(m_j*W_child-m_j*fee_j-m_j*W_s)>=0。逐边费用及负值符号完整保留，无需舍入P。有限F64乘积位于2^-2148整数格；degree<=64时至多192项的全部部分和绝对值小于2^4204，66个u64幅值limb加独立符号足够。旧34-limb加法资格不覆盖新乘法。

W/U必须精确可表示。候选W>=基线U是充分保护门；零真实增益可能无法由两套包围证明，属于证据不足。原Fraction floor可用I(W)*d-n*2^1074精确比较。完整证明与独立静审见[值势推导](../wsp_value_potential_theory_20261220_6016/Hepta_Dyadic_Value_Potentials_And_Denominator_Free_Bellman_Check_20261220_ZH.md)。本节0新值势、0原生/参考、0模型/DP执行。

### 8.67 真实负路径对共享读出修复的约束

9.27三个选中终点发生严格反向排序。若给保存q6的WAIT/READ分别加跨状态常数，令c=c_WAIT-c_READ，第一例恢复WAIT要求c>=124596146992553/18014398509481984>0，第二例恢复READ要求c<−44450323507913/18014398509481984<0，必要条件矛盾。可直接排除这个指定精确加性校准族。

以保存F64分数为基点的理想线性增量模型中，u=delta_w_WAIT-delta_w_READ须满足u·(H_23-H_4)>m_23+m_4；得到表示分离与参数变化的必要界。真实H距离未计算。重算head须改用精确基点裕量或计入旧/新点积误差；三个样本一致不足以认证全参数域。未来策略仍可选其他有价值动作，不强制复制R3。精确分差和作用域见[读出约束](../wsp_value_potential_theory_20261220_6016/Hepta_Three_Negative_Paths_Readout_Repair_Constraints_20261220_ZH.md)。

### 8.68 完整单坐标F32族的精确规划

基点固定为9.29已拒绝的563a存储模型。相对基点只允许最多一个Q147坐标变化；每个原活动行 s_i+A_ij*t>=0 给精确下界、上界或零系数无解见证，与原外盒相交。完整196球的截面是 (z-parent_j)^2<=16-[N_base-(base_j-parent_j)^2]，使用精确平方比较，无需sqrt。

把全部有限F32数值按严格次序编号，两个零合并为一个数值，另保留明示存储符号规则。在线性F32区间里，最近球心点决定球交集是否为空；其左右的成员关系分别单调，可各用最多32步二分求完整可行秩段。各族最近R3坐标使完整147维L2目标最小，完整枚举147族再取最小，得到support<=1并集的最优点。它不是全Q或NDU全局最优；不能把最终最多写一个checkpoint说成只考虑一个假设。

原正margin、B49、非Q身份、原46,686后验和拒绝不重选规则保持。新基点全部13,165松弛未在前驱完整保存，后续必须重新计算并计量。方法与两件新辅助源已root静审，[冻结源码](../wsp_research_continuation_20261220_v44_6016/one_coordinate_source/METHOD_DRAFT_ZH.md)保留；新rank/球组合层的18项实际资格见9.33。本段为执行前方法记录；随后147族的实际分析与唯一存储修复见9.34，新点的177世界完整评估见9.37。

### 8.69 固定策略区间内的价值目标与单调原生读出

固定完整状态轴、终值、费用与 law，参数只通过确定性 first-legal argmax 决定动作时，任何具有同一完整策略的两个参数点具有相同的全状态价值。对有限 DAG 按逆拓扑逐行归纳即可得到这一结论。因此固定根权重的目标 Jω 在同一策略区间内恒定；在对应连续参数区间的内部，硬动作目标的普通导数为零，在动作边界可不连续。软策略或交叉熵训练优化的是另一个目标，最终硬策略仍须独立验收。这不构成对所有梯度训练方法的优劣结论。

坐标 56 的已保存合法数值秩为 [1134692051,1134696389]，共 4,339 个 F32 数值，端点字为 `bbddf92c`、`bbdde83a`。研究 HIA 头固定执行 48 次 RNE 乘法、49 次 RNE 加法；变量只出现在一个乘积叶子，后续为加固定数和单调舍入。在输入有限、原语语义与环境满足合同的条件下，其 READ 分数随该权重的方向由 H7 符号决定；H7=0 时数值恒定。两种零按数值相等处理。

固定所有竞争动作，READ 与其 first-legal 最大者之间只有一个严格或非严格门槛；每状态至多切换一次，同秩事件须原子应用。故完整策略段数 K≤min(|S|+1,4339)。若对全部 76,984 状态逐个作两端查询及至多 13 步二分，标量 READ 查询的粗上界为 1,154,760；复用现有三行 head 时还必须计入另外两行的全部乘加。这是规模界，不是实测耗时。

现有研究头 ABI 每批最多 2,048 行、总轴最多 13,452 行。完整 76,984 状态的规划需要新全集／分片合同，不能静默重标索引；单个已冻结世界的显式紧凑轴可在原上限内作独立研究，但应保留逐行来源。完整 checkpoint gzip 的身份仍是原 ABI 的输入承诺，不能以 head-only capsule 冒充。

推导、具体 HIA 源码与 ABI 身份见[有限坐标价值规划](../wsp_research_continuation_20261221_v46_6016/research/Hepta_HIA_Finite_Coordinate_Value_Planning_20261221_ZH.md)。该文提供的是固定原生运算图内的条件性组合证明；单点与原 Actor 一致不证明原 BLAS 在全部参数点都单调或最优。

### 8.70 完整根闭包排除与目标边界

令 R 为已保存策略从某个根沿全部正概率边可达的完整集合，包含终端。若 R 中各状态在整个参数族都保持原动作，则固定 law、费用和终值给出的根价值在全族不变。对已证明单调的单坐标头，验证两端的动作均等于原策略即可得到全段恒定。若该保存根值低于预先固定的 R3 floor，这个族整体不可能满足该 floor。一条负路径不足以替代完整闭包；两端不同只表示这一短排除证明不足，不证明存在改善。

这一排除针对明确的根保留条件。任意事后选择的全局效用权重可能允许该根下降，不能把 floor 不可行写成所有 NDU 目标均不可能改善。若后续用 Jω=ΣωV 选择参数，具体正权重、law、保护集合与并列规则须在求值前冻结。价值优先，参数距离只作并列选择。目标上界等于当前最好值时，还须处理次级距离下界和最终 tie 规则，才能排除未决区间。

另外更正旧数学措辞：当 D 完整包含全部动作变化状态，且旧、新图的出边只在 D 内可能不同，Anc_old(D)=Anc_new(D)。任取到 D 的路径，截取首次进入 D 前的前缀，其出边起点都在 D 外，所以两图共有；反向同理。旧、新策略反向闭包均可使用，完整合法动作图的反向闭包也是正确超集。当前实现使用后者，无需因这项措辞更正改动已冻结源。

47 个非 Q 保存字相同不包含 WAIT、READ、REPAIR。规划固定的竞争分数必须来自当前端点的同次捕获或明确声明的同一原生头，不能借用原 R3 的 Q。完整说明见[目标、捕获接口与闭包更正](../wsp_research_continuation_20261221_v46_6016/research/Hepta_Coordinate56_Objective_Capture_And_Ancestor_Addendum_20261220_ZH.md)。

### 8.71 原95单坐标族的推广与父工件约束

单调性与完整闭包定理可推广到任意一条Q读出权重或bias，前提仍是同一固定顺序RNE电路。原95非空族的父工件是563a；只有坐标56这一族可以用e6的其余字等价描述。对其他坐标保留e6的56修改会变成双坐标问题，原保存区间不能直接复用。参考策略可以不在族内，但端点在完整参考闭包上的动作必须逐态相同，才能继承其保存值。

完整证明覆盖中间有限界、first-legal tie、两law、当前完整gzip承诺、容量与调用成本，见[原95族闭包方法V2](../wsp_research_continuation_20261221_v46_6016/general95/Hepta_Q147_Original95_Family_Root_Closure_V2_20261220_ZH.md)。此稿为源／数学工作；没有新增95族枚举、端点、head或DP。其V1文本从会话恢复并明确标为历史重建，未宣称原SHA已恢复。

### 8.72 策略区间到当前NDU消费者的目标与精度桥接

全文核对main 7e6060的NDU候选评估、Q32乘法和递归路径源码后，补齐完整贡献结构、硬门、聚合、Pareto及可选标量分数的接口条件。固定合法Q32权重和为1时，分数误差至多各轴误差的加权和加d·2^-33；最终各轴先精确聚合后只舍入一次时收紧为(d+1)·2^-33。硬floor仍先用精确或保守区间判定，不能用量化抹掉负增量。

独立复核发现并修正了策略常值命题的必要前提：完整参与器官和贡献轴结构、输入次序、FeasibilityPosture及其他硬门必须固定；仅required_organs相同或数值字段相同不足。也明确scalarization摘要不证明未执行分支的sum1验证、±0字节同分、聚合中间溢出和128候选容量。完整[数学桥接与源码依据](../wsp_research_continuation_20261221_v46_6016/ndu_bridge/Hepta_NDU_Policy_Cell_Objective_Bridge_20261221_ZH.md)及独立审阅保留在本版。此项未运行模型、DP或新候选，现有177世界的目标与失败不变。

## 九、HIA / HeptaRuntime 子系统

目标架构如下；质量准入与事务执行各自有明确证据。

```mermaid
flowchart TD
  A["绑定模型、数据与目标"] --> B["定位缺陷和编辑子空间"]
  B --> C["求解并生成不可变补丁"]
  C --> D{"实际模型和全局价值通过"}
  D -->|通过| E["独立测试后采用"]
  D -->|失败| F["保留父版本和失败证据"]
  F --> B
```

当前研究实现含完整 checkpoint 身份、多 tensor 编辑/逆变换、范数和绑定检查、HIA 正概率支持可达性，以及独立 stdio 消费者。本轮相同 10 个重点测试分别在 all-features 与 no-default 通过，是 10×2 配置验证。已发布 [运行时源码与真实回执](https://github.com/TrillionniumFoundation/hepta-runtime/tree/777e1e45c57a99a8a1d703142c715a424b389c58/experiments/weight/hia_positive_reachability_20261217/consumer-v2)。

真实 MCP 完成四会话、13 调用，含两次 HIA support、八个绑定/配置拒绝和 17,592 字节父模型恢复。四会话均 EOF 正常退出，无 signal 兜底。新增 Actor、DP、质量样本均为 0。

另外，既有 HIA 机器码可达性 kernel 已实际运行新的完整策略闭包：322/322 次原生调用返回成功，并逐 bit 与直接读取原世界 JSON 的独立 stack oracle 相同。两 law 独立计算后的并集同样为 1,387 状态，输入 buffer 和边界 canary 保持不变。工作进程 23.207 秒、监督器 23.448 秒、峰值 RSS 34,800 KiB；没有新编译、Actor、优化器、价值 DP 或模型权重写入。这完成的是给定策略图的原生支持计算，不能单独证明该策略已由某个新 checkpoint 实现。[完整原生闭包与独立对账证据](https://github.com/TrillionniumFoundation/hepta-runtime/tree/957ab559b0e8bdb09395d9fb874a3f05a56c140f/experiments/weight/bp4_pistar_native_closure_20261218) 已发布。

另一个已完成的 HIA 机器码内核从原保存 F64 分数与合法 mask 计算 first-legal-argmax：161 世界共 71,433 行，再加 72 组边界/拒绝控制，共 233 次原生调用，其中 170 正向、63 拒绝，全部符合独立预期；输入和 canary 保持不变。worker 27.22239018790424 秒、监督 27.70440940093249 秒、峰值 RSS 36,752 KiB。一次早先导出检查失败也保留；累计 assembly/emit=2、实际 link=1、native=233。0 Actor、DP、求解器或模型修改。这仍是分数到动作，不能称为参数前向。[源码与完整回执](https://github.com/TrillionniumFoundation/hepta-runtime/tree/9ab8d5e62cc1ac399fb8cd7184d38b02b8609a50/experiments/weight/hia_f64_first_legal_argmax_20261218/qualified_v2) 已发布。

研究版 HIA 浮点头已通过真实机器码阶段 1 验证：SSE2 add/mul/float-widen 执行 48 项顺序点积及独立 bias，显式保存、设置和恢复 MXCSR。141 次 native 全过：39 组 MXCSR 的 78 个原语 batch（225,654 个字结果）、7 个 head batch（2,059 行）、56 个拒绝控制，均与独立整数 IEEE oracle 相同，输入、canary 和环境恢复通过。worker 3.479597613999431 秒、监督 3.948459354998704 秒、RSS 40,520 KiB。

首次尝试因实验错误声明 2 MiB 而在 link/native 前被原 1 MiB ABI 拒绝。修订仅将实验 head 批量上限收窄为 2,048，原语上限仍 4,096；52 份编译器源不变，没有放宽 ABI。累计 assembly=4、emit=2、link=1、native=141，失败原件保留。ELF 为 34,384 字节，SHA a91b8a073120cb9f650c7bde48736e57bb7149586bd3ad3b68a88c9f4191c76d。

阶段 1 的 0 Actor/优化/DP 结论保持不变。其完整实验源、ELF 和回执已[发布](https://github.com/TrillionniumFoundation/hepta-runtime/tree/bdecfcdb171b1d466a85b033375ab4e489eaffcd/experiments/weight/hia_f64_head_seq48_20261218/stage1)；随后完成的保存状态全量验收如下。顺序点积合同与原 BLAS 不同，不能称 bitwise 等价。

保存状态阶段首个封套在任何 native 调用前拒绝：审阅错误地要求 BP4 与 migration 来源 R 的 B 行也相同，而 H49 仅依赖 w1/b1。两 body 逐 F32 完全一致，B 的 48 权重及 1 bias 是 BP4 已合法训练的变化。原 0 native 失败、worker 约 0.153 秒与 supervisor 约 0.543 秒已保全。修订只收窄为 body 相等并报告 B 差异；终端仍为原 BP4 replay 字，原 kernel、整数参考、gamma 误差门、动作门和预算不变。

修订协议 `1415b93e2518a20f69b5dac651eaec0a0fd52c60c3b4a58c3388069738a4c29c` 的唯一执行已通过：161 世界、71,433 状态，161 次 head 加 161 次 argmax，共 322 次 native。214,299 个可编辑 Q 分数均与独立整数顺序舍入 oracle 逐字相同；固定终端、合法 mask 和最终动作均零差异。旧分数与精确实数点积的 γ100 界、新分数的 γ100 界及两者的 2γ100 界全部通过，其中 γ100=100/(2^53−100)。

旧、新分数有 162,577 个字不同；最终 71,433 个动作完全一致，策略 SHA 为 `2fdea4188c14e79ffc9ed142061c34dc3d75a4005c1b008c03ec64982c9801f0`。本次没有新增 Actor、价值 DP、求解、编译或模型写入。worker wall 165.547490287 秒、supervisor wall 166.163014892 秒、峰值 RSS 37,616 KiB，CPU hard 180 秒、地址空间 512 MiB，无超时。原 RESULT SHA 为 `7012382ede07d1c3d89c4bd6ded61c6f28d5067988928e613d3bcfbd7a2c1fc5`。

该结果只覆盖保存 H49 与真实 BP4 Q147 的参数前向，Q0/Q4/Q5 仍复制原保存字。它不包含 body、B、First-Passage、Reset 或完整 NDU 的前向，也不为 D/T 的新 native 执行提供替代资格。全量原结果和 322 次调用的证据已推至 [HeptaRuntime 提交 53b8552](https://github.com/TrillionniumFoundation/hepta-runtime/commit/53b85527dff67fabe40b1130df604ffb693ccca6)。

完整 71,433 状态阶段的原始归档已完成固定版本保全：354/354 字节块、1,159 个原 manifest 内容项和 manifest 自身共 1,160 个成员全部核验。原档 [HeptaRuntime_F64_Head_Saved71433_Full_Evidence_20261218.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-281a9d839d0481918e1dde768551c77d_8da960a3c0b48191a74898256d846263&account_id=personal) 为 23,184,559 字节，SHA `5ea370f45703ba6877ef6ce31db90b58206499513e0be2c26f66ba9240c06396`。独立的 [HeptaRuntime_F64_Head_Saved71433_Full_Evidence_Transfer_Audit_20261218.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-8d46d59e576881919ae1abc4b4b4eb5e_8da960a3c0b48191a74898256d846263&account_id=personal) 为 1,535,245 字节、632 成员，保留 388 个有记录续传尝试、45 个非成功记录、旧 0–2 个可能未回执读取以及存储迁移；没有把未知尝试计为精确总数。两个文件各保存一次成功，root 已复核全文件 SHA 与 Library 身份；本次保全没有新增 native、模型或科学实验。

随后的固定分数筛查已经完成，不新增 Actor/head/native/整数点积 oracle/价值 DP。对全 71,433 行，D 的 71,110 行、T 的 65,463 行满足精确保守动作稳定条件，未决行分别为 323 和 5,970；全部状态稳定的世界分别为 64、36。原保存 Actor 的 9、62 个动作变化均落在未决行，稳定行与保存候选动作无冲突。该筛查严格处理 first-legal 平分，固定终端误差取 0，未改变的 Q 行仍保留旧 BLAS 与新顺序浮点的两侧误差。

原 v2 RESULT 为 `b86ce296818d02307654bffd8b5b7fa0e752a4ed83ab2f624a9c54e8b75ab0b3`。392,912 次精确 margin 比较、3,500,217 个 H 分量检查、214,299 次保存 argmax 对账耗用 worker CPU 9.525316464 秒、wall 12.494725829921663 秒，RSS 35,244 KiB。v1 在字符串 gamma 分子的错误类型比较处停止，8 个 controls 后实际状态/模型调用均为 0；该失败和一行修正完整保留。推导见 [保存权重修改的分数稳定筛查](FROZEN_HEAD_SCORE_SCREEN_ZH.md)，原件见 `qualification/wsp_fixed_head_score_screen_20261218_6016`。

随后固定协议 `4587e6e1bad8b81e1d65a1ff0b389e6699b4de3e63f3af030b0f8be180e58679` 下，实际执行了 D 的 323 行和 T 的 5,970 行，共 4 批 head、4 批 argmax、8 次 HIA native 调用。所有行的固定终端、mask、输入、canary 与 MXCSR 恢复通过。与稳定行合并后，两候选各 71,433 个完整动作均与原保存 Actor 策略相同，差异为 0；没有把稳定行写成新执行的 native 行。

原 RESULT SHA 为 `9afea4e1ba0a659aa93ca99699937957089febd58c277f16e05b820f528a1366`。worker CPU 2.472931245 秒、wall 3.1344817290082574 秒，含准备的 supervisor wall 3.454204016365111 秒，RSS 35,288 KiB。新增 Actor、DP、优化、整数点积 oracle、编译和模型修改全部为 0。D planning=false、model_quality_admission=false 均原样保留。该结果闭合固定参数与保存 H 下两个候选的完整原生策略对账，不能外推为完整 Actor 逐字等价或任意新参数的资格；本轮没有另做公平匹配的墙钟加速比实验。

保存 head 消费者现已完成新的隔离构建和真实 stdio MCP 验收。唯一主构建约 98.706 秒，唯一筛选测试构建约 181.224 秒，5/5 指定测试通过，2,831 个未选测试未运行；本次没有全套 release 或 no-default 验收。构建 worker wall 291.310519100 秒、整个 cgroup CPU 342.144303 秒，实际 memory.peak 6,185,078,784 字节。新研究二进制为 93,374,400 字节、SHA `ac8165cb5bda042f02f8cd07d4228c42fa50628e0e7563a38622e0bf9bc14042`，没有替换原生产二进制。

新二进制的一次真实 MCP 会话完成 10/10 调用：父锚点、D 补丁、错误 profile/版本/kernel 拒绝、D 保存 head 验证、同 key 内容冲突拒绝、成功重放、零 head 预算下的原 inverse 恢复和失败重放。实际仅新增 1 次 head、1 次 argmax，共 323 行；另有 3 次 HIA F32 patch。复用的 71,110 行与新执行行合并后得到完整 71,433 行策略，SHA `551831eb2d9d41cc8b0fbc4ee5cb0ffc98b48ce2457d4ccbf922cbe259cc98d7`，与原 D 策略一致。

成功和失败的同 key 重放都保持原语义，不追加 native；零 head 预算拒绝后完整 17,592 字节父权重恢复，所有不可变 generation 的完整字节不变。该零预算只针对本 trial 的 head，不代表整场会话没有 patch native。新 Actor、价值 DP、优化器、编译均为 0。原 D planning=false、quality_admission=false 继续保留。中断后 journal 恢复路径已静审，但本次没有 crash injection。

原 `STDIO_RESULT.json` 为 2,558 字节，SHA `f606461ff7c5c964e9880f47389d889dd0a4f7e44eb4d71896b1bd55ee01843c`；MCP wall 11.116197395 秒，cgroup CPU 增量 5.862987 秒、memory.peak 471,363,584 字节。逻辑 parser 9 次来自成功分支推断，未作 OS tracing。所有完整 RPC、日志、失败和回滚原件已留存；源码与公开证据在 [运行时提交 363f76f](https://github.com/TrillionniumFoundation/hepta-runtime/commit/363f76fb177630fe0b4ce58fc7da0ecb4ceb95aa)。这闭合了保存 H/Q 合同的实际 MCP 消费链，不是完整 Actor 或生产采用的资格。

事务、离散图和已实现 HIA 入口有实际执行证据；现有 ridge/Cholesky/QR 与部分线性求值仍用 Rust 浮点。整数、buffer、bool 操作与机器码后端不自动构成完整 F32/F64 优化器。

新增 34×64 位整数 HIA 稳定筛查已完成阶段 1：一次汇编、发射和实际链接，82 次原生调用包含 14 个正向 batch 的 9,234 行及 68 个拒绝控制。返回字节与独立整数参考一致，scratch 清零，输入、输出边界与拒绝时的原输出保持通过。原 ELF 为 71,848 字节、SHA `160a8d6f14451966c6c6b0287b031ef577382dfded445762cce758fbbdd184a9`；RESULT SHA 为 `6e45e194681cf5a57a5ab88272b82d3c3364065d0d017a0d4f7e0253ca2e7895`。监督 wall 4.784061123 秒，最大记录 RSS 40,456 KiB。新增 Actor、head 点积 oracle、DP、优化与模型写入均为 0。源码与阶段 1 证据已[推至 c7984b1](https://github.com/TrillionniumFoundation/hepta-runtime/commit/c7984b1aae2fbd9eb32b0ade9d54a59808d8da4b)。

该整数内核直接在有界多字整数中计算存储参数误差和保存分数间隔，不依赖 Python Fraction 执行每行筛查。独立协议 `f46b9963cc02ca396119c98a98b5372ac19a3546aca48177ceaa38c80a8bff38` 下，同一 ELF 的保存数据阶段已经完成：36/36 次调用覆盖 D/T 各 71,433 行，两份完整稳定 mask 与原精确筛查逐字相同，分别仍为 71,110 稳定/323 未决、65,463 稳定/5,970 未决；两份返回的父动作均保持原 BP4 策略 SHA `2fdea4188c14e79ffc9ed142061c34dc3d75a4005c1b008c03ec64982c9801f0`。

该阶段 RESULT SHA 为 `8418f692c6f693441a4049faae09e1af0ae3694623e80d5040bf53c2279d2207`，worker CPU 5.758397 秒、峰值 RSS 37,752 KiB；监督 wall 20.805568 秒，已完成 child CPU 5.782515 秒、parent CPU 0.259925 秒。没有新 Actor、H 读取、点积 oracle、host margin、DP、优化或编译；D 的原 planning=false 继续保留。实际科学执行只有一次，前两次源码传输 SSH255 与随后原 SHA 的传输恢复均保留。阶段 1 与本阶段累计为一次编译及 118 次 native screen 调用。完整保存域的数值资格先行通过，后续新的原生筛查器接入 MCP 消费链的实际结果见下文。

阶段 2 完整归档已经保全并推至 [c1b7c4fd](https://github.com/TrillionniumFoundation/hepta-runtime/commit/c1b7c4fd5ccb63b195f5d84fe604f2ef37e5c688)，父提交与 tree 已独立回读确认。100 项原件逐 SHA 核对，完整 Library 包为 [HeptaRuntime_HIA_Gamma34_Saved71433_Full_Evidence_20261218.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-714fcaf31a3c8191bb76ae322a975ac7_8da960a3c0b48191a74898256d846263&account_id=personal)，3,241,442 字节、SHA `aae52c804232827998ff344cc33c76516cf16a9ce738f40eea32dd8cb4fc5bbe`。

Gamma34 原生筛查接入实际 MCP 消费链也已完成。唯一新主构建与唯一筛选测试构建通过，676 份源文件逐 SHA 验证，5 项专门测试全部通过、2,836 项未选测试未执行。新研究二进制为 93,665,480 字节，SHA `161db069d3790b8bcfa57f46ee7550d9d23ba1ccdbe500a43101bf0b41b23496`；构建 worker wall 379.766235718 秒，cgroup 累计 CPU 350.005922 秒、实际 memory.peak 6,223,155,200 字节。旧已安装二进制保持原样，没有把这些定向测试称为全部发行验收。

随后同一实际二进制在冻结协议 `aaed0e5e378da07ca57bdf9c296445b7cc8d8b1de9c8df7bb78da84b03d0d164` 下完成一次真实 MCP 会话、12/12 工具调用。足额预算分支执行 18 次 screen、1 次 head、1 次 argmax，完整 D 策略与原保存动作相同；预算 18 分支实际执行完 18 次 screen 后在 head 前拒绝，调用原 inverse 完整恢复 BP4；预算 0 分支在输入准备前拒绝，再由原 inverse 完整恢复。三个完成请求的同 key 重放均返回原结果，错误 profile、generation、caller kernel 及同 key 内容漂移均被拒绝。没有实际 crash injection。

总计为 36 次实际 screen、1 次 head、1 次 argmax，覆盖 142,866 个筛查行与 323 个 head 行，另计 4 次 HIA F32 patch。11 次逻辑 parser 是源码分支推导，没有伪称 OS tracing。完整策略 SHA 仍为 `551831eb2d9d41cc8b0fbc4ee5cb0ffc98b48ce2457d4ccbf922cbe259cc98d7`；两个失败分支恢复的完整 17,592 字节都等于 BP4，所有 generation 原字节不变。实际 runtime 不消费外部 stable mask，也没有 host stability margin 比较。

本次原 `STDIO_RESULT.json` 为 3,688 字节，SHA `37f7d8afac9563cebc2a98e9959f8d803d884487905db9dace84726a14f2b05e`。worker wall 18.475503394 秒、parent CPU 1.470687416 秒；cgroup CPU 从 0.114273 增至 7.443362 秒，区间增量 7.329089 秒，实际 memory.peak 403,009,536 字节。新增 Actor、价值 DP、优化器、点积 oracle 和编译均为 0。D 原 planning=false、quality_admission=false 保持；通过的是编辑/筛查/拒绝/回滚的研究运行时合同，没有发生生产模型采用或新的模型质量提升。

这次完整构建及 12 调用验收已推至 [hepta-runtime d1ff33b7](https://github.com/TrillionniumFoundation/hepta-runtime/commit/d1ff33b7ac20ed5221a2093a84f5268f8a0cc0e7)，commit/tree/parent 已独立回读。完整保全包为 [HeptaRuntime_HIA_Gamma34_Consumer_Full_Qualification_20261218.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-79df8375d1988191b5a9fb3d6eeddddc_8da960a3c0b48191a74898256d846263&account_id=personal)，1,380,929 字节、SHA `044b62e19174defd648d754d8ef92c890e0d903f22ad5d6bd5d498e95ba11cb3`。

固定T的5,970个未决行曾超过单次2,048上限。分批消费者现已完成隔离构建与实际MCP验收，每批head／argmax仍不超过2,048，按全局顺序消费2,048、2,048、1,874行，全部完成后才发布完整policy。入口总上限71,433状态，最多88次screen/head/argmax调用。

678源文件逐SHA核验；唯一主构建94.584秒、筛选测试构建164.657秒，5项通过、2,841项未选测试未运行。构建worker wall284.359461771秒，cgroup CPU328.056696秒、memory.peak6,515,937,280字节、OOM0。新研究二进制93,613,528字节、SHA ddea2f55fc1a79906776c6895dcb30a20cb4be30643459ef15d9fb6ff8cbcdd4，原已安装二进制未改。

唯一8调用MCP会话完成T三批、成功重放、预算20第一批后拒绝并inverse、失败重放、非法预算89早拒绝及同key内容漂移拒绝。5,970个实际head行与65,463稳定行合并后的完整71,433行策略SHA e167f733f4bcad5c8ac0d46cccac6ad384d21d7d8248a50249f1f48a68180fd5，与原T相同。预算20分支执行18次screen及首批head/argmax，在第二批前拒绝，完整17,592字节恢复BP4，没有发布部分策略。重放不追加native，所有不可变generation原字节保持。

整场36次screen、4次head、4次argmax共44次native，另计3次HIA F32 patch；screen142,866行、head8,018行。worker wall27.875717331秒、parent CPU2.364106514秒；cgroup CPU从0.123109增至9.949841秒，区间增量 **9.826732秒**，memory.peak443,662,336字节、OOM0。9次逻辑parser来自源码分支推断，没有OS tracing。MCP由EOF正常退出，没有fallback signal或crash injection。

T原planning=true、quality_admission=false、production_adoption=false，D原planning=false均保持。新增Actor、DP、优化器、点积oracle、世界及模型质量实验为0。结果SHA1612a46758c19a6ef9e5c9ff2214d9c0f50350ab55b088285dc2295f386dfceb。代码和公开证据已推至 [hepta-runtime a3fcff8f](https://github.com/TrillionniumFoundation/hepta-runtime/commit/a3fcff8f233954cee50b200d989f9411eff1e55f)，commit/tree/parent已独立回读。完整包为 [HeptaRuntime_Batched_Head_Consumer_Full_Qualification_20261218.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-368c4bfdf6e8819190a19571a6eed0a7_8da960a3c0b48191a74898256d846263&account_id=personal)，1,618,309字节、SHA9e2904ec80a5233adaa77fb69c6571ca15924230a671b136703c5d5d89de1330。Root核验了外层20项内容和内层198份原件；完整93MB二进制留在远端并绑定SHA，不在该压缩包内。

完整 HIA 数值路径还需要区间非线性与线性代数库、完整跨后端舍入资格、真实 Actor 到策略图的绑定和生产安装验收。保存 H/Q 的研究入口已完成上述实际 MCP 验证。给定图的可达 bitset 不能单独证明图由目标 checkpoint 产生，也不能代替 NDU 准入。

已有 semantic replay 桥能原生重建一个受限 renewal 模型的 85 特征、49 hidden、Actor、legal mask 与 teacher，并拒绝调用者提供 hidden/target。它的 endpoint/current-at-due/sensor-only repair 语义和 binary64 路径，不等同 First-Passage/Reset，也尚未与 cohort safetensors 的 F32 执行绑定。已有 guarded linear patch 对有限 supplied rows 的失败回滚，同样不等于整个 cohort 的独立质量准入。

此次 patch/reach/head 原生资格限定 Linux x86-64 ABI 和隔离研究二进制；新增保存 head 入口的真实 MCP 验收已完成，生产安装与模型采用仍未执行。HIA 程序 generation 的 adopt/rollback 与模型 incumbent 指针切换是不同事务，不能互相冒充。

当前已具备可测试的原生执行/回滚骨架；自主理解任意大模型电路、全局最优编辑和生产自主采用仍未闭合。

### 9.1 精确KKT整数入口：失败保留与59次原生验收

新入口用34×u64 magnitude加规范sign验证原Direct D见证：147条stationarity、4个非负乘子及活动等式、3423条不等式、294个box、147个RN32词与1138个fixed比较。共同分母1541bits、输入幅度小于2^1600；中间量定宽证明、H的2^-69网格、D可被2^150整除及midpoint tie规则均落实到HIA整数检查。完整输入来源与分批覆盖由host绑定；kernel本身不冒充JSON/ZIP解析器或SHA鉴权器。

Root完整审读14份Python生成/执行/参考源、协议和整数backend合同；独立只生成符号HIA文本一次，96,069字节与冻结产物完全相同，未在该核对中编译或执行fixture。WSP另行静审新展开HIA与旧资格primitive前缀。83成员完整源/编译器/五份原输入已保全为[HeptaRuntime_Q147_Exact_KKT_Source_Frozen_20261218_v2.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-59fb867a53cc8191ae9a302b89971c1e_8da960a3c0b48191a74898256d846263&account_id=personal)，1,231,543字节、SHA319859abcddb6b56541b6a7517c6247cd806a4f18f54c869623e87797f11bd00。

首次真实资格v2的54个synthetic oracle检查通过，54个控制及5个实际见证wire全部冻结；assembly=1、emit=1后，导出表多出纯标量helper kkt_finite_word_gt，在预定单borrowed export检查拒绝。link=0、native=0，尚未证明真实见证通过原生验证。RESULT SHA81b3246e26f0c444166cb7ae07598606e80bca58f79d8b03fa364a5a920955e9；完整已收child CPU2.863655秒、parent CPU0.391922秒、总wall6.792745313秒。

最小修复沿用旧argmax已资格的内部helper模式，只给比较器加入unused readbuf context并改两个调用点，算术及54控制/59wire不变。独立v3复用冻结输入和原oracle结果，单次执行exit0，59/59 native通过：10个正例、35个结构拒绝、9个证明拒绝控制，加原真实核心与4个分批见证。实际覆盖147 stationarity、4非负λ及活动等式、3423完整不等式、294 box、147 RN32和1138 fixed比较。新host oracle、真实见证编码、solver、Actor、DP与权重修改均0。

真实ELF为113,528字节，SHA3fdc504e768b2ecad5392b72f992da973488ee82605c6d92ab08777739629d2c；RESULT SHA9d598cfe4eae2ab6efe749647f3ab8614a4674efb9ce5c2faade2362617e192f。v3监督wall11.005259949秒，已回收child CPU5.154015秒、parent CPU0.398520秒；59次native墙钟合计7.310071394秒，其中五次真实证据4.760642672秒，进程RSS40,588KiB。累计两次资格assembly/emit各2、link1、native59、synthetic oracle54；约8.808112 CPU秒和17.798005262监督wall秒只代表这两次资格，不代表全研究。

该结果证明原连续冻结内问题的唯一最优点与RN32见证。旧Direct D planning=false、quality=false、production=false保持，不扩展为F32格点或NDU全局最优。完整[HeptaRuntime_Q147_Exact_KKT_Qualified_Full_Evidence_20261218_v3.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-7fbeb289efd48191970dcd386197c78c_8da960a3c0b48191a74898256d846263&account_id=personal)为4,340,152字节、SHA2163dc3347e2511edd8bc69a92bf6adc5988b414fc171dd96400bb79a7e42f97，含277成员与原v2失败152成员嵌套包。Root逐项复核276份清单内容与ELF，并核对嵌套原失败包SHA。

源码与25份公开结果已推至[hepta-runtime 4cbc7011](https://github.com/TrillionniumFoundation/hepta-runtime/commit/4cbc70117d64d93312cf2bdfdd4d73929122bc31)，root独立GET确认ref/commit/tree/parent。该ABI接入MCP版本化证明消费入口的工作正在进行，独立内核验收不等于已经完成该集成。

### 9.2 原生KKT与MCP消费者的实际集成状态

12月20日已恢复原合格整数KKT实现及实际消费者增量。消费者绑定问题版本、完整覆盖、cohort generation、创建请求身份、whole-proof预算及不可变journal。原源码复制在95秒alarm中止，留下532个正确原文件、0 formatter；独立只读对账后，同一root只补146个缺文件，应用同9个源码增量，唯一formatter成功。实际684文件18,022,172字节清单SHA为f66e88dac031cf90b0bb3f3e74aa70e2f4846ae1e71d59a9f1de6e04cced7db0。

隔离main all-features构建与原5个身份/协议测试已经通过。第一次真实MCP会话完成BP4 anchor和D generation1两次patch，第3项工具名q147被request_audit仅允许小写字母/下划线的校验挡在handler前；原失败未执行KKT，继续保留为失败。

最小修复允许规范工具名中的ASCII数字，保留其他字符及长度检查，只新增两项回归测试。修复后684文件18,023,341 B清单SHA81f5a1f852cedf261f10021c50ead1a8a22d767cbceeaa903645b3746970e84c，main和2项测试均exit0；旧5项与旧59次内核验收未重复。新二进制94,763,328 B、SHA b2eacdf7e84af91e89ce0e393fa292f79a811539d64bfa760263a50f884e4351。构建driver wall588.759秒，实际cgroup CPU884.038864秒、memory.peak6,535,467,008 B；parent CPU和systemd末尾内存不代替全程成本。

随后复用原15份状态与原两个artifact，完成剩余9工具/11RPC，exit0、driver wall12.246694秒。新增5次原生KKT、2次F32 patch、4次按成功路径推断的parser；跨两个会话合计12次物理工具尝试、16RPC、5KKT、4patch、7次推断parser。budget4在0次KKT前拒绝，并由原inverse owner恢复完整17,592 B BP4；成功/失败同键重放一致，改预算、错问题/创建身份及generation2借用generation1证明均被拒绝。正常EOF退出，未测试崩溃恢复。

Root完整读取5062 B STDIO_RESULT（SHA b08589ef80e99e8efe03e89c420fbcba89b8e3f529e9898beb76a756d2d03a75）与62文件owner/journal清单。续验实际cgroup CPU5.832580秒、memory.peak462,442,496 B。该结果闭合固定候选的原生KKT消费者事务验证，D的planning/quality/production仍false。

已验收的11根源码现已集成并推到hepta-runtime的04e1f8d2e93515980a0cbf3c2cd87eaef4109304；后续0b2508a937dcd5245c4401eb1f7d074599268c20补充完整回读和Library索引。684构建输入18,023,341 B逐件一致，40个公开文件及外部26个ACT文件保留。Root另完整读取10355 B报告；未因Git集成重复构建或旧测试，生产安装及完整Actor仍未完成。完整132成员/131清单文件私有包890906 B、SHA77f3d3b2b25450aa616901b8c881cac51753ea6fd623a54d7ca5b2a2f5bd3c87已存Library。

main的最新定点审阅固定在9b849ab60cb26677831b3fcac409317093e9585e，核对26份相关源码/文档。新增CellPopulation、执行journal和queue cost恢复可为cohort所有权提供工程结构；现有CLI的≤64维Q24仿射/标量SequenceReader并不是85→48→4 F32模型。研究、NDU/Bellman/plasticity数值树未因此更新，不能将这些入口视为新的训练收益或原生完整Actor证明。源码reset也不自动等于模型权重及动态Belief状态的联合回滚。详细差异见 `qualification/wsp_neuron_main_delta_20261220_6016`。

### 9.3 共同终端区间规划器的24项原生资格

新planner完整实现终端q4/q5−c，其余分数不变；返回全局[L,U]、开闭端点、极端来源、全部独立失败位图及F32交集。它使用34×64位有符号整数表示全部有限F64的2^-1074格点，三项和差最多2100位，容量2176位。输入最多2288状态、11440比较、366336 B，输出21312 B；F32两次整数二分最多64步，±0按数值合同合并。

完整HIA源码106063 B、SHAfbef73cd431a93547b81621374f562a7daa6a9c3188b5bf559bb986f4aafc0ed已推hepta-runtime 65137cbd9709cf0bdfb6d4ab65edd4539a48ee10。执行方案v1在独立审查发现linker wrapper另建session后、任何编译/fixture/native之前作废。v2改为按PPID闭包及已观测(pid,starttime)跟踪子进程，仍保留短命未观测子进程的计量限制，未把采样CPU当成cgroup硬限额。

冻结70项完整行为输入后，唯一有限原生运行已完成24/24：19语义例与5拒绝例。19份独立整数参考、24次目标调用、全部输出/输入canary及浮点环境核对完成；19个语义输出除有界二分计数外完整21312 B相等，5拒绝例输出全字节未动。24次目标调用之外，还计入72次fegetenv和24次fesetenv；这是计量辅助调用。

本次assembly1、顶层emit1及wrapper内部reemission1，共2次emit；实际shared link1与linker版本查询1；ELF load1。新ELF129576 B、SHA89add1cd5096646e00d2ec6a3b6ea22de3c463c36478e73623fa7bdfe2e34786。RESULT13199 B、SHA8d2e3a2add1ef3a47928a64194371b9ccc3be61a50bc6ce8b56a2a5c7720a916；逐调用结果20582 B、SHA7d1030401483ea8d8135771646a755568ff21f7ed09fdbe4aaedfaccf64f2d8e。worker CPU4.427316秒、已回收子进程CPU0.268827秒，worker wall17.423920974秒；wait4总CPU4.792585秒、group wall18.984330224秒，launcher自身CPU2.824298秒、总wall22.757059127秒。这些口径分别保留，不能相加后冒称cgroup测量。16:07:33 UTC正常exit0，全部源pins保持。

本次模型、Actor、DP、优化器、checkpoint编辑均为0；旧KKT59次与684源码构建没有重跑。24项证明该实现对冻结合成合同的功能正确性，真实50状态随后复用同ELF完成一次独立冻结调用，见9.4。8.35已完成的是独立参考数学检查，不能在真实调用前把它写成原生实际checkpoint验收。原2288集合STOP前提行数仍为0，当前模型质量、全局NDU和生产采用状态保持。

原生资格及工具终态已推hepta-runtime提交818af98c1c2d1bf4d707b254f991ddac20853739，Root全文回读一致。完整310成员包802549 B、SHAd7dc51ede0ca18a1731736b5e96c84719a5dae1027b00bab6318c5cc102c8d27，Library标识libfile_fde3_f-18604dca50548191b2a50dbca3b88bde_8da960a3c0b48191a74898256d846263；4977 B报告另存libfile_fde3_f-240f195f335881919f6ba6e0c826e430_8da960a3c0b48191a74898256d846263。上传前已核全部成员；原发布时断线使本地Library版本xattr未完成；恢复后已实际补齐并核验，追加回执保留两种时点。

### 9.4 真实50状态的原生资格通过

39项17,259,947 B依赖冻结后，纯序列化CPU1.234241757秒、wall2.171426595秒，未重算分数。唯一key wsp601614-hia-common-actual50-20261220-v1复用同一ELF，正常exit0：1 ELF load、1 target、1 F32-only参考、3 fegetenv/1恢复；compiler、旧24/59/684、H/head/Actor/DP/argmax/权重修改全0。190比较及端点归属与独立exact RESULT一致，21312 B输出除另有上限检查的word29外逐字相同，二分64步≤64。L归属2117闭端点，U归属2263开端点，实数及F32交集为空；全50独立失败位图0，输入及canary不变，MXCSR8096→8096→8096。

worker CPU0.915442秒包含于wait4 CPU0.950961秒；内部wall6.052518386秒，launcher观察worker wall7.310947496秒；launcher自身CPU0.846462秒、总wall8.218224316秒。RESULT3230 B、SHA7252052f13fa33759c37281c3071bc512bf324b0c4467857b5245d226b6c426c。18件资格文件已推[hepta-runtime 14e19209c790b68614848742932332f6cce116de](https://github.com/TrillionniumFoundation/hepta-runtime/tree/14e19209c790b68614848742932332f6cce116de/experiments/weight/hia_terminal_common_interval_20261220_v1/actual50_qualified_v1)，完整回读；62成员包206504 B、SHAeb6c7df79a1d642c716627db92c8153125272874af175dc418d116a9e6782610，Library libfile_fde3_f-ebf07321bc008191af468768f4361e87_8da960a3c0b48191a74898256d846263。score-offset参考合同的原生绑定已完成，尚无新Actor参数或NDU增益。

### 9.5 正收益F64候选的类型与价值迁移

8.36候选是gzip JSON中的F64参数，原freeze_absolute_Q以np.float64及保存重载uint64逐字一致绑定。现patch只支持F32/F16/BF16，HIA packed-patch为4B before/after、40B record；保存头profile为F32参数扩成F64顺序计算。静默转F32或仅改profile名不能继承同一候选资格。原forward NPZ无H，当前2288行不能代替其13452状态输入。

已独立静审通过的F64顺序头合同含48乘、48加和bias共97原语，要求RNE、渐进下溢、无FMA。|h_i|≤1、|w_i|及|b|≤2^500时，4倍原语粗界先保证中间量≤2^694；令u=2^-53、η=2^-1075、S=Σ|h_iw_i|+|b|，误差≤(100uS+100η)/(1−100u)。S须精确或有向上包含界。保留动作a对b<a需分差>εa+εb，对b>a可≥，LP slack不替代winner margin。

若原13452完整节点、H成员映射、mask、law、payoff和transition绑定且逐状态动作不变，则DAG逆拓扑归纳使原价值全部相同，可继承66次DP而新增DP0。仅保reference-safe集合不足以继承确切增量；Reset循环另需唯一解条件。gzip回滚恢复原父artifact字节，不能假设重压缩逐字相同。

原稿8032 B、SHAbaf5a02fae44dde407691fceed829e6eb6460712c7dc3f175bdc2282144c1071与独立审阅6817 B、SHA3e359c1e3ce6bac8cc836123032dd64ec303a0a67aef79d4755763c1a9859bc2分别保全Library libfile_fde3_f-598340062594819197b7771c32aeb4e1_8da960a3c0b48191a74898256d846263、libfile_fde3_f-73a6d2efa3088191a02c67c276dd959b_8da960a3c0b48191a74898256d846263。独立F64 ABI/头/typed patch正在实现，尚未计为构建或候选迁移结果。

### 9.6 独立F64参数ABI、头和typed patch源码已发布

[hepta-runtime a9eac32d](https://github.com/TrillionniumFoundation/hepta-runtime/tree/a9eac32d759048370d84f298e88865252ab2199e/experiments/weight/hia_f64_q147_bridge_20261220_v1/source_preparation_v1)已发布21件源文件并完整回读。13份Python、25,712 B HIA源码及52份原编译器源共同冻结；完整96成员准备包333,707 B、SHA4c144d208320e2099cf53282d184363e023179a71e157b6c394ecc918c77e2ca，Library libfile_fde3_f-f71a0dafc47c8191b4e991505c83790e_8da960a3c0b48191a74898256d846263。根已全文静审ABI、顺序头、typed patch、独立参考和事务核心，核对66件源码pins；这是源级准备，尚未计为构建或原生成功。

F64头读取147个uint64参数字和固定H49，每批最多2,048行；typed patch使用64位before/after，先验证全部原字再写，完整196头快照保留B49。事务核心绑定原R3/候选gzip字节、非Q字段、完整范数与实际输出，逆补丁恢复原始父工件；真实Rust/MCP owner发布仍待完成。冻结资格是13头用例、14patch用例及有限独立参考／事务检查，旧24/59/684项不重复。8.43新点另可评估复用既有F32参数→F64顺序头，须绑定实际模型与输出，不能从参数可表示性直接宣称通过。

### 9.7 原13,452状态的保存输入来源已核对

根唯一冻结核验返回SAVED_ORIGINAL_MAPPING_VERIFIED：33世界、13,452状态与8,202组完整成员顺序、H字节、mask、state/tick和世界来源全一致。原捕获源码使用fit53_A父模型并清零W1第3列；按该规则变换后的非头部字段与reference、R3和旧成功F64候选一致。旧成功点与R3的40,356个固定STOP/Call/Put字全同，Q147改变、B49不变；保存动作合法，本次未重算argmax。

实际CPU1.56195524秒、wall1.5717970350015094秒、最大RSS136,836 KiB，3原归档前后SHA不变。模型前向、H重算、head、Actor、DP、优化器、原生调用及新候选全0。完整H原始字SHA1ad85edbb4a1d95df1403a6e61a6b7eecdfe0d0d77631ea01b92c46ea1747df4，分组H SHAe68c672acd9b4dd363e64b390f4635c0f9a5013ca3229cd9a25bf7a7777e5c76。此结果补齐保存H上的验证来源，不宣称当前平台重新执行body也会逐字相同。

完整8成员包22,294 B、SHA05cbf10b51dc8180f915b1e4bebf9dfb1482c769aeb62ac90b58befac0aa01e8，Library libfile_fde3_f-d59dd8f52718819190b2b3b384712ff8_8da960a3c0b48191a74898256d846263；说明5,644 B、SHAf1605b014ebd5a1e610d8a53a7f3aa7428a9fc273bae07658f8d90a85077f861，Library libfile_fde3_f-aa4fc482a17c8191bc5bb062fb85dda4_8da960a3c0b48191a74898256d846263。原3输入大包按原Library身份引用，未重复科学运行。

### 9.8 独立F64头与typed patch的27项实际资格

此前9.6的源码已经完成27/27原生调用资格，其中13项head、14项typed patch。独立F64 ABI与现有F32参数传输保持不同身份，原F64参数不经过F32舍入。完整原始资格归档已保留，Library标识libfile_fde3_f-4eeb9b6e535081918202cad2cc628245_8da960a3c0b48191a74898256d846263；根复核为libfile_fde3_f-ec157de3870c8191bf68103ee72fdb33_8da960a3c0b48191a74898256d846263。该结果是原生接口资格，尚未执行F64真实MCP所有者或生产恢复。

### 9.9 量化稳健点的13,452状态原生动作与价值迁移

同一已冻结F32候选57645267cdc92df5504804a9bfde44fe4debc46688fd70a45c58b8c591624156，全部147个存储权重精确提升为F64后，实际执行7次HIA顺序head与7次原生argmax，共13,452状态、33世界。14/14调用完成，动作差异为0；30,254个Q分数字与原BLAS不同，40,356个固定终端分数字全部相同。没有把动作相同写成分数字相同。

完整mask、原保存H、非Q/B49参数、law、世界和DAG合同均绑定，因此可由完整策略相同继承已保存的66条law价值，无需重新求DP。继承的是同一已曝光设计问题：10状态的20个state-law提高、1世界的2个root-law提高及reference全状态保留。完整当前平台body／状态表示、Belief前向以及新环境不在本次资格中。

worker CPU1.845412秒、wall1.686242004秒；wait4子进程CPU1.865972秒、wall1.870138014秒与worker统计重叠，不能相加。完整201成员归档为38,485,472字节、SHA5b3cca8b198536d5688c5f85d619a701c9c4e125147e71bf70e706d527889fe2，Library标识libfile_fde3_f-c23aa39c440881918c622b20e5e703bb_8da960a3c0b48191a74898256d846263。

hepta-runtime已发布提交0e6f0ad6aed79a4751b9790b7b21c6bfe2e64014，51个文件全部远端内容回读通过。代码和实际标量结果位于experiments/weight/hia_quantized13452_policy_transfer_20261220_v1/qualified_v1。

### 9.10 B49真实所有者编辑与恢复

8.45的相同候选已通过一次实际MCP会话：weight_cohort_patch与weight_cohort_restore各1次，每次49个原生F32记录。编辑文件全部17,592字节等于冻结候选，恢复文件全部17,592字节等于BP4；49个参数字共181个实际字节变化。两份原始manifest、intent/outcome、native输入／输出身份及规范逆请求均经收回后独立检查。

所有者传输半径1.5围绕BP4，独立科学R4门围绕R，两者分别验证。实际驱动CPU1.325859648秒、MCP子进程CPU0.333021秒、wall5.692956198秒，cgroup峰值317,698,048字节。未调用模型、优化器、DP或构建。恢复是完整质量尚未准入时预先规定的研究清理，尚未验证根据真实质量失败自动触发的生产采纳／回滚，也未切换在线指针。

完整实际证据包Hepta_Belief49_Actual_HIA_Owner_20261220.private.zip为2,940,693字节，SHAde6adff82033d8f994ef47289491e2a345e4d19f317362b1beef7626bc64bde4，Library标识libfile_fde3_f-4604338a635c8191beaa2267e3b426be_8da960a3c0b48191a74898256d846263。逐项报告Library为libfile_fde3_f-30467bc348a8819186b2f8f1c67af5a1_8da960a3c0b48191a74898256d846263；v29目录belief49_owner含实际代码、原结果和独立保存字节检查。

### 9.11 原生完整Belief数值链的14项实际资格

新HIA模块从49个F32参数和48维保存H实际计算顺序线性头、clip、sigmoid及Call／Put双终端，未复制已算出的terminal。唯一有界功能执行14/14通过：1批12行完整B49、1批32行probe与12项精确拒绝。28个输入映射物理只读、42个映射边界、全部输入输出原字和完整u64 ABI返回均通过。valid_head12在MXCSR=0xffe5条件下仍等于RN／gradual参考并恢复原环境。

使用固定ln2分解、Taylor16和53轮u64正确RN倒数；44行独立有理数包围分别验证概率误差<2^-47及双终端误差<2^-46。实际44行最大概率误差上界约1.295674097e-16；这是这些样本的上界，未扩大为全输入域的更紧界。原NumPy与本顺序路径不由此变成普遍逐位相同。此次没有运行checkpoint、body、Actor、argmax或价值DP。

ELF50,912 B、SHAef57f123f94f2190f8715d7bb6b0266acb856e30a1c7d436c2d9aaaed3c02761。worker自身及已回收child CPU合计2.341751秒，launcher wait4 CPU2.365024秒与之重叠；child wall2.422707199秒。原始结果15,425 B、SHA994c3cf8156872a474a74e07a8cdb48f39a59cdc6397b989af43ced0ed37d662。完整180成员包440,087 B、SHA2b8e3078ee2dfc99ba4fcc461b54b6847ecdd000d390d9e0c3d82818f0cc21d7，Library libfile_fde3_f-2baf40b10288819197f1ed7d4ede052d_8da960a3c0b48191a74898256d846263。Root随后保存原字独立复核另入Git，未倒写进已封包归档。

48份UTF8源码及实际结果398,527 B已推至[hepta-runtime f78cb7e8](https://github.com/TrillionniumFoundation/hepta-runtime/commit/f78cb7e82b1fc8597b0045cd553953987740309a)，全部远端内容和Git blob身份一致。关闭的是该数值链有限合成功能；8.48的86回退仍触发质量拒绝。失败质量结果到隔离所有者逆补丁的真实条件触发流程正在准备，原先预定研究清理不改写为已实现该流程。

### 9.12 真实质量失败条件触发的49字原生逆向恢复

第一次真实会话已经创建b980候选并完成一次49字原生patch，但保存质量校验器错误地假设所有行身份只有四个字段，在fresh128的六字段身份处失败，因而当时没有完成质量判定，也没有触发inverse。原失败会话、候选、成本和全部产物保留。后续只作域别身份schema的最小修正，沿原候选与原restore request identity继续，不重新patch或重算模型。

续验完整读取原2,288行配对Q，核对4,576个两臂目标结果后，确认2267→2186、5修复/86回退，原质量门给出拒绝。该拒绝先于MCP restore发生，随后实际调用一次`weight_cohort_restore`，经49字原生inverse生成新产物，全部17,592字节精确恢复BP4。原b980产物及65项旧输入保持不变。新增patch0、模型/DP/训练0；这是真实条件触发的失败恢复，不是无条件patch后restore的演示。

续验parent CPU1.304646037秒，已回收child CPU0.28143秒，wall17.188153573秒；归档前cgroup观察CPU1.828718秒、peak239,149,056 B。不同统计窗口不求和；最终aggregate因unit已不存在而保持UNKNOWN。原第一次失败wall35.53197秒和其成本单列保留。

原生研究二进制、质量门和恢复source/result已推[hepta-runtime 557e3739](https://github.com/TrillionniumFoundation/hepta-runtime/commit/557e3739fd3b4c3d2b62391dcf309e76f9d7043f)，36文件120,738 B全字节/Blob/ref回读。完整18件外包3,074,598 B、SHA989214a2b9420f5f0cbd07ac45cf9af7c57b9f9916bbc3cc85010624fc0af8a0，Library libfile_fde3_f-dc43e5232a148191ade40fe010a043fd_8da960a3c0b48191a74898256d846263。root独立复核97件内包、原小文件前缀、canonical inverse与完整BP4原字，静审回执Library libfile_fde3_f-422f208e7c588191ae0791f6ad4d34ab_8da960a3c0b48191a74898256d846263。

该结果关闭这一次研究所有者的质量失败恢复环节。生产incumbent指针未切换，崩溃恢复和任意失败场景尚未因此取得资格。完整真实2,288样本的native Belief数值迁移正在另行准备，不将14项有限数值资格或这次inverse成功冒充全模型原生迁移。

### 9.13 真实2288行的原生Belief-only迁移

两套固定模型BP4与b980沿原保存H48，分别完成一次原生B49 dot/clip/sigmoid/双terminal和一次first-legal argmax，共4个target、4576行完整链和4576行动作。Q0..3保留原NumPy保存字，没有native Q147、body或law重算。全部4576个logit原字与独立IEEE整数参考相同；4576次独立有理sigmoid包围和13728个误差比较全通过。最大实际概率误差上界约1.4646169972257195e-16，两个terminal约2.929233994451439e-16，低于冻结门。

与保存NumPy相比，BP4/b980的logit分别1703/1774个词不同，概率967/996个词不同，但全部4576动作及matches逐字相同。因此质量结果仍为2267→2186、5修复/86回退、91动作变化；原SAME50仍46→50。迁移成功保持了原质量拒绝，没有改善候选质量。

首次原请求因误读ROW_IDENTITIES的顶层JSON封装，在ELF/native/reference均0时失败；原失败完整保留。续验只修正domain_codes/rows封装，静态逐行核2288身份后保持同key，以原前驱13文件和预算扣账执行。续验wait4 CPU8.104425秒、worker CPU8.090198秒、group wall8.376263481秒；原失败wait4 CPU0.281883秒、group wall0.314395457秒另保留。不是把重叠观测相加，也不称核内累计配额。

根读取完整RESULT/REFERENCE/QUALITY，核四次完整返回与输出SHA、全部参考flags31和4576实际动作原字。根复核2928 B、SHA59ff2455962ea27c4921843a7d384faa0ee2ed85381359a3b934502e0645c3f0，Library libfile_fde3_f-fc17cbddef688191864d888dcc4d64ee_8da960a3c0b48191a74898256d846263。当前闭合范围是固定H上Belief-only有限数值与策略迁移；完整原生状态表示、递归Belief/Reset、NDU与生产owner仍须各自证据。


### 9.14 原生双坐标提议器32项实际通过

唯一固定请求正常完成32/32：10个完成块、1个零行结构矛盾、3个数值拒绝、18个写入前拒绝，527行尝试／523行提交。全部完整输出逐字匹配独立整数reference；3条后继使用实际前驱x/lambda与输出SHA，失败行不提交。d=49/147、M≤36364、block≤512、sweeps≤16及每段1MiB界保持。输入只读、canary、MXCSR恢复通过；固定RN(r·RN(1/q))不自动证明dual单调、可行或NDU最优。

ELF75352B/47f4415cf7a44cf34f2a255f756f1c805c3f281c76178e453983f5ff9d950f28；wait4 CPU10.036093秒、worker self+children10.002794秒、组wall10.399564499秒，重叠CPU不相加。runtime提交78b53d88975f51a45c88b5212172c01261dec525的37文件384915B远端全文回读通过。完整189成员及嵌套104准备包ZIP684319B/b0255d6e8091ff31b5fb490f7fe368cfc03d773fc0b243cbeb55be6d9e909736，Library libfile_fde3_f-08881d2bb838819197d6adf6125f6dbe_8da960a3c0b48191a74898256d846263。root另核138件2133680B清单、32输出和3前驱边，0重运行。

### 9.15 实际939b同题Q147与新训练准备

46686完整检查实际为30281比较、16404固定B trust和全196范数；比较中13165条随Q变化（旧8865＋新4300），17116为固定常量。新L2提议器采用absolute Q147、v=x0=R3_Q、lambda+0，另加原内盒294上下界，M=13459，最大wire716616B／output175944B，原ELF无需扩容。所有常量、trust和范数门继续保留。

原148维LP最小化L∞；消去t可保留Q可行域，却不能简单删t列后复用epigraph行，否则会锁Q=q0。新原生L2与新1000步softplus Adam均是明确不同的优化目标，使用同起点、参数盒及末点接受合同，不冒称同前瞻硬预算。历史939b不重求LP，不给优化器作起点。原25个微负tightened residual保持，量化模型通过不能倒推连续内域exact非空。

两个完整原包已恢复，最初10件无损数据共7960605B、最大3031945B；原H/C_Q147/参数/witness/界的身份不变。完整共同编译器、worker和最终输入仍在冻结，当前0新Adam／实际Q原生／候选／Actor／DP。方法、训练内核和接口静审已保存，详见本版q147_matched与native_interface目录。

### 9.16 同题共同编译与原生最小改动后验

独立全源审阅和字节复核已通过新compiler-only入口：13个原输入合计8,011,250字节，协议SHA为aec32c81a007527c84c1f239de873da597aa5032d743207ecadbbfca3aaa0cab。13165条Q比较、11094条旧常量、6022条新常量、16404条固定B信任条件共46685条完整保留，另保留原头范数门（合计46686项）。相对已审共同编译器，仅保存此前已计算的trust d、父参数原数组和group中心引用，数值逻辑未变。此次准入只允许一次共同编译，0训练、0求解器、0候选、0Actor／DP，并继续保持Fresh6未曝光；准备与root复核完整Library为libfile_fde3_f-9055259065408191954b0e6f06d9561f_8da960a3c0b48191a74898256d846263。

共同输出保留7份完整稠密矩阵块和8份无损共享输入。共享数据以原H、行身份、RHS和686个原参数字重建同一个A，逐行包括有号零并核完整SHA，另承接38483个原始有理数；基础7文件5512723字节。是否满足后继完整8MiB输入上限，须由实际输出及最终程序／协议字节数判定。

新数学推导对Aq≤b、原R3起点v和非负乘子给出d(λ)=λᵀ(Av−b)−½‖Aᵀλ‖²；对完整可行q，gap=½‖q−v+Aᵀλ‖²+λᵀ(b−Aq)，且距同一内域唯一最小改动点的平方不超过2gap。固定二进制原字可转为分母2^1074的整数，严格检查全部松弛和gap恒等式，不要求浮点状态恰好满足驻点等式。完整推导经另一个agent独立数学审阅，数值执行仍以实际结果为准。历史LP、原生L2投影和Adam softplus目标不同，须分别报告质量、首次构造／共享编译及实际数值成本；未取得完整Agent计费记录时不能宣称总经济成本优势。

### 9.17 复用乘子的球域排除与无损多轮保全设计

对当前Aq≤b、固定B49和完整196维半径4，令P为原parent Q147、r²=16−‖B−parent_B‖²。任何非负λ给出a=Aᵀλ、L=a·P−λ·b。若r²<0，固定B已超预算；若r²≥0且L>0、L²>r²‖a‖²，则当前线性内域与R4球不相交。该结论来自球上支持函数，不要求λ最优或浮点驻点成立；等号不能拒绝。

当L>0且a≠0，以球心P为中心的辅助距离dual沿同λ射线达到闭式上确界L²/(2‖a‖²)，这解释了上述尺度不变判据；实际提议目标v仍是R3，未更换初始点。令G=2^1074，T_j=Σ_i Aij_int Λ_i、R=16G²−ΣΔB_int²、N=ΣT_j P_j−GΣΛ_i b_i_int，严格判据为R<0，或R≥0、N>0且N²>RΣT_j²。若后继明确保全已有T、dual_linear和平方和，N可由T·(P−V)−dual_linear计算；未保全时重新扫描矩阵的成本不能写成零。该充分排除仅涉及当前tightened内域，不排除所有真实安全策略或所有NDU修复。完整3593B推导SHA为db123b3875213d3e75a80796cf62a9b99da1327c80942bacd0a7086d16c530c9，经root独立数学复核。

另完成无损多sweep证据设计：每次保留header、全部x、实际scratch、trace及本块λ；不变区只有逐字核对后才引用前驱，失败时保留一次完整输入和输出后停止。按8轮／每轮27块／13459行、64B记录封装、全部最终松弛与元数据上限，17件总量28436864B，低于32MiB。它只是保全格式和字节界的设计；编解码、8轮执行与相应CPU预算均未完成，不据此声称收敛。当前冻结的单轮27次原生调用和预算保持不变。

### 9.18 同一Q147共同编译实际完成

沿原13输入、原entry、原协议和45/46CPU／60wall／1GiB封套，本地唯一common编译实际exit0，parent与child终态均0；科学child1、common started/completed各1。7矩阵块、8共享文件与原OUTPUTS归档共16声明产物9432199B，root逐字核22 retained_outputs和真实非占位7+8文件。科学RESULT7189B／SHAf24225b238e6da3090b650c099c5d6b2f91d7fb76a3fa2fb460403a212d63167。本次0新求解、训练、候选、Actor、DP或H重算。

实际13165×147矩阵完整SHA9fb53ea3c681da522535f730670f8d2bf2830d2ddf6cd7f8b2423c321f9fefaf；38483有理数字段无损。固定B精确dot8202次／401898项，旧额外parent dot12次／588项，原46686门保持。8共享输入6660523B，加262144B源预留为6922667B，满足原8MiB上限。固定B与表示不因本次共同编译改变。

科学child完整CPU6.282707秒、wall6.315914837秒；parent START后CPU0.105306191秒，完整parent rusage为0.166573秒，二者不相加。真实记录保留一次被拒绝的Python subprocess.Popen尝试，guard未放行新child；具体调用源未由堆栈证明。原云PUT与业务unknown不因本地成功而改写。

完整57成员实际包8893922B／SHA98e93552d718f7e45f0c8204fd77946443a48286cd4b46ed8bdef49ed52b4429已保存Library libfile_fde3_f-9b0aa1e292188191affe9abea1a842d1_8da960a3c0b48191a74898256d846263；包含全部原件、两流、冻结包装和root读回。此前182成员的云失败／恢复／备用准备包10426291B／SHAbc1dcedf2f64a3edac707a7b247f7587348735445fb7411f38a0df93646bfb51单独保留。

### 9.19 共同数据上的1000步Adam实际结果

沿原共享问题、R3初值、固定1000步与唯一末点协议，训练和147坐标RN32／真实存储提升完整完成，科学与parent/child均exit0。训练loss从0.5451574675764542降至0.37735867038138143，原46686验收仍失败：旧1072/19959、新537/10322比较未通过，16404固定B信任条件和完整196维R4门通过，非Q字段保持。所有失败索引及精确最小松弛原件保存，未改用best iterate、追加步数或调整门。

该结果区分了优化执行完成和模型接受。status为TRAINING_FINAL_POINT_EXACT_CONTRACT_REJECTED；候选162029B／SHAca9681a1c899e9b4f2a724225123426d46c158c49615d99d42820d29fc39fa00，科学RESULT6716B／SHAc65df79e64285c19145000646969787d6486e4f6ee90696f0b283bd0db8ab748。root全文核RESULT／原精确门／固定谓词／history，并逐字核25个retained outputs及完整归档，0重复数值计算。

实际1000梯度评估／1001全批loss／147000坐标投影，唯一RN147、原活跃比较13165、精确Q点积8727次／427623项；新B dot、compiler、body、Actor、DP、solver均0。训练CPU2.033710879秒；精确末点CPU1.588850996秒；worker全进程快照5.270771384秒；已wait子进程rusage差值CPU5.317465秒、wall5.393739378秒，包装wall5.440575398秒。共同编译成本另列，不把准备／验证成本隐去。

本次没有运行候选Actor或新世界价值门，不把数学比较失败升级为已实测交易亏损；候选未获采用。与直接编辑的最终比较等待原生唯一端点及其同一原门，历史939b的不同L∞求解目标与本次Adam均值softplus目标不混称为同一优化问题。

### 9.20 HIA唯一原生单轮实际完成

同一原13输入6757222B、同一原生矩阵与R3初值，使用原ELF执行一次27调用／13459行单轮，全部行提交。源码只将逐Python调用profiler替换为显式固定入口计数，并绑定真实本地封套；六个数学／编码helper与ELF逐字保持。实际tool e74018/session39584至17bfaa，parent与child均exit0，0新compiler／训练／Actor／DP／模型候选。原17件产物29287019B、55逻辑原件29003840B均已完整SHA读回，包含全部wire、返回字、精确松弛和原后置回执。

原精确后验有29条负松弛，最小值约−0.05027985308041559，exact_KKT=false；完整196字到原parent的R4=true。当前点不是可行投影，原生L2目标约0.00003393965851不能当可行上界；保存的弱对偶下界约0.00021133476147对给定完整线性域仍有效。两者相减为负并不构成“负最优性间隙”证明。stationarity残差平方约6.03e−32，同样不能替代可行性。

科学child实际wait4资源为7.396556秒user+0.422017秒system=7.818573 CPU秒，wall7.858939359秒；该成本含共享解码、27调用、完整精确后验和保全，原事件未给出可独立分离的纯kernel阶段时钟。parent START后CPU0.322571871秒，完整包装wall8.073795537秒；末次序列化之后的收尾不冒称全部被内部时钟覆盖。

唯一末输出26.bin129224B／SHA9860c4605d92e37e019dc6ca9142b685e4e166ac5fb9deca9011852c81ccc822，其中绝对Q147的1176B原字SHA0a98bb8a23a8d1f3d81eb65010b087e30a24194ac422d47f9b0c056ab9507f77。RESULT3064B／SHAed1f2a24f37f2bcc6581cf2e110d8baf1e34a0ebd3fe612eba7eca2f89731452，POSTCHECK8939B／SHA07d1de550c7677faad6ca80498bf019d96041e1f2c255f716a951ede1934a5be。后续独立RN32诊断只消费这一末点，不选择早期点，不因内域失败省略原46686门，也不把新的诊断结果回写成原planning成功。当前原生结果未获得Actor、NDU、OOS或部署资格。

### 9.21 原生唯一末点的实际RN32与原合同拒绝

独立末点诊断实际session83595至5b7d83，parent/child均exit0、无超时。唯一对象为第26号原native绝对Q147；147整数RN32、147独立相邻数核验、147实际F32→F64提升以及候选重新读回全部196头字均通过。原B49没有再量化，全部非Q字段保持。

同一原46686门仍有旧23/19959、新4/10322比较失败；17116常量项、16404固定B信任项、原outer box和完整R4通过。参数坐标盒通过不代表整个线性内域通过。上游29内域负约束与本次原门27失败是不同合同，不能把差值当修复数。唯一候选162019B／SHAfcfcab250494f24bdbf63d086aa6b8246ac35e13f4978cfb432eb033feb29348保持拒绝。

| 固定方法 | 旧比较失败 | 新比较失败 | 执行及末点验收child CPU |
| --- | ---: | ---: | ---: |
| HIA单轮＋唯一RN32 | 23 | 4 | 13.643935秒 |
| 固定1000步Adam＋唯一RN32 | 1072 | 537 | 5.317465秒 |

直接法第一阶段7.818573秒含解码、原生单轮与内域精确后验；第二阶段5.825362秒含RN32和原门，其中原门阶段2.613649906秒。Adam成本含训练和原门。共同编译6.282707秒、metadata与前驱失败另列；这不是前瞻等总预算最优调参对照，比较违例数也不是Actor错误率或NDU收益。

本次实际8727个精确Q形式／427623项、13165活动比较；0新native／训练／solver／compiler／B点积／body／Actor／DP。RESULT6125B／SHAc78308965ab4cfa850109a1a94203e54dfcb0581a44044381a238934412089f9；完整门1124B／SHA9009d50cb77ced0ff6e8d06b2703de3e8e3e2a5d5b20a59e92f088570e524d3e。root全字核17 retained outputs和2正式产物，未重复求值。

115成员完整包6875643B／SHAa7bad7f6db0cd18cdb2258e588ee95af876c9f5748467b404b7ec72db24e158a已保存Library libfile_fde3_f-534eab4548208191bd97d61fbb7d90fb_8da960a3c0b48191a74898256d846263。上游单轮104成员包10052387B／SHAe529aa397d7908a0d9eaffe65e09b694bfa5d51424f4cdb457d020ab8571b800保存Library libfile_fde3_f-041187ab791c81918be504eeb59f9123_8da960a3c0b48191a74898256d846263。

上游原生源与实际结果正常CAS推runtime提交b87cddaffb3afe1d7c9d854a77f9d74af7e6a0d8，目录experiments/weight/hia_q147_native_actual_20261220_v1。根完整读回README及worker并核原SHA447eb224…ebcf；子agent另保留全51文件读回。下一累计8轮复用已完成首轮、只新增7轮189调用，尚未运行。另准备R3、唯一native及唯一Adam在49+128已曝光case上的完整Actor与固定law价值诊断；49为old33+16个新增世界，128为旧64 IID+64 OOD，不读取未曝光Fresh6，不改当前拒绝。

### 9.22 累计八轮实际续接与原owner接缝

同一原端点续接七轮，旧单轮0重复，189/189调用返回，94,213行提交。只有一个最终精确后验及完整196字范数检查；原45/46CPU、60wall、1GiB封套保持。wait4子进程CPU27.681356秒、wall27.967841038秒、RSS70,320KiB。没有共同编译、Actor、DP或训练重跑。

最小slack由单轮−0.05027985308041559变为−0.02837782673483872，违规行由29增至46。弱对偶下界升至0.0009711610189622223，可行性与精确KKT仍false，R4为true。不可行目标不是可行上界，负代数gap不证明最优性。唯一末点的新RN32/原46686尚未执行，固定177仍用旧单轮末点。[实际原件](../wsp_research_continuation_20261220_v41_6016/native_cumulative8/RESULT.json)、[精确后验](../wsp_research_continuation_20261220_v41_6016/native_cumulative8/POSTCHECK.json)、[进程回执](../wsp_research_continuation_20261220_v41_6016/native_cumulative8/PROCESS_RECEIPT.json)。

runtime提交[9b44eff](https://github.com/TrillionniumFoundation/hepta-runtime/commit/9b44effdde2fc586e5a385bd6a744210514f47da)的18件源/元数据166,428B已经root全字回读。17声明大原件21,085,851B、379逻辑对象的原临时目录重连后不可见。原运行complete保留；独立复现将显式计入重复成本，不能称为旧原件恢复。

root实际读取完整owner/adapter，确认拒绝或UNKNOWN后已有稳定key inverse；它生成恢复artifact，不修改live incumbent。当前gate只有HeadIdentity及旧13,452状态/33世界/14调用的SavedPolicyIdentity。七个Rust文件加Cargo.lock共八项绑定implementation；新增owner源须独立版本资格并保留历史恢复能力。新的原46686/NDU消费者不能借旧gate承载更强结论。[源码复核](../wsp_research_continuation_20261220_v41_6016/review/ROOT_RUNTIME_OWNER_STATIC_REVIEW.json)。

### 9.23 固定177世界三臂实际比较

AI MAX隔离Python/NumPy实际完成原冻结合同，controller 1a296546e3a-d253-1a52 exit0。native_final固定为旧单轮native唯一RN32末点，未换累计八轮；Adam为旧1000步末点，参考R3。全部177世界、76,984状态早已曝光，Fresh6未读。各case的两类原law共354图，不把两law计为独立世界样本。

230,952次完整Actor、531次argmax、1,062次精确DP、461,904次价值更新全部完成；7,236,496项固定输出字比较、82,368项历史Bellman残差与11条路径身份检查保留。没有新训练、求解、native、RN32或候选选择。

下表根计数为“改善/相同/退化”，全部相对R3；state列为全部支持状态中的退化数。[完整分层原件](../wsp_research_continuation_20261220_v41_6016/fixed177/STRATIFIED_VALUE_SUMMARY.json)保留精确有理均值/最坏值及全部三种配对。

| 固定stratum | 世界 | native根（两law相同） | native状态退化：独立/learned | Adam根：独立 | Adam根：learned |
| --- | ---: | --- | --- | --- | --- |
| old33_old | 1 | 0/1/0 | 2/2 | 0/1/0 | 0/1/0 |
| old33_train | 16 | 1/13/2 | 49/49 | 3/5/8 | 4/5/7 |
| old33_validation | 16 | 0/16/0 | 12/12 | 2/7/7 | 2/7/7 |
| fresh5_exposed16_iid | 8 | 0/8/0 | 13/13 | 0/1/7 | 0/1/7 |
| fresh5_exposed16_ood | 8 | 0/8/0 | 0/0 | 1/3/4 | 1/3/4 |
| exposed128_iid | 64 | 5/58/1 | 61/63 | 12/20/32 | 13/20/31 |
| exposed128_ood | 64 | 2/62/0 | 14/14 | 4/40/20 | 4/40/20 |

native旧验证根全部不变，内部仍12状态退化；已曝光OOD根2改善/62不变，仍14状态退化。根指标不足以替代完整状态保护。native的old_target与old_selected_root_law_strict通过，但all_old_safe及完整原49状态保留失败；Adam同样未过全门。[原谓词](../wsp_research_continuation_20261220_v41_6016/fixed177/ORIGINAL49_PREDICATES_DIAGNOSTIC.json)也保留R3未满足某些新目标的事实。

wait4 child CPU15.527578+1.037866=16.565444秒，wall53.186834827秒，RSS110,964KiB。父总CPU1.137624秒、wall54.659519844秒。臂内科学CPU分别R3 3.780728123、native 3.795390980、Adam 3.899509816秒，公共科学5.041700034秒。臂内计时不等于各自wait4；此前编辑/训练构造成本仍分列，未声称等总预算、等目标或速度优势。

父记录2,895件原输出100,946,952B，原ZIP36,971,638B/SHA5063de4501b0551f7c62bfebcfcc1b8fa9b578c61f9bdaffd26b5cd4dd62ac34。[root实际摘要](../wsp_research_continuation_20261220_v41_6016/fixed177/ROOT_PUBLIC_ACTUAL_SUMMARY.json)绑定完整506,562B RESULT、975,046B父回执和外部terminal。全部raw的持久留存及独立复核状态见本版README/Library回执，小summary读取不等于全raw检查。

直接编辑端点相对这个Adam端点退化较少，但两候选均不能接受，原46686拒绝保留。没有跨strata任意平均或新的泛化宣称。后续先复用保存Actor、动作、law和精确价值定位首次分歧及残差传播。


### 9.24 累计八轮显式复现、唯一RN32与同门拒绝已完成

原累计七轮189调用的临时原始目录丢失后，新授权复现保留独立执行身份。首次准备因私有文件权限而在启动child前拒绝，0原生调用；修改文件元数据后的唯一实际复现完成189/189，最终147字端点与原保存SHA一致。该运行是新的重复成本，不称旧原件找回：wait4 CPU25.704282秒、wall26.315348862秒。完整81成员10,837,466 B原件保全，root逐字验证全部379逻辑对象。初始27、原189和新189合计405次物理原生调用。

随后只消费最终215号绝对Q147，未加q0或重选中间点。147次整数RN32与相邻数核验、实际F32到F64提升及完整196存储字检查全部完成。原46,686门仍拒绝：旧38、新7比较失败；固定常量、B信任、原R4、原外盒及保存舍入界通过。唯一隔离候选162,027 B／SHAa9bdb16c7d7e15624944610127af73b07d996d84c4af97e574c1130b20f089b5。

| 冻结方法 | 原旧比较失败 | 原新比较失败 | 原门 |
| --- | ---: | ---: | --- |
| 单轮原生＋唯一RN32 | 23 | 4 | 拒绝 |
| 累计八轮＋唯一RN32 | 38 | 7 | 拒绝 |
| 同题Adam1000＋唯一RN32 | 1072 | 537 | 拒绝 |

原门的正margin失败数不是实际Actor错误率，也不是已实测NDU损失。本次没有八轮Actor/DP评价，不替换原固定177的单轮臂。当前结果不支持凭dual或最小slack选择“成功”。

新末点诊断child CPU5.460710秒、wall5.545930056秒，计量为Popen.wait后的RUSAGE_CHILDREN差值，非显式wait4。新增Q精确式8,727个／427,623项，原活动比较13,165，0新原生、solver、训练、B点积、Actor或DP。19科学文件、21个OUTPUTS.zip成员、两个正式产物和全部源已保全。root第一次ZIP查找错用父目录的元数据核查失败保留，纠正为scientific路径后全字一致，没有科学重算。[实际结果和源码](../wsp_research_continuation_20261220_v42_6016/cumulative8_rn32/Hepta_Cumulative8_RN32_Original46686_Actual_20261220_ZH.md)。

### 9.25 新HIA有限DAG成对支配门32项实际通过

新程序将有限F64原字精确展开到2^-1074整数格，以34个64位magnitude limb和独立符号计算完整forcing、割线符号和严格根可达性。实际入口为hia_finite_dag_secant_pair_v1，全部32项与独立Python无界整数参考一致：11个充分条件通过、7个数学拒绝、14个预检拒绝。完整u64返回、输入只读、全部输出字、哨兵、MXCSR保持与恢复通过；包含4096节点／16384边极限输入。

唯一构建实际一次parse、两次emit（含wrapper内部）、一次共享链接；另一个公开scalar helper没有外部调用。ELF141,784 B／SHA0ab339892ac547a26ec9482aa831ccb11453d765b4adff9b463701639d24d52a。wait4完整子进程CPU1.230460秒、wall1.270256276秒；32目标区间CPU0.031995350秒、wall0.033328686秒，包含FFI与计时边界。分项与整体有包含关系，不重复求和。

完整163成员641,773 B原件已保全，root独立核153项completion原件及32份保存参考/原生输出，0数值重跑。完整源码与公开结果在[hepta-runtime e2676100](https://github.com/TrillionniumFoundation/hepta-runtime/tree/e2676100557e459e4f38ce25403b2e8b4457fb2e/experiments/weight/hia_finite_dag_secant_qualification_20261220_v1)。输出source_qualified、NDU_admitted、production保持零；该功能资格不验证177世界的一般Fraction值。后继有理数桥需真实分子/分母位宽、最大degree、算子/参数来源及独立容量绑定。

### 9.26 固定177全部原件恢复及真实负根集合

完整tar.xz为14,585,276 B／SHA5ac814cec5b5787d5507f1a370073467d17d72f3633a77bd461c3d8ada0fa291，含2,904个原work/control/claim文件和一个原manifest。root对全部2,905成员及本地文件逐字核对，原文件总量101,946,091 B，parent控制SHA保持57e1f03b376e34364b89e171adc78847b61bbb0398ee97eddc05da3ae5a41c81。冗余原36,971,638 B ZIP仍留ai395；归档包含其全部底层work原件和控制记录。恢复只是字节运输，没有重跑177。

逐读177份保存的root_delta身份后，两个law实际负根集合均为ordinal8/10/95，即old33_08_train_07、old33_10_train_09和exposed128_iid_46。这是从实际ID求得的并集，共3个世界、6个law/root成员。下一因果诊断将先核保存值的原Bellman残差，再追踪负值到负局部优势的正概率路径；当前只有冻结方法与身份，没有宣称已确定唯一坏权重。分层质量图、完整来源及root字节复核见本版fixed177目录。

### 9.27 固定177保存值因果诊断实际完成

唯一运行1a2969edd24-d253-203f完成，仍用原R3、单轮native、177个已曝光世界。354个case/law、76,984状态中，307,936旧新保存值与残差全部完成且残差严格为0；验证166,956原动作边，保存153,968价值差、197动作变化和394优势替代。Fresh6未读，新增Actor/DP/argmax/模型参数解码/训练/求解均为0。

| 世界 | 两law所选路径 | 终点变化 | 根差 independent / learned |
| --- | --- | --- | --- |
| old33_08_train_07 | 0→2→9→23 | WAIT→READ | −0.0594370056975 / −0.0605258685875 |
| old33_10_train_09 | 0→1→4 | READ→WAIT | −0.0279113849744 / −0.0275348039366 |
| exposed128_iid_46 | 0→4→17→62 | READ→WAIT | −0.000456799908343 / −0.00204741483064 |

十进制仅显示，判定用精确原有理数。三个根及终点前动作都未变、优势为0。exposed128_iid_46还有路径外447的SUBMIT_0→WAIT负优势。所选路径只证明存在可达负优势，不替代占用率分解或全状态门。动作名绑定原joint_task.py完整12845B/SHA51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5的ACTIONS声明。

wait4子进程CPU4.496213秒、wall23.267961777746677秒、RSS50,956KiB；父成本独列。实际归一化Fraction分子/分母最大794/806bits、出度最大3、世界最多1,035状态，不是未约分中间量或全参数容量界。548工作原件1,407,412B及全部控制回执已保全并经root逐字核对。RESULT89710B/SHA59da61b1e126749ae73be2b2f5a6b83b9dd1ccf32a5dfd3cab5de0bac204c2f8。详见本版causal目录，原46686/177拒绝保持。

### 9.28 直接有理数RN32的25项实际资格

唯一运行完成25个预冻结向量：20个正确F32输出、2个预期溢出、3个独立验证器拒绝；22次round尝试20成功，25次验证20通过/5预期拒绝，20个旧F32提升集成检查通过。三个双重舍入陷阱均得到正确原字，不经F64中转；有符号零、subnormal、进位和overflow边界保留。

RESULT5009B/SHAcb83891d789b69570a37ab00a19177656d09a83f8d79331547de6821472606dd；50条事件为25开始/25完成。root核对16公开原件和回执，无重跑。self CPU快照0.192232371秒、模块wall0.140030834秒与toolwall0.133726913秒属不同边界，不能拼为wait4或训练速度比。0模型/科学输入/候选/原门评价。唯一t_cont科学执行须另行绑定资格和全原门。

### 9.29 唯一锚点线段实际完成：连续可行，存储后仍拒绝

使用已冻结939b原F32锚点u和累计八轮存储点v，完整计算26330端点松弛及45失败行阈值。唯一连续最小点t_cont=t_min=562071637933507027741467479/562080201085056208192156159，约0.999984765249634038；t_free<0。全部13165连续行通过。

147字直接有理RN32后，完整46,686门旧0失败/新1失败；唯一失败原new row585（active9266，group8477，READ对WAIT），精确松弛为−4329800154806619525/309485009821345068724781056。原完整196球与原外盒通过；没有容差接受或第二个t。新checkpoint162016B/SHA563ac58c18ffc34e9f5914ec3ad02fa324622e734f8fb55efc266d69ed748a86，不等于u/v；全部非Q字段不变。结构仍拒绝，不能将45→1称为能力或价值提升。

两端17454精确Q形式/855246项，最终8727形式/427623项；1个落盘候选、147直接RN32、147邻值与真实提升核对、196头字读回。0新native、solver、训练、Actor、DP、H重算、B点积或新世界。Popen.wait加RUSAGE_CHILDREN差值：user6.095633+sys0.712631=6.808264秒CPU，wall6.898991619999833秒，parentCPU0.102532052秒。不是显式wait4接口。

RESULT19685B/SHAa74b368829a2f3d3393cd85474d178c7c89c2a24a0a23e66745df3fd35d2b2ad。完整26个scientific原件1515451B与唯一ZIP_STORED1560078B均经root逐字验证，111成员完整证据包已保存。原native405物理调用及全部旧失败继续保留。后继单坐标F32族属于另一项需预先冻结的研究，不能改写本次拒绝终态。详见本版anchor_segment目录。

### 9.30 raw-mass完整图原生源码已发布

新3-buffer入口支持最大1536节点/16384边、逐边原F64 mass/fee与共享F64值势的完整图lower/upper检查；106bit尾数乘积、66-limb带符号累加和预检在独立源码中实现。输入最大491904B、输出887136B。源码已正常CAS发布[hepta-runtime abf24082](https://github.com/TrillionniumFoundation/hepta-runtime/commit/abf2408260c83bef3dbb6469f6598fce55d69185)，agent完整回读32文件191544B，root独立回读方法、ABI、乘法源码三件并静读全部13件Python实现/参考/fixture源码。

本次仅生成一次HIA源码，0新parse/compile/fixture/reference/native执行。36项功能合同正在冻结；不继承旧DAG32资格。本入口输出continuation的M*(T(W)-W)符号，不把它写成归一化残差；也没有实现一般Fraction floor或生产部署。

### 9.31 三个负路径终点的实际隐藏表示

原ai395数值平台上的唯一捕获完成3次R3完整Actor和3次单轮native仅头。150个R3字、24个新算native头字、126个复用mass/bank字共300字与原固定177保存值全部相同。两模型非Q全部相同；三个H48来自原tanh实际返回对象，H49仅附上精确1字。原共同矩阵H未改，旧177和原46,686结果不变。

三份H49原字SHA分别为27524a341fd84dc22f865a8da8b91b051e367976b4286086cdc462ca6bf863b1、7d679570982a84a1835a1ec590056b57f5a761b23ac5dd4da8f2dc46d13dcb65、55f223c4c51e63922cfbde151b1aab1205d2976b3e062dd8879d949b6164156c。新增action argmax/DP/训练/候选均0，prior argmin实际6次。wait4 child CPU0.273212秒、wall0.880023197秒、maxRSS83644KiB；root独立核37工作文件44385B及完整父ZIP。完整[报告与来源](../wsp_research_continuation_20261220_v44_6016/three_state_h/Hepta_Three_State_H_Capture_Actual_Report_20261220_ZH.md)保留三点之外state447及后继精确dot/浮点行为的区别。

### 9.32 新66-limb raw-mass内核的36项实际资格

9.30源码经一次assembly、两次emit、一次shared link形成75,904B ELF，SHA b4583ade25928955507dbbc588dc8e0eb2770d335ba153530d9c91fbf50b4d6a。唯一36次native和36次独立大整数reference全部符合预期：15数学成立、5数学拒绝、16预写拒绝；完整输出、工作区、输入只读、canary和MXCSR保存/恢复通过。旧32门和真实177没有重跑。

wait4 child CPU1.285623秒、wall1.349068488秒。36目标调用累计wall0.219474856秒，独立reference累计wall0.040481220秒；计时边界分别保留，不声称native加速。35小case的process_time_ns差为0，不能解释成零成本。root独立核169原件3191071B与36对完整保存输出。源/一般Fraction/真实模型/NDU/production资格仍为false。

实际结果已推[hepta-runtime 0142d348](https://github.com/TrillionniumFoundation/hepta-runtime/tree/0142d3481a2e5c3d928b0a8e3aec7ab019bb89fe/experiments/weight/hia_rawmass_bellman_qualification_20261220_v1)，44原文件加计时补充均完整回读，root独立回读报告、RESULT、Library receipt三件。完整[本版报告](../wsp_research_continuation_20261220_v44_6016/rawmass36/QUALIFICATION_REPORT_ZH.md)列明源与真实terminal reward对接边界。

### 9.33 新F32秩与球区间的18项实际资格

一次冻结功能执行完成18/18：8个字的秩约定、17个区间用例，其中10非空/7空，10个族内最优字。覆盖中心两侧二分、不可表示单点/零半径、subnormal、两个零及正负有限范围边界。辅助有理RN32与邻字验算32次，下/上界二分83/76步，精确平方比较217次；原25项未重跑。

RESULT6074B/SHA aa6d6874cccc60f8d093c83ce36bc72fa8a8253b276dc8c34fd2d6546d4f1e63；root另核18份保存结果与事前literal预期、36条事件及全部六文件，0数值重算。process CPU快照0.12619166秒、module wall0.085527126秒、外tool wall0.046583607秒属于不同范围，没有wait4总成本或速度比声明。没有读取模型/H/科学行，没有新增checkpoint。该资格只验证8.68新增组合层，不替代真实147族分析或原46,686质量门。

### 9.34 完整单坐标F32族的实际修复通过原门

唯一科学执行为`wsp601614-q147-onecoord-family-original46686-20261220-v1`。输入沿用上一轮线段候选`563ac58c…a86`和完整原约束；没有换目标margin、取第二个线段t或重跑旧原生迭代。固定其余坐标，程序为全部147个可编辑坐标求完整F32可行区间，并在每个非空区间取得对固定R3距离最近的存储点。147族中95非空、52为空；空族中49个由零系数与负松弛排除，3个上下界交叉。95个隐式最优点均计入候选选择成本，仅写出一个完整checkpoint。

选中坐标56，即READ读出行的第7权重；原F32字`bbdde6e2`改为`bbddf92c`。这不是“一ULP”修改，也不是相对R3只改一个字。最终完整checkpoint162,017B，SHA256 `e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4`。147个F32字与存储值绑定、完整196个head字回读及全部非Q canonical身份保持均通过。

| 验收对象 | 实际结果 |
| --- | --- |
| 原46,686项完整合同 | old失败0、new失败0 |
| 旧/新active约束 | 8,865 / 4,300条全部通过 |
| 旧/新固定常数约束 | 11,094 / 6,022条全部通过 |
| B信任约束 | 16,404条通过 |
| 原完整196维R4球 | 通过 |
| 原147维外盒 | 全部通过 |
| 全Actor、argmax、DP、NDU与未见集 | 本项均未执行 |

旧active最小精确松弛为`691760125274319 / 309485009821345068724781056`，新active最小松弛为`23321754635899124049 / 154742504910672534362390528`。与R3的距离平方为`1623243172680234170261865326580230609 / 21267647932558653966460912964485513216`；这是固定support≤1族并集的选择目标，不是所有Q147修改的全局最优。此前另列的objective cap仍为false，不能混入本项原接纳合同。

实际子进程CPU8.793217秒、wall8.851405412秒。计量为Popen.wait加RUSAGE_CHILDREN前后差，不冒称显式wait4。阶段CPU中，新13,165行松弛2.181050348秒、147族线性界1.869619502秒、F32区间与选点0.024003754秒、完整独立原门2.379054951秒；解码、写回和完整性成本另计。完整原件包7,724,618B、126成员，Library ID `libfile_fde3_f-90ee0740a5808191accdcf6e43190959_8da960a3c0b48191a74898256d846263`；根另行核对50执行文件及26个原输出ZIP成员。完整方法、失败族、源码和标量结果见本版`support1/`。

### 9.35 三个负路径终点的精确共享读出最小修复

本项使用9.31同次原Actor捕获的H49及原模型PAIR权重，读取ai395相同JSON→F64语义，然后进行精确有理计算。固定三个状态分别为`old33_08_train_07:23`、`old33_10_train_09:4`、`exposed128_iid_46:62`。令φ_i=(H_i,1)，y=(+1,−1,−1)，s_M,i为模型M的WAIT−READ精确读出，求解

\[
\min_z \tfrac12\|z\|^2,\qquad y_i\phi_i^\top z\ge y_i(s_{R3,i}-s_{native,i}).
\]

Gram精确秩为3；全部8个活动子集完成，只有support7满足完整原始可行、乘子非负与互补条件。直接重建z后再次核对三个49项点积及49项范数，原始—对偶gap严格0。以ΔWAIT=z/2、ΔREAD=−z/2分配，98参数总最小平方改动约`1.6655229701778853e-5`；两行消偏置的必要下界约`1.0957013912171343e-5`。原R3读出间隔三个符号均可恢复，因此这三行不能被归为完全重合表示造成的不可实现冲突。

三处原F64读出相对理想精确点积的误差约1e−17，单轮native所致翻转约1e−3；两者相差多个数量级。这个实测诊断只排除“此次三个已观察翻转只是原读出舍入”解释，没有证明其他状态的浮点误差都无关。

唯一job为`1a296d9f9c1-d253-2407`。19次49项精确点积、7次小消元、355个F64字解码；没有Actor、DP、F32舍入或新checkpoint。wait4 user0.056636＋system0.00809=0.064726 CPU秒，wall0.879124119秒。精确Fraction最大已规范化分子837bit、分母852bit，不冒称内部未约分容量界。17工作文件117,530B及18个原ZIP成员全部根复核，完整45件包567,456B，Library ID `libfile_fde3_f-2df953db6a548191a035d752398a62c5_8da960a3c0b48191a74898256d846263`。

这里的数学方向未落为参数；后继完整177测试采用9.34的另一份已可存储候选。状态447、完整六动作排序、R4/外盒、46,686和全部价值条件没有从此三点问题自动获得资格。

### 9.36 三个真实退化场景的24张原生价值界图

复用9.32的同一ELF及固定66-limb精确整数乘加，不重新编译或重跑原36项。输入是固定177原件中的三个亏损世界：319、311、991个状态；两个共同law与R3/单轮native两策略共6,484个保存有理值。固定η=2^-45，按剩余时钟h构造W=η(floor(V/η)−h)、U=η(ceil(V/η)+h)，随后验证F64字精确表示与原终端奖励、质量和策略来源。

实际构造24图：两方向×两策略×两law×三个世界。原始质量直接进入乘加，不先将概率舍入；共12,968行、6,676条边，24个完整workspace均与独立整数参考一致。4,414项终端保存值/原奖励绑定和11,090个原JSON F64字读取均计入成本。24次原生调用、24reference、73次fenv读取、24恢复、48只读保护、72映射均按固定合同完成。六个根严格亏损界为

| 世界 | 共同law | R3下界减原native上界，单位2^-45 |
| --- | --- | ---: |
| old33_08_train_07 | independent | 2091253724294 |
| old33_08_train_07 | learned | 2129564681370 |
| old33_10_train_09 | independent | 982044554442 |
| old33_10_train_09 | learned | 968794787086 |
| exposed128_iid_46 | independent | 16072217932 |
| exposed128_iid_46 | learned | 72037005208 |

六个数均严格正，连同同次24图的来源、原生返回、逐行条件、全字参考和环境恢复，给出旧native根值严格更低的结论。这验证价值退化拒绝机制；新`e6e85f`候选未进入本项，不能把它解释为新修复收益。

wait4子进程CPU1.15084秒、wall1.170286735秒、maxRSS57,648KiB。原生24调用合计self CPU约0.130568秒、wall0.148437秒；独立reference约0.078638 CPU秒，作用域不同，不给出速度优势比例。完整167个execution/claim原件16,862,499B已逐一SHA/长度核对，24对原生/参考workspace还逐字比较。RESULT7071B SHA `4f541590870c955a22c61d1917f9c63e22a763828ce6e63656166f5c403a4c0d`；完整completion25207B SHA `c7494fcdbd75a341505ebf17dc972781adcb749f521879bf702a3195496cd948`。

完整source、输入、ELF与所有原生/参考原件已保存为215成员包，1,518,404B，SHA `2aa5e5bfbda87a63ce0d294570988966cd883d286f83c4a2cdcbda9df3f8b53e`，Library ID `libfile_fde3_f-07478dc3aaa081918ae49316a6f4a700_8da960a3c0b48191a74898256d846263`。

本项关闭了这三个世界、原两共同law与原两策略的保存有理值到原生上下界来源桥。一般Fraction floor仍由host整数代码完成，native的source/whole_DAG/NDU/production四标志为0；完整Actor、统一46686消费者和生产pointer rollback仍是独立剩余项。源码准备曾发布于[ed0352f5](https://github.com/TrillionniumFoundation/hepta-runtime/commit/ed0352f5cc63d47c3d10a11d60ccdc0c84cfe7c4)；完整实际24图结果已发布于[bf6114fa](https://github.com/TrillionniumFoundation/hepta-runtime/commit/bf6114fabeaa41f2aadf0911abb9b433fd610c2b)的`experiments/weight/hia_rawmass_realvalue24_qualification_20261220_v1/`。V45的`realvalue24/`与`root_review/`保留完整来源和根复核。

### 9.37 新 e6 端点的固定177完整评估

唯一远端 controller `1a296f39714-d253-253e` 已正常退出 0；环境恢复后按同一 job 再次读取仍为 succeeded，输出完整且持久，没有科学重启。新端点自己的 76,984 次原 Actor、177 次 argmax、354 次精确 DP 共执行 153,968 行状态价值更新。同一次真实 tanh 返回保存为 29,561,856B 的 H48；另存 30,793,600B 的 raw50，排列为 Q[0:6]、Belief[6:7]、logit[7:8]、mass[8:41]、bank[41:50]。3,618,248 个非 Q 输出字对照全部相同。旧 R3、R1、Adam 只读取其已保存值，没有再次运行旧 Actor 或旧 DP。

原 49 世界的 11 项结构／价值谓词全部通过。相对原 R3 的完整结果如下，根按改善／相同／退化排列：

| 固定分层 | 世界数 | independent 根 | learned 根 | 退化状态 independent / learned | 平均根增量 independent / learned |
| --- | ---: | --- | --- | --- | --- |
| old33 / old | 1 | 0 / 1 / 0 | 0 / 1 / 0 | 0 / 0 | 0 / 0 |
| old33 / train | 16 | 1 / 15 / 0 | 1 / 15 / 0 | 0 / 0 | +0.00078125 / +0.00078125 |
| old33 / validation | 16 | 1 / 15 / 0 | 1 / 15 / 0 | 0 / 0 | +0.01716920 / +0.01549336 |
| fresh5_exposed16 / iid | 8 | 2 / 6 / 0 | 2 / 6 / 0 | 0 / 0 | +0.02677709 / +0.02771549 |
| fresh5_exposed16 / ood | 8 | 0 / 8 / 0 | 0 / 8 / 0 | 0 / 0 | 0 / 0 |
| exposed128 / iid | 64 | 21 / 37 / 6 | 22 / 37 / 5 | 318 / 312 | +0.04463398 / +0.04517538 |
| exposed128 / ood | 64 | 5 / 59 / 0 | 5 / 59 / 0 | 128 / 128 | +0.01641126 / +0.01693016 |

两个 law 共同的负根为 iid_17、26、31、55、63，independent 另有 iid_41。完整 177 世界各有 446／440 个状态低于 R3；相对 R3、R1、Adam 的完整逐根／逐状态保留门均未通过。每条 law 是同一个世界的配对条件，不能将两条 law 当成独立环境样本；这 177 世界全部已曝光，Fresh6 未读取。

同一扩展 IID64，R1 相对 R3 的平均根增量为 +0.00610646／+0.00651832，退化根 1／1、退化状态 61／63；Adam 为 −0.05785933／−0.05858089，退化根 32／31、退化状态 4725／4715。e6 的平均数更高，但退化根多于 R1。OOD64 中 R1 均值 +0.0015625、退化状态各14；e6 均值更高，退化状态各128。完整质量图表保留这些不利结果，不把总体均值作为保留门替代。

wait4 子进程 user 12.771159s、sys 1.199160s，合计 13.970319s；该边界 wall99.6949366173s，maxRSS110,516KiB。parent CPU、worker self CPU和下载时间分别属于不同范围，不作训练速度比。此次评价包含新一臂前向与精确值、历史端点对照及原件输出；四个端点的全部研发／选择预算不同。

原 RESULT537435B SHA `3ddf83b54ff62bcfddae809a173723289fc6e123df5846190a84a5795c62e013`，分层摘要45923B SHA `28fbe5314e38ac9cdedb03a7399af9786f6b8469f4b25067161af221c61714c3`。原远端完整 OUTPUTS.zip32723568B SHA `9e88158d8df3ad057a1ebaccff02de5b23053913a139187c275e623b78a3adfe` 在环境更换后已重新核对身份，完整取回及 Library 保全以本版回执为准。实际质量报告和 PNG／SVG／CSV 已先行保存并按原摘要恢复。

13件原始metadata已从已验证ZIP前缀解压恢复，完整CRC及已知whole SHA均匹配；另存Library `libfile_fde3_f-fed74bf558dc819190740d565356b0fd_8da960a3c0b48191a74898256d846263`。原汇总、RESULT和manifest等收录本版`actual177/`及`saved_comparison/`。展示JSON明确是从旧、新两份原分层摘要重新生成；42行的全部7项数值逐项匹配此前已保存CSV，未声称丢失的旧展示JSON已按原字恢复，也未重跑任何模型或DP。

### 9.38 策略分段与加载器资格的真实失败、修复和证据缺口

新增 policy/DP18 的 12 个策略案例、6 个精确值／拒绝案例完成了内部数学断言，19 次原完整 DP 与10次增量更新等计数已保存。但 SourceFileLoader 尝试读取 6 个未准入 pyc，触发原执行合同失败，exit2；末尾的源、解释器和资源检查没有执行。这个结果是“数学案例完成，整个执行失败”。没有把事后的字节核对追认成原末尾检查。

改为加载已验证源码字节后，新增 loader6 的六个案例也都完成内部断言，但 SyntaxError 的诊断路径尝试读取一个未绑定的虚拟源路径，产生一次拒绝；整个运行仍 exit2，后续全局计数及末尾检查未到达。已读取并保存 CPython 官方 PEG 错误和文件诊断源码，确认错误行获取可能走 C 级文件读取，不能单靠 `<string>` 或 linecache 取消该路径。

后续最小改动要求 compile 的 origin 预先绑定为同摘要的真实准入源：未绑定 origin 在 compile 前拒绝；绑定的语法错误诊断只能只读回该源。唯一新增 origin-only2 执行当时观察到 exit0、2/2、0拒绝及末尾检查通过；但执行器随后更换，原 RESULT、events、STARTED、两流和工具回执尚未保存就不可见。因此目前只保留明确标注的二级观察记录与已保存准备包，不能将其当作可完整字节复核的全流程资格。旧18、6、2均未重跑以补造历史。

policy18、loader6 的原失败完整包已经从 Library 恢复并核对摘要。新 iid17 消费器仍须完整绑定自己的源加载、输入、解释器、资源和实际原生调用；它不能继承缺失的 origin2 原件，也不能把功能例当作真实模型族的结果。

### 9.39 typed value owner 源码闭合与当前运行入口

V1 consumer 的独立静审发现 `check_terminal`、`check_graphs` 两个 Result<()>函数缺少末尾 `Ok(())`。V2 只修复这两个返回及相关测试源摘要，完整源包已保存；consumer23117B SHA `e63b346a8ef79c4e9313ab2a1b51ea047f4d8ce46f9af1a909d9608215314f3c`，V2包1895480B SHA `538f9de0d5f0a4adc94ba2477fa70468ecd15132b06507cc2edd5346f76b60de`。修复不改变原价值门或历史失败。

consumer 将真实24图的来源、owner、generation、完整模型、head、非Q身份和数值核绑定，负价值或缺失结果应走原inverse。已完成同一事务的重放不再运行原生编辑；已开始但无完成记录保持 UNKNOWN。研究inverse恢复父完整权重，但生成代际仍向前推进；尚不是生产活动指针回滚。

新资格的远端源准备 job `1a2971c1cf8-d253-26fa` 已再次对账 succeeded/exit0，723件源码 manifest 与准备结果摘要不变。源码准备只写隔离研究输入，build/test/native/model/DP 均为0；编译和后续固定事务测试各有自己的准入与成本，不能将源准备写成编译通过。原准备与回读证据14成员包220118B已保存，SHA `32ccdee0521d2a35bcf6ee78dc6800b96ffdd07d97b19c335bc2baf714aea7ea`。

环境更换前曾成功读到 live HIA 的整数／bool Core 与 backend 合同，和研究 `.hepta` F64 内核分开记录。更换后的 manifest 请求返回无法认证原输出；按返回身份读取，命中 x230 上历史 job `1a1be0a6eb4-138b0-7f7`，exit127、指定旧 release 的 Python 不存在，两流为空。它是该历史请求的终态，不能推断当前整个 runtime 安装均已失效，也不能据此前快照宣称当前浮点入口已可用。后继 native 集成须正常绑定可验证的源码、后端和实际工件。

V3离线构建封套与完整源码经root逐段审阅、SHA核对后，按唯一key启动desktop job `1a297493674-d253-28ed`。该请求只执行一次 `cargo test --locked --offline --all-features --lib --no-run`；tests/native/models/DP预算均为0。冻结构建准备已发布于runtime [b811b092](https://github.com/TrillionniumFoundation/hepta-runtime/commit/b811b0926dffbf1b971708b0597981f2fc983a9a)，保留其父分支的并行改动；该原job随后正常succeeded/exit0；完整381422B stdout与10458B stderr已取回并核SHA，唯一lib-test ELF为214235480B、SHA `3e5990c783041b7d72e6e4773d564801bcf80c88645e4fb9ec2b683f0a728a55`。723源、360原档、8工具链和14保留文件前后相同。Cargo wait4 CPU500.201650s、wall330.699785877s；cgroup CPU509.864917s、峰值6583279616B；driver CPU9.192716920s单列。构建包含34条build-script-executed记录，未执行测试二进制。root已完整核对实际元数据与两份日志；原ELF完整Library归档另行保全，不能把remote SHA冒称本地全字已读。

## 十、资源与恢复

05:38 UTC 旧资源检查三 Kaggle 为 HTTP_ERROR，三 Colab 为 AUTH_KEYRING_LOCKED；原任务因此采用隔离 desktop CPU。07:26–07:27 UTC 新检查显示三个 Colab 全部 authenticated/ready=true，Kaggle 仍 HTTP_ERROR。ready 是入口 eligibility，不等于分配成功。

新增独立数学核验已实际使用 Colab：源码 251,476 字节低于 262,144 上限，唯一 request 完成分配、执行、收取和 release。最小见证绑定八个原输入、完整 R/BP4/候选和协议，使用标准库重新计算固定条件问题，没有重新优化或重跑 full161 质量实验。源码与私有权重见证分别保存完整身份和证据包。

前次读取的旧路由中，Colab artifact仅声明输出，独立输入契约尚未接入，source上限262,144字节。它是历史执行选择的依据；12月20日当前v14已具备独立private-inputs通道，见本节最新状态。普通Kaggle路由有绑定SHA的private-input-manifest，1–32文件、总量≤64MiB，但completed-target adoption路径另有约束；必须以实际选用入口为准。

08:28:12–08:28:16 UTC（纽约 03:28:12–03:28:16）的实际 Kaggle readiness 命令完成，三个账号均 authenticated=false、ready=false、HTTP_ERROR。没有创建 dataset 或提交科学任务。desktop 随后出现认证连接超时；新 BP4-centered 配对在该节点仍为零 PTY/零科学启动，原启动已暂停。两个 arm 随后采用显式冻结的本地规划阶段，数学问题、输入和候选预算保持相同；其恢复及后续原 desktop Actor 完整质量结果已列于第 8.5 节。

Pocket4 的 frozen PRICE 表示缓存为进程内缓存；closed-ACT 持久缓存每行只含两个 parent logits，不能替代 256 维输入表示。原目录请求后来取回，2,500 条 cap 中有 2,489 个目录、11 个文件，仍是截断清单。当前候选绑定的实际 no-forward-trial.json 为 NO_FORWARD_TRIAL，理由 NO_CONTINUOUS_OPEN_WINDOW_FITS、training=32、additional independent=0；其内部 checked_at 是 11 月 5 日，不是今日市场判断。该记录说明这个候选未完成前向试验，不证明设备上不存在其他历史标签。另一个旧 SQLite 请求终态仍未知，没有重启冒充新结果。新选定历史预测与结果的祖先训练暴露正在核对，尚未宣称它们对当前权重独立。具体恢复回执见 `qualification/wsp_pocket4_original_request_recovery_20261218_6016`。

随后一次新云入口只读核对的 job 为 launch_unknown，原幂等请求返回 reused，原 job 目录缺失，无法确定 evaluate 是否执行（0..1）；状态记为 CURRENT_PROVIDER_READINESS_UNKNOWN，而不是 ready=false。本次没有 plan/execute、资源分配或科学任务。新五端点完整Actor比较最终使用已绑定原数值身份的desktop：完整46文件2,380,186字节，已测压缩编码最小675,830字节，超过历史Colab源码262,144字节路由上限；未建立合格的独立完整输入通道，未进行云/desktop双重实验。

13:22:27–13:22:52 UTC（纽约 08:22:27–08:22:52）又完成一次明确的新当前只读快照，原 durable job 终态为 succeeded、exit 0、output_complete。两个 Colab 账号 authenticated/ready=true，另一个为 ACCOUNT_OR_REQUEST_BUSY；三个 Kaggle 账号仍为 HTTP_ERROR。实际 evaluate wall 25.280028435 秒，plan/execute、资源分配和科学调用均为 0。该新观测不改写此前 unknown job，ready 仍只表示入口资格。完整原件 SHA、返回码和私有回执归档于 `Hepta_Cloud_Readiness_20261218T1322Z.private.zip`，公开摘要见 `qualification/wsp_cloud_readiness_20261218T1322Z_6016`。

控制接口超时和共享工作区重置后，三个 Library 包按原 SHA 恢复，GitHub head/tree 回读一致。未知启动使用原完整 payload 和原幂等身份对账；reused=false 如实保留。恢复文件和重读源码未计为新模型实验。

12月20日纽约07:54实际刷新HeptaCompute标准evaluate入口，durable job成功、exit0，wall27.320秒。3个Colab账户authenticated且ready，3个Kaggle账户返回HTTP_ERROR；没有创建plan、分配runtime或启动模型。完整原stdout2,329字节SHA113f32ec034210d27c8f4280dbbdd9d46b149ffdc6eee725cfc0959b6ee664ce。

本次hidden检查的完整必要输入即使把expected H换为完整/分域哈希，tar.gz再base64仍为812,668字节，超过现有Colab内联262,144字节上限，且尚未计loader。全部X85不能按大小筛掉部分状态；因此该有限本地核对有具体输入合同理由，并非宣称Colab不可用。云资格不等于实际分配。完整快照及保存回执见 `qualification/wsp_cloud_readiness_20261220T1254Z_6016`。

### 10.1 当前v14私有输入与原Colab执行故障

本次完整读取已安装v14来源和正常wrapper。`--colab-private-inputs-v1`允许16件私有输入、每件≤4MiB、总量≤8MiB，并绑定完整manifest、归档、账号、request和worker来源。262,144字节source上限仍约束代码，不再限制该独立输入总量。旧“只能内联输入”的理由不能继续作为当前实验受阻的解释。

单单元筛查15输入共4,598,436 B。原/tmp staging因账户磁盘配额失败，部分文件和errno保留；采用普通home盘后，全15输入逐件核对通过，未提高配额或删状态。唯一正常科学请求wsp601614-singleunit-necessary-colab-20261220-v1完成allocation、bind和local submit，adapter job为07710049-2199-4062-b729-32d326c6449a。

原ledger先记录private_stage_dispatch_intent，再记录ConnectionError，随后状态读取FileNotFoundError。完整178 B IOPub报告private_inputs_claimed=true、scientific_child_started=false；没有private_archive_whole_bytes_verified事件。按完整固定adapter调用顺序和已终止原controller，这次未进入科学wrapper dispatch，新增科学次数0。原云账本仍unknown，terminal receipt/artifacts为空，router exit0不代表科学成功。

随后普通manage reconcile返回FIXED_RUNTIME_NOT_FOUND；14:41:42 UTC同science-key普通inspect仍RECONCILIATION_REQUIRED。该观察不说明runtime消失原因，也不补造原云终止证明。一项只读inspect controller曾launch_unknown，经原job目录和精确服务缺失核对后，使用正式retire_unobserved接口封住其未来启动，历史结果仍unknown；后续只读inspect使用新controller身份，没有重放科学工作。

完整输入、配额失败、账号占用拒绝、execute/inspect、原ledger/IOPub和adapter来源保存于Hepta_Colab_SingleUnit_Original_Execution_20261220.private.zip，3,469,726 B、SHA d684578c45f8493a5608788aee263a8a52e4f313ead10db50f5ee16da6813dd9。27成员/26清单文件及嵌套15输入均完整核对。最新普通reconcile/inspect观察另作追加保全。

SDK阶段化观察正在定位。没有修改auth、owner、profile、ledger或release限制，没有直接删除unknown任务拥有的runtime，没有换账号复制同一单单元实验。联合Q/Belief是独立数学问题，通过正常readiness选择和原冻结预算申请执行，实际科学次数由其自己的回执认定。

### 10.2 只读诊断集成、资源上限与原字节恢复

15:00:48 UTC正常Kaggle evaluate完成，三个账户均ready=false/HTTP_ERROR，probe失败不等于凭据失效。独立finite50此前科学次数0，故在明确地点修订后使用已有本地executor环境，不安装依赖、不改原14输入或科学预算；原两个unknown云任务不重投。

新stage-inspect管理桥接保持原schema2和job_registry，旧runner及身份/owner/路径校验不变。只读observer15项及控制helper7项离线测试通过；后续真实完整manage/launcher/dispatcher入口8项唯一运行在CPU5/6、wall15预算停止：两项有明确ok，第三项开始但无终态，余下未完成。child−9、parent timeout，wall15.879397706秒、child CPU6.219183秒，完整stderr/receipt/fixture保留，没有称8项通过或安装新control。后续源优化与剩余功能续验需单独冻结，禁止把fixture解释器或FakeProvider当成真实SDK资格。

执行环境重连后/tmp原件丢失，finite50完整39成员包和独立静审从Library按原SHA恢复到workspace，全部38原文件逐字校验；模型未重跑。workspace整盘一度近满，只移动本任务已经Library保全的12.85MB重复下载缓存，其他工作未清理。新研究证据按完整文件持续保存Library；恢复操作不计作实验时长。

剩余6项入口功能续验随后单独冻结为两组、每组3项，复用原已保存完整测试体；旧2项及observer15/helper7不重复。首组唯一child在15.108071086秒wall后timeout、exit−9，child CPU0.469085秒，stdout/stderr为空；CHILD_PROFILE、SETUP_STARTED与任何case STARTED/COMPLETED均未产生，第二组没有启动。42个输入608963 B前后相同。完整失败包193691 B、SHA6da5095ce99b54b38737c2fae348ffed9f15c491f980d448d589574d8d4fe64c已保存Library，标识libfile_fde3_f-cf4d345250c481919ee6875963892243_8da960a3c0b48191a74898256d846263。该结果没有证明Fixture或任一断言失败；其阻塞发生在留下阶段证据之前。

为定位上述问题，另冻结了只运行原bootstrap前缀的一次诊断：在最早Python入口、每项import及每个42项原输入读取前后留痕，观察仅自有child的/proc计数及系统总量；不导入remaining_tests、不构造Fixture、不运行测试或科学任务。源52成员包205148 B、SHA150f76aeaebb255411c3cc5651c055a1487d087d56fd1ea5a4f537eff86725bd已保存Library，标识libfile_fde3_f-1a15281381b081918defbffb8d83b738_8da960a3c0b48191a74898256d846263。Root完整审阅48项643258 B pins及原guard AST相等后批准唯一运行。执行期间环境从reconnecting变为offline；已观察最早controller stderr，原session18075随后transport-disconnected，是否进入child Popen及其终态需从原目录对账，未重新启动。当前重连不能倒推为此前两次超时的确定原因。新control尚未因此获得安装资格。环境恢复后，Root再次核对主报告、顺序头RESULT和原生资格报告完整SHA一致；恢复文件不算新实验。

### 10.3 原bootstrap采样恢复及ROG六项功能续验通过

原bootstrap单次诊断的六件原文件恢复，CHILD_PID确认Popen已返回PID6；四条原采样R/R/R/D，末次wchan为reclaim_throttle。首尾schedstat差为CPU26,117,576 ns、runqueue等待1,566,598,056 ns，两流均0。/proc顺序读取非原子；缺原终态，不能声称timeout、OOM或正常退出，也不能倒推此前两次超时原因。14成员完整原件210203 B、SHAd5fc00fa8723665fb7fcbafa94c0ad970964e752fa40a8643a8fc96aa035b845保全Library libfile_fde3_f-b20151039b188191a78c8d14de7b545a_8da960a3c0b48191a74898256d846263。48pins不变，未重跑诊断。

随后显式改到真实ROG已注册Python3.14.4，原6测试体、56pins687738 B及guard/inside AST保持，新增最早stderr/PID记录；两child各3项，原CPU5/6、AS256 MiB、wall15秒不变。正常create-only源码准备58件703981 B成功后，唯一durable功能job 1a29460dc3f-d253-168已正常exit0、output_complete/durable：六项全OK、0failure/error/skip，旧已通过2/15/7项未重跑。两child CPU合计0.251945秒、Popen wall合计0.340551808秒，controller wall0.363753045秒。原receipt2945 B、SHAe6743da4e034fbf2f05f734731efe44856a525ce96b008d0ead1a480c5b45acd。

全部100执行普通文件1121613 B已正常读回，含两完整fixture、SQLite和ZIP；独立字节验证确认46份fixture源与原件相同、56pins/实际limits/两流/6对STARTED-COMPLETED一致，不重跑测试。完整134成员包892528 B、SHAdcb579f163d6e011480492be159f95494d4e51071f2a6e154c98d7161cbd8b90，Library libfile_fde3_f-f731de91f4848191be6a36e2d2da9200_8da960a3c0b48191a74898256d846263。

剩余入口功能资格已闭合；旧timeout/unknown原状保留。累计功能覆盖跨Python3.12/3.14，不声称所有旧测试在新解释器重跑。生产安装按14文件create-only完整closure、原dispatcher验证及正常h.binary_write版本CAS准备；六项离线成功不改写旧云科学任务的unknown，也不证明真实SDK可观察到已消失的runtime。

### 10.4 正常只读阶段检查已安装，旧任务科学结果仍未知

一次正常h.binary_write版本CAS已将14件控制闭包登记到ROG，原dispatcher完整校验通过。登记内容14,785 B、SHA2953c8b87965b1856b573e12f855f9e42aa7f7785fb6dbc72ed974ef38c2e73d；mode0600、uid/gid1000、单硬链接保持，原job_registry逐项相同。回读job1a29476b47d-d253-2b0 exit0，复核RESULT1,015 B、SHA33c89f102b45abf13f2913d327b246b5d2bb24423d035879dce3c3e9cb0243b5；登记全文另以原版本binary_read核对。

joint和single-unit原任务各经正常账户launcher实际调用一次manage stage-inspect。控制job1a29478c7b3-d253-2c2和1a2947964f9-d253-2cd均exit0、输出完整，返回fixed_cloud_runtime_no_longer_exists／UNAVAILABLE_NO_REMOTE_OBJECT_READS。远端对象读取0，原local_state仍unknown，未重投／释放或改科学账本。该结果关闭正常只读入口的功能和发布阻塞，没有补齐原claim/input/status或child完成记录，也不能由当前runtime缺失推断其历史执行和消失原因。

完整57成员包1,207,849 B、SHAbbaab9ea56d4b183700ccd9f17945372f7d7a5712a09f4344feee6fb12eb5fae，Library libfile_fde3_f-a482ef4f03788191a59ce8f0e351c979_8da960a3c0b48191a74898256d846263。报告6,980 B、SHA315b6b27ea2f0269adb91c3730b4a894a9573afb9bbf0f3f42a927d2a834c610，Library libfile_fde3_f-2e13fcd9eaac8191883c84b19959996b_8da960a3c0b48191a74898256d846263。根已读登记复核与两项原stdout。此前INVALID_ARGUMENT和显示TypeError保留，未导致再次发布。生产阶段receipt sink还需独立实现，不能补造历史。

### 10.5 阶段回执的11项新功能资格及原任务错误归因

阶段receipt sink的11项新本地隔离测试已实际全部通过，保留全部11套fixture原件和逐项started／terminal记录。旧15/7/6项未重复；没有真实SDK、账户或科学调用。完整31成员包为189,602字节、SHAaf0819df8fd53e8c4ec943cae0e5ad91271bb316561eb4981541a8153862e947，Library标识libfile_fde3_f-5b810da1e4f081918160f0a63f2b7c8d_8da960a3c0b48191a74898256d846263。通过隔离功能测试仍不等于安装或真实Colab私有阶段成功。

B49实际50任务曾出现wrapper DISPATCH_LEDGER_INVALID，但同一原任务随后正常inspect、collect并release，submit_attempts始终为1。原execute/inspect/collect的run及observation全对象相等；此结果说明正常观察恢复，不能断言SQLite损坏或锁故障。原固定dispatcher把多种schema／quick_check／行条件和sqlite3.Error映射到同一拒绝码，缺少原SQLite错误码，具体原因保持UNKNOWN。完整只读归因包Library为libfile_fde3_f-a19a21c25ef88191a3ed3546dad3afa6_8da960a3c0b48191a74898256d846263。

跨版本stage-inspect的下一实现只从原job已注册runner选择完整原release，同时保留既有dispatcher、observer及账户／源身份约束。该实现不得回退current runner、改原账本或重投旧科学请求。当前正在完成它的独立7项本地功能资格；真实发布与新的私有输入科学执行另行绑定。

### 10.6 原release绑定的7项新增资格已完成

阶段回执通过原注册release路由的7项功能案例全部通过，21项case事件已持久化。43项pins前后核对，实际child CPU4.094165秒、wall5.111562076秒，parent CPU0.179139622秒、wall5.283978341秒。没有SDK、网络、模型或云科学调用；旧11／15／7／6项未重复。完整70成员包1,546,686 B、SHA9d19d4cdd3699df9f6a531144e21414d48ac5794bda9f6b2a1e68b98cbcc58e7，Library libfile_fde3_f-9e5841c300a48191b9f04dddbf9bc8ed_8da960a3c0b48191a74898256d846263。

新的正常发布计划使用两个并列、create-only release目录，分别承载job/control，保持旧8个release，再以原CAS同时更新current/control。原路由要求两目录不能相同或相互包含；计划遵守此条件，未修改SDK、授权或dispatcher拒绝规则。实际发布及无模型私有输入资格以随后原执行证据为准，当前不会把功能fixture当作真实Colab阶段成功。

### 10.7 新阶段回执release正常安装、注册及闭包核验完成

原hidden sidecar路径上传被正常能力边界拒绝的记录保留，未经另一路进程绕过。v2使用正常任务源ZIP路径，唯一正常binary_write上传130,259 B并分两段完整读回。原正常process入口实际stage出31个源文件446,391 B；create-only prepare生成两个并列release、34个文件699,492 B，root逐件完整回读与17个合格payload各两份完全一致。旧8个release保持。

随后正常binary_write按原版本执行一次release-map CAS，写入17,277 B、SHAd26d1aa95edec571a5ef86fb0d7c544ab0d7291bae6c52bb6472da025a5ddd4b。实际CAS回执及绑定输入再以正常接口上传和完整读取，原installer的verify-registered执行完成：REGISTERED_BYTES_AND_CLOSURES_VERIFIED，34个源文件、原8个release及完整job/control身份闭包通过。

job身份8d17b86eaf7cbf14f950c2bef22e6e021b1ce030e79a1dce57b5942e839c2940，control闭包568b8dd7e1bb302b390c7fa0844f0cd320c4d7b5d1a09d3ba122370c84d89a3b。注册后核验job为1a294ff57af-d253-9bf，succeeded／exit0／durable complete／reused=false。该entry未返回CPU，故实际CPU标为未知；创建到终态1.089秒不是纯driver运行时间，资源上限也不冒充实际成本。

源stage实际CPU0.003853460秒／wall0.009048683秒；release prepare实际CPU0.056786977秒／wall0.143967591秒。最终13成员注册核验包10,682 B、SHAf785c59a59407ebe040a7c0aba00620b16d79df978a4df5e991298a740849f4a，Library libfile_fde3_f-0b4a9423270c8191bb6230ec551a2e88_8da960a3c0b48191a74898256d846263；原source-stage、prepare、upload各阶段完整归档分别保留，实际opaque版本不公开。

这一结果关闭正常发布及来源核验阻塞。SDK导入、账号账本读取、科学任务及旧未知任务重投均0；真实云私有输入传输、bootstrap、执行、收取和释放仍需新最小无模型流程验证。原joint／single-unit unknown任务状态未改变，当前成功安装不能倒推出它们历史成功或失败。

### 10.8 正常Colab小私有输入全流程实际通过

新最小无模型任务使用230 B私有输入、953 B完整SDK归档，正常分配、prepare、上传、全字节读回、科学子进程、官方输入/资源回执、收取及release均完成。原business key保持，submit_attempts始终1，最终COLLECTED、release confirmed，child stopped=true。最初一次controller误用`--json`的parser失败完整保留，纠正后的普通命令未改变科学任务身份。

37行完整phase为51,739 B、SHA55ef8873680718a8d6ed95751338fdeb9bf511b7d608635e4fd08bb0621d4b03，共17个完成ENTER/RETURN、0RAISE。provider打开/断开三次来自正常submit、inspect、collect观察连接，不能当成三次科学提交。root独立核验原字节、链和来源绑定；旧离线检查器误限provider只开一次的失败保留，修正版只复核保存数据，未再跑云任务。

entry内部CPU0.001965176秒、wall0.001623354秒，不含前置import或整个云控制器；全云CPU未知。完整61件包145,292 B，Library libfile_fde3_f-0f2fa91018c88191819f4ab5c53b11a0_8da960a3c0b48191a74898256d846263；新11文件公开包18,674 B、SHAdcdc14dbae7931aced21057a1ae59516c00542f9a71fac250f1e16e1129fc09c，Library libfile_fde3_f-40b74643ba2c81918591c6ca2ff47e88_8da960a3c0b48191a74898256d846263。这个小输入结果只证明已执行规模，后续大输入须单独核验。

### 10.9 原球QP大输入在上传处失败，未产生数学结果

原16个科学输入5,751,698 B经正常路径完整stage与plan核对，正式SDK归档5,758,424 B。唯一execute已分配、绑定并提交prepare；`archive_put`和外层`archive_upload`依次记录requests.exceptions.ConnectionError，后续状态读取报FileNotFoundError。正常execute controller虽exit0，业务为RECONCILIATION_REQUIRED/unknown；正常collect exit2并返回REMOTE_COMPLETION_UNCONFIRMED，没有科学产物。

collect后的完整36行阶段原件50,148 B、SHAce97cb5c5ec189c56e5da02fbf1a561f6d2d645c7facf76e2c73e406975bc127，17个调用配对全部完成，原32行前缀保持。root独立重算全部链与源绑定，并核对178 B完整prepare IOPub，其明确记录private_inputs_claimed=true、scientific_child_started=false。原注册源码同步执行`_stage_private`，上传异常跳过紧随其后的science_wrapper_execute；该controller已经durably退出。因此可从完整源码及实际控制流推出此次科学wrapper/solver调用为0，但不伪造远端终态或将业务unknown改成已关闭。

先前正常reconcile观察owned/bound；随后沿原identity的一次普通release实际exit2并返回FIXED_RUNTIME_NOT_FOUND（完整stdout 60 B、SHA6cde861f9c5c41bf48f3e99fd24a58cdaef5526f52f3899d5eeda618aaa0e300）。这两个分时观测均保留，release未成功，旧业务unknown与cloud stopped未确认状态不改写。没有direct unassign或账本修改。remote部分归档是否存在、ConnectionError的底层原因、整个云CPU均未知。单次大包PUT的体积是待验证假设，不能仅凭小包成功/大包失败宣称根因。当前标准Contents分块传输修订保持原总量、文件数、单文件、identity、claim和完整SHA门，尚未安装或用于重投旧请求。

2026-12-20 20:37:01 UTC（纽约15:37:01）的普通Kaggle CPU evaluate对三个已配置账号均返回HTTP_ERROR/ready=false；没有allocation或science，不据此断言凭据失效。完整106件原始失败证据含16输入、entry、注册源码、全部controller原响应、阶段和readiness，为2,430,383 B、SHA1dd6ecdaf30caff39ed5fafc27d3b1d46946ab60375564c88f184d6b69e99db5，Library libfile_fde3_f-fa5a7473f99c819199cb306063059973_8da960a3c0b48191a74898256d846263。root另存2,022 B完整控制流复核，SHAc8882c2e9385e9f1fe72513b97e94449ea5c216beb410c0d3aba4206127504ae。该失败不是优化不可行或候选质量失败；任何新场地须先绑定已有未执行科学问题及单次预算。

### 10.10 分块传输12项实际资格与正常发布首次拒绝

只改OfficialSDKProvider.upload_private_archive的1MiB标准Contents分块实现完成12项新增离线功能检查，12/12通过，无失败、跳过、SDK/网络/科学执行或旧资格重跑。实际child CPU1.173031秒、Popen阶段wall6.373434636秒；suite内部计量单列。最大9MiB合成归档的53行阶段记录为231481 B，仍在原128行/256KiB界内；这不是任意身份长度下的容量证明，也不是真实Colab大包通过。

正常native upload随后成功，155795 B源码包完整读回；正常source staging完成39件/542004 B逐字核对。唯一release prepare在PREFLIGHT返回DispatchError，0生产源复制、0registry写入、0CAS。固定validator要求所有保留job的runner SHA唯一，而候选新增job和旧phase-receipts共用同一remote_runner字节，静态可确定候选违反该门。原现场没有具体错误字符串，因此不把这个已证缺陷写成唯一被直接观测到的触发位置。

失败后正常读回registry仍为原17277 B/SHA d26d1aa95edec571a5ef86fb0d7c544ab0d7291bae6c52bb6472da025a5ddd4b。当前准备有实质传输契约验证的新runner版本，保持原唯一身份检查和旧版本；真实多块probe及Adam尚未执行。完整首次发布证据1276770 B，Library libfile_fde3_f-bb911fe94b448191a555f639d452252f_8da960a3c0b48191a74898256d846263。原大QP的unknown云记录仍未宣称关闭。


### 10.11 新runner传输合同8项实际通过，发布续接已核准

新remote_runner只增加私有分块声明绑定：合格adapter/sink/protocol身份、manifest/archive/router、1MiB块与最多9块、分块标志序列和整包SHA读回要求；声明不冒充实际传输成功。非私有路径的旧行为保留。8项预冻结离线用例全部开始、完成并通过，22个输入身份不变，0 SDK、网络、云分配、科学执行、安装或旧资格重跑。实际child CPU0.309675秒、wall0.37919621499895584秒。完整72成员包136367 B、SHA ad6819d5e04dc6d0a081e25d88dde3bd45b1a9a028ab22346d46046e4e92de78，Library libfile_fde3_f-4ed6722d18b08191bdd72c474b1fc0cc_8da960a3c0b48191a74898256d846263。

正常发布v2显式继承旧PREFLIGHT失败，不覆写旧claim；17源中只有实质runner变化，18个原安装函数AST不变，9个旧release描述符保留。根独审完整95件/1303530 B、77源码成员/642130 B、31实际runner8原件及4旧失败绑定后，准许一次正常源码上传、stage、create-only prepare，最多34源码复制。注册CAS另须实际PREPARED_RESULT、34副本和新的registry版本复核。本文冻结时真实多块Colab probe与新科学执行尚未通过；原Adam合同保持0，旧unknown记录不变。

公开源码与8项实际原件见 qualification/wsp_colab_runner8_actual_20261220_6016。正常发布后续事件另记，离线通过不等于真实服务兼容。

### 10.12 正常注册通过，真实首PUT失败及inspect兼容缺口

新分块release已正常CAS注册并完成verify-registered实读，34源对象与9旧release保留；4份原普通上传及原plan完成，两个786432B输入、入口与manifest逐字核对。预定ZIP1573945B及两块1048576+525369只是冻结声明，不能写成实际上传通过。

唯一execute的controller退出0，但业务RECONCILIATION_REQUIRED。32行原phase链中seq19首次archive_put ENTER，seq20 ConnectionError，seq21 archive_upload同错，seq22之后refresh才报FileNotFound。0 PUT RETURN，没有readback／science_wrapper／child／terminal阶段；远端部分写入仍未知，不能据缺项证明远端零效果。原key不重投。

同身份原stage-inspect退出2，STAGE_REGISTERED_READONLY_ABI_UNSUPPORTED；已读源码的closed-set未登记新已资格adapter。下一修复限于显式新ABI与正常注册版本，不放宽unknown／授权门。真实多块云验证尚未闭合，本次没有科学训练。完整82成员失败原件131458B已保存Library libfile_fde3_f-69c8246996ac819182d689c763506066_8da960a3c0b48191a74898256d846263；公开8件及已注册26件源码和实际回读白名单随本版发布。

纽约17:37:48单次正常Kaggle evaluate完成，原controller succeeded／exit0、durable complete；458B stdout SHA bd463ce576605587a80473ccfdbb3c0826f73d5b78bbe50ba506b6dd3380b112。当前ready=false、authenticated=false、blockers=[HTTP_ERROR]，wall1.607秒，0分配／提交；不能由此确定凭据失效或共同网络根因。该当前证据独立于Colab PUT失败，完整包Library libfile_fde3_f-b93c12ae6fe88191ab370021ce06a34b_8da960a3c0b48191a74898256d846263。

### 10.13 只读ABI兼容已正常发布，旧未知任务仍按原证据保留

生产源仅向显式READONLY_ADAPTER_ABI集合加入已核验chunk adapter的完整SHA，另外16源保持。5项新离线功能全部实际通过，child CPU1.324224秒、wall1.366130050秒；未重复旧资格。正常发布准备的17源354076字节全部逐字回读，唯一native CAS成功，19465字节registry完整回读与冻结候选一致。随后正常verify-registered成功，实际RESULT为3606字节、SHA5fcb03c6d0bb281d276fd205c62e5a9b6a645afec4050e33857e3fb56411c288，原dispatcher闭包验证及17源身份通过；10个科学job描述符和current保持原值。

原失败probe现在能经正常stage-inspect退出0读取，四个阶段对象均为ABSENT_THIS_READ；正常router inspect仍为RECONCILIATION_REQUIRED／unknown，submit_attempts=1。普通manager reconcile退出2、FIXED_RUNTIME_NOT_FOUND。当前缺对象不能证明过去未发生部分上传，尚不满足collect／release条件；0旧execute重放、0强制账本转换。关闭的是已定位ABI兼容缺口，真实大输入云计算与旧未知任务的完整调和仍未完成。

完整私有发布／观察原件Library为libfile_fde3_f-2812ecbe12308191b20bb54e43ed9141_8da960a3c0b48191a74898256d846263；公开源码与实际结果包为libfile_fde3_f-31c153afa010819190dd0343d8f9b5b8_8da960a3c0b48191a74898256d846263。所有原授权、所有者、版本、文件／字节限制和来源验证保持；这些工程结果不计为新的模型质量实验。

### 10.14 本次共同编译上传失败的完整归因

13原输入、entry及manifest共15件完成正常传输和冻结计划。实际唯一execute的控制器exit0，但业务为RECONCILIATION_REQUIRED。完整39012B／28行阶段记录和178B IOPub已逐字保全，并从原entry、实际contract、profile与runner重建payload身份。seq19进入首个archive_put，seq20抛ConnectionError，seq21为外层上传异常，seq22才是refresh的FileNotFoundError；0 PUT RETURN、0archive读回、0science wrapper。原源码先完成stage才调用科学wrapper，因此该唯一尝试的编译dispatch严格为0。不能把控制器exit0或后续FileNotFoundError当作模型结果。

同identity正常inspect仍为unknown；stage-inspect显示claim PRESENT_MATCH，其他三件仅本次读取缺失；management reconcile显示原runtime仍bound。本次与旧runtime消失的历史probe不同。PUT远端部分副作用及连接根因仍未知，没有collect、release、重投或账本改写。ROG现有Python缺threadpoolctl；当前会话环境的Python3.12.16、NumPy2.3.5、threadpoolctl3.6.0及libm/libseccomp/libc依赖只读发现成功。备用执行正在绑定同13输入、原协议、entry与45/46CPU、60wall、1GiB上限；本版没有宣称它已经运行。

公开目录仅含摘要、控制流源码摘录和原件SHA；账户、runtime、原始控制回执与opaque版本保全于私有原件。共享Adam准备包75343B／SHA41ee06c9fd006d9254c63e14ad1e09bdbd4ae94f96a4865a396629db0e48a361，Library libfile_fde3_f-9368688d562081918e7389688b0d800b_8da960a3c0b48191a74898256d846263。其协议明确UNBOUND，尚无共同输出时不能启动；root已完整审阅新loader、worker、精确后验、入口、方法及原1000步内核，未执行数值。

### 10.15 共同字节元数据核验的失败与实际修复

原24角色核验v1在CPU20/21秒限制下exit152，原CLAIM与33行EVENTS保存；最后事件为before_one_shared_native_byte_decode，decoder完成按0..1未知保留，不能写成0执行或成功。源码在约193万字解码期间运行全局sys.setprofile，实际后继仅将它换成明确的一次入口包装和调用前／返回后事件，原decoder字节、24原件、13下游输入及全部预算均不变。新v2明确累计decode上限2，不覆盖旧失败。

v2实际exit0，shared_decodes_started/returned均1，7NPZ／13165行／1935255原字完整对应。process CPU1.442540989秒、worker CPU1.340482171秒、wall1.358225669秒，均为内部快照而非wait4。没有compiler、solver、model或native调用。实际ADMISSION10235B／SHAc9264b00f6d49a2565b0649ec3d5bda21c26754c398b59944d5dd8512b58c984；RESULT2039B／SHAca5db94d53140c94ece65e5f86178f8149a70aebc0339587cfdbf9b2a9d3232b。原生13后继输入6757222B满足原上限，HIA和Adam复用同一decode_expectations。

## 十一、V51 历史交付与当时未闭合目标（当前见第一节）

| 方向 | 当前已经有的证据 | 原目标仍缺什么 |
|---|---|---|
| Pocket4 真实模型 | 原 checkpoint/adapter；本轮完整状态原件，成熟标签 0、当前新段 18 次连接失败与 0 quote | 恢复新鲜输入、独立成熟标签和真实未来收益 |
| 最新方法 | WeightCode、Theta200M、ALTER 已有实际结果；新增三篇主源与 CoreWSP 官方小 fixture | CoreWSP 18 build 实测、完整大型任务及同总预算训练／编辑对照 |
| 状态表示与 First-Passage/Reset | 原解析/实现审查、非 Q/H 来源绑定、有限 DAG 价值分析 | 跨任务因果修复及真实 reset 环的有限价值和稳定收益 |
| Call/Put 与 Belief | 原三阶段结构、B49 实际有限修复和全部回归结果 | 独立范围中的双通道与 Belief 稳定收益 |
| Continuation Q | 原 49 通过与全 177 负例；319 状态 inner403/outer406；两臂精确逆像均原 4,339 字全域 | 原生逐位／动作关系核验、跨世界满足硬 floor 的改进候选 |
| 精确权重规划 | 单 Q 逆像真实资格；全 147 共享/一般 F32 源；完整策略分区/六 gap 推导及独审 | 合成与真实 147 资格、源绑定和资源资格、多世界全目标实际优化 |
| NDU 控制 | 硬 floor、两 law 共同策略门、失败回滚、有限 DAG 完整值约化新证明 | 声明目标的端到端改善和公平总成本对照 |
| HIA 事务与 MCP | owner 原 3 forward + 2 inverse；已完成事务真实 stdio 重入、零新 native；已完成态与 EOF 范围已核 | 新候选 MCP 闭环、持久性/并发、live F64/规划器；真实 crash 分支受自动审查拒绝，未称通过 |
| 云执行与原件 | 本次上传失败完整包、源绑定科学 0、普通 collect/reconcile/release 原结果保全 | 业务 UNKNOWN/quiescence/释放，旧 iid17 与云终态，origin-only 两件原件；迁移中未归档文件另列缺失 |

仅把已实测范围标为完成。源码、证明、准备和实际结果保持独立，负例、失败尝试和未知执行均保留。


## 十二、复核入口

- qualification/wsp_research_continuation_20261221_v51_6016：单 Q 精确逆像实测、策略分区与 gap 新证明、共享 147 源码、原 Colab 失败与最新方法准备。

- qualification/wsp_research_continuation_20261221_v50_6016：真实MCP已完成事务重入、必要外域实际结果、精确舍入逆像证明/源码及两份独立静审。

- qualification/wsp_research_continuation_20261221_v49_6016：ALTER官方完整源码与实际矩阵、必要外域/区间夹逼及独审、MCP main构建实际结果。
- qualification/wsp_catalog319_exact_dag_actual_20261221_6016：10节点精确DAG、全R3等式、共同安全集合和完整负例摘要；source见wsp_finite_saved_policy_catalog_dag_revision3_20261221_6016。

- qualification/wsp_research_continuation_20261221_v48_6016：新安全区间/Belief/Reset推导与独审、真实五patch回滚及V5构建、live HIA profile、177全部原件保全和最新一手资料。
- qualification/wsp_interval_value_planner_source_20261221_6016：六个新区间规划模块、五个未改精确模块与静态资格；尚无全域执行。

- qualification/wsp_research_continuation_20261221_v47_6016：区间价值规划与独审、iid17原启动未知清算、HIA真实失败及方向／测试路径修复、Pocket4 02:08状态。

- qualification/wsp_research_continuation_20261221_v46_6016：新e6固定177质量、单坐标原生规划与95族证明、真实加载器失败和证据缺口、最新Pocket4状态。

- qualification/wsp_research_continuation_20261220_v45_6016：support≤1存储修复实际、三点精确PAIR最优、真实24图价值界及根独立完整字节复核。

- qualification/wsp_research_continuation_20261220_v44_6016：三状态H实际来源、新raw-mass36实际资格、单坐标族源码与rank/球18项实际资格。

- qualification/wsp_b49_savedlambda_outer_actual_20261220_6016：四域实际精确转移、独立保存标量复核及去R4的η盒推论。
- qualification/wsp_colab_runner8_actual_20261220_6016：新runner8项资格、完整公开源码和实际原件。
- 本目录 Hepta_NDU_Reachability_And_Law_Robustness_20261220_ZH.md：连续law反例、Bernstein递推、稳健动作和可达收益推导。

- qualification/wsp_complete2_ck_20261218_6016：两个根的完整可存活后缀、实际Boolean运行、旧99支持身份及未取16H清单。
- qualification/wsp_joint_qb_contracts_20261218_6016：joint Q/B条件凸域、实际terminal必要移动、原exp语义和全部保存算术成本。
- qualification/wsp_weightcode_scan_20261218_6016：官方程序、九臂结果与成本。
- qualification/wsp_toolkit_checkpoint_preflight_20261218_601614：最新标准库原 CLI 的真实 checkpoint 静态复核。
- qualification/wsp_pocket4_weight_diagnosis_20261218_6016：实际适配器分析、保存统计、有效 BA、安装源码绑定。
- qualification/wsp_saved_first_divergence_application_20261218_601614：161 世界归因和单步反事实。
- qualification/wsp_matched161_fresh128_recovery_20261218_6016：原挑战恢复及 102 项聚合核对。
- qualification/wsp_fit53_matched161_autograd_20261217_2a7_v2/audited_result：此前真实训练与独立审核。
- qualification/wsp_fixed_bp4_q147_projection_20261218_601614：本轮固定 B 的 Q147 原协议、唯一求解、完整设计集验证与四根退化。
- qualification/wsp_checkpoint_graph_audit_20261217_77ebb/price_act_objective_boundary：实际 utility 的功能依赖证明。
- qualification/wsp_readonly_routes_pocket_review_20261218_6016：当时 Kaggle readiness、真实 Pocket4 独立输入缺口和三项静态审阅。
- qualification/wsp_bp4_exact_recovery_original_audit_20261218_6016：同 BP4 起点配对完整原 Actor 审核、非根退化、实际恢复成本与原门。
- qualification/wsp_exact_active_set_q147_20261218_6016：精确 KKT 唯一连续最优、同一 F32 身份与独立整数复核。
- qualification/wsp_bp4_five_endpoint_fresh128_20261218_6016/frozen：五固定端点新世界比较冻结协议。
- qualification/wsp_exposure_ledger_3952_20261218_6016：3,952 条已曝光物理签名、原件与验证回执。
- qualification/wsp_pocket4_original_request_recovery_20261218_6016：当前候选原 no-forward 记录、截断目录清单和请求对账。
- 本目录 BELIEF_B49_DIRECT_EDIT_ZH.md、STORED_PARAMETER_FEASIBILITY_ZH.md、RESET_NDU_POLICY_IMPROVEMENT_ZH.md：直接编辑与误差传播推导。
- 本目录 POCKET4_ACT64_DIRECT_EDIT_ZH.md：实际ACT64可行性、代价/弃权门、均衡训练与NDU边界。
- 本目录 NDU_POLICY_ENVELOPE_TO_WEIGHTS_ZH.md：单 law 策略价值包络、跨 law 同时保留的充分条件、非线性 NDU 的单调收缩条件及共享权重可表示性。
- 本目录 FROZEN_HEAD_SCORE_SCREEN_ZH.md：固定 H49、存储 F32 修改和原生舍入界下的动作稳定筛查。
- qualification/wsp_exposed17_viability_20261218_6016：17 世界的两模式可行性、22 个冻结策略、44 次精确 DP、完整闭包和全部原始结果。
- qualification/wsp_fresh128_target_selector_20261218_6016：固定 SQ17/BP4_111 目标、854 行新 H 范围与旧 1,387 行复用。
- qualification/wsp_closed854_hcapture_20261218_6016：854 次原环境实际 Actor 捕获、完整原输出逐字核对及 2,241 行联合输入身份。
- qualification/wsp_closed2241_constraint_preflight_20261218_6016：5,632 个 Q 比较、1,794 个固定比较、旧盒不可能见证与历史 R 球必要条件。
- qualification/wsp_pocket4_current_status_20261218T1335Z_6016：08:34–08:35 纽约时间当前状态、未改变的候选及原件归档身份。
- 本目录 SHARED_Q147_REALIZATION_ZH.md：严格策略区、闭凸内域、F32 存储与联合安全动作选择的理论边界。
- qualification/wsp_closed2241_necessary_outer_lp_20261218_6016：唯一 LP、实际 F32 必要外域、50 行有理数分离见证、独立原输入复核及全部成本/空间拒绝记录。
- qualification/wsp_exposed17_incremental_values_20261218_6016：170 行精确增量 backup、19,160 项原参考相等、完整推导与单次执行回执。
- qualification/wsp_cloud_readiness_20261218T1322Z_6016：08:22 纽约时间的实际云入口资格、原 durable job 终态与私有归档身份。
- hepta-runtime 的 experiments/weight/hia_saved_head_cohort_bridge_20261218/completed_stdio_v1：新研究二进制、10 调用真实 MCP 验收、完整父权重恢复与实际资源计量。
- 本目录 POCKET4_PARENT_TEMPORAL_SCOPE_ZH.md：父原源码匹配、62 行条件性时间排除、保留的原窗口状态和独立审阅。
- qualification/wsp_fresh128_four_world_causal_20261218_6016：四个已曝光世界的原始精确分解、资源回执与完整失败记录。
- qualification/wsp_pocket4_actual_six_forward_20261218_6016：六次原设备完整前向、真实隐藏量身份、原输出合同与资源回执。
- qualification/wsp_fixed_head_score_screen_20261218_6016：全 71,433 状态精确筛查、原 v1 失败与 v2 原始结果。
- qualification/wsp_pocket4_parent_original_data_20261218_6016：完整父数据身份、原筛选器和训练源码、19/17 成员重建及三份源前缀结果。
- qualification/wsp_saved71433_full_archive_preservation_20261218_6016：23 MB 原始实验归档与分离传输审计的 Library 身份和独立全文件复核。
- qualification/wsp_pocket4_saved_geometry_20261218_6016：固定 PRICE 像集、ACT 最小有效矩阵范数、表示/适配器/舍入分解与原输入类型失败。
- 本目录 POCKET4_FROZEN_CALIBRATION_GEOMETRY_ZH.md：实际数值与完整可达性推导；POCKET4_F32_NORM_BOUND_ZH.md：从实际 F32 合并检查到未合并执行上界的条件性推导，尚未宣称原部署全部合同已满足。

实际小 checkpoint、私有输入和完整运行原件另存证据包。Git 保存代码、协议、身份及聚合结果；结论的适用范围由固定输入与数值语义决定。

- qualification/wsp_closed2272_convex_qp_failed_20261218_6016：原QP技术失败、零候选及原完整证据。
- qualification/wsp_closed2272_saved_matrix_diagnosis_20261218_6016：精确行结构与一次数值SVD。
- qualification/wsp_closed2272_independent_outer_proof_20261218_6016：新2272实际F32必要外域的严格分离。
- qualification/wsp_closed2272_independent_root_review_20261218_6016：只从原始参数与NPY字重建的独立复核，包含旧键名失败。
- qualification/wsp_closed2272_fixed99_diagnosis_20261218_6016：99支持、终端依赖、同乘子必要半径与后续方法边界。
- qualification/wsp_batched_T_native_consumer_20261218_6016：T三批真实MCP与预算20失败回滚；完整代码位于hepta-runtime a3fcff8f。
- qualification/wsp_prior2241_h854_complete_archive_preservation_20261218_6016：旧联合2241和854H的完整原件恢复，未新增科学执行。

新增结果入口：

- qualification/wsp_theta200m_official_three_arm_20261218_6016/actual_results_v2：三臂原RESULT、全部评价和真实端点身份。
- qualification/wsp_complete_ck16_hcapture_20261218_6016：16行原Actor捕取、新2,288行身份与完整回收证据。
- qualification/wsp_safe_action_cells_20261218_6016：可达性/保护条件、精确剪枝下界与数学静审。
- qualification/wsp_native_kkt_qualified_root_review_20261218_6016：HIA真实KKT验收的root完整归档复核与远端绑定。

12月20日新增复核入口：

- qualification/wsp_closed2288_necessary_outer_20261220_6016：唯一必要外域LP、99支持精确分离、完整实际成本。
- qualification/wsp_closed2288_independent_raw_review_20261220_6016：不使用编译RHS的原始权重/状态独立重建与首次protocol gate失败记录。
- qualification/wsp_theta200m_paired_saved_output_20261220_6016：同10,000例三臂逐样本正确转换与类别退化。
- qualification/wsp_x85_reconstruction_20261220_6016：真实输入身份、逐字mass/bank、公有特征重构和完整原件位置。
- qualification/wsp_single_hidden_unit_intervals_20261220_6016：86维共享条带、严格边界、STOP等式和clip补充证明。
- qualification/wsp_neuron_main_delta_20261220_6016：固定main提交26份相关源码/文档审阅。
- qualification/wsp_primary_literature_update_20261220_6016：最新一手论文版本、训练边界与验证预算。
- qualification/wsp_pocket4_current_status_20261220_6016：最新完整状态、原job和9,988字节adapter身份。
- qualification/wsp_cloud_readiness_20261220T1254Z_6016：最新3个Colab ready、3个Kaggle HTTP_ERROR的原执行身份。


本版新增可复核入口：

- qualification/wsp_currenth_head50_actual_20261220_6016：唯一实际50行、数值profile、完整输入与输出归档索引。
- qualification/wsp_currenth_fixed99_actual_error_budget_20261220_6016：原99乘子、当前H和实际终值的有理数结果及误差要求。
- qualification/wsp_stoprank_actual_condition_20261220_6016：STOP条件为空的否定结果、源、协议与唯一回执。
- qualification/wsp_terminal_common_component_20261220_6016：共同分量完整推导及精确一维动作合同。

- qualification/wsp_research_continuation_20261220_v25_6016：本次全F32数值域排除、真实50共同偏移失败、原生24项资格及保留的资源阻塞摘要。

V29新增代码／结果入口：qualification/wsp_research_continuation_20261220_v29_6016，含belief49_lp、belief49_actual50、belief49_owner、native13452、first_hit、theory、control和pocket4；每项实际原件的Library身份保留在其回执中。

- qualification/wsp_b49_damage_diagnosis_20261220_6016：91处动作变化的逐参数精确归因，5修复／86回退完整保留。
- qualification/wsp_protected2271_b49_actual_20261220_6016：原保护集保守LP唯一数值负结果、完整源码和root保存输出审阅。
- qualification/wsp_incremental_value64_actual_20261220_6016：64组增量精确价值验证、538行复算与28560完整值相同。
- hepta-runtime experiments/weight/hia_b49_native_belief_chain_20261220_v1：完整Belief链14项实际原生功能及全字节回读。

V32新增入口：

- qualification/wsp_protected_b49_original_radius_qp_preparation_20261220_6016：原球QP冻结源码、root与独立审阅、距离对偶及必要外域数学说明。
- qualification/wsp_b49_adam_preparation_20261220_6016：固定2271保护集的Adam1000源码和完整静态审阅，科学执行数仍为0。
- qualification/wsp_colab_private_stage_probe_actual_20261220_6016：正常小私有输入的完整阶段、收取/释放与root保存回执复核。
- qualification/wsp_protected_b49_qp_cloud_failure_20261220_6016：大输入上传失败的原结论、完整106件保全入口和root源码/阶段链核对。
- 本目录Hepta_Belief_Semantics_and_Fixed_Law_Value_20261220_ZH.md：实际三种Belief、固定评价law与候选own law的区别及价值依赖。
- hepta-runtime experiments/weight/hia_b49_quality_failure_rollback_20261220_v1：保留第一次校验失败、修订续验和真实质量失败条件触发恢复。

V35新增入口：qualification/wsp_research_continuation_20261220_v35_6016，保存实际状态容量、原生32 root回读、939b同题准备、最新MSP／Cell来源、正常云注册与Pocket4数据阻塞。完整原件与未完成状态按各自Library回执保留。

V36新增入口：qualification/wsp_research_continuation_20261220_v36_6016，保存Pocket4完整OMS来源诊断的公开子集、实际ABI兼容发布与正常观察、Q147共同编译冻结源码及root核验、原生投影后验与成本推导、REA snapshot到WSP的接口映射。原历史负结果、完整敏感原件与未执行步骤继续按原身份保全。

V41新增入口：qualification/wsp_research_continuation_20261220_v41_6016，含累计8实际结果/后验/回执与18文件完整Git核验、固定177独立静审、两类DAG推导、验收合同v2、owner复核和最新一手资料补核。新文件Library保全状态以本版README为准。

V42新增入口：qualification/wsp_research_continuation_20261220_v42_6016，含八轮RN32实际源码与原门、177完整保全和负根身份、自由W独审/锚点方法、DAG32实际结果与最新Pocket4完整状态。

V43新增入口：qualification/wsp_research_continuation_20261220_v43_6016，含因果诊断的公开源码与实际结果、直接有理RN32的25项资格、root完整字节审阅、无分母Bellman及读出推导。第一节重复历史快照已合并，原字节保留于V42提交63b7b86105845611c2978272340ec7dae1b1dc3d；全部历史实验章节保留。


V56新增入口：qualification/wsp_research_continuation_20261220_v56_6016；真实147全部族的策略常区间、HIA宽整数56实际、13参数功能门、597表示与隐藏差以及合并门证明分别保全。V55完整版本仍由提交176f3acf8f30b56b4709df4bf67d91c7c5208c4f保留。
