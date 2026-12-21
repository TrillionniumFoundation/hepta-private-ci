# Circuit 三路径留出评估：recovery v2 / test v3 原生资格

固定 `NoChange / Direct / ReLU` 三路径留出执行器已通过本轮唯一的 **21 项定向 Neuron 测试：21/21，0 失败、0 跳过、retries=0**。每个实际 JUnit 名称与预先列出的集合逐项相等；末次 scoped fix/fmt 均未改变任何已测源码。这个切片提供实际冷 artifact 前向、完整输出指标、失败成本和内容绑定，方便后续评估 Cell 间的 Circuit 是否改善独立任务。

本版是原临时文件丢失后重新实现并重新审查的 recovery v2，包含 test v3 的鉴别性增强；旧实现的哈希或审查结论没有被当成本版资格。它以已发布的 `61361…` 为独立基线，尚不是后来 SourceSet durable / Agentd / Memory 组合的执行资格。

## 精确内容身份

| 对象 | 身份 |
| --- | --- |
| 父提交 | `61361a05ab7e5f57e301d2472ac258a83ff66c62` |
| 完整父树 | `56200b8084bbf7c3db77c147102a39553fc69ccb` |
| 实际测试与最终源码树 | `e435c690cc14169deb15b4b8956d033a0297625a` |
| 实际完整树条目数 | 11,786 |
| 输入变更范围 | 4 个 Rust 文件及 4 个冻结文档，共 8 个路径 |
| 原生最终 receipt | [final.json](final.json)，SHA-256 `1fb2d9a2b7a0e23c2ed5435af63c8104117384011216118e7dd3bdf797ed20ab` |
| JUnit | SHA-256 `73a8338d6200857b2d3855986e80c4be89283c6f19baa4f632e73129dd8dd0bd` |
| 完整原生归档 | [native-evidence.tar.xz](native-evidence.tar.xz)，470,036 bytes，SHA-256 `cf3f33093a717b930c0c4835fd578afb89ce0279d3cf4b40451bdb51a78c5829` |
| 独立源码审查 | [ROOT_INDEPENDENT_REVIEW.zh-CN.md](ROOT_INDEPENDENT_REVIEW.zh-CN.md)，展示副本 SHA-256 `b364f8aaf7cfc165a49ab7e947bccde65969653485792d0bfe7a0908b274d6bd` |

作者初稿以 `7b43…` 为基线。集成时逐项确认 9 个非 lib 依赖 blob 与 `61361…` 相同，仅将三个新模块和 lib 的 15 行 module/export 增量合入；没有用旧 lib 覆盖后续 owner API。实际编译的 lib SHA-256 为 `dc7f78a9464d12b44962d960bdd39f65d1ebc0535567ee86bd63e4df9ee10878`。细节见 [input-composition.json](input-composition.json) 与作者冻结的 [test v3 清单](../circuit_heldout_recovery_v2_20261204_5362/source-review-recovery-v2-test-v3-before-format.json)。

展示版独审仅按原 `git diff --check` 要求去掉末尾一个空行；未改变正文。原始独审的 SHA-256 `016335718ad7856e2e4c0871f153bdd4122ef71f9e936a961af08200886a0c42` 和完整原字节保留在归档 `post-input-review/ROOT_INDEPENDENT_REVIEW.zh-CN.md`，不是重新审查或重新运行。

原生工作区的 formatter baseline commit 是 `80f312f6a7861fb322c48a112d1450eaa3b7c8f0`，它的树精确等于 `56200…`。该内部格式化身份与真正父提交 `61361…` 分开记录。最后出版树加入了本说明、原始证据与审查附件，因而会不同于实际测试输入树 `e435…`；全部 4 个 Rust 源码仍须与上面的最终 receipt 完全一致。

## 实现覆盖

`evaluate_cell_edge_holdout` 接收原父、Direct 候选、ReLU 候选与固定 upstream 四份完整冷 artifact，以及留出行和训练/优化 retention 的完整声明排除集合。三个路径各创建独立的实际 `SharedEncoderOwnerV1`：NoChange 使用原 head，Direct 使用真实 direct edge，ReLU 使用真实 upstream head 与 ReLU 拼接后的候选 head。它不在这个评估调用里选择拓扑或修改候选。

