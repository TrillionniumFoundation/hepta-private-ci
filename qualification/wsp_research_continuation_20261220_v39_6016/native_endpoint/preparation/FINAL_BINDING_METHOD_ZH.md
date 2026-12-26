# 唯一 native 末点 RN32 与原 46,686 门：实际绑定及本地执行封套

本文件只冻结已经完成的上游执行与接下来一次独立诊断。准备阶段没有导入科学模块、解码数值数组、执行 RN32、创建模型候选或重新计算任何约束。下一次科学调用必须由 root 对完整实际请求准入。

## 1. 已经发生的上游事实

上游唯一 key 为 `wsp601614-q147-native-fixed-sweep-20261220-v1`。原始工具观察保留外部 session 39584、真实终态 exit 0；原 PROCESS_RECEIPT 保留 child exit 0、timeout false。原 RESULT 保留 27 个 target、一次 sweep、全部 13,459 行提交及一次原 native 后验。它没有创建 F32 模型。

原 POSTCHECK 的收紧内域存在 29 个负 slack，R4 通过。这里保留完整原件，不把这次原生规划改写为内域成功。根的独立原字审计已核对 17 件实际保全产物和 55 件逻辑原件；HIA 的独立保存字节审计也一并保留。新的诊断不重复这 27 次调用或该次后验求值。

唯一允许消费的对象是原 PACK_MANIFEST 的第 53 项 `native_outputs/26.bin`：129,224 字节，SHA-256 `9860c4605d92e37e019dc6ca9142b685e4e166ac5fb9deca9011852c81ccc822`。其中 offset 384 的 1,176 字节是绝对 Q147，不是相对 q0 的增量；其 SHA-256 为 `0a98bb8a23a8d1f3d81eb65010b087e30a24194ac422d47f9b0c056ab9507f77`。

此次准备完整读取并核验承载它的 DATA_05.bin（4,194,304 字节），按原 manifest 的 offset 2,519,496、长度 129,224 提取，并与 HIA 已保存的末端副本逐字相等。未重新解码所有 55 件对象。ENDPOINT_EXTRACTION_RECEIPT 明确区分此次完整 carrier 校验和上游已经完成的全产物原字审计。

## 2. 终态字段绑定

ENDPOINT_EVIDENCE.zip 包含 10 个核心原件和 5 个实际终态／保存原字回执。每个成员都有全长 SHA；没有目录或隐含额外成员。

| 语义 | 原始回执及字段 | 必须值 |
|---|---|---|
| 子进程真实成功退出 | NATIVE_PROCESS_RECEIPT.json / child_exit_code | 整数 0 |
| 外部工具观察父执行成功退出 | NATIVE_EXEC_TOOL_OBSERVATION.json / terminal / exit_code | 整数 0 |
| 子进程没有超时 | NATIVE_PROCESS_RECEIPT.json / child_timed_out | 布尔 false |
| 全部实际保全产物已完整读回核 SHA | NATIVE_ROOT_FULL_BYTE_REVIEW.json / all17_actual_artifact_full_SHA_verified | 布尔 true |

最后一项的含义是当前本地实际保存产物完整可读，并有根及 HIA 的完整读回证据。它不是官方 Colab collect attestation。根的相同原回执还保留全部 55 逻辑对象完整 SHA 已核验；PACK_MANIFEST、完整 27 个原 CALL_RESULTS 及原结果之间由既有绑定器在科学调用中再做固定的身份／计数检查。

NATIVE_LOCAL_ARTIFACT_MANIFEST 也完整保留，但仅文件存在并不代替上述真实外部终态和原字读回证据。此次没有伪造 provider receipt，也没有追认任何旧云端 unknown 状态。

## 3. 科学源码和唯一对象不变

root 已审阅的三个模块 endpoint_binding.py、freeze_native_endpoint.py、native_endpoint_worker.py 及六个复用 helper 全部逐字不变；原 SOURCE_BUNDLE.zip 也逐字不变。Neuron 已对三模块、guard 和六 helper 完成独立静审，未导入或运行它们。

