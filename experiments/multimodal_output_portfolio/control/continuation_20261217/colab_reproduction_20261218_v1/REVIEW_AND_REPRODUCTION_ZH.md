# 旧 Colab 19 件验收入口与独立复现的静态复核

## 结论

建议 ROOT 在正常 `hepta-compute plan` 准入后，做一次独立的新 reproduction request，沿用冻结的 18-cell 科学协议和原 16,229 B wrapper。旧 runtime 的恢复路径已经出现明确终态错误；继续查找同一旧 runtime 不会补齐科学证据。新的运行必须以新的 transport request、provider allocation、adapter job、payload 和输出锚点记录，不能把它写成旧 19 个文件的恢复，也不增加独立训练种子的数量。

此包只做 Git / 本地原件读取、字节身份核对、静态推导和计划准备。没有调用 H，没有执行科学代码、模型、auditor、测试、AST/import，没有 Git 写入。`RUN_REPRODUCTION_PLAN.json` 的 `admitted=false`、`executed=false` 保留；实际是否启动由 ROOT 依据正常 planner 的当前结果决定。

## 已确认的旧执行结局

ROOT 的 collection-only v3 是 `1a288385710-774e-4b07`。本审读到了实际 terminal receipt：`failed`、exit 2、无 timeout、stdout 88 B / stderr 383 B 全量持久化且没有截断。stdout 的错误码为 `COLAB_FIXED_CLOUD_RUNTIME_NO_LONGER_EXISTS`。空间预检成功，实际可用 44,357,861,376 B，大于原要求 1,073,741,824 B，因此本次失败不是该空间门拒绝。

原 CAS 的正常只读搜索记录完整遍历了其授权普通文件范围，只有 stdout 与空 stderr 两个 SHA 文件；旧 17 ZIP / 2 JSON 仍未取得。此前 provider 科学终态成功和 444 B stdout 的 `scientific_complete=true` 仍是原历史事实，不能由收集失败改写成科学训练失败；也不能由 stdout 替代实际结果、数组和权重。

旧 collector v2 的正式 retirement 已读：`future_original_launch_fenced=true`、publication confirmed，历史执行仍 `unknown`，`current_process_quiescence_verified=false`。不把 fence 写成历史已成功、不把目录缺失写成业务输出不存在的独立证明。所有这些原件的绝对路径、bytes、SHA 和 Git 对象身份在 `SOURCE_REVIEW_CLOSURE.json`；没有修改 ROOT 的原件目录。

## 为什么一次新复现值得做

这项冻结研究直接检验：在同一实际参数位置上构造两个独立 shadow AdamW 候选，把辅助候选相对于 native 候选的额外位移投影到 native 梯度半空间，是否在同一架构和更新数量下改变真实四输出语义表现。若拿到全部数组，可独立核对 U、四输出共同正确率、auxiliary/media 差异、有限步回退、IID/OOD 配对差分。这个信息缺口目前来自旧输出不可取得；重复查旧 runtime 不能解决它。

复现保留三种子 11/23/37 × hepta/ordinary × native/factor/factor_projected，共 18 cell；每 cell 20 epoch、16 batch/epoch、320 applied update、640 shadow AdamW step；整个 cohort 是 5,760 applied / 11,520 shadow step。候选 epoch 0/5/10/15/20，以独立 select split 的平均 native U 最大、精确平局取最早，18 个选择全部冻结后才构造 IID/OOD heldout。没有换目标、延长训练、增加种子、改变 λ=.25 或改成 final epoch 作为主终点。

这个运行只训练初始输出的 active graph，不能直接证明动态 STOP/资源控制、全局 NDU 最优性或自然全模态大模型质量；同种子重物化也不是额外独立复制。投影方向与步长缩小仍未用 norm-matched control 分离。若效果不改善，原样报告，不能把“通过验收”定义为“必须有改善”。

## 源码与输入闭包

