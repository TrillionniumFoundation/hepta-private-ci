# HCSN / FBSDE 跨仓审阅与计算资源核查

日期：2027-01-01，America/New_York。本文件为本轮并行子审计；主仓核心逐文件审查由主审计另列。这里的数量仅表示下述实际执行的查询和读取。

## 1. 覆盖口径

本连接列出 **37 个 TrillionniumFoundation 仓库**。每仓执行一次默认分支索引的 `HCSN` 搜索，返回上限 100，并单独读取当时默认分支 commit。9 次限流响应在等待后重试，最终37个组织仓查询全部成功。随后补查4个可见ProfHepta仓，均零命中；合计41仓、340条命中、7个有命中仓库、34个零命中仓库。个人仓的固定head及查询口径见 [PERSONAL_REPOSITORY_SUPPLEMENT.json](PERSONAL_REPOSITORY_SUPPLEMENT.json)。主仓和 hepta-papers 达到 100 条上限。零命中仅表示当前索引查询未返回匹配，不证明不存在相关代码、历史分支或非字面依赖。

精确仓库列表、查询范围、每条路径及 URL 在 CROSS_REPOSITORY_DISCOVERY.json。索引不是原子快照：NDU、theta-theory、HeptaTorch 的匹配 URL commit 与随后读取的 head 不同。NDU 的两提交增量已另查；其他两个仓库这里只把编码载荷命中排除出 HCSN 模型证据，没有声称它们的全部新提交已审完。

| 仓库 | HCSN 命中 | 本轮观察的默认 head | 本轮解释 |
|---|---:|---|---|
| hepta-private-ci | 100，上限 | 8403ecd72bcc57559ac3b1a6cea24184d46dd1c1 | 核心研究、工具、Rust/HIA、实际消费者；主审计另作深读 |
| hepta-papers | 100，上限 | 43ed79bbe0299652693ba5534cb5cfc0d2bc062e | PFT、固定特征可达性、二次提升、LQ/FBSDE 已有结果 |
| NDU | 66 | aa2c161c9d0d1c2ec621ebbf26c0f25ebcb33834 | 递归信用、完整生命周期、真实写入及完整费用 |
| hepta-runtime | 7 | 837d0b1b78c1230b6953dcc6a35a738799961df7 | 有界 ridge、有限 DAG Bellman、保留/回滚与云计算路由 |
| heptavideo | 4 | 2c94329f5e31b44f312b50dc9c04e3a3338db427 | 共享 GPU 资源记录；不构成多模态 HCSN 实现 |
| theta-theory | 2 | 029364c1f2b0ae0748e299c1ee5948b0da0b7e32 | 命中为 ZIP 的 base64 子串；不作为模型研究证据 |
| HeptaTorch | 61 | 446c6adb9daab32f881a5308701bc801e3b52e71 | 本次命中均在运输/归档编码载荷，含 JSON 的 base64 字段；未解码无关载荷 |

hepta-papers/main 的完整递归树返回 `truncated=false`：**1,080 项、953 blobs**，其中 PFT feature-transport 平台 632 项。正式 PFT 使用独立的 `journal/jmlr` 分支，固定 **258550eb7ebe274ab802c8c9799e8d14df8f4b32**。该分支完整树请求失败后，实际成功读取 `papers/LLM_theory` 子树：**569 项、525 blobs**；其中 `source/` 为 **46 项、43 blobs**。这些是目录覆盖，不是把全部正文和实验逐一重做。

SEMANTIC_READ_MANIFEST.json 登记 **19 条来源记录**：17 份全文下载并核对 Git blob，2 份 runtime 源码为第 1–180 行的定点读取。源码全文保存在私有工作记录，未复制到公开仓库。NDU 较早集成审阅中的 Cell 接口是其历史固定版本，不能覆盖本轮主仓新 Phase/owner 的实现。

## 2. 正式 PFT 已经包含哪些与重构相关的结论

