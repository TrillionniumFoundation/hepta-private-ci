# main e0631b0 增量独立审计

## 结论与精确范围

本次覆盖 main 从 66c444b053b10aacdb79e3ad444b78071cf644cf 到 e0631b0eb29d2a8204b97813246a7e563b748226 的全部 **111 个路径：109 新增、2 修改**，全部位于 research/wsp_continuation_20261225_3b67/。新增 Python/HIA、证明、行为协议、结果和发布来源已审阅；相同 blob 的继承源码只核身份，不重复运行。111 个 head blob 和两个 modified base blob 均按真实 Git blob 算法核验，原 UTF-8 字节已保存。

在材料声明的范围内，未发现需要否定已保留成功结果的数学或调用证据矛盾。可以按 MERGE_PLAN.json 集成研究材料，但须保留两个实际边界：

1. ACT2 捕获器存在“实际返回后、验证及完整循环之前尚未持久保存”的故障前缀缺口。已成功的 72 次实际捕获及 888 个 Core/native 观测仍是有效的固定案例证据；不证明失败时所有已返回数组均可恢复。
2. 上游总报告 §5.1 仍保留“原预算是保存 F64 的精确值”的旧句。这个精确分数来自对保存输入的运算，不能说成一个单一 F64 字。合并时必须保留本分支此前独立修正的文案，不能用上游整份报告覆盖。

此次没有 import 原研究模块、模型/训练、LP/DP、HIA、native、旧资格、旧 capture 或私有数据重放。只做完整文本读取、AST 解析、字节/清单核验和已公开保存值的整数/有理数一致性读回。该结论限本固定增量，不声称当前所有分支已审完或全部 blocker 已闭合。

## 1. 实际读取与证据层次

IMMUTABLE_INVENTORY.json 列出全部路径、Git blob、SHA256、字节数、行数与状态；MODIFIED_TEXT_DELTA.patch 保存两份总说明相对固定 base 的真实增量。

| 项目 | 实际覆盖 |
|---|---:|
| head 文件 / base 文件 | 111 / 2 |
| head 原文总字节 | 2,363,295 |
| Python AST 解析，仅静态 | 22 |
| 完整 JSON/JSONL 解析 | 57 |
| ACT2 public freeze / source provenance | 37 / 30 成员 |
| dual public files | 6 成员 |
| paired publication / synthetic freeze / binding pins | 43 / 32 / 7 成员 |
| dual 公共 Q64 包围记录自洽检查 | 100 |
| 已保存合成 PMF / 原子 | 128 / 256 |
| MOMENTS 精确整数布局 | 15,150 坐标 |
| 已保存数值报告 | 30 行，全部未通过有限样本不等式 |

READONLY_INTEGRITY.json 的 SHA256 为 9c5e2018b240cbf5f70fa66082db9453f361c1faddc2d123c4add0b0124bb111。大整数直接用 Python 标准库读取，没有经 JavaScript Number 重写 u64 或有理数原件。

人工逐文审阅覆盖算法、HIA、证明和行为协议；大型纯数据文件采用完整解析、身份与布局/边界检查，不冒称重新推导每个原始 PMF、重构私有矩阵或独立重跑所有科学算术。公共 Q64 上下界、外向十进制和身份自洽，不等于从未公开的完整有理数重新得到相同结果。

ACT2 部分协议与冻结材料明确是脱敏 documentary derivative，published 身份与原始 private 身份分别保留。公开投影哈希不能当作可执行原始闭包哈希；标为 exact source 的程序与证明则逐字核对其声明来源。

## 2. ACT2 B-cache 的真实完成范围

### 2.1 接线

act2_b_cache/source/q1/CAPTURE.py 从既有 72 行特征执行实际 eager head，并检查 base→A→B→head 的次序。模型是完整 256 输入 base 加仅前 64 列的 rank-one adapter；A 输出一个 F32，B 只有两个 F32。缓存 BASE 与 A 输出 T 后，B suffix 接受 20 字节、返回 8 字节，按冻结 RN-F32 顺序执行两乘两加。

这没有把 FMA、通用 BLAS 或任意 Torch kernel 等价性纳入证明。function cache key 绑定特征、base weight/bias、A、模型源码、数值配置、libm、索引支持、实际物化顺序与 BASE/T 原字。B 不参与 BASE/T 的计算，从这个函数键中排除 B 正确；完整候选 adapter 身份仍另行绑定。标签、温度与旧决策材料不进入该纯函数键，但后续质量/策略判断须另核。

原始、B=0 stage、inverse 三个 profile 限定只改 B 的两个字，inverse 恢复原完整 adapter 和输出原字，不是重建近似参数。

### 2.2 成功、失败、成本

