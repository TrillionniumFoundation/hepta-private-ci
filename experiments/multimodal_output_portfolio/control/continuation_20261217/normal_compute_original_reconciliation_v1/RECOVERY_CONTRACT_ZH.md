# HeptaRuntime 原任务对账与 Colab / Kaggle 正常路线静态复核

## 结论与范围

原 Colab 科学任务仍为 **UNKNOWN / RECONCILIATION_REQUIRED**。已从固定 Git 提交找回原请求、正常执行观察、后续观察、取消尝试和 be7b 状态记录；完整身份与 ROOT 给出的 d49 任务相符。本包没有调用 H、云端 CLI、HIA 或模型，没有执行科学源；只读取 Git 正文、核对文本和字节，并准备 ROOT 可审的正常请求。

最小对账优先采用原账户的 **`run inspect-key`** 读取原提交账本，以及独立 Kaggle **`evaluate`** 元数据查询。前者不刷新云端，不能独立消除 UNKNOWN；后者不能证明实际算力已分配。继续获取当前云端状态的正常 `status` 路径存在，但必须准确承认其账本、缓存和既存取消意图的副作用。

本次是具体入口及关键函数的静态复核，不增加全仓语义覆盖统计；全文保存不等于每一行都完成语义审计。

## 1. 原任务身份及已取得的结果

| 项目 | 固定身份 |
|---|---|
| Host / account | `rog` / `sunfo` |
| Router request-id | `ndu-colab-shared-policy-range-normalized-v1` |
| Provision / provider key | `hc-aa42f71f55c589f1036d031d48a9890dc35832e7` |
| Adapter job | `d49efbb8-9350-4a08-a9d5-4756bb240227` |
| Endpoint | `m-s-ase1a3-29lmcxs9xraf2` |
| Kernel | `78b57f64-1ae7-4e93-82d5-ff36489cb8c4` |
| Session | `18404cec-1097-4057-ae10-20abb7b34490` |
| Intent digest | `520c0f21557115bbe1a9116f3be94aee65e92e0d31022f59c0ed563a770f5309` |
| Scientific source SHA256 | `1651e6f0f989c1c2706eae03915ffd8e13bd60632cdebcf98a3b6613f2f74520` |
| Payload SHA256 | `e66b8e3b697423f5b3ba325a66954196dbbc0694f91c634ef80b6564c0b96f6c` |

普通 SHA256 派生核对与原 provision key 相符；该元数据核对没有新建请求。全部身份见 `IDENTITY.json`。

原 be7b 载体是 `COLAB_ACCOUNT_STATUS_AFTER_CANCEL.json`，Git **ef84ae3c3a640036cd33d36717c324376c346f57**，9,837 B。其外层管理进程 `1a292a292db-774e-be7b` 正常 exit 0、完整 stdout 1,914 B；内部任务仍为 `state=unknown`、`submit_attempts=1`、`cancel_requested_at=null`、`cloud_execution_stopped=false`、`cloud_receipt=null`、`artifacts={}`、`cloud_observation=unavailable`，错误为 `FileNotFoundError`。**外层状态查询成功不等于科学计算成功。**

原正确账户取消入口曾返回 `launch_unknown`：外层 job `1a2929e0a66-774e-be44`，随后其管理作业目录 FileNotFound。载体 Git **41a2b771c9c1ce36a415ad4c9c4966821d001371** 保留取消结果未知；目录缺失不能证明没有副作用。更早的顶层 `hepta-compute cancel` 是解析器拒绝、exit 2。本包不重发取消，也不因后来的 null 改写 be44 历史状态。

证据固定于 private-ci 提交 **c25b24cba39e7d931f5129375674229971a2ab15** 的 `shared_policy_range_normalized_v1/`。记录保留其原始 UTC 时间，没有被改写为本复核当前的资源状态。

## 2. 版本纠正：历史 0.1.6 与原任务 0.1.7 分开

最初给定基础 CLI 原件真实存在：Git `7b440647992d6a19747b72552a3be602a9542584`，115,383 B；完整 SHA256 为 **bd9096289d9e1a8612488f96fb0c91c984e504fef07c0a77d5e7c3050c5ee5e9**；版本为 `0.1.6-live-capacity+private-inputs-review-v2+exact-mount-layout-v1`。

