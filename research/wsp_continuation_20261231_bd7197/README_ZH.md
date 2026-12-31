# 实际 Checkpoint 的 Weight-Space Programming：编辑、消融与原生验证

日期：2026-12-31。最初主线增量审阅固定为 `014bd327fe8df5fcff06cce6970ba37529949e21`，相对本轮起点增加 55 个提交；后续另固定 `ec32807cbe5e5410f1e1dade0e5117c2612612c4`，核验新加入的状态投影和后验实测结果。两个快照分别记账，原实验冻结源码与结果均保持不变。

## 结论与实际推进

**直接编辑适合可定位、可验证的局部缺陷；当前证据不支持用它替代完整能力学习，或把解析算子正确直接转化为端到端收益。** 本轮在真实 HCSN checkpoint 上完成 10 个候选的冻结消融，直接解、bias-only、匹配范数随机编辑和两类 Adam 都实际执行。10% 预算直接编辑的测试语音 MSE 相对 parent 降低 66.888%，但仍为静音基线的 1.5313 倍。bias-only 解释 99.9026% 的直接编辑收益，十个候选在 validation/test 均没有胜过静音，生产采用为零。

Pocket4 的真实训练状态、完整 base 与 adapter 已核验。原生 WATCH 获得 85 个成熟封存标签；正式父子完整 forward 被原资源守卫在派发前拒绝，结果仍未知。HeptaRuntime 的收据边界修复已经发布，HIA 整数 NDU 数值核的源码、原生资格与 installed owner 状态单独保存，不能合并成整个系统已经自举完成。

| 工作 | 本轮实际完成 | 仍然开放 |
| --- | --- | --- |
| Pocket4 训练/权重 | 完整 base 流式哈希；170 tensors；两个真实 adapter 差异；RUNNING=0 | 新数据上的父子准确率、NLL、PnL、NDU |
| 独立观察路径 | 原始六场景 owner 重新资格；20 分钟采集、正常 revoke/reap；85 行成熟标签 | 生产 restart/catchup 与旧 E5 terminal 原始证据 |
| HCSN 真实编辑 | 10 候选、两档父模型预算、256 次 decoder BP 对照；全部恢复原 tensor 与 parent 输出 | 未见确认集、强训练基线、多 seed 与真正任务能力 |
| 机制消融 | bias-only、随机、输入循环置换、TRAIN 均值替换；原结果精确重放 | 尚未唯一定位内部状态、reset 或 belief 参数缺陷 |
| 最新方法复现 | 官方 compiler 的阈值/域/splice 控制；官方 EOS helper 的精确解核对 | 原文未公开模型/数据/代码的完整 benchmark |
| Runtime | retained owner 收据适配层 289 检查；独立 NDU 数值核 | installed request 未决、完整模型质量路线、全 HIA owner/worker |

## 后续主线结果：避免重复执行已完成面板

在固定 `ec32807cbe5e5410f1e1dade0e5117c2612612c4` 后，原先 source-only 的两项研究已有正式结果。本轮没有重新提交这些科学作业，而是独立核对保存的数据、源码身份和最终执行收据。

**状态投影：指定面板已经通过。** 原唯一 Colab CPU 执行覆盖 12 例、36 个检查点。粗/细格最大所选严格界为 0.008339318258066528 / 0.005239891348347053，分别低于 0.02 / 0.01。原 owner 为 REMOTE_TERMINAL→COLLECTED，释放确认。本轮以 Fraction 复核 36 点及 432 个保存步骤，全部一致。36 点均使用事前允许的总缺陷参考路线；保守分项界单独通过 0/36，参考表约占 70.26 秒，因此仍没有廉价通用在线界。详见 [后续核验](current_followthrough/state_projection/FOLLOWTHROUGH_ZH.md)。