输入先经过完整 preflight，然后才允许任何 factory 或 forward。范围包括原 codec 的 artifact 大小、1–256 留出行、1–512 声明排除项、输入与完整 action/value target 的维度和 Q24 范围、row ID 唯一、非零 scope/source/semantics、训练或优化保留集合与留出行的 row ID 或实际输入交集、候选恰好下一代，以及 uncertainty 参数冻结。

每条路径保留所有逐行观察槽。一条路径 setup 或某行失败不短路另两条路径；失败尝试仍记入成本。只有一条路径的全部行均成功且无 abstain，才给出它的完整 metrics。实际 abstain 的 logits、value、uncertainty 和动作摘要仍保留，没有删除困难行后再计算较好的分数。

三个路径各自产生的真实 base-feature 前缀摘要还会逐行比较。即使 driver 使用相同声明 encoder digest，只要实际返回的共同前缀漂移，整体比较仍拒绝为完整的公平对照。结果包含完整输入绑定；binding 覆盖固定顺序 artifact bytes、scope、semantics、排除项、行序、row/source/实际 input digest 以及全部有序 targets。真实 driver 收到的 request ID 由 binding、path 和行号派生，并保持长度上界。

## 唯一测试运行与边界

| 测试族 | 实际注册名称范围 | 项数 |
| --- | --- | ---: |
| 原始 edge kernel | `cell_edge::tests::…` 的四项直接测试 | 4 |
| 原始 edge selection | `cell_edge::tests::selection::…` | 6 |
| 原始 exact objective | `cell_edge_objective::tests::…` | 3 |
| 新三路径留出执行 | `cell_edge_heldout::tests::…` | 8 |

旧 selection 的六项测试实际嵌套于 `cell_edge::tests::selection`，不能只用一个空的 `cell_edge_selection::tests` 前缀声称测到了它。runner 在运行前固定完整 21 个名称，最后以 JUnit 的真实集合核对，零项、漏项或额外项都不能通过资格守卫。

实际命令：

```sh
just test -p codex-hepta-neuron --locked --offline --lib \
  -E 'test(cell_edge::) | test(cell_edge_objective::) | test(cell_edge_selection::) | test(cell_edge_heldout::)' \
  --test-threads 2 --retries 0
```

新增八项使用明确的 authored 数值数据与受控 backend，覆盖实际冷三路径、独立岭方程期望、完整 late-row preflight、失败调用及不完整 metrics、错 upstream 与 factory 拒绝、实际共同特征前缀漂移、真实 abstain、完整内容绑定和 driver 实际收到的 request IDs。test v3 在第七项里加入非零 value SSE 与非赢家 action 分量 SSE 的精确断言，防止只计算赢家或忽略 value 仍然通过。

### 数值控制中实际断言了什么

控制使用原 selector 与 FP64 ridge 在 `x=-1,0,1 → |x|` 上拟合 Direct/ReLU 冷候选，然后用三个独立 owner 对 `x=-2,2` 执行前向。所有路径的动作 argmax 都是 2/2 匹配，因此仅比较 argmax 无法显示这个控制的差异；完整 logits 的平方误差才有区分力。

| 路径 | 两行 action SSE，除以 Q48 比例 | base-owner 尝试 | 下游 head 尝试 | 下游 affine products 上界 | upstream head 尝试 |
| --- | ---: | ---: | ---: | ---: | ---: |
| NoChange | 8 | 2 | 2 | 8 | 0 |
| Direct | 4.5 | 2 | 2 | 8 | 0 |
| ReLU | 3.079584997005533 | 2 | 2 | 16 | 2 |

上表来自已通过测试中的完整 equality assertions，并在 [fixture-asserted-metrics.json](fixture-asserted-metrics.json) 保留精确 Q48 整数；没有追加训练作业或把该表当成独立大规模 benchmark。ReLU 的独立实数岭解为 `(x, ReLU(x), bias)=(-2,6,7)/17`，实际断言使用各系数的 Q24 舍入结果，不能把实数公式未舍入的值冒充整数 kernel 输出。此控制的 value targets 全零；另外的 test v3 分支专门使 value 与非赢家 action 误差非零。

