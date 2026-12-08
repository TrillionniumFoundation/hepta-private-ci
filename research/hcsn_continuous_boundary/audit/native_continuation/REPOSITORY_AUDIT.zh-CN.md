# HCSN 全仓清单复核与研发接线审计

本轮在 2026-12-08 独立重枚举固定 Git 树，核对已保留源码并直接审查数学内核、训练 handoff、原生消费者和权重候选决策接口。本文与之前的研究结果连续衔接，不将历史实验算作本轮新运行。

## 0. 本轮已实际新增的结果

以下是本轮真实执行，和后文的 main 基线、历史研究明确分开。

| 项目 | 实际完成 | 尚未证明的边界 |
|---|---|---|
| 原 PFT 适配 | 真实 166 参数编译、9 个数学分区、SPD/primal/metric-dual、完整训练/retention replay、21 个拒绝控制 | 合成 teacher 重构，不是由任务标签自主学习隐藏边界 |
| 原 PFT Rust | 固定 main 实际四 crate；新 typed payload 18 个 PFT tests 通过、1 个原有子进程入口 ignored；此前 hepta-types 53 tests 通过 | 测试 fixture 签名；不是生产签名授权 |
| 新 HCSNQ001 | 固定 1,526 bytes、166 参数、8 cells / 40 active / 8 age / escape、f64；严格版本、shape、常数、有限值与正 gain decoder | 独立新族，不冒称 HCSNPD01 |
| Rust 全状态推理 | 新 core 在真实 hepta-neuron crate 编译，5 tests 通过；7 cases / 704 sample-steps，NumPy 对照 logits 最大 `8.88e-15`、boundary `5.55e-17` | CPU f64 资格，不是 GPU kernel 或全模态训练 |
| PFT→owner→native 整链 | 实际编译 payload，经原 PFT prepare、原 OwnerService 测试签名发布、signed CURRENT 冷重开、独立 File load、typed decode/predict；logit 误差 `3.05e-16`；篡改、过期及 dataset withdrawal 拒绝 | 实验 owner 与测试 key，未取得生产 grant/admission，未激活 |
| 真实训练模型导出 | 原 raw/anchor checkpoint 各在 1,495 个开发样本上与原 Torch 预测 0 个 argmax 差异；1135/1495 与 1357/1495 正确 | 使用既定开发集，不是官方测试、writer-disjoint 评估或多 seed 结论 |
| Anchor 部署折叠 | head folding 后仍 166 参数；同 f64 代数误差 `7.11e-15`；运行时不需要 anchor 二次前向 | FP32→f64 logits 有实测误差，未声称逐 bit 相同 |
| Additive source 接线 | 新 `hepta-neuron::hcsn_qvi` 与完整 Agentd 依赖图均实际编译；原just/nextest新neuron 5 tests、新QVI consumer 3 tests、旧PEN撤回1 test均通过 | 测试grant/key；不是全仓CI、Bazel gate或真实生产activation |

最新结果位于 `pft_adapter/qualification_v6/` 与 `pft_adapter/NATIVE_V6_RESULT.json`。它们实际使用 HCSNQ001 payload 与相同的六项 family profile。此前 `qualification_v1`（目录名 `qualification`）至 `qualification_v5`、两 crate 和 mini crate 运行保留为迭代历史。原始 Cargo 运行属于科学互操作资格，不能冒称仓库规定的完整 just/CI 门槛已通过；原 recipe 的独立运行状态在原生接线报告中单列：后续完整 pinned main workspace 中，原 just test 的新 neuron 两个 integration binaries 已5/5通过；完整Agentd依赖编译、3个新consumer tests和1个旧PEN撤回tests也已通过。永久28文件接线后的最终原just fix/fmt/test全部通过，9项相关tests全通过；汇总与全部失败迭代位于 `pft_adapter/FINAL_NATIVE_GATE_SUMMARY.json` 和 `pft_adapter/main_gates/`。原失败与后续成功分别保留；不把小工程Cargo成功当主仓recipe gate。

## 1. 全仓覆盖与当前版本

