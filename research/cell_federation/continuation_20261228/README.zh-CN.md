# 去中心化 Cell 学习：持续推进与验收状态

本文接续 [2026-12-27 总审计](../AUDIT.zh-CN.md)，记录本轮证明、实际执行、失败、修复及未完成验收。版本盘点固定在 2026-12-28 00:44（America/New_York，05:44 UTC）；精确身份见 [SNAPSHOT.json](SNAPSHOT.json)。这是持续工作的状态快照，不能据此认定已经完成 20 小时或关闭全部研究问题。

## 一、结论和实现路线

**可以实现获准的可见 Agent 轨迹进入本地 Cell，经局部更新、独立评估和版本采用，再参与可组合 Circuit 的系统。** 本轮把部分理论约束接到真实原生执行和 owner 生命周期，并修复实际入口暴露的缺口。

用户增加提供潜在的数据、任务覆盖和计算资源。形成更强的 foundation model，还需要新增贡献具有互补信息、Cell 学会可迁移表示，并在独立任务上证明净增益。重复轨迹、同源别名、冲突教师及通信开销，都可能使节点增加而质量不升。链上记录、局部收缩和数值执行通过各自解决不同问题。

实现顺序为：在获准可见边界收集任务、动作和真实 outcome；绑定用途、来源、任务簇、版本、成本与撤回；通过版本化 encoder/stem 更新局部读出和算子；冻结候选并检验独立任务；经 parent/generation 原子采用；由后续请求消费；最后对去重后的净效用记账。互补专长进入稀疏 Circuit，共享表示和长期记忆继续学习。

轨迹学习不要求访问教师内部推理。不同 tokenizer 的 logits、不同坐标的权重和不同用途的统计，必须经过明确接口转换。

## 二、最新仓库状态与覆盖

| 仓库 | 实际 main | 全量远端分支枚举 | main 跟踪路径 |
| --- | --- | ---: | ---: |
| hepta-private-ci | a09f6a410113eea200c5d4651d1c61d8dc7e0fea | 5,945 | 22,068 |
| Trillionnium-Chain | 660e56ddb933c9a30740599d86ea932d07dc6f5e | 439 | 41,872 |

原始 ls-remote、ls-tree、退出状态和摘要保存在 [ROOT_EVIDENCE.zip](ROOT_EVIDENCE.zip)，身份见 [MANIFEST.json](MANIFEST.json)。这是完整引用和所选主树枚举；语义审阅集中于本任务相关研究和运行路径，没有把枚举等同于逐行审查全部历史分支。

Hepta 最新 main 增加一个提交、七个文件，唯一运行时代码变化是 native 返回前缀留存。本轮读取七份完整原件并核对原归档 149 项绑定。研究分支还有读取上限和路径身份修复，整合保留了后续修复。见 [a09f6a41 增量审计](../main_increment_a09f6a41/README.md)。

