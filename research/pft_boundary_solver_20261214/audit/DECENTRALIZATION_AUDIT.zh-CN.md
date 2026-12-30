# Hepta 去中心化直接求解：源码、实验与剩余条件审计

审计日期：2026-12-14。本文记录本轮读取的固定 GitHub 版本、实际源码及原始结果。它覆盖相关实现路径与开发分支，不把树目录枚举称作对每个文件、历史分支和所有运行环境的逐行审计。

## 1. 可成立的目标与目前不能成立的结论

在共同固定特征上，Hepta 可以让各 Cell 收集未正则化的充分统计量，精确合并，再直接求解小型 ridge/proximal 读出。这条路径的数学基础、现有原生统计契约、本轮原生求解桥接与本轮有理数仿射坐标实验能够相接。它能消除被直接求解的那个二次块上的梯度迭代。

“一个输入与最终答案直接唯一确定整个大模型权重”“任意异构神经元的本地解能够直接合并”“端点误差为零等于泛化质量提升”“完成一次云作业等于去中心化训练效率已成立”，都不是这些证据支持的结论。R18 自身也将通用 BP 替换、新基础模型、未来用户收益、分布式原子采用、真实有用工作结算列为尚未建立。[R18 状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0bff999ce29f912943e852665ebe50201a6713cf/qualification/decentralized-cell-learning-r18-20261214/CURRENT_STATE.json)

目前应把最短可验证目标定义为：**固定表示和版本，拥有真实可验证的坐标关系，对互不重叠的观测做直接块求解，得到原生可消费候选，再按冻结的下游质量与完整成本比较。** 这不是整个大模型权重恢复的充分条件。

## 2. 固定版本与审计覆盖