但 d49 实际请求使用 `--colab-private-inputs-v1`，记录明确给出 **`0.1.7-colab-private-inputs-v1-process-limits+adoption-v1`**。已发布 completion 和 activation 的正常记录将后者与实际入口连接，不能继续把旧版本当成原任务运行版本。

| 0.1.7 关键文件 | Git blob | SHA256 |
|---|---|---|
| `hepta_compute_base.py`，122,251 B | `4af974a7403c9afe7cfe85deafdaade589081672` | `c2c52489b929e8a516c6fd04880fa9ab2711ba8f218ebd020147a966716607ee` |
| `hepta_compute_adoption.py`，25,238 B | `879acea0f282fa3d0be35989a198e9618cd86b84` | `667d229d319ab168026c09f55ab1eb398005f0e74d061ac3f5e312d766a0d849` |
| `hepta_colab.py`，56,671 B | `79524ee211427209dda1db18f0df9e7cbeba72c6` | `906eb5d98e44274c1f2638aa90203293cb11ffc63c919eee7be942ace716f594` |
| `account_launcher.py`，10,561 B | `734749457a7e5154df0cf685a5f4f0db98c591f4` | `6fea463d8a842193823f7629be35a60954f5e7aa847619301e29399e8370726b` |
| `release_dispatcher.py`，25,699 B | `a8ba360e41a02eee4580e59b48e4379e92a7f959` | `e9b28803bd7a83dcbc9524fb98dbdc5c586c0d9c7f84a8ff9bffe1f3f471dbba` |

`ACTIVATION_NORMAL.json`，Git **09af4089af9fe03614020ce0e1779eed9d4bdedb**，保存三个正常入口的完整 postimage 回读：

- `hepta-compute` 指向固定 `v14-colab-private-inputs-process-v1/bootstrap_fixed.py`，SHA256 `0bef35e8979494b225d2524eb262d3768e8377b33eea10d20bce80c996eedefe`。
- `hepta-colab-account` 指向固定 dispatcher，SHA256 `783869c4188386b38a798d1eadf37dfb55fd56a921cb154934ae91592849d95a`。
- Active release-map SHA256 `65f82444a9db032f46ed329b7c1c2bfe61afe5992bff5b2151bbb2aba0174491`。

`COMPLETION_RECEIPT.json`，Git **f2b7d2769a7ec7dccc18215e5d3c0a69b4b65bb5**，记录 46 个 release 文件完整；关键源码 SHA 与本包完整 Git 正文相等。这证明历史激活与原任务调用链，本子代理没有重新远端 stat，不声称它证明现在磁盘始终未变。

Dispatcher `_ledger_runner`（233–308 行）只读 SQLite 路由元数据；`make_plan`（478–507 行）根据**原 job 保存的 runner**选择 retained release。缺失 job、未知 runner、身份冲突会拒绝，不能手选旧 release 绕过。账户入口仍核验 provision、账户、profile、endpoint、kernel 与 session（34–108 行）。本包未修改任何绑定。

## 3. 最小正常对账合同

`REQUESTS.json` 含固定完整参数，ROOT 是唯一执行者。两个优先请求使用新的**管理操作**身份，没有新科学源或科学任务 key，不调用 plan、execute、submit、run run、分配或绑定接口。

### 3.1 原提交键只读查询

正常 argv：

```text
/home/qian-qi/.local/bin/hepta-colab-account
sunfo --provision-key hc-aa42f71f55c589f1036d031d48a9890dc35832e7
run inspect-key --key hc-aa42f71f55c589f1036d031d48a9890dc35832e7
```

这里 `--key` 是原 **provider** 提交键，不能替换成 router request-id 或 H process digest。普通账户与 dispatcher 执行原身份检查；adapter `read_only_ledger`（359–410 行）使用 SQLite `mode=ro`、`query_only=ON`；`inspect_submission_key`（413–442 行）返回原 job、code/runner、artifacts 和 private-input 合同，**不构造 provider、不刷新云端、不提交计算**。正常入口的锁、目录检查与本地 housekeeping 仍可能发生，不能承诺整个 CLI 对本地文件系统零写入。

必须核对 `IDENTITY.json` 的全部身份和 `runner_matches_current=true`。账本缺失、found=false 或身份不符不能允许重发原科学任务；查询成功也只提供 retained state。

### 3.2 可选命令的准确作用

