# 在线 Cell 学习、Circuit 漂移预算与区间数值验证

日期上下文：2026-12-21，America/New_York。作业的原始 UTC 时间保留在各自记录中。

## 1. 当前结论与实际交付

已完成固定候选的区间 SSE 校验、持续编辑时异步 Circuit 的条件误差界、连续读出编辑的算子漂移上界，以及 Chain 共享历史存储的真实 native 验收。它们把局部更新、数值有效性和状态持久化推进了一步。真实第三方轨迹的生产接线、跨代 Circuit 的运行采用、fresh challenge 的独立性、整体训练收益及新 foundation model 仍须分别验证。

这套系统可以按“授权可见轨迹—专用 Cell—受控在线更新—独立评估—版本化 Circuit—链上记账”的路线建设。用户数或 Cell 数增加本身不构成能力增长机制；新增信息、正确分工、共同接口和可靠验证才产生可用增益。神经算子具有结构，能够让一部分参数更新转化为小型线性代数问题；这不等同于任意表示学习、目标获取和全局信用分配均已免除 BP。

已完成并回读的先行提交：

- [Hepta 数值优化与异步合同 e712e91](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e712e91d5f4c0303027fadd0a550cd4b4d029674)：1,247 个路径，完整保存 shared QR、native 226 参数结果、相同特征批更新、异步证明和被取消的 main-port 原始记录。
- [Chain 共享历史 f1c354e](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/f1c354e86cd016b27ef607189ad21142ce8a0ef1)：170 个路径、124 个唯一对象，包含四个实际代码/测试增量及完整 90/90 证据；显式启用，尚未执行生产迁移。

本增量的原包为：区间验证 203 文件、在线 Circuit 合同 7 文件、编辑漂移附录 7 文件、独立结果审阅 11 文件。原始输入、失败观察、源码版本、计量和独立回读均保留。上述四包 228 个原包路径对应 192 个唯一对象；另加本轮生产接线审计的 95 文件，原包路径合计 323。发布运输没有重跑科学程序。

总审计与较早实证见 [SYSTEM_AUDIT_AND_RESEARCH_20261221_ZH.md](SYSTEM_AUDIT_AND_RESEARCH_20261221_ZH.md)；先行数值优化见 [NUMERICAL_SPEED_AND_ASYNC_CIRCUIT_20261221_ZH.md](NUMERICAL_SPEED_AND_ASYNC_CIRCUIT_20261221_ZH.md)。

## 2. 区间 SSE：本轮真实验证了什么

[原始结果报告](interval_sse_validation_20261221/package/RESULTS_20261221_ZH.md)绑定此前实际 f64 系数和原始物理特征行。一次编译、一次 Q 事件完成；没有重新生成目标、求解权重、挑选面或运行模型前向。

- 编译 job：1a29f2c55ac-d253-c416，权威 exit 0。
- Q job：1a29f2ff89c-d253-c473，权威 exit 0。
- 实际 ELF：4,415,136 B，SHA256 571e3cda461821e2c2902055cfe9582c703b9f828c760944373a77820e037913。
- [原 checker](interval_sse_validation_20261221/package/execution/qualification-v1/checker-output/RESULT.json)：320 个名称唯一的检查全部通过；16/16 面区间包含同一实际系数的旧精确 SSE。
- [独立复核](interval_result_independent_review_20261221/package/INDEPENDENT_INTERVAL_RESULT_REVIEW_20261221_ZH.md)：203 个包成员一致，764 条保存记录关系检查通过。764 是只读审阅记录数，不增加原科学程序的 320 项检查，也不是新样本或重复实验。

16 个区间宽度约为 9.51e-12 至 9.14e-11。原预定选面 3/3/2/3 未变，四个候选都满足新 SSE 上界严格低于原 8 维问题的精确下界：

| Cell | 原预定面 | 旧精确下界 − 新区间上界 |
|---|---:|---:|
| 4 | 3 | 2.5020898287443666 |
| 5 | 3 | 82.39942705834580 |
| 6 | 2 | 19.46141685225110 |
| 7 | 3 | 15.01919180174872 |

“16 个包络正确”不表示 16 个面都满足 gain 约束；Cell 4/5/7 只有 mask 3 可行，Cell 6 的 mask 1/2/3 可行。rank、驻点/面内误差、gain 可行性和旧下界继续由原资格支持，新区间不能替代这些不同命题。