**后验：新数据执行完整，两候选仍拒绝。** 1536 episode、768 个独立镜像 seed 对，均为已知六场景的新 seed。HCSN+q 在 high-hazard 场景相对 parent 回退 4.6875 个百分点，EWMA+q 回退 3.125，超过原最多回退 2 个百分点门。静态场景的收益和正的总平均不能覆盖单场景失败。理想 posterior 数值稳定性通过，最大 q 误差上界约 1.90e−15，故该失败不能归咎于当前 q 舍入。原执行优先尝试 Colab/Kaggle 后才回退 ROG；本轮只核验其证据，不冒称自己重新运行。详见 `current_followthrough/posterior/`。

这更新了“是否执行”的状态，没有改变本轮重建 checkpoint 的 0/10 胜静音、Pocket4 前向为零或生产采用为零。不同模型和场景的结果仍分别解释。

## 新增可达性结果：固定读出族已被严格排除

旧 24 维读出固定、仅增加 12 个非负 posterior residual 时，两次原 LP 对 1.1μ 缓冲系统报告不可行。随后另冻原 μ 的两次 Farkas 对偶 LP，在正常 Colab CPU 路线上完成并收集、释放；全部原 354 条和预算 4 保留。独立程序从原三个输入 ZIP 的 IEEE 字值重建 M、r、c，再以 Fraction 精确核验 λ≥0、ν≥0、Mᵀλ≤νc、λᵀr>4ν。

HCSN/EWMA 的严格差值下界为 0.226069311591 / 0.225700615731，必要预算下界至少为 788.980226048095 / 787.700003812166，远高于 4。三个支持行 24020014、24220078、24220122 的要求均与真实标签一致；不依赖两条错误父符号保护行。两 ν 均为正，故结论仅排除当前预算下的固定读出非负残差族，不证明不限预算或所有 posterior 编辑都不可能，也不建议把预算升到该下界。

该完成单元共 2 primal+2 dual LP，独立审核追加 LP=0；新候选、反传、状态、R4 面板读取和生产采用均为零。科学冻结、完整精确输入、结果及独立审核见 `positive_belief_residual/`。后继联合单元已经完成实际 F32 资格，独立新 seed 验证单独冻结和记账，见下一节。

## 联合读出与非负 posterior：两份实际 F32 字段通过原合同

允许原旧 24 维读出发生反对称变化、q 的十二个系数仍非负后，同一原 354 行、μ、1.1 求解缓冲和预算 4 下，两份实际存储字段均通过原 NumPy guard。HCSN/EWMA 的实际两行成本上界分别为 0.5665910205558266 / 0.5642674937781871，最小认证 excess 下界为 1.000027563324433e−5 / 1.0000217666371625e−5。

HCSN 字段 SHA 为 `3dfc665db84401ec4be1fa951dea92995fb979526baad6a189a269b7d065b4ff`，EWMA 为 `8bbe7ec9ea32734e398ac07b72245404aad479d8d9bb73e0c20f7aa3d4da8a2e`，各 2×48 个 F32、384 字节。HCSN 改动旧读出五个坐标和五对 q 系数，EWMA 改动五个坐标和六对 q 系数；内部 First-Passage/Reset 算子没有改变。完整语义定位见 `positive_belief_residual/joint_positive_v1/recovery_v1/STORED_WEIGHT_SEMANTICS.json`。

原进程在保存 HCSN 唯一 LP 解后因 OpenBLAS 内存分配错误退出 1，EWMA 尚未运行。失败原件完整封存；另冻续接在原 1 CPU/1 GiB 限制下，用不导入 SciPy/HiGHS 的冷消费者完成原 NumPy guard，HCSN 重解 0 次，仅补 EWMA 1 次 LP。三个续接子进程 exit 0。正式独审从原输入重建两路 354 行和 192 个 F32 字，未增加 LP 或状态。

本联合家族共 2 LP，加先前固定旧读出 primal/dual 共 6 LP；另一上游 UNKNOWN 作业未被重试、取消或计作零执行。当前这两份新字段仅获得原训练合同准入，新 seed 任务质量尚未由本节宣称。旧两份混合符号字段的 high-hazard 拒绝仍然保留。

