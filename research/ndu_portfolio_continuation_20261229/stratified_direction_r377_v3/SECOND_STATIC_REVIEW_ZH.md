# 一轮训练分层方向：第二次静态语义审阅与 V3 窄修订

## 状态与证据范围

本记录审阅完整 V2 源包 `4e1afca29320c09b285c8bf70b66922d5a04acef`（1,350,345 B；SHA256 `6bca3cbbb771c72a8a349066c1fd2d81faaf1372a14fbf27e87e8cf7fdc56889`），并由其逐字派生 V3。V2 保持 SOURCE_ONLY，因两个失败前缀摘要计数问题被 V3 替代。V3 的运行源码只改 `quality/stratified_runner.py::run_pair` 的 finally 汇总；source freeze、公共包和 owner 内嵌包随之重新封存。完整差异见 `PATCH_V2_TO_V3.diff`，新旧逐件 pin 见 `V2_SUPERSEDED_AND_DELTA.json`。

这是源码阅读、AST、完整字节/摘要回读和资源算术审阅；没有调用候选模块、QP、模型、迁移或 provider，没有执行失败注入，也没有改变普通 Git ref。AST 不证明科学语义正确或真实运行可完成。此前实际质量双臂的保存审计结果属于原实验；不能记入本轮实际工作。

## 1. 参数更新符号与数值对象

原 `repo/.../global_ndu_training_round_v1/training_models.py::terminal` 定义 image 的 terminal 为 `-.25-MSE`，speech 为 `-.25-.5*MSE`，speech MSE 使用有效长度 mask。`training_cotangents.py::build_cotangents` 与 `stratified_replay.py::replay` 组成冻结 terminal cotangent 的全局 surrogate backward，保存的 gU 是这条机器运算路径的参数梯度。分层 h 则来自正的 MSE：image 对 64 行平均，四个 speech 层各对 16 行平均；因此 h 的符号是损失梯度。

`stratified_direction.py::make_direction` 使用同一初值的原 gU 和正 denominator 形成实际 gF，并使用原分组的正 P。此处 denominator 为旧 H 的 `1.02+.005*tanh(U)`，正性没有借用新 barF 的定理。实际保存 gF 仍是机器数值 surrogate；此静态审阅不把它升级为无舍入真实网络梯度的证书。

精确 QP 使用保存 binary64 向量的有理 lift：最小化相对 PgF 的 P 逆度量距离，约束 `h_j d <= -tau G_jj`，其中 `tau=2^-20`。符号链为 `d=PgF-PH^T lambda`、`G_AA lambda=b_A+tau diag(G_A)`，所有约束残差非正、乘子非负及互补构成 KKT 条件。P 对称正定使 primal 唯一；乘子可以不唯一。纸面同伴审阅的独立活跃支持论证保存在 `PAPER_PEER_REVIEW.json`。

`stratified_exact.py` 的 binary64 解包对正常数采用 exponent field 减 1075，对 subnormal 采用 -1074；乘积 superaccumulator 的共同尺度是 `2^-2148`。这用于 exact-lift Gram、b 与实际 float d 点积检查，没有把四舍五入 Gram 伪称精确 Gram。预算停和未完成枚举不输出数学不可行；只有完整精确支持枚举无 KKT 才使用该结论。

`stratified_update.py::update` 实际写入 `original + eta*d`，eta 为正。因此实际后检 `h_j d<=0` 与 `gF d>0` 的更新方向符号一致。正 tau 的理想 QP 裕量和最终 float d 的非正后检分开保留；后者不能继承前者的严格裕量。最终候选仍须通过独立 nonlinear machine-leaf gate。投影方向被拒绝也不证明不存在任何其他改善方向。

## 2. 原件保存、失败前缀与 V3 修复

`stratified_runner.py::run_pair` 在首个模型前向前，保存每臂完整初值 STATE，并建立不可覆盖的 CURRENT.g000 与 GRADIENT_POINT.g000。两臂完整梯度阶段都结束以后才形成方向；任一方向不合格时双方停止，0 候选、0 更新，不把方向停止称为训练改善。

`stratified_update.py::update` 对每个候选执行以下顺序：写入 actual proposal；建立 Fence；`save_state` 完整保存实际参数/缓冲区；调用训练前向；计算 scalar value、证书和 gates；追加完整 trial decision；选中第一个 eligible 候选的实际参数副本；恢复初值。六个 eta 都完成评估后才提交，拒绝候选的 STATE 保留，不提前结束菜单。保存失败会阻止该候选前向；随后前向或 gate 失败时，已经保存的候选 STATE 保留。

提交复制已保存的实际候选值，检查全参数 identity，再由 `stratified_state.py::bind` 创建 CURRENT.g001；不从 eta 和 d 重新构造最终状态。旧实验缺失的早期梯度/状态没有补造。

