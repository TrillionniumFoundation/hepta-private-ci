# Pocket4 catchup 拒绝条件与一次只读诊断的保留失败

## 本次结论

已在固定安装来源 `9682ccade08f936c1ffe48952e3036d06244a684` 中定位 `IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID` 的六处赋值条件。现有服务日志只保存顶层 reason / exit 6，不能区分这六处，也没有原调用的 OMS/HFX/config 内容身份。本次没有证据支持修改订单、现金基线、账本或风险检查。

获审的一次只读诊断已经执行，原 H `1a29f22796c-d253-c33d` 为 **durable FAILED / exit 1**。程序在读取 journal 正文前发现文件为 **53,092,563 B**，超过冻结的 **16,777,216 B** 物理文件上限，按原合同以 `SOURCE_EXTENT_LIMIT` 停止。journal 正文读取、记录解析、六类业务谓词求值均为 **0**。这不是一次“六类均未触发”的结果，也不是生产 journal 损坏的证据。

观测时间为 **2026-12-22 19:02:47.075815 UTC**，对应 **2026-12-22 14:02:47.075815 America/New_York（EST）**。没有扩大上限、换请求身份重试、启动服务、请求 broker/行情、调用模型或修改生产文件。

## 原源里的六个同码条件

E1–E6 是本报告的源定位编号，不是已保存服务日志中的子错误码。精确顺序、先行身份筛选、去重和零成交规则见 [SOURCE_DIAGNOSIS_ZH.md](SOURCE_DIAGNOSIS_ZH.md)。

| 编号 | 精确拒绝条件概要 | 当前是否已求值 |
|---|---|---|
| E1 | 合格 execution 的非空 correlation 与 submission 不同。 | 未到达 |
| E2 | execution 的方向正规化后与 submission 不同，或不是 BUY / SELL；只将 BOT / SLD 映射为 BUY / SELL。 | 未到达 |
| E3 | 达到原数量的完整 execution 对应 instrument 不在现金基线中。 | 未到达 |
| E4 | 更新后的累计 delta 非有限、超过原 gross 门，或 baseline + delta 非有限。 | 未到达 |
| E5 | accepted submission 既没有合格完整 execution，也没有合格且无冲突的零成交取消。 | 未到达 |
| E6 | evaluator 成功后，调用方的现金基线后置检查失败。 | 未到达 |

E5 不能直接解释为“没有成交”。身份不符的 callback 可被跳过；多个 partial callback 在这段 catchup 中不会被累加成完整成交；零成交取消另有严格的身份、epoch、时间、数量、状态和冲突检查。它们都是源中可能的证据形态，本次没有判断现场实际属于哪一种。

固定源的 `Start()` 在 catchup 失败时还没有进入后续 adapter / snapshot / IPC-ready 阶段，因而与既有 gateway execution-readiness timeout 在控制流上相容。跨服务短日志不能证明所有超时都由这一原因造成。源中的 `OmsJournal::Replay` 会 flush 和 fsync，本次没有调用它，也没有调用 `Init`。

## 实际读取和停止位置

| 对象 | 本次实际正文读取 | 可确认的事实 |
|---|---:|---|
| 固定 execution.env | 1,162 B | 整体 SHA 与冻结的既有配置来源一致。 |
| HFX 基线 | 119 B | 已完成有限格式及初始基线字段检查；仅输出布尔和完整文件身份。 |
| 可选 restart checkpoint | 192 B | 本次存在；已完成有限格式和加载后基线字段检查。 |
| OMS journal | **0 B** | 仅打开后 fstat；53,092,563 B 超过原物理帽，未解码、未解析。 |

合计正文 **1,473 B**，成功打开四个目标描述符。输出保留配置布尔、初始/加载后的基线布尔、文件身份和成本，没有输出账户、现金、订单、journal 正文或逐值 hash。

失败发生在 journal extent 门，最终 `stable_all()` 尚未执行。基线字段检查已经发生，但不能称四文件已通过前后稳定检查，更不能称当前持久化状态已完整合格。`current_projection_qualified=false`、`complete=false`、`historical_exit6_input_identity_proven=false` 均保留。六类的 evaluations / violations 全为零，只表示尚未求值。