实际协议从 SOURCE_ONLY 模板仅补充上游原件 pins、真实字段路径、已完成 metadata 的 decode_expectations、输入字节总量及本地场地声明。entry 的唯一变化是把未绑定占位符替换为实际协议 SHA。完整最小 diff 单独保留。

同一次 common compilation 的八个原件不变：H_OLD、H_NEW、组 ID、行身份、RHS、参数、原模型和 exact contract。输入另外加入 ENDPOINT_EVIDENCE.zip、原 SOURCE_BUNDLE.zip 及最终协议，总共 11 件、6,767,765 字节；每件不超过 4 MiB，总量不超过原 8 MiB。

下一次调用仅允许：一次绑定、一次共同数据加载、对唯一绝对 Q147 的 147 个坐标各一次整数 RN32、147 个独立相邻数核验和实际 F32→F64 提升逐字核验、一次写入隔离候选并重新读取全部 196 个存储头字，以及既有 exact_shared_final 的一次原门检查。

46,686 项为 13,165 活动比较、17,116 常量比较、16,404 固定 B trust 项及 1 项完整 196 字 R4。新端点的内域、outer box、原完整合同各有独立字段。收紧内域失败不会触发换末点、取起点、裁剪、再求解或第二候选。合法有限存储完成而原门失败时，仍完整保全唯一拒绝候选及真实负结果；不会授权采用该模型。

## 4. 本地封套与成本

本次是新的固定末点诊断 key `wsp601614-q147-native-final-rn32-original46686-20261220-v1`，不是原 native 调用重放，也不是旧云任务重投。只使用一个 create-only 本地执行目录和一次 Popen。父进程只读取原字节／JSON、设定限额和保存原两流，不导入 NumPy 或任何科学模块。

科学子进程在执行 entry 前设置原限额：CPU 软 45／硬 46 秒、wall 60 秒、AS 1 GiB、FSIZE 4 MiB、NOFILE 64、CORE 0、一核、nice 15。原 worker 内部预算仍为整个进程 CPU 40 秒、entry wall 55 秒。额外子进程、线程和网络限制沿用已审 guard。没有扩大科学预算。

封套以原共同编译本地 wrapper 为基线，仅修改任务／输入／上游证据绑定和收集封套；七个公共 helper AST 不变。父进程的 fork 后 CPU 软 10／硬 12 秒、AS 256 MiB 和整个 wrapper wall 75 秒不变；清理等待最多 3 秒。两件正式产物的总收集上限按本次协议为 12 MiB。科学目录内部原 32 件／3 MiB 总限额不变。

此 wrapper 的子进程 CPU 统计是 Popen.wait 之后的 RUSAGE_CHILDREN 差值；它没有显式调用 wait4 API。父进程、子进程、各科学阶段及包封成本分别保留。上游 HIA 的实际 wait4 统计仍保留在其原始回执中，二者不混称。

失败或超时均保留完整已有前缀、CLAIM、两流及可用回执，不自动重试，不换 key，不扩大预算。若最后原合同通过，结论也仅覆盖冻结共同数据上的存储头合同；Actor、NDU、真实模型整条推理、未曝光 OOS 或部署资格仍未获得。

## 5. 实际请求与复核文件

根需要审的新增内容为 LOCAL_ENVELOPE_FROZEN.json、run_once.py 相对旧 wrapper 的完整 diff、PROTOCOL_BINDING_ONLY.diff、ENTRY_BINDING_ONLY.diff，以及 EXECUTION_REQUEST_FROZEN.json 的唯一 argv。FINAL_READY.json 汇总所有实际源、输入和原件 pins。原 SOURCE_ONLY 准备包与上游所有实际原件保持不变。

本次准备和冻结工作不是训练或科学实验。所有科学计数在准入和真实 dispatch 前仍为零。
