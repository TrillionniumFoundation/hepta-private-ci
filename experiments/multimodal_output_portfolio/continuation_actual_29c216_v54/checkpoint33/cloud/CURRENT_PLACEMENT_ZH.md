# Joint f4cb89 的当前云放置复核

## 可据此作出的决定

本次没有发现可以直接提交冻结 f4cb89 完整请求的、已经闭合来源及资源条件的 Colab/Kaggle normal。因此没有生成或发送云科学请求，也没有分配、绑定、借用或释放任何云 runtime。**这不是“云平台永远不能运行 joint”的结论。** 现版固定 desktop 来源链可作为本轮 fallback；后续云迁移应建立独立新来源桥，不能更写 f4cb89 或冒认旧 desktop 环境仍是新的云环境。

两个平台须分别判断。**Colab 三个账号本次均认证成功、active_runtime_count=0、ready=true**；旧的忙碌结果已不能代表此次采样。当前正式新任务路由及其完整 resource_profiles 源没有覆盖 16,200 秒的档位。**Kaggle 通用批任务支持 1..43,200 秒，底层已部署 artifacts 接口支持最高 64 GiB 下载。** 因而不能以旧 CPU600 或 router collect 的 1 GiB 限制概括 Kaggle 的全部能力。但三个 Kaggle 账号此次均在认证/readiness 查询返回 HTTP_ERROR，没有可用硬件、磁盘、内存或输入挂载的实际准入。

来源为本目录 `EVALUATE.stdout.original.json`、`originals/` 全原工具封套和 `current_source/` 当前公开实现。一次只读评估 job `1a2c459557b-49c7-1b6ab`，命令是 `hepta-compute evaluate --accelerator cpu --timeout 16200 --json`，exit0、完整 durable stdout 2,329 B、stderr0，耗时17.777秒。它只检查资源，不代表执行任何候选。stdout SHA256 为 `1d88b86a4ad685af28b7f79526ffeda31d5d71d1d4c8bf741c4d1a5efd4b31be`。远端时间戳保留为原始数据，不用于替代客户端日期。

## 1. 请求保持完整

冻结 manifest 为 `f4cb89f7522f49060332c1ef4b922f842409444d7af86f7917549a2a9476a3ca`；源 ZIP 4,977,410 B / `7030b4852ad4fbd5f9283049c88a2c527c46e00f04f7205f6da9b476a22ae85b`。本报告没有编辑该包。

| 项目 | 冻结请求 |
|---|---:|
| 工作／关闭／内部绝对墙时 | 14,400 / 1,800 / 16,200 秒 |
| 外层 normal | 16,500 秒 |
| 进程 AS／外层内存 | 6 / 8 GiB |
| 运行前可用磁盘 | 72 GiB = 77,309,411,328 B |
| 完整 evidence／run metadata／ZIP 帽 | 32 / 2 / 35 GiB |
| Archive report 帽 | 128 MiB |
| 全图 | 426 nodes、6,144 qsteps、1,704 payloads |
| 原 native worker | 同一 worker，最多34命令／24 contexts |
| 计算语义 | 同W全图、两固定步长、普通 paid J 与 initial G+ 双严格门 |

这些是明确失败的上限，不是完成保证。不能通过拆成不同 owner/tape 的云任务、削减返回、过滤证据或把旧实测时长按节点比例外推来声称满足原合同。父流程零新 foundation 调用；joint仍是带完整 hard-oracle 表的离线实验，不是 online inference。

## 2. 当前发现与可用性

`HOST_LIST.original.json` 没有 Colab/Kaggle 主机别名，但云接口由 ROG 上 `hepta-compute` 提供，因此“无别名”不是“无云能力”。本次只读 evaluate 的 wall 参数通过全局1..43200的格式门；probe并不会因此核实云 RAM、空闲磁盘或所选 resource_profile 的完整时限。

| 平台／账号 | 本次原返回 | 能证明什么 | 尚不能证明什么 |
|---|---|---|---|
| Colab qiqian / sunfo / tomas | authenticated=true；ready=true；active_runtime_count=0；CPU DEFAULT/NONE/STANDARD eligible；blockers=[] | 采样时账号与分配前提可用，无需借用未知既有runtime | joint可执行档位、真实RAM／磁盘、分配后持续可用 |
| Kaggle qiqian / sunfo / tomas | authenticated=false；ready=false；HTTP_ERROR | 这次完整只读调用未建立可调度账户 | 不归因成余额耗尽、DNS或永久认证失败；没有硬件容量结论 |

