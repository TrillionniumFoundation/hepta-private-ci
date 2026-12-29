# HIA 预算内核在实际 QVI 推理循环中的执行

在已保留的纯 u32 HIA ELF 上，进一步完成了每次决策前的实际机器码调用。预算内核每次接收总预算、决策阶段、剩余预算与候选动作，其返回值直接决定候选是否合法及动作后的剩余预算。返回值来自实际 ELF 函数，不来自缓存或关联表。浮点 critic 和 QVI 状态推进仍使用原冻结实现。

## 运行范围和结果

代码在 `1e67a7d8c12333d443d915323f600fa7e09686c0` 固定后运行。四个真实已训练的 HCSN 模型为 fixed/conditioned × seed 17/71；每个模型的三个冻结 ridge 策略都执行一次，合计 **12 组策略、3,072 个观测样本**。

* 实际执行 **5,661 次控制决策**、**42,224 个 QVI tick-example**。
* 每个候选菜单查询都执行真实 native 函数，加上四个负对照账本的候选查询，总计 **11,280 次机器码调用**。
* 原始浮点输出、退出深度、工作计数、controller 调用计数和 QVI tick 数与原 lazy inference **完全相同**。
* 四个负对照保留合法的物理状态，故意将初始剩余预算从 70 改为 69；全部在推理继续前被 HIA 拒绝。
* 推理只加载 observation、模型和策略，不解析 validation 标签或目标，不读取 confirmation，不训练或调参。

ELF SHA256 固定为：

`eb552ed77389de7c7258df948f460a843e450d350b4b0e9b7e35deeb9f2d1a6f`

加载器先检查原字节 SHA，再复制到 memfd、封存写入/增长/收缩及后续 seal 更改，并读取实际 seal flags 确认成功后加载。当前实现限定 Linux x86-64 SysV 与相应 scalar ABI。

## 第一次失败及修复

第一次在 source `c117a9cac3c53e369daa5c7e23a3f3877c189fd9` 执行时，当前 Python 构建未导出 `fcntl.F_SEAL_WRITE`，加载器在调用 ELF 前抛出 AttributeError。原始失败 JSON 留在 `results/live_inference_v1_failed.json`，没有用成功运行覆盖它。

核对宿主 Linux UAPI 头文件后，兼容代码使用相同的 x86-64 Linux fcntl 数值，并在 Python 提供这些名称时检查其一致性。封存系统调用与 seal 验证保持不变，任何失败仍中止加载。修复后使用新的输出目录执行，第一次实际通过用时 **2.476448209 秒**。

这是明确的解释器接口兼容修复，不改变预算规则、策略、模型或数据。原始失败与成功记录均进入同一留存包。

## 能支持的结论

HIA 可以在这个研究推理循环中承担已验证的整数预算检查，并保持原算法的输出与路径。它不取代浮点 QVI、encoder、critic 或双模态 head，也不使当前训练具备全局参数最优性。

两侧累计推理时间为 reference 1.305711297 秒、live 1.040795332 秒；它们按先 reference 后 live 的顺序单次执行，没有随机交叉、预热或重复基准，因此不作为加速证据。纯整数内核的既有语义证明范围仍以 `RESULTS_ZH.md` 的 Core/机器指令与宿主假设为准，本次执行没有扩大该证明范围。没有发布或自动采用生产策略。

## 原始数据

`Hepta_HIA_Live_Inference_20261225.zip` 保存 18 个 payload 文件及 manifest：12 组实际输出 NPZ、全部 11,280 条 native 调用、成功与失败 JSON、三个冻结源码/协议文件。

压缩包 971,404 bytes，SHA256：

`63a7fbeba96dfda902c5fb7cb0e8ecd05579583a649864c534821a34889125fc`

完整原档按仓库 blob 大小规则保存在 Library；定位见 `results/live_inference_v2/ORIGINAL_ARCHIVE.json`。Git 中保留结果摘要与源码，复现需使用同一 ELF 与 `LIVE_PROTOCOL.json` 绑定的模型/策略。
