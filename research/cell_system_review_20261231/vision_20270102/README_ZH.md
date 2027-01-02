# Hepta Cell 系统审计、研究判断与 HIA 路线

日期：2027-01-02。固定审计提交：`19ad85d782f3e5dcbf0ba391ef1d6a324ff1caa0`；根树：`6fa365ad529bb96df4069c032a6810180d16c5b2`。

## 1. 三个核心判断

**Hepta 已有建设 Cell 系统的工程基础，真正的自主 RSI 和对现存 Agent 的全面优越仍需要端到端证据。** 已有类型化状态、可替换内核、共享编码、持久 owner/journal、受限编辑、独立选择和下一代采用机制。关键距离是让真实结果产生正确信用，改变实际参数或结构，经完整费用核算后，由下一不同任务使用，并让改进器自身跨代提高效率。

**干细胞采用共同协议加可替换内核。** HCSN 的可学习事件/连续状态、Phase/Pair/Gaussian 的概率充分状态、Program 与事实的离散状态按任务组合，共享版本、端口、时钟、编辑范围、成本和谱系语义。一个小维度动力学核不会自动承载语言、视觉、联合不确定性和程序进度的全部信息。

**先保留七个功能族，再按收益分化；框架采用增量重构。** 现有7 family、11 role、17个合法绑定足以组织当前研发。新增子类型由充分状态、时标、负迁移或同预算净收益驱动。保留 typed checkpoint、owner、journal、冷恢复和版本交接，补异构信用、共同预算、真实 outcome、状态迁移及 NextUse。

这延续唯一的[全局开发规划](../../../docs/DEVELOPMENT.md)：40模块职责、DecisionCell/Circuit/Organ、快运行与慢学习、共享底座及独立状态均已有设计。Laya 是早期可替换候选，不是永久依赖。本报告是研究审查与实现结果，不另立全局计划。HIA 数值实现、宿主生命周期和认知学习能力分别验收。

## 2. 完整目录覆盖与深入审查范围

| 项目 | 结果 |
| --- | ---: |
| 固定主树条目 | 68,073 |
| 文件/blob | 58,436 |
| 按路径核验的目录树身份，含根 | 9,638 |
| 不同目录树SHA，含根 | 7,898 |
| 缺失/截断子树及身份错误 | 0 |
| 分页观察的不同分支名 | 6,112 |
| 名称含HIA的分支 | 349 |

[TREE_AUDIT.json](TREE_AUDIT.json)、[TREE_INDEX.jsonl.gz](TREE_INDEX.jsonl.gz)、[BRANCH_INDEX.jsonl.gz](BRANCH_INDEX.jsonl.gz)保存全部元数据。`python3 verify_inventory.py`重建全部目录树身份。分支分页非原子，没有展开6112个分支的全部历史。目录覆盖不等于逐文件语义证明或重跑所有实验。

[源码读集](SOURCE_READ_MANIFEST.json)列出固定源身份；[细胞读集](CELL_SOURCE_MANIFEST.json)单列31项、410,862字节，分为21项初始读集、6项当前核/族补读和4项既有统计研究。深入判断集中在Cell、HCSN、NDU、运行时和学习链。

主树逻辑文件约1.519GB：research34,118文件/906.8MB，codex-rs12,287/128.9MB，hia3,905/108.5MB，tools5,554/325.8MB。非空同blob重复组3511个，逻辑额外字节158,614,159；冻结参考和独立研究可能依赖这些身份，不能直接当作可回收空间或删除依据。

[发布前增量](PUBLICATION_DELTA_ZH.md)另读02947112的当前状态：source-pair R1已通过、19源组合启动、prior reference失败及R2修订分别保留；这不改变固定审计基线。

## 3. 七类细胞的真实开发进展

完整逐源证据见[CELL_SOURCE_AUDIT_ZH.md](CELL_SOURCE_AUDIT_ZH.md)。下表既有成绩来自固定仓库记录，本轮未重跑这些历史任务。

