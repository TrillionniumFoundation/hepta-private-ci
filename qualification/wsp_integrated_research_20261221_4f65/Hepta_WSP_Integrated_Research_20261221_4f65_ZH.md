# Hepta Weight-Space Programming：真实检查点与原生执行研究

日期：2026-12-21；用户时区 America/New_York。本文区分设备观察、历史结果、此次新增执行和仍需完成的工作。各项结论只依赖已绑定的真实模型、数据及数值语义。

当前接续状态：实际 checkpoint 审计、原 B49 Adam 对照、PRICE 联合界、Q147 占用与目标一致性、HIA 原生规划及合成失败恢复均已有终态。pocket4 的输入阻塞进一步定位到02:25 EST的执行服务恢复校验、工具网关超时和缺失 socket 链。一次共享Q147求解的负结果已推进为原实数合同的严格排除证明，并通过独立整数重建；正在检查允许额外安全回退的新动作集合。真正同目标B49对照已冻结可执行包，独立数学审查通过，执行控制链作最后修订。运行时七文件修复的两种配置共72项针对性测试、新二进制MCP完整回读均通过；新完整Rust矩阵已启动，旧失败与取消原件均保留。

## 1. 主要判断

Hepta 适合发展“代理提出可检验机制假设、解析程序生成受约束参数、HIA 执行、完整回读、全局价值决定是否保留”的 WSP 系统。最新公开研究已经提供新组合能力安装和程序跨检查点复用的正面证据；本次实际检查则发现了四个具体问题：

- pocket4 多次观察只见训练守护进程，未发现实际训练 worker；01:53:47 EST内存资源准入已恢复，02:25 EST查明上游执行恢复校验失败、行情工具 socket 缺失，24/24输入 readiness 仍失败。
- B49 固定 Adam1000 降低了平均 CE，但存储修复后只保留 1,481/2,288 个正确动作，修复 3 个、回退 789 个。
- PRICE 两层编辑受真实位置和预算限制；新条件必要界仍排除全部 31 个原错误行。
- Q147的平均值改善掩盖了两个law合计227个不安全动作切换，以及原根不可达状态中的损失；已严格证明，在冻结表示、B49及原保护/预算内，恰好回退227点且保留其余e6动作的完整目标表无共享参数解。

运行时已新增并真实执行完整 subject 的 MCP 回读；新增纯 HIA 最近 F32 盒投影也已编译成机器码，39 次实际调用及独立逐字审查通过。Q147 完整输入组的一致性预检通过。局部算子正确、参数几何可行和闭环 NDU 改善是不同验收项。

![实际 B49 行为与 PRICE 联合必要界](Hepta_WSP_Key_Findings_20261221_4f65.svg)

## 2. pocket4 实际模型与训练状态

纽约时间 2026-12-21 00:18–00:28 的只读观察表明，trainer/evaluator 属于 `historical_training.resident_resource_guard`，未见实际训练 worker。source readiness 为 `STALE_HOLD_HEARTBEAT`，24/24 probes 为 `INPUT_UNAVAILABLE`，涉及历史跨度、报价新鲜度和端点/路径覆盖。资源准入为 `admit_new_worker=false`，原因 `HOST_FULL_MEMORY_PSI_PRESSURE`。

观察到 116 个候选目录，最新完成候选来自 2026-11-04，仍为 `REQUIRES_INDEPENDENT_FUTURE_EVALUATION`。其历史 64 个 PRICE 更新和 80 个 ACT-only 更新不算本次新训练，也没有独立确认它已成为 live incumbent。这些是该窗口的状态，不能扩展成所有过去时段的训练历史。

**收尾刷新：01:53:47 EST（06:53:47 UTC）**，trainer 的新 admission 已为 `admit_new_worker=true`、`reasons=[]`，full PSI avg60=0.0，可用内存约9.06 GiB。此刻内存门已恢复；仍只匹配到相同 trainer/evaluator/readiness 守护进程，三项服务 active/running，未匹配到实际训练 worker。最新 readiness 仍为24/24 `INPUT_UNAVAILABLE`，三个输入原因和 `latest_source_quote_ms=1793768352990` 保持；候选目录数仍116，所比较的目录名称和mtime未变。刷新没有重读权重或重新计算643 MB基座哈希。evaluator 的 admission 文件时间仍是旧值，不用于代表即时资源状态。

### 02:25 EST 的数据供给根因

采集和健康服务显示 active，仍持续产生新 segment；但有效报价时间停在11月3–4日。02:22的当前段只有50条 `SOCKET_CONNECT_FAILED`，相邻两个已结束的30分钟段各362条同类失败、零QUOTE。readiness的近期报价列表为空，24个probe均为 `INPUT_UNAVAILABLE`，不是有效行情进入后被逐行格式检查排除。

02:25:08 EST的只读核对发现 `$XDG_RUNTIME_DIR/heptatrader/tools.sock` 缺失，feed与collector的运行目录均为 `/run/user/1000`。`execution.service` 在重启恢复检查处以6/NOTCONFIGURED退出，日志反复出现 `IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID`；随后 gateway 报 `TOOL_GATEWAY_EXECUTION_EVENT_READINESS_TIMEOUT:connect failed` 并以7重启。短暂 active 是重启过程中的状态，不能作为端点健康证据。

已经确认的链路为：执行恢复校验失败 → gateway 等待超时 → socket 缺失 → FAILURE-only采集 → 训练输入不可用。具体哪条财务事件触发校验，以及部署二进制与干净源码的完整绑定仍待确认；诊断完成不等于服务恢复。本轮没有新行情请求、socket调用、服务修改或训练启动。[供给链原件与逐项来源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/04aa98801fa9d1977ff93042b608167d9a7ea111/qualification/wsp_laya_bound_20261221_4f65/supply_chain_0225_EST/Pocket4_Data_Supply_Root_Cause_20261221_0225_EST_ZH.md)。

| 对象 | 真实结构与大小 | SHA256 |
|---|---|---|
| Laya 基座 | 170 张量；321,908,998 个存储元素，含 3 个 temperature buffer；643,835,514 字节 | `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204` |
| parent adapter | 4 个 F32 张量、2,313 参数字；9,572 字节 | `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73` |
| 最新完成 candidate adapter | 6 个 F32 张量、2,379 参数字；9,988 字节 | `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` |

基座属于固定 revision 的 `convaiinnovations/laya-multilingual`，encoder 为 mmBERT/ModernBERT，隐藏维 768、22 个 encoder 层，后接两个 Transformer head 层。六个 adapter 张量是 `scorer.1`、`scorer.3`、`act_head.2` 三对 A/B，不能映射成六个显式 Hepta Neuron 模块。

