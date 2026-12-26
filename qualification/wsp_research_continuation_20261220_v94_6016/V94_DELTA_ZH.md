## V94：共享 Belief 权重实现、原生范数检查与 NDU 搜索收缩

本轮完成了两个新的实际环节：把固定过滤教师实现为同一组 49 个共享权重，以及在 HIA 的 VM/机器码两条路径中执行精确参数范数预检。另一个解析结果排除了既有两个策略在根部随机混合后提高最佳固定-law NDU 的可能性。新实体对照完成 tokenizer 资格；联合 Q＋状态槽的 Colab 作业实际停在运行时映像身份检查，尚无新的求解结果。

### B49：贴近动作边界的缺陷已经实际修复

主分支 `8455623b8101e9f020da609f739656f8edd58899` 的原 B49 共享头候选保持 147 个保护字和原半径，但有 10 条精确内向行违规，以及 1/1,236 个实际教师动作不符。本轮完整回收同一私有档案，绑定原 23 个活动约束，只求一条精确内移方向，再执行一次 binary64 最近偶数序列化。

最终正文 SHA256 为 `f00327feb67700f1e622edec8669a3c83f2e61447f80358788212c07e89b67bd`。存储后全部 1,977 条约束通过，最小内向余量约 \(2.32832315\times10^{-10}\)；147 个保护字不变；相对真正原父的平方范数约 0.1720068633，小于原上限约 0.3956508997。没有梯度、优化器重启、第二候选或新世界。

原生产者检查随后实际成功：完整重现 1,236 个父 Q6，再检查 1,236 个候选 Q6。全部教师动作一致，固定 Q0–Q3 逐字不变，候选相对原父改变 24 个支持动作。A 的精确线性求解 CPU/wall 为 20.652866/20.791068 秒，B 的来源＋cached-head 检查为 0.130424/0.296493 秒；这些是各程序 fsync 后的测量，不是研究总成本。[算法、原实际结果和完整范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v94_6016/b49_boundary_repair/RESULT_REPORT_ZH.md)

这补上了“固定过滤教师能否压回原 49 参数族”的实现条件。教师是先前封存的 `filtered_direct_belief49`；所有 177 个既有世界已经通过全阈值止损顺序检查，154 个世界的完整分布与父相同，23 个不同。在相同初态、own-law、合法动作、费用与终止规则下，支持动作一致通过路径归纳给出相同路径分布，因此可以继承原教师的平均损失不增及所有尾部水平的 CVaR 不增。这里没有重新生成 PMF，也没有把 23 个分布不同写成 23 个均值严格提升。[路径继承证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v94_6016/b49_boundary_repair/PATH_INHERITANCE_ZH.md)

此结论使用已曝光开发世界和原冻结 H48。新鲜 encoder、独立 law 额外支持、新行情、Belief 校准、真实推理费用及生产收益分别需要后续证据。原被拒绝候选保持其原结果，不借本次成功重标。

### 为什么解析算子正确，改了权重仍可能没有端到端收益

新增的固定表示动作区域推导把这件事写成可检查条件：在共同转移、费用和终止规则下，只要实际 argmax 在原策略正概率可达状态上不变，完整路径收益、调用及风险都不变。优化不可达状态的 margin，或只在同一动作区域里降低代理损失，不能因此改善这些路径指标。后继需要跨过可达的实际获胜边界，并核新续路径的全局 NDU。

仿射 Q147＋八槽族可用原父中心的对偶范数给出跨面必要半径；保护子空间、严格 tie 和原预算交叉项都保留。成对等分面不一定让某动作赢过其它所有动作，RN32 存储跳跃也不必恰好落在可存储的等分点。这些条件把状态表示、Reset/First-Passage、Continuation Q 与真正收益联系起来；当前 sidecar 是 WAIT/READ 的八槽补偿，不能称为 Call/Put。[完整动作区域推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v94_6016/neuron_reduced_joint_v98/AFFINE_CELLS_AND_REACHABLE_FACES_ZH.md)