| 对象 | 本轮确认 |
|---|---|
| 本轮固定的GitHub main | `494689d10dde0883f9140b9ed6c42f1c97833fac` |
| 完整根树 | `33e293f02f9cceb339ffeb8aea77832d1cd924f5` |
| 完整文件清单 | 11,575 个文件 / Git 条目，122,456,598 字节 |
| 主要语言 | Rust 6,567；Python 398；Markdown 551；TypeScript 714 |
| Cargo | 235 个 manifest，233 个 package，其中 67 个 package 名含 hepta |
| 前轮清单与当前树 | 全部路径、mode、类型、blob SHA、大小逐项相等 |
| 全仓实际内容读取 | 11,575/11,575 tracked objects 均实际读取并按 Git blob SHA 逐项验证，0 mismatch，包含 symlink target |
| 实际读取字节与源码行数 | 122,456,598 字节；Rust 2,600,363 行、Python 126,129 行 |
| 早期重点副本复核 | 156 个保留文件的 blob 身份也独立一致；已由后续全内容核验扩展覆盖 |
| 本轮数学 stage1/2 发布检查点 | `research/hcsn-continuation-20261208-ed4865` → `40ce0fb89162a6eafd79013a1ed26a2bf837ef7e` |
| 前轮已发布直接相关研究 | `research/hcsn-implicit-control-20261208-b851` → `a5522589982f1095925d4029b3dc20fbdf97f6a5` |
| 前一机制审计研究 | `research/hcsn-boundary-mechanism-audit-20261208` → `e94e29626db3bf8acedb68d4da7fcfeb9053bb7b` |

`ENTIRE_MAIN_CONTENT_VERIFICATION.json` 与可传入 checkout 的 `verify_entire_main.py` 保留完整实际读取核验；全量身份汇总 SHA256 为 `50c682f2c09356450c4371e1d7c656de7dbef3f1a0f070f29bd2126bff31e77a`。`audit_inventory.py`、`inventory_summary.json`、`source_identity_checks.json`、`cargo_packages.json` 保存结构及早期重点副本复核。这里的准确表述是“全仓内容身份核验 + 重点语义审计”：全读取/全 hash 不等于已经逐行证明 260 万行 Rust 的正确性或安全性。本轮深度语义审查集中在 `hcsn_candidate`、`pft_boundary_candidate`、PFT shards、artifact owner、`hcsn_pen_model`、`planner_weight` 及新 QVI/fast-age/训练源码，也未穷尽七千余历史分支。

前轮直接相关研究提交 `a552258...` 的 parent 是上述固定 main；其提交说明明确包含新 reset/refractory QVI、纯边界 full-law temporal network、CPU/T4 数值资格、条件全网权重编译、噪声编辑失败、旧分类器诊断与 anchor 修复。这些现在是实际已发布的研究检查点，不应继续写成仅存在于未发布本地目录。

可核对：[固定 main](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/494689d10dde0883f9140b9ed6c42f1c97833fac)、[前轮直接相关研究提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a5522589982f1095925d4029b3dc20fbdf97f6a5)、[机制审计提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e94e29626db3bf8acedb68d4da7fcfeb9053bb7b)。

## 2. 按研究目标映射现有实现

| 层次 | 当前实质资产 | 对本目标的直接含义 |
|---|---|---|
| 金融来源与旧 phase 模型 | 原生 `hcsn_pen_phase`，双价格查表、解析命中/reset、24 cells | 可复用数据/reader/回放；main 的旧模型仍是固定阈值 integrate-and-fire |
| 连续时钟 | `continuous_time` 的 interval planner、ZOH、时钟/预算/checkpoint 身份 | 可复用时钟合同；并非概率 PDE 数值器 |
| 输入与多模态 | `multimodal_stem`、`shared_encoder` 的特征投影、mask、共享buffer | 已有集成接点；不能据此宣称原始四模态联合预训练完成 |
| 新 QVI 数学与数值 | 已发布研究中的局部最优边界、C/R 场、完整 active/age law、strict boundary topology | 本轮已实现新 family 的 native 数值/typed decoder，并写出 additive consumer patch |
| 原生 population 后续 | PR 8077 为 fixed-rate 26-active/2-age 原型，PR 8078/8088 是后续误差与消息研究 | 与新 40-active/8-age QVI 不是同一 kernel；不能挪用其数值资格 |
| 候选发布 | HCSN BP handoff 与独立 PFT local-constraint handoff 同时存在 | 无 BP 编译可研究复用 PFT；无需伪造 gradient 字段 |
| 原生消费者 | main原有HCSNPD01；本轮另增QVI consumer并实际原生测试source/cold load/predict/revoke/withdrawal | 新family有独立pin与decoder；测试权限不等于生产activation |
| WSP/NDU | `planner_weight`、`wsp_context/evidence/fixed/pricing` | 可复用质量/保留/成本比较；其结果为建议，不证明全局权重最优 |

main 全树以 Rust 实现为主：`codex-rs` 10,170 个文件，`qualification` 313，`docs` 242，`scripts` 189，`.github` 153。研究分支/保留工件包含大量后续实验，审查时必须同时记录其版本，不能用 main 的小原型代表整个已有研究。

## 3. 纠正一个具体集成判断

旧审计正确识别了 `hcsn_candidate.rs` 的 BP-only 约束，但“必须另外新增非 BP 发布体系”不是最小方案。主线的 `pft_boundary_candidate.rs` 已经定义局部约束求解、变量/残差度量、参数布局、batch measure、目标边界摘要，以及 solver/linear/forward/worker 四类完整证据。

