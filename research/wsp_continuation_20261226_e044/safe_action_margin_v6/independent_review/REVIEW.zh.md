# v6 原始 147 参数安全动作编辑：冻结科学源独立终审

## 结论与身份

**在本次静态审查、既有回执核对和已保存人工 PMF 的独立算术检查范围内，未发现阻断科学预注册的 P0 问题。** 这不是对尚未执行的拟合、Actor 验证、测试、资源完成度或模型质量提升的验收。

冻结协议为 `hepta-original147-safe-action-margin-protocol-v6`，11,495 B，SHA-256 `ea3981b2befb5bf46ccaa443816633bf0468cc3be8c42e09bf357df32fada875`。27 份科学源、工作副本与 `sources.zip` 的每个成员逐字相同；归档 SHA-256 为 `b5acb16cb72fe6f78430b964ec821406281b62fd088d8cec72e4374fd13bdde8`。完整逐项身份在 `FROZEN_SOURCE_AUDIT.json`。

本审查没有导入模型、读取 checkpoint 内容、生成世界、运行优化器、重新运行原资格、调用 Actor 或访问网络。之前的 `PHASE1_AUDIT.json` 对保留的 12 个人工 PMF 回执重算了精确点值、区间包含关系和宽度界；本次重新核对这些回执与冻结源的绑定，没有再次运行这些人工实验。作者另存的协议组件资格覆盖全局 eta、错误分片重选负控、旧占用消融和 10 行 bootstrap 对照；这里只读核验其源身份及测试逻辑。

本次独立清单检查器首次读取旧格式 pooled-enclosure 回执时，因误用 `sources` 字段而退出。该回执实际采用 `source_sha256` 与 `qualification_sha256`。已保留 `INITIAL_RECEIPT_SCHEMA_FAILURE.json`，修正的是本审查器的读取方式，科学源和原回执均未修改；随后清单检查通过。

## 数学合同成立的条件

原目标为 `E[R] − CVaR_0.95(−R)/4 − E[N]/100`，R 已包括任务费用，N 包含终止动作。固定 eta 的支持函数使用同一组世界、相同转移律、完整累积费用状态和固定终端收益。baseline Q 是执行一次候选首动作之后继续原策略的价值，不是后续动作可自由优化的 teacher。

在这些条件下，固定 eta 的策略差等于候选占用加权的 baseline advantage。占用必须来自候选，不能换成旧占用。每个候选可达状态的 advantage 非负可以保证该有限经验混合的支持值非降；严格根改进还需候选正占用处的严格优势。测试用近似 eta 时，还必须扣除一个整组 baseline eta-gap 上界。冻结源码满足这个方向，未把局部原分数排序或单个解析算子正确误称为 J 最优。

别名类绑定实际隐藏特征词、合法 mask 和固定终端分数词，并核验完整 baseline 分数与首 argmax 一致。取类内全部状态的安全动作交集时，原动作仍在交集中。只凭“隐藏表示一样”不能推出这一结论；这里的完整身份检查是必要条件。三项终端动作中只允许原解码器的实际合法 winner 参与，terminal 与表示层没有被新头替换。

安全包络是保守的仿射充分约束。保存权重后的 F64 取整、矩阵乘法和求和顺序可能破坏仿射规划的排序，因此实际动作门必须运行原序列化 Actor。源码没有把 `out_old + delta · feature` 当作真实 Actor。147 个可编辑 F64 参数词的预算按保存前后词的精确有理差计算；这与宣称所有网络运算具备跨实现的 F64 数学等价性不同。

统一 Fenchel 对偶下界对编译后有限系数的球约束 squared-hinge/ridge 问题有效。requested 与 actual saved difference 各自报告 primal、下界与 gap，避免用请求向量的最优证书替代真实保存向量。Direct 使用解析一阶、二阶量和线性代数，未做网络反向传播；它不是“完全不使用导数”的方法。这个凸问题的最优性也不等于实际策略或 NDU 的全局最优性。

## 信息流、选择与消融

冻结预算为新 TRAIN 32、selection 16、最多 1024 个新测试世界。四个 anchor、五个 family 组成 20 个原始臂；每个失败和缺失臂均保留原记录。主 Direct、Adam 和 APG 使用相同编译题、147 支持、半径及零初始化。两个 Direct 消融继承主 Direct 已选 witness，不在 selection 或 test 另选最有利 witness；不存在的继承臂保持 unavailable，不用零臂冒充成功执行。

TRAIN 的 2×16 片共用 compile 从完整 32 世界选出的一个 baseline eta。片内只计算支持差与保存完整 PMF；合并后才计算完整 pooled CVaR/J。selection 也是按完整 16 世界计算，其所有状态安全且精确 J 严格改善的候选才可入选，按固定 anchor 顺序处理同分。此时没有独立 nominal law 或完整 checkpoint 的输入。

