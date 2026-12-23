# CoreTab：官方 churn round02 在 Colab CPU 上的唯一完整重放

## 实测结论

本轮实际完成官方 `corewsp.rounds.evaluate(fixture/program.py, fixture, full=True)` 一次，6 次构造、5 次前向、6 次 AUC。所有冻结调用计数齐全，0 优化器步、0 新 LLM 调用、0 新 test 样本。正式云 job `525ebf5e-9b77-4128-bd95-1e6c16c09911` 原提交一次、exit 0、进程组已停止，输出完整收回，拥有的 runtime/kernel 已正式释放。

预先选择的 **OFFICIAL_COMPATIBLE** 门通过；额外严格内容比较也全部通过：full-development 网络的 34 个 F64 参数原字完全一致，预处理 JSON 一致，五折 AUC、平均 AUC、pooled AUC 与作者保存记录完全相等。环境仍是不同版本的兼容环境，不能改称作者锁版本复现。此结果复现作者已生成的小程序及其保存开发 fixture，不是本轮 Agent 自主发现、完整30任务复现、梯度训练对照或 Hepta 交易模型能力提升。

| 项目 | 本次保存结果 | 作者保存记录比较 |
|---|---:|---|
| CV AUC（五折平均） | 0.9267693756411562 | 完全相等 |
| pooled AUC | 0.9097471665472306 | 完全相等 |
| fold 0 | 0.9105263157894737 | 完全相等 |
| fold 1 | 0.9574468085106383 | 完全相等 |
| fold 2 | 0.8723404255319149 | 完全相等 |
| fold 3 | 0.9414893617021277 | 完全相等 |
| fold 4 | 0.9520439666716263 | 完全相等 |
| 完整网络参数 | 34 个，19 个非零 | 34 个 F64 word 差异为0 |
| 显式预处理数值数 | 34 | 原记录相等，不能从成本统计中省略 |
| 模型结构 | 9 输入→3 ReLU→1 输出 | 原结构相等 |

`REFERENCE_COMPARISON.json` 同时保留相等、容差、每层 word 差、最大绝对差。独立 `SAVED_BYTES_INDEPENDENT_AUDIT.json` 又用纯 stdlib 读取原 NPZ/NPY header，直接比较四个原 F64 数组与保存的 BUILD_5 字节；没有执行新的前向或评分。作者没有发布该例逐行 OOF logits 和每折完整网络的原字参照，因此不能把标量 AUC 相等扩张为“3333 个原 OOF logits 全部逐字复现”。本轮生成的五折 logits、OOF logits、六套网络/pre 全部保留，供后续独立检查。

## 精确复现范围与身份

固定官方仓库 `CORE-COgnitive-softwaRE-Labs/corewsp` commit `996acb066e45753a0e597afefd0709a8b194ee98`。仅取官方小 fixture release `test-fixtures-v1.tar.gz`（102006 B；SHA `2517f7035e06ee6b42f914e48fb37c38ccfe469e51699c1bd7f47e5ead531e2a`），从其三个任务中只使用 churn_split4。没有下载353 MB全任务包，没有恢复作者整轮Agent搜索，没有调用模型API。

16 个原输入/source/license文件总计148056 B；manifest为4421 B、SHA `7780b1c128b7a24e642224c34acc1a5c963fe166551b990c5508985eb38d9c3b`。原程序4933 B、SHA `11d49bf0cc01a89698ab106535f13552cd4ee9aafc7074b6950be6abdc3b8bdf`；原 network.npz 1387 B、SHA `f56969e5a3b047d3844311d9cddcb1c506f1c58833385213be2deb069b76eca1`。原许可证与依赖锁均保留，未重写作者程序。

| 冻结对象 | SHA-256 |
|---|---|
| 正式协议 | `438c68918c36f1d9d16018fe82f59aca192e7545f10dc8999c23a6b38f2483fa` |
| 科学观察器 | `244ef73ba69cecb8bc94e188f5ddae3c9c09b917b196f87b108253ddd8ecfe74` |
| 正式云源码封套 | `493e9d9098b207bac6eb13bb52db49d5453b7b3f44305f4814cc6ba6a5bdafa4` |
| 正式 router intent | `8faa19cffc82b073a692a5988c12a9d8de71f1d4deb136f8a76a42443e586861` |
| 原 adapter submission | `827c42088f98c471c4601422dbfa6ac286aa372464033773e02d079c62f4099d` |
| 原输出 ZIP | `499032e0bf733af788663f6a0f4cd04a447fd87749e355e214ad5bafee356be4` |