公开原记录包含：

- 72 次真实 head 返回、216 次实际 base/A/B linear 返回；
- 216 个正常 B suffix 案例和 6 个非法/异常案例，总 222；
- 同一工件 baseline/candidate 的 Core/native **888 个观测：444 Core + 444 native**；
- 首 q1 在 input_kind schema 被拒绝时，本次 native/Core 评价尚未发生；q2 只修 wire、复用已完成 oracle/capture，不重跑模型和 reference；
- stage 的 ACT 正确数为 20/40，覆盖仍 40，但 PRICE32/ACT 输出字节门失败，固定质量决策为 **REJECT**；
- inverse 恢复成功不等于学习出更优策略。

capture 保存 wall 约 9.048 秒，其中 72 head 段约 .02436 秒；首次失败与 q2 约 1.1432 / 8.8758 秒分列。编译、加载、控制 plane 和实际执行不能折算成“训练加速”或“整模型推理加速”。公开 root audit 的工具成本是 observed prefix，不是已证明完整的系统总量。

已有 root readback 记录核了 79 输入、355 原档 CRC、216 profile、864 原字关联、888 观测和 39 工具数据库行。本次阅读其源码/结果/终态，没有再读取完整私有 archive 重做这些检查。私有包为 2,138,806 B / SHA256 899e70e1163a73e96fd76d94af3eb218f913e257209e4aee19704731bdc59c35。

### 2.3 失败前缀缺口

CAPTURE.py 第 116–121 行中 linear 已返回，先检查 shape/finite，随后才写入内存 active。第 179–190 行中 head 已返回，先检查次序、shape/finite 和旧输出逐字一致，才追加内存 buffers。直到第 208–214 行，全部 72 次循环、cleanup 和计数检查完成，才写四份完整输出和 trace。

因此返回后验证失败、cleanup 失败或进程终止时，可能已经计算付费却没有对应原始输出文件。该发现不推翻保存完整的成功运行；它限制的是一般失败保全。未来若修复，应独立 maintenance、逐返回写原字/shape/input identity 后验证，并只用故障夹具验证机制，不重放成功的 72 次 head。

### 2.4 与 full400/NDU 的关系

可复用固定实例缓存准入、字节身份、局部 RN-F32 lowering、函数依赖与候选身份分离、实际拒绝/计费方法。它未训练 full400 encoder、后验反馈、NDU continuation 或多模态 decoder，也未证明任意浮点全图可经当前 HIA MCP 完整编译。不能把这段 native suffix 当作全模型原生替代。

## 3. Dual sensitivity：必要性与改变目标的边界

### 3.1 算式

dual_sensitivity/SOURCE.py 只对保存的精确矩阵/对偶证书与旧策略指标作有理数代数，没有重新求解 LP、生成世界或候选策略。low 使用目标乘子为零的 Farkas ray，center 六个预算乘子精确为零，high 保留 primary 风险和 secondary 尾概率行。

中心上界约 1.655913901558302e-14，是小的正有理数，不能舍入成“真实最优=0”，也不表示某个实现已经达到全局最优。

固定 native coin 的 primary 增益约 .000525411301523835，secondary 约 -.0017095683701169617。call price 改到 .007 或 risk price 改到 .2 后两边为正，是**改变价格目标后的同一策略评价**，不是原 NDU/原收费问题的新优势。单轴预算、固定价格族边界各有分支域；严格增益边界的等号通常只有零增益。保留 editorial correction 及原稿，不把“不小于”改回“严格超过”。

### 3.2 TV 信息下界

论证要求信号在给定隐藏 law 后与原环境独立，并保持完整 canonical history 条件环境核。TV 是事件上确界；分区依据实际候选 VaR，不能用参考策略 VaR 替代。

high 的两条 secondary 尾约束都可能松弛：保存 strict-tail 乘子为 0，inclusive-tail 约 18.38024052566622，源码没有漏项。三分支必要值取最小，得到固定目标下约 .00045798763761687567 的 TV 必要下界。它未构造可行信号、未测真实信息量、不证明充分性，也不是旧 terminal residual D。

证明给出的一位“最后入边类别”状态可实现原控制流投影中的特定分解，但 interval 风险评价可能仍松弛；它不自动生成 159 参数或 native/full400 实现。完美 law 标签仍受单 law 上界限制，secondary 单 law 的正收益构造并未建立。

Optional 的 K 可以带来额外目标相关观测；本 TV 结果限定于 law 条件信号及原环境核。二者可共享可见性和完整收费原则，不能直接移植数值常数。无计算约束的 full-history 上界也不意味着预算受限的同输入 refinement 无价值或廉价 Emit 必然最优。

### 3.3 来源和当前读回

