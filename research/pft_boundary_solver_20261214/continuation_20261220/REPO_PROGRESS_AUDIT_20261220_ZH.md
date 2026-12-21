# Hepta / PFT 研究进度审计（新编，2026-12-20）

## 证据范围与版本声明

这是根据本轮已经实际读取的 GitHub 固定版本、先前完整工具读取记录以及本轮运行回执**新编**的审计报告。它不是离线前工作区里 repo_audit.md 的逐字恢复，不能以本文件的新摘要替代旧文件摘要。

主控完成的 **37 个仓库 inventory** 是仓库枚举与相关性定位范围。它不表示本报告逐行审查了 37 个仓库的所有文件、分支、历史提交和实验。本报告的深度源码/论文/实验审查集中于 TrillionniumFoundation/hepta-private-ci 与 TrillionniumFoundation/hepta-papers，以及前者 main 上和 PFT / Neuron 接合直接相关的 Rust 文件。其他仓库的清单与专项结论应引用主控及相应专项审计，不能从这两个重点仓库外推为“全组织全部研究均已核验”。

Git clone 曾因证书链验证失败而未成功；本轮没有关闭 TLS 验证，固定版本读取通过可用 GitHub connector 完成。后期共享执行工作区被标记 offline，源文件与轻量验证移至 GitHub 对象及 HeptaRuntime 的 rog 主机保全。

### 审计时的固定头版本

| 仓库/分支 | 固定 commit | 此版本的用途 |
|---|---|---|
| hepta-private-ci / main | dd25ea192c1be82044066706d38d894f74865ee6 | 主线 Neuron / candidate 产品能力核验 |
| hepta-private-ci / research/pft-psd-moment-sum-20261214-2b6f | b12e9b095e5771634c8f8bd7c1760d0710b72b40 | 最新 12/20 continuation、真实实验回读、双 owner 输入冻结 |
| hepta-private-ci / research/pft-native-moment-solve-20261214-27970 | 5390d01b0c923d4013cc1472cc56680242a974d5 | 相关研究分支存在性与进度对照 |
| hepta-papers / journal/jmlr | 90d1b6fcc988c905336ac3ea69e6476a4bd4c8bb | 较旧的 78 页 PFT 稿件体系 |
| hepta-papers / revision/pft-jmlr-adaptive-20261214-3d9c | 069256a6a7e427d0cf89558fee4b64d45abd376c | 最新拆分 PFT 稿件体系 |

论文最新拆分目录的索引写有 13 篇、564 页、32 张 active figure；这是所读源索引的声明，本审计没有重新编译所有 PDF 来独立重算页数。不能因 journal/jmlr 分支最近有新 commit，就把其较旧 PFT 文稿误作最新完整成果。上述分支有独有内容，不能仅审查 main 或一个论文分支。[P1] [P2]

本轮后续源保全提交由主控独占更新分支。主控报告 77686ba048a9a16f67c6b4f38833d67e7c68f6bc 已保全 floor solver、dual、独立 review、protocol 及 actual 的三个旧辅助文件。该提交属于后续保全进度，不应覆盖本表先前实验审计的 b12e9b 固定基线；本报告不声称已审查该提交后的所有新增文件。

随后主控报告 commit 6585a2bf6d781acd63f0d3941a2fa2460cd8e97b 已发布本报告列出的 runner、wrapper、test_actual_runner.py、mock review 与 remote status。该发布关闭源码未入仓缺口；真实模型环境、完整输入/模型 freeze 与三个实际 case 的运行仍待后续完成。

## 研究问题与现有理论实际覆盖的范围

### FBSDE 边界推导已经存在，不能重复记为缺失

最新拆分稿 Paper 09 已包含由目标泛函导出的标量/矩阵 FBSDE，终端条件 Y_T = Q_f U_T，均值控制与噪声控制、有限维 Bellman / Riccati 结构，以及正定二次控制代价下的相应唯一性结果。读取位置是 papers/LLM_theory/submissions_20261219/papers/09_variational_boundaries/main.tex，blob 67b4837f961f163366efd4ed23b08b412df722e9，尤其已实际读过其 140–363 行。不能把“从 objective 写出 boundary condition”当成尚无人完成的新主线。[P3]

这些结果的边界是：动力学、可控变量、代价、可观测结构及相应线性/二次条件已经给定。终端伴随条件描述的是该控制/变分问题的最优性结构，不自动提供从一个 input 和一个 output 唯一识别任意 Transformer 全部权重的信息。

