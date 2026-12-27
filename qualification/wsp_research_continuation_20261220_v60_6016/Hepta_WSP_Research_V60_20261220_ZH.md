# Hepta WSP V60：实际残差修复、训练消融与原生验证

用户日历：2026-12-20，America/New_York。设备来源时钟单列保留。

## 当前研究结果

本版已完成实际加载的四状态残差修复、Credit初始化消融及18117次HIA原生逆加法调用。固定597点上，唯一残差候选修复四处指定动作，其余593点完整六路Q原字保持。当前剩余实质问题是起始状态收益、风险和费用，以及同一参数工件能否通过完整177世界和独立前向窗口。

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

原48个单元替换几何诊断已完成：21族闭射线最小点κ>0，27族κ=0；后一类对严格正门只有下确界。最小保存距离平方0.66081024789144，原e6 body到P距离平方0.24297909776745。没有声明body预算、选单元或生成该路线候选。见[完整几何报告](./body_geometry/Hepta_T4_48_Body_Ray_Geometry_Actual_Report_ZH.md)。

令Δ=Ve6−VR3，B为四状态，πB在B恢复R3、其他保持e6。V59的精确比较给出两law下

\[
b=\mathbf1_B(P_{R3}-I)\Delta\ge0,\qquad
G=V_{\pi_B}-V_{e6}=(I-P_{\pi_B})^{-1}b
\ge\max(0,-\Delta,b).
\]

四点×两law的八个b严格为正，且相对R3的advantage非负。在同一有限共同DAG、支付和固定law下，πB逐状态不低于R3与e6；本次真实残差动作补齐了这一完整278状态世界内的参数实现。

起始状态严格收益仍取决于到达B的概率。新增门每次调用计费，不能仅在改变动作的四点计费。后继准备计算新G、首次命中p及两策略的非终止决策步数；这是新的图DP，当前尚无该数值。

共同law下两条轨迹在首次进入B前可耦合。范围R的路径指标期望变化至多Rp；任意First-Passage/Reset事件概率变化至多p；置信度β∈[0,1)的上尾CVaR变化至多R·min(1,p/(1−β))。Belief改变law时需另加完整转移行总变差界。详见[容量费用下界](./theory/NDU_RESIDUAL_CAPACITY_CHARGE_BOUND_ZH.md)和[首次曝光/风险推导](./theory/EDIT_EXPOSURE_FIRST_PASSAGE_NDU_BOUND_ZH.md)。尚未据此选择NDU系数或声明全局最优。

### 3. 完整177世界的规划条件

原e6在177世界仍有446/440个负价值状态；残差597点通过不改变原拒绝，也不等于新残差通过177世界。

设d+=max(Δ,0)、d−=min(Δ,0)、M=max(VR3,Ve6)。两父动作相对M的Bellman残差可只由保存Δ及对应转移行构造：

\[
\Gamma_0=P_0d^+-d^+,\qquad \Gamma_1=d^- -P_1d^-.
\]

每个law每状态至少有一个父动作满足Γ≥0。两law允许动作的交集若处处非空，固定规则选择的同一个策略在两law中都逐状态不低于两个父策略。交集为空只说明这一受限充分构造未解，不证明所有动作或网络无解。

若一组状态具有相同完整模型输入、记忆和mask，但当前两父动作允许集合的交集为空，则确定性表示无法同时满足这些受限集合约束。其他合法动作仍可能满足价值下界，不能仅凭该冲突宣布必须增加表示。没有此冲突也不保证固定宽度或范数预算可实现。按状态选择父策略的policy switching是已有方法，本文给出适配保存Δ的消去公式。见[双law包络规划](./theory/TWO_LAW_DELTA_ENVELOPE_PLANNER_ZH.md)。

177世界原E6输出包已按Library原SHA恢复。临时目录因环境重启丢失后，已从同一版本恢复至workspace；这只是原件I/O，没有重跑旧Actor/DP。原父动作、共同law与世界输入的完整来源审计继续，Fresh6仍未读取。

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

122个实际文件659951 B、完整ZIP719252 B及61026 B事后字节复核已保全。见[完整实际消融报告](./credit_initialization_actual_v2/REPORT_CREDIT_INITIALIZATION_ACTUAL_ZH.md)。该结果支持这一合同下统计初始化的价值，尚不支持优于最佳训练或独立未知数据；5折训练集相互重叠，时间上限相同也不等于实际成本相同。

### 5. HIA原生逆加法与下一构造器

原319状态、147族、30305约束行上完成9216次suffix与8901次prefix，共18117次真实原生调用。17925次请求使用此前实际原生返回的依赖。目标ELF保持原46952 B及SHA ec92e222…，没有重编译、新Actor、DP或训练。

全部输入、输出及832字节workspace保全；保全workspace不等于具备18117个独立算术oracle。54351个映射页关闭，567批次的1134条intent/commit事件完整。物理流18624768 B表示447562368 B逻辑帧，两者没有混记。

