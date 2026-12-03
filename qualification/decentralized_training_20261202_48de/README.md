# 去中心化在线学习、Neural Circuit 与权重编辑：持续审计检查点

日期：2026-12-02（America/New_York）。本目录保存本轮新增代码修复、精确推导、短实验、独立复核及版本边界。前轮已有的 ridge、贡献去重、保留约束、正交生长和序贯检验不重计为本轮成果。

## 结论及其适用范围

经许可捕获其他 agent 的真实输入、动作和结果，用它们训练自己的 Cell，技术上可以建设。当前最明确的实现路径是：绑定同一次真实调用的因果状态；固定有语义的表示与动作接口；共享编码、分别更新受限 readout；在新任务上独立评价；按真实采用和唯一贡献结算。固定特征的局部二次目标可以用直接求解替代 BP。

还没有证据证明「用户越多、并发 Cell 越多，系统必然自发形成更强的独立 foundation model」。数据供给、计算容量、吞吐与任务能力是不同量。并发局部最优更新甚至可以让组合损失上升，本轮给出一个完全处于 Q24 格点和有界输出域内的两 Cell 精确反例。需要把表示成长、结构选择、联合采用和独立效用作为实际机制实现并验证。

本轮的积极进展是：公开真实小网络上的权重编辑已经从指定位置修复推进到已知环境中的自主选择改进位置；长期 Q24 更新的残差保持机制得到独立复核；Memory 恢复发布与清理锁取得 303 项原生包资格；HIA 的有符号 Q24 残差核取得 1,197 次实际机器码调用资格；Chain 数据流读回缺口与实际工具链冲突已有独立候选修复。它们各自解决明确问题，尚不构成完整跨用户学习系统的验收。

## 1. 审计的真实覆盖

[inventory/SOURCE_INVENTORY.json](inventory/SOURCE_INVENTORY.json) 绑定八棵完整 Git 树的路径、mode、对象 ID、压缩清单摘要和选定学习模块的逐 blob 比较。`inventory.py` 可以从相同本地对象重建清单，不会启动网络获取、模型或编译。

