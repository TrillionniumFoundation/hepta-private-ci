# 新 64 世界：原六臂一次确认

此事件是既定六臂的独立新 schedule 确认。241 开发结果已曝光，六臂参数、阈值、校准 δ=.005、区间前向、终点规则和 joint-Q planner 均保持 c479f00a… 封套源码。不得据 241 的 0 负根或 CVaR 退化换臂、调阈值或改变接纳规则。

## 信息与顺序

1. 先固定完整源码、E6/R3 checkpoint、原 generator closure、4304 历史 JSONL/mirror，以及资源上限。prepare_fresh 只核字节/复制依赖，不生成世界、不推理。
2. fresh_generate 一次取得 131072 字节 tape 并独占创建/fsync；沿原 PCG64、六次 choice、每 domain 4096 slots，取首次历史未曝光的 32 IID+32 OOD。批内重复按原合同保留；不足即失败，不补熵、不缩小样本。
3. 所有 64 public 先保存，随后所有 64 full state/mask 和两 law 图保存，再封存 ALL_GRAPHS_BEFORE_ACTOR。此进程可加载 evaluator 真值，但绝不调用 Actor.predict/represent。OwnTableLaw 的 checkpoint 构造不算 Actor forward。
4. fresh_actor 是新进程，只读允许视图和 E6/R3 checkpoint，真值图不在打开白名单。每个 state 的两个完整 Actor 各一次，保存 forward50、动作和 E6 X85。完成全部推理后写候选/评价两个不同 manifest。
5. 原 construct.py 创建 point_A、robust_A、terminal_B、joint_C；全部候选输出封存后原 evaluate.py 才读取真值。joint_C 自建 learned 图与 evaluator learned 原字一致，并从保存 V 逐动作复核 Q、gap、所有最优动作和 first-legal。其最优性只覆盖 legacy reward-word 图。

新 wrapper 相对原 SHA0929b489… 仅更新 HISTORY_COUNT=4304、history 文件名、长度、SHA 和校验文字。`HISTORY_WRAPPER_ONLY.diff` 保存逐行差异；single-proposal AST、采样分支、choice 数、RNG、槽上限和停止条件不变。新 wrapper SHA 为 baa1448886666163e534eaf88c0a460ddd2740b47a0b5f9087fb48c168b30ffd。

## 固定价值、风险和价格门

六臂全部报告，无结果后挑选。每候选在两 law、每状态、legacy 与 posterior-canonical 两口径均不得低于 E6/R3；IID 和 OOD 的均值根收益相对 E6 都需严格正。完整二元 ±1 支付及累计 fee 的 CVaR95 在每 root、两 law 均不得比两基线更高。PMF mean 必须与 posterior-canonical 精确 DP 相同，和原 reward-word 的差另报。

即使该固定模型门通过，production NDU 仍为 false：未知 transition、跨 packet 分布和额外真实计算价没有被覆盖。报告每 root / 每 split 的 first-hit、调用/任务费用、正负零改进及额外每调用价格 break-even。

## 有界成本与保留

一 CPU、nice15、BLAS/OMP 等线程全1；整四阶段总 CPU900秒、wall1200秒、内存2GiB。所有 phase 目录输出合计512MiB，由 `fresh_budget_entry.py` 的纯 Writer 上限包装控制；它不修改候选算术。每 world5461状态，总349504，Actor上限699008，实际精确2×保存state数。准备64次 C maxDP；legacy和posterior-canonical policy DP 各768次；完整PMF768次，另明确记录全Q witness工作。PMF桶10000、分数位长16384。

超限或机械失败均保留完整已发生轨迹和已采 public；不重试科学阶段、不换 tape、不开新的随机样本。后续修复必须是另一个有版本的事件。根线程审查本封套后才运行；无需另向用户确认。
