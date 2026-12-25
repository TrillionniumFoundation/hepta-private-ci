# 硬期望路径 MAC：S1/S2 独立执行闭包源码候选

## 当前证据状态

本目录是 source-only 候选，不是新的成本向量、LP 解、模型、端点或资格结果。
核心审阅快照 core_review_v1 保持原件不变；原 protocol_v1 和原 74 件 backtrack 源也保持原件。
本目录新增独立 child、owner、完整保存输出复核与有限合成资格，并将来源准入补到精确的阶段输入集合。
根审阅、真实 runtime 元数据、发布回读和实际资格通过后，方可唯一派发 S1。
S3 模型端点集成另列后续源码；S1/S2 的通过不代表 S3 或完整研究目标通过。

## 科学范围

训练域固定 3 个 seed：7103、8207、9301；每个 seed 固定 512 行，全部从旧 k0 baseline 的原件取得。
只读取已有 48 个 NPZ 中必要的保存字值、全部输入身份、完整参数/缓冲区角色及原梯度证书。
没有新模型、反向 API、exp、log 或 holdout 读取；上游原梯度仍来自 4608 次 reverse API。
成本 c 是声明过的 anchored smooth reference 的精确有理导数，不是量化 q+ 的真实梯度。
15360 个概率锚点的精确 π、一次 F64 舍入字值和有符号误差全部逐行保存；不会用最大值代替。
S2 仅求弱约束主 profile；完整 primal/dual 相等证书或零最优 polar 证书必须存在。
正 margin 的严格分离证书接口仍单列，主 solver 不暗中求第二 profile。
24 个候选字值均从同一原始 bias 一次 Fraction→F64 构造，必要时至多一次内向修正。
固定 t=2^-k，k=0..7；代数资格与后续实际五门资格严格分开，有限步数没有成功保证。

## 已实现的执行闭包

- preparation_gate 检查源码完整清单、发布全部内容/blob与正常 ref、runtime 声明文件、实际导入模块、fresh cache 和固定输入。
- preparation_child 仅导入当前阶段所需 stdlib 源；保存所有成功、失败、原始输出库存和真实子进程 CPU/wall。
- preparation_once 使用原 ownership.Owner；PID 来自 Popen，发信号前核对未回收 leader、group/session 与同一 PID namespace。
- owner 必须先终止拥有的 process group，再回收 leader，最后由内核 ECHILD 确认没有剩余子进程。
- 子进程 exit0 只是必要条件；父保存复核、源码/runtime/输入复核和实际外层 H 终态也必须通过。
- 原始 CHILD.stdout / CHILD.stderr、OWNER_EVENTS、LAUNCH、child DRIVER/RESULT、父 PARENT_RESULT 与完整 manifest 分开保存。
- 中断、超时、成本/分数位数上限、IO 失败或未完成 cleanup 一律为 incomplete/failed，不变成“所有候选被科学拒绝”。
- S1 和 S2 均要求已发布的实际有限资格 receipt；S2 还要求 S1 成本结果的实际发布 receipt。
- SOURCE_FREEZE 和 runtime 必须由真实元数据装配，不能拿本目录的审阅 manifest 冒充 dispatch freeze。

## 完整父端复核

S1 父端再次从固定保存字值重建三个声明参考成本向量，逐一比较全部 15360 个锚点、1536 行、48 个分卷、完整角色和三个 COST 文件。
这三次父端代数重算是额外验证工作，独立记录 parent_work 与父 CPU/wall，并包含在 S1 原 900 秒总预算内。
它不是新模型或新反向计算，也不隐去为“免费核验”。
子端 S1 的 134 次完整文件读、55 次 NPZ 打开、397 个选择 NPY、983040 个坐标项和所有锚点计数必须精确一致。
NPZ 的完整外层 SHA、64 项库存、重复名称拒绝、选择 NPY 的 dtype/shape/有限性/严格 EOF 均有界检查。

S2 父端不重新求解 LP；它独立核 primal/dual equality、必要的 polar、全部 pivot 保存记录/动态预留、每个候选字值和真实偏移内积。
24 个候选不得采用累计编辑。零最优也要留下完整八槽表和“不存在该参考 profile 正方向”的有限结论。
父端再核全部 IO attempts、每次写入前字节预留、所有 gzip 记录数/原始字节数、完整 EOF 和动态输出库存。
这些工作也有独立 parent CPU/wall；没有“终态 JSON 表示自身写入成本已包含”的声明。

## 预算与其边界

| 阶段 | child | owner | final | 外层 H | 内存 | 输出上限 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 有限合成资格 | 60 s | 75 s | 110 s | 120 s | 512 MiB | 256 MiB |
| S1 保存成本准备 | 600 s | 650 s | 890 s | 900 s | 512 MiB | 256 MiB |
| S2 固定弱约束 LP | 850 s | 900 s | 1190 s | 1200 s | 2 GiB | 256 MiB |

CPU quota 由正式 H 请求固定为 100%；S1/S2 外层、内存、输出预算没有扩大。
初始空闲空间至少 512 MiB，保留空闲空间至少 256 MiB。
Output 在写入前预留字节；owner 采样输出总量，最后再核完整目录。
RLIMIT_FSIZE 是单文件上限，目录采样不是内核硬目录配额；整个阶段仍受 H 的实际 timeout / MemoryMax 约束。
源码仅报告所注册的标量操作、文件读和证据 IO；不把它们称为所有 CPU 指令或物理存储 IO。
S2 每 seed 最多 20000 pivots、16384 fraction bits、700000000 注册乘/减/除；资源耗尽允许未决，禁止偷偷换 solver 或扩大预算。

## 有限合成资格的覆盖范围

资格包含有限 F64/±0/subnormal/非有限值、NPY layout/尾随字节、ZIP 库存与重名、
规范 Fraction、实际整数成本变化、四个原门和新增 MAC 门、一次舍入/单次内向修正、
未知工作字段/负计数/预算拒绝、完整 512 行参考梯度、两个可手算的弱约束 LP、
错误 dual、严格 margin 分离和非严格分离拒绝。
原始输入读取为零；原科学梯度、原模型、原 LP 和原端点调用为零。
资格会运行合成数值 fixture，因此必须等待根审阅发布后的明确唯一 dispatch；本目录没有执行它。
实际 owner 收尾由包围资格的真实流程检验；未声称已经覆盖 kill/IO 失败注入或全部 OS 故障。

## 装配与发布

assemble_preparation.py 只复制固定源码、AST 解析、检查已提供的 runtime 元数据并生成阶段配置与 SOURCE_FREEZE。
装配过程不导入任何研究源、不产生新 c/LP/模型/资格结果。
根提供 runtime/bindings/cost-config 的完整 SHA；所有输入都须为 canonical ordinary 单链接文件。
runtime 清单必须覆盖真实导入的 stdlib 文件及解释器；缺项会拒绝，没有降级或自动补白。
源 publication receipt 绑定装配后全部文件，而不是仅绑定审阅目录。
运行时的完整原始 H/request/receipt 保留私有，公开材料使用明确投影。
详见 DISPATCH_ZH.md 和 RECEIPT_SCHEMAS.json；本文不代替实际准入。
