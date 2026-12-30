# 当前云资源路由与 Kaggle 就绪失败：只读补查

## 结论与本次范围

本次取得两个可直接用于决策的结果。第一，根最新六账号观察中三个 Colab 账号均为 ready=true、active_runtime_count=0；这提供了重新提交一个符合现有合同的、任务自有的新 Colab 作业的候选账号，但没有分配任何运行时。第二，Kaggle 的 HTTP 状态与 RPC 动作确实由当前底层公开适配器生成，却被上层 `evaluate` 投影丢弃。根随后按本文精确 quota 请求实际运行一次：qiqian 在 refresh RPC 收到 HTTP 401 / UNAUTHENTICATED。其它两个账号仍只有 HTTP_ERROR，不能外推同因。

本目录保全 18 份公开源码/launcher/manifest 的完整原字及版本、根最新 evaluate 的完整原件、15 次 H 文件只读调用的完整封套。14 次成功，1 次多文件读取因其中一件大于 64 KiB 而拒绝，原失败保留；该大文件随后按固定 version 分三片读完。未调用 process_start、云 create/execute/collect/release、项目函数、模型、native worker；未读账户配置/凭据/keyring/账本正文，未改授权、资源档位、白名单或 Git。只读公开源码中出现这些配置路径，不等于读取其内容。

## 一、根最新实际与其准确含义

完整原件复制在 `root_readiness_actual/`。原 normal 为 rog 上公开 `/home/qian-qi/.local/bin/hepta-compute evaluate --accelerator cpu --timeout 16200 --json`；job `1a2c73b88ee-49c7-22fe4`，exit 0，完整 stdout 2,329 B / SHA256 `70ac36514f301780771fd89dc8ec14197f3609fc290602283e2cb7d9fdadf90a`，stderr 0 B。原程序报告用时 41.148 秒；原工具时间戳保持原样，没有用本地当前时间代替。

| Provider | 账号 | 本次就绪观察 | 仍未证明 |
| --- | --- | --- | --- |
| Colab | qiqian、sunfo、tomas | authenticated=true、profile_binding_ready=true、ready=true、active_runtime_count=0 | 新任务的分配成功、task-owned 身份、实际 RAM/磁盘、科学入口成功及完整回收 |
| Kaggle | qiqian、sunfo、tomas | authenticated=false、ready=false、blockers=[HTTP_ERROR] | HTTP 状态、失败 RPC、后续 notebook creation 协议及任何容量 |

这里的 authenticated=false 是 evaluator 在首个 quota 调用完成前的初始状态；不能由此单独断言账户已失效。`hepta_compute_base.py::evaluate` 只检查请求时间在 1..43200 范围，然后调用账号观察；Colab 分支不按 16200 秒核对具体执行档位。因此此 fresh evaluate 不构成 16200 秒 profile 的准入。

根随后执行的单账号 job 为 `1a2c74eb2f2-49c7-233b0`，原请求与本目录 350 B normal 逐字相同，reused=false。原终态 failed/exit 1、非 timeout、stdout 240 B/stderr 0、complete/durable 均 true。完整 stdout SHA256 为 `fe751987fadb594eccce20cd7c7a6ef97007a6aa2df92a89604236a94b671447`。精确字段是 rpc_action=refresh、http_status=401、api_error_code=401、api_error_status=UNAUTHENTICATED、remote_effect_unknown=true。四个完整工具原件、按 bytes_hex 还原的两条流及独立元数据核验在 `root_quota_actual/`。保留 refresh 的 effect_unknown 语义，不把401解释成已经证明没有任何认证侧效果；未重试原 key，没有 notebook/runtime 创建。

## 二、当前公开路由与准确资源档位

当前 `/home/qian-qi/.local/bin/hepta-compute` 原字指向 `v23-readiness-diagnostics-29c21622-v2/bootstrap_fixed.py compute`。该 bootstrap 的公开 `runtime-files.json` 列出 23 件源码/数据的 SHA；本次完整读回与任务相关的路由、资源、私有输入协议，未声称已经语义审完该 23 件中的其它 adoption/授权实现。

完整逐文件 pin 在 `CURRENT_SOURCE_READSET.json`。关键当前字节为：

| 文件 | 字节数 | SHA256 |
| --- | ---: | --- |
| compute launcher | 470 | bb872d00d0b7139d972d196c0e0059423713bf722ee77c5247d44f21dcb00d85 |
| resource_profiles.py | 14,926 | c1ce19614cdf869abb19f77b4bede6c49fb6dffc5a859eb44a6a960065fe97fa |
| hepta_compute_base.py | 134,515 | a320e54d55c55f67e23f6a9bb45a29c0cdbf3238d5d5b5128b5ab370802160d2 |
| colab_private_cpu600.py | 16,064 | 1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9 |
| colab_private_owned_encoder.py | 149,178 | fa49986624c5ebe344a9c3cdfacd53f25f114b78e217dde774221e7cdf171276 |

