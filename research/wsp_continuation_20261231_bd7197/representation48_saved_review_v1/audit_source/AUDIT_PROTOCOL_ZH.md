# Representation48 保存件独立审查合同 v1

## 固定范围

本次审查仅使用 `wsp-bd719729-representation48-fixed-head-once-v1` 已完成执行的保存产物与原字来源。实际科学 H job 为 `1a2d25f0706-5600-16e5`；Root 已观察 succeeded / exit 0 / output_complete / output_durable，最终判定仍须绑定保存的权威终态和原外层日志。原科学不重跑。字节封包任务的失败单独保留，不改写科学结果。

审查程序采用 stdlib，只做哈希、CRC、JSON 严格解析、保存浮点值的解码/比较和有理数重计。不得导入任务源码、NumPy、SciPy、Torch、模型、评分器、滤波器；不调用 log、随机生成、求解器、forward、fit、参数编辑或 SDK/native。不新查询 H 进程。原字段与选定 Gaussian 帧最多按原字哈希验证，不数值解码。

输入 ZIP / 外部终态 / 源冻结 / 输入冻结 / runtime admission 的确切 descriptor 在执行前另以 INPUT_ADMISSION.json 冻结。本合同不预填未知哈希，不把 Root 口头观察替代原终态保存件。审查一次执行；若审查代码失败，保留失败账，任何修订须新版本，不能重跑科学。

## 独立核验

1. 对完整包每成员校验安全相对路径、唯一名称、大小、CRC、SHA；拒绝 symlink、重复成员、截断、超界、NaN/Infinity JSON 和重复 JSON key。逐一核原 scientific manifest 的每个 descriptor，不重序列化原件。
2. 对原 SOURCE_FREEZE 的全部源、INPUT_FREEZE 的全部输入、原 config/review/runtime descriptors 做来源闭包；没有原字者只能记 missing，不能凭哈希恢复或宣称已读取。runtime before/after 结果只证明所列文件观测，不能升级为整个操作系统闭包。
3. 64 条 PREDICTION_ROWS 的原字 descriptor 必须同时等于 PREDICTION_SEAL 与 RESULT 绑定。64 条 EVALUATION_ROWS 必须等于 RESULT descriptor。核 source 中封存/fsync/readback 后才创建评价 writer 的控制流，以及 seal.evaluation_started=false。保存文件身份加固定成功控制流支持“封存先于评价”；无独立可信时钟日志时不冒称独立物理时间戳证明。
4. 原 INPUTS 混合 observation 与 latent 值，原 worker 已解析4096个旧 latent。需要核64个终点 label、末观测、family/pair/mirror/seed来源时只读取已保存、冻结的两份 JSON，不调用生成器。额外读取值和比较次数独立计数。这不建立 OS 隔离，不消除历史暴露。
5. 每条预测必须包含固定6字段×5设计=30个原分数、3 canonical action，固定30 action 仅核已保存 score 的 strict-positive 判据。核 parent 五设计保存分数逐位相同的负对照。canonical 两个精确边际的 action 与分数阈值分别核；LAST_OBSERVATION 只与冻结末观测核。
6. 64评价行×33方法=2112 payoff，逐项核为已保存 action 与已保存终点标签相等的0/1值。全部64标签、2112 payoff须实际存在，不能仅由汇总反推。
7. 两 canonical 边际各64个 Brier 用保存的精确有理概率和标签重新计算 Fraction，逐行与保存 brier_exact 相等。128个 NLL 只核有限非负原保存 float.hex，并精确汇总这些保存浮点值；不重新调用 math.log，不宣称独立核对 libm 函数误差。
8. 每族32流 / 16独立seed-pair，合计64依赖流 / 32独立seed-pair。以唯一pair身份重计33方法正确数、经验均值/二阶矩/方差；43预定对照×2族=86项 repairs/regressions、16个pair差分子、mean_delta全部重计。镜像是依赖对，不把64流当64个独立样本。没有新置信区间、bootstrap、显著性或test选择。
9. 全部计账、worker实际退出、WNOWAIT与先清PGID后reap、日志上限、worker退出观测<60s、owner84/88s成功/硬限、8MiB/256件实际输出上限、实际post-fsync外部终态逐一核。内部 intended_exit 不代替真实 provider exit。
10. 原 RESULT 的 completed/quality_adoption=false/new_blind_holdout=false/financial_or_continuation_value_claim=false，旧 Gaussian 生成成本未计入本worker等范围保持。保留所有IID退化、mixed-sign对照、原parent不变和未达到的任务。

## 输出

- 私有逐行核验索引：只列保存对象身份和比对结果；原完整标签/分数/帧/私有路径只在私包。
- 公开独立审查：哈希、来源层级、全部33方法×2族聚合、86预定对照聚合、核验实际工作计数、限制与负面结果；不公开能力nonce/远端capability locator。
- 保留原完整科学包；审查源码和新结果另存，不覆盖任何原件；最终不可变Git对象与Library私包由本次交付记录其真实身份。

## 数学和任务边界

终点 payoff 为当前二元 Z 判对记1、判错记0，其他费用为0。经验方差是 m-m²；它不是实际交易收益、累计错误、停止/Reset收益、金融PnL或已经实现的Continuation Q/NDU控制。原结果未选β/Δ、未数值计算NDU。边际对当前Z Bayes任务充分，不预设full joint必须改善；固定有限head的诊断可不同，但不能外推为网络或环境的全域不可达。

审查是在结果已经发布后设计的保存证据核对，不是新的盲样本统计协议，也不从本次数值选新臂、prior、超参数或候选。

