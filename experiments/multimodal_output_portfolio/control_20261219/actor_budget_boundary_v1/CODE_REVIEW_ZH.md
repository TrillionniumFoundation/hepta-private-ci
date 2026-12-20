# Actor budget boundary V1 独立代码审阅

## 结论

已完成只读静态审阅，未发现必须修改才能冻结的代码或数学错误。审阅没有导入候选程序、执行边界枚举、运行 Torch、调用区间器、选择候选或生成媒体；本文件不能作为科学运行 PASS。实际 Python/Torch 身份、资源资格、完整尝试及获选模型验收仍须由冻结后的运行回执给出。

| 文件 | 字节数 | SHA256 |
| --- | ---: | --- |
| `boundary_proposals.py` | 4599 | `8ec5cc69b415e44dd19c4f4abb77e88936395460e1ccbeea8a495694cf683523` |
| `boundary_support.py` | 10657 | `b90658afb1bb3a9ebdc20727f6750d024619229b7586b15f4372a60d56f5ca5b` |
| `run_boundary.py` | 21770 | `7894ae0a4417ecb61bf169cc30f8559af18c4c623d04e879ebfd336d452e1271` |
| `prepare_assets.py` | 2890 | `dc4557347888f6b5b42bf543149820ded0ce78d9455c14bdce2cbf36be8f92a8` |
| `INPUT_CONTRACT.json` | 59139 | `34aa0d820be9c6f8ba677e422ab4e13e241c6f5e7cce3cb621ed00f82d28be97` |
| `PROTOCOL_ZH.md` | 9391 | `10b626da593fd1b105fdbc4f2ec71d4eb1a8a543c9c1de2ac3c7b39debdd4a1b` |
| `READINESS_ZH.md` | 3430 | `d585861849a4c6c9bde448a01bd6fc7bc21b0e4cdbfe39956b6944d7507570c4` |

四个 Python 文件的 AST、输入合同 JSON 均可解析。数学提案此前的独审见 `BOUNDARY_REVIEW_ZH.md`，SHA256 `e13145429b9b93e03ab440ad6446d3cf8b7dd67bc1d63dad6c4cf6863ad231c7`。

## 1. 固定原件和实际模型源码

审阅独立从两个原 ZIP 成员及 Git blob 只读取得全部 212 项资产，逐项核对长度和 SHA256，合计 29678175 bytes，全部相符。146 项 Git 来源资产的 blob 均出现在固定 `38a12d6bd2631c18ff9316236b129301fe766b10` 树内；其余按合同中的 ZIP 成员及固定 JSON 字段转换核对。这是现存字节与历史对象的绑定，不是对原视频来源、远端历史执行或 encoder 生产过程的独立认证。

六份原源码摘要全部相符。旧 `Policy.policy`、`Policy.linear` 与实际 `NeuralMedia` 对应方法的 AST 独立比较相等。对抽取 helper 及嵌套作用域做静态符号表分析，未发现未提供的全局依赖。旧 CLI、920 候选扫描和优化器没有被抽取执行；`legacy_model` 截断点在 `from_checkpoint` 之后，保留完整实际 loader、checkpoint、initial、policy、head、advance。

原 layout 确认共有 827123 个参数字，`policy_w` 是 offset 57088、440 bytes、shape `[5,22]`；`policy_b` 是 offset 57528、20 bytes、shape `[5]`。当前完整权重必须经原 loader 逐字 round trip。最终只允许五个预声明坐标中的零或一个 F32 字变化；其余权重由原字节拼接保留。参数盒和相对当前模型的平方距离 64 上限均有精确检查。

独立按 worker 使用的含末尾换行 canonical JSON 重算 `accepted.retained` 去除 identity 字段后的摘要，得到合同固定的 `c836a1be573d0fca8623ee02feaba025ad17cb27e0d7ecae7c19ef24e26cfca1`。最终功能 identity 的构造口径与原记录兼容，HOLD 的精确 identity 比较能够成立。

## 2. 训练与开发顺序

扫描前读取当前训练完整树、原训练底线参考树、当前完整权重、原接受决定及源码。已展开检查 `train/accepted.json` 对应的完整原 `decision.json`：其中 32 floor、CE、旧 B 质量字段均针对八个训练 context，没有开发评分或开发轨迹。因而没有因该文件在选择前读取而违反本轮开发读取顺序。合同中的开发 ID、摘要和历史存在性是冻结元数据；协议已经承认开发样本曾多次观察，不称其为独立最终测试。

候选仅由 64 个训练后继节点生成，顺序固定为 context、node、action、左右区间、nearest/lower/upper。每个名义槽都有记录，无中点、不可逆、超盒或重复完整 policy 均不扩展搜索。完整 `selection.json` 写入、flush、fsync 后，才调用开发 `cohort` 或读取开发媒体、状态和评分。开发结果不修改 best、参数、候选族或训练门。

开发完整 forward 不一致会使整次尝试 FAIL，这是所选实现的符合性验收；开发质量是否提高不参与 COMMIT 决策。失败时不会回退另一候选、重新搜索或把部分 best 当成接受结果。

## 3. 同一实际 count law 下的 CE 与原 32 floor

