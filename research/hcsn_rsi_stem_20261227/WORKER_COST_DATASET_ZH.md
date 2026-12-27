# Hepta worker 第二领域：真实执行成本数据集

日期：2026-12-27。本轮已经完成 producer 核查、全量候选流式清点、白名单导出、时间与请求组隔离，以及独立数值验证。**可用于新角色学习的数据已经落盘：73,368 条未删失、终态可信的执行成本记录，覆盖训练、开发和回顾性测试三个分区。** 这是一项系统作业成本领域的监督任务，不是任务效用或全 RSI 能力的验证。

## 1. 冻结成果

完整 NPZ 位于 Pocket4：

`/home/alex/hcsn_stem49878/rsi_worker_cost/hepta_worker_cost_v1.npz`

大小 **6,519,687 bytes**；SHA256：

`cefbf1043cd34b9a2b269b6039197a98eacfd98f6b381f5e55cbb56f91148405`

本地可读的 [hepta_worker_cost_v1.manifest.json](worker_cost_data/hepta_worker_cost_v1.manifest.json) 给出完整 schema、过滤原因、时间边界、来源哈希及分组统计。[hepta_worker_cost_v1.verification.json](worker_cost_data/hepta_worker_cost_v1.verification.json) 记录独立验证结果。

| 分区 | 可信成本 / 退出标签 | 零退出码 | 非零退出码 | 不同请求内容组 |
|---|---:|---:|---:|---:|
| train | 39,974 | 37,673 | 2,301 | 39,755 |
| development | 6,682 | 6,170 | 512 | 6,650 |
| retrospective test | 26,712 | 24,400 | 2,312 | 26,468 |
| 合计 | **73,368** | **68,243** | **5,125** | **72,873** |

同内容请求下的不同真实执行被保留，因为其实际耗时与退出结果可以不同；不能把它们冒充不同任务模板，也不应把其真实结果全部丢掉。跨分区的请求内容组和物理执行交集均为 **0**。本数据没有读取或包含交易模型的测试指标。

## 2. 从目录到可训练数据的实际过滤

本次现场枚举 81,970 个 worker job 目录。预声明的候选创建区间为 2026-12-04 至 2026-12-27 UTC，不含结束边界；实际落入候选区间的目录为 **77,435**。目录 ID 的时间来自控制器创建流程，只用于候选范围；最终划分与耗时使用 worker 自身的 start/exit 时间，不用跨主机时钟差制造 queue-time 标签。

| 全候选清点结果 | 数量 | 处理 |
|---|---:|---|
| 已确认零退出码 | 71,047 | 可继续进入特征与切分资格 |
| 已确认非零退出码 | 5,508 | 同上；不是任务负效用 |
| timeout | 140 | 删失，正常耗时和普通退出标签关闭 |
| cancelled | 87 | 删失 |
| signal termination | 2 | 删失 |
| launch failure | 20 | 独立生命周期状态，未当普通 child 完成 |
| supervisor outcome unknown | 2 | 未知，不能补成成功/失败 |
| terminal / witness 缺失 | 3 | 缺失，不填零 |
| 起始材料缺失 | 626 | 不准入成本训练 |

取得的 **76,809 份实际 runner** 全部匹配已经审查的同一 SHA256：`65564ce756f3a341def2cf34b2c0d54ef3e75960923c6002c4c56db13564ebf1`。这是一项全量哈希核验，不再依赖先前 16 份抽样的外推。

进一步排除 3,178 个不在事前可执行类别白名单中的记录，以及上述 626 个缺失起始身份/分组的记录，得到 **73,631 个不同物理执行行**。其中 73,401 条本来具有可信未删失测量；请求组和时间边界 purge 共涉及 29 组、37 行，其中 33 条本来有正常测量。因此最终可训练/评价标签数是 **73,368**。

完整清点的压缩审计记录仍留在 Pocket4 的任务目录：`worker_cost_census_v1.jsonl.gz`，41,003,813 bytes，SHA256 `f507dd534151904c9b5040fb19fe82cf1ce61294e31e85c18a53cb9ec5358248`。它保存每条记录中实际打开的 request、start、exit、witness、child、launch 和 runner 元数据文件哈希；不含 argv/env/stdin/stdout/stderr 正文。未压缩行流 SHA256 为 `187e4612abd6dbff9c9c13deac0d932c20eb6e366896f5ab8256b969a47313de`。

## 3. Producer 语义已经锁定到哪里