子CPU5.475963秒、父增量1.256505312秒，合计6.732468312秒；wall6.487036767秒。26成员完整ZIP18944255 B已保存，49件公开文件311254 B已推送并全读回。见[hepta-runtime实际提交](https://github.com/TrillionniumFoundation/hepta-runtime/commit/daecff3fcea59b4249f80be457283c0feaf4e78e)和[资格报告](https://github.com/TrillionniumFoundation/hepta-runtime/blob/daecff3fcea59b4249f80be457283c0feaf4e78e/experiments/weight/hia_inverse_add64_real18117_20261221_v1/QUALIFICATION_REPORT_ZH.md)。

新原生行构造器从Q147/H48生成48产品、49前缀、完整6Q、first-legal竞争者及严格阈值。源码已静审，已唯一生成23089 B HIA文本，拟36项正常有界资格；尚未计为已编译或已运行。独审发现原bias-last测试不能区分顺序，v2仅更换该fixture，目标文本原字复用。原始source-only提交为[c926770](https://github.com/TrillionniumFoundation/hepta-runtime/commit/c9267703b692a9cfdf3ca4a5069b9c8d2a4aa85f)。宿主缓存依赖、147族聚合、完整NDU规划与生产参数事务集成仍需分别闭合。

### 6. 最新公开研究和复现范围

本版重新读取作者原文及项目页，保留以下区别：

- [Sparks of WSP](https://rikiyat.github.io/blog/weight-space-programming/)，2026-11-02，报告GPT直接分析、构造和修复权重的早期例子。Qwen3.5-0.8B的0.016%参数编辑及MATH-500 7.9%→48.1%是作者结果，未登记为本项目复现。
- [ASPIRE](https://arxiv.org/abs/2612.29914v1)，2026-12-18，研究G-Schur补偿、释放既有容量和条件计算写入。[作者页](https://nju3dv-humanoidgroup.github.io/ASPIRE/)明确闭式线性代数路径不依赖Agent或LLM；当前读取页面未提供可固定的官方代码提交。本项目已有合并恒等式、body几何和误差研究，尚未复现其21项实验。新增ReLU是扩容对照，不是ASPIRE原架构无扩容路线的完成。
- [Weight-Space In-Context Reinforcement Learning](https://arxiv.org/abs/2612.24990v1)，2026-12-15，使用已训练experience encoder生成策略。测试时无梯度不等于没有上游训练，论文控制速度不直接成为本项目端到端加速。

此前WeightBench、WeightCode、FWSP、COREWSP等论文、代码和复现审计保留在后文。REA式理解、规划、编辑、验证、回滚适合组织工具；当前实现路线是Agent提出行为约束，解析与精确数值工具构造受限编辑，再验证真实工件并交给固定NDU规则。尚无任意网络都能从权重恢复唯一内部语义的通用保证。

### 7. Pocket4和优先计算入口

本次新读Pocket4控制、评价与adapter完整字节，三个文件为独立快照。来源设备时间为2026-12-21纽约10:51:58与10:52:21，未改写用户日历。

仍为114 completed、2 failed、0 running、0 admitted，状态HOLD_NEW_TRAINING_FORWARD_WINDOW。resource_blockers为空、MemAvailable约13.31GB；此前memory PSI阻塞在本次采样消失。当前控制器仍报告TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT，worker_launch_authority=false，未分配新前向试验。

候选8fe51f…仍NO_FORWARD_TRIAL、future observations=0。实际adapter9988 B、SHA94a8a227…与此前逐字相同。当前automatic_trading=false、broker_orders_sent=0；这不抹去历史OMS未终结订单和报价断流诊断，本次未重新扫描它们。未改变服务、订单、参数或准入门。见[当前Pocket4摘要](./pocket4/PUBLIC_SUMMARY.json)。

HeptaCompute同一原账号的只读检查中，Colab已认证、resource eligible、active_runtime_count=2，但ready=false，原因EXISTING_RUNTIME_REQUIRES_EXPLICIT_BINDING。Kaggle正常查询返回HTTP_ERROR、ready=false。未换账号、抢占runtime或创建科学云任务。旧上传/执行UNKNOWN保持原状态；本地完成不覆盖它们。见[完整当前就绪摘要](./cloud/PUBLIC_SUMMARY.json)。

### 8. 六模块和剩余blocker

| 目标 | 已核验结果 | 下一项实质闭合条件 |
| --- | --- | --- |
| 状态表示 | 实际共享门分开4目标与593保护点 | 177世界完整输入/记忆/mask冲突检查；固定容量实现 |
| First-Passage / Reset | 固定图语义与首次曝光/路径风险推导 | 实际命中概率、完整重置语义及候选路径风险 |
| Call / Put双通道 | 有限597点非目标Q保持；构造器纳入完整6Q/mask | 完整状态集和端到端通道保护 |
| Belief | 组合透传；保存mass/bank原字核验 | 完整集成与候选自有law来源，必要的TV误差界 |
| Continuation Q | 真实参数实现πB；固定两law价值比较适用 | 起始G、全177价值保护、Fresh6原合同 |
| NDU全局控制 | 费用、风险下界和双law规划条件 | 固定目标/硬约束下的真实风险与成本 |
| 原生WSP | 9093投影、48功能项、18117真实逆加法 | 原生行构造、聚合规划、完整参数事务与正常失败回滚 |
| 直接编辑vs训练 | 初始化消融、实际费用和完整负面结果保留 | 同容量/等实际预算强基线与未曝光评价 |
| Pocket4收益 | 当前模型身份和暂停原因刷新 | 权威输入与正式恢复证据、独立前向窗口和质量数据 |

原件留存、实际残差实现、初始化对照和18117接口分别有成功终态。完整177候选、原生端到端规划器和生产收益仍开放。后继继续图计算、全域约束及原生构造器；没有用每小时续研任务或空耗长实验代替研究。