单个输入输出通常只约束一个巨大的参数等价类。最简单的线性例子已经显示原因：若 W x = y，且 v^T x = 0，那么任意 u 所构成的 W + u v^T 对同一 x 仍给出 y。再选择一个最小范数解，是加入了选择准则；它并不证明恢复了产生观测的原始 W。对一般大模型，还需要明确额外观测、模型结构、先验、允许变动的参数、对称性规范和“解”的定义。把参数重写为 field 不会自行增加这些观测信息。

### 本轮最实在的可计算对象是固定 feature 的受保护 readout 编辑

12/20 代码实际研究的对象是：冻结已知 backbone 与大部分 head，使用给定真实目标前缀的固定 feature H、保护行 P 和完整词表基线 Z，寻找选定 writable head rows 的增量 U，满足保护及目标约束，并控制或最小化增量能量。[C1] [C2] [C3] [C4] [C5] [C6] [C7]

最新 path-probability floor 进一步把“每个 token 独立指定 exact q”改为整个目标路径的概率下限，同时仍固定 H/P/Z 与 writable 集。它有明确凸子问题、低维 row-space reduction、受限的 L-BFGS-B 内层及 multiplier bracket/bisection。即使其网络 reverse-AD 次数为零，也不能把这段多次内层优化写成“一步直接解出任意大模型所有权重”，更不能拿它替代尚未做的 whole-network training 或同问题 BP 成本比较。

## 真实实验台账：正结果与负结果必须一起保留

以下路径统一以 hepta-private-ci 的 b12e9b095e5771634c8f8bd7c1760d0710b72b40 下 research/pft_boundary_solver_20261214/continuation_20261220/ 为根。这里的数值来自已读的实验独立回读与绑定记录；是已有实验审计，不是把本轮的新工具调用计作新模型实验。

| 路径/实验 | 已支持的正结果 | 仍然成立的负结果或限制 |
|---|---|---|
| output_margin/ACTUAL_INDEPENDENT_REVIEW_ZH.md | 10 cases × equality/QP 共 20 arms，目标完整 greedy 序列均成功；18/20 同时保护成功。QP 能量降低 21.97%–80.83%。 | case_03 QP、case_06 equality 的 drift 为 1.1444091796875e-5，超过 1e-5。旧 64 行观察 NLL 在 20/20 arms 均变差；QP 多数比 equality 更差。不能只报目标成功或能量降低。 |
| probability_resume_v2/ACTUAL_ORIGINAL_COORDINATE_REVIEW_ZH.md | 4 个 exact-q arms 的原数值/保护/greedy gates 均通过。 | 真正严格 whole-path >= .95 只 3/4；case_02 = .949999947421。4 个 quarter-budget arms 全部远低于 .95；部分预算/保护 gates 也失败。不能把“误差门限通过”改写为“严格概率下限通过”。 |
| covariance_margin/actual_readback_v1/INDEPENDENT_READBACK_ZH.md | 3 cases × kappa=0,1,10；9/9 目标成功、8/9 目标+保护；正 kappa 6/6 通过。reference logit MSE 降低，能量增加。 | 新一次已暴露 64 行观察 NLL 均下降，但没有预登记质量 acceptance threshold，且不随 kappa 单调。完整 actual logits 未全部保存；独立离线核验不是额外模型 forward。 |
| stored_head_refinement/actual_readback_v1/INDEPENDENT_READBACK_ZH.md | 重现旧 case_03 失败；一次 correction 后 actual drift = 7.152557373046875e-6，33 个目标保留。 | actual 存储增量的 max abs(PU) = 1.1406703388061601e-5，补偿了算术误差，已经不等同于原 exact PU=0 最优解。旧 64 行 NLL 仍增加 .08726615413。 |
| target_gram_margin/ACTUAL_COMPARISON_ZH.md | 10 个本地数组比较；变量由 224–3360 降至 4–990。update 最大差 2.0992e-15；energy 5.5511e-17；PU 8.6598e-14。 | F32 安装 words 相同，旧 case_03 保护失败也保留。这是数组等价性验证，没有新增真实模型实验或物理分布式执行。 |

对应文档 blob：