V2 的两个可达摘要问题及 V3 的修复为：

| 可达路径 | V2 影响 | V3 汇总依据 |
|---|---|---|
| 第一臂已完成六个 trial，第二臂在保存、前向或 gate 阶段异常 | 总 candidates_completed 仍为初值 0，因为原写 12 发生在两次 update 都返回以后 | finally 对各臂已有 `update.trials` 取长度并相加，失败前缀可为 0 至 12 |
| update 已记录 accepted=True 和 current_binding，随后尾部不变量或返回前清理异常 | runner 尚未从正常返回路径更新 accepted_updates，可能误报 0 | finally 依据 accepted=True 且 current_binding 已记录汇总提交数 |

`candidates_completed` 的准确含义是已经形成并追加的完整 trial decision 数，包含 rejected trial；不声称一个失败候选的整个清理过程成功。若在 trial append 后事件写失败，该完成决策仍在记录内，报告总体仍失败。记录的 accepted/current_binding 是本计数的提交证据；仅有某个磁盘角色文件不足以推断一个失败返回已成功提交。

汇总在 meter 关闭及 ARM 文档保存前执行。`stratified_experiment.py::run` 取得修正后的 records/stopping，再计算 `recorded_strict_parameter_edits`。完整成功路径仍为 12 个候选；完整方向停止仍为 0；成功 owner 校验仅接受这两类完整前缀。部分失败不进入成功验证，没有扩大成功菜单或引入重试。进程被硬终止时 finally 可能不能执行，保留实际文件/计数前缀，不能据此声称完整。

## 3. 模型、scalar 和整数平方根工作范围

以下为源码上界与完整路径计数，尚不是本轮 actual。`stratified_contract.py::expected_work`、`stratified_replay.py::replay`、`stratified_experiment.py::run` 和原 Meter 的计数口径一致。

| 项目 | 完整双方各六候选 | 完整方向停止 |
|---|---:|---:|
| 全分布模型遍历 | 16 | 4 |
| batch8 prediction forward | 256 | 64 |
| global backward | 32 | 32 |
| image stratum backward | 16 | 16 |
| speech stratum backward | `2*C`，每臂 `8<=C<=32` | 同左 |
| 全模型 backward 上界 | 112 | 112 |
| implicit forward | 21 | 9 |
| implicit backward | 6 | 6 |
| 固定 scalar iteration | 1680 | 720 |
| density certificate isqrt | 19 | 7 |
| candidate gate isqrt | 24 | 0 |
| 总 integer isqrt | 43 | 7 |

C 是冻结训练分层与 speech batch8 的非空交数，须由实际 strata 记录，不能把上界当实际。完整模型路径 dense MAC 为 1,268,252,672，blocks 为 188,416，输出字节为 39,976,960；方向停止是各自四分之一。此前迁移接口仍单独记录 2 model F、2 model B 及 5 个 analytic autograd 检查；不混入主菜单 256/112。float sqrt/Torch sqrt 不叫 integer isqrt。保存算术审计不增加原科学工作数。

exact direction 的逻辑 pair 扫描上界 11,282,496，完整计算结构需要至多 7,188,768 次 pair：control post 1,547,520、Gram 2,895,600、b 1,198,128、constrained post 1,547,520。`rational_result_checks<=50,000` 和 `16,384` bit cap 是源码所定义的结果检查口径，不是所有底层整数/有理操作次数。某些表达式先求值再进行结果检查，这一边界在冻结方法中保留。

`stratified_risk.py` 对每个实际风险节点检查属于旧 signed F/旧 H 的限定 profile、terminal 支持盒、density w 的非负性以及 `q=p*w` 与归一。density 和概率不是同名对象。盒 `Y∈[-9/4,-1/4]` 与实际 lift(.1) 给出旧 F 的限定单调范围；没有将新 barF 的全域结论用于旧 H。本轮仍是 image64/speech64 各权重一半的任务混合，不是同一事件上的多模态联合 law。

## 4. 私有原件与 normal 96 MiB 字节合同

原参数源码给出每个完整 STATE 的 raw FP64 参数为 2,828,928 B，每个 active gU/gF/d 为 2,795,136 B，每个 image h 为 531,840 B，每个 speech h 为 2,263,296 B。它们未包含 Torch ZIP/JSON 元数据；不是实际序列化大小测量。writer 对每文件实际序列化实施 fail-closed cap，候选 STATE 超 cap 时不会进行该候选前向。

