# N7 selector 实际绑定与 desktop 接收证据定位

## 结论

ROG 的实际公开准备计划已经能从原工具返回逐字取出并核对：2,136 B / `c11fb2349a1cefd9e9118669e96d4449f7e1dbd4c049a8a48854620256bd9141`，内部 plan identity 为 `fd694da956c63607a8a129b0a88496b89c0d7338768ceb0b04fbeab894bceac8`。本审没有执行 prepare。

**目前仍不能把 desktop selector 绑定标为就绪。** 当前 workspace 和已恢复的发布目录没有找到旧 desktop receiver 的原 START、STATUS、REQUEST、receipt/RESULT 正文。已发表 `SURVIVING_CACHE.json` 保留接收 job `1a2b790494a-d253-3db68`、历史成功 104/0、39 归档成员、58 数组描述及同一 freeze 的摘要，也保留旧 INDEX/HANDOFF 的 bytes/SHA；它明确不是丢失原件的逐字恢复。不能用摘要或模板补造 transport receipt。

这不否认历史接收成功，也不证明远端原件已经丢失。下一步应从**同一个已知 desktop job**恢复原控制及实际产品 locator；不重新运输、不重新启动 receiver、不选窗。

## 1. 本次查找范围与缺口

首先用 `rg --files -uu -g '!**/.git/**'` 只检索文件名，再筛选 transport/receiver/checkpoint。未做全仓正文搜索，也未扫描巨大单行 JSON、媒体、CSV、权重或目标。完整匹配清单存于 `FILENAME_SEARCH.json`。

当前实际存在：

- 已发布 `prospective_modal4_20261227/checkpoint_export_actual_v2` 的原 exporter normal、receipt、结果、MODEL_FREEZE、源端 gzip 请求和结果等。
- 已发布 `windows_source_install_v2` 的 source-only 实际安装证据。
- 已发布 CPU peer/recovery 下的 `stage472/SURVIVING_CACHE.json`。
- 新 `root_n7_public_plan_actual_v1` 的 plan 单块原返回、file_info、normal 状态等。

当前未定位：

- `root_checkpoint_desktop_transport_actual_v1` 的 51 个旧成员、INDEX 和 HANDOFF 正文。
- 对应发布前缀 `prospective_modal4_20261227/checkpoint_desktop_transport_actual_v1`。
- 旧 `verify_checkpoint_desktop_transport472.py`、目的 receiver 源及其实际请求。

当时整理者 ndu_theory 也仅能确认历史 job 与报告身份，没有可逐字交付的 receiver 请求/receipt 或明确函数缓存键。本审没有把“未找到”扩称远端不存在。

历史 INDEX：10,002 B / `6e23b751edc7ef1060a8e6cc996c0e3610066eea55c8a1f8b593bfd3293b8aeb`；历史 HANDOFF：4,009 B / `3d0e53ce84baff9a5e1430ecb499a5004bfc2fb223e1b0dd4a98fa630bc42b8a`。这两项只作历史身份引用，不声称本地文件存在。

## 2. 最小只读恢复建议

先由 root 对 `desktop / 1a2b790494a-d253-3db68` 做两项独立读取：

1. `process_status`：`host="desktop"`、`job_id="1a2b790494a-d253-3db68"`。
2. `process_read`：同 host/job，`stdout_offset=0`、`stderr_offset=0`、`limit=16384`。如返回未到 EOF，按真实 next_offset 继续；不能把历史 104/0 代替当前完整流。

本审只读取了已提供工具目录中的上述参数契约，没有调用 H。若两项原返回给出实际输出/receipt locator，即用该原路径读取小 receipt/RESULT、输入/请求以及 normal 四原件；只核相应小原件身份即可先闭合绑定。完整 16.5 MB 归档不必为了“找路径”再次搬回本地，`pp_admission.admit_export` 本来会在 selector 准入时独立全读源/展开归档。

若 status/logs 没有输出路径，可先对一个**已经有实际 source-only REQUEST/START 证明存在**的 owned 目录做一次有界文件名列举：desktop `/home/qian-qi/HeptaRuntimeTasks/ndu-modal4-prospective-windows-29c21622-20261226-v2`。原 source-only job `1a2b741b1e4-d253-3d494` 的 START 给出 SSH alias `desktop-ts`；可用已提供 `view` 的 `ssh://desktop-ts/...`、`max_depth=1` 做顶层名称定位，不加 content 搜索。此路径来自实际安装原件，不来自 transport 模板；列举结果才决定具体 receiver/receipt 文件名。

