# 既有四格 RSI 研究消费者的独立审阅

日期：2026-12-29。固定来源：`4c70ce172c273b4acd582653c9253a76ae28609f`。

审阅目录：[improver_identifiability](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4c70ce172c273b4acd582653c9253a76ae28609f/research/cell_rsi_audit_20261228/improver_identifiability)。本次没有修改其中任何源码、冻结记录或历史回执。

## 结论

该目录可以作为**条件性研究判断消费者**整合到主线。未发现一般线性 contrast 范围、候选级错误预算、固定样本 Hoeffding 界或向外舍入实现的实质错误。既有协议已经处理了多数常见误用，不能把这些已明示条件再次报告成新漏洞。

本轮新设计文稿已统一其约定：`00/01/10/11` 为父代优先、改进器次之；全局第 k 次最终检验使用 `alpha*w/[k*(k+1)]`；普通两格差与四格交互按实际效用范围分别计算；区分 `fixed_offspring_tasks` 与 `improver_episodes`。没有另建冲突的统计协议。

## 实际核查范围

完整读取了 admission、PROTOCOL、THEORY、README、VALIDITY_ADDENDUM、INDEPENDENT_REVIEW、FORMAT_EXAMPLE、counterexamples、metric_bias_check、METRIC_BIAS、CHECK_PLAN、SOURCE_FREEZE 和 verify_evidence。其余被引用的历史源码与报告按公开清单核对字节、Git blob 和摘要，没有把身份核验称为对所有历史实验的语义复审。

从固定提交取回 57 个公开文件，总计 **333,995 字节**。保留原仓库相对目录后运行原 `verify_evidence.py`：**通过**，其中 56 个清单条目加清单本身构成完整包。它检查公开清单、来源、冻结记录、历史标准输出/错误输出及 CLI 回执的一致性。

另外独立执行有限数学与 schema 检查：8 组案例、96 个线性 contrast 顶点、255 个条件均值节点、12 个拒绝案例全部通过；指数 root-cost 的两原子方向反转计算也通过。执行中没有随机抽样、模型调用、训练、原生内核运行或新增自然任务样本。新结果保存在本目录的 `improver_consumer_review/`，与旧 `run_1` 分开。

## 逐项判断

| 项目 | 已验证事实 | 审阅判断 |
|---|---|---|
| 候选次数错误预算 | `delta=alpha*w/[k(k+1)]`，family 权重为正且总和不超过 1；理论对全局 k、失败和跨分支检验作了规定 | 公式正确。消费者无状态，k 的唯一分配和全部尝试记录由既有 owner/ledger 保证 |
| 匹配父代 | 每臂按首位索引匹配顶层 parent，按次位索引匹配 improver；训练资料、预算与目标 law 都检查一致性 | 已有字符串/值一致性检查；冻结内容、实际隔离与真实执行需运行记录绑定 |
| 四格范围 | `contrast_bounds` 按系数正负选择端点；效用含成本时先扩展单格范围 | 正确。单格 `[0,1]` 时 interaction 为 `[-2,2]`；单格 `[-1,1]` 时为 `[-4,4]` |
| 未知成本 | 每个声明成本必须 `status=measured`，不能缺项；超界及负权重被拒绝；至少一个成本权重为正 | 已有正确拒绝行为。实际范围与未声明外部成本完整性仍需宿主核实 |
| holdout 自适应 | 拒绝同请求内及已用列表内的重复 final batch；协议冻结 family、权重、门槛及样本数 | 已处理点态界的复用问题；换一个 ID 不能证明换了数据。不能把这点当作算术公式错误 |
| 独立单位 | improver episodes 禁止全局复用 improvement run；fixed offspring 模式要求四个产物的绑定跨块不变 | 正确区分训练过程重复与同一产物的多任务测试；真实相关簇仍由采样流程决定 |
| 指标对象 | METRIC_BIAS 区分有限样本 root-cost 日志均值与总体指数 root-risk | 方向反转例正确；接入日志时须保持该区分或加入内层有效界 |
| 采用语义 | 输出始终 `adoption_authority=false`、`rsi_established=false` | 任意单项 `supported_given_assumptions` 不能直接成为生产采用开关 |

## 发现的输入类型加固点

实测两类输入仍可产生条件性算术结果：

1. 顶层 `parent_ids=[null,null]` 且各臂 `parent_id=null`，值一致性检查通过。
2. 各臂 `child_frozen_id=true`，布尔真值通过非空检查。