本次也没有读取当前进程 environment 或还原完整 systemd 覆盖规则。它只能代表固定配置来源的一次有限读取，不能冒充以前某次 exit 6 的同批输入；即使未来各文件分别稳定，也不自动形成跨文件原子快照。

## 原请求、资源与完整输出

| 项目 | 保存事实 |
|---|---|
| 唯一 request key | `wsp0b80-pocket4-current-catchup-predicates-once-v1` |
| 原 H / 主机 | `1a29f22796c-d253-c33d` / pocket4 |
| 原终态 | failed，exit 1，非 timeout / cancel，automatic_retry=false |
| 输出 | stdout 3,807 B；stderr 0 B；两路均完整、已同步、无截断，durable=true |
| 终末自 CPU | 0.021770463 s |
| 终末 wall | 0.009897698182612658 s |
| 峰值 RSS | 21,032 KiB，单进程 `ru_maxrss` |
| 原 CPU / wall 门 | CPU 20 / 21 s；alarm 25 s；H timeout 30 s；成功验收 CPU <19 s / wall <24 s |
| 原内存与调度 | AS 384 MiB；H MemoryMax 512 MiB；单 CPU affinity；25% CPUQuota；nice 19 |
| 业务/副作用计数 | 模型、训练、broker / quote、服务调用、Replay / Init、生产写入均为 0 |

终末资源记录是在 RESULT flush 后采样，最终成功还要求完整 TERMINAL flush 后预算门与 H durable exit 0。本次原 H 为 exit 1，因此资源很小也不能改写为诊断成功。

## 可复核身份

- `probe_current.py`：30,765 B，SHA256 `5d90042d0eefa05955d3777faeaa3c50e5406fec1d70557d0ad75c0c1d483589`。
- `PROTOCOL_FROZEN.json`：4,514 B，SHA256 `a1d84a5bc1d72f5314883dc5260728498a1bbf5ef6504c9a972851caff6877d4`。
- `ORIGINAL_STDOUT.jsonl`：3,807 B，SHA256 `1b60eb647d73e43a51cb26f0f7e52033457971fc04db31e9b63d98d892905938`。
- `RESULT.json`：4,349 B，SHA256 `986d33599f8084121a063c2a8d8382b0984f40f80583eee892db8a5fc1e32d87`。此文件是完整原 stdout 中 RESULT 的格式化保存；原 stdout 本身一并保留。
- `SAVED_H_TERMINAL.json` 和 `H_ORIGINAL_*.json` 保存原控制器身份、完整原工具回执和实际终态。`ORIGINAL_OUTPUT_READBACK.json` 记录本地纯字节恢复核验，未重新运行谓词。

原审批/输入设计保存在 `ROOT_FINAL_SOURCE_REVIEW.json`、`REVIEW_INDEX.json`、`PROTOCOL_DRAFT.json` 和 `METHOD_AND_SCOPE_ZH.md`。其中“准备状态”“审阅待完成”等文字是执行前冻结历史，最终授权、实际派发与失败状态以原审阅、冻结和 H 回执为准，没有回填改写原设计。

安装来源说明仅到实际 ExecStart、既有安装 manifest 的 source commit、三个独立 leaf 和固定 Git 文件；本次没有重新 hash execution binary，也没有补做构建证明。`SOURCE_REVIEW_PINS.json` 保存完整边界。

## 后续边界

目前源码定位已经把笼统 reason 缩小为六类明确条件；当前数据诊断仍为 **UNKNOWN / incomplete**。若继续，需要对已观测 journal 大小重新制定独立、明确的流式读预算，并保留本次失败；不能截取一段 journal 后声称完成原 Replay 语义，也不能默默扩大本次冻结上限。这份交付本身没有启动后续读取或服务修复。

Git 交付只含审阅文档、诊断源、协议、脱敏结果和原 H 控制记录。账户/现金/订单/OMS 载荷没有持久化到本地或上传。Library 配额限制仍保留，本包未宣称新增 Library 保存成功。
