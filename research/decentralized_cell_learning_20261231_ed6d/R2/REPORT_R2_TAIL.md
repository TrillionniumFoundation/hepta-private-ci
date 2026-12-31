## 本次实际修复与发布记录

### 九臂研究：已发布并独立读回

独立研究分支 `feature/hepta-readout-objective-20261231-ed6d` 的九臂科学结果发布为 [`f659b930b90670ae7411a67f9e21f108ba2a056f`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f659b930b90670ae7411a67f9e21f108ba2a056f)。固定父基线为6cfe，四个可审提交分别保存协议、方法、确认/复核和完整结果。后续精确 NPZ/profile 来源及39文件MCP接入审计发布到 [`374530b68b91d97407bcd56e4b655951ff2723bf`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/374530b68b91d97407bcd56e4b655951ff2723bf)，没有改变冻结科学实验。原102文件归档独立保存；root核对科学提交compare、后继两提交九文件，以及主参数原SHA。

### CI 修复：PR #8906

[PR #8906](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8906) 先发布下表两个修复，后正常推进第三个提交be599e56；其43项最终控制与新远端运行身份见前述最新追加。下表保留原两轮资格。

| 提交 | 修复 | 实际验证 |
| --- | --- | --- |
| [`d6fad47b48f63e8f2d6a85afd294cafff2801ae8`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d6fad47b48f63e8f2d6a85afd294cafff2801ae8) | 完整/增量 Starlark 使用同一选择函数；排除误入的 JSON/log；空列表不启动等待 stdin 的 buildifier；Windows checkout 前设置 core.longpaths | 新增 3 项原失败回归修后通过，原 32 项通过；完整清单 251→245，恰排除 6 个非 Starlark 文件；固定 Ruff 与 6 个 workflow job 的 YAML 检查 |
| [`d2ab3bfd541bb2c07c84a686a71428ed0ec1c7dc`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d2ab3bfd541bb2c07c84a686a71428ed0ec1c7dc) | native test/clippy 选择 codex-v8-poc 时启用 sandbox feature，与既有校验过的 sandbox 库一致；保留 linked-library 断言和双变体 canary | 48 个依赖选择测试通过；新增回归含 4 个子情形；固定 Ruff 通过 |

本地未运行原生 Windows。V8 原生资格尝试在 staging 阶段先后遇到缺失对象、wrapper 环境变量、临时目录配额和下载连接重置，原失败均保留；最后使用独立 TMPDIR 后仍在下载阶段连接重置，6 个 native V8 测试和 clippy 没有执行。远端 canary 总状态成功，但展开记录发现此次只执行 metadata，两项原生构建 skipped；blocking CI仍queued。后来读取的architecture run 52981120701实际source-head通道通过，固定tested/source为d2ab3bfd、tree为3adf14c004af073236c1b0367c9b7874411e9c79；原生前置、锁检查、实际边界测试和源不变均通过。base-merge通道在测试前发现event base a1828050与实时merge base eec777cf不同而拒绝，所以Architecture required仍失败。应对新的精确source/base组合重新资格；不能放宽身份门，或把旧事件重跑当作新基线验证。完整两个job日志和分项回执本次保存。

### 原始 Cell 操作来源：PR #8907

13 文件增量已推送为 [`fbf9eacdde38cb38e25299cc312661ca800f697b`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/fbf9eacdde38cb38e25299cc312661ca800f697b)，tree `24b28415d311c9c931f3a13c100d4ec71896d1e7`，分支 `feature/cell-operation-provenance-20261231-ed6d`，打开 [PR #8907](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8907)。远端 compare 读回为 identical，ahead/behind 均为 0。

旧风险是把当前共享 journal head 用作原操作身份：另一分区推进后，同一操作的来源会漂移。新实现按 scope、operation、request 对完整有界 journal 重放，返回原 commit frame；从原冻结 definition 和 Cell 输入重建 request。Agentd 显式绑定完整一一候选映射、Action/Abstain 语义、原 frame/definition/epoch/request/checkpoints/model_output/objective/run/episode，再在现有唯一 writer lock 内重新验证来源并沿原提交路径写入。

验证包括跨分区推进、原操作重放、改变 request/映射、旧签名、冷重开、损坏后缀、source reset 和丢失 ACK。Neuron 417/417、Agentd 6/6，均 0 skip；Agentd 是 1 个新增集成测试加既有 fixture/boundary 检查，不能说 6 个新测试。第一次 tuple-variant 编译错误和 TMPDIR 配额失败原件保留；成功运行使用进程专属 TMPDIR。

随后限定 `just fix -p codex-hepta-neuron -p codex-hepta-agentd` 与 `just fmt` 均 exit 0。按 AGENTS，fix/fmt 后没有重跑测试。13 个测试前源哈希逐一匹配原件；最终 13 个源文件逐一匹配 ROG 哈希。9 个文件字节变化为格式、等价表达式布局、re-export 排序及新增测试中两处末次使用的冗余 clone 删除；断言、条件和签名字段未变。额外 Clippy 的 compaction 文件改动已另存后恢复，剩余 diff 恰好 13 个路径。

完整 patch 57,115 字节，SHA256 `5c59cc9aa4eb0ee961c4d1e5e71cf9680e0628ad84198987b1095080a2b2dc38`。该来源绑定保证已选择 Decision 与原 Cell 选择一致，**并不单独证明生产 scorer 消费了这些权重**。现有 robust 普通消费者的来源修复在独立目录推进，没有借用这里的测试资格，也没有新建平行 daemon provider。

### 普通评分消费者的原 frame 身份：PR #8908

独立 robust 分支以 f564ad39 为父，10文件补丁已发布为 [`044caa58cf4edc12cd10182e7dcf0d67ca94f89a`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/044caa58cf4edc12cd10182e7dcf0d67ca94f89a)，tree `ecbe0f76d0780e731209bdcbe6490444e350f75e`，[PR #8908](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8908) 的base是 `research/seven-cell-robust-credit-f6484b50`。它还未进入main。

真实缺陷是普通 scorer 用共享 journal 当前 head 标识历史操作：另一分区推进或冷恢复后，原决定的身份变化，合法 retry 被拒。补丁按原操作 commit frame 与精确 feature identity 绑定；其他分区可继续前进，同一分区出现更晚状态仍拒绝。完整损坏后缀在评分前拒绝，不额外推理或修理日志。它使用已有真实普通 consumer，没有把来源恢复测试冒充权重消费测试。

保留两轮原失败：第一轮因测试中未声明 pretty_assertions 编译失败，不能叫语义红灯；第二轮编译后确为0 passed、2 failed、398 skipped。修复后 Neuron455/455、Agentd80/80，后者另323项未选；随后限定 fix/fmt均exit0，按AGENTS不在格式后重跑。最终额外改动仅格式和冗余Send父约束删除，所有10个最终Git blob逐字匹配；独立compare为1 ahead、0 behind。39份原日志与源码身份保存为73,932字节gzip包，SHA256 `91e269d15c3146dbeacd49f6a93f42b16c27ba0ed8cc30942f3654ddc7e61fb5`。这些资格与PR #8907的417/6分开计数，远端必需CI也单列。

### Chain C29：有限工程资格与精确提交对已发布

已核 158 个唯一输入、174 项声明、146 个闭包文件和 6 个可达 Cargo crate；相比旧合同仅主 Cargo.lock 身份变化，没有扩展 crate/path 范围。旧合同/roster 保留，新版本明确列出遗漏和新增控制。某完整命名 runner 包含本次未执行的研究模块，因此不声称其整套 roster 已通过。

fuzz lock 正常依赖维护先离线失败，随后在线 workspace 更新成功，仅新增 socket2、checkpoint-store、checkpoint-types 和一个既有依赖记录；原 `cargo fetch --locked` 和 `metadata --locked` 成功。主 lock 未改，没有开展模糊攻击或密码学攻击研究。

原 key `chain-c29-source-commit-and-functional-gates-ed6d-v1` 同参数协调恢复为 job `1a2cc87c8d2-13a23-4e1d`，`reused=true`、`launch_state=launch_unknown`，错误为 Remote launch outcome unavailable。正式 status 返回原远端 helper 目录缺失；首次 Mac 只读 scp 时 source-commit.json 和 source-validation.json 尚不存在。未知不等于未执行或已执行，不能捏造新 source SHA 或测试通过，恢复必须保持原身份及历史效果的不确定性。

随后通过正式 process_retire_unobserved 在原 launch lock 下保留不可变 fence，状态 retired_unobserved、future_original_launch_fenced=true；历史执行和效果仍为 unknown，不能据此说从未执行。先只读核对 HEAD 仍为 ee994、index 空、恰 15 个候选路径且 SHA 全部匹配冻结清单，再启动一个新的明确任务，原退休请求不重放。

新source为 [`3a73a665400a33dfbb79c9168b548c4dbb6cc405`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/3a73a665400a33dfbb79c9168b548c4dbb6cc405)，父为ee994。实际限定门为22/22当前输入、15/15完成协议、44/44来源、206/206项目边界，合计287项全部通过；原fetch --locked、两个Cargo metadata、pon-node fmt、diff和preflight通过。85/30项roster仍是静态清单，不是完整研究runner执行数。精确metadata子提交为 [`f47dd87a23cb8ab9793c5afcb94f21e2d468a70f`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/f47dd87a23cb8ab9793c5afcb94f21e2d468a70f)。6项metadata结构门通过，状态保持PASS_STRUCTURAL_CURRENT_SOURCE_HOLD_NO_GO。

同一源码的owner Clippy最终exit0，191字节原日志SHA256 `7c15ab6ddd28a1b281d40a6e47a049f803d1b9ecbbad350e650e7f89825f0dd9`。此前C编译临时目录配额、两轮literal include缺失、一次错误revision fetch的失败均保留；补齐的是已冻结原输入，没有修改Rust或放宽lint。没有运行密码分析、研究预算或模糊攻击runner。

2026-12-31 11:09:50纽约时间（16:09:50UTC），原生Git正常快进成功，force=false；额外pre-push要求只更新原单一ref，远端旧SHA必须为ee994。原API在首tree创建时超时，尚未进入commit/ref阶段，失败原件保留。最终root独立回读PR #1120及两个Git commit，确认ee994→3a73a665→f47dd87a、tree分别145addba39e0c1cdfda6fd4b250992facba7da62与6b477441670820c5623ecda432df8595e67f5286，author/committer原15:02:09UTC未变；发布代理另核17个完整blob。完整工程原件ZIP为115成员、3,765,457字节、SHA256 `f844671429720f48864749069aa81b568f70050fa06a6db18f90d5280e6d1fa1`。推送完成没有授予生产、全工作流或科学效用资格。

## 剩余 blocker 与关闭标准

| 优先级 | 工作 | 当前状态 | 关闭需要的实际证据 |
| --- | --- | --- | --- |
| P0 | 必需 CI 与环境资格 | Hepta第三次修复be599已推、43控制通过；Chain限定Clippy已过；新远端Architecture/blocking已触发，尚不能称整体通过 | 固定提交上必需job真正执行通过，不能以queued、metadata或skip替代 |
| P0 | 原 Cell 操作来源 | 13 文件已推，有限验证完成 | 保留本次提交/测试/格式原件；远端 required CI 单列 |
| P0 | 普通消费者使用指定权重 | PR #8908闭合所修身份漂移，455/80通过；尚在独立robust分支 | 受审集成及必需CI；保持真实scorer、原RunStart/receipt与后继使用语义 |
| P0 | C29 source 与验证配对 | 本次有限工程目标已闭合：287项、Clippy、6结构门、精确提交对已推 | 原失败/历史未知保留；全工作流和生产资格另列 |
| P1 | 真实 Agent/MCP 轨迹闭环 | 共享bootstrap和原Decision wire已有；MCP投影43/43已推。原driver有意model-only，188项中正向HTTP一项拒绝，普通Agent观察者路径未闭合 | 授权可观察轨迹、真实outcome、既有owner组合、撤销、采用及后继使用 |
| P1 | 联合rate/Fano实际参数生成 | PR8910两点直接求解通过；上游R13零新增ODE编译通过，根侧30项保存区间交叉检查通过 | 生产producer、实际采用与任务收益独立验收；原R12失败保留 |
| P1 | 任务效用与遗忘 | 九臂消融完成，唯一主候选只小幅净增 | 新冻结来源/任务、与本次选择隔离的确认、保留和全部成本 |
| P1 | 多 operator 演化 | 同机/冷进程不能代替 | 独立保管、发现、加载、权限、撤销和持续服务联合记录 |
| P1 | Circuit 自组织质量 | typed executor、移动目标误差界、边/Cell/组织反馈预算推导及8组精确控制已有 | 同预算固定图/随机图/学习图，真实质量、时延、通信与结构贡献 |
| P1 | HIA 完整消费者资格 | 局部算子范围不同；新预算谓词原请求UNKNOWN，175条件未执行 | 先恢复原请求身份，再验证同语义源、量化、native与完整消费者成本 |
| P2 | 一般性替代 BP | 仅特定子问题可替代 | 包含表示学习、多任务、同质量和全成本的强基线 |
| P2 | 新 foundation model | 尚未成立 | 教师断开、未见组合、跨域迁移、长期保持及有效规模曲线 |

同一官方 test 已曝光，后续不能继续在其结果上调参后再称独立确认。真实轨迹采集和多 operator 的授权、效果与结果也不能用合成 fixture 冒充。代码测试、任务收益、参与者独立和结算完成各需自己的证据。

## 证据、源码与阅读入口

新九臂原件包有 102 个文件，3,458,698 字节，SHA256 `60cdab3f89908ec1072982919b196b4d19bf4a1bf9b53e3b4dcd024b05879fc5`，ROG 与 Mac 原件已一致。包括全部九臂、失败资格、固定权重、原生特征、官方源数据、逐行预测和实际回执。后续 dual/CE 诊断与报告独立保存，不伪称包含于较早封存包。

根独立结果 4,712 字节，SHA256 `9cda5ac669f6ea1bcacc7d996fc8148efbbb49270bcfb8dbef7ba7d4add4160c`；原确认 RESULT.json 为 53,596 字节，SHA256 `0f85bc74698fe70d21f1f927eb526a92496466ce47fbcdae863f2de2882f695c`；主候选完整参数 SHA256 `6a7e4caa00bb7445f42b061ad976107f414d2271a1c8f0ee455de2c41fe28d96`。根验证 0.061 秒是脚本内 wall，不是完整进程成本。

详细九臂报告、理论、协议历史与精确来源在 `research/readout_objective_alignment_20261231/`；总体续进证据包保存七个固定源码截面清单、CI/来源/消费者发布与原日志、有限边际和选择性反馈Fraction控制、移动固定点推导与独立审查、最新main增量和新Newton完成验证。完整Chain工程日志独立保存。原件、修改、解释与资格分别保留，后续更新不覆盖原实验失败。