本轮取得并核读了实际归档 runner，以及 `hepta-runtime@ba4ff924efcf02d166394bf6da010631de2f4eac` 的 [jobs.rs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/ba4ff924efcf02d166394bf6da010631de2f4eac/src/mcp/runtime/jobs.rs)。固定 Git blob 是 `ea8699e69bb654988a78eb70e4a04bd4e2ac4aaa`。实际历史模板与该固定提交的整份模板不完全相同，因此没有将当前 Git HEAD 说成全部历史作业的原始二进制。关键发布、waitpid、身份和 owner-stage 函数已经逐项 AST 对照；时间与超时逻辑另外直接核读了实际 runner。

具体来源、函数和版本边界见 [WORKER_PRODUCER_REVIEW_ZH.md](worker_cost_data/WORKER_PRODUCER_REVIEW_ZH.md) 及 [WORKER_PRODUCER_SOURCE_MANIFEST.json](worker_cost_data/WORKER_PRODUCER_SOURCE_MANIFEST.json)。

**耗时定义。** started.at_unix_ms 是 supervisor 在子进程 Popen 前持久记录的 wall-clock 时间；exit.at_unix_ms 在实际 waitpid 和输出排空、flush/fsync 后记录。两者之差是 `supervisor_elapsed_ms`，包含启动和输出收尾。它不是精确 child runtime、CPU time、GPU time或能耗。相同 worker 上相减避免控制器/worker 时钟混算，但仍不能排除未记录的 wall-clock 调整。

**退出定义。** 普通路径的 exit_code 来自原始 child 的真实 waitpid。超时会把它覆盖为 124；部分 supervisor 未知路径会写 125；pre-spawn 错误可写 127。所以筛选同时检查 timed_out、cancelled、status_authoritative、effect_outcome、错误字段是否存在、child receipt 和输出完整/持久状态，不能只判断 code 是否为 0。

**发布绑定。** request/start/exit/witness 的 job 和 nonce 必须一致；witness 的 SHA256 必须匹配 exit.json 原始完整字节及发布协议。导出还复核 started.json 未在清点后变化，nonce 符合 32 hex 格式。源文件以无 symlink 的私有常规文件方式读取，并核对读取前后身份、长度与修改时间。

## 4. 事前特征与目标合同

输入严格是调用时已知的配置。结束时间、退出状态、日志字节、duration 和未来统计都没有进入输入。

| 位置 | 字段 | 原始单位 |
|---|---|---|
| 0–7 | python、shell、build_tool、repository_tool、filesystem_inspection、system_tool、other_language_runtime、hepta_binary 八类 one-hot | Boolean |
| 8 | timeout_seconds | 秒 |
| 9 | cpu_quota_percent | 百分比 |
| 10 | memory_max_bytes | bytes |
| 11 | nice | nice adjustment |
| 12–15 | 四项资源字段是否有有效归档值 | Boolean |

host 仅作为数据来源元信息，目前只有 Pocket4。executable 只映射已知类别，不保留实际路径。资源项是 **requested configuration**，没有将 CPUQuota/MemoryMax 当作实测利用率或峰值用量。presence 表示归档 request 中存在有效值；特别是 nice 可由上游默认填为 0，不能把 presence 当作用户亲自显式设置的证据。None 使用 0 占位、feature_mask=false 和 presence=0 同时表示，不能解释成观测到“0 资源”。

NPZ 同时提供 `features_raw[N,16]`（float64）与 `features_fixed[N,16]`（float32）。fixed 只做预先指定的单位变换：timeout 使用 log1p(seconds)，CPUQuota /100，memory 使用 log1p(MiB)，nice /19，类别与 presence 不变。**没有 fit 全数据均值/方差**；后续任何拟合标准化都只能取 train_indices。

| 数组 | dtype / 作用 |
|---|---|
| features_raw / features_fixed / feature_mask | 原始及固定变换后的事前特征；N=73,631 |
| duration_ms | float64；可信未删失 supervisor wall elapsed；缺失为 NaN |
| exit_nonzero | int8；可信未删失真实非零退出指示；缺失为 -1 |
| duration_mask / exit_nonzero_mask | bool；未删失可信且未被 purge 才为 true |
| measurement_mask | 仅表示测量本身可信；purged 测量可以仍为 true，不能代替训练 mask |
| train_indices / development_indices / retrospective_test_indices | 只指向对应分区的 active 标签 |
| split_id | 0/1/2 为三分区；3 为 purge |
| source_id / request_group_id | S64；仅用于溯源/分组，不作为模型输入 |
| start_unix_ms / end_unix_ms / disposition | 时间与删失审计字段，不作为模型输入 |

`exit_nonzero` 只能解释为**条件于未删失、完整可信终结的进程退出风险**。超时和取消是有信息的删失，仅在这批完整终结记录上拟合的概率不能自动解释为所有请求的无条件失败率。若要学习全部请求的成本分布，应另立删失/生存建模合同；当前文件保留这些状态，但没有把它们塞进普通 duration 回归或零奖励。

