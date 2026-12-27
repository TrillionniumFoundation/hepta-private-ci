# Worker 历史 TEST 的一次冻结评估

这个独立目录把已经训练和材料化的六个 worker 角色模型，放到同一个固定历史 TEST 分区上比较。它不修改原四个 phase 文件、前瞻 scorer、旧 NPZ 或模型权重，也不创建调度任务。正式 TEST 必须在全部模型身份锁定、根任务完成独立审查并发布冻结文件后，才由明确的 `prepare --acknowledge-test-read` 打开。

当前属于评估工具和协议交付。CPU 资格全部使用明确标识的合成数组、临时 NPZ 和小型合成 checkpoint。发布源码、合成资格通过，与真实 TEST 已评分是不同状态；没有六臂最后冻结、真实 prepare 收据及逐臂实际 report 时，不能宣称这一评估已经完成。

## 比较对象与数据合同

六臂固定为 `0p1b_transfer`、`0p1b_initial`、`0p5b_transfer`、`0p5b_initial`、`1b_transfer`、`1b_initial`。每一尺度的 transfer 与 initial 都保留相同的 worker 前端种子、16 维输入、完整宽度 latent、cold T=1 数值 profile 和独立 TRAIN 选出的角色头。initial 是匹配的初始主体控制。不能把六臂改写成六次完整基础模型预训练。

metadata 是原已冻结的 16 维 FP32 读出。constant 与 `exe_shrink20` 是原 `fit.py` 早已定义、原报告已经算过的 TRAIN 公式。新 helper 只重算这些公式的 TRAIN 充分统计并保存参数；不调用候选搜索、SVD 或 IRLS。完整原 TRAIN 指标字典必须逐字段相等，才保存两个新 NPZ。它们的 `selection_sha256` 表示原 metadata 训练来源，`baseline_kind` 才决定固定公式，不能据此称它们是 metadata 选择的优胜模型。最后冻结前没有完成参数材料化的可选基线，要明确写 unavailable。

旧数据 SHA256 固定为 `cefbf1043cd34b9a2b269b6039197a98eacfd98f6b381f5e55cbb56f91148405`；normalization plan 固定为 `f38776908f6915a60f5413c04f0819e8483766160bbcd6674907cc88593ac393`。总计 73,631 个归档行，合格 TRAIN 39,974、development 6,682、TEST 26,712。主评价必须完整保留全部 26,712 条原 `retrospective_test_indices`，且独立核对它与 `split_id=2`、两目标 mask 及 measurement mask 完全一致。

TEST 的既定 UTC 区间是 `[2026-12-21 00:00, 2026-12-27 00:00)`，即纽约 `[2026-12-20 19:00, 2026-12-26 19:00)`。每条合格记录必须满足开始、完成均在区间内，且 `duration_ms == end_unix_ms-start_unix_ms`。timeout、cancel、signal、未知结果及原 purge 行保留在分母说明中，不加入监督，更不能填成零耗时或成功。

这份源数据的公开 manifest 已经包含 TEST 总量和标签聚合；协议作者已经见过这些聚合。这里的约束是准备协议和源码时不读取 TEST 行数组、不开 TEST 选参，不声称任何人从未见过 TEST 的任何信息。

## 输入、单位与可解释范围

输入依次为八种 executable one-hot，四个请求资源值 `timeout_seconds`、`cpu_quota_percent`、`memory_max_bytes`、`nice`，及对应四个 presence 位。资源缺失维度的原值为 0、mask 为 false。nice 的 presence 表示归档有效请求值，不必是用户显式指定。资源请求上限不是已测 CPU/GPU/内存消耗。

耗时目标是 `log1p(supervisor_elapsed_ms/1000)`。原 decoder 保留 `max(log_location,0)`、`1000*expm1` 和 int64 毫秒范围拒绝；回变换得到对数位置，不是算术期望耗时。另一个输出是合格、正常、未删失、完整持久化进程退出下的非零退出概率，不是任务成功或效用。此处没有选择其他主机的反事实路由标签。

历史 metadata 的真实 first-seen 时间未完整保存，因此本实验是 retrospective historical replay，不能称为前瞻、在线或 prelaunch 验证；与另一目录下实际 60 分钟前瞻观察窗口独立。

## 固定指标与重复信息

每个预声明 cohort 都输出七项指标：log MSE、log MAE、Brier、自然对数 binary log loss、请求组等权 log MSE、请求组等权 Brier、回变换位置的绝对误差（毫秒）。log loss 仅在计算时把概率夹到 `[1e-15,1-1e-15]`，不修改模型输出、标签或 Brier。

物理行指标每个执行权重为 1。组指标先对同 request group 的执行误差取均值，再对组均值等权平均。相同输入的执行不会从分母中删掉。报告同时给出 raw16 与 Q24 输入唯一数、重复呈现数及最大重复次数；请求唯一不等于输入独立。

