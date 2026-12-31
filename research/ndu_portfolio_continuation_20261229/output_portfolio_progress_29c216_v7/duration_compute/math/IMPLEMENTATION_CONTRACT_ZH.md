# 新 duration/compute 目标的精确实现合同

本合同仅登记新的固定有限参考实验。作者不调用任何候选、图生成、数学 producer/reader、H 或 Git；actual 为 null。根完成独立源审后才有权运行。旧 gamma=.8 的结果是方法修正依据，不是新目标资格。

## 数值入口

`dc_suite.produce(input_raw, physical_input_raw, emit, guard)`：只调用固定 13 次 `physical_model.build_graph`；每个图 564 节点/814 动作/104 Flow/146 Reset/416 原子。完整新 own 值、矩 JVP、q/psi reverse、费用 ledger 和名义分解全部写出。基点另有 optimal enclosure、hint 自身的 own 重算、beta=0 own 对照。全程的原字读取/输出由新本地 owner 提供。

`dcr_main.verify(input_raw, physical_input_raw, load, pins, guard)`：只消费完整保存数据，从真实原 primitive 字段重建图关系、所有动作 own-child 值关系、Q96 方端点、moment 与 reverse、两类费用及风险分解。禁止导入 builder/producer/kernel。它不调用 isqrt 或生成新根，返回候选资格与待最终 gate 的参数状态。

`dc_negatives.produce(read_raw, emit, guard)`：16 项输入固定在 `dc_registry.py`。沿路径复制完整原 JSON 树，绝不删未变字段、摘要替代或重复执行正例。每条变异都保存完整文件，字节与原件必须不同。缓存复用之前仍读取完整原件并核 SHA。

`dcr_negatives.verify(read_raw, pins, points, guard)`：独立由叶到根重建每个完整变异，再调用登记的正关系 verifier。成功须恰好出现本版预登记的 `EXACT_SAVED_JOIN` 与确切 path；别的异常、资源耗尽、无变化或错误门拒绝均不算成功。新 reader 必须先完成全部正例，随后完成全部负例，最后才可写参数 commit。

## 全部原件与预算

新输入 `FIXED_INPUTS.json` 与完整原物理输入 `PHYSICAL_INPUT.original.json` 分列。每 theta 有 GRAPH、CHARGES、OWN、MOMENT、REVERSE、DECOMPOSITION 六件，共 78 件；另 5 个基点控制文件、3 个初始输入/状态文件、5 个结尾报告、MATH_INDEX，共 92 个完整正原件。再加 16 个完整变异和 NEGATIVE_INDEX，总 109 个数学逻辑文件。

值表共 16 张/9024 行/13024 个动作记录，数学 G+ endpoint 3328 个（其中 beta0 208 个不造根）；正 beta 值根3120对，13个方向对再有312对，合3432个 Q96 根区间。KernelBudget 行/根帽4096，原分数8192位/根中间32768位保持。显式算术调用计数不包括 Python 内部指令，不能写成完整机器成本。

每个完整逻辑文件上限32MiB，所有数学完整写入累计256MiB、最多128逻辑件。写入前不可退款地预留逻辑字节与文件槽，物理输出连续分片≤3MiB、每片offset/bytes/SHA与wholeSHA都保留。即使失败partial也不退款。结构计数固定；硬帽不保证所有合法分数在这些资源内完成，超限必须完整保留已写前缀并失败，不能缩图、删候选或提高判定阈值。

本版每个点释放其完整图/值/方向对象后再进入下一个点。negative阶段仅按六种 base 原件缓存，并以完整原字重读验证；不重复 parse/deepcopy 整个未变树。reader 对正例逐点释放，对 negatives 仅保留登记基点输入，不运行原 producer。

## 同目标、状态与资格

所有新比较均使用 gamma=1，h=1/4，beta=1/2，compute P=1/2000，time price=1/1000。原 graph 内 gamma=.8 是完整物理父 metadata，不能进入效用计算。`dc_control` 仅借原 `q4_control.validate_graph` 验原物理结构；不调用其旧 action/evaluate/decomposition。

独立 reader 以原 `q4_read_graph` 保留全部来源/primitive 验算；新费用和值由 `dcr_control` 自己重算。价格/时长/预算原件不同于旧目标，旧 Q128 证书不在新验收输入内。

每个候选须自己的 own.lower 严格大于新 baseline.upper；最大 gain.lower、登记顺序破同值。没有严格候选则 HOLD_REFERENCE_STATE，完整12候选仍保存。通过 gate 的 commit 只更新新参考状态三 Fraction 和 generation，绝不写项目/foundation 模型权重。其实际资格另要求 producer/reader 两个完整 exit0、全部 stdout/stderr、原 source/input 前后同一、最终 root actual admission。

质量、compute fee、duration、time fee、risk cost 和总 NDU 都报告 before/after。目标改善不等于名义质量改善。离线全图研究 CPU 成本另由生命周期记录，绝不装作策略逐边 compute 计数或硬件校准。

## 有限证明边界

803/800 上界来自新的逐边费用归纳，不继承旧2007/2000。所有合法 state 至少留一单位 Stop 预算。常数保持/全域单调给值下界；不使用风险值大于均值。gamma1 共同终端平移等变；同 law 的空转比较还须可行策略嵌入和正概率/risk-support 严格性条件。无真实 decoder、无限期、BSDE、全参数最优或物理时间校准声明。