工作发布到已有研究分支和草稿 PR：[Hepta #8823](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8823)、[Chain #1120](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1120)。本快照保存当时已确认远端 head 和本地整合 head；普通推送另存实际回执。研究发布不代表 main 合并或生产采用。

## 三、运行闭环与实际修复

canonical owner 已在同一 writer mutex 下检查 parent、完成采用并处理 Decision。旧持有对象不能绕过代际检查执行旧模型。历史 ACK 保持原记录身份，不重新签名或追加为新贡献。

G2 完整 gate 为 **503 通过、6 跳过**。G3 三 crate gate 为 **571 通过、6 跳过**；随后 resident 修复的 agentd gate 为 **338 通过、6 跳过**。这些范围重叠，不能相加成 909 个不同测试。root 按完整 bindings 核对 294 个最终源文件和合计 210 项原始证据。

受控真实执行观察到 generation 1 的旧结果 17，切换为 generation 2 的 Q32 值 4,294,967,296；下一次 canonical 请求实际物理执行一次。两个客户端并发 CAS 只有一个采用成功，另一个取得 stale 拒绝。它证明该路径的采用与消费连接，尚未证明独立用户收益。

原代码在“不覆盖该 Cell”的请求后丢失 resident，导致下一次被覆盖请求错误返回 model is not resident。修复仅对精确 UnsupportedCell 错误恢复 resident，且发生在来源、数据集、账本和 registry 检查之后。未覆盖请求 typed 拒绝，下一次被覆盖请求正常消费；owner Arc、revision、generation、模型、资格、handoff 和 journal 均未被拒绝请求改写。

真实撤销 Replay grant 的对照仍返回 SourceAccessDenied 并清除 resident，下一次请求仍被拒绝。原始失败和最小修复均保留。见 [G3 回执](../../cell_runtime_continuation_20261227/canonical_policy_handoff_receipt/FINAL_RECEIPT.json)和 [resident 修复](../../cell_runtime_continuation_20261227/policy_resident_refusal_receipt/FINAL_RECEIPT.json)。

G4 正在处理原始有效期问题：已有两秒外层 timeout，但原有效期只有 1.2 秒的两个入口，等到约 2.002–2.003 秒才得到通用 read timeout。应更早按原授权或 durable deadline 拒绝。原失败未造成采用、journal 写入或学习状态改变。

G4 新测试又实际发现 deadline 属于 objective semantic digest，必须在 host、签名和 owner 初始化之前固定。后改 deadline 的样本不能被当作同一 objective 正向通过；原 339 通过、1 失败、6 跳过的 gate 和较早有限范围结果均保留。修复还需检查返回后的原时钟，不能刷新签名或延后 deadline。此快照不把开发中的 G4 计作完成。

普通 provider 配置、真实参数授权、持久 owner 恢复和独立用户入口仍需端到端验收。当前受控 provider 与 DENY_ALL 范围的证据没有开放生产权限。

## 四、Circuit 的共同收缩与持续编辑条件

所有映射须共享同一完整状态域和加权最大范数，联合 mixed-read 增益上界为 \(\alpha<1\)。状态依赖路由必须把概率变化也计入增益；单个 Cell 收缩不足以推出整体收缩。[状态路由推导](../hcsn_state_router/BOUND.md)给出联合界，保留低温 softmax 和 hard top-1 反例。

本轮 \(\gamma=1/4,\tau=1\) 的合同采用 \(\alpha=27/32\)，物理舍入项 \(\varepsilon=5/(4Q)\)，\(Q=2^{24}\)。令 \(H\) 为更新覆盖窗口、\(D\) 为状态延迟、\(P\) 为完整参数版本延迟、\(\nu\) 为相邻逻辑映射全域漂移，充分稳态界为

\[
\bar E=\frac{(H+\alpha D)\nu/(1-\alpha)+P\nu+\varepsilon}{1-\alpha}.
\]

有限时间另保留初始误差项。目标为 \(E\) 时，可使用充分预算

\[
\nu\le\frac{(1-\alpha)^2E-(1-\alpha)\varepsilon}
{H+\alpha D+P(1-\alpha)}.
\]

共同域不变性、分子非负、真实舍入界和实际覆盖/延迟都须验证。这是所声明动力系统工作点的跟踪界，不是任务或 NDU 最优证明。

## 五、真实原生 Circuit 续跑与完整成本

原五 case suite 的第一条 serial reference 已完成数值轨迹，却因 1,111,113 字节语义控制文件超过原 1 MiB 上限而失败，剩余四项未执行。原 suite 始终保持 failed。

修复将完整逻辑对象分片：每片最多 128 KiB、索引最多 1 MiB、总数据最多 32 MiB。原 EVENTS 恢复出旧 reference 的 644 个对象，只做数据投影核对，没有重跑旧 Cell、指数函数或 native。然后按独立冻结协议执行剩余四项：

| Case | 已发布转移 | Cell pair 更新 | 实际 native 标量返回 | 完整语义条目 |
| --- | ---: | ---: | ---: | ---: |
| 整数参考 atomic batch | 128 | 256 | 0 | 388 |
| native serial | 256 | 256 | 512 | 644 |
| native atomic batch | 128 | 256 | 512 | 388 |
| 独立 unavailable-worker probe | 0 | 1 已返回、未发布 | 2 | 1 |

旧 serial reference 与 native serial、新 batch reference 与 native batch 的完整逻辑对象分别相等。主路径 **1,024** 次 native，故障控制另 **2** 次，均保留实际参数、返回前缀和事件对应。每个主 Cell 更新 64 次，64 次非零编辑按冻结日程手动加入。

serial 最终实际误差包络上界约 \(1.34855\times10^{-6}\)，理论包络约 \(0.04576077\)；batch 分别约 \(1.40816\times10^{-6}\) 与 \(0.03422340\)。这些是不同包络对象，不能互称精确固定点误差。

故障控制中第一个 worker 真实返回两次 scalar，第二个在 FFI 前抛出不可用异常。原 state、clock、active/staged 参数和完整 histories 保留，只增加 poison；重试在新 backend 请求前拒绝。该控制不是 native trap 测试。

完整续跑墙钟 **16,244,089,693 ns**；四个 child 加日志分别约 4.275、5.527、4.976、0.317 秒。child user/system CPU 合计约 10.569/0.760 秒。阶段、worker、日志和外层计时重叠，不能直接相加。剩余 host 局部 evaluator 计数为 3,072 固定点、256 reference、768 独立 expected，共 4,096；其他算术和存储由时间口径记录。

root 核对外层 167、Linux 124、原失败包 160 项内容绑定，44 个冻结源码与 Git 一致；逐条核对事件链和全部 1,026 次 native 参数/返回，再比较完整语义对象。首次只读回读器误把完整快照字段当布尔值而退出；修正解析后通过，原错误和两版脚本保留，实验未重跑。

见 [续跑证据](../hcsn_state_router/evidence/hybrid-continuation-v1/README.md)。现有 atomic batch 是两次计算顺序完成后一次发布，尚未证明物理并发或训练加速。真实双进程、自然工作区间重叠和缺失/重复/超时控制已另行注册，完整实现与实际资格仍待验收。

## 六、Cell 生长：函数空间路径和调度预算

[Cell birth 推导](../cell_birth/THEORY.md)采用共同有限或可数乘积空间。旧映射 \(U\) 和目标映射 \(V\) 共享 \(\alpha<1\) 的联合 mixed-read 增益，外部行门 \(g_i\in[0,1]\) 定义

\[
\Phi_g(x)_i=(1-g_i)U_i(x)+g_iV_i(x).
\]

门不读取当前状态时，该路径保持共同收缩界与凸域不变性。若第 \(i\) 行两端的全域差为 \(D_i\)，门变化的漂移不超过 \(\max_iD_i|\Delta g_i|\)，固定点漂移不超过该值除以 \(1-\alpha\)。状态依赖门需要额外的 \(D_i\operatorname{Lip}(g_i)\) 项。

权重线性插值没有同样保证。本轮精确反例的权重中点增益为 \(4225/1024>1\)，相同端点的函数中点增益为 \(1/4\)。

实际有限资格保存 441 个向量、81 个成对漂移比较、25 个矩阵、400 个缓存比较及 1,503 条原始日志。九次精确线性解与所有整数/有理数检查通过；native、外部模型、owner 采用调用均为零。见 [精确资格原件](../cell_birth/evidence/exact-v1/README.md)。

新行一旦不再是固定 anchor，就须开始调度覆盖，即使它变成另一条常数函数。退休须满足实际当前版本已回到 anchor、存储状态已复位、依赖已解除、旧 reader 已结束；参数标记为常数不足以释放资源。

串行时通常 \(H=N\)，每轮真实更新 \(B\) 个有效 Cell 时理想覆盖为 \(\lceil N/B\rceil\)。增益界不随维数显式恶化，不代表固定资源能无限扩容。动态 owner、真实并发、网络延迟及 birth/retire 接线仍需完成。

## 七、HIA 的实际收益与验证范围

第二次独立注册的 machine plan 修复第一版对齐产生的未归属 padding。Core 保持同一固定有界整数算子；原 image、完整 guards、四份验证回执和输入输出均保留。

| 指标 | baseline | candidate |
| --- | ---: | ---: |
| text 字节 | 475 | 405 |
| stack frame 字节 | 208 | 128 |
| 最大建模 stack 字节 | 288 | 208 |
| 解码指令数 | 83 | 93 |
| 执行模型 steps | 87 | 97 |

430 个冻结输入中，每臂 420 个返回、10 个 abort。三个计时轮和一个预热轮由完整 child 报告导出每臂 1,690 次、共 3,380 次调用；它不是逐次 native journal。原回执选用的观测为 2,440,495 ns 与 2,429,449 ns，约 0.4526% 差异；服务结论为 inconclusive、adopted=false、benefit=false。

验证只覆盖指定无环单函数标量整数 Core 及声明的 ABI、调用者 stack、loader/libc、机器模型假设，没有建立全语言或全硬件安全定理。完整账本保留 6,069 项，仅 7 项明确归属此次 context。外部模型/搜索完整成本仍未知，不能把未归属历史账本算成此次费用或收益。

见 [第二次尝试完整证据](../hia_mixer4/pair_numerator/agent_plan/attempt_02/evidence/README.md)。HIA 的实际作用是明确数值语义、稳定 ABI、可检查的 machine plan 和 typed 接口；表示、信用分配及任务价值仍由模型和数据解决。

## 八、PoUW 与 Chain 的实际状态

同源闭包和去重可以阻止把一个获胜记录复制为多个别名以增加贡献权重。数值相同也不意味着同一任务，独立单位须绑定真实来源。[顺序效用协议](../sequential_utility/README.zh-CN.md)给出全局条件零假设下的 anytime e-process 和风险分配，并保留 future betting、相关别名造成错误通过的反例。

其保证依赖真实、统一的全局历史与风险预算分配。多个 owner 各自把同一预算当成新额度，或把相关来源当独立样本，本地算术无法自动修正。净效用还须扣除学习、验证、通信、采用和使用的完整成本。

Chain 的实际失败须分别记录：

- C17 原四秒窗口、原确认深度门：四个无压力 baseline 通过，四个对应压力条件未达到目标，其中三份末次回读为 PUBLIC_REQUEST_DEADLINE。scenario 即使退出 0，finite target 仍为 false；fresh 测试断言失败也保留。
- C18 两个新增费用模式作业：Host 入口要求 source.json，workflow 写 source-before.json，native 启动前即失败。两条 native execution 均为 false，不是新增四秒性能观测。

C19 最小修复纠正交接文件名，并通过实际 Host CLI 和真实 Git fixture 走到受控 sudo 效果边界。原七项加新增四项，共 11 通过、0 跳过。旧文件名、缺失来源、错 commit、改变 tracked source 均应提前拒绝。本地 source S=a60e694d53e6235fe540635f08f9033a3e4f2d82 及其直接两文件 metadata 子提交 C=9ba0a3103fa9459869c774d0821e5491d46ab20d 已完成。V19 26、boundary 67、原 source integrity 43 项控制通过；source-only 发布被原 gate 正确拒绝。root 核对全部八条 source diff、十三条新 receipt、677 条未变记录、68 个旧 package、12 份原始日志及五组最终 gate。普通快进发布已进入执行，原窗口远端 native CI 仍须独立验收。本快照不会用本地入口控制替代远端时限结果。

普通工程审查保留窗口、配额、来源合同和失败原件；结构 preflight、单例业务或可回读日志不能升级成网络整体资格，链的存在也不等于训练有用。

## 九、权重编辑替代 BP 的可证明范围

固定表示上的二次局部目标可由 \((G+\Lambda)W=H+\eta\) 求解。同坐标、同目标、无重叠来源时，未正则化统计可合并，再只加入一次共同 prior。这可以减少重复遍历和不必要的跨层反传。

encoder、状态或长程依赖本身需要学习时，该局部闭式问题不等价于 foundation 训练。保护方向张满有限表示空间后，要求全部旧方向严格不变的编辑只能为零；须增加有效表示、区分冲突上下文或采用明确保持预算。

主源支持的适用范围：

- [DAgger，AISTATS 2011](https://proceedings.mlr.press/v15/ross11a.html)：策略改变访问分布后，仅观看旧轨迹存在覆盖问题。
- [FedDF，NeurIPS 2020](https://proceedings.neurips.cc/paper/2020/hash/18df51b97ccd68128e994804f3eccc87-Abstract.html)：异构模型可用输出蒸馏，原任务并不代替长程 Agent 资格。
- [EMMET，EMNLP 2024](https://aclanthology.org/2024.findings-emnlp.903/)：关联写入与保持约束适用于局部可解模块。
- [M-ORE，ICML 2026 全文](https://arxiv.org/html/2605.20273v1)：编辑式含梯度，附录额外开销排除 forward/backward，不能称完整训练无 BP。
- [StableEdit](https://proceedings.mlr.press/v306/ma26f.html) 和 [Labyrinth and Thread，ICML 2026](https://proceedings.mlr.press/v306/wang26ki.html)：有助于研究顺序编辑稳定性和历史约束。
- [ALTER 作者项目](https://lzrbit.github.io/ALTER/)：无梯度修复在先行 gradient LoRA 学习后发生，局部 CPU 编辑时间不含前置训练和 rollout。

原质量负结果继续保留：RSI 三档预测差于 persistence；已测 compact 完整 step 慢于 analytic；受控 router 低于 pooled。新数值资格不改写这些结果。[原审计](../AUDIT.zh-CN.md)保存来源、质量和成本口径。

训练优势须冻结任务、数据、保持要求和同等质量门，对 encoder、教师、目标构造、统计、求解、验证、传输、采用及后续使用的全流程计时，同时报告内存和失效成本。本轮没有支持“全面替代 BP 获得总训练时间优势”的证据。

## 十、剩余 blocker 与验收出口

| Blocker | 本轮推进 | 闭合仍需的实测或证明 |
| --- | --- | --- |
| 普通轨迹入口 | 可见来源与 canonical 受控请求接线 | 普通用户授权采集、outcome、撤回、版本及全成本 |
| 采用与真实消费 | CAS、旧对象拒绝、generation 2 消费、resident 修复 | 原始有效期、普通 provider、持久 owner 恢复 |
| 自适应 Circuit | 联合路由界、延迟/漂移预算、真实 native 续跑 | 真双 worker、动态调度、独立任务净收益 |
| 生长与退休 | 共同空间函数门、精确资格、容量预算 | 生命周期与真实 histories/readers/资源原子连接 |
| 原生学习 | 固定 Q24 算子、局部统计、machine plan | 运输、prior、solve、quantization 的同语义 native 链 |
| 多教师互补 | 全反馈/部分反馈选择条件和反例 | 真实分配概率、条件覆盖、未参与设计的任务 |
| PoUW | 来源闭包、去重、顺序风险及净效用合同 | 独立参与者、统一预算、真实净收益 |
| Chain 服务 | 原失败保留、source 交接修复 | 严格 source/metadata 发布及原窗口远端 native CI |
| Foundation | 两状态 stem 接口、直接赋权数值功能 | 新表示、跨模态、长程信用、保持、泛化与规模质量 |
| BP 总体替代 | 固定表示局部可解性 | 同质量全流程成本优势及跨任务复现 |

各项只在实际验收范围内标记完成。未闭合项继续作为开发和研究对象；不以延长空转时长、重复已通过轨迹或修改门槛替代验收。