公共材料用完整私有分数的 hash、外向 Q64 和小数展示。100 条公共记录的区间方向、宽度、外向十进制和身份引用一致；私有完整分数与旧 8814 列矩阵有效性仍是继承的原件/独立 root 审计前提，本次未重新构造。

保存的程序内 limits 是 CPU10/15 秒、AS256MiB；外层仅称提交请求，没有冒称 cgroup 实测。原 CPU/wall 约 .02484/.03641 秒是代数工作的真实费用，不记成零。

## 4. Paired statistics：组件通过，不等于人口收益

### 4.1 固定统计合同

pair_gate.py 固定 5 个有方向比较、2 个 law、3 个 cohort；候选使用预先冻结 eta，父策略使用固定完整网格。pooled 的一个观测是同一对 IID/OOD 在相同阈值和候选 eta 下的平均，不把两半当 2 个独立样本。

先构造实际平均区间，再对该平均做 MomentBounds 平方，交叉项保留。风险差方向是 parent 的 CVaR 表示减 candidate 固定 eta 的表示，然后支付父网格误差；先各自优化 eta 再平均不能替代此合同。

网格为 480/300/729，每组追加 mean/calls，10 组共 15,150 坐标。总失败预算 .05 按 family 分配，log_upper=14 是预先保守上界。未来置信结论仍要求观测单位满足独立同分布与采样来源合同。

### 4.2 已保留的首次结果

资格使用 8 对、16 行人工合成描述符，128 个二点 PMF；每行明确 synthetic/no physical world，不是新模型或人口样本。

原计数为 121,200 functional 区间、同数量实际配对平方、15,150 累积坐标核对、30 报告、10 拒绝。原 stdout/terminal 与源码记录唯一任务成功，本次没有重跑。

30 个有限样本报告全部 false，lower bounds 全负。合成资格通过说明算术和保守门符合预定合同，不说明策略显著改善。原 CPU1.632421084 秒、wall1.772570962 秒、RSS58,548KiB分别保留。本轮只核 MOMENTS 的完整原字、15,150 坐标的精确整数布局；没有重算原121,200 functional。

### 4.3 仍缺的真实输入闭包

D/A 原参数各为 **159 F64=1,272 B**，不是636B；公开材料尚未恢复它们。422,639B 的旧512-world stream也尚未恢复；E6固定gzip原件有恢复身份。合成二点PMF不能替代缺失的原权重/世界。

设计阶段512已曝光世界的规划不是新独立检验，也没有实测未来4096世界的吞吐、硬件价格或最坏存储。后续人口资格须冻结新采样/证据合同并取得真正原始模型/环境。Direct仍包含解析梯度和线搜索，不宜叫完全非梯度算法；此统计接口本身不训练或执行候选。

## 5. Pocket4 与总报告文字

两个快照属于具体时点：先前无 RUNNING/QUOTE，随后默认 transport socket 缺失、连接异常与 gateway 重启等。它们不是原子快照，不能证明某模型、broker或资源参数导致故障。本审计未重现、重启或更改配置。

上游 §5.1 旧句为：

“原预算是保存 F64 的精确值 75660473739824333/72057594037927936，不能用显示数字 1.05 对应的有理数 21/20 替换。”

分母2^56、分子奇数且值处于[1,2)，所以不在此区间F64的2^-52网格。应保留精确分数并说明它由已存精确输入运算得到，而非单一F64 budget字的直接as_integer_ratio。该文案问题不修改有理数或结果；合并时保留本分支已作修正，只追加新章节。

## 6. 合并计划和可复用接口

109新增路径引用现有immutable Git blob。大于普通文本发布限额的 paired_statistics/q1/MOMENTS.json 也直接引用现有blob，不重序列化或截断。

| 修改路径 | 66c base blob | e063 upstream blob |
|---|---|---|
| Hepta_WSP_Research_20261225_ZH.md | 258f221110034808ef7ca0f79a94ea9b69995dd6 | 26310fc2b6f1cd8f7d4ab70df0aa86291531964f |
| README.zh.md | a707226165773d326421a95d529bc584d20c9274 | 68281f4ce3b5e4085c4b9e2495151a6f35fd8d2b |

当前目标blob若不同，必须保留本任务独立编辑，按MODIFIED_TEXT_DELTA.patch逐段合并并检查§5.1。Git由根代理操作，本代理未改远端ref。

可复用的具体接口是ACT2固定依赖键与局部RN-F32返值合同、已验证证书下的预算/价格/信号必要性诊断，以及带外部采样/身份准入的配对统计组件。它们不能替代本线full400完整梯度、免费static旁路、真实query decoder学习与完整费用可行性实测。所有原负结果、失败前缀和缺失私有依赖继续保留。
