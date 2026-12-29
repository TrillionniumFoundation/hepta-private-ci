# Desktop checkpoint receiver 实际路径恢复与 selector 绑定审查 V2

## 结论与本片边界

**原 desktop receiver 的请求、完整源码、冻结 PLAN、正常终态和完整两流现已恢复并逐字核验。** 这使 selector 的 desktop 路径不再依赖模板推测。原 receiver 为 `1a2b790494a-d253-3db68`，正常终态 succeeded / exit 0，complete、durable、terminal publication confirmed，stdout 104 B、stderr 0 B；无 automatic retry、timeout 或 cancellation。原 stdout 为 `passed=true`、`stage=complete_original_byte_admission`、`new_scientific_calls=0`。

本片仍未直接读取 receiver 生成的 transport receipt、binding、RESULT、PROCESS 正文，亦未读取 desktop 16.5 MB ZIP、展开的模型数组或 CSV。它们的**实际运行绑定路径**已由原请求和 PLAN 确认；当前内容身份与执行后是否保持不变，须由 root 按下述小文件清单读回。因此本片不宣称已经代 root 完成 selector 资格，也不填造 transport receipt 的 bytes/SHA。

V1 完整保留。V1 所记“当时本机未定位原件”是正确的历史状态；V2 使用 root 此后从真实 H job 目录取得的新原件，不把它们追认为 V1 当时已经找到。

## 1. 原字身份与启动关系

| 原件 | 字节数 | SHA256 |
|---|---:|---|
| 原 runtime `request.json` | 4,644 | `14d8deaea02de8609711441e4a6d087ea0e88d94bb922eda88c805b92dee7b68` |
| 原 `PLAN.json` | 5,121 | `ae1cafd94f63771666dd97c4830c93ed015b37b1bd18017c7326caed8c05fefc` |
| 原 `receive_checkpoint.py` | 23,521 | `38de53a5061bbce768729e64dfa8909ef4cc10e9972bd6d62dd89a4ddfda2539` |

每份正文均从 `files[].text` 原 UTF-8 字符串直接编码，核实际 `size`、完整 SHA、`eof=true` 与 `truncated=false` 后原字保存；未通过 JSON 重新序列化正文。外层工具返回也完整保留。H 返回明确 `atomic_snapshot=false`：本片不声称三文件属于一个原子文件系统快照，而是逐文件核实际版本，再核请求中固定的 source/plan SHA。

原 runtime 请求路径：

`/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs/1a2b790494a-d253-3db68/request.json`

原请求的 `args` 以 `-I -B -S -c` 调用完整 inline installer，随后传入原 stdin SHA `387787871b65448c2961ff9d875ba78d7e58744af0f8b384308371f942da86f7`、上述 source SHA 和 plan SHA。installer 原文限定八个目标文件、逐件 create-only、文件及目录 fsync、全字 readback，再执行固定 receiver。源码中不调用模型、媒体、目标或选窗 API。原请求与恢复 status 的 job ID 和 launch nonce 一致。

该 `request.json` 是 HeptaRuntime 内部实际请求记录，含 job_dir、request_digest 等字段，**不含原 exporter 的 `idempotency_key`**。不能把它直接塞入 selector 所需的 `normal_originals.request`，也不能重新包装后冒称原 process_start START 返回。本片没有取得 receiver 原 START 外层返回；其内部请求和实际终态均按原角色保留。

receiver 原资源为 180 s normal、CPU 90/120 s、512 MiB、1 CPU、nice 15；解释器为原 desktop codec Python 3.12 入口。不是新 CPU-28 模型解释器，也不是 ROG Python 3.14。

## 2. 完整实际路径映射

令 `W` 为实际已安装 windows 根：

`/home/qian-qi/HeptaRuntimeTasks/ndu-modal4-prospective-windows-29c21622-20261226-v2`

令 `D = W/root_checkpoint_transport_destination_v1`，令 `S = W/checkpoint_export_original`。