本轮已经实际映射 166 参数的目标边界编译：8 个 cell controller/initial-boundary 分区与 1 个 readout 分区，共 9 个真实数学分区，恰好覆盖全部参数；这些不是 9 台物理 worker。已有两种 prepare 在固定 main 中只出现于 artifact tests 与 PFT shard wrapper。新研究 adapter 真正调用其原 Rust 内容 gate；生产 worker dispatch、真实 source grant 和 production owner 生命周期仍不能由 fixture 代替。

详细已完成阶段、精确 API、参数布局、原运行证据和剩余验证要求见 `NATIVE_INTEGRATION.zh-CN.md`。这是已有框架上的增量集成问题，没有证据要求重写整个 Hepta runtime。

## 4. 本轮复核的运行条件

本轮通过实际受管 Linux 主机确认 HeptaRuntime 云路由器可执行，并在 18:51:56 UTC 取得三组 Colab T4 账号 ready、当前均无活动 runtime 的即时观察。这是当时资格，不保证后续分配成功。

已直接读取已安装路由器的校验代码：每个 Colab 科学请求的 wall limit 必须为 **1..600 秒**；源码上限 **262,144 UTF-8 bytes**；工件数量上限 **32**。该上限应通过显式分段与完整 checkpoint 续训满足，不修改或绕开。超过上限的计划在科学执行前被拒绝，应计为计划拒绝，不能冒称模型训练失败或训练成功。

之前两个 Kaggle 原请求本轮只读检查后仍为 `RECONCILIATION_REQUIRED`，原 submit effect unknown，当前 observation 为 HTTP error。没有可核验训练输出，也未重新提交。新的 Colab 科学实验使用新的明确协议和源码，不能把它们描述为恢复了原 Kaggle 结果。

远端主机路径、账号和完整 provider 回执保留在私有审计记录中，不进入公开研究源码。本文只保留可公开的能力、限制和科学执行状态。

## 5. 新训练脚本的独立审查

已完整静态审阅新 `train_validation.py`、fast-age 的 `return_features` 增量、上游模型与 cloud qualification。初始 anchor 坐标变换满足

`W_new = diag(scale) W`，`d_new = d + phi(anchor) W`，

因此 `(phi(x)-phi(anchor))/scale @ W_new + d_new` 与原始初始函数一致。动态 anchor 没有 detach，真实参数梯度保留；scale 仅从 training inputs 的初始特征构造。上游分布演化、完整 age 队列、cross-layer boundary-only 拓扑未被这次输出 API 增量改变。

明确保留三个比较条件：MLP 有 172 参数而 QVI 各臂为 166；frozen 臂固定的是局部定价边界参数；各臂相同 epoch/优化规则不代表相同 wall time。本轮写出了独立 actual-wrapper directional finite-difference 检查脚本 `check_training_coordinates.py`，覆盖全部七个参数张量及输入方向。随后该独立脚本已在两次真实 Colab 输出中通过：FP32 初始函数最大误差 `3.725e-9`，方向 finite-difference 最大误差 `2.366e-11`。这是实际 cloud 执行结果；最初本地静态审查本身没有 Torch，并未伪称运行过。

## 6. 本轮运行期间确认的基础设施限制

远端 `/tmp` 虽有约 13 GiB 可用，却是带用户 quota 的 tmpfs。自己的 2 MiB 写探针返回 errno122；同用户自有 home 子目录成功。后续 artifact 临时 I/O 和 native 工程仅迁移到本任务自己创建的 home 子目录，没有清理别人文件，也没有放宽配额或权限。

Colab 原未知 allocation 应只按原身份 reconcile。一条原请求先出现空 assignment list 与 consumption count1 冲突，随后原 key 被确认 `runtime_ready`、`owned_runtime=true`、runtime attempt 仍为1；可以继续尚未开始的 bind/dispatch，不应新建 request 重投。另一条原成功任务的 manifest/stdout 可留存，但 artifact 曾在 cache 缺失且原 endpoint 不可见时无法收集；后来出现的是不同 endpoint，不能擅自 adopt。所有这些都是带时点的观测，不能宣称云资源永不恢复。

Kaggle 的一般源码（包装前后）上限为 2 MiB、timeout 为 1..43200 秒，与 Colab 的 262144/600 限额不同。`requested T4` 不是实际硬件证据：一次本轮任务 provider COMPLETE，但 CUDA scientific qualification 拒绝，训练零步，实际 launcher 约7.50秒。installed adapter 设置 enable_gpu=true 和 machine_shape=NvidiaTeslaT4；实际 SDK 的无网络序列化检查也保留了 enableGpu=true、enableTpu=false、machineShape=NvidiaTeslaT4，所以现有证据不支持“该字段在 Python SDK 处丢失”。仍须保留该请求/观测不一致，不把 provider 成功写成科学成功。

