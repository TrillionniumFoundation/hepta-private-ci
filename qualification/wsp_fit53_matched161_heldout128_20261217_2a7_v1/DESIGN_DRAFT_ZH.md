# 同设计曝光端点的前瞻128世界挑战：待冻结设计

**状态：仅准备，未冻结、未执行。** 本阶段没有生成熵、世界或策略，没有调用 Actor、价值 DP、训练或求解器。最终输入、源码、数值环境、资源决定和协议必须先独立审阅、Git 发布并逐字回读；本文件不能作为运行许可。

## 1. 问题与四个固定完整端点

问题是：A3 直接编辑与 BP4 真正 autograd 都接触同一份 161 世界、71,433 完整状态的设计范围后，在未见物理世界上的根收益如何。两者优化器、累计约束、优化路径和计算预算不同；这是**同设计世界曝光的固定端点配对比较**，不代表所有直接编辑方法优于或劣于所有梯度训练方法。

四臂均为已有完整 17,592 B safetensors，4 张量、4,324 个 F32 词；不新量化、插值、选步或修改。F32 是存储格式，仍由原 Actor 以 FP64 算术执行。

| 臂 | 完整文件 SHA256 | 既有设计曝光 |
| --- | --- | --- |
| parent | f4ffb8bb33d261299accdef21610ab4b09f7e090848664e719a0dc91cad83bfa | 继承原 parent |
| robust_f32 | 4fb6dc02dfd1ed5f6c7622efbe61d0d7650dd195fa3d0a356a12c482eb14e429 | old33 鲁棒编辑 |
| direct_a3_f32 | 932b1783c795956621097a09a788be905522062d5b2371586381810e034eeac2 | 固定 exposed161 A3 |
| matched_bp4_f32 | 1bdaf05d66424bf5659a4f3fe9bad4a185aec1ae4bb38b5bee97bca8fe05b134 | 固定 exposed161 BP4 |

A3/B3 同字节，只算一臂。BP4 是原冻结四轮上限内首次通过共同设计门的预定终点，本挑战不得重选。非 network 的物理表、转移、confusion 等完全相同，template 压缩原件 SHA256=f08c9cf21a819ab3b666447533caa3cfbc022a3da2da4ea11df07d8268513edd。

## 2. 全部历史排除和一次熵

已有完整排除文件是上一批封存的 reporting/NEXT_KNOWN_SIGNATURES.private.jsonl，SHA256=bcc0afab09b142642dda3e06bf5fbb7432a920f42ec6162e5fb0c91e3b9baa3a。准备时逐字验证其 **3,824 个完整物理语义签名**，并核对等于此前 3,696 加最近 128 的集合。完整 32 B SHA 镜像必须与签名逐项对应，禁止截短 hash。仅承诺排除账本内全部已知身份，不声称知道其他外部实验。

原生成器 SHA256=841aad7bf946dd5485760b1883df2ffb6d3a081e56dff9958584f4e23166c484；仍执行原单 proposal AST 和 6 次未改类别抽样。一次 131,072 B 系统随机 tape 为 IID/OOD 各提供 4,096 个 128-bit big-endian seeds，顺序 IID 后 OOD；每层取首 64 个不在固定历史中的 proposal。每次 proposal 都留日志。**本批已接受签名不加入拒绝集**：批内重复保留并计数，不为了唯一性改变条件分布。分别报告接受 128 slots、实际 unique、重复 slots、proposal 总数和历史拒绝数。

任一层 4,096 slots 耗尽即保存部分结果并停止，不扩 tape、不重新取熵、不看收益换 world。唯一随机调用之前先持久化 intent；有 intent 无 tape 也不允许重抽。hash 只证明身份，不能证明随机源的独立性。

全部 128 公共 world specs 在任何 Actor 前保存；各完整 DAG 在对应世界 Actor 前保存，不夸大为全部 DAG 预展开。原公开 price 数组是读取/行动费用，不是未来金融市场报价。