| 用途 | 实际路径 |
|---|---|
| receiver 固定 PLAN | `D/PLAN.json` |
| receiver 固定源 | `D/source/receive_checkpoint.py` |
| receiver 工作输出根 | `D/first_receive_v1` |
| transport receipt | `D/CHECKPOINT_TRANSPORT_RECEIPT.json` |
| 已生成 checkpoint binding | `D/first_receive_v1/CHECKPOINT_EXPORT_BINDING.proposed.json` |
| receiver RESULT / PROCESS | `D/first_receive_v1/RESULT.json`、`D/first_receive_v1/PROCESS.json` |
| 完整 ZIP 回读报告 | `D/first_receive_v1/COMPLETE_ARCHIVE_READBACK.json` |
| receiver 源后验 | `D/first_receive_v1/SOURCE_AFTER.json` |
| 原 exporter 四份 normal | `D/normal_export/{REQUEST,START,STATUS,LOGS}.original.json` |
| desktop 整 ZIP | `S.original.zip` |
| desktop 原 exporter receipt | `S.RECEIPT.json` |
| desktop 原 EXPORT_RESULT | `S/EXPORT_RESULT.json` |
| desktop 原 MODEL_FREEZE | `S/MODEL_FREEZE.proposed.json` |
| desktop 原 FILE_MANIFEST | `S/FILE_MANIFEST.json` |
| desktop 原 checkpoint NPZ | `S/CHECKPOINT_WORDS.npz` |
| 原压缩输入 | `D/incoming/EXPORT.original.zip.gz` |

机器可用的绝对路径已全部展开在 `ACTUAL_PATH_MAP.json`。此表的依据是这次已恢复的实际运行请求/PLAN，不再是旧候选路径。

### 对应完整 bytes/SHA

| 产品 | bytes | SHA256 |
|---|---:|---|
| 整 ZIP | 16,544,849 | `562be4437d2a7459cd51b827daaf43cea5b46ca24c441ffeff0afb258f592235` |
| 原 exporter receipt | 1,115 | `b6ae142c14ad46ee43258f8b4e11f868c979a30d76de6ef853f5106431254d69` |
| EXPORT_RESULT | 26,921 | `344d2796545b58d352edbe5d23ed92671cb55d53f70fcc1d190f8588ef793fa4` |
| MODEL_FREEZE | 24,925 | `e36b40dd9e54f2964c37a6ff94a8abdcf0698d2c85446ec7d8ab89162e9ba1ac` |
| FILE_MANIFEST | 6,107 | `79597567c9443dd8f4359f0490b87df9a5d4dc53d6f879f542c2651cff350b81` |
| CHECKPOINT_WORDS.npz | 7,039,982 | `558bf5238b608f08e05fbf2aba05b0c12e6e8a516c5622c41e4d7bba9ed85bd7` |
| gzip 输入 | 7,555,399 | `8414272f6834fb6b3e549fcc2f0c7e4c6ee65de0b195e6c40714fe9613ac41af` |

PLAN 的上述 pins 与本机已发表原 exporter 小原件/receipt 一致。整 ZIP 包含 39 成员、展开总字节 16,538,951。这里的 NPZ 身份仅作字节元数据，不加载数组。

## 3. 两套 normal 不能混用

Selector `pp_admission.admit_export` 的 `job_id` 必须继续是原 exporter **`1a2b742e59a-d253-3d4b6`**；`normal_key` 必须是 `ndu-modal4-checkpoint-export-first-29c21622-20261226-v2`。这四份 normal 的内容身份如下，路径使用上表 `D/normal_export/`：

| 名称 | bytes | SHA256 |
|---|---:|---|
| REQUEST.original.json | 1,653 | `db3e294440b3cbb091282556f183384d2f76055742faf36d25d0721e73b251a7` |
| START.original.json | 2,622 | `67fb22318bb42a596219c384c119a5e16b43e746790848ffdf7c0970e51540af` |
| STATUS.original.json | 908 | `73d2da3ed413c854891e825d6a3f4281a1aab3f06a0d55e1ea54b4c71574d3e3` |
| LOGS.original.json | 691 | `e74859f1e9e4a899b78280ac5478d4e827acbc040e4782a1a8b130c8356185ce` |

Receiver `1a2b790494a-d253-3db68` 的请求、104/0 终态是运输执行证据。它们不替代 exporter 的 REQUEST/START/status/logs，也不替代 exporter 成功 receipt。

`root` 仍为原 ROG export 根：

`/home/qian-qi/work/ndu-modal4-prospective-bridge-source-29c21622-20261226-v2/first_checkpoint_export_v2`

`staged_root` 才是 desktop 的 `S`。不能把两者互换。原 MODEL_FREEZE 中 checkpoint 路径仍是 ROG 路径；消费者用相对原 root 的成员名映射到 S，不改 MODEL_FREEZE 原字。

## 4. 最小待读控制与 root 准入建议

第一批只需完整读取 **四份实际生成的小控制文件**：