原生计数为 40,960 条残差行、942,080 次点乘乘法、81,920 次平方端点乘法，next_down/next_up 各 2,007,040 次，共输出 32 个端点。10 个浮点环境读数与 4 个探针通过既定检查；整个执行仍依赖相容 IEEE 运算、渐进下溢和无未声明的控制模式改变。当前数据的 zero_crossing_rows=0，不能扩写成所有区间分支都已动态覆盖。

旧 QR 精确结果的原 main 临时路径在独立读审时出现 ENOENT；本包保留的 179,090 B 原件与既有 manifest/控制记录的 SHA256 82fb740272355126325c7e85e27cd01ac3bc01a33f714417ba7039825548b676 一致，且已进入先行 Git 提交。没有通过重造旧目录掩盖这项可用性观察。旧 CE manifest 的路径缺失及其可读引用数据也在独立报告中分别记录。

## 3. 时间优势应比较同一覆盖范围与同一质量目标

[本轮控制结果](interval_sse_validation_20261221/package/execution/qualification-v1/RESULT.json)给出：

| 范围 | CPU 秒 | wall 秒 |
|---|---:|---:|
| 区间核心完整子进程 | 0.016992 | 0.0963854711 |
| 保存精确参照 checker 完整子进程 | 0.046648 | 0.1132636059 |
| Q 受管理作业，最终控制写入前采样 | 0.197568 | 0.2789481820 |
| 本次 rustc 完整子进程 | 0.334328 | 0.3860607699 |
| 编译受管理作业，最终控制写入前采样 | 1.064429 | 1.4805743052 |

子项已包含于对应 cgroup 总项，不能再次累加。内层 Instant 计的是 wall，不是 CPU。Q memory.peak 为 35,930,112 B。最终控制文件写入发生在采样之后，原外层成功终态另外保留。

旧 shared-QR 精确 checker 的 CPU 为 0.413841 秒，覆盖矩、驻点及面内误差等更多工作。拿它除以新区间核心的 0.016992 秒，不能得到同覆盖或端到端训练加速比。新 checker 还复用了旧精确参照，也不能把 0.046648 秒称作完全独立的生产验收成本。

先行事件已经给出两个互补结果：

1. 固定相同特征批更新的四个 Cell 阶段 CPU 约为 0.062–0.064 秒；对应通用 Woodbury 阶段约 0.422–0.426 秒，观察比约 6.7–6.8。四个 Cell 是四个不同固定问题的一次事件，不是四次计时重复。面资格和全作业成本另计。
2. 通用 8 行 Woodbury 曾比直接重新分解更慢。是否采用增量更新，必须依据实际维数、结构、算术和完整验证成本；低秩形式本身不保证更快。

同一 226 参数网络的现有 CE 对照为：

| 方法 | CE，越低越好 | 正确数 |
|---|---:|---:|
| 原基线 | 0.9484320275065059 | 21/32 |
| direct/shared-QR readout | 0.9382032984669353 | 21/32 |
| 预先固定的 24 步 projected SGD | 0.9275535873021395 | 21/32 |

BP 的 T 阶段完整 native 子进程 CPU 为 0.657969 秒（user 0.646986 + system 0.010983），wall 为 0.7129618919 秒；这不是 managed/cgroup 总成本，编译与 Q 资格另计。[原始 T 结果](native226_matched_bp_20261221/package/training/training-t-v1/RESULT.json)保留该口径。direct 的内部驱动 SSE 与 BP 的 CE 目标不同，且 32 个样本早已曝光，因此这些数不能支持普遍 BP 替代、相同泛化质量的时间优势或新的盲测结论。本项目目标获取使用了标签驱动的输出梯度及内部逆问题；上游模型也已有训练。区间阶段零梯度不等于整个学习链 BP-free。

## 4. 持续编辑下的异步 Circuit 跟踪界

完整假设、逐步证明、warm-up、端点和反例在 [ONLINE_ASYNC_CIRCUIT_TRACKING_CONTRACT_20261221_ZH.md](online_circuit_tracking_20261221/package/ONLINE_ASYNC_CIRCUIT_TRACKING_CONTRACT_20261221_ZH.md)。这是对标准异步不动点框架的明确应用，不声称无条件的新通用收敛原理。