- C1 output margin: 98d12c130c61afde47e74f4191e71b7ef6fbaae5。
- C2 probability resume: 750db780e395d713c191eaa5cfc29995168cb869。
- C3 covariance readback: 8ea41824ae05fa7a23ada4a7737102aa6eb47e58。
- C4 stored-head refinement: 13f9d93380cabc91c85973138c14876aaaf714b7。
- C5 target-Gram comparison: 4acf3c65d506c5d216492cb64068a5ff98f9a0f3。

### 概率与成本的几个容易误报之处

4 个 exact-q 的路径概率依次为 .950000064561、.950000000568、.949999947421、.950000000302。exact-q 的旧观察 NLL 增量依次为 +.253857010、+.245676059、+.451935658、+.946025339。quarter-budget 的路径概率为 .00334845、.0652427、.0433114、.0352249，均不能通过严格 .95；case_00 / case_03 的存储增量严格 budget check 失败，case_03 的保护也失败。[C2]

output-margin 成本记录包括 473 backbone calls、463 head calls、10 次 F64 full-head design、2048 prompts、266515 input tokens；scientific wall 920.443049 秒，外层 wall 954.533724 秒。不能仅报告小 QP 求解时间而漏掉特征提取、全 head 设计与真实验证。[C1]

probability resume 保留原先被 SIGKILL 的 379.7474 秒历史，再加三个恢复进程，总记录 wall 1107.9902 秒；这不是 agent 持续主动推导时间。原被杀进程的完整 forward 计数未知，不能把缺失计数当成零。[C2]

## Hepta Neuron、主线集成与 HIA

在 main 固定 commit dd25ea192c1be82044066706d38d894f74865ee6，codex-rs/hepta-neuron/src/weight_edit.rs 已有有限宽度的 protected edit 实现及重新正交化 row-QR 路径，限制为 MAX_WIDTH=256、MAX_OUTPUTS=16、MAX_ROWS=512。新实际路径的 hidden width 128 在宽度限制以内，但 case_03 的 28 个 writable token rows 超过 MAX_OUTPUTS=16；case_02 的 16 行已经到上限。把 case_03 硬拆为独立 token 子任务会改变共同 softmax / 联合约束问题，不能拿不同问题的局部成功代替原问题。[N1]

同一 main 的 codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs（blob a8c6982c199c69b6594e17ac9e304d6845e00c41）已经做 candidate identity、coverage、evidence bindings。源码明确不把这层 artifact binding 当成数学真实性或最终激活权限。绑定存在、格式通过、runtime 接受任务，与理论命题正确、候选满足边界、真正完成训练是不同层次的证据。[N2]

main 的 research 目录在审计基线主要是 rrsnn_v4；上述 PFT continuation 研究和新论文成果没有自动等价地进入 main 产品路径。存在产品构件并不表示 research Python numerical path 已与 native Neuron / HIA 端到端接通。应对每条路径分别列出：算法源、输入身份、数值验收、F32 安装、实际 forward、状态恢复、runtime owner receipt、产品候选绑定和可重放证据。[C6] [N1] [N2]

HIA 是否有用，需要针对这条具体路径回答：它可以作为需实测的执行/编译实现途径，但语言本身不会补足参数可辨识性，也不会把已有 coordinator 组织的统计量汇总变成已证高效的全网络去中心化训练。本子审计没有执行新的 HIA native model experiment，因此不能给出 HIA 相对 Python / BLAS 的新增速度结论。语言/后端的具体可运行能力须合并 runtime 专项审计的固定接口与实测结果。

## 物理双 owner 接续：冻结已核验，成功必须另看真实回执

b12e9b 最新工作将 target-Gram 的精确两个 owner packet 及 coordinator 数组预先冻结。目录为 physical_target_gram/actual_two_hosts_v3/，包括 RUN_MANIFEST.json、COORDINATOR_INPUTS.npz、PREPARE_CONTROLLER.json 以及 owner_0/owner_1 的 INPUT.json 与 phase_1_request.json。来源 code commit 是 ed5cd3e09d6ea5e4ff672bb84ff7cfc8358c7b29。[C7]

本子审计在工作区离线前实际核对了该冻结的 13 项 source hashes 和 5 项 initial input bindings，匹配；并运行对应 local-stage review，40 项通过，新增真实数组读取、实际模型执行及 remote owner jobs 均为零。它核验的是控制/数学边界和输入身份，不能冒充该轮已经完成的物理任务。