1. `D/CHECKPOINT_TRANSPORT_RECEIPT.json`：取得其真实 bytes/SHA，核 schema、source/destination、同一 original_root/staged_root、整 ZIP、原 receipt 与 normal4；内部 destination job、plan/source 身份必须对应本片恢复的实际三原件。
2. `D/first_receive_v1/CHECKPOINT_EXPORT_BINDING.proposed.json`：使用 receiver 已生成的实际十二字段对象，逐字段与 `ACTUAL_PATH_MAP.json` 中的预期对象比较；transport 描述符须等于第 1 份原字 pin。
3. `D/first_receive_v1/RESULT.json`：核 passed、相同 freeze、上述 receipt/binding 描述符、完整归档/展开回读结论及零科学调用。
4. `D/first_receive_v1/PROCESS.json`：核 PASSED、error null、finalization_errors 空、同一 job/source/plan 和 complete_original_byte_admission。

第二批若 root 要补当前目的端原字确认，可将原 exporter receipt + normal4 一次批量读取，共 **6,989 B**，逐字匹配已发表原件和 PLAN pins。完整运输审计的两个补充小原件为 COMPLETE_ARCHIVE_READBACK 与 SOURCE_AFTER。精确路径、上限和用途见 `MINIMAL_READONLY_FETCH.json`。

不用为此下载 16.5 MB 整 ZIP、重新解压或重启 receiver。实际 selector 的 `admit_export` 仍会在 CSV 前完整核 ZIP、所有展开成员、原 FILE_MANIFEST 和 checkpoint 字节；本片不以小摘要取消这一源合同。

root 完成小原件准入后，建议直接取 receiver 保存的 checkpoint binding 作为外层 selector binding 的 `checkpoint_export`，而不是重新猜写路径或复制一个“passed”标志。其固定源契约是**十二字段**：root、staged_root、job_id、normal_key、normal_originals、source_manifest_sha256、published_commit、receipt、archive、result、model_freeze、transport_receipt。

`SELECTOR_BINDING.paths_resolved.pending_transport_pin.json` 只是一份待核映射：未知 transport bytes/SHA 保持 null，不能执行。`SELECTOR_PUBLICATION.pending_root_authorization.json` 仍保留授权状态 false、commit/binding SHA 未填。root 应在实际源码发布/准入后按唯一 selector key 填真实控制，不修改冻结源码。

## 5. 与实际 N7 plan/CPU lock 的衔接

ROG plan 实际 normal `1a2b8648098-49c7-b5` 已完成。原 PREPARATION_PLAN 为 2,136 B / `c11fb2349a1cefd9e9118669e96d4449f7e1dbd4c049a8a48854620256bd9141`；其 **value identity** 为：

`fd694da956c63607a8a129b0a88496b89c0d7338768ceb0b04fbeab894bceac8`

Selector 首次 publication 必须同时带上这份 `prospective_plan_identity` 和完整 `prospective_encoder_lock` 描述符：

- path：`/home/qian-qi/HeptaRuntimeTasks/ndu-prospective-cpu28-encoder-29c21622-v1/ENCODER_LOCK.original.json`
- bytes：454,845
- SHA256：`93db30c583ed5b22ea5394308315c2fa9f77d6997e4c65b4ac6992c8bcd6d538`

`n7_upstream.py` 会对照实际 selector normal 中的 publication SHA，并严格核这两个字段；因此必须选窗前固定，不能之后补写。不能把 plan 文件 SHA 当作其内部 identity，不能把 lock 中原 null 字段改写。

Selector 自身继续使用已安装 windows source MF `afc89ebf1ae501a0c40b4511f447f6c080801fa7907629ef1c0c566e2a632003` 和原 codec Python 3.12.3。`phase=select`、`ordinal=null`、原 annotations descriptors、7 固定视频、不替换、完整失败保全均不变。该 phase 会真实读取两份历史完整 annotation CSV 并保存 private 计划；本片没有执行此动作，也不把它描述成零监督数据访问。

## 6. 检查结果与保留的本地错误

本片最终 metadata-only 检查 **46 项通过**。没有 import/invoke receiver、selector、候选数学或模型；没有 H、Git、媒体、CSV、目标、模型、重新运输或选窗调用。所有源码审阅范围和 SHA 在 SOURCE_READ_IDENTITIES 中。

本地第一版检查脚本将 checkpoint binding 的字段数口误为 13，实际对象及冻结 `pp_admission` 均为 12；该局部检查因此 exit 1。原脚本、完整异常和已成功提取的原字均保留在本包。第二版改成显式十二字段集合比较，仅重读现存 metadata 和原字，exit 0；不修改 receiver、PLAN 或原科学证据。V1 文稿的同一“13”口径在本 V2 明确更正，V1 文件不覆盖。
