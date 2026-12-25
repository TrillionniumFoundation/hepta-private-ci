# 同一 939b 候选的独立验收准备

## 事件边界

首次固定目标量化稳健 LP 事件已经结束，科学终态 `accepted=false` 永久保留。它完成了唯一 LP、唯一候选和两套 exact 检查，但在原 Actor 源加载器入口被元数据格式拒绝；实际 Actor 与价值 DP 均为 0。独立验收不改写该事件，也不把追加成本计回原预算。

只允许读取原完整 gzip 候选 `939b31f355c84f9ec7ab25ab64572f0f62a2737e6295526b6e59968f9ef00aff`，162,027 B。它的 147 个 Q 存储词已经在原事件作 RN-even F32 舍入并精确提升到 F64；本事件不再次舍入、转换、生成参数或写新候选。Belief 49 字及其他模型字段仍须与原 R3 完整 artifact 一致。本事件执行的是原 F64 Actor，不是原生 F32 网络资格。

## 最小接口修复

`validation_full_gate.py` 是首次冻结 `full_value_gate.py` 的副本，只改 `original.load_context` 的一个参数：保留每个源文件 pin 的 `bytes` 和 `sha256`，不把 `locator` 元数据传给要求字典严格相等的原 `common.read`。原 12 个源文件字节及 SHA 不变。逐 AST 比较确认其余 Actor、结构门、路径门和价值门均不变。

新增 11 个微型人工回归覆盖实际投影表达式、实际原 I/O 的三字段拒绝／两字段接受／错误 SHA 拒绝，以及保存的组成员缺失、重复、越界、顺序和强制动作错误。它们只使用临时人工文件和三个人工状态，不读取真实模型、world、witness 或 values，不导入 NumPy/SciPy，不调用 Actor/DP。原 16 个数学人工检查回执继续按原源 SHA 保留，不重复运行。

## 从既存记录恢复门，禁止重编译

独立 worker 原样复用已审 `load_saved_inputs.py`，读取 33 个旧设计世界和已经曝光的 16 个 Fresh5 世界，以及 R3、576、326b、parent、reference 的原保存输出与 exact values。总计 20,592 状态，原两套固定 law 不变。

原 8,202 组的 `centers` 从已保存 `EXACT_COEFFICIENTS.json.gz` 读取；这里只使用组成员及 safe metadata。新 4,448 组、10,322 条比较从首次 LP 前写出的 `NEW_WITNESSES_BEFORE_LP`、`NEW_COMPARISONS_BEFORE_LP` 恢复。逐字 SHA 必须与原失败 RESULT 的 `new_compilation` 一致。恢复只检查完整成员分区、已存比较次序、legal/safe/witness 元数据、原 5 个强制 key，以及 7,140 个状态的已存 R3 score 字和 mask；不再求 max witness、不排序目标、不重新构造线性系数、量化误差界、tanh 包围或 exact 点积。

两份已完成 exact 回执绑定原同一候选：原 36,364 项和新增 10,322 项全部通过。这里做回执身份及通过状态检查，不声称重新执行 exact checker。原 `reference_objective_not_exceeded_exact=false` 仍保留；首次构造前明确移除的参考范数上限不会在这里换成新的隐性门。原 parent 半径、旧安全/信赖和已冻结强 576 价值门保持原合同。

## 唯一允许的科学执行

先对唯一候选创建一个原 Actor，执行全部 49 个世界共 20,592 次 `predict`。所有世界的原 Belief、logit、mass、bank 和 STOP/两个终端 q 字须与 R3 保存输出完全一致；先检查原 safe/selected/protected 和新整组 safe/固定 target/path 动作。结构门失败时禁止新增价值 DP。

结构门全部通过后，验证 98 套原 law 图；对 R3 和 576 的已存值执行 82,368 次 Bellman 等式代入，不重算 baseline DP。原旧选定路径及新 world1 的两 law 四边路径必须仍为正概率且动作保留。然后最多执行 98 次候选 exact DAG DP、41,184 次状态更新。

原全部接受门保持：49 世界、两 law、每个状态的候选值不得低于 R3 或 576；旧 33 世界还必须通过原 reference 价值门和旧选定 root/law 严格改善；新 world1 root 在两个 law 都须严格高于 R3 和 576。全部世界对 parent/reference/R3/326b/576 的正、零、负、最小差和 root 差完整报告；旧 v1 也按原入口报告。Fresh16 对 reference 的比较仍是原完整报告项，原 reference 硬门适用于旧 33 世界，未悄悄扩大或缩小原接受条件。

这些世界均已曝光，law 为原两个端点。结果不能称独立泛化、连续 θ law 保护、真实 Trader 未来窗口、全 Q147 理论最优或生产晋升。源、全部输入、额外候选/回执和原数值运行时必须在末尾再次完整绑定，缺闭合不能 accepted。

## 独立预算与记账

拟定 CPU soft/hard 为 149/150 s，wall 180 s；preflight 30 s、Actor+DP 120 s、closure 15 s 都共享全局时限，不可累加为额外权益。AS 2 GiB、周期 RSS 1 GiB、输出 128 MiB、日志 1 MiB，启动时输出文件系统至少剩余 512 MiB。线程环境、CPU0 affinity、Python/NumPy/SciPy/BLAS/FENV 身份沿用原已固定 profile，不重新选数值后端。

原 Actor+DP 阶段本来获 120 s；本独立事件保留该阶段上限，把不再执行的编译、LP、RN 和 exact 阶段全部删去，总预算从原 480 CPU/540 wall 收紧为 150 CPU/180 wall。完整耗时仍由原 owner 记录 child user+sys CPU、launch 到 reaped exit wall；worker 的末尾前采样不是完整进程成本。原 33.970952 s child CPU 和 34.765419991 s wall 的首次失败成本另外保留，不能隐藏或只汇报成功段。

新增科学上限：LP 0，比较编译 0，RN 0，新候选 0，新 exact checker 0，Actor 实例 1/预测 20,592，candidate DP 98/更新 41,184，baseline DP 0，occupancy/连续 law DP 0，RNG/新 world/优化/训练均 0。读取既存 baseline 的 41,184 次 first-maximum 核对、7,140 个成员恢复、42,840 个 saved score 字比较、10,322 条保存比较 metadata 核对和 232,824 条保存值差比较分别记账。

## 执行状态与保存

这是独立 prepared-only 协议。根审阅 release 必须绑定完整 draft SHA，且只能派生 `status` 与 `root_release_pin` 两字段。最终协议、源、输入引用、原完整失败私包及新人工回归先整体保存 Library 并核版本 xattrs，再允许原 owner 的唯一启动。独立持久 claim 在 workspace，小终态镜像也保留于此；大运行输出在协议预先指定的 home 目录。未知、失败、超时或验收拒绝均保留，不换 key 重放，也不换候选、目标、witness、阈值或预算。