固定 cohort 为完整 TEST，加 raw16/Q24 各自相对 TRAIN、TRAIN+development 的 seen/new 子集，以及八种 executable 类。新颖性引用只读取这些参考分区的合格输入，不读取参考标签；不按 TEST 误差选择子集。空 cohort 的指标为 unavailable/None。所有预声明子集均报告，没有只挑表现好的类别。

配对差值固定为每臂/固定基线减 metadata、每尺度 transfer 减 initial、500M/1B transfer 各减 100M transfer。差值不用于再次选择权重、λ、阈值、decoder 或发表“最佳尺度”结论。

## 最后冻结必须锁哪些证据

`make_bindings.py` 只在六臂 selection、head、feature receipt、fit report、qualified materialization 与实际 checkpoint 都存在后生成绑定文件；缺一项即失败。它只查任务目录内明确文件，不打开旧 TEST NPZ。每臂额外训练 helper 的 SHA 从已封存 selection/lineage 递归提取，必须解析到可用源码；原四个运行时源保持原 SHA，新增 TRAIN-only admissibility/PCG helper 另行绑定。

`evaluate.py freeze` 验证每个文件 SHA，使用 CPU mmap 只检查 checkpoint metadata 与小型实际 head，验证 artifact lineage 的 selection、patch、parent、plan、dataset、normalization、profile。它不构建模型前向、不调用 GPU，也不打开数据 NPZ。完整主体的文件 SHA 仍然计算，不只相信文件名。最后冻结包含这五份 Python 源码以及协议文件 SHA；合成资格会导入的材料化 helper 也在 source_hashes 中。

## 执行顺序

实际 Pocket Python 是 `/home/alex/.local/share/heptatrader/laya-runtime/venvs/20261021-rocm714-torch213-transformers5202/bin/python`。以下步骤由根任务在 GPU 交接和最终审查之后执行；本目录不会自行运行它们。

1. 运行 `materialize_predefined_baselines.py --phase-root ... --phase-source ... --output .../frozen_predefined_baselines_v1`，只执行既定 TRAIN 基线参数材料化。
2. 运行 `qualify.py --phase-source ... --output <新的资格文件> --require-torch`。它只使用合成数据；真实 checkpoint 数值规模不由这些小型资格证明。
3. 全部六臂就绪后，运行 `make_bindings.py --phase-root ... --phase-source ... --model-source ... --baseline-source .../materialize_predefined_baselines.py --require-predefined-baselines --output <bindings.json>`。
4. 运行 `evaluate.py freeze --bindings <bindings.json> --protocol PROTOCOL_V1.json --output <FINAL_FREEZE.json>`。根任务独立审查并发布该冻结文件及源码。
5. 取得根任务批准后，运行 `evaluate.py prepare --freeze <FINAL_FREEZE.json> --freeze-sha256 <精确SHA> --output <private_prepared_dir> --acknowledge-test-read`。这一步才打开 TEST 行数组，产生 private NPZ 和带 SHA 的 prepared 收据。
6. 每次一个臂：`evaluate.py score --freeze <...> --freeze-sha256 <...> --prepared <prepared.json> --prepared-sha256 <...> --output <private_eval_dir> --arm <固定名称> --device cuda --time-budget 150 --max-new-inputs 256`。CPU baseline 同一入口，不使用 GPU。每次最多请求 240 秒预算，实际按完整 16 个唯一输入的小块收尾；模型载入/身份核验时间另计，调用方应留出执行 timeout。暂停后以同参数继续，没有自动重启或定时任务。
7. 六臂和三种基线均有明确终态 report 后，运行 `evaluate.py finish`，带同一组 freeze/prepared SHA 和 output，生成整体 aggregate 报告。stdout 只返回路径、SHA、状态和覆盖量，不打印质量值。

## 缓存、失败与发布边界

worker 只缓存完全相同 Q24 的 cold 输入，并绑定模型、normalization、源码、数值 profile 和 prepared 身份。它不会跨模型复用 latent，也不会把 BF16 偶然相等的不同 Q24 合并。metadata 则保留未夹到 8 的 normalized 输入，按原 `fit.infer` 进行 FP32 CPU 读出。每个缓存块独立保存输入摘要、开始/结束索引与预测文件 SHA，恢复时重新核验。

普通资源/进程中断是 incomplete，可在相同冻结身份下续跑。非有限 latent/head/output 或超过原 int64-ms decoder 范围，则整个臂是 unevaluable；报告覆盖失败，不计算仅剩“好行”的成绩，不回头调参数或 decoder。所有指标必须等完整主 cohort 可评价才生成。

NPZ、逐行标识/输入/标签/预测只放受限的任务私有目录。Git 交付仅源码、协议、合成资格与聚合收据，不上传逐执行行。结果只支持本域条件耗时/退出预测比较，不自动证明全 RSI foundation 质量、校准、长期 retention 或跨角色 credit assignment。