| 功能族 | 已有实现 | 下一项实际验收 |
| --- | --- | --- |
| PERC 感知 | 一次shared encoder、不可变共享特征、类型化投影 | 缺失模态、跨域、漂移；共享底座加专用head对匹配预算独立编码 |
| MEM 记忆 | HMCELL3整数readout、冷加载、事实引用与恢复 | 情节干扰、冲突修正、撤销、replay和长期保持；零预测字段不能充当预测能力 |
| PRED 预测 | TemporalV2、Phase/Pair joint、Gaussian完整模型及joint、因果forecast | 编辑后同历史迁移、超过历史上限的有界表示、新轨迹校准和控制收益 |
| CTRL 控制 | Value/Decision/Planner/Router；native route、弃权和选中child执行 | 同根目标、同信息、完整费用下的选择性计算和多步规划 |
| ACT 行动 | prepare/infer/decide/commit、原截止、持久回执、异步worker、含费数值核 | 原预测→保持→动作→FinalUse→独立效果；丢确认与精确重试 |
| VERIFY 验证 | 角色/metric合同、结构检查、独立选择和结果读取 | 冻结评价、新任务与保持集、连续监测和真实效果观察 |
| LEARN 学习 | 三因子、分组调制、真实时钟credit、mask、候选、长期owner、七阶段iteration | kernel-specific credit改变参数字节、下一任务消费及改进器跨代效率 |

Control有四个主角色，其他六族各一个；Communication可附于七族，合计11角色、17绑定。功能族、kernel版本和训练模型是不同层次。Mixed有Sparse、Temporal、TemporalV2、Program、PhaseBelief、PhasePairProgram六标签；Gaussian已有独立异步CellGaussianKernelV1 owner，同步step拒绝不代表缺少实现。Gaussian checkpoint19,512B包含2178 posterior words及1712B模型；PhasePairProgram保留16项joint和程序状态。

应复用的成果包括Current120固定B1/B2/B3及192+2模块、Gaussian owner193+2、46次forecast native、10,009次概率保持、4,095次含费保持、ACT R3的8,633次调用、F2真实研究采用/冷读/撤回、hazard-prior402次与D5选择器138次native。这些有限资格尚未组成自然任务多代净改进证据。

失败也决定研发选择：固定语音rank-8验证失败，四个OOF方向上界均负；增加同域候选不能解除表示/可达编辑面限制。因果belief新面板153/192→156/192，但包含96镜像对；同信息事后Bayes172/192有不同保持约束，必须匹配合同后保留为强基线。全历史点态保护在d≥130378可冻结全部动作，持续学习需要明确的变化预算。

## 4. 干细胞、充分状态与分化收益

共同Cell协议至少为：`kernel + parameter bundle + typed state + ports + editable mask + eligibility definition + cost model + owner/lineage`。逻辑Cell无需独占进程、数据库、encoder或完整大模型；共享底座和worker，隔离运行状态、读出、可编辑增量、缓存与信用。

保留高维可学习主干、解析概率回路、事实/程序回路三种互补计算面。HCSNStem是有价值的学习基元，但几个状态不自动替代语义表示；Foundation能力仍要由相应输入信息、容量和学习机制建立。HCSN精确scan要求同层速率由输入决定；若重新依赖同层前一状态，原结合律不能直接使用。模型duration不等于物理秒，不得改写截止与等待。

相关预测需joint belief，历史耦合成本需计数/资源状态，程序目标需事件状态。仅在条件独立或充分性成立时可精确拆分；低秩、矩闭合或截断误差须传到价值与动作。

两情境概率p、1−p，互补优势a、b，误路由ε0、ε1，额外路由成本d，一次性成本增量F1−F0，事前声明使用期限H，则对最佳固定算子的精确收益是

\[
\Delta=\min\{pa,(1-p)b\}-p\varepsilon_0a-(1-p)\varepsilon_1b-d-\frac{F_1-F_0}{H}.
\]

[文献与机制报告](NEUROSCIENCE_AND_SPECIALIZATION_ZH.md)给出证明和范围。本次864个预设收益表设置的精确有理计算：58优于最佳固定、2持平、804较差；303优于弱基线却劣于最佳固定。同信息、映射、成本的条件路由单体864项全持平。这是解析机制实验，不是训练过的Agent成绩。[结果](specialization_exact/results.json)

![分化净收益](specialization_exact/specialization_phase.svg)

因此可在七族内部发展快适应head、慢巩固记忆、多时标预测、费用敏感router和向量credit。继续增加类型前，要匹配容量、活跃计算、通信、迁移及生命周期预算；专家数量本身不是效能指标。

## 5. 最新研究的具体工程含义

