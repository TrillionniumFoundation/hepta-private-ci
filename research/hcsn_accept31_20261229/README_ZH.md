# U31 Cell 角色与更新准入独立复核

**结论**　通过核验的是旧测试记录和有角色封印的通用更新入口。主线恢复了此入口在 InferenceOnly 下的派发前拒绝。它没有把对宿主、外部编辑器和未绑定定义的权限控制合并进来。旧 ordinary_host 证据没有进入这个入口，不能当作新内核已接入的证据。

## 复核边界

| 对象 | Git 提交 | 所用证据 |
| --- | --- | --- |
| U31 分析点 | `24bc6b3d7f50cb6fad647b50b2218c488c79b545` | hepta-neuron 库模块和 hepta-types 角色类型，3 个改动文件，原验证包 |
| 复核时 main | `bdad6a1549d2218e8dab44e06797f0e90e7a3317` | GitHub 比较前进 2 个提交、30 项，未改 codex-rs 或 rust_validation，详见 MAIN.json |
| 原试验基线 | `a8119162d689c9b5ee950ff85bad29226a501c78` | 逐字比对 8 个直接相关 Rust 文件，其中 3 件发生变化 |
| ordinary 宿主实现 | `a48d5ab93e3beb83e7830549ead99b6b3aec57c8` | 相对 `26686f182825bc04f05d9030b76ac55ed90c1e3a` 的 22 个变更文件 |
| N 至 S 试验 | `2ab999a899536ccd464daf4f16ab6e55ca5a6937` | ordinary_host_20261229 下 22 个入口、代码和验收文件 |

本次只读 Rust 源码和已存档的验证材料。没有执行 Rust、训练模型、改生产代码或启动宿主。STATIC.json 记录各文件 SHA-256。source.cjs 从 hepta-neuron/src/lib.rs 开始追踪可识别的模块声明，得到 115 个库内源文件，另读 hepta-types/src/cell_role.rs。它检查源码文本和结构，未展开宏、构建脚本，也未穷举工作区其他 crate 的调用。MAIN.json 是本次 GitHub 比较的路径快照，不能代表之后的 main。

## 日志核算

audit.py 逐个固定 6 个元数据文件的哈希，核对任务归属、退出状态、交付完整性、工具链记录、命令及源码。它按清单解压 16 条日志流，逐条查公开明文 SHA-256 和字节数。8 条 stdout 均为空。清单中 clone、baseline_regression、tests、fix 的 stderr 经脱敏后与原始哈希不同。复核没有未脱敏日志，无法独立验证原始字节。CHECK.json 保存流索引、阶段、核心测试和复核限制。

| 阶段 | 退出码 | 命令耗时秒 |
| --- | ---: | ---: |
| clone | 0 | 49.789 |
| fetch_base | 0 | 13.905 |
| sparse | 0 | 0.001 |
| checkout | 0 | 227.134 |
| baseline_regression | 100 | 9.382 |
| tests | 0 | 13.938 |
| fix | 0 | 11.301 |
| fmt | 0 | 0.184 |

1. 基线定向运行两个新增的 inference_only 测试，366 项按过滤器跳过。两项均在首个 NoUpdate 分支得到 Ok(NoUpdate)，期望 Err(InvalidInput)。摘要重复打印两行 FAIL，独立失败数为 2。断言提前终止，不能据此宣称已观察到旧版 Candidate 被接受。
2. 修复后运行 `just test -p codex-hepta-neuron --locked --retries 0`。内层摘要 8.032 秒，368 项全过，0 跳过，未见重试。PASS.json 保留逐条序号、标签、名称和日志报告秒数。独立核对 1 至 368 完整无重号、标签与名称组合唯一、8 个关键用例在内。7 个测试二进制是启动摘要口径，实际 PASS 行只有 6 项标签。没有给第七个凭空分配用例。
3. 测试后又执行 fix 和 fmt，未重跑测试。三份源文件在原记录的前后清单、本次读取内容和 GitHub 分析点的 SHA-256 相同。该结论不延伸至全工作区。
4. 内存中分别改变失败差异、PASS 标记、序号、跳过数、重试记录和关键测试名，解析器拒绝全部 6 例。修改的材料没有写入源目录。