固定完备的有限积状态空间 X，取正权重 w_i，并定义 ||x||_w=max_i ||x_i||_i/w_i；使用同一加权无穷范数及共同收缩率 0≤α<1。每个版本 F^s 都将 X 映回 X；实际异步混合输入及量化后的消息也必须处于共同有效域内；u_s 是其唯一不动点。每次被接受的局部更新误差最多 η；消息年龄最多 D 个逻辑步骤；每个连续 B 步窗口内，每个 block 都实际完成一次合格更新。假设固定点漂移满足 ||u_(s+1)−u_s||_w≤ν，且负时间历史相容。

令 E(t)=||x_t−u_t||_w、W=B+D，则 t≥B 时有

$$
E(t)\le \alpha\max_{t-W\le r\le t-1}E(r)+\eta+(\alpha D+B)\nu.
$$

取

$$
R=\frac{\eta+(\alpha D+B)\nu}{1-\alpha},\qquad
H=\max_{-D\le r\le B-1}(E(r)-R)_+,
$$

得到

$$
E(t)\le R+\alpha^{\,1+\lfloor(t-B)/(B+D)\rfloor}H,\qquad t\ge B.
$$

α=0 用直接界处理。对于给定 ε>R 可推出有限进入 ε 邻域的步数；没有把渐近 R 改写成有限步必然进入闭 R 球。B=1 的仿射例子达到该残差界，一般 B 不宣称最优常数。

若相邻完整算子满足统一漂移界

$$
\sup_{x\in X}\|F^{s+1}(x)-F^s(x)\|_w\le\delta,
$$

则 ν≤δ/(1−α)。算子版本滞后最多 V、消息量化误差最多 ε_msg、实现误差最多 ε_impl 时，令 η0=ε_impl+α ε_msg，有

$$
R_\delta=
\frac{\eta_0}{1-\alpha}
+\left[\frac{V}{1-\alpha}
+\frac{\alpha D+B}{(1-\alpha)^2}\right]\delta.
$$

因此，保证理论残差 Rδ<ε 的充分编辑预算是

$$
\delta<
\frac{(1-\alpha)^2\varepsilon-(1-\alpha)\eta_0}
{V(1-\alpha)+\alpha D+B},
$$

且分子必须为正。这里是充分条件，不是实际误差的必要条件。B、D、V 是逻辑事件约束，不能自动换成墙钟 SLA。

工程含义是把每次编辑、消息精度、版本年龄和调度进展放在同一个误差预算内。Cell 数改变会改变状态空间及实际调度界，需要新的嵌入/交接合同。reset/first-passage 切换附近，小权重变化可能带来有限输出跳变；连续读出界不能直接越过这类不连续性。

## 5. 将权重编辑转换为可检查的漂移预算

[连续读出附录](continuous_readout_drift_20261221/package/CONTINUOUS_READOUT_EDIT_DRIFT_APPENDIX_20261221_ZH.md)给出适用于完整 block 差分的条件上界。固定 feature/schema/scaling 和其余参数，若

$$
\Delta F_i(x)=\Delta W_i\phi_i(x)+\Delta b_i,\qquad
|\phi_{ij}(x)|\le m_{ij}\quad\text{对所有 }x\in X,
$$

则

$$
\widehat\delta=
\max_i\frac{\sum_j\|\Delta W_{i,:,j}\|_i m_{ij}+\|\Delta b_i\|_i}{w_i}
$$

是相应统一漂移的上界。无穷范数可用逐输出行的绝对值和；低秩 UV^T 和单特征列编辑也有直接可计算的形式。

对于固定特征的带权 RLS，设 P=A^{-1}、h=Pz、a=1+ω z^T Pz、r=y−Wz、k=ω/a，则

$$
W'=W+k r h^T,\qquad
\widehat\delta_i^{RLS}\le
\frac{|k|\|r\|_i\sum_j|h_j|m_{ij}}{w_i}.
$$

附录保留了先验仅计一次的完整代数。若实际更新又经历 active-face 选择、投影或量化，应使用最终实际 ΔW；不能继续冒称原 rank-one 公式适用。ω=0 只是不改数值，仍保留成员来源和试验消费记录。

上述上界还没有自动证明共同收缩、自映射或 reset regime。必须另核 feature 的 Lipschitz 界、相容的权重范数、状态域及阈值余量。有限数据上的最大 feature 值不是全域上界；普通 f64 求和也不是向外舍入的上界。固定 2,560 行 SSE 区间验收与全域算子漂移资格是两个不同问题。