`POSTERIOR_RESIDUAL_INTERPRETATION_ZH.md` 给出非负 residual 的概率表示：纯 q 读出可写为重配先验的后验符号均值乘以历史混合似然比因子。与旧状态分数相加一般不是归一化 belief，也不自动构成 Bayes 融合或 NDU 价值。固定读出族的不可行证明与联合读出族的可行结果没有矛盾。

## 进一步关闭的数学缺口

原联合求解器返回的对偶量已经过单独精确修正和独立核验，未新增LP。对同一原μ、354行、RMS与F32/guard家族，HCSN最低成本位于[0.551429860698, 0.566591020556]，EWMA位于[0.549492962525, 0.564267493779]；实际候选相对最优成本的保守间隙分别不超过2.750%和2.689%。保存的浮点对偶原有4/6列精确微违例，经过接近1的有理缩放后60条不等式全部严格核验。两字段没有改变，这不是新数据收益、精确最优取得或NDU全局最优结论。完整原分数和独审在 `joint_cost_optimality/`。

`FROZEN_HEAD_REACHABILITY_ZH.md` 另给固定表示、有效长度加权tanh读出在整个预算球上的误差下界；它可以在界已超过目标时排除同族无效训练。独审已通过并明确整球数值误差η必须统一有效。本轮未代入实际checkpoint计算该界，不把低feature RMS直接称作整个球不可达。

## 三类实际模型不能混用

Pocket4 Laya 是包含 321,908,995 个 F16 权重标量的模型，另有三个 registered temperature buffer 值；本轮 parent/child adapter 分别有 2,313/2,379 个 F32 标量。E6 actor、自由边界 HCSN、重建 HCSN 与 Laya 的参数、状态和任务各自独立。本轮真实编辑对象是 ROG 的 `CURRENT.original_ndu.pt`，SHA-256：

`712e4f2632e4a0efa78ad1b3cf5f2d199baaaff5ddf7a43e20872db5f48701ed`

它是实际训练第六次更新后的重建 checkpoint，不是 Pocket4 Laya。金融 First-Passage/Reset 的数学结论不能自动给语音 decoder 或 ACT/ESCALATE head 建立语义地址映射。

## 真实 HCSN 实验

### 冻结对象、目标和预算

原始 checkpoint 为 2,842,143 字节。执行前后检查原始输入、checkpoint 和 33 个原始源码文件；本轮实验源码另外在 `SOURCE_FREEZE.json` 固定，事后机制诊断在 `POSTHOC_SOURCE_FREEZE.json` 固定。结果保留原始 JSON，未用表格摘要替代。

只允许修改 `speech.decoder.2.weight` 与 `speech.decoder.2.bias`，共 266,240 个可编辑标量；encoder、图像分支和所有其他参数固定。前缀输出是 64 维特征，末层含 tanh。每个 split 含 64 个图像样本与 64 个语音样本，语音误差按各样本有效长度归一。

共同有限律为 128 个等权原子：图像 `Y=-0.25-MSE`，语音 `Y=-0.25-0.5*MSE`。本轮标量目标为

\[
F(Y)=\mathbb E[Y]-0.1\bigl(\sqrt{1+\mathrm{Var}(Y)}-1\bigr),
\qquad 1.02U+0.005\log\cosh U=F.
\]

这固定的是声明的重建有限律及其单调价值变换，不是完整动态递归 NDU 的端到端实现。改变状态或策略会改变 law，不能继续沿用这个固定有限律。

预算始终相对同一个 parent 的联合 W+b 范数 37.028942148。两档半径为约 0.37028942148、3.7028942148；不把每次更新后的 parent 重新当成免费基点。

### 实际对照

直接编辑对 inverse-tanh target 解带 ridge 的球约束二次代理。45 个有效长度 mask 组共享一个 Lagrange multiplier，由 72 次标量二分求解；bias 纳入相同 ridge。匹配范数随机编辑使用冻结 seed。Adam 分别优化同一代理与真实共同 F，每臂 64 个投影步骤；两预算共 256 次 backward，encoder backward 为零。