| 正常命令 | 能取得什么 | 必须承认的作用 |
|---|---|---|
| Account `run status --job-id … --local` | 本地原 job 状态 | 不刷新 provider；但构造 Ledger，包含表、目录权限及 WAL 初始化（124–170、625–628、1116–1126 行） |
| Account `run status --job-id …` | 尝试读取原云端 status、manifest | 写本地 reconciliation / cache；若云端仍 starting/running 且已有 cancel intent，会投递原取消标记 |
| Router `inspect --request-id …` | 原 router reconciliation | 写 router 记录；可根据被核验的缺席证据退休本地 reservation；通常调用上述 status |
| Account `run read …` / `run fetch …` | 原日志或产物 | 可能先 refresh，同样继承待投递取消与缓存作用；fetch 写本地目标 |
| Router `collect --request-id …` | 核验和整理产物 | 下载、缓存、写账本，而且可能 **release 原 owned runtime** |
| Account `run cancel --job-id …` | 记录并尝试落实取消 | 先写取消意图，再可能上传固定身份的 `cancel.request.json` |

status 的取消行为来自 `hepta_colab.py` 575–576、642–680 行：只在原账本已有取消时间且云端状态适用时继续递送，不创造另一科学计算。旧 be7b 的 null 不保证将来仍为 null。故 fresh status/inspect 被列为**可审的正常操作观察**，没有标成严格远端只读。

已激活 `hepta_compute_adoption.py` 325–394 行的 parser 没有顶层 status/cancel；inspect/collect 不接收 `--json`，JSON 本来就会输出。原顶层 cancel 的 exit 2 与该源码相符。

### 3.3 原集合收集与取消不加入优先队列

原 `COLLECT_PROCESS.json` 作为证据保留，不加入优先执行队列。原参数 `--max-bytes 4194304` 不变；源码分别限制各日志流及 artifacts 累计，不能误写成所有日志和文件总共 4 MiB。

Adapter 的成功终态要求 stopped、process group 不存活、exit 0、完整 manifest、全部请求文件及私有输入/资源 attestation（`hepta_colab.py` 556–617 行）。原声明七件为：

- ADMISSION.json、CANDIDATES.json、GRADIENT_CHECK.json、RESULT.json、TRACE.json；
- hepta-input-attestation.json、hepta-process-resources.json。

stdout/stderr 另行收集。普通完整 collect 路径核验日志游标、每件大小及 SHA；已有 outputs 的快捷路径仅核验保存条目与终态，不能单凭 outputs 存在推导原 intent 全集已收齐（`hepta_compute_base.py` 1749–1776、1860–1862 行）。之后可以进入 `release_after_colab_collection`（1818–1844 行）；`finish_collection` 也有最终私有输入收据检查。ROOT 应先核完整集合与原终态，不能把 collect 当作无副作用探测。本包未声称另一个 Git 修复已经部署到这个 base。

正确取消语法已在合同写明，但 be44 历史未决保留；文档命令不是新的取消尝试。所有进一步资源操作由 ROOT 根据正常授权和具体证据决定。

## 4. Kaggle 独立资源元数据

优先普通 argv：

```text
/home/qian-qi/.local/bin/hepta-compute
evaluate --provider kaggle --accelerator cpu --timeout 60 --json
```

60 是拟评估 CPU 请求的时长需求，不会启动 60 秒实验。没有 account 参数时，对配置的 Kaggle alias **分别**查询并返回 candidate，既不合并配额也不自动换账户。管理进程自身上限为 180 秒、256 MiB、CPUQuota 100%、nice 15，和原科学任务预算分开。

0.1.7 base `probe`（1046–1105 行）经普通账户 launcher 先请求 batch quota，再请求 batch readiness，分别保留账户身份、认证、配额、ready、creation protocol、inventory 标记及 blockers。CPU 的 eligible 规则仍要求正常 quota schema 与后续认证/readiness，不表示 CPU 已分配。evaluate（1145–1161 行）明确返回 `quota_is_allocation_guarantee=false`、`automatic_account_rotation=false`。

Adoption wrapper（62–77 行）的特定 tomas/cpu 分支可能返回 `registered_completed_target_adoption`，同时声明 `authorization_required_per_request=true`、`target_capacity=1`、`target_reusable_pool=false`。它不是无需授权的通用池。本包不触发 adoption、不签名、不修改 owner。

## 5. 对后续小规模 NDU 研究的实际支持边界

正常路线的存在说明接口具备相应能力，不说明当前资源可用或一次新研究已获科学验收。已激活 Colab 私有输入协议（`colab_private_protocol.py` 15–26 行）固定：

