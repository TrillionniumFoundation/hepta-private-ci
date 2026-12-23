# E64：真实四模态 encoder bank 与原件核验

这次 E 阶段已在固定的 16 个 P 上下文上完成 **64 次真实 encoder forward**：文字、图片、声音、视频各 16 次。完整原件收取和冻结核验器的首次运行均通过。新增证据是一个实际生成、可按身份核对的四模态特征 bank；本轮没有训练模型，也没有建立生成质量或 NDU portfolio 收益。

执行、收取与公开范围见 [EXECUTION_SUMMARY.json](evidence/first_run/EXECUTION_SUMMARY.json)，数值和集合核验见 [AUDIT_SUMMARY.json](evidence/first_run/AUDIT_SUMMARY.json)。两份是聚合回执。完整原包保留在私有位置，包含媒体、逐上下文 provenance 和 embedding；它们没有随本目录公开。仓库为 public，相关原件公开授权仍在等待，不能把核验代码公开等同于输入数据已公开。

## 1. 这次实际执行了什么

E 使用原封存 worker `02cdcda3…`、五源闭包 `2f83386a…` 和固定的 embeddinggemma-2 revision。CPU F32、eager、eval/inference mode、单计算线程保持原合同。进入模型的只有 P 阶段的 damaged input；clean target 仅验证和复制，不作为 processor 或 forward 参数。16 个上下文保持原顺序及 train/eval 各 8 个的划分。

| 已完成项 | 实际数值与核验 |
| --- | --- |
| Encoder forward | 64；文字、图片、声音、视频各 16 |
| 塔调用 | language 64、vision 32、audio 16 |
| 每次保存向量 | 768 个 raw F32LE 加 768 个 unit F32LE |
| 每个上下文的 bank | 四个 unit 向量按原顺序精确拼成 4 × 768 |
| 模型参数计数 | 744,371,488；由原 worker 实际遍历模型参数取得 |
| 模型磁盘资产 | 15 件，共 1,525,810,627 B，运行前后 SHA 全部相同 |
| P 原件复制 | 144 件媒体和 provenance，与 P 完整原包逐字相同 |
| E 完整科学原件 | 295 件，未压缩共 2,766,359 B |
| 完整私有 ZIP | 1,747,280 B，SHA `bf8aec643d9de8058c22e4c51fc26481d1ee0b33ffd6eb31c756e5aa2797b3fd` |

原件收取使用 295 次有界 binary read，收取失败为 0。每个 chunk 的偏移、版本、SHA、EOF 和最终文件 SHA 都经过校验；远端目录集合与 295 件原件精确相同。完整 stdout/stderr、权威成功终态、原始 file-info、逐 chunk 元数据索引及唯一完整原 ZIP 已私有持久保存。重复的全量 base64 传输缓存仅作临时缓存，不把它描述为额外的持久原件副本。

## 2. 核验范围与数值结果

[audit_e64_bank.py](audit_e64_bank.py) 使用 Python 标准库解析 ZIP、JSON 和 F32 字节，不导入原模型、原 codec 或 NumPy。冻结身份是 `9c3254677b7e2c7b91c03a3cc5b7926f2029c5587610030d894d1fb3da181284`。它检查权威终态和完整日志、295 件集合和原字节、P 输入绑定、source/runtime/model 身份、15 件资产前后身份、64 份 forward 记录、实际塔计数、16 份拼接及保存向量的数值关系。

98,304 个保存的 F32 word 全部有限。所有 unit 向量满足原 worker 的范数门限 `|norm − 1| ≤ 1e−5`；本次实际 unit norm 范围为约 `[0.9999998428273744, 1.0000000951813364]`。独立标量求和所得范数与记录的 F64 norm point 最大相差 `2.220446049250313e−16`，低于事先固定的 `8 × 768 × binary64 epsilon` 界。

raw 与 unit 的方向关系另作检查。取 raw 绝对值最大的坐标作锚，要求正向缩放、符号一致和 raw 的零坐标传播为零；逐坐标比较交叉乘积。固定界为

\[
|u_i r_k-r_i u_k|
\le 8\left[2^{-23}\bigl(|u_i r_k|+|r_i u_k|\bigr)+2^{-149}|r_k|\right].
\]