`CANDIDATES_SEALED.json` 先封存，再加载完整原 gzip，重放相同编辑 recipe，核对全部 147 保存词及保护字段，并用真实 Actor 比较 stripped/full 的固定 fixture。随后一次生成新测试熵，固定派生 32 个块种子，无重抽。若五个完整选择结果和 staging 全部逐字等于 E6，可在生成熵前按预声明合同结束。这证明所选程序身份相同，不证明优化方法普遍等价，也不删除拟合和选择期的负结果。

若进入测试，则必须完成预声明的 32×32 同世界、同实际动作双 law 评价。独立 law 仍属于同一有限 E6 研究域，并非新的市场分布或彻底独立的模型结构。后续支持证书只读已保存图和动作，可重算 PMF/DP，却没有新增 Actor 前向或随机世界。

## 全局风险汇总与统计有效性

冻结实现对完整 1024 条条件 PMF 做一次经验混合，不能用每世界或每块 CVaR 的平均数替代。固定 128-bit dyadic 概率端点向外舍入，不重新归一；负收益均值反转概率端点。对所有候选 loss 原子分别计算 H 的上下界，`min H_lower` 与 `min H_upper` 包住全局 CVaR。选取最小上界对应的 eta 只是可计算支持阈值，不冒称精确最优 eta。baseline 的支持差修正使用一次全局 `beta × (CVaR_upper − CVaR_lower)` 上界。

配对 mean/calls 差直接逐世界向外包围，J 差结合共同的全局 CVaR 区间。全部条件 PMF 恰好相同可得经验差精确为零；这本身不证明总体等价。完整 checkpoint 相同则可独立得到确定性程序身份结论。源码区分这两种零差。

主要比较在预注册中固定为 independent law 的 selected Direct − selected Adam 的 J。9 个对比的 4000 次 whole-world paired bootstrap 使用同一计数矩阵；每次重新混合全部 PMF、处理 5% 尾部原子并重算 CVaR/J。选择模型在测试之前固定，所以条件于 fit/selection 的配对重采样信息流合理。区间是 F64 的 pointwise approximate percentile95；原子分布的非光滑 CVaR 和有限样本覆盖不支持升级成严格有限样本 J 置信保证。

另外的同时 Hoeffding 界只覆盖 2 law × 9 对比 × 2 指标（mean、calls）共 36 个坐标。配对变量范围宽度分别为 8 和 12；源码以正项 Taylor 部分和证明保守 log 上界，再用整数平方根向上取整半径，结合经验数值端点并作 family-error 0.05 的联合界。它不提供同时 CVaR/J 覆盖、不包含训练随机性，也不保证样本外或市场收益。

最终研究 staging 门使用两条 law 的候选可达安全性和向外包围的经验 pooled J 非劣；没有把 mean、CVaR、calls 每项都非退化混同为 J 优化定义。该门是有限研究采用条件，源码明确没有总体确认或生产采用声明。

## 回滚与执行边界

最终阶段绑定 aggregate、support、statistics、seal、materialization 和 runtime。任何有限研究门失败时，使用 before/current 双 hash 保护的 `restore` 恢复完整原 gzip；临时文件独占创建、fsync 后替换，最后核对原字节。不可变候选、原 PMF 和失败指标保留。回滚对象仅为研究 staging，不是生产部署。

静态阶段总数上界为 95：compile 1、fit 20、TRAIN 2、合并 1、selection 1、materialization 1、entropy 1、test 32、aggregate 1、support 32、合并 1、statistics 1、finalize 1。每阶段科学入口设置 CPU 45/46 秒、地址空间 1 GiB、单文件 4 MiB、内部 alarm 60 秒；输入最多 16 文件、总 8 MiB。科学入口还逐字核对协议/源码与输入包，独占创建阶段目录，除最终 staging 回滚外不改已有输入工件。

**执行 wrapper 的审查与科学预注册分开。** `stage_entry.py` 在最后 stdout 输出前取消内部 alarm，因此不能只凭该 alarm 宣称覆盖完整进程输出阻塞。实际执行须保持另行封存的 host 外层 wall timeout，并记录真实退出与资源回执；独立 host 审查会单独绑定源身份。即使输入、文件大小或算力预算在实际阶段不足，也必须按协议记录未完成，不能更换菜单、缩样本、重抽世界或把缺失结果填为零。

Git 预注册逐字回读、资源 readiness 和明确路由身份仍是执行前条件。科学源静审通过不表示 Colab/Kaggle 当前可用，也不把文件上传或 ROG fallback 称为云科学执行。最终报告需分开 solver-only 成本、完整 Actor/PMF 评价、证书与聚合统计成本；尚无数据支持端到端节约或质量优势结论。