原登记 owners 是 ai395 与 pocket4，分别持有 feature columns 0:64 和 64:128。每个 worker 只用标准库，1 CPU、256 MiB、内部 55 秒、外层 60 秒；三阶段共六个 owner jobs。必须保留每个 owner/phase 的实际请求、job identity、状态及输出绑定，不能只凭本地重放或任务创建回执宣布完成。

原门限保持如下：

| 检查项 | 原冻结要求 |
|---|---|
| protection Gram rank | 16；不加 jitter、不以截断掩盖错误 |
| target Gram rank | 33；同上 |
| margin | >= .9999999 |
| max abs(PU) | <= 1e-8 |
| energy identity | 1e-7 |
| range residual | 1e-8 |
| owner / counter statistic | 1e-10 |
| 相对 offline proposal / energy | 1e-6 |
| F32 words | 报告所有差异；没有登记“必须 word-identical” |

这些约束需要用原登记公式核算，不能把表中数量级随意改成不同的归一化定义。本报告描述的是冻结基线和接续验收条件。主控后来恢复或新完成的物理结果必须引用另外的完整 terminal evidence 与独立复算；本报告不以“固定 b12 仓库里没有那些输出”推断远端从未运行。

即使六个 physical jobs 全部满足这些门限，它支持的是此固定 feature / statistic problem 的分布式实现和对应数值一致性。它仍不单独证明全网络训练质量、通信扩展性、去中心化自治、训练加速或能源优势。

## 主控补记：物理执行与独立复算已完成

在上述固定输入和原门限下，主控已经完成两台真实 owner 的三阶段六项进程，并在提交 `94f42b0d6554b92ff62f146056430a0e2b75586c` 保全原始结果与回执。随后独立读取这些回执和字节一致的协调输入，在 ROG 重算全部 owner 统计、全原坐标更新、数值秩及 F32 写回。

13 项独立数值检查全部通过：max abs(PU)=2.6186741560033523e-14，能量=.05711203908076668；与离线更新差=1.39517564847918e-15；F32 字差为 0/3584。两项数值秩为 16 和 33。完整新复算与远端终态已发布于 `187f4aacabed813659124d3b6a56664b6fc8988f`，见 [独立复算目录](physical_target_gram/actual_two_hosts_v3/independent_readback_v1/)。

新增“F32 字必须一致”检查只是独立复核额外报告，不改写原协议允许报告全部差异的验收定义。原门限本身仍逐项通过。新复算能量恒等式按 K@C 计算，因此微小残差与原协调器使用特征坐标的运算次序略有差别，不冒充原 JSON 的逐字恢复。

该 margin=1 方案的 F64 整条教师路径概率仅为 4.6881105200548416e-20。它进一步显示 greedy 成功与路径概率下限是不同研究目标。此项完成关闭固定矩阵问题的实际两机执行及数值一致性缺口；全网络训练效果、质量泛化和端到端加速仍需独立实验。

## 本轮补齐的 path_probability_actual 执行器

旧目录只有 PROTOCOL.json、registration.py、runner_helpers.py，确实缺少实际模型 runner 与外层单次执行器。该缺口现在已实现为可审阅 Git 对象，并经源码检查与合成/mock验证；**尚未在本子任务中运行原登记的三个真实模型 case**。

| 文件 | 最终候选 Git blob | SHA-256 |
|---|---|---|
| run_model_experiment.py | 73b48751bdf1fc8132b9c83e46fe5afac6034e91 | bf3313e437887477fc532ba1c382d5476136a9d5e3489be8172691cd371517c7 |
| execute_registered.py | 923ccba5e81170424b1edc269af8349336282544 | 381aaf3384f856486089bcf30dd5f0740eca68a3fe47c80f4b29c39b85fb7feb |
| test_actual_runner.py | 89607f5bef452737d17f9e0da0ed60cddcb90ab2 | c3ef1f3deef84e52a0f7fabad2748c099ddbe4594f0abc6fcc6bc222a7936d7f |
| MOCK_REVIEW_V2.json | bdcb40447a9cc4f9e7bc1480ed133dfbddcc2a00 | e6801662b1f181c48ad9b6ebb97feb71491d864d2564b436fe1823f86d07a86c |

