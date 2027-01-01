# Native176 的一次 GitHub Actions 运输与供应合同 V1

状态：本提交完成 Root 源码准入，实际触发和结果以新的 Actions 回执为准。ADMISSION.json 绑定 fresh parent d816fd1a8a48a0c858070b8f39deaec61b776b80，root_admitted=true；正式 workflow 随同发布。原 SOURCE_ONLY admission、协议和清单分别保留，Root 是唯一 ref 写者。

## 1. 直接复用成功 V5 的环境路径

供应52对象共335617260 B，39个wheel、原CPython source和12个固定模型/原捕获资产；ENVIRONMENT_SUPPLY_LOCK_V1.json 原69357 B/SHA49a7279c9cfd8158008eee9587c2f02f15302126257685ed25cc2e269fb19059完全不变。资产中的旧patch_bundle仅新科学的历史身份输入，不会安装为新候选。新candidate在12个同process父anchor后构造，不新增下载对象。

以下6文件逐字复用V5成功实现：env_supply_worker.py、actions_metadata.py、actions_owned_children.py、ENVIRONMENT_SUPPLY_LOCK_V1.json、REQUIREMENTS_LOCK_V1.txt、SOFTWARE_LOCK_ORIGINAL.json。依赖Requirement多重集合、完整Tag展开集合、唯一根metadata与bundled pip根选择、原Name/Version/Requires-Python门均保留。原32个有限parser/roster检查仍是B阶段固有行为；未新增另一套资格或控制。

六个原供应child阶段A、B、venv、install、pip_check、installed原顺序、原argv与预算保持；第七个direct phase才启动新matched outer。每个阶段只派一次，wait4/owned child/subreaper/pidfd路径逐字复用。失败/无柄/late终态保留，不以新key自动重启。没有H/SSH、原cloud请求或旧UNKNOWN操作。

Exact软件字典仍为CPython3.13.18、Torch2.14.1+cpu、Transformers5.24.1、NumPy2.4.6、tokenizers0.23.3、safetensors0.8.0和三官方类源SHA。setup-python exact版本/官方mirror commit/action SHA沿V5；action内部下载尝试次数不在owner计数内，runner image和解释器原字节在actual记录，不声称与旧Colab二进制相同。

## 2. 原供应和新科学的唯一接点

新namespace pft971240-rankone-actions-matched176-v1。owner仅改名称/版本控制、active science20文件及freeze绑定、manifest schema/outer文件名、新结果三门投影和输出容量。原52对象下载/静态验证/离线安装/安装后元数据逻辑不改。

当前science20件来自固定tree19503faf403736809d2a2b9a83fc30f009ea7a73，完整说明treea90f33e6469fdc5cfcc447db77ac108a3b6ee15e；science SOURCE_FREEZE为19bound+freeze，SHA30ce92db90b202415855f09d7a880a752b9e7ca6cd7af8998cccb986a88a6047。原19bound source逐字复制入source/science/。外层source freeze为28bound+自身，共29文件。

owner新的三项验收为matched_scientific_gates_passed、historical_gates_passed、combined_gates_passed；兼容字段scientific_gates_passed明确等于combined。过程正常且历史门失败时状态保留completed_matched_pass_historical_drift，绝不因为进程exit0把历史失败隐藏。

同一model的12父anchor、一次exact target-only构造、冻结、176/2272配对合同和原margin≥1/保持≤1/5000门在science协议中；owner不执行模型、数组、构造或重算结果，仅核已封outer receipt的成功过程/身份。

## 3. 时间、CPU与内存