| 源码角色 | 固定提交 | 路径条目 | 对结论的影响 |
| --- | --- | ---: | --- |
| Hepta main | `be506ace0fd86c142c971cd8544798a3730196df` | 11,506 | 本轮默认分支基准 |
| Hepta 当前 Cell owner 候选 | `976a066054d7ced46319d8a3d60373b250a46859` | 11,506 | 与 main 不是同一棵树 |
| Hepta 共享 head/Circuit 候选 | `e82bf2fd860385d5ec6f52e61a7fc568a2372c8f` | 11,677 | 新 ridge statistics 位于此链 |
| Hepta provider-origin 候选 | `b238e12636a9f69542c7d9e00029652d6bf5bd6c` | 11,289 | 独立对象库；这里尚无完整新 Cell owner |
| Hepta Memory recovery 候选 | `f9badfbb39878ba16c9364b96363da2fe2774092` | 11,533 | 本轮迁移/恢复测试修复的父源码 |
| Hepta native Q24 候选 | `577634d402e8bed8c7e67c8d07b99b80752bb16f` | 11,638 | 保留前轮原生证据，不记作本轮新测试 |
| Chain main | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` | 41,834 | 本轮默认分支基准 |
| Chain 学习候选 #1058 | `98a5b3d09ce9c55619c05ae6e72670803c33e16e` | 42,550 | 本轮修复和实际 CI 失败的父源码 |

完整树清点不是每行语义审计完成。深入复核集中在来源、实际请求/工具执行、Cell 数值与长期状态、Circuit 数据流、Memory 权限恢复、采用与费用、HIA 学习接口以及这些路径的原生资格。清单中的 `semantic_review_complete=false` 保留这一边界。

在固定 main 树中，新的 provider-origin、ridge-statistics、native Q24 certificate 模块尚未出现。候选分支、历史测试源码、发布源码和 main 不能混用。provider-origin 对象库没有本轮 main 对象时，祖先关系保留 `null` 和原错误，没有把未知写成否定。

旧报告曾把目标观测概念写成 `CellObservation/WCP`；本轮按 Git 树核查后，实际接口是 `AgentdCellEvidenceHandleV1::query`、`CellWitnessedCheckpointV1` 和 `CellCircuitObservationV1`。后续设计以真实接口为准，不追逐不存在的类型名。

## 2. 本轮已经形成的工程结果

### Chain 原轨迹数据流校验

[PR #1059](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1059) 的发布提交 `972c6e42f88bd978cbec5ac5714c3d3212b2053d` 与本地通过控制的 tree `5099872c3bb008e6f6c9327415dfff4b0a12e5ae` 完全一致。

原验证会重新计算若干指标，但重写回答或中继关系后重新计算外层 hash，仍可能得到内部计数一致的伪造报告。修复按原生产者的两 slot `local_last_answer_v1` 合同核查：计分回答必须来自最后 Cell；最初输入必须等于首 Cell 请求；第二 Cell 的 relay 必须等于第一 Cell 的实际回答；断开图不允许带 relay；请求摘要、冻结任务及字节上限必须一致。

十个新增测试方法在未修改父源码上产生十九个预期失败；合法断开图正例通过。修复后 Circuit、intake、payment、loop identity 合计 65 项通过、0 跳过，用时 0.549 秒。五十个归档 JSON 保持字节不变，没有通过改旧证据让结果变绿，也没有执行归档脚本。完整证据位于该 PR 的 `evidence/circuit-dataflow-readback-20261202-48de/`。

该修复证明读取方现在执行了更完整的数据流一致性规则，不能证明原数据来自真实用户、任务是未见的，或被其他用户实际消费。

### Chain 实际工具链失败

[PR #1060](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1060) 保持原 Rust 1.95.0、测试、runner、权限、超时和验收条件，给该任务增加独立 `RUSTUP_HOME`，保留安装日志和组件清单，并用 `pipefail` 保持安装错误失败。

实际父任务在 native 执行前报告 partially installed toolchain，随后 `clippy-preview` 与 `bin/cargo-clippy` 冲突并回滚。本轮没有把错误归因于未观察到的删除者或其他作业。短控制验证了目录隔离、原目录不变、重复目录拒绝、错误码 17 传播以及失败后不执行版本探测；这些工具安装控制使用明确的 stub，并非真实安装成功。原 hosted native qualification 仍需原检查执行通过。

同一 PR 还保留四个现有经济边界控制：不能将任何原生资格 false 字段提权为 true；Selection 不自动成为奖励；正服务结果不自动成为模型增益；借记和贷记都必须绑定。四项 0.013 秒通过。`public_evaluation` 的可信评委签名意见、非零 evidence digest 和分数门槛，是声明的开发意见机制；它不重新执行候选，也不验证独立消费者 receipt。发布者预算先被借记，不能把这条路径误报为已复现第三方资金盗取。

### Chain 原四秒确认门槛：失败原因和独立数学缓存

从 #1059 的实际 CI 下载并固定失败 artifact 后，可确认原门槛仍为 **`CONFIRMATION_TARGET` 失败**。五个具名 Rust 执行通过，与单独的业务确认门槛失败同时成立。原四秒窗口内，16 个攻击客户端存在时七次诚实提交都成功，但独立 History 客户端只执行两次导入；第二次在原 deadline 结束，最终确认数为零。原窗口、攻击数和未完成结果均保留。

两次导入分别调用 1,099 次真实 Host 检查，检查本身占调用线程 CPU 的 79.92% 和 88.47%。这是实际成本定位，不是授权缓存这些检查。固定 cgroup 父级、membership、资源文件和 deadline 仍必须保持新鲜。接收端已有 448 次负缓存命中，不能把所有攻击开销误归因于完全没有缓存。

七个诚实 packet 的完整 A/B 相同、challenge 各异，独立整数重算确认它们的真乘积都相同。代数上，当前 W1 掩码校正得到 `(A+E)(B+F)-AF-E(B+F)=AB`，因此可重用的是精确输入对应的数学乘积。新候选让真实 Node 被一个私有、冷启动 session 独占借用，固定 source/tip/原 deadline；每次仍重跑当前 challenge 的完整 transcript、字段/task/target/C 检查和所有实际执行边界的原 Host/CPU 检查。它不缓存权限或原生采用结果。

对原七个 packet，一次 cold 加六次命中的回调数推导为 7,693→6,493，减少 15.5986%。**这不是测得的时延提升，也不是四秒 gate 通过。** 当前源码候选为 `b5081fddd65431bed14413bf86cd1d43acf6efa6`；本检查点仅保留源码复核和未执行的原生控制，后续资格必须使用真实格式化和编译后的源码身份。完整失败解读、无重复计数的 CPU 下界、候选快照及边界见 [chain_confirmation_review/SOURCE_PROOF_AND_CPU_BOUNDARY.md](chain_confirmation_review/SOURCE_PROOF_AND_CPU_BOUNDARY.md)。

### Memory 迁移、恢复和发布锁

[PR #7988](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7988) 发布提交为 `cb0a4ebdba4e31c3854a101e99f91999e3d365a7`。此前只在本地的 f9bad 源已经映射到公开源锚点 `2a6bbca9876835fe395aef4f51b480aebf2a023e`；整个 codex-rs subtree 完全相同，并保留公开父分支的旧资格材料。PR 的新 codex-rs tree 为 `22e85c95b2d504d3c3c519d709cdd4a215cec2e3`。它是待审候选，不是 main 部署。

前轮实际 native 包留下 295 passed、1 failed、7 skipped；失败是 V2 fixture 仍期待迁移 1..15，而实际已包含 16。本轮修正为精确 1..16，并额外核查 migration 16 的 description/success、真实 foreign-key 拒绝和空 effect 表，避免只改一个字符串就掩盖迁移合同。

恢复边界测试加强为：最终 authority 重验必须观察到已经物化的候选，同时旧 active pointer 仍然有效。这样把重验随意提前到入口的实现不能满足测试。父源码的九行补丁把重验移到异步验证/检查点/重新打开之后。

修复后的第一份成功包执行为 297/297 通过、7 项既有跳过。随后新增了真正的强恢复入口：由 Memory 根据已物化的候选、原 cut、lease 和私有 root 计算精确绑定，取得外部签名 grant，用已有 FinalUse owner 覆盖最终 verifier、实际 rename 和目录 fsync；缺失或拒绝不能退回旧入口。外层 root guard 还保留到错误 reconciliation 结束。

这组新功能已取得独立原生资格：`just test -p codex-hepta-memory --offline --test-threads 2` 执行 **303 项，303 通过，7 项既有跳过**。构建 40.35 秒、测试 140.351 秒；限定包 Clippy 与最终格式化均成功，完整 test/after-test/final source inventory 一致。六个新增控制分别覆盖旧入口竞态、强入口同 owner 撤销 fence、错误绑定/已撤销拒绝、nonce 重放、rename 后 fsync 错误保留，以及清理期间另一个线程实际争抢 OS 锁。未运行整仓测试或模型训练。

收据、历史失败及源码副本格式化问题均保留于 [memory_native/FINALIZATION_REVIEW.md](memory_native/FINALIZATION_REVIEW.md)。测试和最终实际源码的清单一致；被 formatter 改过的归档 `.rs` 副本不再充当测试身份，已按原 SHA 重建 `.rs.txt`。已发布源码中五个相关包共 201 个文件与真实测试清单逐一相同。没有改写失败收据或靠重跑旧测试修复证据。

强入口解决的是同一 FinalUse owner 下的本地发布次序。原兼容入口仍是 verifier-only；产品的真实签名 verifier、唯一受保护 authority 根、撤销 feed，以及 parent lease 撤销到 FinalUse grant/epoch 的映射仍需实际接入。不同 state 目录是不同 owner，独立外部 verifier 的变更不会被这个 guard 自动锁住。Agentd 薄入口已有源码及产品测试，但 **Memory 包结果不提供 Agentd 编译/原生资格**。详见 [GUARDED_RECOVERY_AUDIT.md](memory_review/GUARDED_RECOVERY_AUDIT.md)。

## 3. 长期在线更新：完整状态与公平对照

[neuron/EPOCH_Q24_FINDINGS.md](neuron/EPOCH_Q24_FINDINGS.md) 推导累计 Q24 目标的 residual。令 Q=2^24，固定 feature/target/initial prior；整数二次问题为 A、B，已发布参数为 W_raw。保存

\[
R=QB-AW_{raw},\qquad
(A+\Delta A)\Delta W_{raw}=R+Q\Delta B-\Delta A W_{raw}.
\]

发布时舍入最终绝对权重。因为 Rust ties-away 的舍入在跨零半格处不具有平移不变性，不能无条件改成「旧 raw 权重加上独立舍入的增量」。

64 轮、每轮 8 条、总 512 条的精确控制中，保留 residual 的累计更新与每轮从完整数据求解完全相同；丢掉 residual 的发布参数在 61 轮不同，最大差两格 raw Q24。这证明要保留的数值状态，不证明这些微差造成真实任务退化。四类非法追加均在修改状态前拒绝。它没有取消 native V1 的 256 行限制，也没有证明扩容后的 i128 中间量安全。

独立复核发现初版 benchmark 将 moments 复用只给直接方法，混入了统计复用收益。已经增加使用相同 Gram/RHS 的加速梯度强基线，保留全部初版记录。四个固定种子、每个 16×32 条、17 特征、4 输出、512 条独立 holdout 的结果是：

| 方法 | 最终训练目标 gap | holdout 平均 MSE | holdout 平均准确率 |
| --- | ---: | ---: | ---: |
| moments + 直接求解 | 3.61e-12–5.40e-12 | 0.08857537 | 88.47656% |
| moments + 加速梯度 | 3.50e-6–1.29e-5 | 0.08857502 | 88.47656% |
| 原始数据加速梯度 | 0.55398–0.81329 | 0.08849374 | 88.37891% |
| 原始数据 Adam | 0.90045–1.37665 | 0.08905353 | 88.37891% |

新基线每轮统计构建 11,424，加上 106×2,244 的主乘法代理，共 249,288，低于相同的 250,000 上限。谱界免费、加法/除法等未计入、方法消耗不相等、wall time 不相等，均明确记录。各迭代方法保留 FP64 master 参数；Q24 只是发布和评价，不是仅靠量化 checkpoint 冷恢复。

直接法对该小二次目标更精确，不能据初版差距声称去掉梯度带来普遍优势。四个种子的直接法与 moments 梯度准确率逐一相同；训练目标最优不等于未见任务最好。完整加强实验约 0.189 秒，未包括不存在的真实 encoder、通信、授权、fsync 和服务成本。

同轮修复了 Python reference 中的真实范围 bug：巨大有限浮点数先转 int64 可成为 INT64_MIN，之后 abs 再溢出，从而绕过范围检查。现在先检查舍入浮点数在 ±8Q 内再转换。独立 Python 整数参考、64 项 raw/moment gradient 精确等式和初版 256 个 epoch 的数值保持均通过；这不是 native Rust bug 的声明。

## 4. 最新权重编辑能做到哪一步

[policy/KNOWN_MDP_POLICY_EDIT.md](policy/KNOWN_MDP_POLICY_EDIT.md) 从公开 COOL-MC 固定提交读取真实 100 参数 checkpoint。PRISM 解析与独立网格构造的 68 行转移完全一致；有理数求出 least reachability，再逐状态逐动作检查 Bellman 上界。

原策略起点成功率为 68523329/83337029≈0.8222434831。人为只改变状态 8 的动作后，降为 4591063043/19927824857≈0.2303845541；根据损坏策略的 continuation value 改三项输出权重后，全部 17 状态的策略和值恢复。原公开 Storm 日志与有理数值有约 1.22e-5 差异，保留而不虚称 bitwise 复现。

初版修复位置由实验给定，而且 state 8 的 margin 从 10 变成 1；最终相对原网络有六项权重变化。独立复核已纠正这些范围。204 个 NumPy binary32 logits 与 Fraction 精确一致，整数乘积绝对和界 1440 小于 2^24；这支持该特例的数值桥，没有执行完整 PyTorch 或 Storm。

后续自主改进实验见 `neuron/mdp_auto/`：修复器只接收损坏网络和已知转移模型，按严格正 Bellman advantage 选择状态、动作和局部编辑。实际预冻结的 57 个 case×2 种排序中，全部达到全状态 Bellman 最优；每个候选采用前重新验证全部状态的长期成功率不降、局部 margin 保持及其他 logits 不变。该结论是已知有限模型中的策略改进；不能扩展为未知世界中的自主故障溯源、一般表示学习或 foundation model。

所读近期一手资料也不支持无条件替代：

- [WeightCode v2](https://arxiv.org/html/2611.25476v2) 的局部功能可编程结果值得借鉴，但附录 A.10.1 的新旧操作组合仅 5.95%，同规则 fine-tuning 为 100%。表示是否覆盖目标、功能能否组合、保留范围及程序构造成本要分别验证。其主协议排除 label-derived solver，本仓 ridge 不是同一个实验协议。
- [WEBench](https://arxiv.org/html/2611.37841v1) 把权重可直接决定的性质和依赖未知真实输入分布的任务区分开。已知 logits/margin 不会自动给出未知任务的准确率。
- [Bench the Weights](https://arxiv.org/html/2611.37936v1) 研究预训练网络中的结构故障修复；不能把修复已有结构当作从轨迹学会任意缺失能力。本轮没有执行它的完整 benchmark。
- [MOPD](https://arxiv.org/html/2606.30406v1) 的跨模型 teacher 控制显示，teacher 更强也可能因分布不匹配使学生退化。多模型融合仍要在学生实际到达的状态上判断监督与任务结果。

因此可实际采用的组合是：固定表示 head 直接求解、可读局部算子直接编辑、真实任务验证与保持；当任务需要新表示时，另行比较可学习 encoder、构造新算子、蒸馏和适当的梯度路径。不能把所有过程统一改名为 weight editing 后声称消除了训练。

## 5. 高效 Neural Circuit 的具体结构

同一输入和 feature ABI 的 head 应共享一次 encoder。若编码成本为 E，head 成本为 H_j，理想组内计算由 mE+ΣH_j 降到 E+ΣH_j，实际还要加批次管理、复制、缓存、失败和恢复成本。该算式只比较可共享计算，不能代替实测端到端速度。

网络间交换应是有界 Cell 消息或统计增量，包含类型、量纲、动作目录、来源、图/参数/encoder generation 和预算。把每个标量神经元作为远程调用，通常让通信与调度主导计算。局部组可以共用不可变内存；跨 owner 还需要实际授权、backpressure、重试身份和原操作读回。

拓扑成长至少要回答三件事：新连接带来什么原来不可表达的信息；在未用于选择的任务上是否有收益；收益是否抵得上完整成本。重复列、缩放、复制 Cell、改变正则化或增加 teacher 调用不能自动记为新能力。

[CIRCUIT_CONCURRENCY.md](CIRCUIT_CONCURRENCY.md) 给出新的并发采用条件和反例。冻结 encoder 的可分离 head 目标允许安全的数学并行；耦合回路需要完整读依赖版本、联合评估或依赖有序的采用。参数写集合不重叠仍可能互相破坏，因为一方的输入/验证读到了另一方的旧参数。

自组织因而应定义成可运行的受约束选择规则：候选生成、实际计算、独立收益、成本/保持、版本一致的采用、失效缓存清理和可读回结果。它不是按 Cell 数量自动授予能力。路由目前若是确定 first-argmax，没有记录采样概率和未选动作覆盖，就不能用同一日志声称无偏反事实路由收益。

## 6. HIA 的用途与当前缺口

本轮在 [Chain PR #949](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/949) 的固定 head `24f8a6bdfbdc21272dc1ca3cfeaa6e4d574bd01f` 上新增并实际执行了 signed Q24 residual 数值核，已发布 [PR #1061](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1061)，提交 `ddd93bd390caed42952809ef09cba975a0ba95b9`、tree `f107b8322f920d5a8187efeff1f6d45ed50bb795`。它使用 lock 中固定的 Hepta f33 direct emitter，真实生成并调用 Linux x86-64 机器码；未使用 C/Rust codegen 或 LLVM fallback，ld 只做链接。

HIA 可以表达 Cell 算子、输入输出 ABI、显式 buffer/scratch 生命周期、受限写集合、确定性数值和验证器。适合先移植已经有数值合同的 residual/范围/保持验证，再决定是否迁移候选求解器。

现有 `math/binary64.hepta` 公共域是非负有限 binary64 及 −0；`work/matrix.hepta` 是模 2^32−5 的有限域 W1 矩阵任务；现有 Cell held/source training 仍计算 gradient/backward/update。它们不等于 signed ridge solver。例如正定非负矩阵 [[2,1],[1,2]] 对右端 [0,1] 的解是 [−1/3,2/3]，仅凭非负算术公共域不足以直接承载这个求解。

新增核在 96 字节 QRR1 帧上验证四个系数的一个残差坐标，用两个 u64 承载有符号 i128。严格预检权重、Gram/RHS、ridge 和坐标范围，证明全部中间量与结果的幅度小于 2^96；完整重算与 claim 一致后才写输出。**971 个合法案例、218 个拒绝案例、8 个 ABI 控制，共 1,197 次实际调用通过**。完整 signed 输出与 Python 任意精度值相同，971 个绝对残差也与从原 Hepta Rust 文件逐字抽出的计算块在独立进程中相同。实际源码、ELF、输入/输出、失败历史、范围证明与重放方式都在该 PR 的 `hia/qualification/q24_residual_48de/`。

它采用原 Rust certificate 的 residual 符号，与前述累计式 R 相反；文档没有混用两者。最终生成/链接约 82.846 毫秒，1,189 次数值调用边界累计约 2.482 毫秒，各计时边界不同，不能据此宣称比 Rust 快或获得了训练加速。

因此，signed arithmetic 的这个有界验证组件已经实际实现；完整求解器、所有坐标与 gap 认证、真实统计 owner 接线仍未由它解决。语言不能补出真实 teacher 来源、未知任务答案、独立消费者或共享模型的新表示。数值成功不会自动成为 Node integration、共识或经济奖励。

## 7. 从模仿学习到 Proof of Useful Work

需要分别绑定五个事实：

1. 数据与 teacher 动作确实来自获准的同一次真实调用，且状态是在发送时冻结的。
2. 声明的更新确实执行，输入、算法、参数和实际成本可核验。
3. 候选在冻结后、未参与训练/结构选择的新任务上改善真实目标，并满足保持与成本要求。
4. 一个具有实际资格的消费者确实采用该结果，未知执行不被改成成功或零成本。
5. 同一事件/贡献不能因改 row ID、Cell、cohort、节点、副本或 retry 再次计奖。

残差为零只证明给定问题上的数值解；hash 只绑定字节；签名可证明某主体发表了意见；付费服务发生也不自动证明模型改善。本轮 Chain 读回仍将独立消费者、actual consumer use、improvement bonus、consensus qualification 等保持 false，chainwork 为 0。现有原 funded fee 是开发服务费用，不能更名为已经发放的学习奖励。

统计检验也必须有真实采样前提。已有 e-process/全局 α 目录推导允许在特定条件下序贯检验，但不能凭构造一份新 JSON 获得独立数据、真正不同用户或抗 Sybil 身份。仅有相同行为轨迹而没有未选动作/外部结果时，多个互相冲突的效用世界可以产生同样日志；系统无法从日志本身确定哪个 teacher 更优。

## 8. 尚未闭合且不能用合成测试替代的门槛

| 门槛 | 当前可确认的状态 | 真正的下一证据 |
| --- | --- | --- |
| Provider 与 Cell 的同 attempt 因果绑定 | 真实队列的一次性捕获、下层 journal capsule 和发送前接线已有候选源码；原生资格仍在推进 | 固定组合源码的 normal/Lite/WS、retry、原 item/执行回执控制及新 turn 的可信 rebind |
| 当前训练许可与撤销 | Memory 同 owner 发布/清理次序已有 303 项原生包资格；真实 issuer 与上游撤销映射尚未接通 | 生产 verifier/issuer、唯一 owner 根、parent lease 撤销映射和 feed freshness |
| 长期累计 learner | residual 与完整统计机制证明通过；原生严格 subset 撤回实现及资格推进中；全树调用检查发现 moments/learner 尚无非测试构造者 | 实际训练 row admission→durable statistics owner→更新尝试→artifact CAS 的完整调用链 |
| 有用的结构成长 | 已有数学候选与本轮并发反例/采用条件 | 实际新表示/连接在独立任务和成本基线上胜出 |
| 真实跨用户 A→B 改善 | 当前没有可替代的实际结果 | 两个有真实许可的来源与消费 owner、新任务、原模型/单 Cell/组合对照 |
| 学习奖励 | 服务付款与 false 资格字段保持 | 独立效用、真实采用、全局唯一贡献与资金规则联合验证 |
| 有攻击压力的独立确认 | 原四秒 gate 明确失败；真实 artifact 已分析，独立数学乘积缓存有源码候选 | 固定新源码的原生控制，以及保持原 deadline、攻击和 Host 边界的实际业务资格 |
| 独立 foundation model | 尚无 teacher-free 的独立生成能力证明 | 预先声明的新任务族、外部 teacher 不参与推理、规模/保持/完整成本曲线 |
| 部署状态 | Chain #1059/#1060/#1061 与 Hepta #7988 已发布；部分为 draft，均不能视为 main | 正确组合源码的 required checks 与实际合并/部署证据 |

本目录的短实验主要是毫秒至十余秒 CPU；原生包验证单独计工程成本。没有新建按小时续研任务，没有用 20/24 小时模型作业占满资源，也没有以运行时长、测试数量或文档数量宣称这些门槛已经全部闭合。
