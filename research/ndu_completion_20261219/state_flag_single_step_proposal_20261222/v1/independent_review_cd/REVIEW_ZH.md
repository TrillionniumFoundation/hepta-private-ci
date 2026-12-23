# Scalar-c C/D 独立静态审阅

## 结论和范围

全文静态审阅五件 C/D 源文件，结合此前已完成的 A/B 审阅、固定 path_law/positive_midpoint 源和输入绑定元数据，未发现确定的数学、数组索引、提案时序或恢复接线错误。该结论仅为源码审阅；本次没有导入候选、打开 NPZ、构造模型、编译概率、计算提案或执行数值资格，不能把计划计数写成实际通过。

C/D 首读及四 Python AST 的实际工具为 0c68e1/exit 0；固定引用全文读取 31bca6/exit 0；绑定 JSON 元数据读取 ae7154/exit 0。工具原回包、源快照、最后身份检查和本报告在同目录保留。原五件源及 A/B 不修改。

## 固定五件身份

| 文件 | 字节 / 行 | SHA256 |
|---|---:|---|
| cache_io.py | 4153 / 84 | 297fdc286e83631e1d954d8f6822356dea4605502e7a79dfd4d7a4e9f14a1f81 |
| law_validation.py | 6495 / 114 | 9db3365b19b1eee1b3845827f1270ba0372e3aa2b5ce7784d07acdf783ba22c9 |
| VALIDATION_API_ZH.md | 3811 / 31 | f4d6a66eb0d995d2cdf6f6cbb7aa42232935c369b3bfac34fe0ce718a42d7a21 |
| batch_validation.py | 5080 / 79 | 002f9dd58d093fa6ceded23580144727a2c7f29d6bd637479cdad89dc8a81963 |
| run_scalar.py | 9464 / 141 | 0a845a41bebf381dea96e345a257a96e9698c22fb361cfc470ccc587512f1e67 |

固定引用 path_law.py 为 fcdacfe69ad817e23e6aa3e1b7091089cf360dc48a3c9a1a8a3cfeed23fc26ce，positive_midpoint.py 为 5d63ea86794c2b275af42c926128bd20e25a400a7440605fa4aa17e62fa74ed8。INPUT_BINDINGS.private.json 为 c76da6e0969014e636ed2a1eea720a879da5a6e8a1abb926cb5e7594cf63ae17；仅检查元数据，不声称本轮核过其所指全部数组字节。

## 1. 提案先于真实 body

run_scalar.run 的第一循环完成三 seed 的 load_seed/propose，并独占创建、flush/fsync 各 PROPOSAL 和 PROPOSAL_INPUTS；三个循环全部返回后，才进入 torch.no_grad 下的 fit/body 循环。第三个提案未持久化成功时，不会启动前两个 seed 的 body。每个 seed 只选择一次 c，无 validation 后重选或以成功子集改写提案。

cache_io 每卷仅解码十二个声明的 c=0 字段，共 48 卷，不消费旧其他 c 的质量或分数。数组形状、dtype、finite、ID 和 quality 范围均检查；提案仍属于已曝光 512 个训练输入，不是独立验证集。合法 c=0、负增益或界未分离允许成为完整负结果。

## 2. 真实权重、baseline 和费用

绑定 JSON 的每个 seed 中 actor.npz、generator.npz、STEP600.npz 实际声明在同一目录，与 load_model 的父目录读取协议一致。缓存 identity_before/after 是 21 项 SHA 字符串字典，与 model_bridge.identity 的 schema 相符；source_checkpoint 保留完整 schema、seed、step、buffer 和 optimizer 元数据，不用一个版本号代替绑定。

fit 在加载后要求完整模型身份与旧首末身份同一，并比较 checkpoint 元数据；alpha/beta 使用 detach().clone() 快照。每批 baseline 实际 body、actor、quality、reward 与缓存逐形状、dtype、原始字节比较后，才复用该缓存的精确 P* law/CE。因此复用没有取消真实 baseline forward 或其成本。

同批 physical body 和叶回报只算一次，两端点共享；两个 actor 端点均调用原 action_probabilities，另有独立矩阵乘加 audit。两类 actor MAC 分列，未把额外核验称为免费。edited 后除 alpha/beta 外的全模型身份必须相同，具体两元素约束由已审 edit 中的其余 actor 原字节门保障。

reward 先按原 quality−5e−6×cost 的 F64 操作重放，再要求与旧缓存逐字相同。所有后续理想区间及 F64 分数使用该保存 reward 的精确值；不以另一次减法舍入重定义收益。

## 3. P*、q+ 与失败保存

evaluate_input 先形成并验证 actual P* 两端点，计算其区间/F64 分数，随后调用 save_pstar；后者写入并 fsync INPUT_AUDIT，返回后才会调用 q+ compiler。这一顺序针对每个 input 的两个端点；它不承诺先计算整批或全部剩余输入的 P*。