## 6. Cell 之间如何组成高效 Circuit

由误差合同可得以下实施方向，属于架构推论，尚不是已测网络吞吐或整体质量结论：

- 先将高度耦合的反馈 block 组成小型强连通分量，并尽量放在同一主机或低延迟域；跨主机主要传递较粗粒度的有向无环阶段输出。只对实际反馈环要求共同收缩，不强求全部前馈图满足同一种全局收缩。
- 消息携带稳定 Cell/artifact 身份、feature schema、head generation、owner epoch、逻辑步及误差预算。压缩和低秩表示必须把实际误差计入 ε_msg，旧版本必须满足 V。
- 以实际任务改善、保留任务退化和通信/计算成本决定扩展、合并、剪枝。相同数据复制成更多 Cell 不增加独立样本；强静态路由基线也应保留。
- 单独验收学生闭环状态分布。教师轨迹离线拟合和自主 rollout 是不同问题；现有闭环负例及更强静态对照仍在总报告中。

当前 g3 数值 artifact 本身已有同 Cell/encoder、宽度及 Q24 合同。这只适用于仓库既有的相同 profile；本轮 P15/f64/226 参数研究产物不能直接装入该 Q24 Circuit 合同，仍需自己的新 profile 与兼容性资格。仍需显式的跨代 Circuit 成员和 owner 接线；把 generation==2 直接放宽为>=2 会跳过注册、祖先、scope 和批处理语义。统一全 g3 Circuit 可以复用已有数值格式；混合 g2/g3 需要另定义 per-member generation 和 feature batch 的合同。


### 生产接线的独立调用链核对

[生产闭环独立审计](production_loop_audit_20261221/package/PRODUCTION_LOOP_INTEGRATION_AUDIT_20261221_ZH.md)新增保留 95 文件，其中有 77 份固定原文件和 4 份候选/终态原件；这次是只读源码审计，新增功能测试与模型调用均为 0。它沿固定 EA82/961a 的真实构造链核对，而不是把所有库函数视作已安装能力。e712 的 codex-rs 身份不变，所以这些 Hepta 代码结论也适用于先行新提交。

第三方入口的真实链为 ExternalAgentConfigImport → SessionImporter → prepare_session_import。Agentd 的实际 AppRuntime 构造沿用 external_session_observation=None，配置里也没有该 bootstrap。需要具体持久 consent/capture owner 与显式可信 host 注入；capture 成功不能自动铸造 Replay、Decision、成功标签或训练许可。现有入口是导入时 snapshot，不是已经运行的持续 tail watcher。

现有 ridge 行的标签是原 authenticated Decision 的 one-hot 动作选择。外部 tool JSON 不能直接变成这个原本不存在的 Decision；要先定义具体可见状态/动作的学习 profile 和真实来源关系。新的全 g3 Circuit 则须从实际 adopted registered owner 取得当前 head/epoch，并复验双来源和 ancestor；仅已发布的 candidate 仍不能作为 adopted member。独立 evaluator→selector→adoption 以及 learning receipt→结算 owner 也需要具体产品接线。

## 7. Chain：本轮闭合了哪一层

[已发布的原包说明](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/f1c354e86cd016b27ef607189ad21142ce8a0ef1/qualification/trajectory-useful-learning/shared_history_v1_20261221/package/README.md)说明 opt-in state-delta / terminal-view。它保持逻辑 canonical bytes 和 native 672-byte CAS profile，并减少每代完整历史重复存储。

真实 job 1a29f45d56a-d253-c683 完成 90/90、0 跳过，原有 69 项及新增 21 项均执行；源码和原 native 二进制前后未变。unittest 报告 45.695 秒，launcher wall 46.205691528 秒，cgroup CPU since admission 为 31.657369 秒，memory.peak 为 53,653,504 B。CPU 口径不包括 admission 前的哈希工作。

源码审阅与实际测试修正了三项具体问题：单计划先补 event、link 后两个名称的配额预留不足，以及跨计划先补 primary 再检查 future close。现在在任何新写之前预检所有已存在计划叶的完整依赖；确定的 abort/close 路径在原 CAS 前物化。满额下的 reserved exact cancel/close 可不新增 objects 文件和字节，native journal/CAS 仍可能写入。

