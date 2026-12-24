# 三档固定步长：独立保存结果核验

本目录仅为已经冻结的三档实际质量回溯方案建立新的只读结果核验入口。源码来源固定为 `594e2b9cfb2e7de07215aedc1cf190912db75393`；科学闭包为 `53bcc875aa798b55dab8c7c578c3dc6061f06773b2c42a4b0f320126e19f02b8`。本读取器使用新的 request、result、terminal 与 byte-gate schema。它不把旧完整读者的 PASS 改名当作本次 PASS。

## 固定范围

三档依次为 1/32、1/128、1/512，每档均从同一份原 before 和原 recursive gradient 独立构造。每档完整保留 22 块候选参数，其中 18 块、825,228 个坐标接受同一原梯度；其余四块 flow 共 1,968 个坐标逐字不变。读取器逐坐标执行分开的 F64 乘法、加法、原 box clamp、原 dtype cast，并与全部候选原词比较。它不重新求梯度或梯度范数。唯一非逐词比较是已冻结旧 helper 的逐块 delta-L2 reduction 一致性界，只用于解释归约元数据，不改变科学接受门。

全部 24 棵实际树、1,824 个 payload、1,752 个叶、216 个五动作节点、1,944 条物理边都必须完整。复用的六个 helper 逐字属于旧 `1b4ffd1c...` 闭包，其中 codec 是独立标准库解析器。它们核全 F64 state、F32 readout、缓存、历史、公开 key、44 个 features、实际 codec feedback、16 counts 和每树 count/1024 的精确概率。新入口不导入模型、Torch、NumPy、producer 或旧完整 driver。

对于每个新 payload，独立 decode 后重新计算与本 context 原目标的精确 q；每叶 G 的 min 留在期望内，费用沿固定 terminal-equivalent research price 计算。scope 中的“固定研究价格”不表示实际运行费用或一般 preference clock 下的 running-cost 时序。

## 基线与新候选的证据范围

紧凑输入只保留原八份 before SCORES、原参数和梯度及其完整布局、旧原件 FILE_MANIFEST 与旧审计 terminal/byte-gate/参数报告，并包含原训练八行 E64/掩码/32 原目标。所有 18 个 metadata 成员及嵌套 37 个训练包成员先做全 CRC、size、SHA 与精确 namespace 核对，再读取目标语义。不会读取 eval 目标，也不会重新调用 encoder。

原 before payload 不在紧凑输入中。因此本次对基线的 codec 正确性继承自固定原字节的旧独立审计；本次重新核其 584 个叶的代数、固定费用、各期望、STOP/depth 和 CE。报告明确不把它说成本次重新解码基线。三档新候选的全部 payload 则在本次重新独立解码、评分。

## CE、选择与解释

每个 context 的 CE 为稳定 F64 `-log E exp(-R)`：先将每个未量化精确 Fraction reward 转为一个 F64 值，再用中心化指数和 `math.fsum`。每个原保存 CE 的 value、原始八字节与其精确有理表示必须一致，本地重算结果也要求同词。原 baseline 两个 CE 原词固定；不允许读到结果后增加容差。

选择使用八个条件 CE 的算术均值，pooled CE 单独记录。1e-6 是本次固定工程余量，对两个已核 F64 字的精确 Fraction 差进行比较；不是 Q32 严格区间、真实实数误差界或统计置信界。候选还须满足 G 和四模态 q 精确均不下降，两种完整率都为 1。报告逐档并列 CE/G/四 q 增量和每个门，区分 CE 增益与额外质量保护门；这些保护条件不是 NDU 的定义。

所有三档完整通过数值读取后，才在固定降序步长中选择第一项通过的候选；全不通过则保留 before。异常、缺件、身份变化或未完成不能解释为“无候选通过”。三档的全部结果都保留，不择优删表。每档同时列出读取到的 72 个 policy counts 的唯一组合及频数、STOP 概率和深度，无新 forward 或重加权。

## 身份、输出与原件

八字段 REQUEST 包含新 schema、reader manifest SHA、原 ZIP/config/build/execution source manifest/native collection 五个绝对路径与完整 size/SHA descriptor，以及全新 output。来源目录、输入目录和 output 必须分离，output 必须不存在。原科学 ZIP 先核全部成员，再校验独立枚举的 1,890 个科学文件、36 源加 ENTRY、三输入以及完整成功 provenance；配置、entry 内的源码 envelope、逐源 SHA/Git blob 和原 before/after 身份均复核。

原 native 30 文件、两个同主机耐久副本、真实 native exit 与 after attestations 由冻结 collector `b0cd19cb...` 负责。新读者 SHA 绑定并检查其完成回执，不冒称自己重新收取全部 provider 原件。两个同主机副本也不等于独立故障域。

新核验目录固定成功 42 文件，总上限 96 文件/16MiB。完整 source、request、外部 metadata、每档参数与逐叶数学报告、输入和源的前后完整 SHA/stat 都保留。原大科学 ZIP 不重复复制到小核验目录。失败保存已有 prefix 和完整异常文本；最终 RESULT 始终 pending，成功须同时有 TERMINAL、真实 exit0、无 failure override。独立 byte-gate 只核原件集合/字节，不重算质量或优化器。

## 运行入口

源码先读回、AST 解析、同行与根审阅后固定；本目录不新增合成资格套件，也不重跑旧 helper 的资格。实际科学可以独立完成，读者首次实际读取仍等待具体原件完整保全与固定 REQUEST。

```text
python3 -I -B audit_backtrack.py --mode audit --source-manifest-sha256 READER_SHA --request REQUEST_PATH --request-sha256 REQUEST_SHA
python3 -I -B audit_backtrack.py --mode gate --source-manifest-sha256 READER_SHA --output AUDIT_OUTPUT --request-sha256 REQUEST_SHA
```

读取器预计使用一次 600s/2GiB/CPU100/nice15 的已授权只读任务；成功实际退出后再用 120s/512MiB 完整 byte-gate。超时/失败保留原件并报告，不自动原样重跑，不静默替换源码或放宽门。全量逐 context 记录与媒体继续私有，公开仅报告经核验的聚合和身份。
