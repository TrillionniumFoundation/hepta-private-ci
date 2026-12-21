# Hepta Weight-Space Programming：真实检查点与原生执行研究

日期：2026-12-21；用户时区 America/New_York。本文区分设备观察、历史结果、此次新增执行和仍需完成的工作。各项结论只依赖已绑定的真实模型、数据及数值语义。

当前接续状态：实际 checkpoint 审计、B49 对照、PRICE 联合界、Q147 占用与目标一致性、HIA 原生规划及合成失败恢复均已有终态。共享 Q147 参数求解、完整 Rust 续验和设备收尾观察仍在推进，后续结果按实际身份追加。

## 1. 主要判断

Hepta 适合发展“代理提出可检验机制假设、解析程序生成受约束参数、HIA 执行、完整回读、全局价值决定是否保留”的 WSP 系统。最新公开研究已经提供新组合能力安装和程序跨检查点复用的正面证据；本次实际检查则发现了四个具体问题：

- pocket4 观察窗口内只有训练资源守护进程，未发现实际训练 worker；数据 readiness 与内存压力门未通过。
- B49 固定 Adam1000 降低了平均 CE，但存储修复后只保留 1,481/2,288 个正确动作，修复 3 个、回退 789 个。
- PRICE 两层编辑受真实位置和预算限制；新条件必要界仍排除全部 31 个原错误行。
- Q147 的平均值改善掩盖了两个 law 合计 227 个不安全动作切换，以及原根不可达状态中的损失。

运行时已新增并真实执行完整 subject 的 MCP 回读；新增纯 HIA 最近 F32 盒投影也已编译成机器码，39 次实际调用及独立逐字审查通过。Q147 完整输入组的一致性预检通过。局部算子正确、参数几何可行和闭环 NDU 改善是不同验收项。

![实际 B49 行为与 PRICE 联合必要界](Hepta_WSP_Key_Findings_20261221_4f65.svg)

## 2. pocket4 实际模型与训练状态

纽约时间 2026-12-21 00:18–00:28 的只读观察表明，trainer/evaluator 属于 `historical_training.resident_resource_guard`，未见实际训练 worker。source readiness 为 `STALE_HOLD_HEARTBEAT`，24/24 probes 为 `INPUT_UNAVAILABLE`，涉及历史跨度、报价新鲜度和端点/路径覆盖。资源准入为 `admit_new_worker=false`，原因 `HOST_FULL_MEMORY_PSI_PRESSURE`。

观察到 116 个候选目录，最新完成候选来自 2026-11-04，仍为 `REQUIRES_INDEPENDENT_FUTURE_EVALUATION`。其历史 64 个 PRICE 更新和 80 个 ACT-only 更新不算本次新训练，也没有独立确认它已成为 live incumbent。这些是该窗口的状态，不能扩展成所有过去时段的训练历史。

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

本次固定 2,271 个训练状态、49 个 Belief 参数，完成 Adam1000 和 1,001 次损失计算；CE 从 1.202651324 降至 1.119541633。连续参数满足 η=1/2，但普通 RN32 存储后最大位移为 `16777217/33554432 = 1/2 + 2^-25`。原候选在实际 head 调用前被拒绝，失败完整保留。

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

安全 action compiler 与性能差恒等式已有历史实现。本次增量是完整占用、不同 law 的实际负集合、不可达损失量化和 227 条要求；95 条非严格、132 条严格后分数条件由原 tie 规则导出，不能当作参数可行性。177 世界已曝光，Fresh6 本次未读。[完整结果、证明与代码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d99e8090647297a716b7ea8889ae07c7b848efdb/qualification/wsp_e6_saved_occupancy_20261221)。

### 共享输入的目标一致性预检

新增 Phase A 将所有 76,984 个状态的完整目标动作编译为 212,182 个合法动作比较，其中 139,227 个严格比较；227 个坏点本身需要 874 个比较，其中 508 个严格。原 49 世界的动作、原 11 条正概率路径、46,686 条旧保护条件、147 维盒和完整 R4 均保留。父 CPU 3.642619 秒，结果 SHA256 `e5d037a3b2e1e1fc95286a897ec178cc99918c724bc3da86c662d26779214984`。

Phase B 在原保存输入旁按同一次调用的 H48 原始字、合法动作 mask 和固定 terminal 原始字分组，得到 **48,139 个完整决策输入组**。R3 与 e6 各自的动作一致性冲突均为零；拟定目标冲突也为零。整组闭包恰为原 227 个回退，额外回退为零；与原 49 世界保护动作冲突为零。父 CPU 0.733184 秒，结果 SHA256 `93805159b86515eda5cfe96187ca6a222c58592ec078babf857e76d9480362fe`。

这排除了同一输入被要求输出不同动作的直接矛盾，仍不是 147 个共享参数在盒、R4 和实际 F32 算术下可实现全部目标的充分条件。两阶段均没有新 Actor、价值 DP、argmax、权重求解或盲样本访问。完整组键及状态映射的只读证据导出、接续的预算化共享参数求解会单独记录，不能回写为上述预检的一部分。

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

