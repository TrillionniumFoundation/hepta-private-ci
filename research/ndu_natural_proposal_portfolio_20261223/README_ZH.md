# a16 proposal 原件到完整 public-history portfolio：独立版本接线

## 状态与版本

本目录是 SOURCE_ONLY 的 V4 最终汇总序列化修复候选；数学协议保留 reconstructed v2 的原定义，各版执行状态按下述历史分节区分。已发表的 a16 独立审计器、b86 旧自然审计器、5eb typed-law、a237 posterior、59df driver、56f8 原件 driver、6f921 solver 与 32-step proposal 科学源码全部不改。候选没有被导入；合成资格、实际接线、神经前向或训练均未执行。

此前未发表的 18 模块草稿遭遇本地执行环境离线。旧 18 文件的身份清单保留；仅 a16_records.py、a16_driver.py、a16_evidence.py 的全文可按旧 SHA 恢复，其余文件由已发表来源重新显式移植或重建，使用真实的新 SHA。重建文本不冒充旧原件。history 中保留此边界，SOURCE_MANIFEST 只收录当前实际存在的文件。

## 为什么另立版本

旧 b86 的四轮正式训练记录与新 a16 的 initial / supervised / joint 记录不同。不能给新前缀改名、给旧 dataclass 填假的 complete PASS、替换旧全局模块或只借用旧审计结论。新目录使用自己的 ProposalSourceBinding、ProposalJointLaw、a16_posterior_types.PosteriorModel 和 ProposalFiniteModel 类型；加载器在单一进程中只准同一文件、同一 SHA 的类型实例。

七份来源的完整统一差分在 ports/，PORTING_MAP 同时绑定旧路径/字节/SHA、新文件身份和差分身份。四类改变分开列明：类型及 profile 命名；a16 原件/检查点准入；1/3/5 schedule；新的保全、完整解码和完成门。条件概率、奖励、物理流和固定 floor-count Bellman 数学沿用已审来源，完整差分仍须逐源审阅，不能用“移植”免除审查。

## 原件准入与完整 schedule

输入 spec 的完整 SHA 是外部参数，内部再绑定完整科学 ZIP、原 a16 审计目录及终态/manifest、原 config/build、真实独立审计外控源码、两次进程 receipt 和全部 stdout/stderr。进程 schema 固定 first-independent-proposal-process-original-v1，要求 exact int exit_code=0、无超时/自动重试；不虚构 returncode、source 或 terminal 顶层字段。原 controller 源码 SHA 为 cfb54f8745b7223fc200fd6f00575d86949f0359a88031e24989194f1321b35f。原 a16 完成门必须先通过，原 ZIP 的全部成员/CRC/hash 和 producer/source/checkpoint 来源再次绑定。

只读取该科学 ZIP 中已保存的训练原件，不打开真实自然 bank，不重新解码媒体、不执行模型或优化器。所有完整 checkpoint F32LE 原字和 layout 保留。原来 target-free 的实际运行只继承已封存执行证据；本次接线不能通过哈希独立重演这种运行语义。

完整分支必须恰为：

| mode / 原选择结果 | 必须保留并转换的 checkpoint |
|---|---|
| qualify-only | initial |
| capability-train，无 supervised 通过 | initial、supervised_08、supervised_32 |
| capability-train，有 supervised 通过 | initial、supervised_08、supervised_32、joint_01、joint_02 |

未选择的候选也全部转换。joint_02 的父状态是未提交的 joint_01；两次 joint 候选不被改成相互独立更新。每图固定原 train context 8..15、八棵原树；没有 eval 优化或模型重新选择。每个 checkpoint 重新从完整实际 public history 构造 posterior，绝不按初始的 group 数复用分组。

## 数学合同与范围

每棵树保留 82 occurrence states、45 条条件动作律、81 个条件 atom、73 个 terminal leaf 和 76 个 payload occurrence。八棵树完整保留 584 source leaves、648 条件 atoms，原 actor 叶质量总量 8192。后验是给定固定八个训练 context 的精确均匀先验；条件质量可以是 1/3、1/6 等一般有理数，并非 iid observation count 或重新量化成 Q32 概率。