### HIA：精确预算预检进入真实机器码

V12 正常 HIA 资格已实际完成 25 个案例，包含 23 个边界案例和两个保留的真实端点。asm 与 Core 两个入口各执行 VM 和 native，总计 50 VM＋50 native；96 个完整 640 字节输出及 4 个刻意 639 字节边界输出均与独立参考相符。三 loan 实际 ABI 不重叠、输入只读保护、VM 三个不同外部根均通过。

原生内核把 F64 原字表示为整数单位，完成有限性、受保护参数、原中心与修改平方范数检查；本次不依赖机器浮点乘加来判断半径。真实 wall 为 19.623607 秒，父 CPU 4.423721 秒，子进程 user/system 为 14.408073/0.078545 秒。目标 Actor、PMF、优化器及参数事务次数均为 0。[根节点独立实际结果复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v94_6016/HIA_V12_ROOT_ACTUAL_RESULT_REVIEW.json)

此前 V11 已完成同一 owner 内“原生正编辑—新鲜质量—失败自动 inverse”，本轮补上其原先仍在宿主中的精确范数核心。中心身份、输入身份、费用 owner、Actor/PMF 及最终质量判断仍由宿主绑定；两件成果尚需通过同一事务入口接合，才能报告完整连接通过。原生范数通过本身不能替代模型收益检查。

V11 的原件回收已补齐：固定版本 ZIP 的 149 个区间、502 份原始文件及全部原始 RPC 可无损核对，两个实际恢复件均与完整父 checkpoint 逐字一致。独立 after-only 审计正常 exit 0；这只补保存证据，不新增模型、原生调用或质量样本。[完整回收报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v94_6016/native_hia/fresh_quality_v11/recovery_v94/README_COMPLETE_RECOVERY_ZH.md)

### 全局 NDU：一个可以停止搜索的策略族

对固定 law，运行前以概率 \(\lambda\) 选择策略 A、其余选择 B，并执行完整条轨迹，得到 law 混合 \(P_\lambda=\lambda P_A+(1-\lambda)P_B\)。损失 CVaR 对这种概率分布混合是凹的，因此

\[
U(P_\lambda)\le\lambda U(P_A)+(1-\lambda)U(P_B)
\le\max\{U(P_A),U(P_B)\},
\]

其中 \(U=\mathbb ER-\kappa\operatorname{CVaR}_{95}(-R)-c\mathbb EC\)，\(\kappa,c\ge0\)，且没有附加硬约束。对已有 guard RN32 与 Adam 两端点，两个 law 下的最优 CVaR 阈值分别为 1.17 和 1.17625，没有交集，所以任意内部混合及 \(\kappa>0\) 都严格低于最佳纯端点。

实际保存分布诊断读取 708 个 PMF、2,008 个原子，12 个原 aggregate 对照全部通过；六个预定混合比例／law 组合的风险额外量均严格为正。CPU/wall 为 0.417331/0.471049 秒，没有 Actor、DP、梯度、候选或新世界。整个内部区间的结论来自阈值集合证明，六个数值点不是连续区间证明。[完整理论与精确保存结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v94_6016/policy_mixture/RESULT_REPORT_ZH.md)

这个结论不排除状态依赖的选择、跨 law 最坏目标、额外完成率／风险约束、非线性权重插值或同一联合场景下同时持有的 Call/Put 组合。它关闭的是一个明确的无效搜索分支。

直接编辑与 Adam 的原质量排序继续依赖 NDU 系数。guard RN32 相对 Adam 在 learned law 下为

\[
\Delta U=-0.0014615463783+0.0034108467862\kappa+0.0802756029096c.
\]

两 law 同时不劣的绑定边界为 \(c\ge0.0182066073038-0.0424892079613\kappa\)。在零额外调用成本时，需要 \(\kappa\ge0.4284995691\)。下图只展示已保存固定端点，不增加独立质量样本。

![固定端点的 NDU 排序](https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v94_6016/policy_mixture/figures/NDU_Edit_Adam_Frontier.svg)