复用原 wrapper：Git `ed4c9449d72a32ff900ccb6124f01306461329f0`，SHA256 `6b09ad437608897f05be1b18be7b21bfbcdaf951285deea862603ee66cab7866`，16,229 B。它固定科学 commit `0258ddd19087b9b55c33b6df80abd253eb3ccf2c`。本地精确原件为 `source_originals/cloud_step_projection_bundle.py`，未改一字。

其固定科学 manifest 为 Git `748f3f661c36263132bfc49b665820759b04ae54`，3,561 B / SHA256 `12710d79c2158bbd1a8c2fb129adcb83fd87a4f9410e8cfcc0153e48d3d66ea7`。八个 source role 的 143,215 B 已全部逐 byte/SHA/Git blob 对上原 manifest。主 runner、contract、training、projection、preflight、protocol 均完整静读；base/helper 则读了实际使用的 generator、data、绑定和度量函数段，未把其余历史实验 main 冒称新一轮全文审计。

wrapper 的 10 个直接 PINS，加原 manifest 绑定的 `result.json` 与六个 checkpoint，共 17 个下载文件、1,375,667 B；六 checkpoint 合 424,449 B。`BASE_AND_SOURCE_INPUT_PINS.json` 已列出每一项的精确 repository path、task path、size、SHA。原 result 和 checkpoint 在本审仅依据完整原 manifest 固定身份，没有再次下载其实际 payload，也没有反序列化。

本次正常 Git repository API 的实际返回是 `private=false`、`visibility=public`，已存 7,872 B 原文 `source_originals/repository_metadata.original.json`。因此旧 prospective inventory 中“private per root”的历史假设不能当作现在的公开可达性结论。wrapper 仍只访问固定 commit 的 public raw URL；本审没有从新 Colab runtime 测网络，实际下载门仍由新运行验证。已读正常 router 对 Colab 明确拒绝 `--private-input-manifest`、Kaggle input refs 或 `--internet`；不添加这些参数，也不放入凭据。

## 正常启动计划与身份语义

`RUN_REPRODUCTION_PLAN.json` 给出完整 argv，建议的新 request 是 `ndu-generator-step-projection-20261218-reproduction-v1`。这只是准备值，尚未注册，也未假称在远端未使用。计划来源是现有已读正常 CLI；ROOT 应先以当前正常 help/plan 确认准入，再单次 execute，随后在同一新身份上正常 inspect / collect，collect cap 仍为 536,870,912 B。

新 source 仍是原 wrapper，19 个 artifact 名仍是 `_00.zip` 至 `_16.zip` 与两个 metadata JSON。原科学 `REQUEST` 字段留在 wrapper 内，用于识别冻结协议；它不是新运行的唯一身份。相同 specification 的 intent digest 可能与原请求相同，不能据此把两次运行合并。新 execute/manifest/terminal/router receipt 的实际 adapter UUID、payload、endpoint、kernel/session 和 bytes/SHA 是本次执行的新锚点。

原 wrapper 的 delivery 中 `scientific_source_reexecuted=false` 是硬编码字段。保持原字节会保留它，但在复现报告中不能据此声称“此次没有重新执行科学”。独立的新 execution provenance 必须明确 `new_scientific_execution=true`、`original_recovery=false`。读后处理的 auditor 自己不执行科学源，所以它自己的同类 false 字段只说明读者的边界。

不要给新输出填入旧 19 件的 SHA，不改旧 missing 状态，不复用旧 adapter/CAS，不覆盖旧 record，不修改 profile/锁/凭据/路由。正常 planner 若遇到账号占用、旧不明 effect、配额或 source conflict，应保留实际失败；本计划没有自动 retry 或新 key 规避路径。

## 32 MiB / 600 s / 480 s 是否成立