同轮Colab比较器还出现一次独立收集问题：原科学run已经succeeded并停止，collect最初因`DISPATCH_LEDGER_INVALID`进入reconciliation。只读检查原job数据库的schema/quick_check/metadata后，官方原身份status恢复成功；随后原collect已恢复完整995,200字节archive和日志，archive SHA为`c1306748d57aee60c0907c8027a2c32b32642941a8502f84423f38db24b31ac2`。后续失败只在release的`FIXED_RUNTIME_NOT_FOUND`。原请求在真实一小时冷却条件满足后，于2026-12-08 21:57:12.958 UTC通过标准inspect确认原账户assignments=0、原owned endpoint缺席并重验完整输出，正式进入`RETIRED_REMOTE_ABSENT`。原release unknown历史保留，`remote_mutation_performed=false`且原请求禁止重放；该状态不能改称COLLECTED。本轮没有重放科学run、编辑ledger或修改guard；科学内容结论由独立归档分析另列。

## 7. 同轮标签监督的非BP结果

独立3seed label-only variable projection已完成并校验：固定5999/1495开发划分、inner512/256，全部76个hidden参数可变。相同每seed 60 CPU秒预算下，forward-only direct VP均值78.8629%，固定representation+ridge74.0022%，BP VP-Adam79.6433%。direct相对BP一胜一平一负，因此不能宣称非BP替代有普遍质量或速度优势。该实验确实从标签优化隐藏参数，与只在合成teacher轨迹上条件编译166参数是两种不同证据。

完整成本明确计入失败与恢复：原科学wall543.9668秒，原tar丢失后的严格NPZ-SHA恢复重建另179.6292秒；含恢复的launcher合计740.1562秒，不含排队/I/O。详见同轮weight研究`variable_projection_analysis/RESULTS.json`与`WEIGHT_RESEARCH_REPORT.zh-CN.md`。这些数字仍是开发集结果，未读取官方测试集。

## 8. 审计结论

完整主线结构、已发布研究和实际运行能力支持继续研发。新 QVI 的真实任务训练及 native 数值已获得初步实证。后续关键是完整多 seed/同质量成本比较、仅由任务监督发现有用隐藏边界、以及新模型 family 的生产 source/admission/owner/consumer 全链。已经存在的 PFT 发布合同、artifact owner 和 WSP/NDU 比较器提供可复用的基础；它们的存在本身不证明新网络已训练成功、已超过基线或已部署。

### 完整受影响crate回归（后续实际运行）

固定main的AGENTS要求测试被修改的完整项目；因此在最终源码冻结后，用同一完整workspace、Rust1.96、原justfile和nextest local配置继续运行两个完整crate。`just test --offline --release -p codex-hepta-neuron`运行199项，199通过、0跳过，28.4322秒含编译（测试2.001秒）。`just test --offline -p codex-hepta-agentd`运行318项，315通过、3失败，另有6项原本ignored，756.8150秒含编译（测试96.103秒）。新增QVI三项和原PEN回归在此完整运行中仍通过。

三个失败均为原有native terminal capture集成测试，原nextest每项自动尝试两次均报`Errno122 / QuotaExceeded / Disk quota exceeded`。固定main的`hepta-agentd/tests/support/native_capture_driver_host.rs`第53行，为保证Unix socket路径长度而硬编码`tempdir_in("/tmp")`，不采用已配置的任务专属home TMPDIR；本次执行环境的/tmp用户配额阻止测试fixture创建。没有改测试、nextest重试/过滤、挂载或配额，也没有清理他人目录。因此完整Agentd套件未通过，不能把315通过或此前相关9项通过写成全绿。完整原回执为`pft_adapter/main_gates/FULL_AFFECTED_CRATES_V1_RESULT.json`，SHA `dd3448aa36153de676941aff02f90a76a64e9aa41e45003cb7bd67f075fce84c`；公开版另保留对应公开副本SHA。

## 公开证据说明

本文引用的运行回执为公开副本：仅移除运行者目录前缀；命令参数、时间、退出码、测试结果及数值保持原义。原始文件SHA、公开副本SHA和每一处字节偏移替换记录见`PUBLIC_REDACTION_MAP.json`（在本证据目录根部）。所有生产/科学源码、权重、数值fixture及Git补丁保持原字节。历史V6档案中的源码与lock成员也保持原字节；档案内日志的目录前缀和归档owner/time元数据已规范化，因此公开档案SHA与原始档案SHA不同，二者均明确保留。`pft_adapter/FINAL_NATIVE_GATE_SUMMARY.json`中的evidence_sha256对应公开副本，original_evidence_sha256对应原回执。
