# SWE-Gym 官方评价器：固定任务到可核验成本的接入契约

本备忘仅基于固定版本的官方源代码和已公开数据的 schema 读回。**尚未接入 Hepta 科学协议；准入任务为 0、模型执行为 0、任务评价为 0。** 没有拉取镜像、调用远端 Runtime、运行 Docker 或读取已经消耗的 digits final。以下“需要绑定”均为后续实现要求，不是已具备能力。

## 源码固定点

| 官方仓库               | 精确 commit                                | 本次读取范围                                   |
| ---------------------- | ------------------------------------------ | ---------------------------------------------- |
| SWE-Gym/SWE-Gym        | `005c2fbeda594d329f53770707b2ae7832aa6ac8` | 官方 OpenHands 复现说明                        |
| SWE-Gym/OpenHands      | `e644a2ca45c3623b27a7e6c169e3d479f0a87fbc` | local/remote 评价入口、remote 实现、评价说明   |
| SWE-Gym/SWE-Bench-Fork | `242429c188fcfd06aad13fce9a54d450470bf0ac` | dataset loader、TestSpec、执行、评分、依赖声明 |

[OFFICIAL_EVALUATOR_SOURCE_PINS.json](OFFICIAL_EVALUATOR_SOURCE_PINS.json) 列出 11 个文件的完整 URL、commit、Git blob、字节数和 SHA256；读取的 UTF-8 字节全部重算了 Git blob 身份。固定源代码不等于依赖、运行环境或镜像已经完成资格验证。

## 可执行边界及尚缺绑定

| 环节     | 固定源码实际行为                                                                 | 新协议需要的绑定                                                                                |
| -------- | -------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| 任务     | fork loader 可读本地 JSON/JSONL；HF 路径没有传 revision                          | 固定数据 commit、完整文件/行 hash、唯一 instance_id、repo、base_commit、version；冻结本地任务表 |
| 候选     | evaluator 消费 instance_id、model_name_or_path、model_patch                      | 实际 producer 输出的 patch 原字节及 hash、Cell/encoder/artifact/运行身份、失败和无输出记录      |
| TestSpec | 从任务元数据建立 checkout、test_patch、测试命令、FAIL_TO_PASS 和 PASS_TO_PASS    | 完整 TestSpec、原测试名单及类型/数量、测试脚本和依赖版本；测试标签不得进入训练输入              |
| 镜像     | 本地 instance image key 以 `:latest` 结尾；remote wrapper 使用固定 registry 前缀 | 实际 OCI index/manifest digest、平台、config ID、build scripts 和环境依赖；tag 不能替代镜像身份 |
| 执行     | 本地通过 Docker；官方 full-rollout 入口指定 RemoteRuntime                        | 一个真实可用且授权的执行 owner；固定操作 ID、超时/重试/并发、每 arm 独立工作目录和成本收据      |
| 评分     | 原 harness 使用测试结果判定 resolved                                             | 保留全部分配任务、构建失败、patch 失败、超时及评分日志，不能只对成功返回的子集计算分母          |
| 缓存     | 同一路径 report.json 存在时直接读回                                              | 每 arm 的 run ID、prediction hash 与报告来源绑定；旧报告不能冒充本次物理执行                    |
| 成本     | evaluator 本身没有提供足够的全流程物理成本凭据                                   | caller、容器/远端 owner、teacher、训练全部候选/失败、存储与网络分别计量，缺项写 UNKNOWN         |

