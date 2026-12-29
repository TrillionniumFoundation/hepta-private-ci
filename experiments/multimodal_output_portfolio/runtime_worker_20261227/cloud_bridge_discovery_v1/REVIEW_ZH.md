# 云资源入口与现有就绪证据

## 结论

**Colab / Kaggle 的正式桥接入口存在，不能由 H 的七个主机别名中没有云名称推断桥接不存在。** 本次从已保存正式请求定位并只读确认 ROG 的 `/home/qian-qi/.local/bin/hepta-compute`，其当前正常分支指向固定的 v23 bootstrap。先前该 CLI 的正常调用已完成；最近已保存的两份 qiqian 结果仍是 `ready=false`。本轮未执行 bootstrap、未探测任何 provider session，也未分配云计算。因此可确认现存入口和已有失败依据，不能确认此刻已获得可运行云会话。

本次 79 项保存证据检查通过，结果见 [RESULT.json](sandbox:/workspace/scratch/29c21622cfa1/repo_audit_cloud_bridge_discovery_v1/RESULT.json)。没有新科学调用、登录、账号轮换、后台自动化或凭据读取。

## 三个不同层次

| 层次 | 已核事实 | 能支持的判断 |
|---|---|---|
| H 当前主机配置 | root 461 的原 host_list 为 `ai395 / desktop / mac / main / pocket4 / rog / x230`；effective_config 明言只给配置能力，不验证目标可达性或特定参数授权 | 云 provider 不是此列表中的 host alias |
| 正式云入口 | 当前 `hepta-compute` 470 B，SHA `bb872d00d0b7139d972d196c0e0059423713bf722ee77c5247d44f21dcb00d85`；当前 bootstrap 4,523 B，SHA `460f386f11e9d3fbc17c018095e80c6fa315fe5e4c77fd8ecdc431b4acd0ddb4` | 可定位既有 CLI 桥接；未在本轮重新执行整个 release 校验或认证 |
| 云资源就绪 | 已保存的阶段 437 Colab / Kaggle qiqian 检查都完成，但都 `ready=false` | 当前交接没有已建立的 ready session 证据；不把命令 exit 0 当成 GPU 可分配 |

配置原件为 [ROOT_461_HOST_LIST.tool.json](sandbox:/workspace/scratch/29c21622cfa1/repo_audit_cloud_bridge_discovery_v1/evidence/ROOT_461_HOST_LIST.tool.json) 和 [ROOT_461_EFFECTIVE_CONFIG.tool.json](sandbox:/workspace/scratch/29c21622cfa1/repo_audit_cloud_bridge_discovery_v1/evidence/ROOT_461_EFFECTIVE_CONFIG.tool.json)。当前可广告的 114 个 H 工具没有 cloud / colab / kaggle 专名，但通用正常 process 入口可以承载已配置 CLI；这两种接口不是同一份清单。

## 现存入口的实际接线

默认分支通过固定解释器
`/home/qian-qi/.hepta-kaggle-adoption-releases/sdk-20261109-v1/venv/bin/python -I -B`
进入
`/home/qian-qi/.hepta-kaggle-adoption-releases/v23-readiness-diagnostics-29c21622-v2/bootstrap_fixed.py compute ...`。
仅 `diagnose-inputs` 使用旧 v10 的专用分支；本报告涉及的 `evaluate` 走 v23。

当前 bootstrap 将 `compute` 映射到 `hepta_compute_adoption`，要求 isolated / no-bytecode、固定用户 home、解释器 prefix 和自身路径；还要求固定 23 成员 runtime-files 清单，并在导入前逐文件核 SHA。源码列出 `hepta_compute_base.py`、`trusted/account_launcher.py`、Colab 与 Kaggle 的对应协议模块。这些保护条件原样保留，本次只静读入口，不执行导入或读取账号配置。完整只读原件为 [hepta-compute.current](sandbox:/workspace/scratch/29c21622cfa1/repo_audit_cloud_bridge_discovery_v1/originals/hepta-compute.current) 和 [bootstrap_fixed.current.py](sandbox:/workspace/scratch/29c21622cfa1/repo_audit_cloud_bridge_discovery_v1/originals/bootstrap_fixed.current.py)。

已保存的官方 help 明确支持 `evaluate --provider {kaggle,colab} --account ... --accelerator {T4,cpu}`，以及 plan / execute / inspect / collect 和独立 batch 路线。其资格来自当前 provider 观察，不来自历史 job 行；历史已完成目标的 adoption 另有固定授权链。存在这些命令不等于任意新输入已经取得运行许可。

## 先前资源选择的原件

| 已保存检查 | 正常作业 | 完整 stdout / stderr | 实际结果 |
|---|---|---|---|
| 所有已配置 provider/account 对，T4 | `1a2b1b1c47e-d253-2e2ad` | 已核原正常控制与完整两流 | 6 对候选、0 ready；Kaggle 为 `TRANSPORT_ERROR`，Colab 为 `BOOTSTRAP_OPERATION_FAILED` |
| qiqian / Colab / T4，阶段 437 | `1a2b49b88b3-d253-35d5d` | 465 / 0 B | `AUTH_KEYRING_LOCKED`，ready / authenticated 均 false |
| qiqian / Kaggle / T4，阶段 437 | `1a2b49b9c6f-d253-35d61` | 457 / 0 B | `HTTP_ERROR`，ready / authenticated 均 false |

六对是 3 个已配置账户与 2 个 provider 的组合，不能写成每个 provider 各有六个账号。原全配置检查为已发 `3cd48e7eee32c19e445c1b333c8e279f4b99df96` 的 `cloud_readiness_20261226/all_configured_t4_v1`；随后两项原件在已发 `442b33150fe1f0d24a305e9d4104c2e155b98241` 中的 `current_qiqian_readonly_437`，完整子树 `5061fa95b62e293ea32721f6fc7300a591130d7c`。

本轮从这些固定 Git 对象取回原请求、START、STATUS、两流和 RESULT，逐文件核 Git blob / bytes，并核正常 job 一致、无重试/取消/超时、日志完整与 stdout 的结果一致。后两项原件见 [Colab RESULT.json](sandbox:/workspace/scratch/29c21622cfa1/repo_audit_cloud_bridge_discovery_v1/qiqian_437/colab/RESULT.json)、[Kaggle RESULT.json](sandbox:/workspace/scratch/29c21622cfa1/repo_audit_cloud_bridge_discovery_v1/qiqian_437/kaggle/RESULT.json)。

`HTTP_ERROR` 原件没有给出具体 HTTP 状态、响应正文或根因；不能擅自写成 403、凭据无效、配额耗尽或云端永久不可用。`AUTH_KEYRING_LOCKED` 是已保存观察的明确错误，不据此读取或修改 keyring。历史 false 状态也不能证明所有当前会话仍然不可用。

## 后续资源策略

保持用户的 Colab / Kaggle 优先偏好。真正启动新的云科学作业前，仍需官方当前 readiness、明确环境/模型/输入身份与同一冻结数值 profile；已执行的 ROG / desktop 原作业不迁移或追认成云执行。若以后安排新的官方只读检查，复用这条已定位入口与明确 provider/account，而不是猜账号或轮换凭据。

当前只有现存入口和未 ready 的保存观察，故继续已经授权的有界 ROG CPU 源码、数学及小型验证工作，不因缺少云 ready 证据停止研发。本次没有发出新的 evaluate、plan、execute、login 或 cloud session 请求；对远端仅发生两次固定公开源码文件读取。

四模态 actuator / critic 后续审查将使用 ndu_theory 独立冻结的源码，不触碰其正在写入的候选目录；本说明没有新增执行授权。