PRICE 路径为 encoder/head → marker gather → LayerNorm → scorer.1 → GELU → scorer.3 → mask。ACT 使用 `h[:,0]` 与 PRICE 置信度统计，输出 ACT/ESCALATE。`detach()` 阻断梯度，但保留 PRICE 数值对 ACT 的依赖。ACT/ESCALATE 不能直接解释为 BUY/SELL 或 Call/Put。

完整映射与证据见[pocket4 诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/56b25b746cbca6b51c487d4213891f31bfe9af86/qualification/wsp_laya_bound_20261221_4f65/Pocket4_Actual_Weights_Diagnosis_20261221_ZH.md)。643 MB 基座完成身份核验；私包包含本次需要的真实权重和激活，没有声称复制了整个基座。

## 3. 最新文献与已完成的公开方法复现

下表外部数字为作者报告。本仓的真实重放另列，不能与文献结论混为本次实证。

| 研究 | 对本任务的证据和启示 |
|---|---|
| [Sparks of WSP](https://rikiyat.github.io/blog/weight-space-programming/) 与[原始日志](https://github.com/RikiyaT/lm_understand-logs/blob/main/exp8_math/README.md) | Qwen 数学提升主要消除循环。50 次请求可以携带大批样本，编辑器推理和全部前向成本必须计入。 |
| [WeightCode v2](https://arxiv.org/html/2611.25476v2) | SCAN 新组合 0%→99.8%，新 pickup 动作 0%→98.4%；跨检查点重新计算编辑的程序优于固定 patch 搬运。 |
| [WSP vs GRPO](https://arxiv.org/html/2612.25872v1) | 五模型、四任务中，已能解析输出的 20 种设置，显著内容改善为 WSP 1 种、GRPO 12 种；结论限定于该 LLM 实验，同评估不等于同预算。 |
| [AstraForge v2](https://arxiv.org/html/2612.21586v2) | 规则构造与逐轮诊断有多任务控制收益；全任务平均分准入仍允许单任务退化，诊断 episode 也不包含全部选择成本。 |
| [WSP Standard Library](https://arxiv.org/html/2612.22773v1) 与 [iWSP](https://arxiv.org/html/2611.18114v1) | 可复用代数与透明程序适合 HIA；无 BP 不等于无拟合、无反馈搜索或无评价成本。 |
| [Vision repair v2](https://arxiv.org/html/2611.28781v2) 与 [Edits Without Abilities](https://arxiv.org/abs/2611.39858) | 输入变差可能被误判成模型缺陷；局部输出修复不自动补出缺失能力。需完好模型负对照和真实闭环输出。 |

[REA](https://github.com/morluto/rea) 是 Reverse Engineer Anything 调查框架，可借鉴检查、证据、假设、操作、验证流程，没有将其误称为现成的神经权重优化器。完整 19 项来源、版本和成本见[一手文献报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3f1c46d8bdb0e2fee59143994ad148b1f6065c53/qualification/wsp_primary_source_audit_20261221_4f65/Hepta_WSP_Primary_Source_Audit_20261221_ZH.md)。

### WeightCode 九臂真实复现的去重

本仓 12 月 18 日已完成官方固定程序重放。此次核对作者最新 HEAD、程序、child 和测试集身份，均与旧执行一致，故没有重跑。803,975 参数的模型只改 257 个标量；新组合从 0/2,568 提高到 2,563/2,568，旧命令保持 996/1,000。

| 固定臂 | 新命令正确 | 旧命令正确 |
|---|---:|---:|
| 原模型 | 0/2,568 | 996/1,000 |
| 完整公开程序 | 2,563/2,568 | 996/1,000 |
| 只改 embedding | 0/2,568 | 996/1,000 |
| 只改 head 权重与 bias | 683/2,568 | 996/1,000 |
| embedding 与 head 权重、去 bias | 0/2,568 | 996/1,000 |
| 反向完整编辑 | 0/2,568 | 996/1,000 |
| 随机 seed0 | 0/2,568 | 996/1,000 |
| 随机 seed1 | 9/2,568 | 996/1,000 |
| 随机 seed2 | 634/2,568 | 971/1,000 |

随机臂保持同位置、同范数。seed2 的目标改善同时损坏 25 个旧例，说明旧能力门不可省略。九臂共 72 次 forward、32,112 序列、265.803 秒；公开程序编辑另约 220.613 秒，均不包含最初编辑器搜索和基座训练。历史编辑器为 Claude Opus 5.5，因此这是固定程序独立重放，不是本次 GPT 重新发现编辑，也没有新增充分训练比较。[全部冻结结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/521b5886a30f86fbc4421a8a25f7c7c1c526a285/qualification/wsp_weightcode_scan_20261218_6016)。

## 4. B49：真实 Adam 对照、存储修复与退化定位

本次固定 2,271 个训练状态、49 个 Belief 参数，使用手写解析 CE 梯度完成 Adam1000 和 1,001 次损失计算；CE 从 1.202651324 降至 1.119541633。它不是新增的 PyTorch autograd 实验。连续参数满足 η=1/2，但普通 RN32 存储后最大位移为 `16777217/33554432 = 1/2 + 2^-25`。原候选在实际 head 调用前被拒绝，失败完整保留。

确定性存储修复采用

\[
L_i=\operatorname{ceil}_{F32}(p_i-\eta),\quad
U_i=\operatorname{floor}_{F32}(p_i+\eta),\quad
q_i=\operatorname{clip}(\operatorname{RN32}(\theta_i),L_i,U_i).
\]

父点保证可行格点非空，q 是盒内最近可存储值。符号零、次正规数、指数边界和 ties-to-even 均有明确位语义。此结论不包含盒与球交集的最近性。完整 196 维、相对独立参考 R 的 R4 门另行精确检查。

第二候选只修正 7 个存储字，无新训练、损失或搜索。其最大位移精确为 1/2；完整平方距离为 `3058636715047836780533/295147905179352825856 < 16`。独立复核完成 526 个解码/roundtrip、2,625 个 RN32 比较和 2,630 个局部格点投影查询。

| 对象 | 2,288 状态正确数 | 修复 / 回退 | 判定 |
|---|---:|---:|---|
| BP4 基线 | 2,267 | — | 保留 |
| 历史 SAME50 直接编辑 | 2,186 | 5 / 86 | 原保护失败；本次未重跑 |
| Adam1000 普通存储 | 未调用实际 head | — | RN32 盒越界拒绝 |
| 同一 θ64 的确定性存储修复 | 1,481 | 3 / 789 | 几何通过，791 个保护状态失败，拒绝晋级 |

本次合计 1,000 次更新、2 个候选、4,576 次实际 head；worker CPU 6.040753 秒、worker wall 6.207389 秒。child 总 CPU 6.342800 秒已经包含 worker，不重复相加。历史直接编辑针对 50 个状态，Adam 优化 2,271 状态 CE，不能称同目标、同数据的充分训练消融。2,288 状态全部已曝光，没有新 OOS/NDU 结论。[完整协议与成本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3f1c46d8bdb0e2fee59143994ad148b1f6065c53/qualification/wsp_b49_adam_f32box_actual_20261221_4f65/README_ZH.md)。

这个小型 B49 head 的 1,000 步训练本身约 3.03 秒 wall。因此当前没有测出“免 BP 就比训练更便宜”的普遍结论，Agent 的诊断与发现成本也不能省略。这里更直接的计算价值是提前识别不可行参数域、错误目标和持久化问题，并复用经过验证的参数程序。

789 个回退中，763 个是正确 continuation 动作 1/2/3 被终端 4/5 替代，26 个是两个终端方向互换；终端选择从 911 增至 1,687。固定 Q0..3、令 s=2p−1 时，终端分数为 −s 和 s，CE 分母含 `C+2cosh(s)`。共享 B49 的平均损失下降不会自动保住微小动作 margin。这是已保存输出和解析式支持的耦合通路，不是唯一坏神经元定位。

### 原共享 B49 障碍及真正同目标比较

历史 Protected2271 已确认单状态允许区间均非空、2,271 个 H 原字均不同，随后仍得到共享 B49 的精确排除结果：固定 Q/H、原目标与 η=1/2 时，理想模型及指定 native 实现无法同时满足全部要求，甚至不需要加入 R4。该结论不自动覆盖全部 NumPy 执行域。[原共享排除与范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/521b5886a30f86fbc4421a8a25f7c7c1c526a285/qualification/wsp_current_checkpoint_study_20261218_6016/Hepta_B49_Eta_Box_Exclusion_Without_Radius_20261220_ZH.md)。

为补齐比较公平性，正在准备两臂使用同一 H、同一原保存区间、同一 B49 盒与球、同一目标的实验：

\[
J(b)=\frac1{2\cdot2271}\sum_i
\bigl([\ell_i-h_i^Tb]_+^2+[h_i^Tb-u_i]_+^2\bigr).
\]

一臂为固定一次 Clarabel QP+SOC，另一臂为固定1,000步真实 CPU F64 Torch backward/Adam；末点采用相同存储规则、完整196维几何门和实际逐行 head 验证。这比较同目标下的近似误差、行为和成本，不能用旧CE数值替代，也不预设严格全保护晋级。当前已发布的是待审准备方案，实际可执行包、环境与独立功能审查另行完成，没有把准备工作计作新求解或训练。[同目标比较准备](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8db6e372c44e380b10d2916a60df301757f87371)。

## 5. PRICE 两层联合可达性必要界

原 32 个训练捕获上，父与历史 child 的 raw PRICE 均为 1/32 正确。历史 24 臂 direct/PGD 实验也未改变正确数，本次没有重复执行。新增工作保留了第一层只允许改变前四个输出行的真实位置约束；父读出在这四个分量上的范数仅约 0.00599027。

设两层 effective 增量范数为 r1、r3，真类和固定竞争类的保存输入为 x_y、x_c，hidden 为 h_y、h_c。令

\[
K^2=\|x_y\|^2+\|x_c\|^2+2|x_y^Tx_c|,\qquad D=\|h_y-h_c\|.
\]

由共享矩阵 Frobenius 界与 GELU 全局导数界 5/4，margin 可改善量满足外界

\[
U(r_1,r_3)=r_3D+\tfrac54r_1K(\|v_{0:4}\|+r_3).
\]

两个 rank2 BA 的差可达 rank4，推导没有误用 rank2 增量假设。放松因子可实现性形成更乐观的外域，保留实际位置和名义预算。

| 预算 | 排除原错误行 | 最小负 margin 余量 |
|---|---:|---:|
| 各层相对预算 0.005 | 31/31 | 0.09387097766 |
| 再加入全局相对预算 0.0025 | 31/31 | 0.11993704746 |

全局球以预定 256 个范数区间覆盖。新增计算约 1.105 秒，独立审查约 2.77 秒，核验 149 个输入条目、32 行身份和全部区间；均为零模型、零梯度、零候选。

**这是有明确误差条件的必要界。** 保存 hidden 对理想父 GELU 的误差范数和记为 ε，候选 native margin 算术误差记为 τ，上界还须加入 `(‖v‖+r3max)ε+τ`。本次计算了容忍量，没有给出任意 F32 因子和任意 GPU 核的统一误差证明。rounded-merged admission 也不自动等于精确未合并 effective 球。全局紧化另依赖源码推导的 ACT 父参考，单独逐层结果不依赖这一点。

结论提示重新审视表示、编辑位置或预算合同，而不是重复同域优化；不能扩展为全模型或全部训练不可能。[精确证明和独立复核](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/56b25b746cbca6b51c487d4213891f31bfe9af86/qualification/wsp_laya_bound_20261221_4f65)。

## 6. Q147 完整占用归因与修复要求

原 e6 与 R3 的 Actor/value 执行已经完成。本次复用保存的实际分数、动作和值，在 177 个世界、76,984 状态和两条冻结 law 上执行新的占用递推，精确验证

\[
V_{e6}(r)-V_{R3}(r)=\sum_s d_{e6}(r,s)A_{R3}(s,\pi_{e6}(s)).
\]

占用权重沿原冻结图及其价值语义定义。354 次新占用递推、307,936 个保存值 Bellman 行、153,968 个局部恒等式、153,968 个流守恒方程和 354 个根恒等式全部精确通过。CPU 10.683945 秒、wall 30.886122 秒，零新 Actor、argmax、价值 DP、训练或权重候选。

| 支持 / law | 根增 / 平 / 降 | 负值状态 | 平均根值差 |
|---|---:|---:|---:|
| IID / independent | 21 / 37 / 6 | 318 | +0.04463398 |
| IID / learned | 22 / 37 / 5 | 312 | +0.04517538 |
| OOD / independent | 5 / 59 / 0 | 128 | +0.01641126 |
| OOD / learned | 5 / 59 / 0 | 128 | +0.01693016 |

11 个负根/law 各由一个到达的不安全切换完整解释，没有正贡献抵消。IID31:20 尤为明显：保存 Q 认为 READ 比 WAIT 好约 0.00005156，真实一步优势却为 −0.11886472 / −0.13644411，两 law 下占用都为 1。

e6 改变 979 个状态的动作。两 law 各有 225 个负优势切换，交集 223，**并集 227**。在“保留 e6 动作或恢复 R3 动作”的抽象二选一族内，恢复这 227 点是满足全状态双 law 逐点优势门的最少动作回退，剩余 752 个动作变化可在该抽象表中保留。它不证明共享 Q147/F32 权重可实现，也不证明最小参数编辑或最大 NDU。

OOD 每条 law 的 128 个负值状态从其原根均不可达，根值门因此漏掉这些损失。改变策略会改变可达区域，不能只修原来可达的 9/8 个坏节点后沿用旧占用结论。

对这个固定有限图，227点修复表还有一项具体保证。令 B 为两 law 的负优势集合并集，在 B 上选 R3 动作，在其余状态选 e6 动作，则每个状态、每条 law 的参考优势均非负：回退点的 R3 自身优势为零，保留点的 e6 优势由 B 的定义非负。将这张新策略表代入同一性能差恒等式，新的占用权重仍非负，因此每个状态的价值都不低于 R3。这同时涵盖新策略后来到达的状态。该推论采用[既有参考优势理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a185b38e6c9b59c9c451638eaa6b07588addcb6b/qualification/wsp_reference_advantage_q147_20261220_4e1f_r1/01_reference_advantage/PROOF_AND_SCOPE_ZH.md)，当前缺口是共享参数及其实际存储/运算能否实现这张表；完成该实现检查后才能把抽象策略保证传递给候选模型。

安全 action compiler 与性能差恒等式已有历史实现。本次增量是完整占用、不同 law 的实际负集合、不可达损失量化和 227 条要求；95 条非严格、132 条严格后分数条件由原 tie 规则导出，不能当作参数可行性。177 世界已曝光，Fresh6 本次未读。[完整结果、证明与代码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d99e8090647297a716b7ea8889ae07c7b848efdb/qualification/wsp_e6_saved_occupancy_20261221)。

### 共享输入的目标一致性预检

新增 Phase A 将所有 76,984 个状态的完整目标动作编译为 212,182 个合法动作比较，其中 139,227 个严格比较；227 个坏点本身需要 874 个比较，其中 508 个严格。原 49 世界的动作、原 11 条正概率路径、46,686 条旧保护条件、147 维盒和完整 R4 均保留。父 CPU 3.642619 秒，结果 SHA256 `e5d037a3b2e1e1fc95286a897ec178cc99918c724bc3da86c662d26779214984`。

Phase B 在原保存输入旁按同一次调用的 H48 原始字、合法动作 mask 和固定 terminal 原始字分组，得到 **48,139 个完整决策输入组**。R3 与 e6 各自的动作一致性冲突均为零；拟定目标冲突也为零。整组闭包恰为原 227 个回退，额外回退为零；与原 49 世界保护动作冲突为零。父 CPU 0.733184 秒，结果 SHA256 `93805159b86515eda5cfe96187ca6a222c58592ec078babf857e76d9480362fe`。

这排除了同一输入被要求输出不同动作的直接矛盾，仍不是 147 个共享参数在盒、R4 和实际 F32 算术下可实现全部目标的充分条件。两阶段均没有新 Actor、价值 DP、argmax、权重求解或盲样本访问。完整组键及状态映射的19,058,465字节包已保存在Library，SHA256 `68e91d1bf1690bbe5487f4b26f809c37b6aa52384238c13789de5d165b18335e`；它不包含另存远端的全部Actor原件。接续的预算化共享参数求解单独记录，不能回写为上述预检的一部分。两阶段源码及结果已发布于 [daf70a13](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/daf70a139e809293b5b021335f9a27356099f17d/qualification/wsp_e6_full_input_preflight_20261221)。

### 原始中心、预算与共享求解范围

独立恢复并核对原 `SHARED_PARAMETERS` 后发现，外盒的真正中心是原 full196 parent 的 Q147；R3 的 q0 是另一组参考参数。两组147个数逐坐标均不相同，且各自均没有一个数可精确表示为 F32。固定 B49 也全部是需要保留的原 F64 值。因而不能用 q0 代替外盒中心，也不能先将中心或 B49 舍入再沿用旧资格。

原半径精确为

\[
\eta=\frac{112263146002103006206191890674319089359}{2^{128}}.
\]

接续方案以原 Fraction 计算 F32 格点端点，同时保留原46,686谓词和完整196维 R4：13,165个活跃比较、11,094个旧常量、6,022个新常量、16,404个固定B信任域检查及一个R4检查；147个外盒坐标另验。它允许147个Q参数共同变化，明确扩展旧 support≤1 搜索族，不把新族结果回填成旧族成功。这里的 F32 约束指 Q147 数值来自 F32 格点；模型本体仍为原 gzip/JSON 格式，通过精确提升保存这些值，B49 和其余字段保留原 F64 语义，不能称整个检查点已改成 F32 格式。

最近 e6 的凸二次目标、完整目标动作比较和球约束被编译成一次有界 QP+SOC。为覆盖 RN32，连续约束预先收紧；这可能排除原 F32 可行解。因此数值求解失败只描述该冻结的保守内域，没有精确对偶证明时不能宣称原问题不可行。求解、存储后精确检查和原数值环境的实际 readout 分别记账；最后一项是新的前向计算，不能称为零模型成本。

### 一次共享求解的实际负结果

最终协议SHA256 `4fa4d427208528c2d77924ca25f130beb5a5c2d049621cfeb8b7ef4ebee5fb03` 经两位独立审查者核准后，只执行一次 Clarabel 0.11.1。它接收完整76,984目标和48,139组、原参数/保护条件，25次内部迭代后返回 `PrimalInfeasible`。solver报告时间17.160746秒；worker CPU37.312531秒、wall37.462267秒；父进程观测的子CPU37.881114秒已包含worker，父自身CPU0.232282秒，两者不重叠合计38.113396秒。父wall38.073573秒，准备准入另计；没有把包含关系重复相加。

该求解负结果本身仅属于冻结的RN32安全保守连续内域；单凭此状态，当时尚未证明原存储F32问题不可行。后续独立的原域精确分析见下一节。完整终点、slack、对偶和事件账本均保留，started/completed匹配；0候选、0候选RN32、0实际head、0Actor、0价值DP、0训练，Fresh6及盲数据未读取。严格门没有通过，条件head阶段没有启动。结果SHA256 `12f6c5d30c9b9a15943876c3857d61d676fba902b26246b4523cd4661c05927b`；独立执行后验SHA256 `0d2e8ff81bd21301fee6630d4607b1b553f5cacb1e66f1277847c7be0283ccfd`。[冻结协议和实际负结果](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/bc17b7fa493034a9a1d6fc92e1557ef374f6fd14)。

下一步仅使用这份已保存对偶，固定有理乘子转换规则，在去掉预设收紧后的原精确行、原盒和R4上做支持函数界检验。它可以区分数值内域失败与原共享要求冲突；若严格界不成立，就保留“原域未证”。该后处理不重新求解、不生成候选、不调用模型。

### 原域精确排除及必要参数距离

固定捕获的 H48、合法 mask、terminal、B49 与全部原保护条件，不存在满足原参数盒及 R4、恰好回退 227 个坏状态且保留其余 e6 动作的实数 Q147 参数。因此，要求 exact 与 native 两门同时通过的 stored-F32 子域也没有解。

作者的 Fraction 计算与另一份完全独立的整数聚合实现重建了相同 c/d，三个严格支持界全部一致。这不等价于所有安全动作表、所有权重编辑或模型本身无解；不涵盖改变 H、B49、参数域或动作表，也不单独排除仅满足 NumPy argmax 而不满足 exact-real 门的权重。没有生成新候选或质量改善。

#### 精确恢复与证明

前一求解的数值 `PrimalInfeasible` 原本不足以证明原域无解。本阶段固定取保存对偶前 76,898 个 F64 字的精确 Fraction 正部，不归一化、不选择子集、不阈值裁剪、不再优化。实际全部为正，没有负值裁剪。

13,165 条旧活跃行由原无损 codec 恢复，核原 dense SHA 并逐行核 H49 系数。这里是恢复的旧行 A，不是未持久化的 Clarabel 稀疏矩阵原数组。63,733 条新活跃行按完整输入键恢复并全部绑定保存的 TARGET_ACTIVE_IDENTITY。旧 RHS 原正裕量保留，只移除新增 rho；新目标移除新增 rho 和 2^-36，并把 strict 放松为非严格比较。这个放松域包含原严格目标，排除它足以排除原目标。

原常量、固定 B 信任域以及新 72,756 个常量比较均核对。恢复覆盖 48,139 组、76,984 状态、212,182 个原目标比较，精确系数乘法 2,397,962 项。相同 H 与动作块先合并乘子只用分配律，不计算模型 Q 值。

每行写成 a_i·q≥r_i。非负组合给出 c=Σλ_i a_i、d=Σλ_i r_i，因此任何原域点必须满足 c·q≥d。中心 p 为原 full196 parent 的 Q147 部分，eta 保留原 Fraction，固定 B 后的半径平方为 R_Q²=16−||B−p_B||²。

| 预定上界 | 实际严格判据，小数仅展示 |
|---|---|
| 盒：c·q≤c·p+eta||c||₁ | d−c·p−eta||c||₁≈129.4575793>0 |
| 球：c·q≤c·p+R_Q||c||₂ | 正侧≈160.1764244、平方间隙≈23314.2655874，均>0 |
| 固定拆分：c·q≤c·p+eta||u||₁+R_Q||c−u||₂ | 正侧≈129.6817075、平方间隙≈16812.3325842，均>0 |

u 固定为保存的 upper 乘子正部减 lower 乘子正部。它只是任意拆分向量，不把格点凸包当成原实数盒，也不要求数值 SOC 对偶可行。平方检验同时要求正侧大于零，全部真假判断使用 Fraction，没有近似 sqrt 或 solver 容差。

#### 尺度不变的必要参数距离

129.45 的聚合余量随 λ 缩放而变，不是收益或 NDU 改善。令 t=d−c·p>0，同一保存 c/d 给出必要下界 ||q−p||∞≥t/||c||₁、||q−p||₂²≥t²/||c||₂²。

| 距离 | 必要下界 | 原允许值 |
|---|---:|---:|
| 相对 parent_Q 的最大坐标变化 | 1.7202496344 | 0.3299117348 |
| Q147 平方 L2 距离 | 175.2597218238 | 15.9997376582 |
| 含固定 B 的 full196 半径 | 13.2385793862 | 4.0 |

最大坐标变化下界是原盒半径的 5.214272 倍。这些只是必要下界，不保证放宽后的可行性或最优性。标量推导只读保存汇总，0 新行聚合、0 新乘子搜索，CPU 约 0.000513 秒。

#### 独立复核及实际成本

独立实现未 import 作者的科学源码，以 IEEE 原字转换为 2^-1074 整数，系数乘积用 2^-2148 整数精确聚合。它从原 13,165+63,733 行重新得到全部 c_old/c_new/c 与 d，核 76,984 原目标 metadata、原 dense A SHA 和完整 weighted stream。三个界与作者结果逐项相同。

| 计费项 | 实际值 |
|---|---:|
| 作者完整精确分析 started/completed | 1/1 |
| 作者支持界 | 3，全部通过 |
| 新 solver / 候选 / head / argmax / Actor / DP / 训练 | 全部 0 |
| 作者 worker CPU / wall | 15.560895417 / 15.786497852 s |
| 父观测子 CPU / 父 CPU | 15.918836 / 0.153851886 s |
| 父+子观测 CPU | 16.072687886 s |
| 准入入口至 receipt wall | 16.318319558 s |
| 最大 RSS | 235,728 KiB |
| 独立整数重建 CPU / wall | 8.234113883 / 8.306265205 s |

独立核验使用单独 key，没有重放作者 key。worker 与父观测子 CPU 是包含关系，不累加。子进程已 reap，计数完整，无超时或清理错误。Fresh6 和 blind 数据未读；177 世界仍为已曝光研究数据。

#### 方法意义及剩余问题

完整输入别名预检通过只排除了相同输入要求两个动作，没有保证共享 head 在保护与预算内可实现全部目标。本次闭合的是这张冻结修复表的可行性。去掉临时舍入守卫或继续同受限合同内训练，都不能实现它。

下一问题可允许在 227 之外额外回退或选择其他双 law 安全动作，同时保持全部原旧保护。先核原精确 R3 q0 的参数域与组内安全动作交集，再明确新合同；不能先量化 q0 后仍称原点。新策略的 NDU 价值仍需独立评价，非负 R3 优势是充分条件，并非所有价值改善策略的必要条件。

本阶段固定 First-Passage/Reset、Call/Put、Belief 和 H48，未据此证明其中某个权重缺陷已被修复。结论针对共享 Q147、表示、目标与保护合同的联合边界。


[原域证明、独立检查器与实际终态](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4bf760a66d7a6307f38744f016c3d6f38813aeed/qualification/wsp_e6_shared147_dual_bound_20261221)。

原精确R3 q0已单独通过原参数域检查：最大坐标变化约0.0342141571、完整196维距离平方约0.01120338719。这个参数域结果没有计算旧行为门，也没有将q0舍入。下一阶段检查逐组双law安全动作集合及旧保护条件，允许227之外发生额外安全回退；不能把“q0在参数域”当成新策略已获质量准入。

## 7. 六模块的代码级判断

| 模块 | 当前证据 | 下一项正确问题 |
|---|---|---|
| 状态表示 | Laya 限定位置的联合界；HCSN、Q147 是不同对象；共享 hidden/mask 限制动作表 | 检查状态别名、时间对齐和信息缺失，再决定扩表示或读出域 |
| First-Passage / Reset | 固定图 tick、REPAIR 和值/流残差可精确核对 | 分离事件衔接错误与选择 REPAIR 的价值错误；本次未证一般 Reset 实现错误 |
| Call / Put | 固定终端也会因 continuation 排序变化而受损 | 验证实际终端/继续竞争；不能把 ACT/ESCALATE 或任意二元动作强行对应金融双通道 |
| Belief | B49 的 CE 下降伴随大量 continuation→terminal 回退 | 校准、margin 与全局效用分别评价；存储几何通过后继续验证行为 |
| Continuation Q | 正预测 Q 分差可对应显著负真实 advantage | 将同来源、双 law 的真实优势、保护路径和共享表示约束编译进参数问题 |
| NDU | 根均值可掩盖个别根损失，不可达状态损失可被根门遗漏 | 固定效用、费用、风险与保护范围，重验新策略可达性和完整闭环 |

具体代码来源见[六模块审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d99e8090647297a716b7ea8889ae07c7b848efdb/qualification/wsp_e6_saved_occupancy_20261221/SIX_MODULE_AUDIT_ZH.md)。

## 8. 原生执行与事务集成

### 完整 subject 的真实 MCP 回读

新增 `weight_cohort_complete_subject` 只接受 `artifact_id`，复用 owner/state 绑定和完整 member 验证，不允许 caller 指定任意状态目录。响应保留原五项身份，核对目标完整内容、逆向重建源、描述符、tensor map 与编辑位置。

真实 Rust 1.95.0 非 test 二进制上，一个 MCP 进程完成五个请求：patch、restore、重复 patch 三次完整回读成功；不存在的合法格式 ID 和额外 state_dir 字段两次拒绝。两个历史产物各有两个 member、49 个编辑位置；源/目标/逆向身份正确，重复结果相同，原件和副本不变，正常 EOF，无新 cohort 事务账本。

实测 wall 9.393249 秒、child CPU 1.025240 秒；零模型、零训练、零新增 patch/restore 事务。首次 fixture 因空 hosts 被既有校验拒绝，发生在初始化及所有工具调用前，失败保留。第二次只改为既有 disabled-host fixture 模式并绑定 config SHA，二进制和校验未改。

源码和执行证据已推送至 [e3a24eda](https://github.com/TrillionniumFoundation/hepta-runtime/commit/e3a24edaad72815f5d3e940d4f83590c85373d30)。实际编译源为 `36bc4b35d24ecd324e8cb9392bed89af12832e8f`，二进制 SHA256 `b1132f8442f0aa67090390ec38098f0c0677d12c54e60fdbd8770a0a28e2f43e`。这是完整性回读，质量和生产准入保持 false。

### 原生 F32 planner 与验证矩阵

现有 HIA 的 34-limb 精确整数、区间搜索和旧 RN32 验证可复用；新增组合从 parent、η、θ64 生成确定 replacement words，旧写入 ABI 保持不变。盒内最近性与独立参考 R 的完整 196 维 R4 分开，现有 owner 的 parent→candidate L2 不能代替后者。

真实原生执行已经完成：HIA 经汇编器发射机器码并由 GNU ld 链接，得到 96,632 字节 x86-64 ELF，SHA256 `10b02a53d666973e9237f918848e4e2a24e307dfd44bc07f66756272208cf472`。唯一执行键下 39 次调用均符合预冻结完整输出：3 个合法批次共 **1,183 个坐标**，36 个非法输入完整保留输出 sentinel；实际共 112,489 个搜索步骤。完成标记最后写入，输入、canary 和 209 个原件 pin 均保持。

独立审查采用指数、整数整除和精确 Fraction，未复制原生 rank 二分搜索，39 个输出连搜索计数也逐字一致。实测 wait4 CPU **1.249177 秒**、唯一 fork 到终态 wall **1.425903485 秒**；输入准备、launcher 与 wait4 互不重叠的已计 CPU 合计 1.981022296 秒，未包含代码创作与审查。无重试、模型、训练或新候选。其中 49 个实际 B49 输出字等于前述已被质量拒绝的存储修复候选。

这次资格覆盖有限 F32 父参数、有限 F64 查询、非负有限 F64 η、符号零、次正规数、精确端点和 ties-to-even；查询超出有限 F32 数值范围时明确拒绝。HIA 核没有借助宿主浮点舍入产生端点。编译器和编排仍使用 Python，完整 R4 仍由外部完整 196 维精确检查承担；它不是已部署的完整纯 HIA WSP 产品或盒与球交集最优求解器。[源码、协议及实际终态](https://github.com/TrillionniumFoundation/hepta-runtime/tree/258afbf8f6df0c2b2a073989154e1eec468e7f82/experiments/weight/hia_f32_box_project_20261221_v1)。

目前 planner 单次最多 1,024 个坐标；既有 cohort 合同为 1–32 个唯一 tensor、合计最多 1,024 个精确元素编辑，HIA 写入后端固定为 F32。B49 与 Q147 的参数数目在这个规模内，但 Q147 的原中心和半径不满足此 planner 的输入合同，不能据规模适配声称其科学问题已原生覆盖。当前 Q147 使用精确宿主端点；原生接受 F64 中心和原 dyadic 半径需要另行扩展与验证。完整 Laya adapter 的 2,379 参数和文献中的十万级编辑也需要更大的事务合同。完整 subject 的 64 MiB 上限仍保留。[当前公开接口与限制](https://github.com/TrillionniumFoundation/hepta-runtime/blob/c6cefc305ee2255522d67ebf297d83c9c4f84e4f/src/mcp/server.rs)。

原源码对应的 format、非 test build、MCP 功能路径和两种feature的all-target check已有通过记录。严格 Clippy 发现五项既有问题：余数式、两个大型 enum、复杂 tuple 返回类型及未使用的参考 receipt 方法。相关 gzip owner 有明确的原源码身份保留门，当前未修改预期哈希或增加宽泛 lint 豁免。

第一次完整 nextest 在 2,936 项中运行了 1,316 项：1,314 通过，一项旧工具分类断言失败，一项被 SIGTERM 中断，1,620 未运行。另有 47 项原本跳过。逐路源码核查后，仅更新遗漏的owner工具分类测试。

第二次all-features nextest完整运行2,937项：2,927 pass、10 fail、47 skipped。六项明确报告栈溢出，两项journal子进程失败，一项codec测试样例错误，一项旧owner源码身份不匹配。no-default check通过，Clippy仍失败；随后no-default nextest运行1,089/2,892项：1,088 pass、一项SIGTERM、35 skipped、1,803未运行。job终态cancelled、非timeout；清理记录关联该job并清除了生成目录，记录未给出取消发起者身份。完整日志和取消回执已保存在21成员、81,852字节的私包，SHA256 `659ce8dc2ee147835893f8051d07da6743e4230b278e0f9d12047f949a742d86`。这两轮都不是完整矩阵通过，release未完成。

新七文件修复将64 KiB hash-prefix缓冲移到堆上，增加不执行future的布局测试；按生产语法修正codec样例；将完整回读模块挂到既有saved-head子树，使旧mutation owner的八个输入恢复原字节。saved-head、Q147和guard journal的实现身份仍会变化，旧执行证据不重新绑定到新二进制。源码已发布于 [482d393f](https://github.com/TrillionniumFoundation/hepta-runtime/commit/482d393f9ff737e76080cdcb25a6629f0852a3ce)，16个发布文件逐字回读相等。新隔离快照的format、两种feature各30项原受影响测试及非test二进制构建已通过。首轮过滤器没有选中实际名为`rea_model_tests`的模块，因此另行严格列举并执行6项测试，两种配置各6项全部通过，总计36+36=72项。新future布局检查在两种配置下均实际执行；未增加线程栈或放宽质量门。

补充MCP首次尝试因Cargo构建后的可变入口指向另一份二进制，在启动MCP前被SHA核验拒绝，0进程、0请求，失败保留。随后从`target/debug/deps`核定已构建的all-features二进制并复制为只读固定路径，SHA256 `84a727e0aaba7f75749e8241ecee43ccec3bec1d3e044b319ab288d3c70c92ec`。仅补做MCP：1进程、5工具请求（3完整读回、2拒绝）全部通过，正常EOF，原12输入及模型/清单保持原字节，0新patch/restore/model/训练。实测wall3.398799秒、子CPU1.085682秒；未据此声称全部worker派生数已直接测量。

72项测试、旧补充失败、二进制保全和新MCP终态共63成员原件已逐字保全，私包SHA256 `852df185662d1211d0d716434ead4a8c21d2ceb2e7e8b697ba3f0e9bd4de2361`。相同1078文件源快照上的完整Rust矩阵另以新key执行，要求两种feature全目标check、严格Clippy、单线程且0重试的nextest，以及release bins/examples；它与针对性通过分开计数。既有五项Clippy仍如实保留，其他Python/平台发行检查另验。

### 原生规划到质量拒绝和完整恢复的实际闭环

在预先冻结的两步、六个 F32 参数合成决策程序上，已经完成一次真实桥接：原生 planner 的四坐标输出生成实际 MCP 请求；既有 HIA backend 写出候选；`complete_subject` 核对完整产物；质量规则读取该候选并计算两条路径的效用；拒绝后调用原 HIA inverse，再完整回读和重新计算效用。

| 对象 | 冻结两路径效用 | 实际处理 |
|---|---|---|
| parent | `[1,1]` | 保留为恢复参考 |
| planner 输出形成的候选 | `[0,0]` | 平均增益 −1，触发真实 restore |
| restore 产物 | `[1,1]` | 完整152字节与 parent 相同 |

唯一任务 `1a297598717-d253-2a5d` exit 0，wall **4.108540 秒**、wait4 CPU **2.225829 秒**，正常 EOF。一个 MCP 进程实际执行 patch、完整回读、restore、完整回读四个工具请求。核心 HIA 规划/编辑导出共3次，合成 provider 为6个 episode、10个 forward、6次 checkpoint parse。另有8个描述符解析子进程由代码路径及成功返回推得，没有直接记录 spawn 次数；wait4 已包含被回收后代的 CPU，不重复相加。

独立后验核对83个原始文件、25个冻结 pin、完整101,312字节规划输出及384个搜索步骤，并从实际输出重建请求、正反160字节 HIA 记录、snapshot、产物 ID、owner request digest 和完整成员承诺，全部一致。结果 SHA256 `98e4057ad9455d701bec679c18b0d06b9ab04d2d21371a06c3aaddcdd50c4624`；独立审查 SHA256 `ad8517f42a5ee0762fc655230179837e553a7a4d31d398dc563d10cec048cf7f`。

这里闭合的是合成对象的规划、存储、质量拒绝和恢复流程。原生 planner 优化给定连续候选的 F32 盒内最近点，连续候选生成与质量控制仍由宿主代理/程序承担；真实模型的 NDU 最优参数规划和前瞻质量提升继续单独验收。桥接成果已发布于 [e0f6b2ce](https://github.com/TrillionniumFoundation/hepta-runtime/commit/e0f6b2cedd505a9f10556e89d03a3ae2b811ccb2)。

完整回读、路由测试修订、原生 planner 与桥接文件现已整合到 [c6cefc30](https://github.com/TrillionniumFoundation/hepta-runtime/commit/c6cefc305ee2255522d67ebf297d83c9c4f84e4f)。该三父提交保留两条组件线的原历史，逐个核验99个导入 blob；相对 `86607edd` 只增加101个实验/索引文件，生产和测试 Rust 源码均无新差异，没有重复原生、模型或训练执行。

## 9. 如何形成可解释、节省计算的参数程序

原始参数不能脱离架构唯一解释。例如在实数算术模型中，`W2·σ(W1x+b1)` 在隐藏单元同时置换后保持不变：将 W1、b1 左乘同一置换 P，并将 W2 右乘 P 的逆，不改变逐坐标激活网络的函数。实际浮点计算还须核对求和次序。因此“看到某个权重值”并不足以给它唯一语义。Agent 应依赖真实前向图、输入/激活证据、干预和反向/错层对照，形成可检验的机制解释。

对于已定位且特征固定的线性读出 y=Wk，可把目标残差 r=y*−Wk 写成受约束解析问题。若 C 正定、k 非零，最小化 `tr(ΔW C ΔWᵀ)` 且满足 `ΔWk=r` 的唯一解为

\[
\Delta W = r\frac{(C^{-1}k)^T}{k^TC^{-1}k}.
\]

这是标准二次约束的解析解，不是本次独创或已在 Hepta 完成实证的算法。它只保证该线性层的一点约束和所选度量最优。实际实现应求解线性系统，避免显式求逆；C 只能由训练/校准数据确定。

若保护特征为 B，令 P=I−BB⁺，目标特征 A 投影为 K=PA。精确修复 `ΔWA=D` 且保护 `ΔWB=0` 的可行条件为 `D K⁺K=D`；满足时最小 Frobenius 解为 `ΔW=D K⁺`。若保护子空间已耗尽目标方向，必须报告冲突。这样的预检可以在生成大量失败候选前节省计算，仍须处理实际 dtype、非线性下游、完整 Actor 和 NDU。

系统应保留单一事务路径：冻结模型及行为上下文 → 机制定位和可达性检查 → 参数程序与明确候选 → 存储后几何和身份验证 → HIA 隔离写入与完整读回 → 旧能力及闭环价值评价 → 晋级或保留原模型。失败恢复采用原始字节，不能假设加负 delta 可以逆转舍入。

| 层次 | 必须绑定的内容 | 避免的错误 |
|---|---|---|
| Inspect | checkpoint、tensor、dtype、架构、合法动作、数据与环境版本 | 把不同模型或阶段的 tensor 当成同一研究对象 |
| Diagnose | 结构假设、干预位置、激活、对照与可达性 | 将低分自动解释为参数坏点 |
| Plan | 连续参数、实际存储字、盒、完整参考范数、成本预算 | 训练域与持久化域不一致 |
| Execute | 固定 profile、源身份、完整编辑集合、原子产物 | 写入时暗中裁剪或混用请求身份 |
| Evaluate | 相同起点、全合法动作、双 law、旧能力、NDU 与新策略可达性 | 只看平均 CE、根均值或当前可达路径 |
| Retain/restore | 原始字节、完整读回、所有失败记录 | 将隔离候选误称线上替换或把失败覆盖成成功 |

## 10. 资源、成本与剩余工作

纽约时间 00:22，通过 HeptaRuntime 实际检查了六个 T4 资源候选，零 ready：三个 Kaggle 路径为 HTTP_ERROR，三个 Colab 为 AUTH_KEYRING_LOCKED。没有提交云训练或修改凭据；轻量精确计算和构建使用当时可用的 CPU。资源状态绑定该观察时刻，不当作永久不可用判断。

科学 worker、wrapper、构建、传输和编辑器推理是不同成本。报告保留各自实测口径，不重复相加，也不把并行任务 wall 相加写成连续工作时长。短暂本地离线只中断发布，恢复后按原件与远端身份接续，未重复旧科学 key。

| 实质缺口 | 现有边界 | 闭合要求 |
|---|---|---|
| pocket4 新鲜输入 | 资源准入恢复；执行恢复校验失败→gateway超时→socket缺失，24/24输入不可用 | 核清实际恢复事件和部署源码，恢复数据供给，再按原跨度、新鲜度及覆盖要求准入 |
| 独立未来质量 | 32 行、2,288 状态、177 世界均已曝光 | 封存新时间窗口/支持，冻结候选后独立评价 |
| PRICE 表示与编辑域 | 前四行及紧预算的条件必要界 | 明确改表示、位置或预算的新合同，保留公平对照 |
| Q147 共享参数可实现性 | 原完整227回退目标在原实数域严格无解，独立整数重建通过 | 允许额外安全回退的双law动作集合；保持旧保护和原预算 |
| 全族数值保证 | merged F32、unmerged BA 与 kernel 误差已分清 | 限定实际因子与算术合同，验证 capture 和 native 误差 |
| 全模型 owner 与大范围编辑 | 评估上限 64 MiB；单 cohort 最多32 tensor/1024元素 | 有界完整身份、loader 验证及更大事务合同，覆盖643 MB基座和更多编辑位置 |
| 全局 NDU | 有局部和固定图结果 | 完整行为上下文、费用、风险、闭环价值及泛化 |
| 同目标编辑/训练比较 | 原CE对照不与直接法同目标；新固定区间目标方案已准备 | 完成真实autograd与直接QP的同输入、同域、同末点规则比较 |
| 当前接续工程 | 七文件修复72项针对性测试及新二进制5请求回读通过；新完整矩阵运行中 | 完成全矩阵，处理剩余Clippy与身份兼容，补发行验证 |

本次没有将失败候选晋级，也没有改变 live 模型、数据健康门或效用定义。现有成果尚不是纯 HIA、全模型、跨设备、自主质量改进均闭合的完整产品。

## 11. 已发布成果索引

| 内容 | 分支及确切提交 |
|---|---|
| B49、F32 修复、文献 | `hepta-private-ci/research/wsp-b49-adam-f32box-20261221-4f65` — `3f1c46d8bdb0e2fee59143994ad148b1f6065c53` |
| pocket4、联合界、状态与供给链根因 | `hepta-private-ci/research/wsp-laya-bound-20261221-4f65` — `04aa98801fa9d1977ff93042b608167d9a7ea111` |
| Q147 占用、完整输入、共享求解及原域严格排除 | `hepta-private-ci/research/wsp-e6-occupancy-20261221-4f65` — `4bf760a66d7a6307f38744f016c3d6f38813aeed` |
| 同目标B49对照准备 | `hepta-private-ci/research/wsp-b49-matched-plan-20261221-4f65` — `8db6e372c44e380b10d2916a60df301757f87371` |
| 完整 subject、原生planner/桥接与七文件修复 | `hepta-runtime/research/wsp-integration-20261221-4f65` — `482d393f9ff737e76080cdcb25a6629f0852a3ce` |
| 纯 HIA F32 盒规划器 | `hepta-runtime/research/wsp-hia-f32box-20261221-4f65` — `258afbf8f6df0c2b2a073989154e1eec468e7f82` |
| 原生规划、质量拒绝与恢复的合成闭环 | `hepta-runtime/research/wsp-f32box-owner-bridge-20261221-4f65` — `e0f6b2cedd505a9f10556e89d03a3ae2b811ccb2` |

独立报告、真实原件包和可导出 PNG/SVG 图已经保存。公开代码包含方法、冻结协议、哈希和汇总；实际权重、隐藏向量及逐状态私有材料保留在对应私包。本次接续原生规划器、验证矩阵和目标一致性结果的最终身份将在交付清单中补齐。