主要源码：[loader](https://github.com/SWE-Gym/SWE-Bench-Fork/blob/242429c188fcfd06aad13fce9a54d450470bf0ac/swebench/harness/utils.py)、[执行与缓存](https://github.com/SWE-Gym/SWE-Bench-Fork/blob/242429c188fcfd06aad13fce9a54d450470bf0ac/swebench/harness/run_evaluation.py)、[TestSpec 与 image key](https://github.com/SWE-Gym/SWE-Bench-Fork/blob/242429c188fcfd06aad13fce9a54d450470bf0ac/swebench/harness/test_spec.py)、[评分](https://github.com/SWE-Gym/SWE-Bench-Fork/blob/242429c188fcfd06aad13fce9a54d450470bf0ac/swebench/harness/grading.py)。

## 不能从现有公开轨迹推出的能力

[固定 HF schema 读回](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7836) 已证明公开 SFT 文件的 491 行只有 messages 字段。487 行能通过逐字任务描述与 workspace locator 唯一关联到 290 个任务；其余 4 行仍有歧义。该关联不是 producer 签名，也不证明实际执行过相应 base_commit。多条同任务轨迹须按任务及来源簇划分，不能当独立测试任务。

这些 success-only 消息不是 evaluator 所需的权威 model_patch、全尝试分母或实际测试报告。不能据此补造失败尝试、历史 teacher 成本、自然用户许可、完整 provider 上下文或已验证成功标签。数据卡声明 MIT 与用户的在线授权是不同的事实。

当前原生 Cell 的有界数值输出也没有直接生成任意仓库 patch 的接口。仍缺真实语义 encoder、对应目标/动作 producer 及评价绑定。若先做 patch 验证或候选选择，应把能力范围明确写成这个窄任务，不能称为新的通用代码模型。

## 评分与输入门

固定 fork 的 TestSpec 在测试列表解析异常时打印错误并使用空列表；评分函数对空 FAIL_TO_PASS 或 PASS_TO_PASS 分母返回 1。这是源码行为，**本次没有解码数据的测试标签列，也没有证明实际任务含此问题**。新准入层需冻结名单类型、数量和非空策略，对解析失败直接拒绝；不能将解析失败解释为测试全部通过。原 harness 的评分规则及既有 Hepta 保留门均不因此改变。

本地评价主入口还按 instance_id 构造 prediction 映射。新准入应先核唯一 ID 和全部分配任务的精确覆盖；不得靠映射覆盖来丢失重复项。以上为只读契约推导，没有构造或执行异常评价输入。

## Runtime 与成本范围

[官方 full-rollout 评价脚本](https://github.com/SWE-Gym/OpenHands/blob/e644a2ca45c3623b27a7e6c169e3d479f0a87fbc/scripts/eval-swetrain-full-rollout.sh) 设置 `RUNTIME=remote`，要求 `ALLHANDS_API_KEY`，使用 `https://runtime.eval.all-hands.dev`。[remote 实现](https://github.com/SWE-Gym/OpenHands/blob/e644a2ca45c3623b27a7e6c169e3d479f0a87fbc/evaluation/swe_bench/eval_infer.py) 会分别记录 patch 应用失败、评价错误、超时、空输出与 resolved。源码中存在此路径不表示本会话有可用账户或该远端服务已验证可执行。

[本地入口](https://github.com/SWE-Gym/OpenHands/blob/e644a2ca45c3623b27a7e6c169e3d479f0a87fbc/evaluation/swe_bench/scripts/eval_infer.sh) 调用 fork harness。[官方说明](https://github.com/SWE-Gym/OpenHands/blob/e644a2ca45c3623b27a7e6c169e3d479f0a87fbc/evaluation/swe_bench/README.md) 的 200–500 GB 是完整评价环境量级提示，不能据此认定单个任务必需该空间。

计量契约必须区分本地 caller 的 wait4 CPU 与 Docker daemon/cgroup 或远端 Runtime 的 CPU。容器和远端进程不一定属于 caller 的子进程树，不能从 client CPU 反推它们的实际成本；需要对应 owner、同一 operation 的物理收据。外层 wall 和嵌套子过程时间不能重复相加。历史 teacher 成本未知时，另报未来实际增量成本与历史 UNKNOWN；不得写成零。

**当前结论仍为 BLOCKED。** 可继续实现的是固定任务、实际 patch、完整 TestSpec、OCI digest、物理执行及成本收据之间的绑定。现有 schema/join 证据和工程测试不能填充科学协议尚未冻结的数据、预算、阈值或权限字段。