目前 planner 单次最多 1,024 个坐标；既有 cohort 合同为 1–32 个唯一 tensor、合计最多 1,024 个精确元素编辑，HIA 写入后端固定为 F32。B49 与 Q147 在这个规模内。完整 Laya adapter 的 2,379 参数和文献中的十万级编辑需要另行设计、验证更大事务合同，不能据小规模资格声称已经覆盖。完整 subject 的 64 MiB 上限也仍保留。[当前公开接口与限制](https://github.com/TrillionniumFoundation/hepta-runtime/blob/86607edd5691d94c28f6c9ed2503c1f54254bc4c/src/mcp/server.rs)。

运行时的 format、非 test build、MCP 功能路径和 all-features 的 all-target check 已通过。严格 Clippy 发现五项既有问题：余数式、两个大型 enum、复杂 tuple 返回类型及未使用的参考 receipt 方法。相关 gzip owner 有明确的原源码身份保留门，当前未修改预期哈希或增加宽泛 lint 豁免。

第一次完整 nextest 在 2,936 项中运行了 1,316 项：1,314 通过，一项旧工具分类断言失败，一项被 SIGTERM 中断，1,620 未运行。另有 47 项原本跳过。远端终态为 cancelled、非超时，保留的 cancel request 未指出发起者，不能推断取消来源。逐路源码核查确认原准入实际由 `owner_guards` 与 `retained_transaction` 持有；旧测试遗漏了 saved-H、Q147 KKT 和三条 gzip 研究接口。修订仅更新测试分类及逐路持有检查，未改变生产准入、owner 源码或历史身份。隔离续验终态将在实际完成后补入。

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

## 9. 如何形成可解释、节省计算的参数程序

原始参数不能脱离架构唯一解释。例如 `W2·σ(W1x+b1)` 在隐藏单元同时置换后保持不变：将 W1、b1 左乘同一置换 P，并将 W2 右乘 P 的逆，不改变逐坐标激活网络的函数。因此“看到某个权重值”并不足以给它唯一语义。Agent 应依赖真实前向图、输入/激活证据、干预和反向/错层对照，形成可检验的机制解释。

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
| pocket4 新鲜输入 | readiness 与资源门在观察窗口失败 | 恢复原跨度、新鲜度、覆盖要求及资源准入 |
| 独立未来质量 | 32 行、2,288 状态、177 世界均已曝光 | 封存新时间窗口/支持，冻结候选后独立评价 |
| PRICE 表示与编辑域 | 前四行及紧预算的条件必要界 | 明确改表示、位置或预算的新合同，保留公平对照 |
| Q147 共享参数可实现性 | 完整目标比较已导出；48,139 组无目标冲突 | 保留完整约束，进行 stored-F32 求解与原保护门检查 |
| 全族数值保证 | merged F32、unmerged BA 与 kernel 误差已分清 | 限定实际因子与算术合同，验证 capture 和 native 误差 |
| 全模型 owner 与大范围编辑 | 评估上限 64 MiB；单 cohort 最多32 tensor/1024元素 | 有界完整身份、loader 验证及更大事务合同，覆盖643 MB基座和更多编辑位置 |
| 全局 NDU | 有局部和固定图结果 | 完整行为上下文、费用、风险、闭环价值及泛化 |
| 当前接续工程 | 原生 planner 与合成事务闭环已通过；完整矩阵暴露旧测试映射与 lint 问题 | 完成隔离续验，推进真实 Q147 共享参数可实现性 |

本次没有将失败候选晋级，也没有改变 live 模型、数据健康门或效用定义。现有成果尚不是纯 HIA、全模型、跨设备、自主质量改进均闭合的完整产品。

## 11. 已发布成果索引

| 内容 | 分支及确切提交 |
|---|---|
| B49、F32 修复、文献 | `hepta-private-ci/research/wsp-b49-adam-f32box-20261221-4f65` — `3f1c46d8bdb0e2fee59143994ad148b1f6065c53` |
| pocket4 与联合界 | `hepta-private-ci/research/wsp-laya-bound-20261221-4f65` — `56b25b746cbca6b51c487d4213891f31bfe9af86` |
| Q147 完整占用与 227 要求 | `hepta-private-ci/research/wsp-e6-occupancy-20261221-4f65` — `d99e8090647297a716b7ea8889ae07c7b848efdb` |
| 完整 subject MCP 与 owner 路由测试分类接续 | `hepta-runtime/research/wsp-integration-20261221-4f65` — `86607edd5691d94c28f6c9ed2503c1f54254bc4c` |
| 纯 HIA F32 盒规划器 | `hepta-runtime/research/wsp-hia-f32box-20261221-4f65` — `258afbf8f6df0c2b2a073989154e1eec468e7f82` |
| 原生规划、质量拒绝与恢复的合成闭环 | `hepta-runtime/research/wsp-f32box-owner-bridge-20261221-4f65` — `e0f6b2cedd505a9f10556e89d03a3ae2b811ccb2` |

独立报告、真实原件包和可导出 PNG/SVG 图已经保存。公开代码包含方法、冻结协议、哈希和汇总；实际权重、隐藏向量及逐状态私有材料保留在对应私包。本次接续原生规划器、验证矩阵和目标一致性结果的最终身份将在交付清单中补齐。
