# 冻结 48 维表示与价值用途诊断：ROG 一次执行合同

## 范围和当前状态

本合同接续已审的五设计草稿（Git tree `4e84365e5388bccee36dc861f848195b06d7e115`），科学执行尚为 0。只比较固定的旧 24 个状态特征、原 24 维联合后验、同一已保存 Gaussian 联合状态的四种确定性 lift。三类六个原 `2×48` F32 读出字段全部保持原字；不训练、不求解新权重、不选新参数、不新增观察或 seed。

64 条 T64 流来自两族各 16 个独立 seed 对，每对含依赖镜像，已在 PRED v4 暴露。本轮是诊断，不能称新盲测。当前二元状态的 Bayes 0–1/proper-score 最优只需状态边际；本实验不能预设完整联合状态一定更好。保留冻结旧头可能不适合新表示这一解释，而不把它错误归因于底层后验。

固定五设计顺序：ORIGINAL_JOINT、ORIGINAL_INDEPENDENT、GAUSSIAN_MARGINAL_ONLY、GAUSSIAN_INDEPENDENT、GAUSSIAN_JOINT_PUSHFORWARD。旧 24 特征每条流只计算一次并在五设计中复用；六字段原 `C.score` 保持两个 F64 行点积后相减。原 12 假设 p/h 支持不变；Gaussian 33×33×2 全部质量经既定 nearest-grid 映射，绝不把摘要 reshape 为 24 维后验。

## 已完成的输入保全与新输入闭包

Root 唯一 custody 作业 `1a2d22a5b82-5600-1511` 已真实 success/exit0/complete/durable/terminal。两份大 RAW.zip 共 145,023,012 B，前后全 SHA 一致；选择器逐一检查 8,320 个原帧头与 SHA，只复制 64 个 Gaussian 终点帧，原始双精度值没有解码。2 份 INPUTS 原字及 2 份规则原字同时保存。该准备的数值数组、标签值、模型、指标、RNG 调用均 0；原 RESULT 聚合与帧元数据 JSON 解析另计，不能称完全未解析 JSON。

选定 bundle 为 69 文件加自己的 manifest，共 **2,914,115 B**，最大文件 852,046 B。`INPUT_FREEZE.json` 绑定每个选定原字文件及流顺序。另由 `SOURCE_FREEZE.json` 绑定 30 个历史源/资产、原 source freeze、三份字段 archive、三份资格证据、原 admission、新源码与历史运行时观察。源清单中的历史 NPZ/evidence 明确是不可变输入，不冒称 Python 源码。两份 freeze 联合给出执行期全部任务消费路径，分别前后验 SHA；没有重新生成选择帧或历史权重。

大 trace 的 custody 96 MiB/件和 224 MiB 工作域，与后续科学输入的 4 MiB/件、8 MiB 合计是不同域。本次源与选定输入联合也须不超过 8 MiB。既有 266 MB 总归档运输不进入本次科学合同。

## 正常云优先检查及回退原因

只读检查了真实安装 v24 `hepta-compute`，不是旧公开 router。正式 CPU600 私有输入支持最多 16 个输入、4 MiB/件、8 MiB 合计，可承载选定输入封包；但其科学子进程硬 `RLIMIT_FSIZE=4 MiB`。当前 Colab NumPy 2.4.6 与冻结的 2.3.5 不同，不能直接采用。所需官方 wheel 超过该硬限，不能在该子进程中正常安装；不通过分片、源码伪装、提高限额或换 selector 绕过。

另一正常 advertised owned-encoder1560 路由的实际源绑定专用 EmbeddingGemma2 配方、科学 source SHA 和输入集合，不是通用准备服务。Root 因此决定本轮回退既有 ROG venv，保留未来独立 NumPy 2.4.6 云复现为另一协议。本轮不安装任何依赖、不修改环境/profile、不发布私有输入到 public 路由。

原解释器名义路径为 `/home/qian-qi/.local/share/ndu-natural-residual-env-recovery-ca8ebade3ce1-v3/venv/bin/python`，CPython 3.12.3、NumPy 2.3.5。新 metadata 先复核旧 PRED v4 的 2,076 个实际运行时文件（126,123,507 B）与完整解释器/venv/startup 身份，再从已知 NumPy/SciPy 安装 RECORD 补闭包及现存 pyc，核 SciPy 实际版本；不会猜版本或扫整个 host。metadata 不导入 NumPy/SciPy/actor，不解码数组。原 Stem 的 SciPy 导入保留，不替换或 stub。

新 runtime observation 仅证明该限定闭包；Root 在真实 metadata 成功后另发 admission。它不代表整个 OS、未来所有动态库或全域浮点误差已证明。科学 worker 在首个目标前及结束时再次核该清单和实际版本；原 Stem 自带 runtime_id 门仍执行。

## 数据角色、原件和唯一最终对象

原 INPUTS.json 混合保存观察和隐状态：角色拆分必然解析全部 4,096 个旧观察值及 4,096 个已暴露 latent 值。只有 observations tuple 和无标签的保存状态进入 `prediction_panel`，family/seed/true p/h/targets 不进入 actor。不得声称原标签文件未读或操作系统级信息隔离。

所有 64 个预测行（六字段×五设计的原分数、动作、旧特征、后验、关联分解、点误差和两个规范边际）逐行 fsync，完整读回后写 `PREDICTION_SEAL.json`。随后才调用评价器。它逐行 fsync `EVALUATION_ROWS.jsonl`，显式保存 **64 个 terminal_label、每行 33 个 payoff，共 2,112 个 payoff**，以及两个 proper score。完整保存数据可独立重构汇总；不能把本地临时列表当已发布原件。