q+ 编译或核验失败向 batch/fit/run 传播并停止后续固定任务。已持久化 P* 保留；已完成 q+ 节点 counts 保留，未尝试节点为 −1，配套 cache_index 和 valid mask 区分完成程度；没有从有效交集重新配对。早于数组初始化的失败只可能产生更小的 PARTIAL 文件，协议已明确不保证完整 BATCH。

metrics 的轴为 arm × law × input × 4；P* 和 q+ 的 valid 分开设置。接受必须有全部 512 个 comparison_rows、全部 valid 和 finite；完整运行须三 seed 均完成。P* 或 q+ 局部成功不能被转换成整体通过，旧 q52 的缺失 mask、旧 GRID 和 c_accept 不回填。

## 4. 有理路径与严格接受

q_paths 在相同 320 叶布局上，以 Python 整数相乘并补至 Q^4 分母；逐叶对照 P* 正支持并检查总分子等于 Q^4。路径 alpha 取所有正路径的最小支配系数，TV 上界为 1−alpha/Q^4；非法续 actor 槽仍为零时，继承固定树的 25/Q 界。counts 的 int64 保存不承担路径大整数乘积。

每个输入的 CE 先独立计算，再做 512 配对均值。参考律→实际 edited P* 的误差取 (728/5)×TV；P*→q+ 两端点误差相加。于是参考 LB 减去实际 actor 偏差和两端点量化误差，给出同一保存 reward 下的 transferred_LB_q。这里不包含实际 exp/log 库误差，后者另作 F64 数值观察。

acceptance 同时要求唯一非零 c、正 LB、参考区间下界证实 LB、正转移界、P*/q+ 配对区间严格正，以及两种 F64 配对均值同为正。没有 epsilon 放宽；2e−13 仅用于独立叶布局浮点对照，不用于收益接受。reference_relation 的 contradiction/unresolved/proved 原样保存。

## 5. 恢复、异常与外层责任

每批 finally 尝试精确恢复完整原模型并保存恢复错误；seed finally 再次恢复和核身份。即便某次 gate 失败，也不以零增益伪装成功。PROPOSED_STANDARD_ACTOR 提前保存并明确 acceptance_pending/deployment=false，最终是否接受另列；它不是生产采用动作。

Journal append 错误会传播，没有上游吞掉后继续接受的路径；close 错误将 passed 置 false。最终 write_arrays/write_json 仍可能抛出，首错与恢复错也可能只部分落盘。外层必须保存真实非零退出、双流、已有 partial，且不能仅依据内部 acceptance 或先前 passed 字段判成功；这是已接受的 A/B 与 C/D I/O 边界，不要求扩大有限数学资格。

RUN_PLAN 的 900 秒和 1 GiB 是声明值，本五件未实现独立 OS 时限、来源/运行时全闭包或容量准入。完整 runner 必须在候选导入前核实际源、输入与 runtime，承担唯一有界执行、真实 wait/工具终态和最后封存。此处没有把协作式 Python finally 说成强制取消时一定完成。

## 6. 计划数量的逐项静态核对

| 项目 | 手推值及范围 |
|---|---|
| 缓存与模型输入解码 | 48 个缓存卷 × 12 字段 = 576；data 一次 + 三 seed × 三模型文件 = 10 |
| 提案 P* 节点 | 141 × 1536 = 216576 |
| actual 双端点 P* / q+ 逻辑节点 | (21 physical + 240 actor) × 1536 = 400896 |
| 精确 P* 叶 | 缓存 baseline 491520 + actual edited 491520 = 983040 |
| q+ 支持配对 | 320 × 2 端点 × 1536 = 983040 |
| 指标行 | 2 端点 × 2 律 × 1536 = 6144 |
| body | 48 批 / 1536 个输入，939835392 MAC |
| actor actual / audit | 各 106168320 MAC，合计 forward 1152172032 MAC |
| 区间调用上界 | 37×1536=56832 reward exp keys；其他 exp ≤6；CE ≤5×1536=7680 |
| T-prefix 项 | 100×1536=153600 |

上述是源码推导，不是实际观测。work.macs 只加 returned 调用，完整通过还要求所有 attempted Linear 都 returned，因此失败时不能用计划值补成本。

两项呈现注意：leaf_quality_values 在 load_seed 的缓存 quality 检查处累加，直接含义是检查过的缓存叶质量数量；真实重放恰有相同规模，但该计数不是 flat_rewards 内部算子插桩。qplus_compile_and_checks 包含 path_law 的 compile_only/fresh_node_checks 子计时，各 phase 不是互不重叠的墙钟分区，不能把所有 duration 简单相加。完整 loop/外层实际时间分别报告即可。

## 封存说明

SOURCE_IDENTITIES.json 保存五件首末字节身份、引用和 A/B 上下文身份；ACTUAL_* 文件保留实际只读/AST 回包。没有改五件原稿、旧数组、冻结 A/B 或原始实验。审阅产物用于根审和后续发布；仓库交付依既定工作区/ROG 路径，不再尝试已明确配额拒绝的 Library。