初稿 runner blob 2aa85eda3562f61f56342d35fc1c40684ed8eb60 已被独立审阅。最终候选只在其基础上增加三行：当 solver 返回 accepted 但独立完整词表原坐标 primal 检查否定时，记录错误并停止安装，不修改 rho、不修改候选、不重试、不加 buffer。runtime 专项审计随后已独立检查这三行及 wrapper 全部 195 行，确认该发现已关闭；最终真实执行仍由主控在完整 source/input/model freeze 后决定。

运行语义：

- case_01 / case_02 / case_03 固定，rho=.95，无 safety buffer；保留原来的 H/P，不从新 forward 重拟合。
- 两个 exact-q 比较都只是同一设计上的 F64 数值参考；不新增实际安装，不继承旧实验的模型成功 flags。
- 返回 rejected 或出现前述数值自相矛盾时，保留 solver report，禁止加载/安装实际模型。
- 实际 parent/candidate teacher 必须完整走每个真实前缀，包含 EOS，完整词表计算概率；同时要求 log probability >= log(.95) 与 exp(log probability) >= .95。
- 完整 F32 head 逐 word 核验，覆盖所有非 writable rows；snapshot / restore 覆盖全部 named parameters 和 named buffers，包括非持久 buffer。
- arm finally 与 outer finally 分别恢复、核验；失败日志和 partial results 保留。fresh parent feature 与归档 H 的差异只报告，candidate feature 必须与 fresh parent 完全相同。
- 实际保护 16 行遵守原 1e-5 logit drift、2e-5 NLL、0 top1 changes。旧 exposed observation 64 行只观察，没有新增质量选择门槛。
- 输出将 execution complete 与 scientific success 分开；实际概率没达 .95 时仍保存明确失败，不将成功退出码解释成科学成功。
- 单 case、单 fresh process，无队列、无自动重试、无续排。外层记录 owned child PID/group、日志、超时、文件身份、aggregate outputs 与 terminal result。

验证实际在 rog 的独立任务目录进行。最终 job 1a2964231d1-d253-1897，terminal succeeded / exit_code 0；14 项测试全部通过，测试 wall .2480462968815118 秒、process CPU .12796783299999998 秒、peak RSS 64812 KiB。使用 NumPy 的模拟模型；registered candidate NPZ reads=0、actual model runs=0。覆盖严格概率边界、完整 state 恢复、非 writable signed-zero word 差异、两步 rounding、失败计数、greedy 首错停止、观察集不作选择、真实 owned 子进程超时清理，以及 numerical rejection / independent contradiction 两种路径均不 import 模型。

这些测试不能替代原完整模型验证，也没有检查原 50304 词表、真实 checkpoint 的性能或模型加载互操作性。ROG 系统 Python 只核得 NumPy 2.3.5、SciPy 1.16.3，未装 torch / transformers / threadpoolctl；因此它不是登记的实际实验环境。

### 迁移环境时不得静默改变的条件

原登记要求 NumPy 2.3.5、SciPy 1.17.0、torch 2.10.0+cpu、transformers 4.57.3，CPU eager attention，use_cache=False，torch / BLAS 两线程、interop 一线程。单 case whole process 1200 秒、soft stop 1185 秒、15 秒清理余量，新增输出 32 MiB。原 checkpoint 六文件逐字 SHA-256 必须匹配 PROTOCOL.json，而不是只匹配模型名称。

旧本地 venv 和 model cache 在环境 offline 后不再是当前已验证可用的资源。若恢复同一工作区，应先恢复读取并比对身份；若迁往其他节点，必须单独建隔离环境、重物化精确 checkpoint 和 18 项登记输入，不应把系统 SciPy 1.16.3 改写为“足够接近”，也不应使用未登记 GPU/低精度路径来换取时间。

应优先使用 HeptaRuntime 的 Colab / Kaggle 受支持路径，但必须同时满足已有私有输入传输合同、完整 timeout / cleanup 行为及精确依赖。不能把私有输入偷偷嵌到“code-only”入口以绕开不同资源合同，也不能把被平台更短时限终止的尝试写成按原 1200 秒协议完整完成。若当前平台被账号状态、网络或合同长度阻塞，需保留该实际阻塞证据，再由已授权 operator host 的相同受限 CPU 执行路径承担接续；仍保持原科学协议。

完整 freeze 至少覆盖 16 项直接/间接 source files、18 项 input/candidate/terminal evidence、6 项 model files；之后主控先更新 GitHub 固定 commit，再顺序启动三个 fresh case 进程。所有旧失败、超时和 prior work 成本继续保留，不重新命名抹去。

