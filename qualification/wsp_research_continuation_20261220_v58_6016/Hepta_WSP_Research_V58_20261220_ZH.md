# Hepta Weight-Space Programming V58：实际配对、有限分离与原生投影

用户日历基准：2026-12-20，America/New_York。设备源时间及文件中的12月21日标签单独保留。

## 一、当前结论：V58

本版完成三项公开开发任务的固定配对结果保全，取得 T4/C593 的精确仿射分离结果，并完成真实 all147 保存输入的 9,093 次 HIA 投影。Pocket4 的控制状态、评估状态和完整 adapter 也已重新读取。以上结果继续按不同任务、原始来源和实际费用分别报告。

### 1. 直接权重构造与固定 Adam：三任务实际结果

W 复播原官方 program 的统计构造；G 在相同每折预处理和相同架构上，使用三个固定种子、每次1000步 full-batch Adam，只取最后一步。没有 early stop、best-seed/iterate 或本轮调参。Credit-g 新问题明确使用两臂共享的 current pre，同时保留历史 pre 相等门失败。

| 数据集 | W 五折平均 AUC | G 三种子平均 CV AUC | G 三种子 CV 范围 | 实际观察 |
|---|---:|---:|---|---|
| Churn | 0.9267693756411562 | 0.872173119447587 | 0.868042872024524–0.8792755047328724 | W 高于三个 G 种子 |
| Credit-g current-pre | 0.7711130176161062 | 0.7281634637382749 | 0.7204209563029055–0.7332915808739419 | W 高于三个 G 种子 |
| Blood | 0.750309877955759 | 0.7501676519196542 | 0.7440956331045003–0.7575967772692602 | G seed1 高于 W，均值接近 |

Credit-g 的三个 G CV 值依次为 0.7307778540379776、0.7332915808739419、0.7204209563029055。其 W pooled AUC 为 0.7699785867237687；G pooled 值依次为 0.725610278372591、0.7442719486081371、0.7107922912205568。CV 均值、pooled AUC 和种子均值是不同量，不能替代彼此。

Credit-g 实际完成5次 build、15 fits、15000次 Adam更新、24 AUC；五折 W/G 共用训练子集构造的同一 pre，10次 pre 原字身份检查均通过。全部230个历史权重槽位及对应形状相同；五折1190个 pre 节点的比较发现 fold1 和 fold4 各有一处历史差异。fold1 独立诊断已给出具体值相差4个可表示数值间隔；后继完整逐字复核确认，fold4 的另一处差异也为4个可表示数值间隔。历史 Credit 原请求仍是两次 build 后拒绝、0训练/forward/AUC。

这证明的是固定程序与本次固定训练配置在这些已曝光任务上的表现。它没有证明直接编辑普遍优于充分调参的训练，也没有把成品 program 的复播费用当作 GPT 生成该 program 的总费用。Credit 的43→1→1 ReLU结构尤其需要进一步区分预处理贡献、构造初始化和梯度训练贡献。此前文献复现的范围与缺失项继续保留在后文。参见[新配对方法](../wsp_research_continuation_20261220_v58_6016/credit_currentpre/METHOD_CURRENT_PRE_CONTROL_ZH.md)、[实际保存字段](../wsp_research_continuation_20261220_v58_6016/credit_currentpre/actual/RESULT.json)和[Churn/Blood完整报告](../wsp_research_continuation_20261220_v58_6016/recovery/Hepta_CoreWSP_Churn_Blood_Recovery_Actual_Report_ZH.md)。

### 2. 原件恢复、成本及不可改写的历史

原三次配对实验的旧 raw 曾在环境重置后丢失，其状态继续为 OBSERVED_TERMINAL_RAW_ARCHIVE_LOST。此次 Churn/Blood 是明示的恢复性复现：每项147原件完整保全，136个角色的 SHA 与旧完整核对报告一致，包括模型、初始化、末点、优化器、标准化和预测。所有已保存 AUC 字和计数一致。新原件没有被冒充为找回的旧原件，也没有增加独立样本量。

| 新执行 | 逻辑共享准备+W CPU秒 | 逻辑共享准备+G CPU秒 | 完整 child wait4 CPU秒 | parent自身 CPU秒 |
|---|---:|---:|---:|---:|
| Churn 恢复 | 0.157849011 | 7.017504568 | 12.453829 | 0.209160314 |
| Blood 恢复 | 0.117608803 | 3.965268756 | 9.896694 | 0.218377656 |
| Credit current-pre | 0.314981891 | 4.184979589 | 11.491337 | 0.248419822 |

两个逻辑臂共享准备，不能把两个逻辑总数相加；完整进程还含导入、依赖原字核验、观察与保存。这些包含关系不同的时钟不相加。上游 Agent 生成、开发及选择 program 的历史费用未知，不记零，不据此宣称完整研发加速比。

