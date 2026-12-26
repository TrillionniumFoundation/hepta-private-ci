# 5,905 个分支头的更新审计

主干固定为 [49b9125c](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/49b9125c1ada1a8ecf43be6065442b668c28d937)。研究分支取 [d5763eb5](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d5763eb55a72b73f3ecbad68961efac110f616e7)，Rust 集成对照取 [4d6f7a66](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4d6f7a6661532f604abacda247e9e96b08af8502)。分支表的 SHA-256 为 `1e80516df26d50aaccd8bf530109d414b89a2fed23985fbefc8e5e0ca5f569e9`。时间为美东 12 月 26 日零时后。本页记录固定版本，后续推送会再次改变分支表。

## 范围和边界

- 从[上轮快照](REFRESH.md)起新增两个头，移动十个头，无删除。两条新增分支在[增量清单](review_main.json)中以旧主干作为比较基点，不能把对比中的文件缺失理解为一次删除操作。旧主干到新主干增加 144 个文件并修改 2 个，均在 `research/wsp_continuation_20261225_3b67`。其中 32 份不同 Python 和 66 份不同 JSON 完成解析。
- 主干 19,611 条路径，按路径共 329,154,956 字节，逐个验证 18,800 个不同文件对象，共 324,195,907 字节。6,970 个 Rust 和 24 个 HIA 路径。主干这次没有改变 Agentd 启动入口。
- [遍历目录](tree_station.json)涉及 5,901 个提交、5,865 棵根树、95,729 个目录对象和 330,388 个不同叶对象标识。5,902 个头有 Rust，538 个头有 HIA。[原十个指定路径](coexist_station.json)交集仍为空，时间核与记忆归属共存于一个头，预测读出与学习归属共存于三个头。
- [按后缀及路径过滤](station_sources.json)后，[完整重读](station_read.json)134,976 个文本对象、1,986,289,565 字节。其中有 415 个 `.hepta` 对象、117 个 `.hia` 对象。和[此前的做法](TIP.md)相同，同一对象被排除路径引用时先排除，后按两棵固定树的公开普通 Rust 文件[补回](station_supplement.json) 114 个，共 2,040,940 字节。两项合计 135,090 个不同对象、1,988,330,505 字节。区分树条目枚举、字节读取、语义复核和实际执行。没有查看被撤回的证据原件，不把剩余二进制、子模块目标、历史提交、未纳入的敏感路径和工作区外服务计作文本审计。

## 同一版内有多少实现

[按树汇总](station_links.json)以 Rust 声明文本为准。下面七项是可定位的代码标志，不能与七类功能职责一一等同。重命名、替代实现、条件编译和仅在测试中启用都会影响解释。

| 实现标志 | 命中头数 | 主干 | Rust 集成对照 | 本研究树 |
|---|---:|---|---|---|
| CellRoleV1 | 1,099 | 有 | 有 | 有 |
| CellKernelV1 | 2 | 未检出 | 未检出 | 有 |
| CellMemCreditOwnerV1 | 5 | 未检出 | 未检出 | 有 |
| CellSplitPlanV1 | 1,183 | 有 | 有 | 有 |
| AgentdLearningOwnerV1 | 4 | 未检出 | 未检出 | 有 |
| LearningIterationCoordinatorV1 | 2,355 | 有 | 有 | 有 |
| run_intelligence_with_learning | 726 | 有 | 有 | 有 |

只有本研究头同时命中七项。再要求同时命中原预测或原服务检查的文本标志，均为零。不能把研究分支中的闭环演示、上游工作线程和其他分支的模型实验自动视为同一可交付程序。

## 直接影响决策的新增证据

以下数字取自对应提交，不算本分支重跑。最重要的是分开三个环节。选择器能否认清用途，读出能否做对事情，作用后的长期结果能否被确认。

| 进展 | 现在能说明什么 | 对七类细胞的影响 |
|---|---|---|
| [主干固定 λ 的原生 LDL159](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49b9125c1ada1a8ecf43be6065442b668c28d937/research/wsp_continuation_20261225_3b67/native_lsq159_train_fixed_lambda_recovery_v2/RESULTS.zh.md) | 固定训练 Gram、右端项、λ 后返回 1,272 字节的参数，独立有理数检查通过 | LEARN 可以复用可信数值提议，VERIFY 仍须单独核对后续采用和净收益 |
| [新增连接的迁移](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b454845e9fe4f1263f4f304e6e2e31a00a6dbc87/research/cell_utility/circuit_transfer/README.md) | 155 条选择请求的按组均值从 39.00% 到 44.33%，142 条评分从 27.42% 到 27.21%。联合岭回归 39.50%。预测函数名、次序和停止，未执行调用 | CTRL 的分化或增加通信边必须对比同表示的统一读出，ACT 另验参数、作用和反馈 |
| [语义选择与写入](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5698aa66a014cd0427047c56d5f37aace77777b/research/cell_utility/neuron_write/semantic/README.md) | 288 条改写中语义选择正确 264 条，直接写入命中 221 条，32 步 Adam 命中 264 条。两者均改变 132/288 个近邻 | PERC 的激活召回、MEM 的近邻保持和 LEARN 的输出精确度要分开。不能宣布直接权重写入已能普遍取代反向传播 |
| [HCSN 全协方差更新](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/75998d0928072f220bfba01ea3508b7b9f78f539/tools/hcsn/paired_renewal_20261225/active/TIME_RANK_ZH.md) | 线性训练目标改善，1,840 条留出上各多判对 3 条。实际扩散模型一种初始化下少判对 43 条 | PRED 的闭式更新必须经实际部署动力学复核。不能只看线性代理 |
| [外部安装的运行任务](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/42449c9bbc466680a337469daaff7ef9a092334f/codex-rs/hepta-agentd/src/neuron_runtime_task.rs) | 队列上限 64，依赖外部构造的运行时与推理控制端口，无法中途抢占同步调用 | 保留运行时边界，继续核实普通启动的构造、关停、在途恢复和资源归属 |
| [Rust 集成头的运行边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d6f7a6661532f604abacda247e9e96b08af8502/docs/modules/inference.worker/PROFILE_BOUNDARIES.md) | 托管应用工作者属于候选源实现，本地模型仍需显式实验特性。该头 25 个变化路径含 10 个 Rust 文件 | 不能用显式开关的本地模型结果给默认生产路径签发确认 |

[主干增量脚本](review_main.py)需要两次原始分支表、当前主干对象和两轮目录。对比脚本沿用前一轮的内容范围。用 `tree_survey.py` 和 `coexist.py` 生成当前清单，再按 [review_tips.py](review_tips.py) 的第 0、1、2、3 阶段分别运行索引、正文核对、公开别名补充、同树交集。第 0、3 阶段用仅目录的 Git 副本，第 1 阶段用按已验证索引取得的文本对象，第 2 阶段用含两棵已固定公开树的副本。原分支名及非报告路径未重新发布。没有留存原表的人只能按新时点复测，无法仅凭摘要重建旧表。
