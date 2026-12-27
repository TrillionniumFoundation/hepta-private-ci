# H0 的真实 HIA host consumer：执行前合同 V1

本片把已经冻结的三借用 H0 数值核接到公开 HIA service 的候选、验证、生成、评估、采用和租约消费链。主仓消费者是 `scripts/hepta_cells/hia_moment_h0_consumer.py`。它没有研究参考模块依赖，也不自行加载 `.so`；由已配置的 `HIAAgentService` 拥有实际执行，消费者通过公开 artifact 读取拿到全部三缓冲字节。研究脚本实际调用这条同一消费者路径。

## 1. 安装和身份

候选安装属于独立任务目录。编译器来源为 `TrillionniumFoundation/Hepta@ef784f65c50bcc3c72ffffbb715caadcf0f96b44`：旧导出 254 文件中的全部 241 个 Python 模块已逐项对照该 Git revision 的 Git blob、SHA256 和字节数；缺失的 177 个资源从同一 revision 精确补齐。公开 contract 的 source-owned 资源定位规则保持原样，使用普通 editable 安装和独立 venv。原导出、原 B3、旧 H0 动态库及共享默认安装均不改动。

默认 MCP 观察中的 catalog 为 `61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8`，只声明 scalar ABI。新候选 catalog 为 `ecbaecaa9cf622ce7a0c3513a8da9861998176f55c9c45a6bb82b7ff9c22cf29`，具有显式 borrowed snapshots。二者没有合并或替换关系。既有 scalar profile 的原始完整 artifact 在本目录保留并作为拒绝边界输入；不能把新候选结果称作默认 scalar 安装已部署三借用。

所有非空 `HEPTA_HIA_*` 选择环境都导致本次资格停止；脚本不删除管理者的选择、不寻找备用 owner。来源清单、安装路径、distribution 的 editable direct URL、解释器和前后源码身份均保留。失败不改换 profile 继续运行。

## 2. ABI、数值和消费边界

原 H0 科学源码逐字节不变。Core 长度仍是输入 120、输出 64、工作区 0 字节。此次独立 wrapper 上限预先设为 **128**，因为原拒绝集合包含输入 121、输出 65 和工作区 1 字节，必须让这些原案例进入 Core 的长度拒绝。新增 host wrapper 越界检查是 129；没有删减、改写或调整旧案例。

`f0` 的三个参数是 `readbuf, mutbuf, mutbuf`，返回 Core `u32`。真实机器入口返回 packed `u64`，高 32 位是 ABI status；公开 runner 先检查高位，再交付 Core status。本消费者只接受公开的 `returned`、确认终止、精确单个 `64` 或 `0xffffffff`，没有把 packed 返回值截断成成功。原 Core 的 scalar helpers `f1/f2/f3` 也会出现在直接后端的导出表中；本消费者固定只调用 `f0`。

输入中的 W 是有限有理测度的未归一化整数质量表示，不能解释成必须来自 W 个样本。成功输出保留三动作整数分子和共同正分母；消费器检查范围、输入尺度/质量绑定、首个最小值平局规则和完整字节身份。W=0 保留形式 HOLD 和零分子，公开可执行 `action` 为 `None`。Core 拒绝要求整段 A5 输出未写入，同样不产生动作。

消费者在派发之前或已确认 native 终止后释放租约。派发异常、终止不确定或释放操作不确定时，返回带原租约身份的 `ConsumerIndeterminate`，不产生动作，也不自行重派发。无法证明终止时保留租约，等待观察原操作。本次没有故意制造一个无法终止的真实子进程；六个保留返回值故障仅验证返回完整性拒绝，不能冒称实际未知终止恢复试验。

这些结果是数值观察。它们不是 Cell checkpoint、commit receipt、评分签名或执行授权。本片不写 Agentd/MEM，不创建 scorer/Generator/Evaluator/Observer 证据，也不执行实际 MEM 调用。下一 owner 适配仍须把读集、当前性、持久化提交和实际评分消费接起来。

## 3. 先冻结的验证和成本

旧 `verify_cases.qualify` 只通过 collector 枚举原 2,549 个输入，保持原组次序：1,620 小网格、600 边界、256 固定 LCG、16 凸包端点、57 拒绝。Collector 不调用旧库。它使用原独立 signed 整数实现和两个固定 Fraction 参考计算期望输出。然后按原顺序分成 `512,512,512,512,501` 五个 workload。

每个 workload 从同一 canonical Core 建立 identity baseline 与 candidate，经公开的 Core admission、精确 Core identity、实际 emit、完整 encoding 重生成检查、双臂 evaluate 后，才申请新任务 slot 的采用。这里的研究 objective 在首次执行前明确允许 unchanged 且不要求 net benefit；旧生产 policy 不变。要求 baseline/candidate 完整机器 image 相同、artifact_bytes 结果 unchanged。没有参数优化或正收益结论；未知外部成本仍是 null/incomplete。

固定计划为 10 次 emit、10 次 encoding 重生成请求、5 次实际 adoption。公开 batch runner 两臂共测量 5,098 次 f0；另有 10 次消费者实际租约调用，共 5,108 次。租约序列包括三种动作、有效零值、零质量、最大域、两类 Core 拒绝，以及关闭/重开 service 后的正常和拒绝重放调用。冷调用是新的确定性数值调用，不称为零成本 receipt replay。

额外固定 8 个 host/API 拒绝，其中 5 次实际 `invoke_lease` 请求在前置校验被拒绝，不计为 f0 执行；另外 6 次修改保留真实返回值的诊断不调用 HIA。成功路径共有 11 次 acquire 和 11 次 release，结束时五个 slot 都不能遗留 active lease。任何失败停止一次资格，保留已有记录，不把未执行的预算当成本，也不自动重试。

Batch API 提供实际每段完整外部缓冲的 SHA256，独立参考提供对应全部期望字节；它不公开每个 batch case 的原始输出 artifact。10 次 lease consumer 则由真实 service 为三个实际缓冲产生 `invocation-buffer` artifact，完整字节及引用都保存。二者证据粒度明确区分。

## 4. 可复核产物与结论范围

准备阶段保留资源 archive/manifest、venv/install 原命令和结果。资格阶段创建新结果目录，保留 `START.json`、`PROTOCOL_AT_START.json`、`SOURCE_AT_START.json`、`INSTALLATION.json`、`FRAMES.json`、canonical Core、每次公开请求/回复或异常、所有引用 artifact 原字节与索引、五份 workload 结果、`BINDINGS.json`、`LEASE_OUTPUTS.json`、拒绝记录、冷启动后 slot 状态及 `SOURCE_AT_END.json`。异常同样写 `ERROR.txt` 与 `RESULT.json`，并保持外层失败状态。

Core admission、identity equivalence 和 encoding 检查各自只保留公开声明的范围。Encoding 重生成不是独立 machine refinement。直接后端确实生成机器码和 ELF，但本路线的编译/封装仍有 Python host 与 GNU ld，不声称 self-hosted。此有限资格不证明整个 HIA 语言、无限时域规划、一般学习、生产 owner 事务或 RSI；没有新增 D/E、训练或事后案例选择。