每个新的合法参数向量实际重放全部 72 个训练节点，重新得到 F32 概率、精确归一化概率和 Hamilton counts。根概率字及根计数逐 context 与当前原模型核对，理想零特征推导未替代实际验收。

`leaf_counts` 从九个节点构造 73 叶整数质量，每 context 总量 1024，八 context 总量 8192。`law_metrics` 在新叶质量下计算固定 payload 的条件质量/费用，并核对节点与叶 counts。CE 和 floor 缓存以同一 584 叶质量向量为 key，没有用旧 law 评价新候选。全五动作保底正质量使本实验的 73 叶支持固定，符合旧 `CachedIntervals` 的前提。

32 floor 由原 95899 模型给出，并先用其完整训练参考 law 复核全部精确等式；没有把当前均值设成新阈值。接受同时要求每项 floor 无容差及 `new.lower-old.upper > 2^-32`。原严格区间工具和 Q32 舍入误差预算保留；选择后还与原完整 `strict_batch/enclose` 输入、输出比较，并对最初当前模型直接复核严格改善。

## 4. 新 checkpoint 的完整 forward 与 I/O 兼容

非空获选编辑先保存为 `selected_unaccepted.f32le`，随后经原 loader 创建实际 `NeuralMedia`，用固定 bank 的 embedding、inputs、targets，对训练与开发各八 context 重新执行实际 memory-tree builder 和 codec。`worker.load_bank` 的 `train/eval` 分组及 16 项 CANDIDATES 顺序与合同吻合，目标只在完整公共树生成后进入评分。

预期树只修改实际重放所得概率字、归一化有理数、节点/叶 counts 和失败质量。`comparable_record` 仅忽略 bundle 路径名，保留其长度与摘要；其他完整树字段均比较。因此 state、persistent memory、head/payload digest、反馈、质量、费用、结构状态和路径不会被忽略。原 builder 保存并读回全部 payload bundle，不能用摘要代替 1216 个真实 payload occurrence。

`fresh_batch` 的 `out.write(name, bytes, cap)` 和 `out.json(name, value, cap)` 与新 `Output` 签名兼容。固定当前 16 个 payload bundle 最大 909264 bytes、总量 14545621 bytes；树 JSON 最大 100793 bytes。它们分别低于 4 MiB 文件上限和原 worker 的 196608-byte 树记录 cap。生成器固定意味着验收通过时 bundle 内容及大小不变；candidate counts/概率表示的改变仍受输出 cap 约束，超限会 FAIL，不会截断接受。

完整训练 CE 与 32 floor 再次验收，开发完整生成与已选 law 一致，固定 μ 内容与原记录相等，新模型 checkpoint 和 Torch RNG 不变，输入及执行源复读通过后，才写 retained 权重和 layout。HOLD 保留原功能 identity，并省略没有非空编辑时的额外完整媒体重跑。

## 5. 资源、失败保留和适用边界

账目上限与协议一致：1920 个名义槽、138528 次缓存节点 actor 重放、另 64 个 activation/softmax probe；非空编辑才增加 16 棵完整树、1216 个 head/codec occurrence。144 次额外完整 policy、16 次 initial、128 次 advance 可由固定 builder 的完整树结构核对，不能混入缓存重放计数。

运行器要求固定 Python 可执行文件、Torch 版本、实际至多 2 GiB memory cgroup 和至多一 CPU quota，再设置单核 affinity、Torch 线程及 CPU/file 限额。840 秒工作、900 秒发布、外部 960 秒硬截止是不同约束。已独立核对当前只读 probe `1a290e88efc-774e-a571` 的 RESULT 与 PROCESS_RECEIPT stdout 相同、正常退出 0、完整持久化：Python3.12.3 及可执行文件摘要、Torch2.14.1+cpu、2GiB/一CPU cgroup 均符合合同，model_forwards/training_steps 为 0。probe 的 inter-op 默认值是 24，不能声称它当时已经是 1；最终 runner 将 intra/inter-op 均设为 1、实际读回断言并记录。对此源码增量做逆替换后恢复前一审阅摘要，确认没有夹带其他逻辑变化。科学子进程仍会再次执行资格检查；本地无 Torch 环境没有因此被声明可以运行模型。

准备回执 `PREPARATION.json` 的 SHA256 `40c11e0c0441fae96334007c74cfdcfda81d40bc146d6821c13f2a44aadc5012` 已核对，complete 为 true、scientific_code_executed 为 false。另独立复读准备目录内全部 212 个复制文件，与固定合同逐项核同。资产复制和上述只读依赖 probe 均不是该边界训练的科学执行。

异常使结果不完整且不接受新模型，partial ledger 在发布余量内保留；正常退出 0、完整 RESULT/manifest 和 retained 身份是外部接收必要条件。硬终止可能来不及生成完整 manifest，应保留原任务及部分产物，不得把缓存 best 记成 COMMIT。准备器及 runner 的 Git 核同明确依赖外部 launcher，传入 SHA 字段本身不是自动证明。

本轮结果可以是完整验收的新 actor，也可以是有限家族 HOLD。开放区间族不覆盖所有孤立事件点；binary32 邻字不保证跨过真实边界；单坐标族不证明共享 actor 全域最优。固定生成器的 μ 内容未改善，旧严格 uniform B 仍为 false。协议及接受条件没有扩大这些范围。
