# main 固定切点的集成差距独立审阅

## 结论

本轮固定审计 `TrillionniumFoundation/hepta-private-ci` 的 **`2b59076f64d65e5068fddbbae5590b07c517368f`**，tree **`0cae8d561bf82e9992aacc60437ac07bdaa19082`**。这是本轮最后取得并完整闭合的 main 切点，后续 main 的变化不在结论中。

主干已有真实的所有权、恢复、共享特征、有限 NDU 和模型研究实现。剩余问题是这些组件的状态、目标、数值和准入合同尚未在所审入口中接成 `473a` / `f4` 研究剖面的同一条训练—推理链；不能将它们统称为占位实现，也不能将各自的通过结果拼成全目标通过。最直接的现有实测阻断是新初态内容资格中的 **8 个语音终端方向检查为弱信号未解决，整体 `passed=false`**。WSP 固定缓存读出实验不是全模型或 NDU 更新，HIA 资格也必须按确切数值 profile 区分。

连续配置到全局值的误差桥已经有重要部分：`output_allocation_error_v1` 式 (5)–(7)、(12)–(13) 给局部求解/统计/系数误差及有限层完整策略损失。不能声称这个问题完全没有理论。尚未在本轮已读实现中闭合的是：将这些误差落实为带 Stop、reset、cash、有限燃料的统一节点账目，按各自的 NDU 算子传播，并与真实 actor 可见状态、全合法动作及固定部署策略读回绑定。专门判断见 `ALLOCATION_ERROR_BRIDGE_ZH.md`。

本轮没有导入或运行项目函数，没有模型、原生数值核、训练、H 作业或 Git ref 写入。实际记录中的计数、PASS/FAIL 是所读保存原件的状态；本报告新增的是只读身份、结构、源码和理论审阅。

## 1. 精确来源及全树覆盖

| 对象 | commit | tree |
|---|---|---|
| CP31 先前 main | `0994c51b266e705eb1a9a6b07e2168c19358c9ea` | `3ce97b5ca4370c66f7d10cf3aad6da71d26b9b47` |
| 本轮最初观察 | `62a978739b5d64685309c4c3f2dfed6d117d64a9` | `a1945ae4529a5e492ce3e409a29df73fb4d3af3e` |
| 本轮最终固定切点 | `2b59076f64d65e5068fddbbae5590b07c517368f` | `0cae8d561bf82e9992aacc60437ac07bdaa19082` |

0994 的完整身份来自已发布 CP31 的 `main_delta/DELTA_AUDIT.json`，另独立取得其 commit/tree；没有补猜短 SHA。CP31 来源 commit 为 `a188d140acc06e2dc2d2f2773959b190b2dab82b`，目录为 `experiments/multimodal_output_portfolio/continuation_actual_29c216_v54/checkpoint31`。原 metadata ZIP 597,226 B / SHA256 `43cab483358e5318ccfbe1ee17cbd4d4ddce204f3dc676ecbe2ac6625ef8749e` 已完整解封核 CRC，并保留原封套。

| 全树指标 | 0994 | 2b590 |
|---|---:|---:|
| 路径，含目录 | 32,264 | 33,698 |
| blob 路径 | 28,069 | 29,279 |
| tree 路径，不含根 | 4,195 | 4,419 |
| Git 声明的 blob 字节之和 | 532,041,341 | 591,527,027 |

最终 mode 为 100644：29,184 项，100755：94 项，120000：1 项；没有 gitlink。字节和按路径计，不是去重对象存储量，也不代表本轮下载了所有 591 MB 正文。完整路径及 mode/type/SHA/size 见 `CLOSING_FULL_PATHS.jsonl`；追加模块分组及阅读状态见 `PATH_TYPE_MODULE_INVENTORY.jsonl`。

递归返回逐项确认不截断。两个 research API transport 错误保留后，按固定子树拆分恢复，没有将错误返回当作空目录。当前全部 4,419 目录加根共 **4,420 个 Git tree 对象**按原 mode、名称、对象 SHA 重构，全部核同；先前快照也独立闭合。未变子树按相同 Git tree SHA 复用，这不等于再次下载其所有正文。

0994→最终切点共 **1,210 个新增 blob、4 个修改 blob、0 个删除 blob**；224 个新增目录、12 个变动目录。只有 `codex-rs`、`tools`、`research` 三个顶层对象改变。全部六个变动的产品 Rust 文件已全文读；四个修改 blob 的前件与精确差分均保留。