| 项目 | 原代码实际约束 | 解释 |
| --- | --- | --- |
| provider source | 16,229 B；现有 Colab gate 262,144 B | 有足够静态余量 |
| declared artifacts | 19；Colab gate 32 | 不需改变 provider 配额 |
| 17 ZIP | 每个严格小于 30 MiB | 低于 legacy 32 MiB 单文件门 |
| 两个 JSON | 每个至多 1 MiB | 也低于单文件门 |
| 全 19 文件 | 总量至多 512 MiB，超限 fail closed | 必须按新实际大小核；不能以旧大小替代 |
| source | cooperative 480 s，包含最终 hash/result/manifest 写入 | source import 在其本地计时起点以前，但 stage/provider 外层仍覆盖 |
| stage subprocess | 至多 487 s，并受 wrapper 剩余窗口约束 | 无重试 |
| wrapper | prearchive deadline 555 s；准备后须余 490 s | 准备约超过 65 s 会拒绝；555 s 不是完整归档阶段的硬 kill 边界 |
| provider | legacy 600 s | 整体最终外层限制，未切到 3600 s profile |
| arithmetic | 一张实际 T4，F32，TF32 off，deterministic；Torch CPU thread=1 | 不假称有 OS 单核 affinity 或 memory cgroup |

旧原件报告 stage 303.253993574 s、wrapper 312.97370915199997 s、cloud process 315.6379427909851 s；旧 19 件为 529,038,200 B，距 512 MiB 剩 7,832,712 B；连 provider logs 共 529,038,644 B，剩 7,832,268 B。这给“按相同协议值得一次正常尝试”提供历史依据，但不是新环境的时间/大小保证。科学源码会记录实际 Torch、NumPy、Python/CUDA、device、CUDA peak memory，并在源/成本/非有限/时间/完整性门失败时保留失败；不能静默换设备、精度、训练量或放宽时间。

存储也应分别预算：云上原科学输出加最终 ZIP 约需要两份文件量；本地 CAS、router artifacts、重建目录最多三份 512 MiB，建议验收前留至少 2 GiB 实际空闲。旧 44.3 GB 的只读空间观测不是新的 reservation。主体 source 不提供进程 RSS/cgroup 硬上限；不要从“模型很小”推导实际内存验收已经通过。

## 复用现有验收代码，不重建框架

| 入口 | bytes / SHA256 | 精确用途 |
| --- | --- | --- |
| `verify_provider_cache.py` | 8,625 / `371ba3551ca57e1a3d2e40c4163d281358d30713798a3551b3ab8d9b45abf5fc` | 三外部锚点 + 21 CAS 项，调用 sibling `multipart_core` |
| `multipart_core.py` | 8,958 / `2a64854683613182a4e5ce23740d6a123dab522ba8e23711327bf7fcf21e8f73` | ZIP/chunk 安全重建；原始 wrapper SHA 门 |
| `verify_transport.py` | 12,981 / `b38b22e7369d2f48e4f7e0e447dbf78d770bce8147d78c0fddc31204c57a85ab` | 正常 collect 之后，外部 SHA 锚定 router receipt 和 19 件 |
| `audit_step_projection.py` | 38,268 / `2feba025fee6b6cd7df325b96dfa15fdafcb7c5bb68152c47ce881b14350665f` | 实际科学 JSON / NPZ 的独立数值复核 |
| `science_metrics.py` | 12,499 / `306f8ce973ecc7013d1477b841acbdb7d9d87727f8daade64fee35129607d995` | NumPy header 验证、四输出 float64 度量、解码与误差比较 |

五份都是已发表原件的本地精确副本；Git 对象 ID 在 `ACCEPTANCE_ENTRYPOINTS.json`。该文件给出所有 CLI 参数，不猜远端 Python/NumPy 路径。stdlib verifier 只需要实际可用的 Python；science reader 需要实际可用 NumPy。模块须保持 sibling 关系；直接加 Python `-I` 会移除 sibling import path，不能无说明套用。

优先在正常 collect 成功、保存新 router receipt 原字节并从外部核定其 SHA 后，执行现有 `verify_transport.py`。它需要 `--artifacts`、全新 `--output`、`--router-receipt`、`--router-receipt-sha256`、新 `--transport-request-id`。若选 provider CAS 路线，保持现有 `verify_provider_cache.py` 的三锚点接口，用新 manifest / terminal / execute 的实际 SHA 和新 adapter CAS；旧锚点只用于旧原件，不能挪给新运行。