reader 仍逐代重构并校验 canonical 状态：若每代逻辑状态大小随历史增长，普通单次 get/apply 可为 O(N²)，连续 N 次追加可为 O(N³)。未来优化必须继续保持缺失依赖拒绝、冷重开、精确重放、竞争及配额语义，不能把物理空间改善写成常数时间追加。

统计 gate、对象持久化和 CAS 正确性分别解决特定问题；它们不自动认证真实执行、fresh 数据独立性、授权训练、运行采用或收益支付。链上登记一个分数也不证明该分数独立且有用。

## 8. HIA 的作用与本次实际运行合同

HIA 适合表达 Cell 的参数和状态边界、版本化数据流、预算、内存所有权及可检查调用合同，并让 worker/MCP 共享这些语义。其性能收益必须通过相应 target、数值和完整调用路径验证。

本轮重新调用了实际 hia_describe(manifest)，结果保存在 [HIA_LIVE_MANIFEST_20261221.json](HIA_LIVE_MANIFEST_20261221.json)：

- catalog：61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8。
- manifest：d05cf5c78bed8da1cb9486f307097e4a2303780dd76da1c7ee44bafbee08969c。
- backend：8014880ee9d746896b56ca255831d2722a47cc2a93364eb5a5ef70e4bad6c8ee。
- language catalog：hepta.hia.program.v8。

当前实际 profile 的资格不能由另一个源码提交或语言语法目录替代。P15 QR、区间核心和既有 native 前向本轮执行的是固定 Rust/ELF 路线；它们没有取得 HIA 浮点、SIMD、GPU 或 NPU 的整体资格。语言层可用性、特定后端支持和这个模型的端到端验证需要分别记录。

## 9. 最新权重编辑证据如何解释

[WeightCode v2](https://arxiv.org/html/2611.25476v2)是 2026 年 11 月预印本：它让冻结 LLM 为已训练网络构造权重程序，给出了部分新能力写入和程序复用结果。其主协议排除输出目标的 BP/有限差分优化及标签派生目标求解；已有网络与编程模型的预训练仍是输入。本项目当前标签驱动目标不符合这个主协议，不能借该论文改称全链无梯度。

[AlphaEdit 的 ICLR 2025 官方记录](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html)和[官方 compute_z.py](https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py)显示：闭式权重写入之前，目标隐表示使用 Adam 与 loss.backward() 优化。因此应分别核算目标获取、编辑程序发现/求解、保持验证和运行采用的成本。

这些研究支持把结构化编辑作为 Cell 的适配机制之一。针对通用表示学习、持续长程信用分配和大规模 foundation model，当前证据仍不足以作出“直接全面替代 BP 且更快”的结论。

## 10. 距离原目标的具体剩余验收

| 环节 | 已有依据 | 尚须完成的独立验收 |
|---|---|---|
| 真实第三方轨迹 | 已有 session import、可见 JSONL/tool block 观测接口 | trusted host 的显式授权、持久 observation owner、保留/训练范围，以及真实用户路径的端到端记录 |
| 局部在线更新 | shared QR、精确批更新、当前候选区间包络 | 新的真实轨迹分布、相同输出质量及完整成本下的增量收益 |
| 持续 Circuit | 条件式跟踪界与读出漂移上界 | 实际状态域、共同收缩、reset 余量、B/D/V，以及完整 owner/代际接线 |
| 有用性评估 | 消费记录、paired gate、来源/暴露与成本合同 | 独立 fresh challenge 的真实来源、执行测量和保留任务结果 |
| Chain 持久化 | 90/90 native 资格与更紧物理表示 | 普通读取/追加 CPU 扩展性、实际部署与恢复工况 |
| main 移植 | 冻结源码和差分完整保留 | 原门槛被取消，实际为 0/124；当前不能计为通过或据此激活 |
| 新 foundation model | 专业 Cell 与路由、蒸馏的建设方向 | 共同表示、跨域迁移、长期保留、全新用户群及强基线上的规模曲线 |

相同输入和教师输出通常不能唯一确定教师的内部计算或权重。因此，应先用可观察行为建立可验证的专用能力，再检验这些能力通过共同表示与路由能否产生新的泛化。这个研究目标可以继续推进，但当前源码、证明和实测不能支持“所有 blocker 已闭合”或“已综合所有大模型长处”。