| 顶层 | 新增 / 修改 blob | 最终 blob 数 | 最终声明字节 |
|---|---:|---:|---:|
| `codex-rs` | 4 / 2 | 10,502 | 110,529,897 |
| `research` | 1,189 / 1 | 14,881 | 325,684,123 |
| `tools` | 17 / 1 | 1,518 | 80,876,216 |

`experiments` 保持 tree `cec5343fc5f6b7c793aacf3e5390a969c704d967`、696 个 blob。研究分支中的 CP33 等交付不能因此被当作已经进入当前 main 的产品接口。

## 2. 语义审阅覆盖的准确含义

`SEMANTIC_READSET.json` 逐版本保存路径、原字节、SHA256、Git blob SHA、读取范围和是否仍等于切点对象。本轮共 **172 个文件版本、4,107,999 B**：160 个全文语义/文档读取，6 个完整保存结果的结构读取，4 个完整前件与差分读取，2 个研究源清单的结构/所选 pin 核对。切点对应的所选路径为 143 个，其中 87 个属于本次变动；其余 1,127 个变动 blob 只具有路径、类型和 Git 身份清点，未冒称逐字语义审阅。

完整读集覆盖全部六个新/改产品 Rust 文件，已有 agentd/control-plane/Cell/encoder/weight-edit 主要接缝，新 initial-state、joint-feedback、theta-clock、WSP 的核心与资格入口，既有配置误差/包络/有限 NDU 理论，以及两个研究剖面的关键入口。55 个所读 Python 文件仅做 `ast.parse`，未执行；Rust 未编译、未运行测试。

大型结果 JSON 全字身份与结构检查不等于复算全部数值。HCSN 两份完整结果和 initial/WSP 三份原结果都保留；核到条目数、finite、source 身份和原状态，不重新调用 expm、求根、模型或优化器。其他文件内自述的已完成实验，保留为“仓内作者报告/已保存原件”，不提升为本轮新独立运行。

实现、接口与研究稿分栏：真实 trait/owner 接缝不是虚假的占位函数；本轮所读产品入口没有发现 `todo!` / `unimplemented!` 主路径。HIA HX/memory 文档自己标为待实现规格，其拟定函数名不能当作已接线。Python 的几个 `pass` 位于失败保全的兜底，不是模型实现占位。这个判断仅覆盖显式读集。

## 3. main 实际新增了什么

### 3.1 产品增量是有界 WAIT-tail 数值优化，未改成共享 W 训练器

六个产品变动均在 `codex-rs/hepta-bellman-operator`：新 `progress_tail_table_ndu.rs`、`progress_tail_table_numeric.rs`、`progress_tail_table_tests.rs`、probe，及 `lib.rs` / `loaded_tests.rs` 的接线。主入口 `solve_progress_tail_table_ndu_tsv_controlled_v1` 有真实解析、累计 WorkControl、数值域门和失败返回；保留原核 fallback。表格步长 1/64、四阶余项门和 setup 成本都有实现。

它对最优继续值区间和完整已选策略区间分别备份；没有把最优孩子上界当作选中策略值。原对象是有限进度图、确定性单孩子和 WAIT 尾，方差为零，风险 β 不展示分散效应。四输出的结构容量不等于四种真实内容已经在同一图中产生；保存结论中的视频 0 调用及容量/时域不可完成情况应继续保留。新 probe 的 DENY_ALL、固定 30 秒/工作单位及 I/O 上限是实际源码门，不是部署许可。

同时间的 `tools/hcsn/qualification_20261229/run_cpu.py` 修改加强子进程失败日志留存；`COMPUTE_STATUS_ZH.md` 从原八模块 queued 更新为已取得原 CI artifact 的成功终态。这是原任务回收，不是新 joint/theta 两实验的 CI 资格。参考原件均在读集。

### 3.2 初态编码→真实 HCSN→终端内容已经接线，但语音终端门未通过

新 `natural_inputs/initial_state_content_qualification_v1` 中，`BoundedInitialConditioner` 将输入经新小线性头映为两个实际初态，`InitialStateModalAdapter.forward` 接入原 HCSN 主体和原 decoder。两模式是 `initial_only` 与 `initial_and_stream`；它不是只对初态小头做孤立 Jacobian。