## 3. 同平台完整配对评价

所有臂重新执行原完整 Actor，读取全部4张量；使用同一实际冻结的 Python/NumPy/SciPy/BLAS 环境，禁止混用本地缓存分数/根值。保留完整 legal T6 DAG、independent/learned 两 law、合法动作首 index argmax、终止与 continuation 语义。物理 fee/reward/probability 是原 binary64 字，行概率用精确 Fraction 归一化，完整 Bellman 值也用 Fraction。保存全部 q、belief、logit、共同 mass/bank、mask、actions、raw laws 和无损精确值。

主描述性配对是 **BP4−A3**。另外四对是 A3−P、A3−R、BP4−P、BP4−R。IID64、OOD64、all128分别按 law 报告：绝对根均值、配对根均值、样本方差/描述性标准误、精确负/零/正根数、最坏/最好差以及全状态损害/改善数。一个 world 才是配对抽样单位；两 law 不计成两个独立世界。all128 对应256 world-law对，全状态数不计作独立样本。

A3和BP4分别报告相对 max(P(root),R(root)) 的精确根 margin、各 law 坏根数及任一 law 低于 floor 的世界数；这些是观测指标，不新增准入门。每 world 内均匀状态的 Belief Brier/logloss 及其等 world 均值只作诊断。零容差保留严格正负，包括微小差值。

## 4. 统计、失败和有限成本

本阶段 alpha=0，不做统计检验、置信覆盖声明、native NDU准入、生产部署或候选选择。继承原 family ledger，既有 allocated/executed 1/32 不重置，未核实的剩余额度不使用。新批不能用于修参、选臂、改门槛、扩预算或重跑。

唯一科学调用最多300秒 external/science wall和process-group CPU，RSS采样上限1.5 GiB；开始及运行中至少512 MiB可用空间；每world≤25,000状态、总≤100,000；Actor≤400,000；完整value passes≤1,024、state updates≤800,000；单world archive≤30 MiB、全部≤128 MiB。保留每个有限输出和失败，只有完整128完成才称完整panel。100ms资源采样和清理延迟须实报，不称瞬时数学硬上界。

使用 create-only intent/claim 和 root唯一控制器防重入；未知执行必须对账，不能换key或换云/本地重试。准备、字节恢复、AST、构包和纯合成资格不读新熵、不运行真实模型，不是科学尝试。

## 5. 资源/输入：最终冻结前必须解决

先保留当前 HeptaRuntime Colab/Kaggle typed inventory/health 证据，优先使用可用的受支持云通路。旧完整输入的已测 xz/base64 源码体积486,928 B，尚未加driver/protocol，超过Colab 262,144 B源码上限；这是旧实测包装，不称新的最小值，也不证明一切编码都不可能。不得为适配而截断输入。Kaggle private-input-manifest v1支持一个完整私有archive，≤32文件/64 MiB；需记录当前可用性、精确控制器与受支持传输。若确实不可用，在熵之前明确实际desktop fallback和目标数值profile。禁止云和本地各跑一次；不建idle云任务。

最终 INPUT_MANIFEST、ARMS_PREPARED、目标 numeric profile、RESOURCE_DECISION和PROTOCOL_FROZEN尚未产生，不能先运行。最新history只从既有Library原件恢复：Hepta_Fit53_Fixed_Endpoint_Challenge128_Full_Evidence_20261217.private.zip，19,272,202 B，SHA256 858ab76d6f554d39d55eb97c150463dc052a5f314b4e132dab6e94ad6180e656；用官方helper和已解析身份，不把签名URL写入源码。前一阶段原ZIP/输出/门槛全部保留。

当前 source仅最小改动：旧四臂→P/R/A3/BP4、固定历史3696→3824、增加5组配对和双端点floor报告。原生成器/状态图/Actor/价值核不变。实际输入/数值profile/source与协议完整冻结回读之后，才可请求唯一执行。