actor 的输入只有完整可见 history 与 observation。context/target/隐含 innovation/posterior member 只在离线模型律与计分来源中保留，不能进入 actor。数学有限模型将中间 reward 设为零，在 terminal 一次记完整 G-fee，terminal continuation 为零。G=sum(q_m)/8+min(q_m)/2，费用按 depth 为 10/64、15/64、19/64。

当前目标是 eta=1、discount=1 的 terminal-only entropic CE。每图固定做两项请求：FREE CE，以及 hard completion failure=0。FREE 仍扣完整原 fee。“FREE”仅指未加额外质量/完成约束。无约束可见历史表的 count16 每动作至少 1，总和 16；一步线性指数价值的五个 floor simplex 极点均为一动作 count12、其余 count1，因而原 DP 不需要穷举全部 1365 行。所得自由 history-table 不保证由原共享神经参数实现。

只要任一正质量源 leaf 未完成，所有动作 positive floor 下 hard failure=0 不可行。completion 沿用原四个 decoder valid 且文本字节非空，不能等同语义正确或目标完全相符。一般递归 NDU、全模态模型全局最优、BP-free、端到端速度提升及耦合 modal/chance LP 优化均不在本候选的完成范围。

solver 使用精确 Fraction terminal reward；原科学 CE 使用其 Q32 序列化 reward。两者分别保存，不能把数值直接冒充同一个目标。单策略 reward 舍入的 CE 允许量是 2^-33，两个序列化策略差允许量是 2^-32；原 a16 严格接受门不因此被改写。

## 完整记录、容量与计时

原 3ca create-only retainer 不变：128 MiB、192 次文件写入尝试；正常前缀限制 120 MiB/176 次，余量用于最终化。有限余量不保证任意长异常或物理存储故障均可完整写入。成功必须同时有真实 process exit 0、完整 manifest、最终 terminal，以及没有 failure override；pending 内容中的 passed 不构成完成。

每图保存三个文件：八棵原树的完整字节容器；完整数学记录的无损压缩流；绑定/codec/计时记录。数学记录包含全部 typed laws、完整 posterior（包括私有 member）、完整原 actor 的 584 叶投影、有限模型、baseline 全 ledger/指数系数区间/CE，以及两固定请求的全部 proof、policy、metric 与 actor table。无字段删减、精度调整或只保存摘要。

codec 格式版本固定 a16-canonical-mathematical-json-zlib-v1、level=9；逻辑 JSON 是 sorted ASCII canonical 加一个最终 LF。逻辑和压缩字节分别记录长度/SHA；解压要求 EOF、无 unused_data、无尾随流、无重复字段或 JSON float，并重新核全部 canonical 字节。逻辑 64 MiB、压缩 12 MiB 上限。zlib 编译/运行版本如实记录；跨 zlib 版本压缩字节相同不作保证。

原件准入、数学构造/求解、canonicalization+compression+完整 roundtrip 和原件写入分别计时。数学阶段包括强制的 source postcheck；binding 文件本身写入及其后的 source postcheck 不在各图 clock 内，但保留在外层总 wall。不得用这些后处理时间声称原训练或端到端生成加速。

## 完成门与独立性边界

a16_gate 先重核完整输出 namespace/hash、全部 source 和原件前后身份，重新执行原 a16 完成门和来源准入，再完整解压数学记录。它使用同一冻结纯数学核心，从保存的八棵原树重建 typed laws、posterior 和 finite model，核全部原件字段；逐策略重算物理流、质量/fee/完成概率与差分，并检查保存的 minimum-failure Bellman 证据算术。

该完成门不重新调用 optimizer，不把已保存的 exp/log 外向区间重新证明，也不替代外部完整科学 artifact gate。它不是独立优化器证明，也不是尚未编写的新 profile 独立逐路径 reader。所有这些范围在结果中明确保存。

## 预定资格与调用