两条路线均逐 ZIP 原字节 hash、核 exact declared part set、只接收 ZIP_STORED 非加密普通 chunks、核 chunk offset/bytes/SHA 与 CRC、拒绝 traversal/重复成员/额外成员/目录冲突，重建后每文件核 hash，最后重核保留输入。provider `multipart_core` 额外直接核重建 wrapper SHA；router `verify_transport` 没有这个单独最终门，后续 science auditor 会在读结果之前严格核 wrapper 与八 source SHA。

`EXPECTED_COMPLETE_FILESET.json` 给出从原源码导出的完整 181 路径：167 科学文件，其中 109 NPZ、36 PT、22 JSON；另 14 个 source/log/provenance 文件，inner manifest 应有 166 项。现有 verifier/auditor 本身没有一条强制“正好 181 项”的门，ROOT 应将实际成功 integrity report 的路径集合与该文件逐项比较，不能只比一个总数。所有这些数目目前仍是源导出，尚未冒称实际收到了新文件。

随后固定完整 integrity report 的原字节 SHA，调用原 `audit_step_projection.py --root ... --transport-report ... --transport-report-sha256 ... --output ...`。它使用报告中的实际文件身份，核 18-cell/selection/event/cost/trace，读全部 109 个预期 NPZ，进行 498 次 output recomputation、233,472 request rows 的度量，核全部 5,760 条记录的 scalar training trace 和 36 个 paired contrasts。预计被实际使用并最终重新 hash 的文件是 141 个，仍以运行报告为准。

float64 重算与存储的 float32 比较使用冻结容差；保留近似平局导致的 argmin 差异。主结果仍是原 select 选择的 epoch；只有本来选中 epoch 20 的 cell 能给出原有 epoch-20 heldout sensitivity，不能补造其余项。结果变差或出现有限步 regression 都应原样保留。

## 资源估计和未执行边界

完整 transport 是流式 hash/chunk 重建，约三次读 529 MB 加至多 512 MiB 写，不需 GPU；实际时长由存储决定，通常是几十秒至数分钟。science reader 不执行模型或 Torch，但模板 MSE 静态工作量约为 2,629,828,608 个差值平方元素；一 CPU 下也是几十秒到数分钟量级的计划估计，不能引用原合成单测 0.2 秒冒充实际科学审计成本。

单个 selection NPZ 的源导出 numeric payload 为 11,171,840 B；reader 单 NPZ 压缩和展开的硬字节门均为 128 MiB，实际内存还含多份数组、float64 score 临时量、JSON/Python/NumPy。数百 MiB 是计划估计；可交 ROOT 对一个物理 1 GiB、单 CPU、transport 240 s / science reader 360 s 的独立外部监督方案作准入，但这些不是原代码已有的硬限，也未被本审执行或授权放宽。文件中明确保留 `admitted=false`。

auditor 不读 `.pt` pickle、不执行神经网络、不重放 AdamW vector/moment/actual-assignment；真实模型推理重放及独立优化器向量复算仍未完成。文件验收也不核实际 cloud resource release：尤其 router helper 只记录 `router_state`，没有强制 COLLECTED 或验证 release effect。生命周期最终状态须由正常 hepta-compute 原回执另外证明，不能由 transport hash 报告推导。

## 可交付文件

`RUN_REPRODUCTION_PLAN.json` 是 ROOT 复现决策的精确参数；`ACCEPTANCE_ENTRYPOINTS.json` 是既有 reader 的入口与边界；`BASE_AND_SOURCE_INPUT_PINS.json` 是 17 输入闭包；`EXPECTED_COMPLETE_FILESET.json` 是完整结果集合；`SOURCE_REVIEW_CLOSURE.json` 是此次实际读取/哈希范围。`source_originals/` 与 `frozen_science/` 保留原字节，未写入任何新的算法实现。