完整保存 `QUALIFICATION.json`（1,484,160 B；SHA256 `bbdfe9d56f70330d1ca3e42940f95f2aef4c32aad6a13325b6fc30723e1b4e0f`）明确：54 次模型前向、14 次 autograd、16 个局部方向检查、16 个终端方向检查、35 个接口负例，训练更新为 0。局部 16 个通过；语音的两个模式各 4 个终端检查未达到预定可解析信号地板，合计 8 个 `WEAK_SIGNAL_UNRESOLVED`，整体 `COMPLETED_WITH_FAILED_GATES` / `passed=false`。

这既不能抹去真实图连通的进展，也不能用局部检查替代终端学习信号。没有证据据此断言真实导数恰为零；固定舍入噪声/阈值下未完成终端资格才是准确结论。4 幅 Fashion 与 4 段 FSDD 是独立请求批次，没有同一四模态输入共同语义 law，质量单位不同；没有本轮参数训练或泛化结论。

### 3.3 HCSN 增加了真实联合反馈 CTMC 与非指数时钟参考

`tools/hcsn/joint_feedback_20261229_r2` 有两 endogenous ready 位、4 状态联合生成元、完整 tilted law、Jacobian 和独立 uniformization/Frechet 参考。记录报告 4,222 个通过关系，不能简写为旧独立边际拼接。`theta_clock_20261229_r2` 给非指数 clock 的一时刻均值/共同 clock pair，保存记录为 1,713 个关系。

这些是有限配置及保存参考资格。联合反馈状态位顺序和 theta pair 顺序需要显式坐标映射；一时刻 law 不能无依据当作任意 history 可重启状态。theta 原实际 runner 和后续 exclusive-output/finite 硬化 runner 的源 SHA 不同，后者尚未由前者结果自动资格化。有限 CTMC 的混合/收缩常数不消除状态数增长，也不自动给实际神经 rate 全域界。

### 3.4 WSP 有真实检查点的受限读出实验，但没有 NDU/全模型提升

`checkpoint_ablation.py` 和 `full_parent_ball_ablation.py` 对原检查点固定缓存特征做真实 F32 scorer 参数编辑；后者正确将历史编辑球平移回原 parent budget，保留保护约束和实际量化后的范数/漂移检查。两个原结果完整读取，分别为 92 和 24 个 arm。

两份结果都明确 `COMPLETED_RETROSPECTIVE_ONLY`、`full_model_forwards=0`、`activation_authority=false`、`NDU_or_return_improvement_proved=false`。数据为 32 个已用于历史 TRAIN/selection 的样本；所有 full-parent arm 准确率仍为 1/32，虽固定缓存面板的 CE/平方残差可改善，也不是新独立留出或当前生成质量收益。另一个 public cloud CPU 复现是公开模型/合成 maze/hanoi，不能当作这个私有检查点的新数据验证。

## 4. 已有产品接缝能复用到哪里

| 已全文读入口 | 可执行的现有能力 | 与 f4/473a 尚未闭合的边界 |
|---|---|---|
| `hepta-neuron/src/shared_encoder.rs`：`SharedEncoderOwnerV1::encode_for_cells`、`SharedEncoderDriver::encode` | 一次 driver 调用，共享不可变 Q24 特征，encoder/generation/input/cell 绑定 | driver 是抽象模型端口；没有据这些文件获得 f4 的两个输入、8 输出、400 F64 状态与真实完整 W 反向 |
| `multimodal_stem.rs`、`task_head_native.rs` | 有界 Q24 仿射 stem；F32/F64 固定 head 数值实现 | 量化舍入、宽度、初态/恢复状态与 foundation forward/VJP 不同，不能同 shape 替换 |
| `hepta-ndu/src/modality_portfolio*.rs`、`feedback_generation.rs` | 真实 MP1 framing、q/输出摘要、预算、refine 次数和 ACK 一致性 | 值/输出依赖由调用方提供；完成协议不是 decoder/NDU 世界模型的语义证明 |
| `hepta-agentd/src/research_joint_portfolio.rs` | 显式 opt-in research seam，选择、refinement/emission 回执匹配 | 不等于默认 agentd 集成，也不授予实际 owner 或生产采用权限 |
| `hepta-control-plane/src/planner_ndu.rs` | prepared plan、generation、objective 和 owner 绑定后评价 | 规划对象与 f4 的全合法 current-parent 图及两目标门还无所审直接映射 |
| `hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs`：`dispatch_prepared_cell` / `recover_cell_step` | 已准入 Q24 序列，pending 持久化、权限 grant、实际 dispatch、恢复收尾 | 不是 F64 多模态状态与输出缓存适配器；回执与恢复证明不能替代模型资格 |
| `hepta-infer-core/src/cell_worker.rs`、`hepta-inferd/src/lib.rs` | generation/scope 水位及精确请求/缓存绑定 | 新参数/profile/恢复状态必须进入缓存身份，不能只换模型文件而复用旧特征 |
| `hepta-neuron/src/weight_edit.rs`：`compile_affine_weight_edit_v1` | 固定特征、有界 QR、保护子空间和权重编辑候选 | 不是完整 768×512 共享 W、真实后续状态图的 joint J+U 训练 |
| `hepta-agentd/src/shared_terminal_bound_training.rs`：`fit_bound_from_source` | 签署来源和 replay 约束下的有限 terminal bound 拟合 | 不是共享 encoder/decoder 的端到端学习或独立任务质量准入 |