原返回 `quota_is_allocation_guarantee=false`。没有读取 credential/keyring 内容、没有复制数据库、没有账户配置修改、没有启动或终止 runtime。CLI正常账户接口自身可处理本地状态或凭据刷新，故这里也不宣称“整台 ROG 完全零写入”。

## 3. Colab：当前正式路由和档位

当前 `hepta-compute` launcher 指向 v23 固定 bootstrap；完整 router 134,515 B / `a320e54d55c55f67e23f6a9bb45a29c0cdbf3238d5d5b5128b5ab370802160d2`。新 Colab science 的 release-map 指向 `private-owned-encoder-v1`；新的 `history-capacity-control-282018-v1` 是 manage/历史容量观察控制，不是新的科学时限。历史 job 路由不赋予调用者借用原 runtime 或任意改变 profile 的权力。

当前 `resource_profiles.py` 全文14,926 B / `c1ce19614cdf869abb19f77b4bede6c49fb6dffc5a859eb44a6a960065fe97fa`，同时在 router 和当前 Colab release 全字核同。其 `LIMITS`、`contract`、`verify_profile` 与 account launcher 的 `scoped_profile` 将 owner key、runtime、profile fingerprint 和精确资源合同相连；不能通过传一个更大的数值覆盖。

| 当前档位 | wall | artifacts | 限定 |
|---|---:|---:|---|
| legacy-600s-32m-v1 | 600s | 32MiB | 原默认合同 |
| research-3600s-128m-v1 | 3600s | 128MiB | 下层声明的研究合同，不能遗漏，但仍小于16200s |
| public-ml-600s-work1g-art32m-v1 | 600s | 32MiB | work-file合同1GiB |
| private-ml-cpu600-as16g-art96m-v1 | 600s | 96MiB | 显式私有输入协议，work-file4MiB；AS16GiB不是已分配RAM保证 |
| private-owned-encoder-cpu1560-as16g-art96m-v1 | 1560s | 96MiB | 固定准备＋encoder协议，不是任意1560s新算法入口 |

当前 router显式 selector 只列后三项；下层 research3600 的存在不能升级成 router16200。全部已见当前新任务档位都不覆盖 f4cb89 完整时间和产物上界。Colab ready=true 不推翻这个合同差异。本报告不否定另建并正式审阅更大 profile 的可能，也不修改服务白名单或请求权限。

## 4. Kaggle：确有较大接口，但现成 full joint 路线仍未闭合

当前 `kaggle_create_only.py` 19,000 B / `cf47a57c22447a2b018d9613dc4b52a6b7bfa30eb76a6a0f930a8d5a11f7d5d1`，`submit`明确接受1..43200秒，将时限写入 `session_timeout_seconds`。CPU请求不设置可自选 RAM/disk 的 machine_shape；此数值范围并非72GiB磁盘或8GiBRAM的承诺。请求是私有新 notebook，未知ACK不重提，不能绑定别人的既有会话。

`private_dataset.py` 29,800 B / `2ec72cd41e5848d7b90f6ab9227cc7736e6d4d3a8ad1681f029a12808681fea1`：当前自动私有上传为1..32文件、总64MiB；完整manifest和每件SHA/EOF都有门。另一方面，`submit`保留每类最多50个 dataset/kernel/model/competition source references。因此64MiB是这条新上传协议的帽，**不是 Kaggle所有数据源的全局帽**。本次没有可核实、由本任务拥有并已包含全部输入的私有dataset版本或kernel output引用，也未新建/更新任何dataset。

完整 `kaggle_jobs.py` 66,760 B / `5d509f9dff6498aadae56527752f70aeede62388f67b5e43605ede88c5fb85ef` 已按固定version两片读回并核SHA/EOF。`artifacts`允许1B..64GiB；默认1GiB。它会绑定原kernel/version、核完整catalog及执行生成manifest、HTTP长度与本地再次SHA。router `collect`额外限制1GiB，不能据此删除下层64GiB能力。**35GiB joint归档在下层64GiB的参数范围内；并未证明provider实际存储额度或下载能完成。**