当前 QUALIFICATION_PROTOCOL 固定 19 个 stdlib 合成 case；前18项原定义保留：完整 1/3/5 分支；每 checkpoint fresh grouping 与非二进制后验；新类型/actor/private 边界；support/reward/费用非法情况；complete schedule/真实 receipt schema；完整压缩恢复/流篡改；保存 ledger 算术；输出目录与成功终态门。合成媒体/tree 算术真实执行时将使用已冻结 stdlib reader；outer archive/audit/runtime/full checkpoint 身份明确为 mock，不冒充真实 a16 PASS。actual driver 全准入与 CLI 未被该资格重新执行。V4 第19项覆盖下述生产 RESULT 精确分数写入；V4 资格当前尚未执行。

经发布、源审及单次执行 GO 后，实际 driver 的接口为：

```text
python -B a16_driver.py --inputs INPUT_SPEC.json --inputs-sha256 SHA --source-manifest-sha256 SHA --output NEW_PRIVATE_DIRECTORY
python -B a16_gate.py --output PRIVATE_DIRECTORY --source-manifest-sha256 SHA --inputs-sha256 SHA --terminal-sha256 SHA --original-process-exit-code 0
```

所有输入输出必须按明确新目录和外部 SHA 准入，禁止覆盖、resume、缺图时静默继续或根据结果改变 solver/约束。

## V3：UTF-8 字节长度准入修正（未执行资格）

已发表 V2 的完整 23b736d284c7d558e04b2a4749d38e54f29240c00edaab8aa9860c2faac59764 原件保留不改。本版只把 a16_sources.py 中旧 qualify_codec_tree.py 辅助源码的长度 pin 从 14049 改为 14054；前者误用了 Unicode 字符数，原文含两个“界”和一个“é”。原始 UTF-8 SHA256 仍为 dfc6cce19345be9d8041cac270210daeee0910ebdeb3690e1435d90474473d2f，Git blob 为 ee2c9c352bf0c3514b48cd4c496a39cabc94710c。七份数学 port、各项算法、协议、资格用例、阈值与容量上限均不变；本修订未 import 候选、未执行资格或读取实际自然质量。完整逐行差分与旧/新文件身份另行保留，不用本版本覆盖旧 V2。

## V4：保留首轮实际失败，修正最终汇总序列化

前代 bb557c6ff97394998647c44324e3f22f744a858cfcba8a8869d33d46ba778b6a 的首次实际运行真实 exit 1。其首包 SHA256 为 562587be666ef46b4afbde410553d29940a74c2fd8dee54c0e6b3345f4d63cee，251 成员、30,509,358 原始字节完整保留。异常是最终 RESULT 写入调用继承普通 JSON 编码器，无法编码 graphs[0].baseline_ce_interval[0] 的 Fraction；不是改动质量阈值或求解定义后才出现的拒绝。

五张图、40 棵原树和十份求解记录已保存，但 RESULT/终结标记没有完成，独立 gate 没有启动。因此首轮仍是失败，不能把记录的五图运算进度当作五图已独立通过。所有前后 source/原件身份仍保持一致；新版本不覆盖这些原件，也不回写旧18项资格的范围。

生产修复仅把最终 RESULT 交给同一 a16_model_types.canonical，以原有 [分子字符串, 分母字符串] 表示精确分数，再由原 PrivateOutput.write 保全。很小的 preserve_result 函数由实际 driver 和新增资格共同调用。模型、后验、物理流、求解器、gate、阈值及所有既有数学源码不改。

旧18项资格生成了包含 Fraction 的真实合成 summaries，但没有将它们送入实际 driver 的最终 RESULT 写入点；旧 completion fixture 也没有 graphs。新增第19项直接使用现有五图合成 convert_all 返回值，先保留旧普通编码器的 TypeError，再调用同一生产写入函数，逐字段核全部精确分数、每图原 BINDING summary、完整真实写入记录以及未改动 completion 接口。其 completion 元数据和进程退出参数仍是明确的合成 fixture，不能称为实际完整 CLI/原包准入验证。

新案例自身不再调用优化器；若之后批准执行完整19项 suite，仍会运行前18项定义的合成数学，不能把新运行描述为只运行一个案例。当前 V4 只有源码准备/AST/字节核验，新资格与新实际运行均未执行。须另行冻结新来源和控制，再由根节点明确授权。