| 仓库/分支 | 本轮固定提交 | 实际读取范围 |
|---|---|---|
| hepta-private-ci main | `c88fb902634ee664a1598649d815648bb00eccfe` | `head_learning_contract` 实现及测试、`head_contract_merge`、`task_head_native`、PFT candidate/shards；相关 Rust 树目录 |
| hepta-private-ci R17 开发分支 | `0bff999ce29f912943e852665ebe50201a6713cf` | R17–R19 状态/推导/系统复核；R18 Colab 两组原始 JSON；R19 经验成本 JSON |
| Trillionnium-Chain main | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` | Cell native work/执行源码、任务合约、边界与 readiness；相关子树目录 |
| Trillionnium-Chain PR1103 分支 | `eaa41d970db3858e153211c3082ecb6fc032641c` | `hepta_handoff`、clustered usefulness 与 retained panel 脚本、共识配置、Cell 审计文档 |
| HeptaTorch main | `e9444902df9878060ab389a70ee957c1b7f4a887` | 6,242 条完整树目录；当前审计、完整验收清单、原生来源 manifest 与 `owners.hepta` 代表性 HIA 源码 |
| HeptaKernel main | `84d9f2833b1a9f72898c668914f0ad47a4a13c52` | 5,551 条完整树目录；全目标缺口审计与机器可读闭合结果 |

目录条目包含树和文件，不能作为读取源码行数或已验证功能数。Chain 与 hepta 大型根树调用曾超出传输范围，后改为根目录和相关子树读取。默认头盘点见 [repository_snapshot.json](repository_snapshot.json)，39 份选读源码、状态与原始结果的固定链接和字节摘要见 [SELECTED_SOURCE_INDEX.json](SELECTED_SOURCE_INDEX.json)。索引中的 review_workspace_path 是审阅时的位置；交付使用不可变 source_url 回到原仓库，不复制其他仓库的整棵工作树。

PR1103 的 base 是 `fix/chain-usefulness-mixture-current-20261209-0910`，提交 `432b52fad4a1bfe62ea6240ee73312a57db88be6`，**不是 main**。PR1103 本身只新增/修改四份相关文档；其所述实现包含 base 分支的已有工作。R17 分支的最新树又包含 R18/R19，不能根据分支名推断它只做到 R17。[PR1103](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1103)；[R17 固定树](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0bff999ce29f912943e852665ebe50201a6713cf/qualification)

## 3. Hepta 已有的真实部件

### 3.1 原生统计合并契约已经存在

`HeadStatisticsV1` 已从真实行数据构造 Q24 特征/目标的 i128 Gram 与 RHS，附加 bias；限制 64 个原特征、16 个动作、65,536 行和单词值 ±8Q。它明确绑定 encoder、feature schema、normalization、target units、objective、prior、generation 和 action IDs。合并要求语义一致、拒绝重复 sample ID，只允许明确的动作顺序置换。这比“把两个同形状权重向量平均”严谨得多。[实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c88fb902634ee664a1598649d815648bb00eccfe/codex-rs/hepta-neuron/src/head_learning_contract.rs)；[测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c88fb902634ee664a1598649d815648bb00eccfe/codex-rs/hepta-neuron/src/head_learning_contract_tests.rs)

main 中 `head_contract_merge` 示例读取最多 16 MiB JSON、1–256 个分片并生成合并统计；它本身没有实现跨机传输、模型直接求解或生产安装。`task_head_native` 是小型有界 head/adapter 的原生推理边界，不是一个完整分布式优化系统。[合并示例](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c88fb902634ee664a1598649d815648bb00eccfe/codex-rs/hepta-neuron/examples/head_contract_merge.rs)；[任务 head](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c88fb902634ee664a1598649d815648bb00eccfe/codex-rs/hepta-neuron/src/task_head_native.rs)

PFT parameter shard 实现核验 2–16 个完整 owner 分片流及布局/摘要/谱系，单流限 64 MiB。这解决的是被声明参数字节的完整性与绑定；没有从模型端点推出这些字节，也没有因此建立张量语义、特征可识别性或训练有用性。[分片源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c88fb902634ee664a1598649d815648bb00eccfe/codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs)

### 3.2 R17 已经把一些候选接入原生消费

R17 系统复核记录了 16+11 动作分块、256 查询/6,912 logits，以及包含控制的 269 查询/538 head 调用，但这些走的是资格实验 consumer；原 route-policy 仍是既有同宽选择逻辑。该轮没有新增真实模型或用户样本，没有生产采用。不能把“原生消费者能执行”写作“所有实际路由已使用训练结果”。[系统复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0bff999ce29f912943e852665ebe50201a6713cf/qualification/decentralized-cell-learning-r17-20261214/SYSTEM_REVIEW.zh-CN.md)

原状态中 57 项历史义务只有 16 项在局部范围关闭，余 41 项保持原范围。这个计数属于当时冻结清单，本文不会把同一公式新增几个例子重算成原 41 项全部闭合。[R17 状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0bff999ce29f912943e852665ebe50201a6713cf/qualification/decentralized-cell-learning-r17-20261214/CURRENT_STATE.json)

## 4. R18 原始结果：正确性通过，完整成本加速没有成立

本节数值直接来自固定分支的 Colab 原始 JSON，未重新执行其历史实验。每组均 12 次运行：2 个宽度 × 2 个方法 × 3 次重复。下面使用各自预定的完整边界 CPU 指标与各方法 3 次的中位数；比值定义为基线/新方法，低于 1 表示新方法更慢。

| 实验 | 宽度 | 基线中位 CPU 秒 | 新方法中位 CPU 秒 | 基线/新方法 |
|---|---:|---:|---:|---:|
| dense → vector sparse | 8 | 22.914309575 | 24.137184944 | 0.949336 |
| dense → vector sparse | 256 | 19.138186508 | 20.003436043 | 0.956745 |
| direct → tiered gate | 8 | 21.521075785 | 22.167704559 | 0.970830 |
| direct → tiered gate | 256 | 17.893181043 | 18.649298438 | 0.959456 |

第一组指标是 `outer_run_and_diagnostic_cpu_ns`，第二组是 `boundary_cpu_ns`，不能把两组绝对时间当作同一协议的横向比较。第一组在两个宽度的全部配对完整 CPU 比值均小于 1；第二组有个别配对超过 1，但没有全部配对提高，且两种宽度的中位数都更慢。原结果保留了相同预测/状态/候选的数值检查，所以这是有价值的负结果：减少某个局部运算或添加快速门不自动减少完整消耗。[sparse 原始结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0bff999ce29f912943e852665ebe50201a6713cf/qualification/decentralized-cell-learning-r18-20261214/sparse/vector_v2/colab_v2/extracted/experiment/results.json)；[gate 原始结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0bff999ce29f912943e852665ebe50201a6713cf/qualification/decentralized-cell-learning-r18-20261214/gate_performance/results/colab/results.json)

R18 weightcode 扫描仍没有成功数值 replay：v3 是模型加载前 DNS 故障，v4 为输入远程 manifest 不匹配、需核对状态且没有观测到提交事件；不能把云提交请求算作已完成模型实验。R19 成本与并行推导补足条件分析，未新增训练样本。[R18 状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0bff999ce29f912943e852665ebe50201a6713cf/qualification/decentralized-cell-learning-r18-20261214/CURRENT_STATE.json)；[R19 成本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0bff999ce29f912943e852665ebe50201a6713cf/qualification/decentralized-cell-learning-r19-20261214/cost/README.zh-CN.md)；[R19 并行](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0bff999ce29f912943e852665ebe50201a6713cf/qualification/decentralized-cell-learning-r19-20261214/parallel/README.zh-CN.md)

## 5. Chain 提供了什么，还缺什么

`cell_native_v1/work.rs` 真正检查 native 矩阵工作，包括 base、router 和三组 delta 矩阵共五个 3×257 tile、64×64 工作对象的完整结果、padding 和带符号约束。它还独立重算活跃行的标量有符号乘积。因此当前路径提供的是完整执行结果的复核；不能由此推断验证比生成便宜，更不能推出工作难度、Sybil 成本或网络共识已成立。[工作源码](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-pon-node/src/cell_native_v1/work.rs)

该 Cell 本身使用最多 64 段、每段最多 4,096 B 的文本输入和 257 维哈希特征，执行含固定形状专家矩阵、离散路由及可选整数 masked/clipped momentum 更新。它是具体、有限的可重放 Cell；不是任意大模型 FBSDE 反演器。[Cell 规格](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/docs/development/specs/pon/USEFUL_CELL_NATIVE_V1.md)；[执行源码](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-pon-node/src/cell_native_v1/execution.rs)

开发分支的 `hepta_handoff.rs` 认真绑定 model、parent、generation、撤回注册表、eval plan、task scope、导出许可、payload 长度与时间，并要求从原 owner 独立取得 expected context 和授权签名者。这是明确边界上的交接检查，不拥有 trainer、registry、withdrawal、evaluator 或 FinalUse。[handoff 源码](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/eaa41d970db3858e153211c3082ecb6fc032641c/trillionnium/crates/trnm-research-protocol/src/hepta_handoff.rs)

`dev_clustered_usefulness.py` 包含区间化净收益、完整 cluster 顺序、SQLite 原子账本和可重启读取；V2 使用八个账户的加权总和，包括七个固定 dyadic bets 和一个仅由过去数据决定的 bet。它明确保留 sampling authority、complete cost authority、远端回滚、Sybil 独立性、permission、useful work、adoption、settlement 等外部条件为 false。当地数值账本与有价值的条件统计，不替代这些外部事实。[usefulness 源码](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/eaa41d970db3858e153211c3082ecb6fc032641c/scripts/dev_clustered_usefulness.py)

最新读取的共识配置仍是 `runtime_implemented=false`、`work_profile_qualified=false`、`active_consensus_implementation=null`、`production_candidate=false`、`public_testnet_ready=false`、`release_ready=false`。这必须压过概念图或仓库名称所造成的“已有生产去中心化链”的印象。[固定配置](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/eaa41d970db3858e153211c3082ecb6fc032641c/config/consensus-mainline.json)

由此得出的工程判断是：先把高频 Cell 求解与交换保持在执行层，把必要的版本和采用记录汇总到链边界；每一步训练更新都走共识，并没有本轮证据支持其成本合理。这里是从已读组件责任和成本推导的设计建议，并非已经完成的跨机系统测量。

## 6. HIA、HeptaTorch、HeptaKernel 对该目标的作用

HeptaTorch main 存在实际 `hia-asm.v1` 源码，例如 `owners.hepta` 的 generator owner 状态、buffer 操作、分配与释放；因此不能说它只有 README。另一方面，完整验收明确冻结 2,590 个 native schema、688 个 derivative declaration 和 17 个子系统义务，`whole_pytorch_rewrite_complete=false`、`status=HOLD`。当前 775 函数/15 units 的资格与完整 PyTorch 训练语义不是同一件事。[实际源码](https://github.com/TrillionniumFoundation/HeptaTorch/blob/e9444902df9878060ab389a70ee957c1b7f4a887/tools/current_runtime/source/units/owners.hepta)；[完整验收](https://github.com/TrillionniumFoundation/HeptaTorch/blob/e9444902df9878060ab389a70ee957c1b7f4a887/compatibility/full-acceptance.json)；[当前审计](https://github.com/TrillionniumFoundation/HeptaTorch/blob/e9444902df9878060ab389a70ee957c1b7f4a887/docs/current-audit.md)

HeptaKernel 对冻结 Linux 目标的闭合结果是 318 个 HIA 源文件、`mechanical_conditions_complete=false`、`independently_qualified=false`、`status=HOLD`；全目标缺口文档仍有 17 个门和 422 行 syscall 义务等待完整闭合。这些大目标没有闭合，不能当作本轮局部直接求解研究必须等待的前提。[闭合结果](https://github.com/TrillionniumFoundation/HeptaKernel/blob/84d9f2833b1a9f72898c668914f0ad47a4a13c52/validation/pinned-linux-shmem-reference-20261210/whole-target-closure.json)；[缺口审计](https://github.com/TrillionniumFoundation/HeptaKernel/blob/84d9f2833b1a9f72898c668914f0ad47a4a13c52/docs/full-hia-rewrite-gap-audit-20261214.md)

HIA 对直接求解路径最有价值的用途，是固定有界运算、输入/输出布局、版本绑定、溢出和拒绝语义，然后比较独立后端是否执行同一操作。它不提供额外观测，不消除参数不可识别性，也不自动创造训练加速。R17 的实际 HIA 记录中，64 MiB 尝试在报告前失败；256 MiB 路径执行 128 个不同输入、256 次 native 调用、512 次轨道比较，未发现差异，但独立 lowering 对 `int.mul.checked` 仍不支持，adopted 为 false。[R17 运行状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0bff999ce29f912943e852665ebe50201a6713cf/qualification/decentralized-cell-learning-r17-20261214/CURRENT_STATE.json)

## 7. 本轮实际补齐：有条件的异构 Cell 仿射运输

本轮实现、协议、结果和证明分别为 `affine_transport.py`、`qualify_affine_transport.py`、`AFFINE_PROTOCOL.md`、`affine_transport_results.json`、`AFFINE_THEORY.zh-CN.md`。冻结源码及协议 SHA 见 `AFFINE_SOURCE_MANIFEST.json`；云执行封包为 `affine_cloud_task.py`。

对具有真实关系 `x_k=L_k z` 的可逆仿射特征（已附加 bias），本地 Gram 和 RHS 的规范形式为

\[
 \bar G_k=L_k^{-1}G_kL_k^{-T},\qquad
 \bar T_k=L_k^{-1}T_k.
\]

在共同正则度量 P 与先验 W0 下，只在合并后加入一次先验，得到

\[
 W_*=(\sum_k\bar G_k+P)^{-1}(\sum_k\bar T_k+PW_0).
\]

如果先做本地求解，则本地正则必须协变为 `L_k P L_k^T`、先验变为 `L_k^-T W0`，且先验份额加起来恰好为 1；合并时还须带上本地曲率。证明和独立 Fraction 实验同时核对这两种路径，没有只比较两个共享同一求解器的结果。

实际本地运行使用 24 个不同目标、96 个分片配置、792 次统计合并顺序检查、1,584 次局部解/曲率合并顺序检查、1,440 次局部/规范预测检查，最大参数差精确为零。另有 13 个拒绝控制、4 个明确错误合并/信息丢失反例和 4 个近似对齐误差上界。全部分母来自冻结实验，不能把 96 个配置写成 96 个独立模型。运行 CPU 约 2.737 s 只是这段有理数参考程序的成本。

最关键的限制是：**未知非线性异构特征通常不满足可逆仿射关系。** 例如 x=±1 被本地 x² 都映为 1，两套本地统计完全相同，但规范 ridge 最优解的线性系数符号相反。该信息损失不能靠共识、更多重复执行或更换编程语言恢复。有限 anchor 拟合与哈希匹配也不自动证明全输入域的坐标关系。完整证明及反例可在 `AFFINE_THEORY.zh-CN.md` 复算。

研究 dataclass 可直接构造；本轮实验通过 `from_rows`/`local_solve` 使用它们，**没有把它们做成恶意远端消息的接收验证器**。源身份、坐标语义、样本真实性和授权依然必须由实际 owner 与协议提供。

## 8. 通信与“去中心化”的实际条件

代数可交换结合，使合并树和顺序不改变固定语义下的结果。因此没有数学上必须使用单一训练服务器的要求；可用树归约或其他全归约协议共享统计。但那只是可分布计算的代数条件。丢包、重复、陈旧版本、不同节点采用不同候选、训练数据重叠、节点掉线与重新加入，都需要协议处理。

对附加 bias 后 d 维、q 个动作，dense Gram/RHS 有 `d²+dq` 个 i128。当前上限 d=65、q=16 对应 84,240 B；对称压缩可降至 50,960 B。当前去重语义还保留 65,536 个 32 B ID，即至少 2,097,152 B 原始 ID，未算 BTreeSet、编码、签名、映射和网络包。因而现有实现的完整通信不能声称独立于样本量。

若使用事先分配且可独立核验的不重叠 shard/epoch，可以研究不携带所有 ID 的协议；但那改变了去重的依据，必须证明新的 owner 分配条件，而不是删除 ID 后沿用旧语义。上述字节只是当前结构的推导计数，本轮没有测 WAN 带宽、延迟、吞吐或物理节点故障。

公开正式文献中，Fed3R 已使用固定预训练特征的闭式 ridge、对客户端序列不敏感的合并和相关异构联邦实验；“闭式读出免反传”本身不是新发现。需要与其相同的特征和成本范围进行对照，再增加本项目的精确数值、版本、接纳与异构表示条件。[Fanì 等，ICML 2024](https://proceedings.mlr.press/v235/fani-24a.html)

迭代学习对照可以选 FedAvg；真实点对点系统可对照 AD-PSGD 等已发表异步方法。比较必须纳入相同编码器前向、统计/优化、完整验证、实际传输、故障重试与可采用结果，而不是仅比较一个局部 kernel。[McMahan 等，AISTATS 2017](https://proceedings.mlr.press/v54/mcmahan17a.html)；[Lian 等，ICML 2018](https://proceedings.mlr.press/v80/lian18a.html)

## 9. 本轮可以关闭与仍需完成的事项

| 问题 | 本轮结果 | 关闭范围/仍需证据 |
|---|---|---|
| 可逆仿射异构坐标下，统计与曲率如何正确合并 | 推导、独立 oracle 和精确反例齐备 | 关闭该明确二次问题的参考代数路径；不覆盖任意 encoder |
| 全局先验重复计入与非协变正则 | 提供精确正确公式及错误结果 | 总和/均值损失必须分别绑定；不得混用 λ |
| 原生统计如何变成 Q24 参数候选 | root 本轮增加 native ridge bridge；本代理独立审阅 | 已取得 e549 全 crate 317 项和 e0ae 专项 8 项真实通过记录；见 [Rust 日志](../validation/rust/README.zh-CN.md) |
| 求解候选是否保证所有合法输入可推理 | 明确反例：x=1,y=8,λ=2 得 w=b=2；合法 x=8 输出 18 被拒绝；新增显式 owner 输入盒的全行精确检查 | 已在 39bc0180 实际通过 9 项原生测试；[代码与证明](../NATIVE_INPUT_BOX.zh-CN.md)；真实服务域覆盖与质量仍须 owner 提供 |
| 未知异构模型之间如何取得真实共同坐标 | 尚未解决；给出非线性信息丢失反例 | 选择已知构造的 map，或单独建立可覆盖的对齐误差界 |
| 数值正确是否提高下游任务质量 | 未建立 | 冻结真实数据、可重复 held-out 消费和接受准则 |
| 完整训练成本是否优于强基线 | 未建立，R18 已有负结果 | 按完整边界测量；保留所有失败、拒绝和重试 |
| 跨物理节点一致采用与故障处理 | 当前选读实现未提供完整实验 | 固定拓扑、独立 owner、版本/重复/掉线实验及原始回执 |
| Chain 的共识、安全经济与有用工作结算 | readiness 明确保持 false | 不将执行正确性等同于工作难度、Sybil 成本或经济有用性 |
| 全 HIA/PyTorch/Linux 重写 | 完整目标仍 HOLD | 对本轮局部求解不是必要前置；选必要有界部件接入即可 |

`HEAD_RIDGE_REVIEW.zh-CN.md` 记录对原生求解器的逐式尺度推导、实际 prior/objective 绑定、整数残差上界、参数范围与原生输出范围的区别，以及 Q24 截断对分数误差的影响。它是源码数学审阅，不把没有执行的测试计作通过。

本轮这部分工作没有创建任何周期任务，没有用待收回云作业替代代码与证明。HeptaRuntime 的 Colab 执行现已完成并完整收回：仿射子任务退出码为 0，三份冻结源/协议与本地逐字节一致；科学结果全部相同，只有环境和计时不同，记录在 `AFFINE_CLOUD_REVIEW.json`。这关闭该固定参考程序的云重算，不扩大为真实模型或物理去中心化训练的结论。