| 项目 | 已激活协议值 |
|---|---|
| 科学子进程 | CPU，wall 60 秒，CPU soft/hard 45/46 秒 |
| 地址空间 / 文件 | AS 1 GiB，单件 file limit 4 MiB |
| 调度 | 单核 affinity，nice 15，nofile 64，core 0 |
| 输入 | 最多 16 件，单件 4 MiB，总计 8 MiB，bundle 9 MiB |
| 资源证明范围 | scientific child process；cgroup_enforced=false；不声称 aggregate memory/CPU quota |

小型标准库有理验算在接口大小上可能适配，仍需其具体方案、输入清单、原预算与当前环境准入。SciPy、Torch、模型权重、GPU、下载权限和真实训练吞吐均不能从入口源码推出。若某个原研究合同要求 aggregate cgroup 限制，这个只证明子进程 rlimit 的协议**不能直接满足该条件**；不能为了换后端默默降低验收要求。

原 d49 不能以新名字重交到 Colab 或 Kaggle。未来不同研究使用独立目标、明确预算和收据，不把新的成功归为旧 UNKNOWN 的结果。当前静态包没有准备新的科学实验。

## 6. HIA 原身份的并列记录

原 key 为 `ndu-action-ticket64-512-native-core-v1`，host `x230`、job `1a292b85262-774e-bf84`。完整 HIA request digest 是 `b0344d72b039517d442896e01efcbf2489aff38c5e08a961df2ad27c43579e8b`，不是 ProcessStart digest，本包不据此构造 process_start。

ROOT 后续报告正常 process_status / process_read 均返回明确 `FileNotFoundError private_job_directory('1a292b85262-774e-bf84')`。原始新观察由 ROOT 保存，本子代理没有调用 H，也未将目录缺失解释为计算没有发生、成功或失败。合同中的两条 HIA 读请求仅供参照，默认不因本包存在再重复一次。

先前 HIA 静态包冻结 DEL 为 `8c9e8075baedf96189b71d11e1884a318ff28ce0`。本地离线历史未删除；环境恢复后，46 payload 加 DEL 共 47 件、1,915,292 B 已逐件匹配冻结 bytes/SHA，旧 DEL 正文未改。ROOT 仍负责发布和最终复核。

## 7. 执行、权限与证据边界

所有新请求仅已准备，尚未执行。本子代理未调用远端 process、科学训练、模型 import、HIA/native、AST/compile，没有修改资源 profile、凭据、owner、catalog、限额或 Git ref，没有规避源码大小上限。发生的工作仅为正常 Git 只读/不可变文本 blob、本地 metadata 字节校验和文档写入。

`SOURCE_LEDGER.json` 列版本、来源 Git、字节、SHA 与实际阅读范围；`REQUESTS.json` 区分优先元数据查询、可选有副作用观察、只说明而不排队的取消/收集。复制保存的历史 PROCESS 文件一律是证据，不能视为本包新授权的执行队列。

### 原始来源定位

所有 source 与 evidence 在本包保留精确字节；Git 来源固定在 `SOURCE_LEDGER.json`。下列永久路径便于逐行核查：

- [原 d49 的 be7b 正常状态记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c25b24cba39e7d931f5129375674229971a2ab15/experiments/multimodal_output_portfolio/control/continuation_20261217/shared_policy_range_normalized_v1/COLAB_ACCOUNT_STATUS_AFTER_CANCEL.json)
- [原 d49 正常取消尝试记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c25b24cba39e7d931f5129375674229971a2ab15/experiments/multimodal_output_portfolio/control/continuation_20261217/shared_policy_range_normalized_v1/COLAB_CANCEL_OBSERVATION.json)
- [0.1.7 基础 router 全文](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c25b24cba39e7d931f5129375674229971a2ab15/experiments/multimodal_output_portfolio/control/continuation_20261217/colab_private_inputs_v1/preparation/postimage/hepta_compute_base.py)
- [0.1.7 Colab adapter 全文](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c25b24cba39e7d931f5129375674229971a2ab15/experiments/multimodal_output_portfolio/control/continuation_20261217/colab_private_inputs_v1/preparation/postimage/hepta_colab.py)
- [正常 activation 完整记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c25b24cba39e7d931f5129375674229971a2ab15/experiments/multimodal_output_portfolio/control/continuation_20261217/colab_private_activation_v1/ACTIVATION_NORMAL.json)