这是非空字符串/标识类型验证不足。它不改变数学界，也没有赋予采用权限。本轮已新增 `tools/hcsn/improver_identifiability/evaluate.py` 作为当前入口，拒绝上述类型并约束身份为 1–256 个 UTF-8 字节、无首尾空白的字符串；全部统计计算委托原消费者。即使补足类型检查，实际身份、冻结顺序与独立性仍不能由字符串本身证明。旧消费者原件、冻结和历史回执保持不变。

本轮也直接核对：同一合法请求调用两次，返回完全相同的条件结果。这符合消费者无状态的设计，说明生产整合必须在既有全局账本上以一次事务分配 k、登记协议及最终数据使用。不能新增一个与原账本并行、自行重置的计数器。

## 最小整合集与历史保存

**推荐整合整个 333,995 字节公开包，保持原路径和原字节。** 它是现有清单和 verifier 所定义的最小自包含证据包；只拣 admission 和几个 Markdown 会破坏冻结引用、历史回执及原验证器的完整性检查。57 个文件的容量小于常见单张图，不需要为压缩文件数放弃来源可核查性。

必须保留：

- `admission.py`、THEORY、PROTOCOL、VALIDITY_ADDENDUM 和原独立审阅。
- SOURCE_FREEZE、SOURCE_REFERENCES、SOURCE_REVIEW、CHECK_PLAN 及其引用的 `reference/` 原文。
- `counterexamples.py`、旧 `run_1/`、RUN_RECEIPT 和原 stdout/stderr。
- METRIC_BIAS 的源码、说明、冻结、结果和回执。
- ENTRYPOINTS、ENTRYPOINT_REFERENCES 及 `entrypoint_sources/` 快照。
- 两份 FORMAT_EXAMPLE、CLI 原始回执、PUBLIC_FILES 和 `verify_evidence.py`。

新整合说明、新重算结果及未来真实实验放在原冻结包之外。主线入口引用该唯一消费者，明确它返回研究判断；不能因目录名含 RSI 或 fixture 能被读取就标记 RSI 完成。

本轮已按上述方案复制完整包，并在新入口目录增加 `SOURCE_IMPORT.json`，逐项记录 57 个来源 Git blob、字节数及 SHA256。新入口的 5 项集成测试通过，包括全部身份位置的坏类型、固定数组长度、UTF-8 字节边界、null 父代/布尔 child、未知成本及复用 final batch 的拒绝。普通 Python 与 `-O` 对合法旧 fixture 产生逐字相同的历史输出；原 evidence verifier 在导入后的路径再次通过。新测试日志为 `improver_consumer_review/WRAPPER_TEST_RESULT.json`，没有写入或改写旧执行记录。

## 尚需真实接线的部分

1. 现有 owner/ledger 事务化保存全局 k、完整协议头、不可变父代/改进器与最终数据批次；消除并发分支重复分配和故障重试重置。
2. 四格真实执行记录绑定 typed kernel/encoder、参数快照、可见记忆、provider 版本、训练资料及预算；记录真实失败和实际总成本。
3. 独立评价端提供任务/簇来源与未泄漏条件；按目标选择 fixed offspring 或重新训练的 improver episodes。
4. 晋级策略在反馈前固定两个简单效应的改善/非劣门槛、功能保持条件和全部比较预算；interaction 作为单独研究量。
5. 若主张系统递归改进自身，另提供 A1 由系统生成的谱系和跨父代新任务结果。手工改进器、有限反例和格式样例均不代替这些事实。

这些是把已有研究消费者接入生产闭环的工作，不构成对已通过数学部分的否定。

## 原子发布修复与追加复核

先前 5 项输入/数学集成测试保留原记录。独立审阅随后复现合法输入在 `RLIMIT_FSIZE=128` 下写盘失败后遗留 128-byte 截断最终 JSON。新入口改为同目录临时文件完整写入、flush/fsync 并关闭，再以 `os.link` 不覆盖发布；失败清理临时文件。追加后 7 项集成测试通过，独立审阅者另跑受限写与既有输出保护两项，2/2 通过。实际受限写回归返回 73、EFBIG=27，最终路径不存在且临时目录为空。记录见 [WRAPPER_ATOMIC_TEST_RESULT.json](improver_consumer_review/WRAPPER_ATOMIC_TEST_RESULT.json)。该保证针对最终路径不暴露部分 JSON，不构成目录掉电持久性或身份真实性保证。