### 新对照与运行失败的实际状态

新 32 实体的六格式 tokenizer 合同实际完成 462/462 次调用，未丢行、改问法、改别名或修改 E3/Adam 端点。完整 13 份原件已回收。此前下载失败和两次夹具均计入成本：累计 17 GET started、31,039,176 字节 body，记录准备进程 CPU 合计 11.991963 秒。实际成功 admission 已绑定到三臂质量 worker；本节冻结时 GPU 质量尚未执行，不能报新泛化通过。[实际资格与累计成本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v94_6016/new32_tokenizer_r2r1/RESULT_REPORT_ZH.md)

Q147＋八槽的约简问题已正常提交 Colab，但实际停在映像 inode/device 检查，尚未进入 `worker.run`；LP、Actor、候选和训练次数都是 0。32 件工件＋2 日志完整收集并释放。它不改变 V97 的精确行约简，也不能判断原问题可行或不可行。原拒绝只保存联合谓词，当前新增诊断保留原检查并记录真实映像行，尚无因果归因或科学重跑。[Colab 实际失败与完整回收](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v94_6016/neuron_reduced_joint_v98/COLAB_RESULT_REPORT_ZH.md)

### Pocket4 与最新主分支的接合

本轮读取固定 main 8455623 相对 f916 的全部 154 件新增路径，并逐字核对 13 份重点源码／原报告。新保存的 Pocket4 观察仍是 114 completed、2 failed、0 running／admitted，采集 FAILURE 249、QUOTE 0；adapter 仍为 9,988 B、SHA94a8a227…80ee0。它是另一个 producer 的保存观察，与 V93 根独立现场分开，未新全文哈希 643.8 MB 基座。[主分支接合与出处](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v94_6016/latest_main_845/INTEGRATION_FINDINGS_ZH.md)

Pocket4 真实任务仍为 ACT/ESCALATE，不能把该双分类头等同于 Neuron 的 Call/Put。已完成的 0.5%末层半径不可翻转证明、完整父子 144 次前向及 20/40 ACT 结果继续成立。B49 成功没有修改 Pocket4 的生产模型，行情链路和端到端模型质量问题仍保留。

文献方面已重新打开 ASPIRE 官方版本记录，仍是 2026-12-18 的 v1；作者文章、REA 方法与主分支审阅分别标记来源，未把论文局部固定特征补偿当作全局 NDU 最优或纯无梯度总训练。来源自报 2026-12-21/22 的记录保留为 producer metadata，不倒填客户端 2026-12-20 的“最新已发表”时间线。

### 当前 blocker 的具体变化

| 问题 | 本轮状态 | 剩余实质工作 |
|---|---|---|
| 固定过滤 B49 是否可由原 49 参数同时实现 | 已在原 H48/producer 的 1,236 支持状态闭合 | 完整 encoder、另一 law、新世界与部署 profile |
| HIA 原生精确范数预检 | VM/native 实际资格通过 | 接入同一 owner 的候选事务；B49 profile 复用 |
| 既有两个端点的根随机混合是否增 NDU | 固定 law、无额外硬约束时由证明排除 | 状态依赖策略与真正联合组合保留 |
| 新 32 实体输入合同 | 462/462 已完成 | 固定 parent/E3/Adam 三臂 GPU 质量 |
| 联合 Q147＋八槽求解 | 原科学入口未进入 | 定位真实环境拒绝，保持原数学和预算后执行 |
| Pocket4 状态表示与实际任务 | 末层不足的必要界已有；模型与采集未改善 | 上游可实现表示修复、可用行情与全成本质量 |
| 端到端原生 WSP 系统 | 编辑、逆编辑、实际质量、原生范数分别有证据 | 统一事务连接、生产故障原子性、泛化及 NDU 成本 |

本次增量按实际完成的证明、实验与失败交付；它不把累计 CPU 说成持续研究时长，也不把准备就绪写成所有问题已经解决。