| 阶段 | 原窗口/限额 |
|---|---|
| A获取 | 父观察600s，worker585s；CPU60/90s；AS512MiB；单文件200MiB |
| B静态核验 | 父观察60s，worker50s；CPU30/45s；AS512MiB |
| venv/install/pip_check/installed | 共享180s安装窗口，每child CPU120/150s、AS2GiB；不因阶段个数扩总窗口 |
| 新科学 | 独立600s包含prep≤30s、outer观察≤550s、cleanup≤5s、pack≤10s与final截止 |
| science child | CPU450/460s、wall480s、AS8GiB、1CPU/nice≥15 |
| science outer | CPU500/510s、alarm550s、原cleanup合同 |
| Actions owner | CPU1200/1260s、AS8GiB、单CPU/nice15，任务工作区逻辑cap4GiB，开始至少6GiB可用 |
| workflow | ubuntu24.04、run_attempt=1、单job36分钟；owner step26分钟；各action独立时限沿V5 |

A/B和环境设置不冒称在科学600s内；Actions的checkout/setup-python/上传成本另由实际step保留，不伪填CPU/RSS。各wait4包含内层进程成本，不能重复加science child或同一树的嵌套计量。

## 4. 64MiB留存边界及完整原始捕获

新科学owned目录cap48MiB（含stdout/stderr、receipt预留），metadata子cap12MiB。8个NPZ正常共35509968 B，另完整12-cell有理构造/RNE记录、176个前向事件、route/gate trace、完整主结果、source/input/state/restore记录全部保留。

主科学ZIP上限52MiB：
- native目录的保守观察上限48MiB+128KiB；
- source20件实际195830 B；
- provider science.stdout≤128KiB、science.stderr≤1MiB；
- 输入路径manifest≤64KiB，archive manifest≤64KiB、固定≤64成员header。
这些总和小于52MiB，不依赖压缩率。ZIP_STORED原字节复制，逐成员SHA/CRC和partial ZIP都保留。正常已知 owned child 终态路径完成归档；finally 在异常时仍尝试归档。UNKNOWN 不获主 artifact 验收，只有可得的失败/delivery 回执可留存，不能保证完整 raw 上传。归档不重新打开 NPZ 数值。

主artifacts cap64MiB，包含52MiB ZIP、全部供应/科学日志合计≤4MiB、512KiB RUN_RECEIPT、INTENT/INPUT_PATHS和最终失败说明等。seal独立预留655360 B；原32MiB容量不继承，也未改任何旧profile。

已验证下载资产/安装环境留在runner，不在主artifact重复复制335MB；保留原URL、完整每次hash/读写/安装回执。这不影响所有本次科学原始输出的保全。唯一失败下载.part≤200MiB沿原V5独立环境partial artifact保留，明确不计在64MiB主artifact中。实际上传terminal和完整下载/hash仍是最终保全条件，准备源码不能预称已完成。

## 5. 修改与不修改

V5_TO_MATCHED176_actions_once.py.diff、V5_TO_MATCHED176_PROVISION_BINDING_V1.json.diff、V5_TO_MATCHED176_workflow.diff逐字列出运输改动。UNCHANGED_SUPPLY_AND_SCIENCE_IDENTITY_V1.json绑定6供应原件和20已review science。旧V5源码和负结果未覆写。原软件门、52对象SHA/URL、6供应phase、无重试、所有失败raw保留路径保持。

PROVISION_BINDING的旧original-science provenance只作为历史；active science以新20file pins为准。原lock保留它历史original_science_tree字段，不把这个历史字段误称新candidate身份。

## 6. Root发布绑定与实际结果边界

Root须全文审science/数值构造及本运输delta；把ADMISSION root_admitted改true、expected_before填新鲜实际parent，并同步workflow的admission hash。源码freeze无需因纯父标识改变而修改。Root把提供的完整workflow模板放到新的 .github/workflows/pft-rankone-matched176-v1.yml，并在同一非force提交中首次改变本namespace的ADMISSION路径。触发仅限定该research分支和该admission文件，无schedule/manual rerun。

本准入准备期间未触发任何 action、未安装包、未读取模型或执行新数值；原V5历史证据仍独立可审。若实际仍产生margin/配对/历史失败，正常收取负结果，不自动增margin、改半径、调64输入或重跑。