相关原三请求、两次恢复、一次 capture 诊断及此次 current-pre 合计为28次 build、75 fits、75000 Adam更新、120 AUC；这一账本不包括更早官方功能门和 Hepta 其他研究。Credit current-pre 的182原件共1,142,049 B，ZIP为1,224,918 B，SHA bebfcf7a1eab928aa02c2769d999ff20025f6f7be60c11c3d881b6677d12b764。独立父进程已完成归档全成员 roundtrip，原 ZIP 与 PROCESS 在执行器离线之前已保存 Library。恢复后又完成182件原件的独立逐字复核，未重跑科学步骤；[完整实际报告](../wsp_research_continuation_20261220_v58_6016/credit_currentpre/actual/REPORT_ZH.md)与[BYTE_REVIEW](../wsp_research_continuation_20261220_v58_6016/credit_currentpre/actual/BYTE_REVIEW.json)保留全部逐折差异。

详见本版 recovery 两篇实际报告、credit_currentpre 的方法、源码、协议、实际字段与原 PROCESS。全数据/模型原件通过本版 LIBRARY_ORIGINALS.json 指向的已保存包获取。公开源码不包含私有 checkpoint 或状态矩阵。参见[Credit原PROCESS](../wsp_research_continuation_20261220_v58_6016/credit_currentpre/actual/PROCESS_RECEIPT.json)、[原始Library索引](../wsp_research_continuation_20261220_v58_6016/LIBRARY_ORIGINALS.json)及[单fold差异诊断](../wsp_research_continuation_20261220_v58_6016/recovery/Hepta_Credit_G_Fold1_Capture_Actual_Report_ZH.md)。

### 3. 四个动作变化点确实可由单个仿射门分开

固定 T={330,333,336,339}，对应第二世界局部状态11、14、17、20，C为其余593个保存状态。一次 phase-I LP 返回后，以原 F64 字解码的有理数检查全部597行；原始裕量和归一化裕量全部保留。

实际结果为 REAL_AFFINE_SEPARATOR_PROVED。最小 signed margin 精确为

178405961588229015422502521615762025055826299 /
178405961588244985132285746181186892047843328 > 0。

实际1次 LP、25次 solver iteration、103367次命名精确四则运算，0 RREF、0第二solver、0 Actor/DP/训练/神经权重候选。child wait4 CPU为3.286533秒，parent自身0.170736885秒，父流程墙钟3.643379788秒。59原件419,766 B，完整 ZIP 436,039 B，SHA639f240a8372ae6e006ef97cc4e0d40dce315df1f287a6cf9fa731d5f4ce8b3d，已立即 Library 保存。

这排除了当前 T4/C593 问题中的“单实数仿射门不可分”障碍。得到的向量仍须检查原始锚点距离、机器误差、实际权重映射与完整保护集；可分离并不自动给出小范数权重编辑。T4 来自动作变化与负价值差的交集，仍不能直接称为完整负局部优势集合。

完整原始状态图、两条 law 的原始转移概率和278个完整精确价值差已绑定到同一次原e6执行。后继因果扫描使用 a=(I−P_e6)Δ，严格复用原求值器的概率归一化和终端语义；不必重跑两套 DP。当前本版不填造尚未执行的 a、负支撑或“已修复”结果。参见[T4实际结果](../wsp_research_continuation_20261220_v58_6016/t4_gate/actual/RESULT.json)、[完整分离向量与最小裕量](../wsp_research_continuation_20261220_v58_6016/t4_gate/actual/PRIMAL_POSTERIOR.json)及[独立父进程回执](../wsp_research_continuation_20261220_v58_6016/t4_gate/actual/PROCESS_RECEIPT.json)。

### 4. 从定位到实际参数：多门构造与凸读出内层

已完成的推导给出有限不同目标输入的逐点窄带门。对已选且精确核验的投影方向，设最小目标分离间隔δ>0，取r=δ/3、κ=3m/δ。每个目标用两个 tanh 单元构造门，自身欠激活≤2exp(−2m)，其他目标和保护点的泄漏≤exp(−4m)。

固定宽度合并必须计入被释放单元原有功能：Δo=Σ_j w_j(h_k(j)−h_j)+Σ_t v_t g_t。接收单元必须位于被重写集合之外，因此本具体方案要求2q<宽度；当前q=4、宽度48满足。共享接收单元的读出平方范数交叉项、两阈值输入/偏置，以及相对原始锚点的累计距离均显式保留。

独立审阅还修正了一个重要来源条件：保存 F64 H 的精确差不是理想 tanh 差的自动上界。若有|H_j−h_j|≤d_j，则合并界须增加Σ|w_j|(d_j+d_k(j))；否则只能把它当保存激活替代问题，不能假设来源误差为零。固定外层选择且机器误差预算统一有效时，读出内层是严格凸二次目标加凸多面体约束；这不证明外层或真实 NDU 全局最优。