| PASS 标签，扩展标签省略共同前缀 | 行数 |
| --- | ---: |
| codex-hepta-neuron | 349 |
| hcsn_shadow_readout | 7 |
| hcsn_pen_phase | 4 |
| hcsn_qvi_golden | 4 |
| plasticity_allocation_probe | 3 |
| hcsn_qvi_trained_predictions | 1 |
| 合计 | 368 |

## 绑定与持久化

从 CellFamilyV1、CellRoleV1 和 CellFamilyV1::admits 推出映射，再与 cell_role_journal_tests.rs 内 MAP 比较，检查组合唯一、角色和族的覆盖。audit.py 另用 Python 从三份待核文件重新解析一次。测试通过的 7 × 11 笛卡尔积逐对检查录入结果，共 17 对允许，60 对拒绝。

| 族 | 除 Communication 外的角色 |
| --- | --- |
| Perception | Representation |
| Memory | MemoryRead |
| Prediction | Predictor |
| Control | Value、Decision、Planner、Router |
| Action | ActionProposal |
| Verification | Evaluator |
| Learning | Plasticity |

Communication 可由上述任一族承担，绑定摘要同时写入具体族标签、原始定义摘要和类型定义摘要。10 个专属角色加 7 个通信绑定，共 17 个。角色测试还覆盖 12 项输入改变。提交回放测试对 17 个绑定检查各自的请求、观测、测量和冷重开记录，并拒绝替换证据字段。这些测试使用记录型模型，未训练出 17 个独立能力。

## InferenceOnly 覆盖范围

在所查源码中，唯一通用定义是 cell_update.rs 的 propose_cell_update，唯一直接调用学习器的表达式是第 119 行 learner.propose(request)。生产差异包括 cell_role.rs 将 RoleSeal.role 改成 crate 内可读，以及 cell_update.rs 导入模式并在第 93 行加入 InferenceOnly 条件。第 3 件变更是测试文件。