1. **向量化树突教学信号。** Nature2026支持细胞特异、带符号教学信号与输入处理分离。将真实延迟outcome送到正确参数组，以组间置乱、符号翻转、等范数标量作对照。[原文](https://www.nature.com/articles/s41586-026-10190-7)
2. **事件触发快速可塑性。** 2026-12-23 Nature研究小鼠视觉皮层L5平台电位相关学习；测试eligibility窗口与触发门，验收未来任务和旧能力。[原文](https://www.nature.com/articles/s41586-026-11327-4)
3. **快写入、慢巩固。** 星形胶质细胞研究提示跨日状态及重复经历的作用；与同字节、写入和计算量EMA/普通replay比较。[原文](https://www.nature.com/articles/s41586-025-09619-2)
4. **保持长期可塑性。** 可塑性丧失不等于遗忘；选择性再生同时测新任务学习速度、旧能力、替换和重新学习成本。[原文](https://www.nature.com/articles/s41586-024-07711-7)
5. **分层更新。** NeurIPS2025 Nested Learning提示分别处理状态、记忆、参数和学习规则的更新频率，沿已有owner独立版本化。[原文](https://proceedings.neurips.cc/paper_files/paper/2025/hash/4309616aaed8e848009bc4a7ef73b493-Abstract-Conference.html)
6. **强比较对象。** DreamerV3提供世界模型控制基线；DGM已有ICLR2026正式版本，冻结foundation model并搜索代码修改。需比较任务能力、代码/结构搜索及学习规则自身改进，不能只比较固定提示角色。[Dreamer](https://www.nature.com/articles/s41586-025-08744-2)、[DGM](https://openreview.net/forum?id=pUpzQZTvGY)

这些是可检验机制假说，生物发现不能直接授予Hepta相应能力。完整来源和设计见文献报告。

## 6. 框架改造与集成边界

| 层 | 保留 | 增加/验收 |
| --- | --- | --- |
| 数值 | HIA Core、范围/舍入、已有native核 | 独立参考、真实机器码、每核可用证明范围 |
| Cell运行 | typed checkpoint、原时钟、owner/journal、未知结果恢复 | 参数型信用、有界历史/迁移；区分generation、cursor、revision |
| 器官 | Circuit/Organ图、typed ports、冻结定义 | 并行frontier、join/反馈、迟到消息、在途状态、共同预算 |
| 学习采用 | 候选、独立选择、七阶段iteration、NextUse | 真实结果→参数内容变化→采用→下一任务→多代净收益 |

CellPopulation的1024分区是有界合同；OrganHost现有产品接线仍以有限只读handler为主。图字段不是实际调度或任意效果器官热替换的证明。已有migration设计覆盖recurrent、eligibility、optimizer、cache、inflight，应落实到具体kernel和owner。

预算关系：已花费+已保留+尚可分配=原总预算。分裂不复制预算；超时不释放仍运行或效果未知的占用；恢复不能漏计/重计。NDU主体沿System/Domain/Agent/Episode层次，Cell不是新的自主效用主体，局部奖励相加一般不等于全局NDU。

```mermaid
flowchart TD
    A[真实任务与预算] --> B[感知与记忆]
    B --> C[联合预测与控制]
    C --> D[动作 owner]
    D --> E[独立效果观察]
    E --> F[信用与参数候选]
    F --> G[新任务及保持评价]
    G --> H[独立选择与迁移]
    H --> I[下一任务使用]
    I --> B
    G --> J[保留旧版本与失败记录]
```

## 7. 本轮实际开发：连续监测R1

[RSI R1](../rsi_acceptance_anytime_r1/README_ZH.md)直接检验成对效用。冻结比较、X_i∈[−1,1]、d∈[−1,1]及E[X_i|F_{i−1}]≤d下，k=0,1,2,3的乘积资本平均M满足Pr{任意时刻M≥D}≤1/D。保守量化、截顶、跨轮预算与原位置恢复保留错误率界。

冻结参考由HeptaRuntime远端Linux CPU实际运行：16,382二值前缀、3,600坐标、54边界、60恢复前缀、6区间示例、15拒绝。公平二值原假设、最多256次查看的精确越界概率约2.66748%；错误反复用单次5%exact-binomial约25.99561%，这是误用示例，不是旧fixed-n接口合法运行。[原结果](../rsi_acceptance_anytime_r1/REFERENCE_RESULT.json)

两段HIA共1024个不同夹具、2048次实际原生调用、零不匹配。两侧是同ELF重复执行，不能当两独立实现。两核encoding check通过，仅crossing取得指定Safe Core模型下的独立Core→最终ELF精化；capital step尚无该证明。[原生范围](../rsi_acceptance_anytime_r1/native/README_ZH.md)

[独立复核](../rsi_acceptance_anytime_r1/REVIEW_ZH.md)发现Q16功效固定点：d=0、每块X=1/65536时，四资本从初值永不增长。错误率界仍成立，未越界不证明没有正效应。后继余数版本必须独立状态单位、证明和执行，不能覆盖R1。crossing只用返回值==1判定越界，非法哨兵不按非零放行。

计算优先检查Kaggle但readiness401；Colab在派发科学前因COLAB_RUNTIME_NOT_TASK_OWNED拒绝，科学提交0，未占用/释放他人runtime。参考实际来自远端CPU。[执行摘要](../rsi_acceptance_anytime_r1/REFERENCE_EXECUTION_SUMMARY.json)

上述算术验证的Agent episode、模型修改、生产采用均为0；评价数值部件不替代整个学习链。

## 7A. 根据独立审查继续改进：余数R2

[余数版本](../rsi_acceptance_anytime_carry_r2/README_ZH.md)保留R1原假设与投注，只改变四个u64状态的缩放。令a_k=2^(17+k)，S_k=a_k c_k+r_k，用商/余数分解计算floor(S_k·n_k/a_k)，避免形成溢出的长乘积；错误率下界保留，同序列R2不丢失R1已有越界。

在d=0、每块score_q16=1、D=2的固定见证中，R1永久停滞，R2于第166,631步首次越界；之前/之后对齐和549754745113/549757366316，阈值549755813888。D=2仅作机制见证，不是部署预算建议。参考在HeptaRuntime远端CPU一次实际完成，原输出3561B，与本机结果一致；原生没有执行整个166,631步轨迹。

R2两段HIA完成896不同夹具、1792实际原生调用，零不匹配；crossing有指定模型下独立精化，step仍无该证明。独立审查核对896个预期值和全部实际返回。[原生结果](../rsi_acceptance_anytime_carry_r2/native/README_ZH.md)、[独立复核](../rsi_acceptance_anytime_carry_r2/REVIEW_ZH.md)

修复有严格边界：256次负收益后的状态(0,0,0,4582)仍会在小正收益下停滞；低于输入网格的效应仍可能被抹掉。R1/R2状态单位不同，不能重解释旧整数或重置确认历史。真实模型收益、采用和RSI不由该数值改进推出。

## 8. 下一阶段具体实施与通过条件

| 优先级 | 工作 | 通过条件 |
| --- | --- | --- |
| P0 | 接续Gaussian prior/ACT唯一主线 | 非平凡prior质量变化、完整joint、原typed caller/owner冷恢复和拒绝 |
| P0 | outcome→kernel-specific credit→参数 | 原行动状态、正确参数维度、内容改变；错位/置乱反馈对照 |
| P0 | 监测接入原比较/预算owner | 冻结候选/参考/任务块/费用/轮次/K；同一结果占原位置；临时状态全部合法才原子写入 |
| P0 | NextUse | 新run冷读新字节、产生行为和独立效果；回退不重复外部作用 |
| P1 | 七族机制实验 | 感知漂移、记忆干扰、非均匀时钟、费用路由、延迟反馈、评价故障、向量信用，匹配强基线与保持集 |
| P1 | 共同预算与组织调度 | 并发/等待/失败/恢复/通信/编辑/迁移/评价统一计费，模型时间与截止分开 |
| P1 | 分化/合并/再生 | 同容量同成本净收益，保留事实与在途状态；低使用率不足以删除 |
| P2 | 改进器跨代效率 | 旧/新起始模型×旧/新改进器四格比较，独立未来任务，所有失败候选成本计入 |

只比较新旧模型不能区分“更会完成任务”与“更会产生后续改进”。有限任务族的净收益和元改进支持对应范围的RSI；无限加速或全面胜过全部Agent不能由模块数量、论文类比或长时运行推出。

## 9. 恢复记录和完成边界

执行器重建清空临时目录。索引、图表、参考代码、原远端结果和原生文件按原摘要恢复，原生数值来自保留的实际观测；固定源码重新取回核Git身份。部分说明和清单重新整理并标记恢复，不把新文稿字节称为旧原件；恢复不计新增独立科学重复。

本轮完成目录清点、细胞源码审计、分化收益机制研究及连续监测证明/参考/原生资格。通用能力、生产纵向闭环、跨任务全成本优势、多代改进器收益仍待验收。没有声称连续运行40小时或所有原目标blocker已闭合。