另一路是从正规 retained job metadata 取回**这个 job 的原 REQUEST**，再按其实际条目读取。这里不猜 `request.json/spec.json` 等文件名，也不建议无界遍历全部 job。

已有另一个 desktop 正常 START 原件确认 worker 的 job 目录模式为 `/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs/<job_id>`；将末段换为本 receiver ID 只是可审的路径推导，不是本 receiver 原 START 已读证据。若 root 采用该目录作一次只读定位，必须保留返回并据实际列表取名。本交付的 `MINIMAL_READONLY_RECOVERY.json` 明确区分这类派生候选路径和真实产品路径。

模板中的

`/home/qian-qi/HeptaRuntimeTasks/ndu-modal4-prospective-windows-29c21622-20261226-v2/checkpoint_export_original`

只表示冻结接口预期的 staged root，当前未由实际 receiver 原件确认；不能据它先填 transport 成功。

## 3. 已能闭合的原 exporter pins

原 ROG exporter：job `1a2b742e59a-d253-3d4b6`，key `ndu-modal4-checkpoint-export-first-29c21622-20261226-v2`，published commit `9cb1434f19b842695268dce42aa753eb6f28af55`，bridge source MF `9e46e4fb0b15e9150cf598ce8e18d146ac605640be5c581b4f5fb689ac55f268`。

原 root 为：

`/home/qian-qi/work/ndu-modal4-prospective-bridge-source-29c21622-20261226-v2/first_checkpoint_export_v2`

| 原件 | bytes | SHA256 |
|---|---:|---|
| EXPORT_RESULT.json | 26,921 | `344d2796545b58d352edbe5d23ed92671cb55d53f70fcc1d190f8588ef793fa4` |
| MODEL_FREEZE.proposed.json | 24,925 | `e36b40dd9e54f2964c37a6ff94a8abdcf0698d2c85446ec7d8ab89162e9ba1ac` |
| root.RECEIPT.json | 1,115 | `b6ae142c14ad46ee43258f8b4e11f868c979a30d76de6ef853f5106431254d69` |
| root.original.zip | 16,544,849 | `562be4437d2a7459cd51b827daaf43cea5b46ca24c441ffeff0afb258f592235` |

freeze identity 为 `a43b7cbc0cdc41e49a356c55885228ee2292c1c3e07b73852726c0a6108f99b9`。

原 normal 四件的精确文件 bytes/SHA 已列在 `EXPORTER_KNOWN_PINS.json`：REQUEST 1,653 B、START 2,622 B、STATUS 908 B、LOGS 691 B。源端 exporter normal 为 exit0，完整两流 70/0，本次对保存的原字与 byte-offset/EOF 做了元数据核对；不把它当 desktop receiver normal。

目的端同字节 normal 四件的**路径**仍需 actual transport receipt 给出。不得经 JavaScript Number 解析后重编码含大整数的 START；应搬运/保留原字。当前工作不新增搬运。

## 4. `checkpoint_export` 的剩余绑定条件

冻结 `pp_admission.admit_export` 要求完整 13 字段：`root, job_id, normal_key, normal_originals, source_manifest_sha256, published_commit, result, receipt, archive, model_freeze, staged_root, transport_receipt`。source/normal 部分已知；仍缺目的端实际路径和 transport receipt 身份。

当 `staged_root != root` 时，transport receipt 必须实际满足：

- schema 为 `ndu.modal4.checkpoint-export-transport.v1`，host 从 rog 到 desktop。
- original_root、staged_root 与绑定完全相同。
- whole_original_archive_identity 等于原 16,544,849 B ZIP 的 bytes/SHA。
- accepted_local_receipt、accepted_normal_originals 与绑定的完整 descriptor 字典相同。
- `no_model_replay_or_reserved_input_reads` 为真实返回中的 true。