下面是当前源码承认的合同字段，不是 Colab 平台的全局上限，更不是本任务已经获得的配额。MiB 均为 2^20 字节。

| resource name | wall 字段 | artifact / output 字段 | 当前 compute 的入口情况 |
| --- | ---: | --- | --- |
| legacy-600s-32m-v1 | 600 s | 32 MiB / 8 MiB | 无显式选择时保留原默认语义；不能从默认路由获得任意更长墙时 |
| research-3600s-128m-v1 | 3600 s | 128 MiB / 8 MiB | 存在于共享 registry；`router_fields` 和公开 plan choices 不提供此显式 selector；不能据名字拼造可执行 plan |
| public-ml-600s-work1g-art32m-v1 | 600 s | 32 MiB / 8 MiB；work-file 1 GiB | 显式 Colab、公有输入合同；不接私有 manifest |
| private-ml-cpu600-as16g-art96m-v1 | 600 s | 96 MiB / 8 MiB；work-file 4 MiB | 显式 Colab、CPU、私有 CPU600 协议；可供满足完整输入/输出/过程合同的新任务使用 |
| private-owned-encoder-cpu1560-as16g-art96m-v1 | 1560 s | 96 MiB / 2 MiB；science work-file 4 MiB | 只接已注册的固定 encoder science/source/input/preparation 组合，不是通用 1560 秒执行槽 |

具体依据：`resource_profiles.py` 9–23、37–51、195–229、232–270；`hepta_compute_base.py` 409–455、2161–2193。当前普通 Colab 路由还有显式 wall≤600 条件；仅 owned-encoder selector 放至 1560。没有当前 `hepta-compute plan` 可直接承载 16200 秒的证据。即使其它底层版本或未来正式新 profile 能承载，也必须另行取得其公开来源、输入/资源/保存合同和真实 owned 分配，不把本报告的当前实现范围泛化为“Colab 永远不支持”。

### CPU600 私有输入与进程界

`colab_private_cpu600.py` 是独立版本的实际协议，不只是 profile 名称。它把通用 router 的 32 件/64 MiB 声明进一步收紧为：16 件、每件≤4 MiB、总输入≤8 MiB；manifest≤128 KiB，完整 ZIP_STORED 输入包≤9 MiB。全部输入必须是当前用户私有普通单硬链接文件；每件长度/SHA/前后 stat 核同，拒绝 symlink，task_id 和 owning_task 必须相等。输入通过认证后的 Contents 路径进入新任务，不作为长字符串偷偷内联。

科学 child 的固定合同是 wall 600 s、CPU soft/hard 550/560 s、AS 16 GiB、FSIZE 4 MiB、NOFILE 64、CORE 0、单 CPU affinity、nice≥15。AS 是该进程的地址空间上限，不是物理 RAM 预留，也不代表进程组 cgroup 总量；源码显式写 cgroup_enforced=false、aggregate_memory_or_CPU_quota_claimed=false。

当前 Colab source 上限为 262,144 B、最多 32 个声明 artifact。CPU600 的 input/resource attestation 两项自动加入产物集，也占这 32 个位置。父路由 `execute` 对 CPU600 调用 `run` 的工具观察超时是 1020 s；这不能扩展 child 的 600 s 科学时限。工具观察、科学截止和收集等待须分开记录。

### owned-encoder1560 的不可通用替代性

该版本严格检查 science SHA `7cbb6e016b0294cb69d280ef90cc17c74405490ecd051b7b7acd6b3c4ace8db5`，以及六个精确输入名：SCIENCE_SOURCES.json、CURRENT.f32、BANK_ORIGINALS.tar.gz、QUALIFIED_COHORT.json、ROOT_QUALIFICATION.json、ENCODER_REQUEST.json。它固定 preparation 900 s、science 600 s、reap/publication 60 s；本次未执行任何步骤。

协议还固定 preparation recipe、下载清单与环境核验，不能把 source digest 或输入名换成当前 shared-W/joint 任务就声称仍是同一档位。149,178 B 协议全文已按三片固定 version 保全；其中两段巨大嵌入准备源码/recipe 常量只做完整字节固定，本报告没有把它们的存在计为完整准备算法语义审查。

## 三、产物保存与任务所有权