## 剩余缺口与接续

现有证据尚未闭合：一般大模型原权重的可辨识性、whole-path floor 的三个真实 F32 case、新预登记质量/泛化评价、同目标强训练基线、Neuron 的 28 writable rows 容量接合、去中心化训练扩展性及 HIA 同问题性能比较。最新 OPEN_ITEMS CSV 仍列出 native32、H4、70M、1024、SGDm144、provider identity 等相关项，须逐项核验，不能随文稿更新统一关闭。[P4]

离线前还实际看到了未推的 matched_readout_training 草稿，拟比较 3 case × 3 arm × 3 repeat，强 LBFGS baseline 共用并计入 SVD；prepare_registered_inputs.py 当时缺 main 调用且引用未定义 synthetic_check。这是当时本地草稿检查，不能称为当前远端已重验或 27 runs 已运行。

已审查代码现已由主控发布。后续顺序是：在已授权 fallback 的独立 task 目录先定位缓存和资源，再物化精确环境/输入/checkpoint；准备 16 source + 18 input + 6 model 的 SOURCE_FREEZE 草案；主控先提交 freeze，再顺序运行三个 case。源、输入、参数、概率门槛和失败记录不可静默改动。physical 已完成的六项任务及独立复算另附，不覆盖 b12 固定基线。

代码存在、任务创建、execution complete、数值参考相同、目标 greedy 成功及产品绑定不是同一个验收。研究主动时间、实验 wall、平台截断和历史累计须分开。本报告没有把短暂代码验证写成完成了 20 小时研究。

旧 actual 三个辅助文件由完整工具读文本恢复，无离线前先验摘要可比对；相邻 floor solver / floor PROTOCOL 则与已知旧摘要匹配。两种证据强度不同。open-items CSV blob 为 4f1abeb8ce8daca975557c75b2c5e9a39f67fcdf。

## 固定来源链接

[P1]: https://github.com/TrillionniumFoundation/hepta-papers/tree/90d1b6fcc988c905336ac3ea69e6476a4bd4c8bb
[P2]: https://api.github.com/repos/TrillionniumFoundation/hepta-papers/git/blobs/5d24c3af1506e724df6c4687381d0855a23cc84e
[P3]: https://github.com/TrillionniumFoundation/hepta-papers/blob/069256a6a7e427d0cf89558fee4b64d45abd376c/papers/LLM_theory/submissions_20261219/papers/09_variational_boundaries/main.tex
[P4]: https://github.com/TrillionniumFoundation/hepta-papers/blob/069256a6a7e427d0cf89558fee4b64d45abd376c/papers/LLM_theory/submissions_20261219/review/PFT_OPEN_ITEMS_20261219.csv
[C1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b12e9b095e5771634c8f8bd7c1760d0710b72b40/research/pft_boundary_solver_20261214/continuation_20261220/output_margin/ACTUAL_INDEPENDENT_REVIEW_ZH.md
[C2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b12e9b095e5771634c8f8bd7c1760d0710b72b40/research/pft_boundary_solver_20261214/continuation_20261220/probability_resume_v2/ACTUAL_ORIGINAL_COORDINATE_REVIEW_ZH.md
[C3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b12e9b095e5771634c8f8bd7c1760d0710b72b40/research/pft_boundary_solver_20261214/continuation_20261220/covariance_margin/actual_readback_v1/INDEPENDENT_READBACK_ZH.md
[C4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b12e9b095e5771634c8f8bd7c1760d0710b72b40/research/pft_boundary_solver_20261214/continuation_20261220/stored_head_refinement/actual_readback_v1/INDEPENDENT_READBACK_ZH.md
[C5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b12e9b095e5771634c8f8bd7c1760d0710b72b40/research/pft_boundary_solver_20261214/continuation_20261220/target_gram_margin/ACTUAL_COMPARISON_ZH.md
[C6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b12e9b095e5771634c8f8bd7c1760d0710b72b40/research/pft_boundary_solver_20261214/continuation_20261220/PFT_NEURON_INTEGRATION_ZH.md
[C7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b12e9b095e5771634c8f8bd7c1760d0710b72b40/research/pft_boundary_solver_20261214/continuation_20261220/physical_target_gram/actual_two_hosts_v3/RUN_MANIFEST.json
[N1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-neuron/src/weight_edit.rs
[N2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs
