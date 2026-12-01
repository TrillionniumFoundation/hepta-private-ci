# Hepta / Trillionnium：当前实现、科学证据与剩余距离

本文件接续[原始完整报告](REPORT.zh-CN.md)，状态时间与精确执行身份见
[当前检查点](CHECKPOINT_CURRENT.json)和[blocker 台账](BLOCKERS.json)。
历史原件、失败、跳过项和已消耗终测保持原样。

## 1. 对原目标的直接判断

**授权的 Agent 轨迹驱动本地 Cell 学习、共享可验证能力并逐步学习路由，是可实现的系统方向。现有代码和实验证据支持若干必要组件；还没有支持“用户越多必然越强”“自发产生有效组织”或“已经形成综合所有模型优势的独立 foundation model”的系统级结论。**

最适合当前结构的路线，是让固定表示上的小读出、局部线性算子和受保护更新采用解析求解，把需要新表示的部分保留为可训练模块。模型更新、数据来源、执行事实、成本、未来效用和付款分别验收。它们可以组合，但其中一个通过不能给另一个授予真实性。

当前最明确的科学负结果仍是原独立终测：固定候选在 1,902 个新样本中答对 1,564 个，同时造成 61 个旧样本回退，违反事前冻结的零回退门。已使用的数据池保持 consumed；本轮增加的保持性生命周期拒绝，不会把旧池重新变成未见数据。[原终测](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/918f45490bfa6cf87964d187f7e5481fa70c19f0/qualification/dense-calibrated-router-results-20261201/FINAL_RESULT.zh-CN.md)、[生命周期修复](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7832)

## 2. 已经实际推进到哪里

以下结果各自绑定自己的提交、构建和执行环境。通过数是该次完整指定范围的结果，不能相加成一个统一部署版本。

| 路径                                     | 已取得的实际证据                                                                                                                                          | 当前边界                                                                                                                                                                                                            |
| ---------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Native turn → Memory → 当前 Replay grant | `9a80492e…` 产品的最新 Linux 资格原件包含 1,202 个通过、13 个原跳过、5 个必需控制；签名 issuer 在同范围 test-target build 后冻结，测试/fix/fmt 后身份一致 | 新资格的 Mac ARM 两次均未取得 runner；真实用户授权、语义编码器及普通 daemon 的 Memory owner 接线仍开放                                                                                                              |
| 实际 worker CLI 显式采集                 | 已新增 `--capture-native-turn-record`，在真实 factory 附加有界 owner；仅新鲜、成功结算的调用可导出；已有真正启动 worker 子进程的测试源码                  | 新产品 `8e58ace3…` 的首轮 Linux 资格实际 1,203 通过、4 失败、13 原跳过，四个失败 fixture 的窄修后，新 Linux 原始日志 1,207 全通过、13 原跳过、0 重试；完整归档独立回读通过；本轮 Mac ARM 取消、零步骤，原因 UNKNOWN |
| 数值 Cell 边                             | 原生非线性上游、固定宽度/摘要/代际绑定，完整资格 250 通过；结构目标和两种结构选择 257 通过                                                                | 两种候选和一条边是显式定义的搜索空间                                                                                                                                                                                |
| 公平 flat 对照                           | 259 个原生测试通过；独立拟合相同特征的 flat 头，与原 Cell 路径的完整 Q24 输出一致；失败和未选候选成本保留                                                 | 证明了机制一致性；尚无组织结构优于匹配 flat/ensemble 的独立任务证据                                                                                                                                                 |
| Session/Pong/Memory/Skills 回归          | Session Linux 500/3、Windows 372/23；Pong 第三 Intel 506/0/3；Memory 两平台各 285/7；Skills 175/0，均有完整原件回读                                       | 数字分别为通过/跳过或通过/失败/跳过；原失败、条件性提前返回、平台未运行项保留                                                                                                                                       |
| COST 数字解释                            | default 与 `arbitrary_precision` 两个真实配置各 18 通过、8 原 ignored；4 个新增控制均实际执行；旧 `1e999` 歧义在原版本复现                                | 8 个 ignored 未执行；成本声明的语义一致性仍不证明物理来源或 useful work                                                                                                                                             |
| 消耗终测的生命周期                       | `d5acca…` 与 `614b…` 各自的 243 原生库测试、3 个 Python 拒绝控制通过；3 个 release examples 仅构建；study 真实 exit 3                                     | `614b…` 的两 router 执行完成但各 56 候选均不合格；Blob CI 在 Fence setup 失败，检查器未执行                                                                                                                         |