正式入口为 [PFT framework](https://github.com/TrillionniumFoundation/hepta-papers/blob/258550eb7ebe274ab802c8c9799e8d14df8f4b32/papers/LLM_theory/source/sections/02_framework.tex)。

参数场的训练状态包含当前参数、优化器记忆和采样上下文；prompt 不是这个完整初始状态，答案也不是参数空间上的终端价值函数。FBSDE 是在动力学、滤过和费用已指定后建立的描述。正文同时保留有限优化器的 Bellman/鞅差表示、连续近似及递归耦合族。

[分析正文](https://github.com/TrillionniumFoundation/hepta-papers/blob/258550eb7ebe274ab802c8c9799e8d14df8f4b32/papers/LLM_theory/source/sections/03_analysis.tex) 的全局耦合结论依赖明确的单调/coercivity 条件；它不是一般高维非线性 HCSN 的闭式解。标量光滑场中出现的 martingale closure 是其特定仿射噪声耦合下的结果，不能直接把所有 reset、计数噪声或部分观测过程改成 Brownian 后沿用。

[共享静态可实现性附录13](https://github.com/TrillionniumFoundation/hepta-papers/blob/258550eb7ebe274ab802c8c9799e8d14df8f4b32/papers/LLM_theory/source/appendix/13_shared_static_realizability.tex) 已给出一个正扩散、真正耦合且每组给定系数都有唯一解的 FBSDE；其不同参数场仍可产生相同起点、终点和整个后向过程。因而“给定系数可解”和“由端点辨识系数”是不同问题。该附录还给出已知完整路径下的共享 Gramian/range 条件、冻结 body 的受保护 readout 最小范数解和共同乘子分块规则。

[新增观测设计附录15](https://github.com/TrillionniumFoundation/hepta-papers/blob/258550eb7ebe274ab802c8c9799e8d14df8f4b32/papers/LLM_theory/source/appendix/15_observation_design_stability.tex) 进一步区分可辨识性与稳定性：有限维积分观测需要满列秩，误差放大依赖最小奇异值；完整积分曲线虽唯一决定连续场，其求导逆在未加光滑先验时不连续；Sobolev 预算给出条件 Hölder 稳定性。这些读数要求联合状态/价值观测与已知系数，不能用普通输入输出标签替代。

[反馈控制正文](https://github.com/TrillionniumFoundation/hepta-papers/blob/258550eb7ebe274ab802c8c9799e8d14df8f4b32/papers/LLM_theory/source/sections/05_feedback_control.tex) 已有完整有限时域二次值函数及 Riccati 递推、噪声常数项、低场维求解、隐藏状态残差和实际占用下的费用差恒等式。它明确计量导数、观测、模型刷新与实施成本。因此本轮应复用这些已存在的公式和误差口径，不应把“引入 Riccati/FBSDE”登记为第一次解决 HCSN 的共同信用。

## 3. HCSN 当前有一个表征瓶颈，而不是单纯求解器瓶颈

[原11维终端不可行论证](https://github.com/TrillionniumFoundation/hepta-papers/blob/43ed79bbe0299652693ba5534cb5cfc0d2bc062e/research_platforms/pft_feature_transport_20261230_f19daf54/theory/hcsn_terminal_lp_v1/HCSN_TERMINAL_FEASIBILITY_THEORY_ZH.md) 针对保存的 HCSN 真实特征，要求 target 正 margin 0.020001，同时保留原 637 个正确终端与 COLD 的正方向 margin。对应 639×11 不等式不可行：目标特征是五个旧正确负类特征的严格凸组合，全部11坐标由精确有理运算核验。该结果定位了同一冻结线性读出函数类的冲突。

因而只换 ridge、metric、FBSDE 名称、readout 范数预算或更多并行节点，不改变这个可达集合。需要研究新 core 状态、额外可用信息或更强的读出函数类，并继续评价原任务。

已有 [P3 二次提升](https://github.com/TrillionniumFoundation/hepta-papers/blob/43ed79bbe0299652693ba5534cb5cfc0d2bc062e/research_platforms/pft_feature_transport_20261230_f19daf54/neuron/quadratic_terminal_lp_p3_20261230/RESULT_REPORT_ZH_V2.md) 把原11维扩展为77列，固定加入全部66个二次项，保留同一639条约束；2次 LP 加精确有理核对得到可行点。该向量范数约 **619,532.8893**，0次新模型步、0个新checkpoint；事件保留 RMSE、F32写回、实际77维消费者与独立泛化仍未评价。这个结果说明改函数类可解除特定终端冲突，同时也显示“代数上可行”与“低费用、数值稳定、可部署”之间还有工作。

P1/P2 在旧11维合同中修复目标但分别新增104/96个旧正确终端错误，最终正确数580/585，父代637。应保留这些负结果，避免将终端目标单独改善写成整体能力提高。

## 4. 有解析解的 FBSDE 已有基准，应作为重构的对照

[标量 LQ/FBSDE 完整证明](https://github.com/TrillionniumFoundation/hepta-papers/blob/43ed79bbe0299652693ba5534cb5cfc0d2bc062e/research_platforms/pft_feature_transport_20261230_f19daf54/theory/scalar_lq_fbsde_v1/LQ_FBSDE_PROOF_ZH.md) 已解决已知积分器、二次运行控制费用和软终端误差的问题：反馈系数为 κ/[1+κ(T−t)]，后向终端条件是费用梯度 κ(X_T−y)。它给出完成平方验证、状态均值/方差、控制费用、噪声下硬终点惩罚极限，并保存12个固定案例的100位数值检查，最大归一化残差约9.15×10⁻⁹⁸。

这是旧结果，0模型、0训练、0新 HCSN 运行。适合作独立数值 oracle 和边界条件范例；不应再次运行同一标量算例后声称全面重构取得新能力。

## 5. NDU 与真实应用的接入状态

NDU 的索引命中来自 acf2b506…；单独观察到 aa2c161c…。两提交 compare 返回60个变更路径，旧 synthesis/integration 文本未改。新增 [actor 生命周期配对](https://github.com/TrillionniumFoundation/NDU/blob/aa2c161c9d0d1c2ec621ebbf26c0f25ebcb33834/research/ndu_rl_continuation_20270101/actor_lifecycle_pair/README_ZH.md) 已在有限模型中接实际 FP32 writer、共同边系数包络、完整历史和收缩型比较。35,955 是检查数，包含失败候选和费用；不是35,955个科学任务。它保留正负与未知净值，也显示部分大树计算更慢、界未改善。

[独立 mixture confirmation 状态](https://github.com/TrillionniumFoundation/NDU/blob/aa2c161c9d0d1c2ec621ebbf26c0f25ebcb33834/research/ndu_rl_continuation_20270101/mixture_confirmation/CURRENT_STATUS_ZH.md) 在该固定head仅完成源与注册的双阶段冻结，正式统计结果尚未发布。不能把冻结注册算已完成确认。

[HeptaTrader 当前 PFT 审阅](https://github.com/TrillionniumFoundation/heptatrader/blob/a8711309425905e30945e14aac20390e74455d89/docs/research/pft_boundary_readout_9712/AUDIT_ZH.md) 保存了完整 encoder 数值兼容和六因子/Adam事务回滚，但其未来评价仍未显示 PRICE/ACT 行为提高。可编辑层尚未证明一一对应 HCSN 的 First-Passage、Call/Put、Belief 或 NDU。固定支持/预算内的可达性障碍不能由更快优化器消除。这里没有设备访问或实时训练状态确认。

上述证据支持以统一终值、信息集和完整费用把 HCSN 与 NDU 接起来。它不支持仅由“有解析解”推出同质量更快、无梯度全系统学习、全模态语义或实际交易收益。

## 6. Runtime 可复用组件的准确范围

固定 hepta-runtime=837d0b1…：

- [Ridge资格](https://github.com/TrillionniumFoundation/hepta-runtime/blob/837d0b1b78c1230b6953dcc6a35a738799961df7/qualification/ridge-qr-20261204/README.md) 修复了小正则项在 Gram 对角被舍入吞掉的问题，必要时使用增广 QR。它改善指定问题的数值准确性，单次 debug 测量更慢；没有据此宣称分类或 NDU 提升。
- [Bellman资格](https://github.com/TrillionniumFoundation/hepta-runtime/blob/837d0b1b78c1230b6953dcc6a35a738799961df7/experiments/weight/native_bellman_20261105/QUALIFICATION.md) 在已暴露320个world上迁移有限 DAG 的风险中性加性递推，246,160节点与928,200合法Q值匹配。它不是通用NDU/FBSDE、风险敏感驱动、未知环境学习或新留出任务。
- 实际源码入口 `src/mcp/weight_bellman.rs` 是4096状态内、6动作槽、每状态至多2继续动作/每动作至多3后继的有界有向无环图；`src/mcp/weight_ridge.rs` 是2048行、64特征、8输出、显式监督目标和F32候选约束。
- 当前 h 工具目录的 weight API 仅暴露 artifact_patch、artifact_restore、linear_forward；源码存在、影子MCP资格和当前服务已启用是不同状态。

重构若要接入普通 runtime，先给出可被上述具体消费者读取的类型、状态、输入和费用合同；不能把一般随机后向过程静默塞入仅有加性 DAG 语义的接口。

## 7. 本轮云资源与实际执行

初始只读资源检查确认 Colab 有可用 CPU 账号，Kaggle 对当时连接返回未认证；已有他人或历史任务的 runtime 没有被接管。本轮实际通过 HeptaRuntime 已存在的私有输入执行路径完成科学工作，完整操作身份保存在私有记录，不将账号映射或操作端点写入研究仓。

第一项固定 dual 反馈资格已完成：同一原请求的科学 RESULT passed、2129 检查，335 候选入口中320成功/15预期拒绝；原输入/产物完整回取并核哈希，独立新科学子进程身份已确认，自有 kernel/runtime 已释放。[规范结果](../../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/RUN_ZH.md)和[脱敏回执](../../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/qualification/colab/COLAB_RECEIPT_REDACTED.json)已发布。

第二项完整物理核沿同一私有输入路径实际执行。科学结果和整包收集是不同状态；当前完整回收、异常及释放状态统一由[完整核结果目录](../../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/full_state_kernel_20270101/README_ZH.md)负责，不用本报告的旧资源预检结论覆盖执行终态。

两个新请求都不关闭旧任意先验任务的 UNKNOWN。未知副作用始终沿原 request-id 查验；没有重命名重跑来掩盖缺失原件。

## 8. 本轮整理建议

1. 以主仓 `research/hcsn/README_ZH.md` 和 blocker registry 为当前HCSN入口，链接本轮重构结论、正式PFT分支及NDU当前入口。旧文保留固定身份和原失败结果。
2. 统一三个问题的命名与证据：已知模型的FBSDE求解、给定观测下的参数辨识、共享静态权重的可实现性。它们应分别登记，而不是多个文档互相继承“已闭合”。
3. 标量LQ、PFT Riccati、旧DAG Bellman和Phase等已执行结果由原包负责；新实验仅登记新增科学调用、输入、实际源码和新独立验证。
4. 结构性11维不可行结果与77维可行但高范数结果共同保留，作为选择新表示/非线性core的依据。不得删去P1/P2失败以整理出虚假全优结论。
5. 当前没有足够证据支持跨仓删除研究包或合并所有分支。本轮在主仓合并规范导航与重复状态说明，保持冻结原件、不同消费者和分支身份；具体变更由主审计与发布回执列出。