[完整证明](../wsp_research_continuation_20261220_v58_6016/theory/MULTIGATE_LOCAL_WEIGHT_REPAIR_ZH.md)和[独立审查](../wsp_research_continuation_20261220_v58_6016/theory/Hepta_Multigate_Independent_Static_Review_ZH.md)在本版 theory 目录。真实值非下降仍来自同一合法基线下每条 law 的全状态 forcing 非负，以及共同DAG或适当瞬态逆；NDU若另有风险、成本或非单调项，必须按实际定义验证。当前新证据主要针对状态门与Continuation Q动作选择，尚未把Belief、Call/Put或Reset统一判为已定位并修复。

### 5. HIA 真实投影完成，逆加法继续原生化

HIA 同一已保存 ELF 完成9,093次真实输入投影：8,901个非零H乘积阈值和192个偏置阈值，全部与原 all147 保存区间一致。21,212个常量分支只核对原件。9,093个完整输入/输出/workspace帧、18,189条事件和全部输入身份已保全。新增编译、reference、inverse、Actor、DP、训练及候选均0。

wait4 child CPU5.679886秒，parent2.023311926秒，合计7.703197926秒，终态前墙钟29.023457887秒。局部原生采样与完整工作范围不同，不作加速倍数结论。

实际结果已在 hepta-runtime 提交4f19363997d4cb84a7c231f85178b880f7141e78。后继 inverse-add v2 仅完成源码和独立静审，修复一个重复SSA标识，提交d6400b24ee140d5bb46323666ce808209a6e59ef；其48例新功能资格尚未作为本版实际结果。完整147族规划器仍有宿主逆加法与前后缀逻辑，不能由投影通过直接宣布全原生。参见[9093实际报告](https://github.com/TrillionniumFoundation/hepta-runtime/blob/4f19363997d4cb84a7c231f85178b880f7141e78/experiments/weight/hia_project26_real147_20261221_v1/README_ZH.md)和[inverse-add v2源码状态](https://github.com/TrillionniumFoundation/hepta-runtime/blob/d6400b24ee140d5bb46323666ce808209a6e59ef/experiments/weight/hia_inverse_add64_20261221_v2/README_ZH.md)。

### 6. Pocket4 当前实际状态

此次全量读回仍是9,988 B adapter，SHA94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0，与先前完全相同。源控制时间为纽约2026-12-21 08:51:03.102，评估时间08:51:28.244；这些设备时钟单列，不覆盖用户日历基准2026-12-20。

控制器为 HOLD_NEW_TRAINING_FORWARD_WINDOW，114 completed、2 failed、0 running、0 admitted。当前两个阻塞是 HOST_FULL_MEMORY_PSI_PRESSURE 和 TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT。MemAvailable为13,065,105,408 B，full memory PSI avg10/avg60为0.42/0.56，manual hold=false，worker_launch_authority=false。不能据内存可用量单项推翻原资源门或从观察量推定压力因果。

候选8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a仍是NO_FORWARD_TRIAL、future observations=0。71项历史REJECTED和1005 observed/3431 censored是旧评估池，非新候选的前向结果。automatic_trading=false、orders=0。本次未更改生产权重、服务、资源门或订单，也没有从source_scan_performed=false推断报价链已恢复。原字来源见[Pocket4公开观察摘要](../wsp_research_continuation_20261220_v58_6016/pocket4/PUBLIC_SUMMARY.json)。

### 7. 剩余实质工作与执行状态

| 原目标 | 本版完成 | 仍需实测或证明 |
|---|---|---|
| 直接构造与训练质量 | 三任务固定配对；全部新原件持久化 | 预处理/初始化/梯度的贡献消融，不能由三任务外推交易 |
| 权重级因果定位 | 同次P/Δ来源已绑定；精确分解和修复充分条件 | 278状态双law负advantage支撑实算 |
| 表示与共享权重修复 | T4/C593严格可分；多门完整误差与范数推导 | 预算内实际参数、机器动作和全保护集验证 |
| Hepta全局价值 | 原177世界与各端点结果保留 | e6仍有446/440负状态；新平均值不能覆盖回退 |
| HIA原生WSP | 真实9093投影通过 | inverse-add、完整约束传播及规划器接入 |
| Pocket4实际采用 | 当前状态与完整adapter重新核对 | 合格训练窗口、成熟标签和真实前向试验 |
| 云资源 | 原请求和已观察终态保留 | 旧UNKNOWN上传/执行不能凭本地结果关闭 |

新两项实验都在执行器离线前正常终态并进入Library；恢复后确认原workspace原件仍在。后继未启动科学任务保持未执行，不重跑已经完成的请求。此前Colab/Kaggle UNKNOWN对象没有被本地成功改写。没有建立每小时续研自动任务，也没有用长时间空跑代替推导。

本版保存真实进展、尚缺结果和可复核原件，不声称全部blocker闭合、生产收益提升或已完成连续20小时研究。