这些入口真实存在，应保留并通过显式适配复用。不能绕过 owner、generation、恢复与缓存门另造只在研究脚本内有效的成功路径；也不能因为运行时已有这些门，就提前宣称数值/控制语义已经一致。

## 5. f4 与 473a 到 main 的具体差距

本轮分别复制并按清单核对 f4 的 13 件、473a 的 11 件关键原件，包括两个 MF；完整原 source package 的 466/1002 件没有在本轮全部重新语义审阅。MF 分别为 `f4cb89f7522f49060332c1ef4b922f842409444d7af86f7917549a2a9476a3ca` 与 `473a905213f93e0a7ba8ba12ca5b03360eda74fab61cf4e6169e030954e16904`。

所选 24 个原件的 exact blob 在切点主树没有逐文件同字路径；这只说明精确对象成员关系，不证明所有 ZIP 内部都不存在等价代码。更有用的结论来自上述产品调用链：所审主干入口没有消费这些 profile 的 source/owner/target/current-parent/完整梯度合同。

1. **目标不同。** main moment-NDU 使用隐式 `logcosh` 根和条件方差；f4 ordinary paid J、f4 joint G+、473a 固定 μ 的 joint G+ 是分别命名的目标。它们的费用位置、值域、概率、导数和误差合同不得互换。main 的 H 逆不具现金平移等变，不能直接借用 G+ 的该性质。
2. **状态不同。** f4 保存真实 `q.State` 四数组、parent/raw/cache/ACK、持久输出、三种时钟、现金/entry 与 reset history；主干 Q24/MP1/Cell 入口只覆盖其各自较窄协议。缺少这些状态的 actor 会形成可见状态 alias，不能从初始 encoder 重构能力推断 Markov 充分性。
3. **联合 law 与初始任务 law 不同。** f4 两模态 T/A 共同四原子 law 和 fixed `κ=-1/2` 不能被主干两个独立任务批次替代。473a 外部 μ=(1/2,1/2) 固定，风险伴随 q 仍依赖子值；不能把“固定 μ”实现为冻结全部 q。f4 learned ν 的重权与实际 row 内容变化需分别解释。
4. **共享 W 梯度尚未接产品。** f4 `jw_projection_bridge` 合并普通 J 和 joint U 的真实 cotangent，经同一个共享 W 的一次 VJP；`jw_adjoint` 保留 current-parent/physics/law/carry 路径。两个固定步长来自同一 origin/bar，另核 6,144 输入词漂移与完整 hard-codec 端点。main 新内容梯度资格没有执行这个同源双目标更新，现有 weight edit 也不是该操作。
5. **梯度资格有条件。** f4 反向是在已选 hard 输出/policy/时钟等条件固定下的定义；primitive VJP 误差的严格资格不由局部有限差分自动取得。不能把实际 J/U 端点通过，写成 hard codec/IEEE argmax 的全局可微证明。
6. **采用门不同。** 两研究 profile 维持各自严格 ordinary J 与新 U 区间门，含 owner/source/tickets 和 targets release。主干需要独立候选发布、generation 切换、权限/缓存/回滚及任务质量门；源内 selected 标志不提供这些授权。本轮没有刷新研究实际任务状态，因此不将它们一律记为“未跑”或“一律通过”。