截至当前检查点，Hepta main 已从本次初始审计的 `a50fce5f…` 前进到 `7898157a…`，新增的是另一条工作的 typed boundary-solver candidate handoff。已读这三份新文件：它检查声明、字节绑定和 candidate 发布，不验证数值求解真伪，也没有接通普通 Memory owner 或赋予模型激活权限。既有分支的资格继续绑定各自原提交，不能借新 main 自动升级。[该次合并](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7898157a33d95e552891c40e203448f961e08129)

原件及读回入口：[Replay](native-replay-46611617062/ubuntu-24.04/README.md)、[新 CLI 首轮完整失败](native-cli-failure-46631150649/README.md)、[Pong](relay-pong-46610137229/README.md)、[恢复的历史原件](restored-artifacts-20261201/)、[生命周期](lifecycle-46622462661/README.md)、[checkout 修复后的完整回读](lifecycle-614/README.md)、[Cell flat](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7830)、[COST 双配置](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/10f3122ffc841080ce55b7beec07716111511280/evidence/owned-cost-json-feature-20261201-fadf/qualified-53b/README.md)。

### 真实 CLI 接入与生产 Memory 接入的差距

此前 `with_observation_owner` 只有测试调用，普通 worker factory 默认没有 capture owner。本轮已把 opt-in 接到实际可执行程序，保留原 stdout 模型结果，向 stderr 只写路径、字节数和摘要的收据。目标须为调用者已有的 canonical、0700 私有目录；文件为 0600，使用 create-only 发布。既有文件、符号链接和并发覆盖会被拒绝；完整序列化仍受原 64 KiB 上限约束。[源码 #7838](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7838)、[真实 CLI 测试 #7839](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7839)、[七包资格 #7841](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7841)

窄修后的产品为 `a468dec1a7b91e39c82b82f989c292853ce87294`，资格源码为 `2a27cc6eb7a8b42d4553437f54fe6f455398893a`。新 run `46636965034` 的 Linux 作业实际成功，完整原始日志显示 1,207 通过、13 原跳过、0 重试；fix/fmt 步骤成功。完整归档独立回读通过：506 个实际 Git 源码对象逐项一致，40 个成员及 38 项清单完整，10 个必需用例全通过，三份可执行文件在测试、fix、fmt 后均保持冻结身份，源码差分为空，临时目录实际清理。完整解码日志 160,091 字节也与主审计独立获取的日志一致。[成功原件](native-cli-success-46636965034/README.md)保留完整范围和 13 项原跳过。Mac ARM 作业 `142605915375` 取消，runner 0、步骤 0；其 annotation 读取返回 403，本轮具体原因 UNKNOWN，未重试。

首轮四个失败均原样保留；修复只补 fixture 的私有目录权限、正确 signer 名称及诊断。上述完整新资格已经完成，不能据此删除首轮失败或补写未执行的平台结果。

这个接口记录当前 worker 自己的调用，默认关闭。它没有拦截任意第三方 Agent，也没有建立隐藏推理链采集。导出文件不能重新构造私有 `NativeObservedTurnV1` 权限；capture、Memory 写入、Replay、训练和共享需要各自的当前授权。目录身份复核的威胁范围是稳定的私有 owner 目录；它没有提供抵御恶意同 UID 换目录的完整 dirfd 隔离。发布后的目录同步失败可能留下文件，所以失败处理不会自动重跑推理或删除身份不确定的文件。

普通生产入口仍缺少具体的 Memory authority/current-cut/recovery bootstrap。现有 sealed `production_mutation`、writer host 和当前 turn directive witness 有明确权限语义，但不能由外部 JSON 或另一个作用域的 turn-start grant 代替。后续工作需要把真实 owner 配置和实际消费接到 ordinary Agentd，或在真实同进程应用中传递已有私有能力；单独添加无调用者的方法不会闭合产品路径。[精确 owner 接线读回](production-owner-readback/PRODUCTION_OWNER_READBACK.json)、[生产 writer 源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58ace3d2ee57be12afee80e8b497da65fb0f48/codex-rs/hepta-agentd/src/production_writer_host.rs)

### 具体 Memory owner：初始化已通过，跨身份服务和真实写入仍在推进

新 owner A 产品 `f641cc8c…` 已具备显式初始化与状态查询、私有目录和密钥权限、当前有效 UID 检查、排他 owner 锁及固定 operator 公钥绑定。原 `just bazel-lock-update` 与锁检查实际通过，锁文件字节没有变化。新资格 `f69cb2ed…` 的原 Ubuntu 作业完整执行 Agentd 包：283 个测试身份中 **277 通过、0 失败、6 个原 ignored、0 重试**，三个真正启动 owner CLI 的必需用例全部通过；原旧数据库回退用例在该 GNU 环境中也通过。八条实际命令按构建、清单、测试、fix、fmt 的原顺序完成，fix/fmt 后没有再运行测试。[owner 源码 #7852](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7852)、[实际锁资格 #7854](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7854)、[实际原生资格 #7860](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7860)、[完整原运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46657091599)

独立回读核验了原 1,074,473 字节 ZIP 的全部 202 个文件、200 项清单、155 份实际 Git 源码、22 个 pin、完整 JUnit 及四个冻结可执行文件的身份；主审计又将 155 份源码对完整 12,732 项 Git 树独立比对，差异为零。原归档保存了可执行文件的身份，没有保存 ELF 字节。第一次 reader 错把临时目录身份对象当布尔值而真实失败；修正后的 reader 验证原 UID/mode/device/inode/path 和清理记录，只读同一个 ZIP，没有重新运行原生测试。Mac ARM 作业取消，runner 为 0、步骤为 0，原因仍为 UNKNOWN。完整原件已作为 [#7866](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7866) 保存。此组件的权限仍为 `DENY_ALL`；尚未执行跨 UID RPC 或真实 Memory 写入。

此前另一个 musl 作业的旧数据库回退用例曾真实失败，仍保留。新测试改动 `22b55227…` 增加旧、新、恢复后逻辑快照的前置核验，以及 SQLite 主文件和 sidecar 的字节诊断，保留原“必须拒绝回退”的断言；已用固定 Rust 1.96.0 格式化，尚未在这一新源码上做原生验证。当前没有证据把原因确定为 WAL 或 SQLx close 缺陷。[原 musl 失败](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46647328717)、[测试前置条件修复](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/22b55227b758b90ba0078afc915f9fc7272ba5cd)

下一步 RPC 服务保留 OS 认证的 peer UID、有界请求、签名当前 head、持久 Pending 和撤销语义。Ack 已落盘但响应丢失时，调用方只能先保持 UNKNOWN，再用当前签名回执对账；不能自动重放输入。跨 UID 测试必须由同一冻结测试 executable 实际执行，不能以全包中的 ignored 身份代替通过。普通 Agentd 的独占 SQLite recovery、共享读入口和专用受限写入口仍需正确衔接；跨进程记录也不会被反序列化为私有 live-turn 能力。

## 3. 用户、轨迹和独立训练信息不能使用同一个分母

本轮实际下载并校验了 SWE-Gym 的固定任务 Parquet 和官方 OpenHands-SFT 的固定成功轨迹 Parquet。完整字节共 54,023,882；任务数据固定在 `bb94ed9e39bbeb96a7fcbfb533b80f25a7fd59cb`，SFT 固定在 `4aaa5a4a4b5861f4799d2336908760c190ac3b17`。[严格 schema/join 原件 #7836](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7836)

| 观测量                 | 实际数量 | 解释                                                                   |
| ---------------------- | -------: | ---------------------------------------------------------------------- |
| 原任务行               |    2,438 | 11 个 Python 仓库；具有固定 repo/base_commit 和测试材料                |
| 原成功轨迹行           |      491 | 原列仅 `messages(content, role)`，没有直接可用的 instance_id 字段      |
| 可唯一关联的轨迹       |      487 | 精确匹配原问题文本及 repo/version，未做模糊猜配                        |
| 这些轨迹覆盖的不同任务 |      290 | 多条轨迹对应同一个任务，不能作为独立的 487 个未来任务                  |
| 仍有两个候选的轨迹     |        4 | 物理行 135、186、254、312；保留歧义并拒绝猜选                          |
| 当前准入科学任务       |        0 | schema/join 通过不代替特征、目标、许可、完整成本、owner 和未来评价协议 |

随后对同一固定任务表的测试字段进行了完整只读检查：2,438 行中，210 行的 `PASS_TO_PASS` 为空，其余 2,228 行满足事前冻结的非空、无重复、无交集 schema 门。解析错误、重复 instance ID 和其他测试字段类型错误均为零。210 行保留在全分母内；这是软件任务自己的回归清单，不等于 Cell 的跨任务旧能力保持面板。所有行仍未准入科学执行。

上述工作已拆成[任务 schema #7845](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7845)、[补丁与评价绑定 #7846](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7846)、[拒绝控制 #7847](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7847)和[完整证据 #7848](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7848)。相同 29 项绑定控制在原实现实际 24 通过、5 失败，修复 OCI 层描述与 rootfs 约束后 29 通过、0 失败；7 项 schema 控制通过。独立回读核对了全部 34 个 ZIP 成员、33 项清单和实际源码。它们仍是 schema/身份控制，不是任务执行或物理计量。原始 source-head 架构 CI 在 V8 下载阶段失败，原生步骤尚未执行；base-merge 的绿色作业跳过了原生步骤，不能代替完整验收。官方 TestSpec 生成还会读取 `environment_setup_commit`，因此新的准备阶段显式绑定该字段的存在性和值。实际完整读取确认：这份固定 Parquet 的物理 schema 没有此列，全部 2,438 行使用官方 absent-key 的 `base_commit` 回退；此前是潜在接口遗漏，并非这份原件已发生错配。下一阶段按事先固定的规则选取每个仓库首个原 schema 有效物理行，共 11 个仓库；生成或资源失败后不换题。实际官方生成器调用仍未完成。

这批成功轨迹缺少完整失败尝试和历史 teacher 成本。它能用于研究可获得的行为材料，不能据其条数估算独立用户增益或全成本训练速度。重复、同源和多次尝试应按 task/repo/来源聚类；分割训练与未来评价时也要在这些来源层面隔离。

官方 evaluator 还要求真正的 `instance_id + model_patch` 预测表。SFT 消息不能自动转成合法补丁或 resolved 标签。固定 fork 可读取本地 JSON/JSONL，适合绑定已冻结任务表；快捷 OpenHands 脚本则要求外部 RemoteRuntime，镜像名称仍有 `:latest`，运行前还需绑定实际 OCI 内容身份。Docker client 的 waited CPU 不包含 daemon 持有的容器 CPU。[实际源码契约及 11 个文件 pin](lifecycle-46622462661/OFFICIAL_EVALUATOR_CONTRACT.md)

### 官方 TestSpec 的真实准备和首次调用门

第二次准备资格已成功，原 workflow 校验失败仍保留。成功准备固定了全部 97 份官方源码、11 个事先选定的任务和 53 个依赖 wheel 的身份；原 4,409,266 字节 ZIP 的 239 个成员、238 项清单及实际源字节均独立核过。该阶段实际发出 65 次 HTTP 请求、读取 48,358,653 字节响应，仍未安装依赖、调用生成器或执行任务。[准备资格 #7856](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7856)、[完整准备证据 #7861](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7861)

随后的首个生成资格 `01e2443c…` 实际下载并离线安装了全部 53 个固定 wheel，但在校验已安装文件时失败：旧 verifier 没有处理 pip 对 `dill-0.3.8.data/scripts/get_gprof` 的标准解释器首行改写。因此 **11 个固定任务的官方函数调用全部 NOT_CALLED**，任务、模型和 Docker 执行仍为零。原证据 ZIP 和 53 个完整原 wheel 已分别回读核验；首个证据下载曾返回 HTTP 403，具体原因没有推定为链接过期。失败时没有留存实际已安装脚本字节，也没有执行最终源码复核，这两项不能事后补写为已完成。[原生成资格 #7863](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7863)、[原失败运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46661064588)

窄修依据本次实际 pip 24.3.1 的 `fix_script` 实现核验解释器首行和安装目标，继续逐字节比较剩余正文，并要求恰好出现原 53 个 wheel 中的四个脚本。新 epoch 增加 12 个物理文件控制和实际已安装脚本字节留存，不执行这些脚本，不减少 wheel 或任务分母，也不替换失败任务。新资格仍限 900 秒、100 MB wheel 响应字节。新 [#7865](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7865) 的 [run 46668302645](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46668302645) 已返回成功，但截至本检查点，全部原件的独立回读尚未完成，不能仅据绿色作业认定全部函数与产物已经独立验收。日志还记录固定 install action 的传递安装器使用了 `cargo-binstall latest`（实际 1.15.11）；该 setup 的传递工具并非全部事前固定，不能补称完整 bootstrap pin。[修复源码 #7864](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7864)、[原 pip 24.3.1 安装实现](https://github.com/pypa/pip/blob/24.3.1/src/pip/_internal/operations/install/wheel.py)

## 4. 一个可持续增长的系统需要怎样组合

下图是目标架构中的责任关系，不是已部署能力图。

```mermaid
flowchart TD
    A["获准的 Agent 交互"] --> B["来源与当前使用权限"]
    B --> C["固定语义表示与训练事件"]
    C --> D["本地影子 Cell 更新"]
    C --> E["任务来源与成本账本"]
    D --> F["版本化候选与路由图"]
    F --> G["独立未来任务与保持性评价"]
    E --> G
    G --> H["当前 owner 采纳与真实使用"]
    H --> I["可挑战的效用结算"]
    G --> J["拒绝及保留全部失败"]
```

最初的 Cell 应承担能明确度量的工作，例如工具选择、受限候选排序、结果校验或局部状态预测。其输入必须来自真实语义 encoder 或有明确含义的结构化特征；不能使用字符串 hash 填满维度后宣称获得了语言理解。小动作头也不能自动表示任意长文本生成。若最终目标是独立 foundation model，还必须建设可生成、可迁移的共享表示和内部推理能力，并在关闭实时外部 teacher 后验证。

各 Cell 需要共享可解释的接口契约：encoder/schema/归一化/量化尺度/维度/状态代际、适用分布、误差或不确定性校准、限额、当前权限和撤销来源。同一数字向量在不同编码坐标下通常含义不同；带相同维度不代表可以直接交换或汇总充分统计量。

### 高效 Neural Circuit 的实际目标

1. **限制激活与通信。** 每个请求只调度有预算的一小部分 Cell，采用明确的回压、截止时间和故障回退；共享一次 encoder 前向，避免各 Cell 重复编码同一输入。压缩和 batch 必须计入同步/等待延迟。
2. **让连接承担可测的作用。** 给边定义真实数值映射、状态和成本，冻结 generation/digest；通过切边、错配父状态和同特征 flat 对照检查收益是否来自这条边。
3. **学习条件路由。** 选择输入适合的模块，控制置信度和预算；未知分布允许 abstain。原生两结构 selector 是一个可审的起点，尚未实现任意拓扑或自组织。
4. **按边际贡献分配信用。** Cell 加入已有集合后的增益才是它在该组合中的贡献。把每个 Cell 单独相对同一个弱 baseline 的收益相加，会重复计奖；未来任务上的路由成本和负迁移也要计入。
5. **迁移表示时同步迁移下游。** 更新共享 encoder 会使旧 Gram/RHS 和下游权重失效。必须固定迁移语义，或重新计算原授权数据，并保留冷启动/回滚的真实成本。

当前独立 flat 对照是必要的机制检查：在完全相同的固定特征、先验、正则与数值规则下，Cell 组合与 flat 头产生相同函数是合理结果。若希望证明组织的价值，需展示在同质量下减少实际激活/通信成本，或者在同预算下获得新任务收益，并与同特征 masked-flat、完整 flat、直接头和 ensemble 公平比较。[目标与 selector](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7818)、[flat 原生控制](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7826)、[尚未准入的研究协议](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7822)

## 5. HIA 有用在哪里

HIA 的合适角色是 Cell/Neuron 算子的受约束执行与交换层：固定 ABI、显式输入输出布局、数值规则、trap、资源限额和可追溯 artifact。它可以减少执行语义差异，为本地/远端复验提供共同对象。学习目标、语义表示、跨 Cell 信用分配和独立效用仍由上层决定。

本轮 Cauchy 同编译器比较已经实际完成 763 次前向、10 项 trap 与 239 项 crate 测试。64-feature warm helper 的中位测量由 81.4469 降至 59.2352 微秒，约减少 27.27%；外层调用由 109.8685 降至 101.0827 毫秒，约减少 8.00%，另有一个 batch 的外层结果回退约 3.71%。两个时间口径不同，不能混成一个“训练加速倍数”。原 ZIP 缺少的一份 634-byte Cargo config 已作为单独来源恢复记录，未修改原 ZIP。[原件及边界](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7806)

因此，HIA 可以支持更高效、可验证的局部计算；是否节省完整训练或服务时间，需要端到端计量。已经存在类神经算子、可组合语言或确定的数值执行，并不能单独证明新任务表征已经学会。

## 6. 最新权重编辑是否能取代 BP

### 固定表示中的真实机会

设固定表示矩阵为 $\Phi$，目标为 $Y$，采用共同固定先验 $W_0$，则

$$
\min_W\;\|\Phi W-Y\|_F^2+\lambda\|W-W_0\|_F^2
$$

可以通过稳定的线性求解器求解，也可在条件满足时用充分统计量或 RLS 增量维护。这个局部训练确实可以不使用 BP。实际实现仍应比较达到相同误差/保持性所需的总成本，避免拿解析求解只和不合适的长步数 GD 比。

固定表示的限制同样明确：若不引入新特征，最佳可达残差至少包含 $\|(I-\Phi\Phi^\dagger)Y\|_F^2$。目标在原表示张成空间之外的部分不会通过更快的读出求解消失。若固定的是平均损失中的正则系数，样本量改变会改变未归一化目标的 $\lambda_N$；递推更新须同步处理该变化，不能沿用固定 $\lambda$ 的秩更新并声称仍严格等价。[FWSP 的能力边界与递推条件](https://arxiv.org/pdf/2611.34612v2)

### 近期原论文实际支持的范围

| 方法       | 可借鉴的机制                                                     | 必须保留的实验边界                                                                                                                                        |
| ---------- | ---------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| WeightCode | 由已有模型编写可复用权重程序，将明确任务知识写入已训练网络       | 程序发现、失败尝试和 writer 成本属于总成本；附录的新 lookup 与旧操作组合只有 5.95% exact match，同规则微调在该实验为 100%，说明安装局部能力不保证组合泛化 |
| FWSP       | 解析权重拟合、受保护子空间、配对验证和不通过时回滚               | 多教师结果使用同一 Qwen3-4B-OT3 基座的四个预训练领域 teacher；不等同于任意架构/黑盒模型的权重直接合并                                                     |
| AlphaEdit  | 将编辑限制到保留知识的零空间，降低顺序编辑干扰                   | 隐层目标求取仍有优化步骤；矩阵更新有解析形式不代表完整编辑流程都不使用梯度                                                                                |
| RLSEdit    | 软约束、固定锚点和 Woodbury 递推，避免更新成本随编辑历史线性增长 | 报告的 1.37–1.79 倍是相对 AlphaEdit 的 update computation，不能外推为全流程训练加速                                                                       |
| StableEdit | 用持续统计的归一化稳定长期编辑                                   | 方法显式使用 value gradients；文中 0.10 秒/编辑也不是快于所有基线，表中 ULTRAEDIT 为 0.07 秒                                                              |

这里引用的是作者报告，并非 Hepta 已独立复现的结果。原论文：[WeightCode v2](https://arxiv.org/html/2611.25476v2)、[FWSP v2](https://arxiv.org/pdf/2611.34612v2)、[AlphaEdit v4](https://arxiv.org/html/2410.02355v4)、[RLSEdit v2](https://arxiv.org/html/2601.15686v2)、[StableEdit v2](https://arxiv.org/html/2605.11836v2)。

原 Hepta 小实验的 ridge 相对 4,096 步 GD 的 24.4 倍优势，在换成 CG/PCG 后约为 1.26–1.29 倍 CPU 优势，且没有满足保持性要求。它支持继续研究局部求解，不支持宣称全面替代 BP。[原 Krylov 对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/aa836fb4cc80df9f251db92d95a991a4744e91e4/qualification/public-digits-krylov-supplement-20261130/RESULTS.json)

合理的系统策略是分层：成熟固定表示上的 Cell 使用解析更新；表征不足时允许明确预算的特征学习或局部适配；每个候选仍经历同一独立保持性/质量门。教师若有不同 tokenizer、维度和架构，优先在获准的行为/结果空间对齐，之后再研究兼容基座上的权重合成。要综合长处，还需测量老师之间的错误相关性、互相矛盾的目标和各自优势分布。

### 完整成本与复用摊销

总成本应覆盖 teacher/数据获取、所有候选和失败搜索、编码、求解、重编码、独立评价、验证、通信、持久化与实际服务。共享工作只记一次，嵌套 wall/CPU 不能跨层重复相加。缺失的历史或远端计量保留 UNKNOWN。

若程序发现成本为 $S$，每次合法兼容复用的成本为 $A$，基线成本为 $B$，只有在 $B>A$ 且实际复用次数 $m>S/(B-A)$ 时，才出现这部分摊销优势。这里的 $m$ 是可兼容且实际发生的复用次数；注册用户数、Cell 数和重复轨迹数不能直接代入。

## 7. PoUW 需要证明哪几件不同的事

| 事实                 | 可以支持它的证据                                                       | 当前不能替代它的东西                                |
| -------------------- | ---------------------------------------------------------------------- | --------------------------------------------------- |
| 计算关系正确         | 原生重放、具体 typed verifier、受约束证明及实际输入绑定                | 任意调用者返回的 `verified=true`                    |
| 某 worker 真正执行过 | 当前授权 executor 产生并认证的 dispatch/terminal、源码/运行时/进程身份 | 输入或结果 hash、事后重复计算                       |
| 成本完整             | 真实进程/cgroup/GPU/远端 owner 对同一 operation 的计量，包含所有尝试   | 自报数值正确解析、client wait4 或可选 output tokens |
| 学到了新且保留的能力 | 同父版本、冻结未来任务、保持性门与公平基线                             | teacher 输出、成功 split、训练误差下降              |
| 真实被使用           | 消费者当前版本/权限/FinalUse owner 的实际收据                          | 已存 artifact、候选通过或服务收费                   |
| 可获得奖励           | 原生结算规则对上面事实的明确消费与可挑战性                             | 将几个不同作用域的能力拼成一个新付款权限            |

Chain 的当前服务费可以与 `NoGain` 同时存在；已记录的 2,000 development units 不授权学习奖励、实际消费者使用或 chain work。exact main `59bd6ae…` 的 `record_costs` 调用目前仍来自测试，生产路径中的 operation store 主要作为 reconciliation 读取参数。COST 新修复使 feature-dependent JSON 数字解释一致，但真实 executor 的物理计量和独立效用仍须接入。[主线实际调用路径读回](production-owner-readback/CHAIN_MAIN_READBACK.json)、[原开发付款](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1050)、[当前 COST 资格](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/10f3122ffc841080ce55b7beec07716111511280/evidence/owned-cost-json-feature-20261201-fadf/qualified-53b/README.md)

可继续利用的真实基础是 Node 的私有 `ExpectedCellTask` / `VerifiedCell`：既有 verifier 实际重放输入处理、路由、状态和有界训练关系。正在实现的窄桥将这种计算结果绑定到原生冻结 Task、原始 begin anchor 和当前 journal head。它只返回可审的只读计算观察；worker 历史执行、物理成本、当前撤销、独立质量和付款能力仍按各自来源验收。相同输入的计算可重用，也不等于新增了一份独立工作。

### Cell 与冻结 Task 的首轮原生桥接结果

这条桥已经真实编译。固定资格 `43353489…` 的首个 bridge 组实际 **9 通过、1 失败、0 ignored**；失败发生在测试对旧祖先的激活假设，生产规则只接受严格更高累计工作的分叉，激活旧祖先不会把当前链倒退。后续 funding、Cell、Task 组、私有类型 rustdoc 和完整 Clippy 尚未执行，不能以首组九个通过代替完整资格。原 141,895 字节 ZIP 全部 51 个文件已在原 Mac 通道只读核验。[实际失败运行](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46647326863)、[精确资格源码](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/43353489487166866e3fd9cdcaf46c104f33c865)

夹具修复保留原十个测试名及生产规则，改为构造等工作和严格更多工作的真实分叉，同时检查原 Task pins 与 begin anchor 不变。原完整 clone 和 tar 下载均超时，失败和部分字节保留。后续恢复使用完整目录树元数据重建并验证原 Git root，再由 Git 的稀疏检出只物化 44 个所需路径；它没有验证其余省略 blob 的内容。原恢复任务只启动一次；当前通道超时尚不能确认终态，所以仍需实际原项目 preflight 通过，才能应用已审夹具并进入新资格。

真实 Task producer 还要先绑定原冻结任务，再取得唯一新 begin、执行原 reference prover 并复核当前 Node。已有 begin、失败或结果未知都不能被当作一次新执行自动重试；journal 必须使用实际 existing-only 打开语义。局部 CPU 计量也不会自动补齐 GPU、远端 teacher、历史执行或真实消费者使用。

开放网络的原有限确认门也仍失败：固定 4 秒窗口、0.25 core、16 workers 的后续实际实验，baseline 只形成一次确认，压力窗口零确认。原记录含 472 次调用、456 次拒绝、16 次错误；业务目标失败不能用基础设施错误列表为空来消除。相关压力/调度后续保持暂停，确切被安全终止的步骤没有补造，也未经其他通道重发。[完整失败证据](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/630e9cea6e36359ff47c621bf3d93809013d9257/evidence/cookie-original-pressure-20261201-fadf/qualified-1611/README.md)

## 8. 当前继续推进的闭合顺序

1. 新 CLI 七包资格和 owner A 原生资格已完成指定 Linux 范围及独立回读；继续执行 owner RPC 的真实跨 UID、丢失响应和撤销资格，未运行平台保持未验收。
2. 给普通 Agentd 接入具体 Memory authority/current-cut/recovery owner，并让实际消费者使用它；继续分离采集、存储、Replay 与训练授权。
3. 固定真实任务、独立 patch 产物、TestSpec、不可变镜像与 executor meter 的输入契约，保留全分母；再冻结有真实语义表示的研究协议。
4. 完成原生 Cell 计算与冻结 Task 的只读绑定、跨 operation 错配控制和状态复核；待真实执行/计量 owner 具备后，再推进 cost/complete/settlement 消费。
5. 在新数据上完成未来净增益、旧任务保持、flat/ensemble/路由对照和实际成本比较，然后验证多 Cell 规模增长与独立内部服务能力。

### 当前集成门

审计分支 `dba3f867…` 的源码架构检查通过，但 base-merge 和 required gate 没有通过；阻塞作业报告 checkout 既非事件中的 source head，也非按事件 base 构成的精确合并。独立读取确认真实 main 为 `7898157a…`，PR 的 base 元数据仍为 `a50fce5f…`，而实际 merge ref 的第一父提交为 `7898157a…`。这是已观察到的身份不一致，其底层托管原因仍 UNKNOWN。Blob、源码格式及 Intel Mac 等作业通过不能替代整体门；四个 ARM 作业和 native path 作业未取得 runner 而取消。检查规则、保护设置和原失败没有被改弱，也没有执行强制更新或主线合并。[原架构运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46643443158)、[原阻塞运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46643444047)

本轮没有创建每小时续研任务。工作继续由实际源码、原生执行、独立原件回读和明确的未闭合项推动；没有把运行时长承诺、测试数量或组件通过当成原目标已经完成。