正式 request 为 `wsp0b80-coretab-churn-round02-compatible-v1`。源封套193623 B，在实际 Colab 262144 B上限以内；只将公共固定输入用有界 zlib/base64 解码，核对19个staged文件后，以 `os.execv` 在同一PID进入隔离 `-I -B` Python。没有第二次科学应用或后台优化。原数值程序返回的对象均原样返回，观察器只保存网络、输出、计数与失败。

## 环境、调用与实际成本

先以独立正式 metadata-only CPU 事件核实环境，完整收集并释放该会话，然后才冻结兼容环境科学事件。没有安装依赖。新科学会话在任何 build 前再次检查 Python版本、四包版本/路径/METADATA/RECORD 摘要及16输入的全部原字。

| 项目 | 作者锁定环境 | 本次正式 Colab CPU |
|---|---|---|
| Python | 3.13.12 | 3.13.18 |
| NumPy | 2.5.4 | 2.4.6 |
| pandas | 3.1.1 | 2.2.3 |
| SciPy | 1.18.1 | 1.16.3 |
| PyArrow | 26.0.1 | 23.0.1 |

本次版本都满足项目声明最低版本。兼容标准在任何构造前固定，沿用官方 `np.testing.assert_allclose(..., rtol=1e-9)` 的真实默认 `atol=0` 以及原CV容差，不是宽松的 `np.allclose` 默认值。严格门始终独立报告，没有失败后降级门槛。

| 工作量单位 | 实际计数 |
|---|---:|
| 原 evaluate | 1 |
| 原 static check / load_task | 各1 |
| build 原调用与返回 | 6 / 6 |
| build 行次 | 16665 = 5折训练合计13332 + 完整3333 |
| forward 原调用与返回 | 5 / 5 |
| forward 总行数 | 3333 |
| AUC 调用 / 行次 | 6 / 6666 |
| 显式预处理步调用 / 行步 | 45 / 29997 |
| 名义稠密矩阵乘调用 / 标量乘积位置 | 10 / 99990 |
| 新 LLM / optimizer / test / world | 全0 |

行次不是新增独立样本，名义矩阵乘积位置不是完整 FLOPs 或能源测量；build 的标签统计、预处理、文件读取和归档也消耗计算。调用账本分别记录 observer attempt、call intent、原函数 return、observer完成；即使保存失败，也不会把已返回的计算抹掉。

进程 CPU 快照为 **1.575848 s**，取在最终结果写盘/ZIP之前；main guard 到完成 archive/fsync、准备最终stdout为 **1.946608988 s**，不把它当原作者速度。原 retained runner status 的 `finished_at-started_at` 为 **2.5300750732421875 s**，包含从spawn前到工件manifest后的壁钟区间，不是CPU计费值。最大RSS快照为180348 KiB。`cv_seconds=0.26696513399997457` 包含本轮观察器保存开销，完整构造的原内层计时约0.00368671 s；均不能用于未经控制的作者环境性能比较。

固定资源为单CPU affinity、nice15、全线程环境1、PyArrow CPU/I/O线程1、同PID CPU hard10s、AS2GiB、每文件512KiB、NOFILE64、科学guard20s、正式runner请求30s。此正式云接口没有1GiB cgroup，报告未宣称存在。49原输出文件121840 B；ZIP127460 B；原输出+ZIP249300 B，加bootstrap原receipt预留4096 B仍在原2MiB额度内。完整本轮输出和ZIP均逐字校验；metadata-only及ROG管理CLI/传输开销单列保留，未假称有已验证NDU价格。

## 这个程序真正做了什么

原 `program.py` 用已声明的四条 churn 规则，读取训练折标签、类别条件极值及误判间隙来确定阈值；从带0.5/1平滑的标签频率直接构造 logit 权重。它没有梯度下降、优化器或本轮参数搜索，但也绝非“无需标签或数据统计”。这符合该作者的 construction 合同，应与广义统计学上任何数据依赖估计的“fitting”用语区分。[S2–S4]