目的四产品路径由已核实际 staged root 严格推导：`staged_root/EXPORT_RESULT.json`、`staged_root/MODEL_FREEZE.proposed.json`、`staged_root.RECEIPT.json`、`staged_root.original.zip`。它们的 bytes/SHA 必须保持原字。

MODEL_FREEZE 里的 checkpoint 原 ROG 路径**不改**。consumer 将其相对 original_root 的成员名映射到 staged root，核完整 FILE_MANIFEST/ZIP/展开目录及 checkpoint 原字。当前不需要重新导出模型，也不能通过修改 freeze 内路径绕过运输准入。

## 5. selector 实际输入和 CPU 预选锁接线

`SELECTOR_PUBLICATION_EXTRA_FIELDS.json` 已仅填两个来自实际 plan 的字段：

- `prospective_plan_identity = fd694da956c63607a8a129b0a88496b89c0d7338768ceb0b04fbeab894bceac8`
- `prospective_encoder_lock` 为原 `path/bytes/sha256` 字典：454,845 B / `93db30c583ed5b22ea5394308315c2fa9f77d6997e4c65b4ac6992c8bcd6d538`，路径 `/home/qian-qi/HeptaRuntimeTasks/ndu-prospective-cpu28-encoder-29c21622-v1/ENCODER_LOCK.original.json`。

原 window runner 允许 publication 增加字段，且保存整份 publication；它自己不计算这两个字段。后续 `n7_upstream.admit_upstream:106–113` 会核实际 selector 原 normal/publication SHA，并精确比较上述 plan identity 和完整 encoder-lock descriptor。因此必须在 select 前写入真实 publication，不能选窗后追加。不要重写 encoder lock 的原 null plan 字段，也不要改实际 plan 中的 ROG pin 路径。

| selector 项 | 已知值或来源 | 尚需 root 完成 |
|---|---|---|
| source MF | `afc89ebf1ae501a0c40b4511f447f6c080801fa7907629ef1c0c566e2a632003`；原 25 源已实际 desktop 安装 | 保持原字 |
| phase/ordinal | `select` / null | 不传 window ordinal |
| model_freeze_identity | 原 a43b7cbc… | 由实际运输准入闭合 |
| checkpoint_export | 本节的完整原 exporter 链 | 补实际 desktop 产品路径、receipt descriptor 和 normal4 descriptor |
| annotations | 原 train/validation 两 CSV 的路径、长度、SHA | 本审只核冻结 metadata 相等，不读取正文或宣称当前可用 |
| publication | 原 source commit、binding SHA、唯一 key、source/readback/freeze 准入，科学训练授权 false | 只能在运输证据闭合后据实际结果填入 |
| extra fields | 本交付精确两字段 | 先于选窗随 publication 封口 |

两 CSV 的完整既定 pins 单独放在 `ANNOTATION_METADATA_ONLY.json`。执行 select 才会产生一次新的两个全 CSV operator 读取；本审没有打开它们。该读取仍须按真实暴露史计数，不能称七视频均未看过标签或七个独立 participant。

## 6. 原 CLI 与资源保持

selector 必须使用已安装的 desktop codec Python：

`/home/qian-qi/HeptaRuntimeTasks/ndu-minimal-codec-environment-29c21622-20261226-v2/first_build_v2/venv/bin/python3.12`

入口为已安装 windows root 下 `source/run_prospective_windows.py`，参数为 `-I -B` 与 `--phase select --binding ... --binding-sha256 ... --publication ... --publication-sha256 ... --source-manifest afc89... --published-commit ... --output .../first_select_v2`。

固定 key 为 `ndu-prospective-seven-select-first-29c21622-20261226-v2`，normal 360 秒、2 GiB、1 CPU、nice15；内部 select work 180 秒并保留额外 120 秒收尾 alarm。当前 runner 严格核 CPython 3.12.3、invoked/resolved 路径与 executable 原字；不能因为 N7 plan 在 ROG Python3.14 成功，就替换 select 的 host/interpreter。旧 source-only 安装的真实 START 已验证该 desktop 路线，但它不是 selector 已运行证据。

本交付没有填可执行 select 请求，没有启动 H/receiver/selector/HEAD/window/encoder，没有读取新 CSV、媒体或目标。当前完成的是原件定位、已知 pin 映射和一个明确的待恢复缺口。