| 私有类别 | 件数 × 每件 cap（B） | 合计（B） |
|---|---:|---:|
| 初始与候选完整 STATE | 14 × 2,900,000 | 40,600,000 |
| 原 gU | 2 × 2,900,000 | 5,800,000 |
| 实际 gF | 2 × 2,900,000 | 5,800,000 |
| image h | 2 × 570,000 | 1,140,000 |
| 四个 speech h，每臂一套 | 8 × 2,300,000 | 18,400,000 |
| 实际 float d | 2 × 2,900,000 | 5,800,000 |
| 总计 | 30 件 | 77,540,000 |

本表都是十进制字节，不把 MB 写成 MiB。1 MB=1,000,000 B；1 MiB=1,048,576 B。

| 合同项 | B | MB | MiB（精确） |
|---|---:|---:|---:|
| 私有类别之和 | 77,540,000 | 77.54 | 73.947906494140625 |
| private cap | 78,000,000 | 78 | 74.3865966796875 |
| public cap，含最终 1,000,000 B 预留 | 5,500,000 | 5.5 | 5.245208740234375 |
| science physical cap | 83,500,000 | 83.5 | 79.631805419921875 |
| science + migration 4 MiB + source/control/archive 3 MiB | 90,840,032 | 90.840032 | 86.631805419921875 |
| 再加独立 nonzip 4 MiB 预留 | 95,034,336 | 95.034336 | 90.631805419921875 |
| normal artifact cap | 100,663,296 | 100.663296 | 96 |
| 完整预留后的余量 | 5,628,960 | 5.62896 | 5.368194580078125 |

23 个 archive slot 每个 4 MiB，总 slot cap 是 92 MiB=96,468,992 B；实际 archive payload 上界更紧。V3 的具体 source/control/archive conservative bound 由完整冻结字节重新计算，见 `STATIC_VALIDATION.json::resource_arithmetic`；必须仍低于已冻结 3 MiB。原 14 个输入声明总字节 3,248,049，不重新归档为科学产物。scope 仍为正常单进程/亲和性/RLIMIT 合同，不声称 aggregate cgroup quota 或宿主 quiescence。

## 5. validation/test 的数据流

原 `training_data.py::load` 为完整性加载并检查三份 split、14 个原件和规范化 tensor identity；完整性读取不等于模型前向。`model_data.py::construct` 只从冻结 checkpoint/config 构造模型并检查 counts；原 checkpoint 的 selected_step=100 保持原 pin，没有用本轮 heldout 选择。

新入口 `stratified_experiment.py::run` 的 baseline、keys、strata 只取 `loaded['datasets']['train']`。`stratified_runner.py::run_pair` 的唯一 dataset 也取 train，然后仅把这个 dataset 交给 first、replay 和 update。`migration_gate.py::run` 只取 train 的首八行。新 runner/experiment 不导入或调用 `training_evaluate.evaluate`；`unchanged(loaded)` 对三份 split 做 identity 检查而非 model forward。

四个 speech 层是训练 silence baseline 能量排序的四个固定等量组；排序/tie、tau 和菜单均未用已消费 validation/test 重新选择。本轮没有 validation/test 前向，不制造新 holdout。训练样本最低能量为既存训练范围内的正值；四分层能覆盖训练低能量端，但不能保证真正 silence 或未来分布质量。零输入必须零输出/输出能量不超过输入只能是有明确重建/去噪标签的可选任务先验，本轮接口关闭，不能作为全模态生成总规则。

## 6. 保留的诊断边界与未解决目标

1. `stratified_exact.py::Work.events` 保存已完成支持枚举行，但 `stratified_direction.py::make_direction` 只在 solve_qp 正常返回后把完整 solver 对象纳入方向详情。若中途预算停，保留 aggregate counters、错误、Gram/b 和实际向量，不能声称已归档全部已尝试 subset 细节。这不会把预算停误报为不可行；V3 未扩大获授权的两个计数修复范围。
2. `stratified_evidence.py::Evidence._append` 对 positive short write 先报错，再到累计写入计数的位置，因此 `physical_evidence_bytes_written` 不能在该失败情形下当作逐次物理写入的完备计数。文件本身保留，`inventory` 以实际文件大小核 private/public/science cap；这不放宽保留字节上限，也不使该运行成功。V3 未改 writer。
3. 跨臂 d 的 identity 比较是完整内容摘要，而不是参数最终行为的证明；有符号零等表示差异不应独自被解释为机制改善。完整 d、候选 STATE 和损失原件可供实际运行后的逐值检查。
4. 本轮一轮 paired 机制检验只考察约束方向是否改变候选及冻结训练 gates 是否起作用。它不证明泛化改善、同事件多模态 joint law、完整神经网络全局最优、动态控制架构的全部可解性，也不关闭所有训练 blocker。

以上边界不会被成功 AST 或新封包 pin 代替。下一步实际 normal Colab 由根代理在全文审阅 V3 后负责；本记录没有派发任何运行。