## 5. 预声明时间切分和重复控制

时间区间在全量清点前已记录于 [WORKER_COST_PROTOCOL_V1.json](worker_cost_data/WORKER_COST_PROTOCOL_V1.json)：

| 分区 | UTC 区间，左闭右开 |
|---|---|
| train | 2026-12-04 00:00 → 2026-12-16 00:00 |
| development | 2026-12-16 00:00 → 2026-12-21 00:00 |
| retrospective test | 2026-12-21 00:00 → 2026-12-27 00:00 |

执行身份由 host + job_id + launch_nonce 绑定。同内容请求的完整 request_digest 用于跨分区隔离；它在已审查上游契约中覆盖 executable、args、资源配置、host、cwd、env 和 stdin 原始内容，不含 job_id、nonce、created time 或 idempotency_key。因此可以使用已存摘要而不读取 stdin，且不同 key 下的同内容运行仍是不同真实执行。

全候选有效请求摘要有 76,120 组，413 组出现重复，共 689 次超出每组一次的真实执行。未将这些重复呈现冒充独立请求。对于同组起止跨越分区边界、终结时间未知导致无法证明完整处于窗口内的组，整体 purge；同组已知非 stdin 字段的 opaque hash 和资源配置也做一致性检查，未发现冲突组。

这里的隔离是**相同请求内容的隔离**，没有未知的跨请求用户 task/session 关联时，不能承诺完整语义任务家族也完全隔离。历史上游二进制身份没有逐 job 重新认证，也没有为复算摘要去读取私有正文；这两个限制保留在 manifest 中。该集是回顾性来源，不是预先部署后取得的 prospective holdout。

## 6. 实际验证与角色用途

独立脚本再次从冻结 NPZ 读取并核验全部行：文件 SHA、N×16 形状、one-hot 与 presence/mask 一致、单位变换逐元素相同、active duration 等于端点时间差、删失/未知保持 NaN/-1 且 mask=false、退出标签与可信 disposition 相符、各 active 标签终结时间严格早于其窗口结束，以及三分区 request/execution 集合无交集。原始 memory bytes 在本数据中也没有超过 float64 可精确表示整数的范围。验证没有调用模型，也没有读取交易模型 test 指标。

执行脚本与来源文件：

- [worker_metadata_projection.py](../../tools/hcsn/rsi_stem_20261227/worker_cost_data/worker_metadata_projection.py)：按顶层 JSON 白名单解析，排除值仅结构跳过/摘要，不解码 argv/env/cwd 正文。
- [scan_worker_cost_metadata.py](../../tools/hcsn/rsi_stem_20261227/worker_cost_data/scan_worker_cost_metadata.py)：流式清点、哈希、终态绑定和删失分类。
- [build_worker_cost_dataset.py](../../tools/hcsn/rsi_stem_20261227/worker_cost_data/build_worker_cost_dataset.py)：固定时间分区、请求组 purge 与 NPZ。
- [verify_worker_cost_dataset.py](../../tools/hcsn/rsi_stem_20261227/worker_cost_data/verify_worker_cost_dataset.py)：独立全数组与时间/分组校验。

本数据为七 family 中 **PRED / CTRL**、11-role 中 **Predictor / Router** 提供第二个真实学习领域。Predictor 可以研究资源配置条件下的执行成本与退出风险；Router 可以把经验证的成本预测作为调度输入。这里没有多 host 的合法路由候选、propensity 或反事实结果，因此不能据此直接训练并宣称最优路由策略。

特征只有可执行类别和请求资源，未提供参数内容、任务结构、输入大小、host 当前负载或真实资源消耗。成本是否足够可预测，仍须和训练集常数、按类别统计、简单回归等强基线在固定分区比较；大模型参数量不能替代这个实证。新任务应有独立 typed frontend / role head、目标单位和 retention 合同，不能直接覆盖旧 8→4/4/1 checkpoint 的语义。

## 7. 本轮关闭与保留的边界

已关闭：只停留在目录清点、缺真实非零退出与耗时标签、未锁 producer、无跨时间分组证据、缺可运行导出及完整哈希这几项。实际训练分工已收到文件、schema、标签计数和 SHA，可继续三规模新角色适配及 baseline 对照。

仍须独立证明：模型对新领域的真实收益、基座更新后的旧角色 retention、无条件失败/删失成本建模、多 host 路由效果，以及通用语义任务的独立 outcome。正常退出、超时删失和非零退出保留不同合同；本轮没有构造 task success、reward 或 global utility 标签，没有修改旧 49 标签成本资格集，也没有启动 GPU 训练。