## 6. HIA 的准确范围

保存的 installed manifest 精确绑定 catalog `e2f7a237…`、backend `b657c65d…`、helpers `7989f17f…`、integer/bool/buffer direct-x86 profile `18cdaa12…`。其独立 native refinement 对函数、路径、字节与 ABI 有明确限界；typed module guide 也明确，源码组件不等于普通 Agent 工具已选择该 backend。

这份保存 profile 没有 F32/F64、exp/log/平方根或矩阵/自动微分指令，**但不能扩写成整个主干没有浮点 HIA 研究**。切点原字 `tools/parameter_field/RESEARCH_PROGRESS_R17_ZH.md` 及 `LATEST_PFT_HIA_ADDENDUM_ZH.md` 另报告软件 F64 GEMM、显式 SSE2 标量/GEMM 的有限资格与局部成本结果，默认 backend/生产模型没有替换；本轮只全文读这些报告，未独立回收其所有跨仓原始日志。

`experiments/.../hia_budget_chain_20261229/README.md` 则有固定早期实际返回 carry 进入晚期预算的报告，100 逻辑案例、两 lane 共 200 原生返回；它不是共同四模态质量、完整浮点 NDU 或全模型反向闭合。HIA 集成下一步应以选定的 exact profile、实际 source/object/ELF、全域或有限资格范围、完整资源账本来定义，不能借整数选择器/预算核替代所有数值算子。

## 7. 最小可推进依赖图

机器可读节点、文件/函数和验收条件见 `INTEGRATION_GAPS.json`；拓扑见 `DEPENDENCY_DAG.md`。优先顺序如下。

- **G1 目标/状态合同**：明确选择 moment-NDU 或研究 G+ 的新版本，冻结 task μ、费用、合法动作、时钟/reset/cash/持久输出与完整当前状态。先解决“比较的是否同一问题”。
- **G2 真实过程/可见状态适配**：将固定模型的 initialize/current-parent/advance/terminal/readout 和失败扣费接主干端口；证明或量化 actor 压缩状态的遗漏。各模态一次解码或逐步推进语义保持真实。
- **G3 联合价值/误差账目**：用全部合法动作的最优上界与自己策略孩子的可行下界，接局部 allocation gap、系数、root、模型及 reset 误差；推至初始 NDU。不足的联合样本或统一界保持 UNIDENTIFIED。
- **G4 梯度与新 W**：在同一精确来源和资源门下闭合所有连续梯度路径及离散门范围；语音弱终端资格是当前明确待解项。两种初始任务 law 的结论分开。
- **G5 目标不可见的部署 actor**：只用已声明可见字段，完整 Bellman residual 和 alias 诊断；离线 targets 仅作评估，不能进入动作输入。
- **G6 数值/backend**：选定 Q24/F64/软件浮点或 SSE2 新 profile，保留原字运算/舍入范围并证明转换误差；按具体 HIA 模块验证，不能泛称 native。
- **G7 采用及持续运行**：将新 owner/profile/权重/缓存身份与主干 pending、grant、recovery、generation 切换和质量准入连起来。最终报告应包括同模型、同目标、同完整成本的对照，而不是只有源码数量和局部 PASS。

G1→G2→G3 是下一步主线；G4、G5 在 G3 的可审计值关系上分别推进；G6 可按固定数值合同并行；G7 汇合。共享参数不满足逐状态独立拼接时，有限 Bellman 最优是模型/策略类的上界而非共同 W 可实现的策略，需保持显式区别。

## 8. 交付与限制

本报告的引用均可通过 `SEMANTIC_READSET.json` 找到精确原件和 SHA；`READ_SYMBOL_LOCATORS.json` 只用于定位声明，不把文本搜索当执行证明。`READ_COVERAGE.json` 与 `CHANGED_BLOB_COVERAGE.json` 明确每个未读变动对象。完整 Git 原封套、CP31 证据、源码、保存结果与新审阅元数据在证据包中，无截断摘要替代正文。

未对全部 29,279 blob 做全文语义审计，未检查后续 head，未重新执行仓内任何测试/资格/模型/训练，未读取当前 HIA 服务。所有没有取得的实际资格保持未知；所有已观察失败、DENY_ALL、research-only 和弱信号状态保持原分类。