| 方法 | 预算 | Validation MSE | Test MSE |
| --- | ---: | ---: | ---: |
| 原 checkpoint | 0 | 0.000897347193 | 0.000752214748 |
| 静音输出 | 控制 | **0.000306504550** | **0.000162656508** |
| 直接 ridge | 1% | 0.000634063161 | 0.000485252787 |
| 仅 bias ridge | 1% | 0.000653811813 | 0.000505161785 |
| 匹配范数随机 | 1% | 0.000898188016 | 0.000753019930 |
| Adam，代理 | 1% | 0.000789842664 | 0.000644265414 |
| Adam，共同 F | 1% | 0.000779321590 | 0.000633604752 |
| 直接 ridge | 10% | 0.000393075986 | 0.000249070494 |
| 仅 bias ridge | 10% | 0.000393643285 | 0.000249560557 |
| 匹配范数随机 | 10% | 0.000965895618 | 0.000819411210 |
| Adam，代理 | 10% | 0.000391727927 | 0.000246844680 |
| Adam，共同 F | 10% | 0.000386073529 | 0.000241358580 |

![实际 checkpoint 消融](actual/HCSN_Decoder_Ablation_20261231.png)

8/10 候选通过相对 parent 的开发集非退化门，0/10 通过静音基线门。直接编辑在 1% 预算下优于本轮两个 64 步 Adam；10% 预算下 Adam(F) 略好。它不是直接编辑普遍优于训练的证据。本轮没有把有限步、单设置 Adam 称为最强传统训练，也没有做到多 seed 或严格同 wall-time 搜索。

执行为 Python 3.12.3、Torch 2.9.1+cpu、单 CPU 线程、FP64。实验主体 3.4013 秒不含安装、导入、研究或工具等待。直接编辑计算含 Gram/eigh 分解约 0.074 秒；Adam 时间依臂约 0.31–1.10 秒，其中首个 optimizer 的初始化会影响比较。没有用这组时间声称整体 Agent 成本更低。

每个候选检查 8 个 TRAIN 样本的真实完整模型重放，缓存末层与完整前向最大误差为 `1.1796119636642288e-16`。所有 tensor bytes 恢复，parent 输出精确恢复；原始 checkpoint 未覆盖。其余固定数据上的候选评分使用已声明不变前缀的缓存；没有把 8 个重放样本写成全量生产 crash-recovery。

### 为何必须暂停扩大同类末层训练

事后只读诊断没有新候选、没有拟合或训练，重放原指标最大误差为零。10% direct 的 test MSE 为 0.000249070494；把样本特征循环错配后为 0.000249057655；用 TRAIN 均值特征替代后为 0.000247439380。输入置换没有造成任务退化。bias-only 的测试误差为 0.000249560557，几乎解释 direct 的全部改善。

TRAIN 静音 MSE 约 0.00492971，test 约 0.000162657，平均能量相差约 30.3 倍。测试特征的中心化 RMS 约 0.0004733，远小于未中心化 RMS 约 0.05759。现有误差结构与近常量输出修正相容，但尚不能唯一判定是 representation、目标弱化、分布差异还是输出 bias。下一步必须使用任务有效指标和合法状态干预，而不是继续追求更低同一代理损失。

所有候选实测点落入局部曲率检查区间，但整预算球的统一 slab 界失败：test 的 1%/10% 包络约为 0.4874/4.1584，大于 `0.5*log(2)`。因此二次代理的唯一最优解不能升级成全预算球上真实 NDU 的全局最优解。

全部旧 split 已在历史研究中暴露，本轮按开发资料使用。未见确认、自然任务语义、统计独立性与交易成本均没有由这些数字补足。

## Pocket4 实际权重与新的评价数据