唯一对外比较的最终对象是 `actual_once/science/RESULT.json`，schema `hepta.representation48.result.v1`。它同时绑定两份完整行文件、prediction seal、source/input/runtime/review 身份、全部计数和分族汇总。只有 worker 真实 exit0、owner 真实 exit0、外层 authoritative 终态、完整证据最终上限检查共同成立才算完成。局部文件含 completed 字段不能替代这些条件。

评价是固定终点分类收益 G=1{动作正确}，无其他成本、动作不改 law。报告描述性均值/二阶矩/方差及符号 NDU 表达式，不选 beta/Delta，不计算金融 PnL、不声称 continuation/Reset/停止价值闭合。43 个固定对照×2族=86 个描述性 seed-pair 对照；无新增 bootstrap、显著性检验、test 择优。

## 成功控制流的计算账

| 工作 | 固定计划 |
|---|---:|
| 原 C.load_fields | 1 次，3 archive / 8 arrays / 768 F32 字段词 |
| 原 CLOCK.load_cells | 1 次；成功控制流推出 2 次 Stem.loads |
| Gaussian 保存帧 | 64 帧 / 139,392 个 F64 质量 |
| 原规则读取 | 2 次 / 132 个 F64 literal |
| Core initial / step | 128 / 8,320 |
| 原观察 / 原 Bayes forecast / observe | 各 4,096 |
| 原 Bayes hypothesis update | 成功路径推出 49,152 |
| 原字段 score / 逻辑行点积 | 1,920 / 3,840 |
| 点误差 / 固定头区间 / 关联恒等式 | 1,920 / 384 / 640 |
| 显式评价行 / payoff / proper-score 行 | 64 / 2,112 / 128 |
| 数学 log / 固定成对对照 | 128 / 86 |

算法层新增 Gaussian step、direct DP、随机生成器/seed、样本、拟合、参数更新均为 0。数值库导入内部工作与原 cell 张量总 scalar 解码未穷尽插桩，不把这些未计项写成实际 0。调用账区分 entered/completed/raised；失败保留已完成下界，不能据未返回推零成本。原 Gaussian 状态形成的历史费用另列，不能把缓存视为免费端到端能力。

## 一次性、墙钟和失败保全

metadata：45 s 硬墙钟，CPU 30/31 s，512 MiB AS，H 外层 50 s。仅创建新 metadata namespace，不会启动科学。Root 核真实终态与 freeze 后才签最终科学 admission。

科学 worker：父传绝对 spawn 时刻起 58 s 合作工作截止、60 s 总截止（含 import/runtime SHA/加载/计算/逐行 fsync）；CPU 55/57 s，512 MiB AS，1 CPU、单数值线程。owner：84 s 成功门、88 s 硬截止，父 CPU15/17 s、AS256 MiB 的硬限制在 child spawn 后设置，避免把较低 hard limit 继承给 child；Root H 外层90 s，aggregate memory request768 MiB。这些是上限，不是运行时预测。

owner 只 Popen 一次，临界登记段屏蔽 ALRM/XCPU，child 安装自身限制/handler 后解除继承屏蔽。使用 WNOWAIT 观察结束，保持 leader PID 后先 kill 同 PGID 再直接 reap。异常也走同一清理；无自动重试，UNKNOWN 只观察同 identity。owner 与 worker 是真实分离的进程，不能将 `owner.main()` 当普通函数留在外层打包进程里。

每证据文件≤4 MiB、每行≤64 KiB、每个 log≤1 MiB、完整科学证据≤8 MiB/256件；最终检查包括 manifest 和 terminal 自身。失败保留所有已写原件与 partial counters，不删除、不重选 candidate、不改原历史结果。原质量采用门和 production/订单权限不因该诊断改变。

## r2：成功门增量（v1 原字与科学未执行状态保留）

仅收紧 owner 成功资格：第一次 WNOWAIT 观察到终态时立即记录 monotonic 时间，要求实际观察距 spawn 严格小于 60 秒；该保守门不将 terminal 写入前 elapsed 充当真正退出界。超过时限仍走同 PGID 清理与 reap，保留失败，不重试。reap 后再次按实际打开的 stdout/stderr 文件描述符取 size，分别要求不超过 1 MiB，覆盖退出窗口最后追加日志。原六个科学模块、70 个输入和数值预算未改。

r2 使用新准备目录 wsp-representation48-fixed-head-bd719729-v2；科学 execution_id 不变，仍未派发。v1 的准备/metadata 若已发生单独保留，绝不声称它具有 r2 科学准入。

## r3：正规 ZIP 成员与运输指针修复

r2 的 Root 物化 job1a2d24b236a-5600-165d 在 CASE.mkdir 前以 regular bounded source members 拒绝，科学0；原包和失败保留。新包每项明确 create_system=3、external_attr=(S_IFREG|0600)<<16，仍通过原 stage 正规文件检查，绝不放宽该门。科学六源、owner、worker、58成员逻辑清单及70选定输入保持；只有 stager 的新 v3 namespace 与本附录改变源字节。

本地静态检查原 r2 的60项均缺类型位，新 r3 的60项均为 S_IFREG|0600；完整 CRC、成员名、长度、SHA、58 source绑定及6科学原字逐项通过。没有导入任务模块或执行stage。请求的 stdin_file_local 明确改为本次 v3 base64，而非沿用 v1路径。