这里的常数覆盖 F32 舍入与最小 subnormal 的绝对项，检查的是保存的 raw/unit 记录相容性。它没有重算未保存的 hidden pooling 或 Torch norm。64 个向量全部通过，最大交叉乘积残差占对应固定界的 `0.0507710948061123`。10 项无数据正例和反例资格见 [direction_qualification.json](direction_qualification.json)；数值门限与核验合同见 [AUDIT_PROTOCOL.json](AUDIT_PROTOCOL.json)。

冻结时序需要准确区分：最终源码和数值界在首次下载科学输出前本地固定；公开 commit `9fa57bd…` 发生于已知终态成功、已读取生产者 result/BANK_MANIFEST 元数据、尚未读取任何向量之后。随后收齐原包，使用普通 Python、保留 assert，首次实跑 exit 0。这里没有声称执行前盲终态预注册。

原 worker 未保存 processor tensor 和 hidden tensor 的完整 word。因此，这些检查能证明所保存的原件、记录、向量和拼接符合冻结合同；不能据此声称独立重放了神经网络的全部内部计算。实际 forward/塔归因仍依赖已审阅的原 worker hook 和运行身份。资产前后磁盘 hash 相同也不等于独立重哈希全部内存参数 word。

## 3. 实际成本

本次权威终态为成功、exit 0，日志完整且持久，没有 timeout、cancel 或自动重试。资源合同为单 affinity CPU、100% CPU quota、12 GiB 内存上限、600 秒外层期限和 576 秒协作期限。

| 测量 | 数值 | 范围 |
| --- | ---: | --- |
| Worker 全程墙钟 | 501.274517 s | 原 worker 的 whole-process timer |
| CPU 时间 | 467.640044 s | 原进程累计 CPU 时间 |
| 进程 RSS 高水位 | 4,990,132,224 B | Linux lifetime high-water mark，非独占工作集 |
| 模型构造区间 | 12.996913 s | processor/model 构造、CPU 设置及加载核验 |
| 64 次局部区间之和 | 433.788940 s | 输入处理、单次 forward、pool/normalize 与向量写出；不含随后记录 JSON 写出 |

| 模态 | 次数 | 局部区间总和（秒） | 每次均值（秒） |
| --- | ---: | ---: | ---: |
| 文字 | 16 | 4.282210 | 0.267638 |
| 图片 | 16 | 75.104732 | 4.694046 |
| 声音 | 16 | 17.309570 | 1.081848 |
| 视频 | 16 | 337.092428 | 21.068277 |

这些是本次固定输入和实现的观察，不构成吞吐基准或以后任意任务的完成时间保证。原 first12 外推并非最坏情形上界，本次实际全程比原保守样本外推更长，但在原期限内完成。Colab/Kaggle 候选已先做只读资源准入；当前可用云 profile 的输入、文件大小、环境或固定 source 合同不能直接满足这份 E worker，因而使用既有缓存的 owned host。具体证据见 [E64_READINESS_ZH.md](../E64_READINESS_ZH.md) 与 [云资源回执](../evidence/E64_CLOUD_RESOURCE_PREFLIGHT.json)，不把某次可用性观察解释为平台永久不可用。

## 4. 关闭的阻塞与仍然缺少的证据

原 P4 的 PyAV side-data 失败已经保留；修复后的 P16 真实解码完成后，本次又完成全部 64 个 encoder forward。因此，“这 16 个固定上下文只有候选清单、尚无真实四模态 bank”这一具体阻塞已关闭。原结果仍明确 `accepted=false`，这不是自然语义或 portfolio 性能验收。

下一段接线现在可以从真实的 16 × 4 × 768 冻结特征开始。要达到用户原始全模态生成目标，仍需要可训练 adapter 到 Hepta 初值的接口、实际四类输出的 decoder/损失、联合终端质量与动态 continuation 的成本核算，以及足够独立数据上的验证。本轮没有这些训练或收益结果。冻结 encoder bank 也只支持后续 adapter/body/head 的梯度；它不会自动提供对 pretrained encoder 权重的端到端反传。

授权访问完整私有原包的复核者可按脚本 `--help` 提供 E 原 ZIP、P 原 ZIP、固定 asset identity、原启动/终态回执及完整 stdout/stderr，运行同一核验器。仅持有公开代码与聚合回执的读者仍缺少受公开授权限制的原件，不能宣称已经具备全数据公开复现条件。