完整 base SHA 为 `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204`；parent adapter SHA 为 `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73`，child 为 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`。完整 643,835,514 字节由 1 MiB 块流式读取，manifest 与前后身份一致，没有为了哈希导入模型。

训练队列为 COMPLETED=114、FAILED=2、RUNNING=0；常驻 PID 是 resource guard。新 child 同时改变 scorer.1、scorer.3，并增加 ACT adapter，不能用旧 scorer3-only replay 代替完整前向。父模型最初的 zero-B ACT 必须在 child 加载前冻结，否则 scorer-only restore 会残留 child ACT。

重新核验 1,644 个源码文件及 83 个 SDK 文件后，原始六场景 observation owner 资格通过。新 WATCH 独立采集 1,200.557 秒，共 1,098 QUOTE、54 次过期拒绝、621 个不同 quote timestamp，随后真实 revoke/reap，三个子进程均正常退出。自然成熟标签为 85 行，其中 300 秒 65 行、900 秒 20 行；重叠 horizon 不能当作 85 个独立市场试验。

正式评价按 85×2 计划完整 forward，原守卫因可用内存 4,302,426,112 bytes 低于 8 GiB，且 memory PSI 有压力而在派发前拒绝。实际 forward=0，覆盖率=0/85，新的 accuracy/NLL/PnL/NDU 仍未知。原 guard 未改，没有杀其他 owner 进程。新 cohort 标为 `SEALED_FUTURE_EVALUATION_ONLY`，不能拿来选择编辑位置或拟合。

2026-12-31 05:08:33 America/New_York 的后续只读资源检查显示可用内存 7,524,794,368 bytes（约 7.01 GiB），仍低于原 8 GiB 门槛，full memory PSI avg10/avg60 均为 1.06。这次仅为资源读数，没有重试原评价或派发新 worker，见 `pocket4/FINAL_RESOURCE_READ.json`。

06:00:15 America/New_York 的最新原 guard 只读检查为可用内存 6,204,551,168 bytes（约 5.78 GiB），full PSI avg10=1.00、avg60=.49，仍拒绝准入。原失败 dispatch=false/handle=false、unit inactive/dead、MainPID=0，没有重试或获取新 lease；摘要保存在 `positive_belief_residual/pocket_gate/`。云迁移能力也已查实：Colab 私有输入每文件≤4 MiB、总量≤8 MiB；通用私有输入≤64 MiB，均不接受这个643.8 MB base。现有大模型 preparation 绑定其他固定模型及合同，不能改作 Laya。新云路线检查上传、任务、模型调用均为零，详见 `pocket4/cloud_route_audit/`。

私有源码及证据索引已发布到 [heptatrader PR #548](https://github.com/TrillionniumFoundation/heptatrader/pull/548)。本目录 `pocket4/` 仅包含公开结果投影，不包含原始 quotes、模型、凭据或账户值。

## 六类权重问题的推进决策

| 模块 | 当前可检验的问题 | 下一步可采用的编辑/验证条件 |
| --- | --- | --- |
| State | 表示是否保留任务所需的距离分布、年龄、belief 与路径信息 | 合法状态删除/替换与强状态基线；确认信息存在后才编辑读出 |
| First-Passage/Reset | 首次事件、重复事件与 reset 后轨迹是否混淆 | 先做可达性/首次事件下界，再编辑正确坐标并全程重放 |
| Call/Put | 首次出界互斥通道与可重复 ever-hit 是否混淆 | 质量守恒、共享噪声/协方差、边界和生存质量联合验证 |
| Belief | q 是否充分、误差和过滤成本是否计入 | 固定字段的未见场景消融；完整 posterior/Bayes 强基线 |
| Continuation Q | 拟合目标是否只是固定有限世界的最优值 | 留出转移律、行为策略覆盖和 rollout 的 continuation 一致性 |
| NDU | 局部代理是否真正改善共同 law/动态价值 | 固定law数值核加上独立来源与任务质量；law 改变时重新评价 |

详细最新主线进展见 `CURRENT_MAIN_DELTA_ZH.md`，原生编辑系统设计见 `WSP_SYSTEM_DESIGN_ZH.md`。它们把源码、定理、实际运行和生产采用分开计数；初次快照中的 posterior 验证包为 source-only；后续快照已执行且两候选拒绝，不能据执行成功称任务通过。

## REA 式原生子系统

REA 指 [Reverse Engineer Anything](https://github.com/morluto/rea)，可借用其观察、定位、计划与证据保留的工具组织方式；它不是已经证明通用神经权重修复的算法。建议正式闭环为：固定 artifact 与状态合同 → 确定可编辑函数族及预算 → 因果探针/可达性检查 → 生成参数 delta → 本地数学和数值检查 → 同一实际加载路线的留出质量 → owner 授权的可恢复采用。任何失败保留 parent。

低秩编辑以实际 `B@A` 算子及历史 parent 计预算；单看 A/B 范数会受缩放自由度影响。修改 encoder、reset、belief filter 或共享通道时，依赖它们的状态和缓存全部失效。只改一个标量并不意味着后续轨迹仍可缓存。

Runtime [PR #764](https://github.com/TrillionniumFoundation/hepta-runtime/pull/764) 的第一部分修复 retained Python research owner 的收据边界：175 个 malformed cases 中旧适配层接受 27 个，新层接受 0 个；289 项检查通过。它没有冒称当前 production Rust MCP 存在同一缺陷。原生 NDU 数值核的限定与后续资格也在该 PR 的独立实验目录中。随后追加的field96原语完成230次native、41次Core VM和两次真实旧字段同目标恢复；219次Core拒绝和3次ABI拒绝全部保留目标字节。调用者必须串行独占、保证有效非别名借用；它不提供原子CAS或崩溃恢复，也不替代新候选质量门。最新Runtime提交为 `aa8b72e8fd890363229709cb145a10df9bdcf3f1`。

## 可复核材料与执行边界

- `PROTOCOL_ZH.md`、`SOURCE_FREEZE.json`：在实际科学执行之前固定的方法和源码。
- `decoder_solver.py`、`run_decoder_experiment.py`、`actual/RESULT.json`：10 臂真实 checkpoint 消融与完整原始结果。
- `POSTHOC_DIAGNOSTIC_PROTOCOL_ZH.md`、`export_diagnostics.py`、`actual/posthoc/`：后验机制诊断与 36 个有限 law。
- `actual/ABLATION.csv`、PNG/SVG、`summarize_actual.py`：仅从原始结果生成的描述统计和图形，没有新增模型执行。
- `LITERATURE_REVIEW.md`、`compiler_audit/`、`eos_reference_audit/`：最新公开原始论文、官方代码 pins、已执行复现及公开资料缺口。
- `pocket4/`：真实 checkpoint、训练和采集/拒绝状态的投影；完整私有方法在 heptatrader。
- `SESSION_EVIDENCE.json`、`ARTIFACT_MANIFEST.json`：状态、发表位置与文件完整性。

本轮曾出现执行环境离线和临时目录丢失。真实 HCSN 原始源码/结果从 ROG 原件及会话保留字节恢复，哈希完全一致；Pocket4 原包在 workspace 与远端备份完整；compiler 原始执行包仍在持久 workspace。重新生成的摘要/图形、EOS helper 再资格以及 HIA 后续再资格均保留各自新身份，不伪造丢失报告。没有重训实际 HCSN 或 Pocket4 模型来填补文件丢失。

`all_original_goals_closed=false`。当前外部阻塞包括 Pocket4 原资源准入、生产原始 terminal 证据，以及 installed HIA 请求的未知终态；科学阻塞包括未见数据收益、完整动态 NDU、六模块与实际 tensor 的因果语义映射和跨任务保持。所有生产权重采用计数为零。

最后一次主线只读增量为 `9280e0ade83c469ea29c2626fd8ed883ff961b09`（12:18:10 UTC读取）。固定金融FIELD消费者仅增加运输/资源资格源码，STATUS仍为待资格、financial/shooting/reset新调用均为0。没有将计划次数计入实际进展；原候选与新seed输入不随main自动改变，见 `current_followthrough/latest_main_snapshot/`。