这个控制说明新增非线性特征可以在一个固定问题上降低留出数值误差，同时增加实际计算。它没有证明在真实用户任务上的改善，也没有证明相同训练总预算下 ReLU 始终优于 Direct，更没有证明拓扑会随用户数量自动形成。

## 资源与原始作业

全部原生构建/测试阶段限定 1 CPU、4 GiB、TasksMax 128，单阶段上限 300 秒，无 GPU。只从前一阶段自己的 target 做一次普通文件复制，129,642,720 bytes，0.936 秒；复制在该旧 Cargo lock 非阻塞取得后执行，没有共享写入或硬链接。prepare 用时 2.949 秒。

| 阶段 | 原始 Runtime job | 观察到的结果 |
| --- | --- | --- |
| prepare / 初次 fmt | `1a243b34227-e37d-c824` | 成功；初次 fmt 0.377 秒，三个新模块仅格式变化 |
| scoped fix / ready fmt | `1a243b5b08e-e37d-c846` | 成功；24.110 秒 / 0.777 秒，源码零变化 |
| 唯一 21 项测试 | `1a243b6566b-e37d-c853` | 成功；完整命令 wall 28.047 秒，全部名字匹配 |
| 最后 scoped fix / fmt | `1a243b87768-e37d-c874` | 成功；17.068 秒 / 2.230 秒，源码零变化，无重测 |
| 原始证据归档 | `1a243c030d8-e37d-c8e1` | 成功；仅文件/哈希/压缩，没有 Rust 命令 |

测试命令的 child user CPU 为 21.641219 秒、system CPU 为 2.083169 秒。这包含构建及测试运行，不能当成在线训练单次延迟或端到端吞吐。初次/末次 Clippy 保留两个既有 raw 测试 warning，另有既存 `imbl` patch 未使用提示；没有把它们说成“零警告”。没有发生本版 Rust 编译或测试失败，没有必要再执行完整 Neuron 无关测试或 workspace 回归。

完整 receipt 与原始外部作业身份分别见 [qualification.json](qualification.json)、[runtime-receipts.json](runtime-receipts.json) 和 [test-summary.json](test-summary.json)。

## 归档及复核

归档含 45 个成员：原输入包、immutable runner、初次格式化与最终源码、四个冻结文档、原始 stdout/stderr、JUnit、各阶段 receipts、完整 11,786 项 Git mode/type/blob 清单和独立审查附件。完整树清单只在最终阶段收集一次。独审附件在冻结输入之后加入归档，明确不属于 8 路径原生输入。

本归档 470,036 bytes，小于原仓库 `scripts/check_blob_size.py` 的 `500 * 1024 = 512000` 上限，无需分片、allowlist 或修改门槛。传输期间一次 SSH 只读分块连接关闭，只补读缺失块；它不触发 Rust、测试或原归档重建。

执行以下命令可核对全部成员哈希、JUnit 名称和测试前后/最终源码一致性：

```sh
python3 verify_native_evidence.py
```

验证器不编译、不训练、不执行 Rust、不把归档任意解包到工作区。封存源码与发布 commit 的身份由 Git 树和内容哈希决定；分支发布及 GitHub workflow 状态另有发布 receipt，不把本地原生资格写成远端 CI 已通过。

## 仍需继续接通的实际目标

排除集合目前是调用者的完整声明；本执行器不能证明它包含所有历史训练/调参数据。source digest、scope 和 encoder 声明也不认证真实用户、teacher、原始轨迹或完整训练许可。宿主仍须提供真实 backend 的身份、取样权限、driver deadline 与并发预算。

这三路径结果只提供 `DENY_ALL` 的数值与成本事实。它不产生 SourceSet ModelUpdate 权限、签名、adoption、FinalUse、PoUW 信用或付款。进一步需要把真实授权的 A 训练候选与冻结 B 新任务接进这个执行器，冻结选择和排除记录，核对训练/搜索/通信的总成本，再接独立的采用与最终使用回读；不能将这八项控制测试代替该跨用户证据链。