1. bind_role 检查原始定义、身份作用域、族与角色、参数包、代次、状态架构、目标、评价资料和证据所有者，禁止再次绑定。模式纳入 capability profile 的规范身份。CellRoleKernelV1 返回封印，semantic_digest 检查原始定义后使用绑定身份。owner 准入另核对作用域。
2. propose_cell_update 先核验定义、owner 快照、作用域、参数包、下一代和源前沿。若这些已无效，可以先返回相应错误。其余有效请求携带 InferenceOnly 封印时，在参数掩码检查及学习器派发前返回 InvalidInput，学习器不会接到请求。该判断位于共享泛型函数内，不按族或具体核分支。混合表先从 Sparse、Temporal V1 或 Temporal V2 构造，再绑定角色。
3. 对其他三种模式，这一条件本身不做区分。函数还检查数据、信用及掩码，拒绝空参数、超过 1024 个参数或重复项，检查有序的掩码摘要。学习器成功返回后再比较 owner 的作用域、定义、源前沿和写者世代，检查提案身份、候选代次、非空且无重复的掩码子集、资源限额和零授权。返回候选不产生采纳许可。校验依靠学习器报告的工作量和制品摘要，函数自身不会重算外部制品或撤销外部副作用。
4. 措施的边界是**角色已绑定且经过这一函数**。sealed::Kernel 对普通未绑定类型默认返回 None。公开的 CellUpdatePortV1::propose 没有接收角色定义的参数。通用入口无法约束独立调用该方法的代码或外部编辑器。静态搜索未在这 115 个模块内发现第二处 .propose( 调用。此检查不能证明所有实际宿主路径均经过同一策略。

### 测试事实与缺口

负例都是 Prediction/Predictor，分别为直接 Temporal V2 与包在 Mixed 里的 Temporal V2。每项先提交两次，分别在重开前后尝试 NoUpdate 和 Candidate，断言学习器请求为空且快照、日志与见证字节不变。按源码应有 2 × 2 × 2 次派发前拒绝，日志只报告两个测试通过，未逐事件跟踪。Mixed 的这个负例没有换成 Sparse 或 V1。

角色绑定的正向测试在直接 Temporal V2 上分别运行 OutcomeProposal、OnlineConstrained、BatchCandidate，每种都试 NoUpdate 和 Candidate，并核对重开后的持久化图像。重开后没有再次发起正向提案。共享辅助函数另覆盖 18 项请求改动、1 项定义变动、14 项候选改动和 8 个逐位授权输入。混合表还有跨分区的拒绝例。

GRID.json 列出 17 个绑定乘 4 个模式的 68 组可复用测试输入，逐组标明直接或混合、重开前或后的源码断言。四个位置均以 V2 为例，在已核的角色绑定提案测试中只有 7 个组与位置的组合具备两种正常回复尝试的断言。此表用于安排补测，未将源码推导视为事件统计，也未将其设为上线门槛。

## 与 ordinary_host 的对接

已比对旧宿主变更的 22 个 Rust 文件和所取 22 个实验文件。未命中 propose_cell_update、CellUpdatePortV1、CellUpdateRequestV1、CellUpdateOutcomeV1、bind_role、CellRoleKernelV1 六个直接引用。O 的 next.rs 检查 ObjectiveStartOutcome::Admitted，dual.py 经 edit_natively 改 heads.PRED.weight，edit.in 调用 prediction_child。R 的 switch.py 负责恢复和重新封存。此路径的授权、物理编辑与新 Cell 更新提案是两条不同接口。没有重编旧分支，不能断定它在当前 main 上能直接构建。

| 实验 | 保留的含义 |
| --- | --- |
| N | 1 个普通目标获准，0 次编辑，未使用外部用户反馈 |
| O | 6 次普通准入，使用测试签名身份，无自动采纳 |
| P | 宿主释放账本后才分配信用，未证明活动写者在线更新 |
| Q | 三档均退化，无改善 |
| R | 三档回滚对第三代均有利，三档仍由永久保留父代胜出 |
| S | 通过的档位为空 |

以上为旧收据字段复核，没有重跑评分。旧证据仍可作受控宿主、编辑与恢复的工程参考，无法证明 InferenceOnly 已管住外部编辑、生产准入或任务收益。

## 下一次 HCSN 内核验证建议

- 内核及检查点需在库内实现封闭标记和 CellKernelV1、CellCheckpointV1，给出运行时和前沿校验、step、摘要、序列号和编码上界。混合表如需支持新核，还需明确枚举、转换、检查点编码及冷重放。检查点要保留会改变后续行为的真实状态，不能只验证 Q24 投影。
- 先用 Prediction/Predictor 绑定经过宿主认证的配置。把角色、代次、父包、证据主体和编辑范围传到工作进程。角色缺失或 InferenceOnly 时，在模型编辑调用、制品写入或发布前拒绝。记录调用数、候选制品、父权重、日志、见证及重开状态，分别测试直接、混合和旧工作进程入口。
- 对已授权提案，只在隔离副本编辑，实核掩码、实际改变的参数、资源和制品摘要。独立验证数据归属、下一代及更新预算，在验证失败、源前沿过期或权限变更时保留父模型。采纳、回滚和跨任务评分分别保留证据。

## 离线复现

使用四份固定提交的只读检出。MAIN、BASE、PATCH、STUDY 对应表中 U31 分析点、原试验基线、ordinary 实现和 N 至 S 试验。启动目录为包含本包的仓库根，环境变量用绝对路径，避免符号链接。第一步可用支持 Object.hasOwn 的 Node，后三步仅用 Python 标准库。本次实际执行了共享的 JavaScript audit 函数和 Python 复核函数。

```sh
set -eu
T=tools/hcsn/accept31_20261229
D=research/hcsn_accept31_20261229
sha256sum -c "$D/SHA256SUMS"
node "$T/source.cjs" "$MAIN" "$BASE" "$PATCH" "$STUDY" | cmp - "$D/STATIC.json"
python3 -IBS "$T/audit.py" "$MAIN" "$D/STATIC.json" | cmp - "$D/CHECK.json"
python3 -IBS "$T/audit.py" "$MAIN" "$D/STATIC.json" --rows | cmp - "$D/PASS.json"
python3 -BS "$T/grid.py" "$MAIN" "$D/STATIC.json" | cmp - "$D/GRID.json"
```