它把 clipping/shift/scale/category gate 放在显式预处理，把条件逻辑编成3个 ReLU。第一单元形如 `ReLU(2*ip+s1+s2-2)`：在 `ip∈{0,1}` 且两个ramp都在[0,1]时关闭或相加，不能把连续ramp输出误称为饱和二值OR。其余单元用总charge、二值plan/service gate与已知界写入斜率和屏蔽常数；最后相加统计logit贡献。训练最大值 clipping 和极值间隙本身是程序的一部分，不是跨未知分布的无条件正确性证明。[S3]

因此本轮证明了：一个已经由作者Agent写出的、透明的小型数据依赖构造程序，能够在独立正式兼容CPU环境中重建相同保存权重和开发指标。它没有证明大模型自动理解任意latent电路，也没有执行实际Hepta encoder、PRICE/ACT、Belief、Continuation Q或NDU控制。原Pocket552 CPU/NOOP失败、已曝光Hepta评估结果以及预算必要上界都不因本次成功而被覆盖。

## 对 Hepta 下一步的具体意义与限制

可以复用的是“允许信息→明确特征/合法mask→有限规则→固定算子权重→可检验输出”的编译路线，而非仅暴露tensor文件接口。对有限fee strata、严格one-hot gate、既定同一root η和已知概率域，可以先写解析控制合同，再生成稀疏参数与逐分支预期值；有限ReLU不能因此在连续域无条件精确实现任意概率×费用项，软gate、缺失费用状态及F64归约必须另定合同。这里只提出迁移边界，不运行新的Hepta候选。

CoreTab 本例在预处理和人工选择的四条规则中拥有强任务先验。Hepta 仍需证明允许输入能识别目标状态、编辑族在既定mask/预算内有可达性、保持接口数值语义、对独立世界与真实端到端收益不退化，并在实际交易栈上验证ACT与价值门。一个原程序重放成功不能替代这些检验，也不能充当与BP同预算、同容量的质量对照。

## 全部失败与未知状态如何保留

科学事件只有这一轮，没有科学重试。前置依赖查询曾有 MCP/本地响应处理失败，以原key恢复原job；原记录全部保留。UV metadata触及原查询读取帽的失败没有扩大预算重拉。119047899 B的作者锁版本wheel只做元数据可用性核查，未下载/安装。第一次未执行的云封套过大（347385 B）被同行静审发现，原稿保留，压缩到provider限额后才首次plan；这属于执行前准备缺陷，不伪造为模型质量负结果或吞掉记录。

同时存在的其它研究请求 UNKNOWN没有被本次tomas成功关闭。原本次提交、状态、manifest、stdout/stderr、collect/release和原provider状态均保存。原 SQLite 恢复仅对本job作只读事务，复核 submission digest、exit0、stopped及manifest原字，没有再次触碰云端或科学入口；原canonical retained字符串不冒称原网络传输的格式字节。

## 可复核文件与来源

`SCIENTIFIC_SUMMARY.json` 汇总结果；`PROTOCOL.json`、`FREEZE_RECORD.json` 与 `CLOUD_PAYLOAD_MANIFEST.json` 绑定源/环境/输入；`outputs/` 保存全部49原始文件；`FORMAL_COLLECTION.json` 和 `ORIGINAL_REMOTE_STATUS.json` 提供真正完成与释放；完整私有档案保留准备失败、所有早期草案、原源码/fixture/license、正式请求与工具原响应。Git精简目录保留复现必需的输入、源码、冻结协议、结果和关键回执；完整Library档案保留全部准备记录。

- S1：[CoreTab 原论文，arXiv:2612.01168](https://arxiv.org/abs/2612.01168)。完整论文的30任务/GD结论不作为本轮新实测。
- S2：[固定官方仓库](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/tree/996acb066e45753a0e597afefd0709a8b194ee98)。
- S3：本包原 `inputs/fixture/program.py`、`inputs/fixture/summary.json`、`inputs/fixture/network.npz` 与 `INPUT_MANIFEST.json`；官方[小fixture release](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/releases/download/v1.0.0/test-fixtures-v1.tar.gz)。
- S4：[官方 rounds.py](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/src/corewsp/rounds.py)、[network.py](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/src/corewsp/network.py)、[contract.py](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/src/corewsp/contract.py)。
- S5：[官方比较标准 tests/test_rounds.py](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/tests/test_rounds.py)。本轮读取原标准，并分别保留compatible/strict/word级报告。