当前公开 compute 路由对每项回收 artifact 检查 resource contract 的 max_artifact_bytes 字段，并对全体回收产物检查显式 `collect --max-bytes`。后者默认 64 MiB、合法范围至 1 GiB，不能用加大 collect 参数来绕过 profile 或 child FSIZE。适配 CPU600 的载体应使每个输出工作文件≤4 MiB、声明产物数≤32，并保守令全部声明产物（含两 attestations）合计≤96 MiB；是否使用比此更宽的组合必须取得所选底层 runner 的实际完整合同，不能由 router 的逐项检查自行外推。

已保存的 router 代码会核完整 stdout/stderr 分页 SHA/EOF、artifact manifest、逐 artifact 全字节 SHA/长度，以及成功私有任务输入的 before/after attestation 和资源回执。失败任务只会回收 manifest 中存在的产物并记录缺件；完整失败前缀仍须由科学 wrapper 在 deadline 前显式保存。这里没有承诺任何任意硬终止都能写出完整终末包。

新 Colab allocation 必须是同一 provision_key、owned_runtime=true、runtime_submit_attempts=1、合法 endpoint，才进入 bind/submit。未知 runtime 或观察后新出现的别任务 assignment 不能借用。collect 先验证原输出，再对同一个 owned provision_key release/reconcile；释放失败可形成 RELEASE_PENDING，已经核验的输出和释放资格是两个不同状态。上述来源是 `hepta_compute_base.py::task_owned_colab_allocation`、`execute`、`verify_retained_outputs`、`finish_collection`、`release_after_colab_collection` 和 `collect`，均已静读相关完整函数/分支。

当前 Colab 公共 launcher/dispatcher 原字已取回；本次没有读取私有 release-map/account 配置或 SQLite。所选 runtime 的底层 release、bound profile、实际 endpoint、实际可用空间和 owned 生命周期仍需由根后续合法 plan/execute 的回执确认，均未预填。

## 四、Kaggle 的可行方向与尚未确定的 HTTP 原因

完整字段链与单次请求在 `HTTP_FIELD_CHAIN_ZH.md`、`QUOTA_DIAGNOSTIC_CONTRACT.json`。`NORMAL_KAGGLE_QIQIAN_QUOTA.review_required.json` 已由根审核并唯一派发，实际结果在上节及 `root_quota_actual/READBACK.json`；原准备合同保留其当时 actual=null 状态。该调用沿已有官方账号 loader 尝试正常刷新同一账号 token；没有改变账号/scope/allowlist、导出凭据或创建 notebook/runtime。单账号结果不能自动外推另两个账号。

当前 qiqian 的公开 create-only adapter 明确接受 1..43200 秒的有限 submit 时间。该语法能力允许把 16200 s 作为未来待准入请求的一项，但不证明认证、实际CPU/RAM/磁盘、所需依赖或完整输出收集已经可用。通用私有输入仍为≤32件/64MiB，source≤2MiB；更大的冻结模型/原件不能靠路径引用或历史 archive descriptor 代替真实可访问内容。该次 fresh evaluate 的 Kaggle quota 已抛错，未到 targetless submission-readiness，更没有实际提交。

当前运输层的 HTTPError 分支最多读取 64 KiB 错误正文，仅输出允许的 HTTP status、RPC action、API error status/code 和符合严格格式的权限名。本次 qiqian 已由实际原件定位到 refresh/401；没有证据把它描述为具体 token 已撤销、某个 scope 不足或 Kaggle API 协议改变。历史401没有代替本次证据，另外两个账号仍无具体 HTTP 状态。

## 五、可交根的执行接点与明确缺口

对一个**原科学合同已允许 600 秒、完整私有输入≤8MiB且完整输出能按4MiB分片保存**的新实验，现有 private CPU600 是最小现成路由：新 task_id、新私有 manifest、固定由根选择的 ready 账号、原 science/source pin、全部 artifact 名，以及 plan→execute→collect/release 的完整原件。`PUBLIC_OPERATION_ARGUMENTS.json` 给出了准确公开参数位置，全部动态身份/actual 仍为 null；不是一个已经批准或发出的 plan。

对保持 16200 秒、巨大冻结依赖/保存闭包的现有训练实验，当前 Colab compute 路由没有可直接提交的同合同 profile；Kaggle 在时间语法上有候选路线，但当前 HTTP_ERROR 及实际容量/输入/回收尚未闭合。没有给出换名掩盖原资源门、拆成多个 worker 改变科学语义或占用别任务 runtime 的方案。

本报告首先提供可用的当前路由及明确缺失证据。新资源档位、源码部署、认证更改或一次新的科学调用均不属于本次只读补查，也没有发生。