仍有两个明确适配点。第一，执行manifest自身最多2MiB，故不能把最多600,000个内部文件直接塞入顶层manifest；可研究以完整ZIP及少量闭合小件作为provider输出，由后续reader再全解包，但尚无此joint carrier。第二，底层只在provider状态COMPLETE时发布verified artifacts；冻结f4失败时按原语义exit1，不能保证provider ERROR仍能完整取回失败前缀。新carrier必须保留真实child失败并完成有界封存，再使“carrier完成”和“科学成功”字段分栏；不得把失败改写成科学PASS。35GiB ZIP的发布还要避免再复制35GiB导致磁盘账失配，并保留可核完整原件。

## 5. 真正需要迁移的输入

f4实际 `jw_sources → ow_sources/ow_inputs → fd_environment/ow_fcache/ow_baseline` 链已静读，相关原字快照在 `joint_source_snapshot/`。不能只按W约1.5MiB估算上传，也不应把历史来源与新的数值调用混淆。

| 内容 | 保存字节 | 本实现用途 |
|---|---:|---|
| B成功完整ZIP及report | 93,625,984 + 2,791,885 | baseline loader完整审旧B图，取固定head、W及五值；冻结版本仍实际读取 |
| F02/F03 RETURNS.frames | 22,264,077 + 22,233,197 | 完整帧链和票据；提取两行H/mask、W与真实embedding |
| checkpoint | 7,039,982 | 真实400-state base/kernel/owner/control |
| native ELF | 590,392 | 原二原子资格worker；新cloud OS/loader/ABI仍待资格 |
| 新完整sourceZIP | 4,977,410 | 466payload与完整父源，不能仅复制入口 |
| preparation归档／原inventory | 8,183,397 / 7,175,582 | 原环境来源、normal与完整库存关系 |
| 三target导出及其他原输入 | 见完整descriptor清单 | 按原双seal之后读取；不能借迁移提前release |

前五项中不含source的六份大原件共148,545,517 B，超过直接64MiB上传。该加法不是压缩不可行性证明：无损压缩后是否能装入现协议尚未测量，且没有完整迁移包。完整外部descriptor表有37个不同已知路径、121,385,802 B，另外两个frames共44,497,274 B；表中的父 `new_binding`路径保留为历史字段，不能当作当前新root安装证明。这些清单不是完整transitive闭包的上界。

当前计算不重新加载foundation模型：`fd_environment`显式记 `model_asset_bodies_read_by_new_calculation=0`，`ow_fcache`从原F读取完整缓存后才做W投影。与此同时，冻结的环境准入要求原Python3.12.3、NumPy2.4.6、Torch2.14.1+cpu、Linux/x86_64/little-endian、单CPU、固定site路径，以及23,135行/1,083,870,556 B的现存完整环境库存。`fd_restore_transition.admit_current`只允许已经记录的7恢复文件与5父目录元数据变化，其余行严格相同。把venv复制到云端会改变device/inode/时间/路径；**单纯字节相同不能通过这个现版历史库存门**。需要新的显式logical/physical与内容／运行时身份桥，不能在云端伪造desktop stat，也不能把来源记录换成新F。

## 6. 本轮范围和下一迁移桥

本轮完成的是只读能力与来源审查：保留21次H工具调用的完整封套、公开源全文、一次evaluate的normal/start/status/log，既有失败multi-file读取也保留，没有据失败批次猜任何内容。没有读取target正文、模型、credential或state数据库；没有运行项目helper、候选、模型、native资格、cloud plan/execute/collect/release或Git ref修改。只有一次受界ROG本地CLI evaluate过程，不应把本轮写成“0 H”。完整调用账由 `H_CALL_LEDGER.json`列出。

根另行报告desktop observer空闲84,614,152,192 B、MemAvailable47,158,988,800 B，环境/native核同；这部分属于根的实际来源，不冒作本报告云观测。本轮固定desktop链可据此进入根最终审阅；本报告不填九项rootflags或科学成功。

最小后继桥必须独立命名并保持原数学和双门：冻结完整输入迁移manifest（区分数值必需和完整历史准入）、显式logical→physical映射、全内容相等但新OS/venv/ELF资格、实际云单CPU/RAM/disk观察、同worker全图生命周期、独立父/子deadline、全ZIP与失败前缀发布、source before/after与新consumer。Kaggle还需先有实际ready账号和可核私有输入版本，或完整无损包确在上传帽内；Colab需有正式适配的新资源合同。**本次没有现成满足所有前提的资源路径，故可执行云normal仍为null。** 仅有`NEXT_CARRIER_REQUIREMENTS.json`和独立迁移草案，不能派发它们当作已经准入的科学任务。
